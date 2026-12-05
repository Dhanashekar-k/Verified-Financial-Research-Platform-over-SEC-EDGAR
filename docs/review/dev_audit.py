"""Recompute the mechanical counts behind docs/review/02_diagnosis.md. Standard library only; no
LLM call, no database. Run from the repo root: ``python3 docs/review/dev_audit.py``.

Reads the recorded dev runs and the hand-assigned categories in dev_miss_categories.csv. The
categories are a hand audit by Claude (2026-12-03), not a measured result.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import re
from pathlib import Path

R = Path("eval/results")
ENGINE = R / "2026-11-26T00-27-09Z_engine-0.6.1_haiku.json"
BASE = R / "2026-11-25T05-47-32Z_baseline-0.2.0_sonnet.json"
BASE_NAR = R / "2026-11-25T05-46-32Z_baseline-0.2.0_sonnet.json"
ORACLE = R / "ablation_filtered/2026-11-25T12-43-19Z_retrieval-ablation-filtered.json"
VERIFIER = R / "verifier/ablation_dev.json"
CATS = Path("docs/review/dev_miss_categories.csv")


def outcome(q: dict) -> str:
    return "correct" if q["correct"] else ("refused" if q["refused"] else "wrong")


def doctype(doc: str) -> str:
    if "EARNINGS" in doc:
        return "earnings"
    if "8K" in doc:
        return "8-K"
    return "10-Q" if re.search(r"Q\d_10Q", doc) else "10-K"


def state_of(q: dict) -> str:
    """correct / wrong / abstained, from the harness's own outcome state when the row has one."""
    st = q.get("state")
    if st in ("correct", "wrong", "abstained", "answered"):
        return st
    return {"correct": "correct", "refused": "abstained"}.get(outcome(q), "wrong")


def gold_page_in_context(rows: list[dict], gold_chunks: dict, gold: dict, field: str, cap) -> str:
    """Of the FinanceBench rows that reached retrieval, how many had a gold-document page among
    the chunks the writer was shown (``field``; ``cap`` keeps only the first N for old files)."""
    reached = hit = 0
    for q in rows:
        shown = q.get(field) or []
        if not shown:
            continue
        shown = shown[:cap] if cap else shown
        reached += 1
        pages = set(gold_chunks[q["id"]])
        hit += any(c in pages for c in shown)
    return f"{hit} of {reached}"


def new_run_report(new: dict, gold: dict, gold_chunks: dict, old: dict) -> None:
    rows = new["per_question"]
    print("\n== NEW RUN:", new["run_id"], "(", new["config"]["system"], ", verifier",
          new["config"].get("verifier"), ")")
    by_id = {q["id"]: q for q in rows}
    cats = list(csv.DictReader(CATS.open()))
    print("old miss buckets (dev_miss_categories.csv: set / category) -> outcome in the NEW run")
    buckets: dict[tuple[str, str], collections.Counter] = collections.defaultdict(collections.Counter)
    for r in cats:
        q = by_id.get(r["id"])
        buckets[(r["set"], r["category"])][state_of(q) if q else "not run"] += 1
    for (st, cat), c in sorted(buckets.items()):
        print(f"  {st:<13} {cat:<12} n={sum(c.values()):<3}",
              {k: c.get(k, 0) for k in ("correct", "wrong", "abstained", "answered")})
    fb = [q for q in rows if q["set"] == "financebench"]
    print("FinanceBench dev outcomes now:", dict(collections.Counter(state_of(q) for q in fb)))
    old_fb = [q for q in old["per_question"] if q["set"] == "financebench"]
    print("gold page in the writer's context (rows that reached retrieval):")
    print("  before (old engine, top 8 shown):", gold_page_in_context(old_fb, gold_chunks, gold, "retrieved_top20", 8))
    print("  after  (this run, shown_chunk_ids):", gold_page_in_context(fb, gold_chunks, gold, "shown_chunk_ids", None))
    print("  after, harness key recall_in_context: mean",
          new["sets"]["financebench"].get("recall_in_context"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", type=Path, default=ENGINE, help="the old engine dev run (default)")
    ap.add_argument("--baseline", type=Path, default=BASE)
    ap.add_argument("--new", type=Path, default=None, help="a new engine run: per-bucket outcomes and the gold-page-in-context count")
    args = ap.parse_args()
    eng = json.loads(args.engine.read_text())
    base = json.loads(args.baseline.read_text())
    gold = {
        r["id"]: r
        for r in map(json.loads, Path("eval/sets/financebench.jsonl").read_text().splitlines())
    }
    gold_chunks = json.loads(
        Path("eval/sets/drafts/financebench_evidence_chunks.json").read_text()
    )["gold_chunk_ids"]
    b = {q["id"]: q for q in base["per_question"]}
    fb = [q for q in eng["per_question"] if q["set"] == "financebench"]

    print("== FinanceBench dev, n =", len(fb))
    print("engine  :", dict(collections.Counter(outcome(q) for q in fb)))
    print("baseline:", dict(collections.Counter(outcome(b[q["id"]]) for q in fb)))
    print("engine by route:", dict(collections.Counter((q["route"], outcome(q)) for q in fb)))
    for k in (5, 10):
        e = sum(q.get(f"recall_at_{k}") or 0 for q in fb)
        s = sum(b[q["id"]].get(f"recall_at_{k}") or 0 for q in fb)
        print(f"recall@{k} hits: engine {e:.0f}/45, baseline {s:.0f}/45")

    reached = [q for q in fb if q["retrieved_top20"]]
    in_doc = hit = 0
    for q in reached:
        doc = gold[q["id"]]["doc_name"]
        pages = {c.split("#")[1] for c in gold_chunks[q["id"]]}
        from_doc = [c for c in q["retrieved_top20"] if c.startswith(f"fb:{doc}#")]
        in_doc += bool(from_doc)
        hit += any(c.split("#")[1] in pages for c in from_doc)
    print(f"engine reached retrieval {len(reached)}/45; any chunk from the gold document {in_doc};")
    print(f"  gold page hit {hit}; max chunks shown {max(len(q['retrieved_top20']) for q in fb)}")
    base_doc = sum(
        any(c.startswith(f"fb:{gold[q['id']]['doc_name']}#") for c in b[q["id"]]["retrieved_top20"])
        for q in fb
    )
    print(f"baseline: any chunk from the gold document {base_doc}/45")
    print("dev source documents:", dict(collections.Counter(doctype(gold[q["id"]]["doc_name"]) for q in fb)))

    e_hit = [q for q in fb if (q.get("recall_at_5") or 0) > 0]
    b_hit = [q for q in fb if (b[q["id"]].get("recall_at_10") or 0) > 0]
    print("given a gold-page hit: engine", dict(collections.Counter(outcome(q) for q in e_hit)))
    print("                     baseline", dict(collections.Counter(outcome(b[q["id"]]) for q in b_hit)))
    lost = sorted(q["id"] for q in fb if b[q["id"]]["correct"] and not q["correct"])
    won = sorted(q["id"] for q in fb if q["correct"] and not b[q["id"]]["correct"])
    print("baseline right, engine not:", lost)
    print("engine right, baseline not:", won)

    print("\n== oracle company + year filters, FinanceBench dev (hit@8)")
    for row in json.loads(ORACLE.read_text())["rows"]:
        print(f"  {row['name']:<28} {row['sets']['financebench']['recall_at_8']:.3f}")

    print("\n== narrative dev")
    nar = [q for q in eng["per_question"] if q["set"] == "narrative"]
    bn = {q["id"]: q for q in json.loads(BASE_NAR.read_text())["per_question"]}
    print("engine refused", sum(q["refused"] for q in nar), "of", len(nar),
          "| coverage 1.0:", sum(q["coverage"] == 1 for q in nar),
          "| baseline refused", sum(bn[q["id"]]["refused"] for q in nar))

    print("\n== hand-assigned categories (dev_miss_categories.csv)")
    rows = list(csv.DictReader(CATS.open()))
    for name in ("financebench", "narrative"):
        sub = [r for r in rows if r["set"] == name]
        print(f"  {name} ({len(sub)}):", dict(collections.Counter(r["category"] for r in sub)))
    fbr = [r for r in rows if r["set"] == "financebench"]
    print("  catalog-addressable:", sum(r["catalog_addressable"] == "yes" for r in fbr),
          "| gold figure already in the answer text:", sum(r["gold_in_answer_text"] == "yes" for r in fbr))
    print("  front_end subcauses:", dict(collections.Counter(
        r["subcause"].split(";")[0].split("(")[0].strip() for r in fbr if r["category"] == "front_end")))

    v = json.loads(VERIFIER.read_text())
    arm = v["arms"]["engine_plus_verifier"]
    print("\n== verifier dev ablation (staged, not committed)")
    print("  numeric accuracy with verifier:", arm["numeric_accuracy"]["count"], "/", arm["numeric_accuracy"]["n"])
    print("  false refusal:", v["arms"]["engine"]["answerable_false_refusal"]["count"], "->",
          arm["answerable_false_refusal"]["count"], "of", arm["answerable_false_refusal"]["n"])


    if args.new:
        new_run_report(json.loads(args.new.read_text()), gold, gold_chunks, eng)


if __name__ == "__main__":
    main()
