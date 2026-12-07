"""Markdown tables for docs/review/14_sprint_c_part2b.md, from the rescored result files only.
Per family and system: correct / wrong / abstained / errors-or-not-applicable, and "right" (the
harness's own `correct` flag, which also counts an abstention on F1 to F3 where stating no value is the
right answer).  `uv run python docs/review/report_tables_part2b.py > /tmp/tables.md`"""
from __future__ import annotations

import collections
import json
from pathlib import Path

T = json.loads(Path("eval/results/sprint_c_part2b/tables.json").read_text())
R = Path("eval/results/sprint_c_part2b/rescored")
RES = Path("eval/results")
FILES = {k: (R / v["file"] if not v["file"].startswith("..") else RES / v["file"].removeprefix("../../")) for k, v in T.items()}
for k in ("B0", "B1"):
    FILES[k] = {"analyst": FILES[k], "fb": RES / T[k]["financebench_file"]}
SYS = ["B0", "B1", "engine", "engine+verifier", "engine_noscope", "engine_nocalc", "engine_nosql"]
FAMS = [("analyst_a", "A single value"), ("analyst_b", "B change over time"), ("analyst_c", "C ratio"), ("analyst_d", "D compare, rank"), ("analyst_e", "E text (E2 only)"), ("analyst_f", "F edge cases"), ("analyst_g", "G conversations (turns)"), ("financebench", "FinanceBench dev")]


def load(system: str, fam: str):
    f = FILES[system]
    if isinstance(f, dict):
        f = f["fb"] if fam == "financebench" else f["analyst"]
    return json.loads(Path(f).read_text())


def cell(system: str, fam: str) -> str:
    d = load(system, fam)
    c: collections.Counter[str] = collections.Counter()
    right = 0
    n = 0
    for q in d["per_question"]:
        if q["set"] != fam:
            continue
        n += 1
        if "not_applicable" in (q.get("scores") or {}) or (system == "B1" and q.get("state") is None and not q.get("error")):
            c["n/a"] += 1
        elif q.get("error"):
            c["err"] += 1
        else:
            c[q["state"]] += 1
        right += bool(q.get("correct"))
    extra = "".join(f" {k} {c[k]}" for k in ("err", "n/a") if c[k])
    return f"{c['correct']} / {c['wrong']} / {c['abstained']}{(' +' + extra.strip()) if extra else ''}"


print("| family (dev n) | " + " | ".join(SYS) + " |")
print("|---|" + "---|" * len(SYS))
for fam, label in FAMS:
    n = sum(1 for q in load("engine", fam)["per_question"] if q["set"] == fam)
    print(f"| {label} ({n}) | " + " | ".join(cell(s, fam) for s in SYS) + " |")
