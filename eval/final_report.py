"""Test-split tables for Sprint D, from ``eval/results/test/*.json`` only.

    uv run python -m eval.final_report        (also the second half of ``make report``)

Written and committed BEFORE the first test run, so the counting, the pairing and the rule are
fixed before any test number exists. It reads results files and gold-set metadata; it scores
nothing. Writes ``eval/results/test/tables.{md,json}`` and the TEST block of ``docs/results.md``.

Definitions (04_reframe.md, as the dev reports count them):
- every question ends correct, wrong or abstained; a system error is shown apart and counts as
  neither correct nor wrong; a question a system cannot be asked is "n/a" and left out;
- a question whose judge or scorer failed is "unscored" and left out of rates and pairs;
- the pre-registered rule is "more correct and no more wrong than B0", on counts;
- paired bootstrap: 10,000 resamples, seed 13, over the questions both arms were scored on.
"""

from __future__ import annotations

import argparse
import collections
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from eval.stats import bootstrap_ci, paired_bootstrap

RUNS_DIR = Path("eval/results/test")
PAGE = Path("docs/results.md")
KAPPA = Path("eval/results/sprint_c_part2b/judge_kappa_v3_two_label_sets.json")
START, END = "<!-- TEST:START -->", "<!-- TEST:END -->"

ARMS = (
    "B0",
    "B1",
    "engine",
    "engine+verifier",
    "engine_nosql",
    "engine_nocalc",
    "engine_noscope",
    "engine_nowide",
    "engine (Sonnet writer)",
    "engine+router@0.7",
)
FAMILIES = {f"analyst_{x}": f"{x.upper()}" for x in "abcdefg"}
SINGLE_TURN = tuple(f"analyst_{x}" for x in "abcdef")
FAMILY_NAMES = {
    "A": "lookup and period mechanics",
    "B": "change over time",
    "C": "derived ratios",
    "D": "cross-company",
    "E": "text and explanation",
    "F": "robustness",
    "G": "multi-turn, by turn",
}
# table row -> the sets it pools
GROUPS: dict[str, tuple[str, ...]] = {
    **{f"{FAMILIES[s]} {FAMILY_NAMES[FAMILIES[s]]}": (s,) for s in SINGLE_TURN},
    "analyst_v2 A-F (single turn)": SINGLE_TURN,
    "G multi-turn, by turn": ("analyst_g",),
    "analyst_v2 A-G (as the dev reports pool it)": (*SINGLE_TURN, "analyst_g"),
    "numeric (legacy, second look)": ("numeric",),
    "FinanceBench (second look)": ("financebench",),
}
SECOND_LOOK = ("numeric", "financebench", "narrative", "unanswerable")
ABSTAIN_RIGHT = ("F1", "F2", "F3")
SCORED = ("correct", "wrong", "abstained", "error")

Row = dict[str, Any]
Table = dict[str, dict[str, Row]]  # arm -> question id -> per_question row


def arm_of(config: Row) -> str:
    system = str(config["system"])
    if system == "b0":
        return "B0"
    if system in ("b1", "longctx"):  # long context: analyst_v2 and FinanceBench (04_reframe.md)
        return "B1"
    if system != "engine":
        return system
    if config.get("verifier") == "on":
        return "engine+verifier"
    if (config.get("router") or "planner") != "planner":
        return "engine+router@0.7"
    if "sonnet" in str(config.get("composer")):
        return "engine (Sonnet writer)"
    return "engine"


def state(q: Row) -> str:
    if q.get("not_applicable"):
        return "n/a"
    if q.get("judge_error") or q.get("scoring_error"):
        return "unscored"
    if q.get("error"):
        return "error"
    return str(q["state"]) if q.get("state") else "unscored"


def interrupted(runs_dir: Path) -> list[Row]:
    """Partial files of an arm infrastructure stopped: listed and costed, never counted."""
    out = []
    for path in sorted((runs_dir / "interrupted").glob("*.json")):
        doc = json.loads(path.read_text())
        out.append({"file": str(path), "cost_usd": str(doc.get("cost", {}).get("total_usd"))})
    return out


def load(runs_dir: Path) -> tuple[Table, list[Row]]:
    """The one run per arm and question. Two files holding the same question for the same arm is
    refused: an arm runs once, and an interrupted file belongs in ``interrupted/``."""
    table: Table = {}
    runs: list[Row] = []
    found = sorted(runs_dir.glob("*.json")) + sorted((runs_dir / "unpublishable").glob("*.json"))
    for path in found:
        doc = json.loads(path.read_text())
        if "per_question" not in doc or "config" not in doc:  # spend.json and the like
            continue
        if doc["config"].get("split") != "test":
            raise ValueError(f"{path}: split is {doc['config'].get('split')!r}, not test")
        arm = arm_of(doc["config"])
        rows = table.setdefault(arm, {})
        for q in doc["per_question"]:
            if q["id"] in rows:
                raise ValueError(f"{path}: {arm} already has {q['id']} from another run")
            rows[q["id"]] = q
        runs.append(
            {
                "arm": arm,
                "file": str(path),
                "unpublishable": path.parent.name == "unpublishable",
                "git_sha": doc.get("git_sha"),
                "corpus_version": doc.get("corpus_version"),
                "system": doc["config"]["system"],
                "composer": doc["config"].get("composer"),
                "judge": doc["config"].get("judge"),
                "mode": doc["config"].get("mode"),
                "n": len(doc["per_question"]),
                "cost_usd": str(doc.get("cost", {}).get("total_usd")),
            }
        )
    return table, runs


def of_sets(rows: dict[str, Row], sets: Sequence[str]) -> dict[str, Row]:
    return {i: q for i, q in rows.items() if q["set"] in sets}


def counts(rows: dict[str, Row]) -> dict[str, int]:
    c = collections.Counter(state(q) for q in rows.values())
    return {k: c[k] for k in (*SCORED, "n/a", "unscored")} | {"n": len(rows)}


def cell(c: dict[str, int]) -> str:
    if c["n"] == 0 or c["n/a"] == c["n"]:
        return "n/a"
    out = f"{c['correct']} / {c['wrong']} / {c['abstained']}"
    for key, label in (("error", "err"), ("unscored", "unscored"), ("n/a", "n/a")):
        if c[key]:
            out += f" +{label} {c[key]}"
    return out


def paired(a: dict[str, Row], b: dict[str, Row], of: str) -> Row | None:
    """a minus b in the share of questions in state ``of``, over those both were scored on."""
    ids = sorted(i for i in a.keys() & b.keys() if state(a[i]) in SCORED and state(b[i]) in SCORED)
    if not ids:
        return None
    xa = [float(state(a[i]) == of) for i in ids]
    xb = [float(state(b[i]) == of) for i in ids]
    r = paired_bootstrap(xa, xb)
    return {
        "n": r.n,
        "a": int(sum(xa)),
        "b": int(sum(xb)),
        "diff": r.mean_diff,
        "ci95": list(r.ci95),
    }


def rule(a: dict[str, Row], b: dict[str, Row]) -> Row | None:
    """More correct and no more wrong than B0, on the questions both were scored on."""
    right, bad = paired(a, b, "correct"), paired(a, b, "wrong")
    if right is None or bad is None:
        return None
    return {
        "passes": right["a"] > right["b"] and bad["a"] <= bad["b"],
        "correct": right,
        "wrong": bad,
    }


def by_flag_rule(a: dict[str, Row], b: dict[str, Row]) -> Row | None:
    """The same rule when a rightful abstention (F1-F3) counts as correct (the harness's
    ``correct`` flag): shown beside the primary reading so neither is hidden."""
    ids = [i for i in a.keys() & b.keys() if state(a[i]) in SCORED and state(b[i]) in SCORED]
    if not ids:
        return None
    n = {
        k: sum(t[i].get("correct") is True and state(t[i]) != "error" for i in ids)
        for k, t in (("a", a), ("b", b))
    }
    w = {k: sum(state(t[i]) == "wrong" for i in ids) for k, t in (("a", a), ("b", b))}
    return {
        "passes": n["a"] > n["b"] and w["a"] <= w["b"],
        "n": len(ids),
        "correct": [n["a"], n["b"]],
        "wrong": [w["a"], w["b"]],
    }


def rate(c: dict[str, int], rows: dict[str, Row], of: str) -> str:
    """Share of the scored questions in state ``of`` with its bootstrap 95% interval."""
    flags = [float(state(q) == of) for q in rows.values() if state(q) in SCORED]
    if not flags:
        return "-"
    lo, hi = bootstrap_ci(flags)
    return f"{100 * sum(flags) / len(flags):.1f} [{100 * lo:.1f}, {100 * hi:.1f}]"


def answered_precision(c: dict[str, int]) -> str:
    answered = c["correct"] + c["wrong"]
    return "-" if not answered else f"{100 * c['correct'] / answered:.1f}% ({answered})"


def narrative(rows: dict[str, Row]) -> Row:
    cov = [float(q["coverage"]) for q in rows.values() if q.get("coverage") is not None]
    con = [float(q["contradiction"]) for q in rows.values() if q.get("contradiction") is not None]
    return {
        "n": len(rows),
        "coverage": None if not cov else sum(cov) / len(cov),
        "coverage_ci95": None if not cov else list(bootstrap_ci(cov)),
        "coverage_n": len(cov),
        "contradiction": None if not con else sum(con) / len(con),
        "abstained": sum(state(q) == "abstained" for q in rows.values()),
        "errors": sum(state(q) == "error" for q in rows.values()),
    }


def paired_coverage(a: dict[str, Row], b: dict[str, Row]) -> Row | None:
    ids = sorted(
        i
        for i in a.keys() & b.keys()
        if a[i].get("coverage") is not None and b[i].get("coverage") is not None
    )
    if not ids:
        return None
    r = paired_bootstrap(
        [float(a[i]["coverage"]) for i in ids], [float(b[i]["coverage"]) for i in ids]
    )
    return {"n": r.n, "diff": r.mean_diff, "ci95": list(r.ci95)}


def _right(q: Row) -> bool:
    return q.get("correct") is True and state(q) != "error"


def abstain_right(rows: dict[str, Row]) -> Row:
    """Where not stating a value is the right answer: F1-F3 and the unanswerable set. ``right`` is
    the harness's ``correct`` flag; ``wrong`` is the state of an answer that states a value."""
    scored = [q for q in rows.values() if state(q) in SCORED]
    out: Row = {
        "n": len(rows),
        "right": sum(map(_right, scored)),
        "wrong": sum(state(q) == "wrong" for q in scored),
        "errors": sum(state(q) == "error" for q in scored),
    }
    for key, flags in (
        ("right_ci95", [float(_right(q)) for q in scored]),
        ("wrong_ci95", [float(state(q) == "wrong") for q in scored]),
    ):
        out[key] = list(bootstrap_ci(flags)) if flags else None
    return out


def abstain_rule(a: dict[str, Row], b: dict[str, Row]) -> Row | None:
    """The rule where abstaining is right: more right and no more wrong than B0, paired."""
    ids = sorted(i for i in a.keys() & b.keys() if state(a[i]) in SCORED and state(b[i]) in SCORED)
    if not ids:
        return None
    out: Row = {"n": len(ids)}
    for key, flag in (("right", _right), ("wrong", lambda q: state(q) == "wrong")):
        xa, xb = [float(flag(a[i])) for i in ids], [float(flag(b[i])) for i in ids]
        r = paired_bootstrap(xa, xb)
        out[key] = {"a": int(sum(xa)), "b": int(sum(xb)), "diff": r.mean_diff, "ci95": list(r.ci95)}
    out["passes"] = out["right"]["a"] > out["right"]["b"] and out["wrong"]["a"] <= out["wrong"]["b"]
    return out


def subtypes(sets_dir: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for path in sorted((sets_dir / "analyst_v2").glob("family_*.jsonl")):
        for line in path.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                out[row["id"]] = row["subtype"]
    return out


def build(table: Table, runs: list[Row], subtype_of: dict[str, str]) -> Row:
    arms = [a for a in ARMS if a in table]
    out: Row = {"runs": runs, "arms": arms, "groups": {}, "abstain_right": {}}
    for name, sets in GROUPS.items():
        per = {a: of_sets(table[a], sets) for a in arms}
        group: Row = {"counts": {a: counts(per[a]) for a in arms}, "vs_b0": {}, "vs_engine": {}}
        group["rates"] = {
            a: {k: rate(group["counts"][a], per[a], k) for k in ("correct", "wrong", "abstained")}
            for a in arms
        }
        for a in arms:
            if a != "B0" and "B0" in per and per[a]:
                group["vs_b0"][a] = rule(per[a], per["B0"])
            if a not in ("engine", "B0") and "engine" in per and per[a]:
                group["vs_engine"][a] = {
                    k: paired(per[a], per["engine"], k) for k in ("correct", "wrong")
                }
        if "analyst_f" in sets and "B0" in per:
            group["vs_b0_by_flag"] = {a: by_flag_rule(per[a], per["B0"]) for a in arms if a != "B0"}
        out["groups"][name] = group
    out["abstain_vs_b0"] = {}
    for sub, members in (
        *((s, (s,)) for s in ABSTAIN_RIGHT),
        ("F1-F3", ABSTAIN_RIGHT),
        ("unanswerable", ()),
    ):
        per = {
            a: {
                i: q
                for i, q in table[a].items()
                if (subtype_of.get(i) in members if members else q["set"] == "unanswerable")
                and state(q) != "n/a"
            }
            for a in arms
        }
        out["abstain_right"][sub] = {a: abstain_right(per[a]) for a in arms}
        out["abstain_vs_b0"][sub] = {
            a: abstain_rule(per[a], per["B0"]) for a in arms if a != "B0" and "B0" in per
        }
    out["narrative"] = {a: narrative(of_sets(table[a], ("narrative",))) for a in arms}
    out["narrative_vs_b0"] = {
        a: paired_coverage(of_sets(table[a], ("narrative",)), of_sets(table["B0"], ("narrative",)))
        for a in arms
        if a != "B0" and "B0" in table
    }
    return out


def _pp(p: Row | None) -> str:
    if p is None:
        return "-"
    lo, hi = p["ci95"]
    return f"{100 * p['diff']:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]"


def _head(first: str, cols: Sequence[str]) -> list[str]:
    return [f"| {first} | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]


def kappa_line(path: Path = KAPPA) -> str:
    """Both judge-vs-human kappas, always together (ADR-094)."""
    if not path.exists():
        return "Correctness judge kappa: NOT MEASURED."
    return (
        f"Correctness judge against 46 labelled FinanceBench answers: kappa **0.685** on the "
        f"owner's labels only, **0.776** with the labels at HEAD, where one was changed by Claude "
        f"(`{path}`, ADR-094). Not measured on test answers."
    )


def _rate_ci(v: Row, key: str) -> str:
    ci = v[f"{key}_ci95"]
    if not ci:
        return "-"
    scored = v["n"] or 1
    return f"{100 * v[key] / scored:.1f} [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]"


def render(doc: Row) -> str:
    arms: list[str] = doc["arms"]
    out = [
        "## Test split, run once (Sprint D)",
        "",
        "`analyst_v2` test is a first look. numeric, FinanceBench, narrative and unanswerable "
        "are a **second look** (M5 scored them on 2026-11-26, `docs/milestones/M05-report.md`). "
        "B1 is told which filing to read; the engine is not.",
        "",
        "### Correct / wrong / abstained",
        "",
        *_head("questions", arms),
    ]
    for name, g in doc["groups"].items():
        n = max(c["n"] for c in g["counts"].values())
        out.append(f"| {name} (n {n}) | " + " | ".join(cell(g["counts"][a]) for a in arms) + " |")
    for r in doc["runs"]:
        if r["unpublishable"]:
            out += [
                "",
                f"**{r['arm']}: the harness marked this run unpublishable** (at least one question "
                "errored with the verifier on). It is included, labelled, and was not rerun.",
            ]
    out += [
        "",
        "**Who checked the gold (ADR-094).** Family E is LLM-drafted and Claude-reviewed, not "
        "human-verified. Of 35 sampled numeric rows of `analyst_v2` 31 were checked by the owner "
        "and 4 by Claude. 14 legacy fiscal-year labels (10 of them in test, in numeric and "
        "narrative) and 12 judge relabels were checked by Claude.",
        "",
        "FinanceBench, E and F4 are judged by a model. " + doc["kappa_note"] + " The narrative "
        "judge is uncalibrated; F4 judge agreement is NOT MEASURED.",
        "",
        "### Rates, % of scored questions [95% bootstrap CI]: correct, then wrong",
        "",
        *_head("questions", arms),
    ]
    for name, g in doc["groups"].items():
        for k in ("correct", "wrong"):
            out.append(f"| {name}, {k} | " + " | ".join(g["rates"][a][k] for a in arms) + " |")
    out += [
        "",
        "### The pre-registered rule: more correct and no more wrong than B0",
        "",
        "Differences are arm minus B0 in percentage points, with the paired-bootstrap 95% "
        "interval, over the questions both were scored on (B1: only where it applies).",
        "",
        "| questions | arm | paired n | correct (arm, B0) | wrong (arm, B0) | correct diff | wrong "
        "diff | rule |",
        "|---|---|---:|---|---|---|---|---|",
    ]
    for name, g in doc["groups"].items():
        for a, r in g["vs_b0"].items():
            if r is None:
                continue
            c, w = r["correct"], r["wrong"]
            out.append(
                f"| {name} | {a} | {c['n']} | {c['a']}, {c['b']} | {w['a']}, {w['b']} "
                f"| {_pp(c)} | {_pp(w)} | {'PASS' if r['passes'] else 'FAIL'} |"
            )
    out += [
        "",
        "Where F is pooled, a rightful abstention (F1-F3) is `abstained` above. Counting it as "
        "correct instead gives:",
        "",
        "| questions | arm | paired n | correct (arm, B0) | wrong (arm, B0) | rule |",
        "|---|---|---:|---|---|---|",
    ]
    for name, g in doc["groups"].items():
        for a, r in g.get("vs_b0_by_flag", {}).items():
            if r is None:
                continue
            out.append(
                f"| {name} | {a} | {r['n']} | {r['correct'][0]}, {r['correct'][1]} | "
                f"{r['wrong'][0]}, {r['wrong'][1]} | {'PASS' if r['passes'] else 'FAIL'} |"
            )
    out += [
        "",
        "### Where abstaining is the right answer (right / stated a value / error)",
        "",
        "F1-F3 of `analyst_v2` and the unanswerable set (a second look). Right and wrong rates "
        "carry a 95% bootstrap CI below the counts.",
        "",
        *_head("questions", arms),
    ]
    for sub, per in doc["abstain_right"].items():
        n = max(v["n"] for v in per.values())
        out.append(
            f"| {sub} (n {n}) | "
            + " | ".join(
                "n/a" if not v["n"] else f"{v['right']} / {v['wrong']} / {v['errors']}"
                for v in (per[a] for a in arms)
            )
            + " |"
        )
        for key in ("right", "wrong"):
            out.append(
                f"| {sub}, {key} % | " + " | ".join(_rate_ci(per[a], key) for a in arms) + " |"
            )
    out += [
        "",
        "The rule here reads: more right and no more wrong than B0.",
        "",
        "| questions | arm | paired n | right (arm, B0) | wrong (arm, B0) | right diff | wrong "
        "diff | rule |",
        "|---|---|---:|---|---|---|---|---|",
    ]
    for sub, per in doc["abstain_vs_b0"].items():
        for a, r in per.items():
            if r is None:
                continue
            c, w = r["right"], r["wrong"]
            out.append(
                f"| {sub} | {a} | {r['n']} | {c['a']}, {c['b']} | {w['a']}, {w['b']} "
                f"| {_pp(c)} | {_pp(w)} | {'PASS' if r['passes'] else 'FAIL'} |"
            )
    out += [
        "",
        "### narrative (legacy, second look; gold-point coverage, judge uncalibrated)",
        "",
        "No correct/wrong flag exists for this set, so the rule cannot be applied to it.",
        "",
        "| arm | n | coverage [95% CI] | coverage minus B0 | contradiction rate | abstained | "
        "errors |",
        "|---|---:|---|---|---:|---:|---:|",
    ]
    for a in arms:
        v = doc["narrative"][a]
        if not v["n"]:
            continue
        cov = (
            "-"
            if v["coverage"] is None
            else f"{100 * v['coverage']:.1f}% [{100 * v['coverage_ci95'][0]:.1f}, "
            f"{100 * v['coverage_ci95'][1]:.1f}]"
        )
        con = "-" if v["contradiction"] is None else f"{100 * v['contradiction']:.1f}%"
        out.append(
            f"| {a} | {v['n']} | {cov} | {_pp(doc['narrative_vs_b0'].get(a))} | {con} "
            f"| {v['abstained']} | {v['errors']} |"
        )
    out += [
        "",
        "### Each arm against the engine as shipped (percentage points, 95% CI)",
        "",
        "| questions | arm | paired n | correct diff | wrong diff |",
        "|---|---|---:|---|---|",
    ]
    for name, g in doc["groups"].items():
        for a, r in g["vs_engine"].items():
            if r["correct"] is None:
                continue
            out.append(
                f"| {name} | {a} | {r['correct']['n']} | {_pp(r['correct'])} | {_pp(r['wrong'])} |"
            )
    out += [
        "",
        "### Answered precision: correct / (correct + wrong), with the answered count",
        "",
        "**Secondary and post hoc**: this measure is not in the pre-registration.",
        "",
        *_head("questions", arms),
    ]
    for name, g in doc["groups"].items():
        out.append(
            f"| {name} | " + " | ".join(answered_precision(g["counts"][a]) for a in arms) + " |"
        )
    out += [
        "",
        "### Runs",
        "",
        "| arm | results file | commit | writer | judge | corpus | n | cost $ |",
        "|---|---|---|---|---|---:|---:|---:|",
    ]
    for r in doc["runs"]:
        note = " (unpublishable/)" if r["unpublishable"] else ""
        out.append(
            f"| {r['arm']} | `{r['file']}`{note} | `{r['git_sha']}` | {r['composer']} | "
            f"{r['judge']} | {r['corpus_version']} | {r['n']} | {float(r['cost_usd']):.4f} |"
        )
    total = sum(float(r["cost_usd"]) for r in doc["runs"])
    out.append(f"\nAPI spend in these files: ${total:.4f}.")
    for r in doc["interrupted"]:
        out.append(
            f"\nInterrupted run, not counted: `{r['file']}` (cost ${float(r['cost_usd']):.4f})."
        )
    if doc["spend"]:
        out.append(
            f"\nAll spend of the sprint, interrupted runs included (`spend.json`): "
            f"${float(doc['spend']['total_usd']):.4f}."
        )
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Test-split tables from eval/results/test.")
    ap.add_argument("--runs-dir", type=Path, default=RUNS_DIR)
    ap.add_argument("--sets-dir", type=Path, default=Path("eval/sets"))
    ap.add_argument("--page", type=Path, default=PAGE)
    args = ap.parse_args(argv)
    table, runs = load(args.runs_dir) if args.runs_dir.exists() else ({}, [])
    if not table:
        print("no test runs: nothing written")
        return 0
    doc = build(table, runs, subtypes(args.sets_dir))
    doc["kappa_note"] = kappa_line()
    doc["interrupted"] = interrupted(args.runs_dir)
    spend = args.runs_dir / "spend.json"
    doc["spend"] = json.loads(spend.read_text()) if spend.exists() else None
    body = render(doc)
    (args.runs_dir / "tables.json").write_text(json.dumps(doc, indent=2) + "\n")
    (args.runs_dir / "tables.md").write_text(body + "\n")
    page = args.page.read_text()
    if START not in page:
        page = page.rstrip("\n") + f"\n\n{START}\n{END}\n"
    head, rest = page.split(START, 1)
    _, tail = rest.split(END, 1)
    args.page.write_text(f"{head}{START}\n{body}\n{END}{tail}")
    print(f"wrote {args.runs_dir}/tables.md, tables.json and {args.page} from {len(runs)} run(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
