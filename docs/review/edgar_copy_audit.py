"""Sprint C item 5 (diagnosis only): of the FinanceBench dev rows whose gold page was not among the
chunks the writer saw, how many saw the EDGAR copy of the same page?

Gold chunk ids are PDF ids only (``fb:<DOC>#p<page>#<n>``), so ``recall_in_context`` counts a
row as missing the gold page even when the same text reached the writer through the EDGAR filing
chunk (``<accession>#<item>#<n>``). This script reads the serving DB (read-only) and a results
file, and for each such row compares the gold chunks' text with every EDGAR chunk the writer saw
for the same company.

Two overlap measures of the gold text G against one shown EDGAR chunk E, both in [0, 1]:
- ``num``: the share of G's numeric tokens (at least 3 digits, commas dropped) that are in E,
  used only when G has at least 5 such tokens;
- ``txt``: the share of G's 6-word shingles (lower-cased words only) that are in E.
A pair is a **match** when ``num >= 0.6`` (where defined) or ``txt >= 0.5``; the threshold
sensitivity is printed (0.3 / 0.5 / 0.8). The match rule is a judgement, not a measurement of
"the same page": the PDF and EDGAR renderings split and punctuate text differently. Rows are
printed so they can be read.

    EDGARQA_SERVING_DSN=... python3 docs/review/edgar_copy_audit.py <results.json>
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import psycopg

GOLD = Path("eval/sets/drafts/financebench_evidence_chunks.json")
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
WORD = re.compile(r"[a-z]+")


def numbers(text: str) -> set[str]:
    out = {m.group(0).replace(",", "").rstrip(".") for m in NUM.finditer(text)}
    return {n for n in out if len(n.replace(".", "")) >= 3}


def shingles(text: str, n: int = 6) -> set[tuple[str, ...]]:
    words = WORD.findall(text.lower())
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def overlap(gold: str, other: str) -> tuple[float | None, float]:
    gn, on = numbers(gold), numbers(other)
    num = len(gn & on) / len(gn) if len(gn) >= 5 else None
    gs, os_ = shingles(gold), shingles(other)
    return num, (len(gs & os_) / len(gs) if gs else 0.0)


def is_match(num: float | None, txt: float, num_min: float = 0.6, txt_min: float = 0.5) -> bool:
    return (num is not None and num >= num_min) or txt >= txt_min


def main(path: str) -> None:
    run = json.loads(Path(path).read_text())
    gold = json.loads(GOLD.read_text())["gold_chunk_ids"]
    rows = [
        q for q in run["per_question"] if q["set"] == "financebench" and q.get("shown_chunk_ids")
    ]
    miss = [q for q in rows if not set(gold[q["id"]]) & set(q["shown_chunk_ids"])]
    print(
        f"{path}: {len(rows)} FinanceBench dev rows reached retrieval; "
        f"{len(rows) - len(miss)} show a gold chunk; {len(miss)} do not"
    )
    conn = psycopg.connect(
        os.environ["EDGARQA_SERVING_DSN"],
        autocommit=True,
        options="-c default_transaction_read_only=on",
    )
    best: dict[str, tuple[float | None, float, str]] = {}
    corpus_best: dict[str, tuple[float | None, float, str]] = {}
    for q in miss:
        g = conn.execute(
            "SELECT chunk_id, cik, text FROM chunks WHERE chunk_id = ANY(%s)", [gold[q["id"]]]
        ).fetchall()
        gtext = "\n".join(t for _, _, t in g)
        ciks = {c for _, c, _ in g}
        shown = [c for c in q["shown_chunk_ids"] if not c.startswith("fb:")]
        edgar = (
            conn.execute(
                "SELECT chunk_id, cik, text FROM chunks WHERE chunk_id = ANY(%s)", [shown]
            ).fetchall()
            if shown
            else []
        )
        top: tuple[float | None, float, str] = (None, 0.0, "-")
        for cid, cik, text in edgar:
            if cik not in ciks:
                continue
            num, txt = overlap(gtext, text)
            if (num or 0) + txt > (top[0] or 0) + top[1]:
                top = (num, txt, cid)
        best[q["id"]] = top
        # Calibration: is there an EDGAR chunk of this company anywhere in the corpus that the
        # measure calls a copy? (If the measure never finds one even there, it proves nothing.)
        pool = conn.execute(
            "SELECT chunk_id, text FROM chunks WHERE cik = ANY(%s) AND chunk_id NOT LIKE 'fb:%%'",
            [list(ciks)],
        ).fetchall()
        anywhere: tuple[float | None, float, str] = (None, 0.0, "-")
        for cid, text in pool:
            num, txt = overlap(gtext, text)
            if (num or 0) + txt > (anywhere[0] or 0) + anywhere[1]:
                anywhere = (num, txt, cid)
        corpus_best[q["id"]] = anywhere
        print(
            f"      best EDGAR chunk anywhere in the corpus for this company: {anywhere[2]} "
            f"num={anywhere[0] if anywhere[0] is None else round(anywhere[0], 2)} "
            f"txt={anywhere[1]:.2f} ({'shown' if anywhere[2] in q['shown_chunk_ids'] else 'not shown'})"
        )
        n_pdf = sum(1 for c in q["shown_chunk_ids"] if c.startswith("fb:"))
        print(
            f"  {q['id']}: gold {len(g)} chunk(s), writer saw {len(shown)} EDGAR + {n_pdf} PDF "
            f"chunks; best EDGAR chunk {top[2]} num={top[0] if top[0] is None else round(top[0], 2)} "
            f"txt={top[1]:.2f}"
        )
    print("sensitivity (rows whose gold page has an EDGAR copy in context):")
    for num_min, txt_min in ((0.3, 0.3), (0.6, 0.5), (0.8, 0.8)):
        n = sum(is_match(a, b, num_min, txt_min) for a, b, _ in best.values())
        print(f"  num >= {num_min} or txt >= {txt_min}: {n} of {len(miss)}")
    n_any = sum(is_match(a, b) for a, b, _ in corpus_best.values())
    print(f"rows with an EDGAR copy anywhere in the corpus (same rule): {n_any} of {len(miss)}")
    hit = len(rows) - len(miss)
    n = sum(is_match(a, b) for a, b, _ in best.values())
    print(
        f"corrected in-context count (rule num>=0.6 or txt>=0.5): {hit} + {n} = {hit + n} of {len(rows)}"
        f" (uncorrected {hit} of {len(rows)})"
    )


if __name__ == "__main__":
    main(sys.argv[1])
