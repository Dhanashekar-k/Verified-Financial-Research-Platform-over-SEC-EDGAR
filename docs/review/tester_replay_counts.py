"""Counts for docs/review/17_sprint_u_round2.md from the tester replay. The inputs hold question and
answer text and are git-ignored; only counts are written.
`uv run python docs/review/tester_replay_counts.py`
"""

from __future__ import annotations

import collections
import json
import re
from pathlib import Path

USERS = Path("eval/results/users")
OUT = USERS / "2026-12-07_replay_counts.json"
FIGURE = re.compile(
    r"[-−]?\$\s?[\d,]+(?:\.\d+)?(?:\s?(?:billion|million|trillion))?|[-−]?\d+(?:\.\d+)?%"
)


def lines(name: str) -> list[dict]:
    text = (USERS / f"2026-12-07_{name}.jsonl").read_text()
    return [json.loads(line) for line in text.split("\n") if line]


def figures(text: str) -> set[str]:
    return {f.replace(" ", "").lstrip("-−") for f in FIGURE.findall(text or "")}


def main() -> None:
    before, after = lines("questions"), {r["row"]: r for r in lines("after_questions")}
    labels = {r["row"]: r["label"] for r in lines("triage")}
    table: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for i, b in enumerate(before):
        a, t = after[i], table[labels[i]]
        t["n"] += 1
        t["refused_before"] += bool(b["refused"])
        t["refused_after"] += bool(a["refused"])
        t["errors_after"] += a["error"] is not None
        t["now_answers"] += bool(b["refused"]) and not a["refused"]
        t["now_refuses"] += not b["refused"] and bool(a["refused"])
        if not b["refused"] and not a["refused"]:
            t["figure_in_before_not_after"] += bool(figures(b["answer"]) - figures(a["answer"]))
    total = sum(table.values(), collections.Counter())
    out = {
        "n_questions": len(before),
        "cost_usd": round(sum(r["cost_usd"] for r in after.values()), 4),
        "rows_rerun_after_a_fix": sum(bool(r.get("rerun_after_fix")) for r in after.values()),
        "answers_naming_xbrl": {
            "before_prose": sum("XBRL" in (r["answer"] or "") for r in before),
            "after_prose_and_caveats": sum(
                "XBRL" in r["answer"] + " ".join(r["caveats"]) for r in after.values()
            ),
        },
        "answers_mentioning_a_restatement": {
            "before": sum("restat" in (r["answer"] or "").lower() for r in before),
            "after": sum("restat" in r["answer"].lower() for r in after.values()),
        },
        "by_label": {k: dict(v) for k, v in sorted(table.items())},
        "total": dict(total),
    }
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out["total"]), out["cost_usd"], "->", OUT)


if __name__ == "__main__":
    main()
