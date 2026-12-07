"""Before and after of the {rN} fix (ADR-100): per arm and family, from result files only.

    python docs/review/report_rescore_v2.py > \
        eval/results/sprint_c_part2b/rescored_v2/before_after.md

Three columns per cell, each "correct / wrong / abstained":

- before: the recorded replay (old text, old scorer);
- rule only: the same old text with the new scorer rule applied (an answer whose rendered text
  still holds an unfilled ``{letters digits}`` placeholder is wrong, for scorers that read claim
  values: analyst A to D, F except F4, G, and the legacy numeric set). It says what the leak had
  been worth to the score and uses no new run;
- after: the fix and the rule, replayed from the cassettes at $0 (``rescored_v2``).

Also writes ``before_after.json`` next to the markdown.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

P = Path("eval/results/sprint_c_part2b")
STRAY = re.compile(r"\{[A-Za-z]+\d+\}")
RESCORED = P / "rescored"
V2 = P / "rescored_v2"
ARMS = {  # arm -> (before file prefix directory, signature to find the after file)
    "B0": ("b0", None),
    "B1": ("b1", None),
    "engine": ("engine", "off"),
    "engine+verifier": ("engine", "on"),
    "engine_noscope": ("engine_noscope", "off"),
    "engine_nocalc": ("engine_nocalc", "off"),
    "engine_nosql": ("engine_nosql", "off"),
    "longctx (FinanceBench)": ("longctx", None),
}
FAMILIES = ["analyst_a", "analyst_b", "analyst_c", "analyst_d", "analyst_e", "analyst_f",
            "analyst_g", "financebench", "numeric", "narrative", "unanswerable"]  # fmt: skip


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def find(directory: Path, system: str, verifier: str | None, router: str | None = None) -> Path:
    hits = []
    for f in sorted(directory.glob("*.json")):
        if f.name.startswith("before_after"):
            continue
        c = load(f)["config"]
        if c["system"] != system:
            continue
        if verifier is not None and c.get("verifier") != verifier:
            continue
        if router is not None and c.get("router") != router:
            continue
        hits.append(f)
    if not hits:
        raise SystemExit(f"no {system} verifier={verifier} router={router} in {directory}")
    return hits[-1]


def reads_claims(q: dict[str, Any]) -> bool:
    """Whether the scorer of this row reads claim values (the new rule applies)."""
    if q["set"] in ("analyst_e", "financebench", "narrative", "unanswerable"):
        return False
    return not q["id"].startswith("av2-F4")


def state(q: dict[str, Any]) -> str:
    if q.get("error"):
        return "err"  # a system failure, not an abstention
    if q.get("state") is None and q.get("correct") is None:
        return "n/a"  # not applicable to this system (B1 holds one filing)
    return q.get("state") or ("correct" if q.get("correct") else "wrong")


def tally(rows: list[dict[str, Any]], *, rule: bool) -> dict[str, Counter[str]]:
    out: dict[str, Counter[str]] = {}
    for q in rows:
        s = state(q)
        if s == "answered":
            s = "answered"
        elif rule and reads_claims(q) and STRAY.search(q.get("answer_markdown") or ""):
            s = "wrong"
        out.setdefault(q["set"], Counter())[s] += 1
    return out


def cell(c: Counter[str] | None) -> str:
    if not c:
        return "-"
    if c.get("answered"):
        return f"{c['answered']} answered"
    extra = "".join(f" +{k} {c[k]}" for k in ("err", "n/a") if c.get(k))
    return f"{c['correct']} / {c['wrong']} / {c['abstained']}{extra}"


def main() -> None:
    lines: list[str] = []
    data: dict[str, Any] = {}
    leaks: dict[str, list[int]] = {}

    def section(title: str, before: Path, after: Path) -> None:
        b, a = load(before)["per_question"], load(after)["per_question"]
        tb, tr, ta = tally(b, rule=False), tally(b, rule=True), tally(a, rule=True)
        leaks[title] = [
            sum(bool(STRAY.search(q.get("answer_markdown") or "")) for q in b),
            sum(bool(STRAY.search(q.get("answer_markdown") or "")) for q in a),
        ]
        data[title] = {
            "before_file": str(before),
            "after_file": str(after),
            "answers_with_a_placeholder": {"before": leaks[title][0], "after": leaks[title][1]},
            "families": {
                f: {"before": dict(tb.get(f, {})), "rule_only": dict(tr.get(f, {})),
                    "after": dict(ta.get(f, {}))}
                for f in FAMILIES if f in tb or f in ta
            },
        }  # fmt: skip
        lines.append(f"\n### {title}\n")
        lines.append(f"`{before.name}` -> `{after.name}`; answers with a placeholder: "
                     f"{leaks[title][0]} before, {leaks[title][1]} after.\n")  # fmt: skip
        lines.append("| set | before | rule only | after |\n|---|---|---|---|")
        for f in FAMILIES:
            if f in tb or f in ta:
                lines.append(f"| {f} | {cell(tb.get(f))} | {cell(tr.get(f))} | {cell(ta.get(f))} |")

    lines.append("# {rN} fix: before and after (correct / wrong / abstained, dev)")
    for arm, (system, verifier) in ARMS.items():
        section(
            arm,
            find(RESCORED, system, verifier) if system != "engine_nosql"
            else find(Path("eval/results"), system, verifier),
            find(V2, system, verifier),
        )  # fmt: skip
    routers = ["planner", "onnx+llm@0.5", "onnx+llm@0.6", "onnx+llm@0.7", "onnx+llm@0.8",
               "onnx+llm@0.9", "onnx+llm@0.95"]  # fmt: skip
    for r in routers:
        tau_dirs = [d for d in (P / "tau_all",) if d.exists()]
        section(
            f"engine, legacy dev sets, router {r}",
            find(tau_dirs[0], "engine", "off", r),
            find(V2 / "tau", "engine", "off", r),
        )
    print("\n".join(lines))
    (V2 / "before_after.json").write_text(json.dumps(data, indent=1) + "\n")


if __name__ == "__main__":
    main()
