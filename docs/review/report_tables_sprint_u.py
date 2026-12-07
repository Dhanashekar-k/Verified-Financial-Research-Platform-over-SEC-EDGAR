"""Before/after tables for docs/review/16_sprint_u_round1.md, from result files only.
Per family: correct / wrong / abstained (plus errors), then every question whose state moved, and
the pre-registered rule against the existing B0.  `uv run python docs/review/report_tables_sprint_u.py`
"""

from __future__ import annotations

import collections
import json
from pathlib import Path

R = Path("eval/results")
OLD = R / "sprint_c_part2b/rescored_v2"
BEFORE = OLD / "2026-12-07T04-35-02Z_engine-0.7.0_haiku.json"
AFTER = R / "sprint_u_round1/2026-12-07T12-36-17Z_engine-0.7.0_haiku.json"
B0_ANALYST = OLD / "2026-12-07T04-58-44Z_b0-0.2.0_haiku.json"
B0_FB = R / "2026-12-05T21-24-31Z_b0-0.2.0_haiku.json"
FAMS = ["analyst_a", "analyst_b", "analyst_c", "analyst_d", "analyst_e", "analyst_f",
        "analyst_g", "financebench"]


def rows(path: Path) -> dict[str, dict]:
    return {q["id"]: q for q in json.loads(path.read_text())["per_question"]}


def state(q: dict) -> str:
    if "not_applicable" in (q.get("scores") or {}):
        return "n/a"
    return "err" if q.get("error") else str(q.get("state"))


def counts(table: dict[str, dict], fam: str) -> str:
    c = collections.Counter(state(q) for q in table.values() if q["set"] == fam)
    extra = "".join(f" +{k} {c[k]}" for k in ("err", "n/a", "None") if c[k])
    return f"{c['correct']} / {c['wrong']} / {c['abstained']}{extra}"


before, after = rows(BEFORE), rows(AFTER)
assert before.keys() == after.keys()
print("| family (dev n) | engine before | engine after |\n|---|---|---|")
for fam in FAMS:
    n = sum(q["set"] == fam for q in after.values())
    print(f"| {fam} ({n}) | {counts(before, fam)} | {counts(after, fam)} |")

print("\nmoved:")
for qid, b in before.items():
    a = after[qid]
    if state(a) != state(b):
        same = b.get("answer_markdown") == a.get("answer_markdown")
        print(f"  {qid}: {state(b)} -> {state(a)}{'  (same answer text)' if same else ''}")

print("\npre-registered rule, FinanceBench dev (more correct and no more wrong than B0):")
print("  B0    ", counts(rows(B0_FB), "financebench"), f"({B0_FB.name})")
print("  engine", counts(after, "financebench"))
print("\nB0 analyst families:")
for fam in FAMS[:-1]:
    print(f"  {fam}: {counts(rows(B0_ANALYST), fam)}")
