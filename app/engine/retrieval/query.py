"""The retrieval pipeline for a QueryPlan (M05 section 3.6).

    queries (company + topics, then the question) -> lexical top-50 + dense top-50 per query
    -> RRF (+ a soft section bonus) -> cross-encoder rerank of the first 30 -> top 8

The company is a hard filter: an answer about the wrong company is worse than none. The fiscal year
is a bonus (ADR-053), the same way ``section_hints`` are: a chunk from a filing whose fiscal year
is the plan's year or the one after it (its comparative figures) gets an RRF bonus, and a question
about FY2023 can still see the FY2022 filing. ``year_mode="hard"`` restores the old filter (and its
one-time relaxation when nothing matches) for the ablation. A ``section_hints`` match adds an RRF
bonus and is never a filter: a wrong planner guess must not kill recall (M05 section 7).

Scoped lists (ADR-091): when the plan names a company and a fiscal period, each query also gets a
lexical and a dense list restricted to that company, to the plan's years and the years the year
bonus prefers, one pair per source (EDGAR filings, FinanceBench PDFs), fused in the same RRF with
the global lists. ``scoped=False`` (the arm ``engine_noscope``) is the ablation. The hard year
filter (``year_mode="hard"``) never gets scoped lists.

Wide context (ADR-053): when the plan names exactly one company and one or two fiscal years, the
writer is also given that filing's primary statements (found by heading), after the top ``top_k``
chunks, up to a token cap. ``wide_context=False`` is the ablation. Every component can be switched
off through ``RetrievalConfig``; that is what the ablations run.
"""

from __future__ import annotations

import re
import time
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

import psycopg

from app.engine.plan.schema import QueryPlan
from app.engine.retrieval.dense import dense_search
from app.engine.retrieval.fuse import RRF_K, rrf_boosted
from app.engine.retrieval.lexical import lexical_search
from app.engine.retrieval.rerank import RERANK_CAP, Candidate, Reranker, rerank

# One step down the RRF ranking near the top costs about 1/(k+1) - 1/(k+2); the default bonus is
# worth roughly three steps there. A starting point, tuned on dev by the ablation, never on test.
DEFAULT_SECTION_BONUS = 3.0 / (RRF_K + 1) ** 2
MAX_OR_TERMS = 24
_STOP = frozenset(
    "a an and are as at be been by did do does for from had has have how in into is it its of on "
    "or that the their these this to was were what when where which who why will with would".split()
)


class QueryEmbedder(Protocol):
    def embed_queries(self, texts: Sequence[str]) -> Sequence[Sequence[float]]: ...


# A year-matching chunk is worth about 15 rank steps near the top of an RRF list (one step there is
# about 1 / (k + 1)^2). A starting point, tuned on dev by the ablation, never on test.
DEFAULT_YEAR_BONUS = 0.004
YEAR_OFFSETS = (0, 1)  # the filing's fiscal year is the plan's year, or the next (its comparatives)
# A forward-looking question about FY2023 is answered in the filing before it (FY2022's outlook).
FORWARD_YEAR_OFFSETS = (-1, 0, 1)
_FORWARD = re.compile(
    r"(?i)\b(?:guidance|forecast\w*|outlook|expect\w*|plans?\s+to|planned\s+to)\b"
)
SCOPE_SOURCES = ("edgar_html", "financebench_pdf")  # the corpus's two filing sources (ADR-091)
# An iterative HNSW scan stops after 20,000 tuples by default; the scope (company, years, one
# source) is a small share of the table, so that stop could end a scoped list early.
SCOPE_MAX_SCAN_TUPLES = 200_000
WIDE_TOKEN_CAP = 60_000  # keeps the writer's prompt under Haiku's long-prompt tier
WIDE_MAX_YEARS = 2
FOLLOWING_CHUNKS = (
    3  # a statement is a table the chunker may have split: take what follows a heading
)
STATEMENT_HEADING = (
    r"(consolidated\s+)?(balance\s+sheets?|statements?\s+of\s+(operations|income|earnings|"
    r"comprehensive\s+(income|loss)|cash\s+flows?|financial\s+position))"
)


@dataclass(frozen=True)
class RetrievalConfig:
    lexical: bool = True
    dense: bool = True
    rerank: bool = True
    filters: bool = True
    section_boost: bool = True
    second_query: bool = True  # also run the question itself next to "company + topics"
    per_list: int = 50
    rerank_cap: int = RERANK_CAP
    top_k: int = 24  # was 8 (ADR-053); the old value is the ablation
    ef_search: int = 800  # ADR-040
    section_bonus: float = DEFAULT_SECTION_BONUS
    year_mode: Literal["boost", "hard"] = "boost"
    year_bonus: float = DEFAULT_YEAR_BONUS
    scoped: bool = True  # ADR-091
    wide_context: bool = True
    wide_token_cap: int = WIDE_TOKEN_CAP

    def __post_init__(self) -> None:
        if not (self.lexical or self.dense):
            raise ValueError("a retrieval config needs at least one of lexical and dense")


@dataclass(frozen=True)
class RankedChunk:
    chunk_id: str
    rank: int
    score: float
    section: str | None
    text: str
    via: Literal["search", "statement"] = "search"  # statements are wide context, not ranked


@dataclass
class RetrievalResult:
    chunks: list[RankedChunk]
    queries: list[str]
    filters: dict[str, list[int]]
    relaxed_year_filter: bool = False
    wide: bool = False  # the primary statements of one filing were added
    n_candidates: int = 0
    timings_ms: dict[str, float] = field(default_factory=dict)

    @property
    def shown_tokens(self) -> int:
        return sum(approx_tokens(c.text) for c in self.chunks)

    @property
    def chunk_ids(self) -> list[str]:
        return [c.chunk_id for c in self.chunks]


def or_query(text: str) -> str:
    """A `websearch_to_tsquery` string that ORs the content words of ``text``. A natural-language
    question ANDed term by term matches almost nothing; ranking (`ts_rank_cd`) does the work."""
    terms: list[str] = []
    for word in re.findall(r"[A-Za-z0-9]+", text.lower()):
        if len(word) >= 2 and word not in _STOP and word not in terms:
            terms.append(word)
    return " or ".join(terms[:MAX_OR_TERMS])


def build_queries(plan: QueryPlan, question: str, cfg: RetrievalConfig) -> list[str]:
    """``company + topics`` first (when the plan has topics), then the question."""
    queries: list[str] = []
    if plan.narrative_topics:
        names = " ".join(c.mention for c in plan.companies)
        queries.append(f"{names} {' '.join(plan.narrative_topics)}".strip())
    if cfg.second_query or not queries:
        queries.append(question)
    return list(dict.fromkeys(queries))


def plan_filters(plan: QueryPlan) -> dict[str, list[int]]:
    """CIKs and filing fiscal years named by the plan (empty list = no filter on that column)."""
    ciks = sorted({c.cik for c in plan.companies if c.cik is not None})
    years = sorted({p.fiscal_year for p in plan.periods})
    return {"ciks": ciks, "fiscal_years": years}


def scope_applies(plan: QueryPlan) -> bool:
    """The plan resolved at least one company and names at least one fiscal period."""
    return any(c.cik is not None for c in plan.companies) and bool(plan.periods)


def scope_years(plan_years: Sequence[int], question: str) -> list[int]:
    """The scoped lists' filing years: the plan's, and the ones the year bonus prefers."""
    offsets = year_offsets_for(question)
    return sorted({y + o for y in plan_years for o in offsets})


def approx_tokens(text: str) -> int:
    """The chars/4 rule the long-context system uses; good enough for a cap."""
    return max(1, len(text) // 4)


def year_offsets_for(question: str) -> tuple[int, ...]:
    """The filing years that earn the year bonus, relative to the plan's year: ``(0, 1)``, and
    ``-1`` too when the question looks ahead (guidance, forecast, outlook, expect, plan to)."""
    return FORWARD_YEAR_OFFSETS if _FORWARD.search(question) else YEAR_OFFSETS


def year_boosts(
    chunk_years: dict[str, int | None],
    plan_years: Sequence[int],
    bonus: float,
    offsets: Sequence[int] = YEAR_OFFSETS,
) -> dict[str, float]:
    """``{chunk_id: bonus}`` for each chunk whose filing fiscal year is a plan year plus an offset.
    A soft preference, like the section bonus: chunks of other years stay, a little lower."""
    wanted = {y + o for y in plan_years for o in offsets}
    return {c: bonus for c, y in chunk_years.items() if y is not None and y in wanted}


def wide_applies(plan: QueryPlan) -> bool:
    """One resolved company and one or two fiscal years, all annual: a 10-K can be named."""
    ciks = {c.cik for c in plan.companies if c.cik is not None}
    years = {p.fiscal_year for p in plan.periods}
    annual = all(p.fiscal_period == "FY" for p in plan.periods)  # the statements are a 10-K's
    return (
        len(ciks) == 1
        and None not in {c.cik for c in plan.companies}
        and (1 <= len(years) <= WIDE_MAX_YEARS)
        and annual
    )


@dataclass(frozen=True)
class FilingChunk:
    """What picking statements needs of a chunk of the plan's filing (no text yet)."""

    chunk_id: str
    order: tuple[object, ...]  # reading order within the filing
    is_heading: bool  # the heading regex matches its title or the start of its text
    is_table: bool
    n_tokens: int


def pick_statement_chunks(
    filing: Sequence[FilingChunk], exclude: Collection[str], budget: int
) -> list[str]:
    """The chunks that carry the primary statements, in reading order, within ``budget`` tokens:
    each heading chunk, then the table chunks that follow it (up to ``FOLLOWING_CHUNKS``). Chunks
    already shown (``exclude``) are skipped, not re-sent."""
    ordered = sorted(filing, key=lambda c: c.order)
    picked: list[str] = []
    seen = set(exclude)
    spent = 0

    def take(chunk: FilingChunk) -> bool:
        nonlocal spent
        if chunk.chunk_id in seen:
            return True
        if spent + chunk.n_tokens > budget:
            return False
        seen.add(chunk.chunk_id)
        picked.append(chunk.chunk_id)
        spent += chunk.n_tokens
        return True

    for i, chunk in enumerate(ordered):
        if not chunk.is_heading:
            continue
        if not take(chunk):
            break
        for follower in ordered[i + 1 : i + 1 + FOLLOWING_CHUNKS]:
            if follower.is_heading or not follower.is_table:
                break
            if not take(follower):
                return picked
    return picked


def _filing_chunks(
    conn: psycopg.Connection[Any], cik: int, years: Sequence[int]
) -> list[FilingChunk]:
    rows = conn.execute(
        "SELECT chunk_id, accession, page, section, chunk_index, is_table, n_tokens, "
        "(coalesce(section_title, '') || ' ' || left(text, 300)) ~* %s AS heading "
        "FROM chunks WHERE cik = %s AND fiscal_year = ANY(%s) AND form LIKE '10-K%%'",
        [STATEMENT_HEADING, cik, list(years)],
    ).fetchall()
    return [
        FilingChunk(
            chunk_id=r[0],
            order=(r[1] or "", r[2] or 0, r[3] or "", r[4] or 0, r[0]),
            is_heading=bool(r[7]),
            is_table=bool(r[5]),
            n_tokens=int(r[6] or 0) or 1,
        )
        for r in rows
    ]


def _timed(timings: dict[str, float], key: str, since: float) -> None:
    timings[key] = timings.get(key, 0.0) + (time.perf_counter() - since) * 1000


def retrieve(
    conn: psycopg.Connection[Any],
    plan: QueryPlan,
    question: str,
    *,
    embedder: QueryEmbedder | None,
    reranker: Reranker | None,
    cfg: RetrievalConfig = RetrievalConfig(),
) -> RetrievalResult:
    if cfg.dense and embedder is None:
        raise ValueError("dense retrieval needs an embedder")
    if cfg.rerank and reranker is None:
        raise ValueError("rerank needs a reranker")
    timings: dict[str, float] = {}
    queries = build_queries(plan, question, cfg)
    filters = plan_filters(plan) if cfg.filters else {"ciks": [], "fiscal_years": []}
    plan_years = list(filters["fiscal_years"])
    if cfg.year_mode == "boost":  # the year is a bonus below, never a filter (ADR-053)
        filters = {"ciks": filters["ciks"], "fiscal_years": []}

    vectors: list[Sequence[float]] = []
    if cfg.dense:
        t = time.perf_counter()
        assert embedder is not None
        vectors = [list(v) for v in embedder.embed_queries(queries)]
        _timed(timings, "embed", t)

    def run_lists(active: dict[str, list[int]]) -> list[list[str]]:
        kw: dict[str, Any] = {}
        if active["ciks"]:
            kw["ciks"] = active["ciks"]
        if active["fiscal_years"]:
            kw["fiscal_years"] = active["fiscal_years"]
        lists: list[list[str]] = []
        for i, q in enumerate(queries):
            if cfg.lexical:
                t0 = time.perf_counter()
                hits = lexical_search(conn, or_query(q), limit=cfg.per_list, **kw)
                _timed(timings, "lexical", t0)
                lists.append([h.chunk_id for h in hits])
            if cfg.dense:
                t0 = time.perf_counter()
                dhits = dense_search(
                    conn, vectors[i], limit=cfg.per_list, ef_search=cfg.ef_search, **kw
                )
                _timed(timings, "dense", t0)
                lists.append([h.chunk_id for h in dhits])
        return lists

    def run_scoped_lists() -> list[list[str]]:
        """ADR-091: per query and source, the company's filings for the plan's years."""
        scope: dict[str, Any] = {
            "ciks": filters["ciks"],
            "fiscal_years": scope_years(plan_years, question),
        }
        lists: list[list[str]] = []
        for i, q in enumerate(queries):
            for source in SCOPE_SOURCES:
                if cfg.lexical:
                    t0 = time.perf_counter()
                    hits = lexical_search(
                        conn, or_query(q), limit=cfg.per_list, doc_sources=[source], **scope
                    )
                    _timed(timings, "lexical_scoped", t0)
                    lists.append([h.chunk_id for h in hits])
                if cfg.dense:
                    t0 = time.perf_counter()
                    dhits = dense_search(
                        conn,
                        vectors[i],
                        limit=cfg.per_list,
                        ef_search=cfg.ef_search,
                        doc_sources=[source],
                        max_scan_tuples=SCOPE_MAX_SCAN_TUPLES,
                        **scope,
                    )
                    _timed(timings, "dense_scoped", t0)
                    lists.append([h.chunk_id for h in dhits])
        return lists

    rank_lists = run_lists(filters)
    relaxed = False
    if cfg.year_mode == "hard" and not any(rank_lists) and filters["fiscal_years"]:
        relaxed = True
        filters = {"ciks": filters["ciks"], "fiscal_years": []}
        rank_lists = run_lists(filters)

    if cfg.scoped and cfg.filters and cfg.year_mode == "boost" and scope_applies(plan):
        rank_lists += run_scoped_lists()

    candidates = list(dict.fromkeys(cid for lst in rank_lists for cid in lst))
    hints = set(plan.section_hints) if cfg.section_boost else set()

    t = time.perf_counter()
    sections: dict[str, str | None] = {}
    meta: dict[str, tuple[str | None, str]] = {}

    years: dict[str, int | None] = {}

    def fetch_sections(ids: Sequence[str]) -> None:
        rows = conn.execute(
            "SELECT chunk_id, section, fiscal_year FROM chunks WHERE chunk_id = ANY(%s)",
            [list(ids)],
        ).fetchall()
        sections.update({r[0]: r[1] for r in rows})
        years.update({r[0]: r[2] for r in rows})

    def fetch(ids: Sequence[str]) -> None:
        missing = [i for i in ids if i not in meta]
        if not missing:
            return
        rows = conn.execute(
            "SELECT chunk_id, section, text FROM chunks WHERE chunk_id = ANY(%s)", [missing]
        ).fetchall()
        meta.update({r[0]: (r[1], r[2]) for r in rows})

    boosts: dict[str, float] = {}
    want_year = cfg.year_mode == "boost" and bool(plan_years)
    if (hints or want_year) and candidates:
        fetch_sections(candidates)  # section, year only: the text of ~200 candidates is not needed
        boosts = {c: cfg.section_bonus for c in candidates if sections.get(c) in hints}
        if want_year:
            for cid, bonus in year_boosts(
                years, plan_years, cfg.year_bonus, year_offsets_for(question)
            ).items():
                boosts[cid] = boosts.get(cid, 0.0) + bonus
    fused = rrf_boosted(rank_lists, boosts)
    head = [cid for cid, _ in fused[: max(cfg.rerank_cap, cfg.top_k)]]
    fetch(head)
    _timed(timings, "fuse_fetch", t)

    present = [cid for cid in head if cid in meta]  # a chunk swapped out mid-query is skipped
    fused_score = dict(fused)
    if cfg.rerank:
        assert reranker is not None
        t = time.perf_counter()
        ranked = rerank(
            question,
            [Candidate(cid, meta[cid][1]) for cid in present],
            reranker,
            top_k=cfg.top_k,
            cap=cfg.rerank_cap,
        )
        _timed(timings, "rerank", t)
    else:
        ranked = [(cid, fused_score[cid]) for cid in present[: cfg.top_k]]

    chunks = [
        RankedChunk(cid, i, score, meta[cid][0], meta[cid][1])
        for i, (cid, score) in enumerate(ranked, start=1)
    ]
    wide = False
    if cfg.wide_context and cfg.filters and wide_applies(plan):
        t = time.perf_counter()
        (cik,) = {c.cik for c in plan.companies if c.cik is not None}
        budget = cfg.wide_token_cap - sum(approx_tokens(c.text) for c in chunks)
        statement_ids = pick_statement_chunks(
            _filing_chunks(conn, cik, sorted({p.fiscal_year for p in plan.periods})),
            {c.chunk_id for c in chunks},
            budget,
        )
        if statement_ids:
            fetch(statement_ids)
            chunks += [
                RankedChunk(cid, len(chunks) + i, 0.0, meta[cid][0], meta[cid][1], "statement")
                for i, cid in enumerate((x for x in statement_ids if x in meta), start=1)
            ]
            wide = True
        _timed(timings, "wide_context", t)
    return RetrievalResult(
        chunks=chunks,
        queries=queries,
        filters=filters,
        relaxed_year_filter=relaxed,
        wide=wide,
        n_candidates=len(candidates),
        timings_ms={k: round(v, 3) for k, v in timings.items()},
    )
