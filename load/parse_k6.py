"""Collect the per-rate k6 summaries of one test into ``load/results/<test>.json`` (M8 3.7).

    python -m load.parse_k6 --test T8a --p99-ms 150 --max-error-rate 0.01 \\
        --generator "CloudShell us-east-2" [--raw load/results/raw] [--out load/results]

Input: the small JSON each script writes in ``handleSummary`` (``load/lib.js``). Output: one entry
per run and ``max_passing_rate``, the highest target rate whose run met every threshold given on
the command line AND kept up (no dropped iterations, achieved rate within 5% of the target). A
threshold not given is recorded as null and is not judged; with no run that passes,
``max_passing_rate`` is the string ``NOT MEASURED``. Nothing here estimates a number: every figure
is copied from a k6 summary.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

NOT_MEASURED = "NOT MEASURED"


def judge(run: dict[str, Any], p99_ms: float | None, p95_ms: float | None, max_err: float) -> bool:
    lat = run["latency_ms"]
    target = run.get("target_rate")
    if (run.get("error_rate") or 0) >= max_err or run.get("dropped_iterations", 0) > 0:
        return False
    if target and run["achieved_rps"] < 0.95 * target:
        return False  # the generator or the server did not sustain the rate
    if p99_ms is not None and lat["p99"] >= p99_ms:
        return False
    return not (p95_ms is not None and lat["p95"] > p95_ms)


def collect(
    test: str,
    raw_dir: Path,
    *,
    p99_ms: float | None = None,
    p95_ms: float | None = None,
    max_error_rate: float = 0.01,
    generator: str = NOT_MEASURED,
) -> dict[str, Any]:
    runs: list[dict[str, Any]] = []
    for path in sorted(raw_dir.glob(f"{test}*.json")):
        raw = json.loads(path.read_text())
        if raw.get("test") != test:
            continue
        lat = raw["latency_ms"]
        runs.append(
            {
                "file": path.name,
                "stub": raw["stub"],
                "target_rate": raw["target_rate"],
                "achieved_rps": raw["achieved_rps"],
                "requests": raw["requests"],
                "error_rate": raw["error_rate"],
                "dropped_iterations": raw["dropped_iterations"],
                "latency_ms": {k: lat[k] for k in ("p50", "p95", "p99", "max")},
                "meets_thresholds": judge(raw, p99_ms, p95_ms, max_error_rate),
            }
        )
    runs.sort(key=lambda r: (r["target_rate"] is None, r["target_rate"] or 0))
    passing = [r["target_rate"] for r in runs if r["meets_thresholds"] and r["target_rate"]]
    return {
        "test": test,
        "generator": generator,
        "thresholds": {"p99_ms": p99_ms, "p95_ms": p95_ms, "max_error_rate": max_error_rate},
        "runs": runs,
        "max_passing_rate": max(passing) if passing else NOT_MEASURED,
        "source": "k6 handleSummary files in " + str(raw_dir),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", required=True, help="T8a, T8b, T8c or T7_live")
    ap.add_argument("--raw", default="load/results/raw")
    ap.add_argument("--out", default="load/results")
    ap.add_argument("--p99-ms", type=float, default=None)
    ap.add_argument("--p95-ms", type=float, default=None)
    ap.add_argument("--max-error-rate", type=float, default=0.01)
    ap.add_argument(
        "--generator", default=NOT_MEASURED, help="where k6 ran, e.g. 'CloudShell us-east-2'"
    )
    args = ap.parse_args(argv)
    result = collect(
        args.test, Path(args.raw), p99_ms=args.p99_ms, p95_ms=args.p95_ms,
        max_error_rate=args.max_error_rate, generator=args.generator,
    )  # fmt: skip
    if not result["runs"]:
        print(f"no k6 summaries for {args.test} in {args.raw}")
        return 1
    out = Path(args.out) / f"{args.test}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(f"wrote {out}: max_passing_rate = {result['max_passing_rate']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
