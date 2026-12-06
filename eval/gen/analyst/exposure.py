"""Which draft rows still rest on a value the total-for-the-concept rule refuses or changes?

``audit.py`` (ADR-092) builds an audited value book. This reads a drafts directory and lists every
row that cites a fact under a REFUSED value (the whole company-year is not used any more) or under a
CORRECTED value (current debt became a sum) without citing all the facts of the corrected value.
Rows already fixed cite the sum's parts, so they do not appear. Read-only: one DB read, no writes
except the optional ``--out`` JSON.

    PYTHONPATH=. uv run python -m eval.gen.analyst.exposure --dsn "$EDGARQA_SERVING_DSN" \
        --drafts eval/sets/drafts/analyst_v2 --out /tmp/exposure.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from eval.gen.analyst.audit import AuditLog, audit_book
from eval.gen.analyst.book import ValueBook, build_book
from eval.gen.analyst.source import FactSource, PostgresFactSource

FAMILIES = "abcdefg"


def cited_fact_ids(row: dict[str, Any]) -> set[int]:
    """Every fact id a row cites: its own ``gold_fact_ids`` and those of each conversation turn."""
    ids = {int(i) for i in row.get("gold_fact_ids") or []}
    for turn in row.get("turns") or []:
        ids |= {int(i) for i in turn.get("gold_fact_ids") or []}
    return ids


def stale_values(
    book: ValueBook, audited: ValueBook, log: AuditLog
) -> dict[int, tuple[str, str, frozenset[int]]]:
    """fact id of the old value's chain fact -> (metric, action, the fact ids a fixed row cites).
    A refused value has no fixed row (empty set); a corrected one needs all of its new inputs."""
    out: dict[int, tuple[str, str, frozenset[int]]] = {}
    for key, entry in log.entries.items():
        if entry["action"] not in ("removed", "corrected"):
            continue
        needed = (
            frozenset(i.fact.fact_id for i in audited.values[key].inputs)
            if entry["action"] == "corrected"
            else frozenset()
        )
        for inp in book.values[key].inputs:
            out[inp.fact.fact_id] = (key[0], entry["action"], needed)
    return out


def touches(
    cited: set[int], stale: dict[int, tuple[str, str, frozenset[int]]]
) -> list[tuple[str, str]]:
    """The (metric, action) pairs through which ``cited`` rests on a refused or corrected value;
    a corrected value is fixed once every one of its new input facts is cited."""
    return sorted(
        {
            (metric, action)
            for fid in cited
            if fid in stale
            for metric, action, needed in [stale[fid]]
            if action == "removed" or not needed <= cited
        }
    )


def exposed_rows(
    rows: list[dict[str, Any]], stale: dict[int, tuple[str, str, frozenset[int]]]
) -> list[dict[str, Any]]:
    hits = []
    for row in rows:
        cited = cited_fact_ids(row)
        why = touches(cited, stale)
        if why:
            hits.append({"id": row["id"], "family": row["id"].split("-")[1][0], "why": why})
    return hits


def run(source: FactSource, drafts: Path) -> dict[str, Any]:
    book = build_book(source)
    audited, log = audit_book(book, source)
    stale = stale_values(book, audited, log)
    by_family: dict[str, list[dict[str, Any]]] = {}
    for fam in FAMILIES:
        path = drafts / f"family_{fam}.jsonl"
        rows = [json.loads(ln) for ln in path.read_text().splitlines() if ln.strip()]
        by_family[fam] = exposed_rows(rows, stale)
    return {
        "facts_under_a_refused_or_corrected_value": len(stale),
        "book": log.count(),
        "rows": by_family,
        "n_rows": sum(len(v) for v in by_family.values()),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dsn", required=True)
    ap.add_argument("--drafts", type=Path, default=Path("eval/sets/drafts/analyst_v2"))
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    result = run(PostgresFactSource(args.dsn), args.drafts)
    for fam, hits in result["rows"].items():
        print(fam, len(hits), [h["id"] for h in hits])
    print("rows:", result["n_rows"])
    if args.out:
        args.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
