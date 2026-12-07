"""Before/after tables for docs/review/17_sprint_u_round2.md, from result files only.
Per family: correct / wrong / abstained (plus errors), then every question whose state moved, and
the pre-registered rule against the existing B0.  `uv run python docs/review/report_tables_sprint_u2.py`
"""

from __future__ import annotations

import collections
import json
from pathlib import Path

R = Path("eval/results")
OLD = R / "sprint_u_round2/rescored"
BEFORE = OLD / "2026-12-07T14-38-46Z_engine-0.7.0_haiku.json"  # the v0.3.0 answers, today's scorer
AFTER = next((R / "sprint_u_round2b").glob("*_engine-0.7.0_haiku.json"))
B0 = OLD / "2026-12-07T14-34-14Z_b0-0.2.0_haiku.json"
B1 = OLD / "2026-12-07T14-34-57Z_b1-0.1.0_haiku.json"
B0_FB = R / "2026-12-05T21-24-31Z_b0-0.2.0_haiku.json"
FAMS = ["analyst_a", "analyst_b", "analyst_c", "analyst_d", "analyst_e", "analyst_f",
        "analyst_g", "financebench"]  # fmt: skip


def rows(path: Path) -> dict[str, dict]:
    return {q["id"]: q for q in json.loads(path.read_text())["per_question"]}


def state(q: dict) -> str:
    if "not_applicable" in (q.get("scores") or {}):
        return "n/a"
    return "err" if q.get("error") else str(q.get("state"))


def counts(table: dict[str, dict], fam: str) -> str:
    found = [state(q) for q in table.values() if q["set"] == fam]
    if not found:
        return "-"
    c = collections.Counter(found)
    extra = "".join(f" +{k} {c[k]}" for k in ("err", "n/a", "None") if c[k])
    return f"{c['correct']} / {c['wrong']} / {c['abstained']}{extra}"


before, after, b0, b1 = rows(BEFORE), rows(AFTER), rows(B0), rows(B1)
b0_fb = rows(B0_FB)
assert before.keys() == after.keys()
print(f"after file: {AFTER}")
print("| family (dev n) | engine before | engine after | B0 | B1 |\n|---|---|---|---|---|")
for fam in FAMS:
    n = sum(q["set"] == fam for q in after.values())
    zero = counts(b0_fb if fam == "financebench" else b0, fam)
    print(
        f"| {fam} ({n}) | {counts(before, fam)} | {counts(after, fam)} | {zero} "
        f"| {counts(b1, fam)} |"
    )
total = {name: collections.Counter(map(state, t.values())) for name, t in
         (("before", before), ("after", after))}  # fmt: skip
print("totals:", {k: dict(v) for k, v in total.items()})
print("\nmoved:")
for qid, b in before.items():
    a = after[qid]
    if state(a) != state(b):
        same = b.get("answer_markdown") == a.get("answer_markdown")
        print(f"  {qid}: {state(b)} -> {state(a)}{'  (same answer text)' if same else ''}")
