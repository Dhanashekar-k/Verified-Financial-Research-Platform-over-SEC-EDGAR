"""Write ``eval/smoke/smoke60.txt``: 60 question ids drawn with a fixed seed from the ids already
in the stored engine test result (P1-B00.5). Read-only on the results; no model call.

    python3 planning/v2/tools/make_smoke60.py            # prints the file
    python3 planning/v2/tools/make_smoke60.py --write    # writes eval/smoke/smoke60.txt

Quotas (sum 60) cover every set the test run scored, so a replay exercises each judge and route
once: the packet said "ten per family where families allow"; ten each would have used all 60 on
families A-F and left out FinanceBench, the narrative and unanswerable sets and the conversations.
That reading is recorded in the report. Family G is drawn by conversation (all turns of a drawn
conversation are run, so 4 conversations are about 10 items).
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SOURCE = "eval/results/test/2026-12-08T01-21-56Z_engine-0.7.0_haiku.json"
SEED = 13
QUOTAS = {
    "analyst_a": 5,
    "analyst_b": 5,
    "analyst_c": 6,
    "analyst_d": 6,
    "analyst_e": 4,
    "analyst_f": 6,
    "analyst_g": 4,  # conversations, not turns
    "financebench": 8,
    "numeric": 6,
    "narrative": 5,
    "unanswerable": 5,
}


def draw() -> dict[str, list[str]]:
    result = json.loads((REPO / SOURCE).read_text())
    by_set: dict[str, list[str]] = {}
    for q in result["per_question"]:
        if q.get("split") != "test":
            continue
        qid = q["id"].split("#")[0] if q["set"] == "analyst_g" else q["id"]
        by_set.setdefault(q["set"], [])
        if qid not in by_set[q["set"]]:
            by_set[q["set"]].append(qid)
    out: dict[str, list[str]] = {}
    for name, n in QUOTAS.items():
        pool = sorted(by_set[name])
        if len(pool) < n:
            raise SystemExit(f"{name}: only {len(pool)} ids, quota {n}")
        out[name] = sorted(random.Random(f"{SEED}|{name}").sample(pool, n))
    return out


def render() -> str:
    drawn = draw()
    total = sum(len(v) for v in drawn.values())
    lines = [
        "# smoke60: ids for a replay smoke test (P1-B00.5). One id per line; # lines are comments.",
        f"# Drawn by planning/v2/tools/make_smoke60.py, seed {SEED}, from {SOURCE}",
        "# (test split rows only). Family G is listed by conversation id: every turn runs.",
        f"# {total} ids: " + ", ".join(f"{k} {len(v)}" for k, v in drawn.items()),
        "# Use: python -m eval.run --system engine --sets analyst,financebench,numeric,narrative,"
        "unanswerable --split test --mode replay --ids-file eval/smoke/smoke60.txt",
    ]
    for name, ids in drawn.items():
        lines.append(f"# {name}")
        lines.extend(ids)
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    text = render()
    if args.write:
        (REPO / "eval/smoke/smoke60.txt").write_text(text)
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
