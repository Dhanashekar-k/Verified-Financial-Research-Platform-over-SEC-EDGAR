"""Sprint C part 2b: per-family correct / wrong / abstained tables from result files only (no model calls).

uv run python docs/review/tables_part2b.py --out eval/results/sprint_c_part2b/tables.json
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

D = Path("eval/results/sprint_c_part2b/rescored")
FILES = {
    "B0": "2026-12-07T01-31-00Z_b0-0.2.0_haiku.json",
    "B1": "2026-12-07T01-29-44Z_b1-0.1.0_haiku.json",
    "engine": "2026-12-07T01-28-56Z_engine-0.7.0_haiku.json",
    "engine+verifier": "2026-12-07T01-33-22Z_engine-0.7.0_haiku_verifier.json",
    "engine_noscope": "2026-12-07T01-31-56Z_engine_noscope-0.7.0_haiku.json",
    "engine_nocalc": "2026-12-07T01-33-08Z_engine_nocalc-0.7.0_haiku.json",
    "engine_nosql": "../../2026-12-07T02-21-22Z_engine_nosql-0.7.0_haiku.json",  # batch run, already the fixed scorer
}
# FinanceBench rows for B0 and B1 come from the 2026-12-05 runs: they hold the retried rows (output cap 8,192)
FB_FILES = {
    "B0": "../../2026-12-05T21-24-31Z_b0-0.2.0_haiku.json",
    "B1": "../../2026-12-05T21-22-12Z_longctx-0.1.0_haiku.json",
}
SETS = [
    "analyst_a",
    "analyst_b",
    "analyst_c",
    "analyst_d",
    "analyst_e",
    "analyst_f",
    "analyst_g",
    "financebench",
]


def counts(path: Path) -> dict[str, dict[str, int]]:
    d = json.loads(path.read_text())
    c: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    for q in d["per_question"]:
        if "not_applicable" in (q.get("scores") or {}):
            key = "n/a"
        elif q.get("error"):
            key = "error"
        else:
            key = q.get("state") or "unscored"
        c[q["set"]][key] += 1
    return {s: dict(v) for s, v in c.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    out: dict[str, dict] = {}
    for name, f in FILES.items():
        out[name] = {"file": f, "cost_usd_of_original_run": None, "sets": counts(D / f)}
    for name, f in FB_FILES.items():
        out[name]["sets"]["financebench"] = counts(D / f)["financebench"]
        out[name]["financebench_file"] = f.removeprefix("../../")
    for name, v in out.items():
        print(name, v["file"])
        for s in SETS:
            if s in v["sets"]:
                print("   ", s, v["sets"][s])
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1))


main()
