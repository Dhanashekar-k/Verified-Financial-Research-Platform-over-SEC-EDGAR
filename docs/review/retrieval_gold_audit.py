"""Sprint C part 1.5b item 2: why did the gold page not reach the writer? (diagnosis, read only)

    EDGARQA_SERVING_DSN=... uv run python docs/review/retrieval_gold_audit.py \\
        --results eval/results/<engine run>.json --trace <verifier_trace output> --out <json>

For every FinanceBench dev row whose gold chunks (``fb:<DOC>#p<page>#<n>``) are not among the chunks
the writer saw, this replays the engine's own retrieval path with its plan (taken from a trace of
the same run): the same queries, the same company filter, the lexical and dense top-50 lists, the
RRF fusion with the section and year bonuses, the head of 30 and the cross-encoder rerank, and
records for each gold chunk:

- its metadata (cik, form, fiscal_year, fiscal_period, section, page, doc_source), whether it has an
  embedding and a tsvector, and whether the plan's company filter or year bonus would admit it;
- its rank in each query's lexical list and dense list (deeper than the engine's 50: up to 1000),
  its rank after fusion, whether it is in the head sent to the reranker, and its rerank position;
- the engine's cutoffs, so the stage that dropped it is named.

Nothing here writes to the database or changes the engine.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import psycopg

from app.engine.engine import EngineSystem
from app.engine.plan.schema import QueryPlan
from app.engine.retrieval.dense import dense_search
from app.engine.retrieval.fuse import rrf_boosted
from app.engine.retrieval.lexical import lexical_search
from app.engine.retrieval.query import (
    RetrievalConfig,
    build_queries,
    or_query,
    plan_filters,
    year_boosts,
    year_offsets_for,
)
from app.engine.retrieval.rerank import Candidate, rerank

GOLD = Path("eval/sets/drafts/financebench_evidence_chunks.json")
DEEP = 1000


def rank_of(ids: list[str], gold: set[str]) -> dict[str, int | None]:
    pos = {cid: i for i, cid in enumerate(ids, start=1)}
    return {g: pos.get(g) for g in sorted(gold)}


def best(r: dict[str, int | None]) -> int | None:
    vals = [v for v in r.values() if v is not None]
    return min(vals) if vals else None


def audit_row(
    conn: psycopg.Connection[Any],
    system: EngineSystem,
    plan: QueryPlan,
    question: str,
    gold: set[str],
    shown: list[str],
    cfg: RetrievalConfig,
) -> dict[str, Any]:
    meta_rows = conn.execute(
        "SELECT chunk_id, cik, form, fiscal_year, fiscal_period, section, page, doc_source, "
        "embedding IS NOT NULL, tsv IS NOT NULL, left(text, 80) FROM chunks "
        "WHERE chunk_id = ANY(%s)",
        [sorted(gold)],
    ).fetchall()
    meta = {
        r[0]: {
            "cik": r[1], "form": r[2], "fiscal_year": r[3], "fiscal_period": r[4],
            "section": r[5], "page": r[6], "doc_source": r[7], "embedded": r[8],
            "has_tsv": r[9], "text_start": r[10],
        }
        for r in meta_rows
    }  # fmt: skip
    filters = plan_filters(plan)
    plan_years = list(filters["fiscal_years"])
    ciks = filters["ciks"]
    kw: dict[str, Any] = {"ciks": ciks} if ciks else {}
    queries = build_queries(plan, question, cfg)
    vectors = [list(v) for v in system._get_embedder().embed_queries(queries)]  # noqa: SLF001

    lex_deep: list[dict[str, int | None]] = []
    den_deep: list[dict[str, int | None]] = []
    rank_lists: list[list[str]] = []
    for i, q in enumerate(queries):
        lx = [h.chunk_id for h in lexical_search(conn, or_query(q), limit=DEEP, **kw)]
        dn = [
            h.chunk_id
            for h in dense_search(conn, vectors[i], limit=DEEP, ef_search=cfg.ef_search, **kw)
        ]
        lex_deep.append(rank_of(lx, gold))
        den_deep.append(rank_of(dn, gold))
        rank_lists += [lx[: cfg.per_list], dn[: cfg.per_list]]  # what the engine fuses

    candidates = list(dict.fromkeys(c for lst in rank_lists for c in lst))
    hints = set(plan.section_hints)
    rows = (
        conn.execute(
            "SELECT chunk_id, section, fiscal_year FROM chunks WHERE chunk_id = ANY(%s)",
            [candidates],
        ).fetchall()
        if candidates
        else []
    )
    sections = {r[0]: r[1] for r in rows}
    years = {r[0]: r[2] for r in rows}
    boosts = {c: cfg.section_bonus for c in candidates if sections.get(c) in hints}
    for cid, bonus in year_boosts(
        years, plan_years, cfg.year_bonus, year_offsets_for(question)
    ).items():
        boosts[cid] = boosts.get(cid, 0.0) + bonus
    fused = rrf_boosted(rank_lists, boosts)
    fused_ids = [c for c, _ in fused]
    head_n = max(cfg.rerank_cap, cfg.top_k)
    head = fused_ids[:head_n]
    texts = dict(
        conn.execute(
            "SELECT chunk_id, text FROM chunks WHERE chunk_id = ANY(%s)", [head]
        ).fetchall()
    )
    present = [c for c in head if c in texts]
    ranked = rerank(
        question, [Candidate(c, texts[c]) for c in present], system._get_reranker(),  # noqa: SLF001
        top_k=cfg.top_k, cap=cfg.rerank_cap,
    )  # fmt: skip
    rr_ids = [c for c, _ in ranked]
    cik_ok = {g: (not ciks) or (meta.get(g, {}).get("cik") in ciks) for g in gold}
    return {
        "plan_ciks": ciks, "plan_years": plan_years, "section_hints": sorted(hints),
        "queries": queries, "gold_meta": meta, "company_filter_admits": cik_ok,
        "lexical_rank_deep": lex_deep, "dense_rank_deep": den_deep,
        "n_candidates": len(candidates),
        "fused_rank": rank_of(fused_ids, gold), "head_size": head_n,
        "rerank_position": rank_of(rr_ids, gold), "top_k": cfg.top_k,
        "shown_n": len(shown),
    }  # fmt: skip


def stage(a: dict[str, Any]) -> str:
    """The first stage that dropped the best gold chunk."""
    if not any(a["company_filter_admits"].values()):
        return "company filter (cik)"
    if not a["gold_meta"]:
        return "gold chunk not in the database"
    if not any(m["embedded"] and m["has_tsv"] for m in a["gold_meta"].values()):
        return "not indexed"
    lx = [best(r) for r in a["lexical_rank_deep"]]
    dn = [best(r) for r in a["dense_rank_deep"]]
    in_lists = any(x is not None and x <= 50 for x in lx + dn)
    fused = best(a["fused_rank"])
    if not in_lists:
        return "outside the lexical and dense top-50 of every query"
    if fused is None or fused > a["head_size"]:
        return f"fused rank {fused} beyond the head of {a['head_size']}"
    rr = best(a["rerank_position"])
    if rr is None or rr > a["top_k"]:
        return f"cross-encoder rerank dropped it (position {rr}, top-k {a['top_k']})"
    return "reached the head and the top-k (shown list differs from this replay)"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--trace", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--also-missed-in", type=Path, nargs="*", default=[])
    args = ap.parse_args()
    gold_all = json.loads(GOLD.read_text())["gold_chunk_ids"]

    def missed(path: Path) -> dict[str, dict[str, Any]]:
        run = json.loads(path.read_text())
        return {
            q["id"]: q
            for q in run["per_question"]
            if q["set"] == "financebench"
            and q.get("shown_chunk_ids")
            and not set(gold_all[q["id"]]) & set(q["shown_chunk_ids"])
        }

    rows = missed(args.results)
    for extra in args.also_missed_in:
        for i, q in missed(extra).items():
            rows.setdefault(i, q)
    trace = {r["id"]: r for r in json.loads(args.trace.read_text())["rows"]}
    system = EngineSystem()
    cfg = RetrievalConfig()
    out: dict[str, Any] = {}
    with psycopg.connect(
        os.environ["EDGARQA_SERVING_DSN"],
        autocommit=True,
        options="-c default_transaction_read_only=on",
    ) as conn:
        for i, q in sorted(rows.items()):
            plan = QueryPlan.model_validate(trace[i]["plan"])
            a = audit_row(
                conn, system, plan, q["question"], set(gold_all[i]), q["shown_chunk_ids"], cfg
            )
            a["stage"] = stage(a)
            a["question"] = q["question"]
            out[i] = a
            print(i, "|", a["stage"])
    system.close()
    args.out.write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(f"wrote {args.out} ({len(out)} rows)")


if __name__ == "__main__":
    main()
