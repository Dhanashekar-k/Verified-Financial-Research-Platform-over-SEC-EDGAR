"""The tau sweep (T12, M07 section 3.3, Sprint C): the engine on dev with the router at each tau,
end to end, next to the planner-routed baseline.

    uv run python -m ml.router.sweep --dry-run            # print the commands, run nothing
    uv run python -m ml.router.sweep --mode batch --confirm-spend
    uv run python -m ml.router.sweep --aggregate eval/results/A.json eval/results/B.json ...

Each tau is one ``eval.run`` on the **dev** split (never test) with ``--router onnx+llm@<tau>``;
the baseline is the same run with ``--router planner``. Planner calls repeat across taus, so in
batch or replay mode the cassettes already recorded are free; the composer calls that differ are
what each tau pays for. ``--aggregate`` reads top-level results files only and writes
``eval/results/router/tau_sweep.json``: per tau the share of questions the classifier decided
(``route_source``), accuracy per set, the paired difference to the baseline on every scored question
of the answerable sets with a 95% bootstrap interval, cost per question and p95 latency
(``NOT MEASURED`` unless the run was live: a batch or replay run says so in its ``latency_note``).

The knee: the tau with the largest local share whose paired accuracy difference to the baseline has
a 95% lower bound of at least ``--margin`` (default -0.02); ties go to the higher tau. That is the
rule, written before the sweep; the choice and its ADR belong to Sprint C.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from eval.stats import paired_bootstrap

DEFAULT_TAUS = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
NOT_ANSWERABLE = ("unanswerable",)  # where abstaining is the desired state: not a paired accuracy
OUT = Path("eval/results/router/tau_sweep.json")


def run_command(
    tau: float | None, *, mode: str, sets: str, router_dir: Path, out: Path, split: str = "dev"
) -> list[str]:
    router = "planner" if tau is None else f"onnx+llm@{tau}"
    cmd = [
        sys.executable, "-m", "eval.run", "--system", "engine", "--sets", sets,
        "--split", split, "--mode", mode, "--router", router, "--out", str(out),
    ]  # fmt: skip
    if tau is not None:
        cmd += ["--router-dir", str(router_dir)]
    return cmd


def _correct_by_id(results: dict[str, Any]) -> dict[str, float]:
    return {
        q["id"]: float(q["correct"])
        for q in results["per_question"]
        if q.get("correct") is not None and q.get("set") not in NOT_ANSWERABLE
    }


def summarize(path: Path, baseline: dict[str, Any] | None) -> dict[str, Any]:
    r = json.loads(path.read_text())
    cfg = r["config"]
    if cfg.get("split") != "dev":
        raise ValueError(f"{path} is a {cfg.get('split')!r}-split run: the sweep reads dev only")
    pq = r["per_question"]
    n = len(pq)
    local = sum(q.get("route_source") == "classifier" for q in pq)
    measured_latency = cfg.get("latency_note") is None and r["latency_ms"].get("p95") is not None
    out: dict[str, Any] = {
        "router": cfg.get("router", "planner"),
        "results_file": path.name,
        "n": n,
        "local_share": local / n if n else None,
        "local_n": local,
        "accuracy": {
            name: s.get("accuracy")
            for name, s in r["sets"].items()
            if isinstance(s, dict) and "accuracy" in s
        },
        "cost_per_question_usd": r["cost"]["per_question_usd"],
        "p95_latency_ms": r["latency_ms"]["p95"] if measured_latency else "NOT MEASURED",
    }
    if baseline is not None:
        mine, base = _correct_by_id(r), _correct_by_id(baseline)
        ids = sorted(set(mine) & set(base))
        if ids:
            diff = paired_bootstrap([mine[i] for i in ids], [base[i] for i in ids])
            out["accuracy_vs_planner"] = {
                "n_paired": diff.n,
                "mean_diff": diff.mean_diff,
                "ci95": list(diff.ci95),
                "p": diff.p_two_sided,
                "excludes_sets": list(NOT_ANSWERABLE),
            }
    return out


def aggregate(paths: Sequence[Path], *, margin: float = -0.02) -> dict[str, Any]:
    """The sweep table from results files; exactly one of them is the planner baseline."""
    loaded = {p: json.loads(p.read_text()) for p in paths}
    baselines = [p for p, r in loaded.items() if r["config"].get("router", "planner") == "planner"]
    if len(baselines) != 1:
        raise ValueError(f"need exactly one planner-routed baseline run, found {len(baselines)}")
    base_path = baselines[0]
    base = summarize(base_path, None)
    rows = [
        summarize(p, loaded[base_path])
        for p, r in loaded.items()
        if r["config"].get("router", "planner") != "planner"
    ]
    for row in rows:
        row["tau"] = float(row["router"].split("@")[1])
    rows.sort(key=lambda r: r["tau"])
    ok = [r for r in rows if r.get("accuracy_vs_planner", {}).get("ci95", [-1.0])[0] >= margin]
    knee = max(ok, key=lambda r: (r["local_share"] or 0.0, r["tau"]), default=None)
    return {
        "kind": "router_tau_sweep",
        "status": "DRAFT until Sprint C chooses tau and writes the ADR",
        "split": "dev",
        "rule": f"the tau with the largest local share whose paired accuracy difference to the "
        f"planner baseline has a 95% lower bound of at least {margin}; ties go to the higher tau",
        "baseline": base,
        "taus": rows,
        "knee_tau": knee["tau"] if knee else "NOT MEASURED: no tau met the rule",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--taus", default=",".join(str(t) for t in DEFAULT_TAUS))
    ap.add_argument("--mode", default="batch", choices=["replay", "batch", "live"])
    ap.add_argument("--sets", default="numeric,financebench,narrative,unanswerable")
    ap.add_argument("--router-dir", type=Path, default=Path("artifacts/router/latest"))
    ap.add_argument("--out", type=Path, default=Path("eval/results"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--confirm-spend", action="store_true")
    ap.add_argument("--aggregate", nargs="+", type=Path, default=None)
    ap.add_argument("--margin", type=float, default=-0.02)
    args = ap.parse_args(argv)

    if args.aggregate:
        table = aggregate(args.aggregate, margin=args.margin)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(table, indent=2) + "\n")
        print(f"wrote {OUT}; knee tau: {table['knee_tau']}")
        return 0

    taus: list[float | None] = [None, *(float(t) for t in args.taus.split(","))]
    commands = [
        run_command(t, mode=args.mode, sets=args.sets, router_dir=args.router_dir, out=args.out)
        for t in taus
    ]
    for c in commands:
        print(" ".join(c))
    if args.dry_run:
        return 0
    if args.mode != "replay" and not args.confirm_spend:
        print(
            "these runs spend money (batch or live): run the baseline first and read its cost, "
            "then rerun with --confirm-spend"
        )
        return 0
    for c in commands:
        subprocess.run(c, check=True)
    print("now: --aggregate <the results files just written>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
