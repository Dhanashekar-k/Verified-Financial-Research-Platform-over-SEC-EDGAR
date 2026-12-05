"""T10: how long from the SEC accepting a filing to it being searchable.

    uv run python -m pipelines.ingest.freshness --source s3://<lake-bucket> [--out-dir DIR]
    make freshness-report SOURCE=s3://<lake-bucket>

Reads every `ingest/log/{accession}.json` under SOURCE (an `s3://bucket` or a local directory),
takes `searchable_at - accepted_at` of the accessions that have both, and writes p50, p95 and max
in hours, overall and per day of acceptance (UTC), to `<out-dir>/<date>_freshness.json` (default
`eval/results/ingest`). Percentiles are
nearest-rank (the smallest value with at least p percent of the sample at or below it), so with
fewer than 20 filings in a day p95 equals the maximum; the file says so.

With no measured filing it writes `status: "NOT MEASURED"` and no numbers (Hard rule 1). A filing
that never became searchable is counted as `n_pending` or `n_failed`, never given a lag.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from pipelines.common.ingest_models import IngestLogRecord, as_utc, utcnow
from pipelines.ingest.storage import Storage, open_storage

METHOD = (
    "lag = searchable_at - accepted_at (UTC); accepted_at is the SEC acceptance time; percentiles "
    "are nearest-rank; with fewer than 20 samples p95 equals the maximum"
)
LOG_PREFIX = "ingest/log/"
DAY_HOURS = 24.0


def nearest_rank(sorted_values: list[float], percent: float) -> float:
    rank = max(1, math.ceil(percent / 100 * len(sorted_values)))
    return sorted_values[rank - 1]


def _stats(lags_h: list[float]) -> dict[str, float | int]:
    ordered = sorted(lags_h)
    return {
        "n": len(ordered),
        "p50_hours": round(nearest_rank(ordered, 50), 3),
        "p95_hours": round(nearest_rank(ordered, 95), 3),
        "max_hours": round(ordered[-1], 3),
    }


def read_records(storage: Storage) -> list[IngestLogRecord]:
    return [
        IngestLogRecord.model_validate_json(storage.get(k))
        for k in storage.list_keys(LOG_PREFIX)
        if k.endswith(".json")
    ]


def compute(records: list[IngestLogRecord]) -> dict[str, Any]:
    lags: dict[date, list[float]] = defaultdict(list)
    over: list[dict[str, Any]] = []
    for r in records:
        if r.accepted_at is None or r.searchable_at is None:
            continue
        hours = (as_utc(r.searchable_at) - as_utc(r.accepted_at)).total_seconds() / 3600
        lags[as_utc(r.accepted_at).date()].append(hours)
        if hours > DAY_HOURS:
            over.append({"accession": r.accession, "form": r.form, "lag_hours": round(hours, 3)})
    counts = {
        "n_accessions": len(records),
        "n_searchable": sum(r.searchable_at is not None for r in records),
        "n_failed": sum(r.status == "failed" for r in records),
        "n_pending": sum(r.searchable_at is None and r.status != "failed" for r in records),
        "n_facts_missing": sum(r.facts_missing for r in records),
    }
    measured = [h for hs in lags.values() for h in hs]
    if not measured:
        return {
            "status": "NOT MEASURED",
            "reason": "no accession has both accepted_at and searchable_at yet",
            "method": METHOD,
            **counts,
        }
    return {
        "status": "MEASURED",
        "method": METHOD,
        **counts,
        "overall": _stats(measured),
        "by_day": {d.isoformat(): _stats(hs) for d, hs in sorted(lags.items())},
        "over_24h": sorted(over, key=lambda o: -o["lag_hours"]),
        "n_days": len(lags),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", required=True, help="s3://<lake-bucket> or a local directory")
    parser.add_argument("--out-dir", default="eval/results/ingest")
    args = parser.parse_args(argv)

    now = utcnow()
    report = {
        "generated_at": now.isoformat(),
        "source": args.source,
        **compute(read_records(open_storage(args.source))),
    }
    out = Path(args.out_dir) / f"{now.date().isoformat()}_freshness.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if report["status"] == "NOT MEASURED":
        print(f"NOT MEASURED: {report['reason']} ({out})")
    else:
        o = report["overall"]
        print(
            f"n={o['n']} p50={o['p50_hours']} h p95={o['p95_hours']} h max={o['max_hours']} h "
            f"over 24 h: {len(report['over_24h'])} ({out})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
