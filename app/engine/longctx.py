"""Long-context FinanceBench baseline: the whole source document goes into the composer prompt.

No retrieval. This is the comparator for "just stuff the filing in the context window": it shows
what the retrieval baseline and the engine give up (or gain) against a model that sees every
page of the right filing. It is told which document to read (``doc_name`` from the FinanceBench
row), which flatters it relative to a system that must find the filing itself.

Each PDF page becomes one numbered passage with ``chunk_id = fb:<doc_name>#p<page>``, so the
composer prompt, the ``Answer`` schema and the scoring are identical to ``baseline``. A document
whose estimated size exceeds ``MAX_EST_TOKENS`` is not sent: it raises ``DocumentTooLarge``,
which the harness records as a system failure (counted against the system, with the reason).
Token counts are estimated as characters / 4; the billed tokens come from accounting.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from app.engine.answer import Answer
from app.engine.baseline import COMPOSER_SYSTEM, Passage, answer_token_cap, build_messages

VERSION = "0.1.0"
MAX_EST_TOKENS = 200_000  # an assumption, not the model's measured window
CHARS_PER_TOKEN = 4  # estimate only
QUESTIONS = Path("eval/sets/financebench.jsonl")
QUESTIONS_DRAFT = Path("eval/sets/drafts/financebench.jsonl")
PDF_DIR = Path("data/raw/financebench/pdfs")


class NotApplicable(Exception):
    """The question cannot be put to this system at all (B1 over more than one filing). The
    harness leaves it out of the system's rates instead of counting it as a failure."""


class DocumentTooLarge(RuntimeError):
    """The document's estimated size is over the cap; nothing was sent."""


class LongContextSystem:
    name = "longctx"
    version = VERSION
    retrieves = False  # no retrieval: recall@k is not defined for this system
    multi_turn = False  # holds no conversation (ADR-057): the harness marks family G not applicable

    def __init__(
        self,
        *,
        questions_path: Path | None = None,
        pdf_dir: Path = PDF_DIR,
        max_est_tokens: int = MAX_EST_TOKENS,
    ) -> None:
        path = questions_path or (QUESTIONS if QUESTIONS.exists() else QUESTIONS_DRAFT)
        self._doc_of: dict[str, str] = {}
        for line in path.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                self._doc_of[row["question"]] = row["doc_name"]
        self._pdf_dir = pdf_dir
        self._max_est_tokens = max_est_tokens

    def _passages(self, doc_name: str) -> list[Passage]:
        import pymupdf

        path = self._pdf_dir / f"{doc_name}.pdf"
        if not path.exists():
            raise FileNotFoundError(f"no PDF for {doc_name}: {path}")
        passages: list[Passage] = []
        with pymupdf.open(path) as pdf:  # type: ignore[no-untyped-call]
            for number, page in enumerate(pdf, start=1):
                text = page.get_text().strip()
                if text:
                    passages.append(
                        Passage(
                            f"fb:{doc_name}#p{number}", text, None, None, None, "financebench_pdf"
                        )
                    )
        return passages

    def answer(self, question: str, cfg: Any, previous: Any = None) -> Answer:
        if previous is not None:
            raise NotApplicable("a follow-up turn: this system holds no conversation")
        doc_name = self._doc_of.get(question)
        if doc_name is None:
            raise LookupError("question is not in the FinanceBench set (no source document)")
        passages = self._passages(doc_name)
        est = sum(len(p.text) for p in passages) // CHARS_PER_TOKEN
        if est > self._max_est_tokens:
            raise DocumentTooLarge(
                f"{doc_name}: ~{est} tokens (chars/{CHARS_PER_TOKEN}), cap {self._max_est_tokens}"
            )
        answer, _ = cfg.llm.structured(
            cfg.composer,
            COMPOSER_SYSTEM,
            build_messages(question, passages),
            Answer,
            max_tokens=answer_token_cap(cfg, question),
        )
        result: Answer = answer
        invented = [c.id for c in result.claims if c.provenance.type in ("expr", "calc")]
        if invented:
            raise ValueError(f"claims {invented} cite fact ids the system never saw")
        return result


# --- B1 for analyst_v2 ----------------------------------------

ITEMS = ("7", "7A", "8")  # MD&A, market risk, financial statements
# When the three items do not fit, the financial statements keep their room first: they hold the
# numbers. The prompt lists the chunks in reading order whatever was dropped.
ITEM_PRIORITY = ("8", "7A", "7")

Filing = tuple[int, int]  # (cik, fiscal_year)
FilingsOf = Callable[[str], Sequence[Filing] | None]
FetchItems = Callable[[int, int], list[tuple[str, str, Passage]]]  # (section, order key, passage)


def select_within_cap(
    chunks: Sequence[tuple[str, str, Passage]], cap_tokens: int
) -> tuple[list[Passage], bool]:
    """Chunks in reading order, dropping whole items by ``ITEM_PRIORITY`` order of importance (the
    least important item loses its tail first) until the estimate fits. Returns the passages and
    whether anything was dropped."""
    kept = [c for c in chunks if c[0] in ITEMS]

    def est(xs: Sequence[tuple[str, str, Passage]]) -> int:
        return sum(len(c[2].text) for c in xs) // CHARS_PER_TOKEN

    dropped = False
    for item in reversed(ITEM_PRIORITY):
        while est(kept) > cap_tokens:
            tail = [i for i, c in enumerate(kept) if c[0] == item]
            if not tail:
                break
            kept.pop(tail[-1])
            dropped = True
    if not kept or est(kept) > cap_tokens:
        raise DocumentTooLarge(f"the filing's items do not fit {cap_tokens} tokens")
    return [c[2] for c in sorted(kept, key=lambda c: c[1])], dropped


class FilingContextSystem:
    """B1 for ``analyst_v2`` (04_reframe.md): the gold filing's Items 7, 7A and 8, in the context,
    same writer, same prompt as the baseline. It is told which filing to read, which flatters it;
    a question that needs more than one filing (two companies, or two fiscal years' filings) is
    not applicable, because the whole point is that a context window cannot hold them all."""

    name = "b1"
    version = VERSION
    retrieves = False
    reads_corpus = True

    def __init__(
        self,
        *,
        filings_of: FilingsOf,
        fetch_items: FetchItems | None = None,
        max_est_tokens: int = MAX_EST_TOKENS,
    ) -> None:
        self._filings_of = filings_of
        self._fetch = fetch_items
        self._max = max_est_tokens
        self._conn: Any = None

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def _items(self, dsn: str | None, cik: int, year: int) -> list[tuple[str, str, Passage]]:
        if self._fetch is not None:
            return self._fetch(cik, year)
        if not dsn:
            raise RuntimeError("B1 needs the serving DSN (EDGARQA_SERVING_DSN / --dsn)")
        if self._conn is None:
            import psycopg

            self._conn = psycopg.connect(dsn, autocommit=True)
        rows = self._conn.execute(
            "SELECT chunk_id, text, form, fiscal_year, section, doc_source, accession, chunk_index "
            "FROM chunks WHERE cik = %s AND fiscal_year = %s AND form LIKE '10-K%%' "
            "AND section = ANY(%s) ORDER BY accession, section, chunk_index",
            [cik, year, list(ITEMS)],
        ).fetchall()
        return [
            (
                r[4],
                f"{r[6]}|{ITEMS.index(r[4])}|{r[7]:08d}",
                Passage(r[0], r[1], r[2], r[3], r[4], r[5]),
            )
            for r in rows
        ]

    multi_turn = False  # one filing's Items cannot follow a conversation (ADR-057): not applicable

    def answer(self, question: str, cfg: Any, previous: Any = None) -> Answer:
        if previous is not None:
            raise NotApplicable("a follow-up turn: B1 reads one filing for one question")
        filings = self._filings_of(question)
        if filings is None:
            raise LookupError("question is not in the analyst_v2 set (no gold filing)")
        needed = sorted(set(filings))
        if len(needed) != 1:
            raise NotApplicable(f"needs {len(needed)} filings; a context window holds one")
        cik, year = needed[0]
        chunks = self._items(cfg.dsn, cik, year)
        if not chunks:
            raise LookupError(f"no Items 7, 7A or 8 on record for CIK {cik}, FY{year}")
        passages, _ = select_within_cap(chunks, self._max)
        answer, _ = cfg.llm.structured(
            cfg.composer,
            COMPOSER_SYSTEM,
            build_messages(question, passages),
            Answer,
            max_tokens=answer_token_cap(cfg, question),
        )
        result: Answer = answer
        invented = [c.id for c in result.claims if c.provenance.type in ("expr", "calc")]
        if invented:
            raise ValueError(f"claims {invented} cite fact ids the system never saw")
        return result
