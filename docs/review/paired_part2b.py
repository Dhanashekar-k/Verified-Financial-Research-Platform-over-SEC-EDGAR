"""Sprint C part 2b: paired bootstrap (10,000 resamples, seed 13, per-row 0/1) between arms, from
the rescored result files only. Rows an arm errored on or did not apply to count as not answered
(not correct, not wrong) for that arm, so every comparison is over the same rows.

    uv run python docs/review/paired_part2b.py --out eval/results/sprint_c_part2b/paired.json
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

D = Path("eval/results/sprint_c_part2b/rescored")
R = Path("eval/results")
ENG = "2026-12-07T01-28-56Z_engine-0.7.0_haiku.json"
VER = "2026-12-07T01-33-22Z_engine-0.7.0_haiku_verifier.json"
NOS = "2026-12-07T01-31-56Z_engine_noscope-0.7.0_haiku.json"
NOC = "2026-12-07T01-33-08Z_engine_nocalc-0.7.0_haiku.json"
B0 = "2026-12-07T01-31-00Z_b0-0.2.0_haiku.json"
B0_FB = "2026-12-05T21-24-31Z_b0-0.2.0_haiku.json"  # the FinanceBench B0 with its retried rows
ANALYST = [
    "analyst_a",
    "analyst_b",
    "analyst_c",
    "analyst_d",
    "analyst_e",
    "analyst_f",
    "analyst_g",
]


def states(path: Path, sets: list[str]) -> dict[str, str]:
    d = json.loads(path.read_text())
    return {q["id"]: (q.get("state") or "none") for q in d["per_question"] if q["set"] in sets}


def paired(
    a: dict[str, str], b: dict[str, str], what: str, n: int = 10_000, seed: int = 13
) -> dict:
    ids = sorted(set(a) & set(b))
    x = [int(a[i] == what) for i in ids]
    y = [int(b[i] == what) for i in ids]
    diffs = [p - q for p, q in zip(x, y, strict=True)]
    rng = random.Random(seed)
    boots = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(n))
    return {
        "n": len(ids),
        "a": sum(x),
        "b": sum(y),
        "diff": round(sum(diffs) / len(diffs), 4),
        "ci95": [round(boots[int(0.025 * n)], 4), round(boots[int(0.975 * n)], 4)],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    out: dict = {}
    for scope, sets, files in (
        (
            "analyst_v2 dev (A to G)",
            ANALYST,
            {
                "engine": D / ENG,
                "ver": D / VER,
                "noscope": D / NOS,
                "nocalc": D / NOC,
                "b0": D / B0,
            },
        ),
        (
            "FinanceBench dev",
            ["financebench"],
            {
                "engine": D / ENG,
                "ver": D / VER,
                "noscope": D / NOS,
                "nocalc": D / NOC,
                "b0": R / B0_FB,
            },
        ),
    ):
        st = {k: states(p, sets) for k, p in files.items()}
        out[scope] = {}
        for name, (a, b) in {
            "engine minus engine_noscope (scope)": ("engine", "noscope"),
            "engine+verifier minus engine": ("ver", "engine"),
            "engine minus engine_nocalc": ("engine", "nocalc"),
            "engine minus B0": ("engine", "b0"),
        }.items():
            out[scope][name] = {w: paired(st[a], st[b], w) for w in ("correct", "wrong")}
    for scope, v in out.items():
        print(scope)
        for name, r in v.items():
            print(
                "  ",
                name,
                "correct",
                r["correct"]["a"],
                r["correct"]["b"],
                r["correct"]["diff"],
                r["correct"]["ci95"],
                "| wrong",
                r["wrong"]["a"],
                r["wrong"]["b"],
                r["wrong"]["diff"],
                r["wrong"]["ci95"],
                "n",
                r["correct"]["n"],
            )
    a = ap.parse_args()
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1))


main()
