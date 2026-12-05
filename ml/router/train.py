"""``make router-train SEED=13``: label file -> split -> features -> three models -> calibration ->
ONNX -> artifacts -> report -> MLflow (file store). Deterministic in the seed and the data.

    uv run python -m ml.router.train --seed 13           # real labels (data/router/labels.jsonl)
    uv run python -m ml.router.train --seed 13 --stub    # planted data, hashed features: code check

The held-out ``test`` split is whole **pool groups** (synthetic questions, planner labels), not real
user questions: it says how well the router learned the planner's routing on unseen templates, and
it is inflated by construction. A real-question score exists only when
``eval/sets/router_test.jsonl`` does (Shekar's hand labels): then ``real_test`` is added. The
decision that matters, tau, comes from the end-to-end dev sweep (``ml/router/sweep.py``), not
from here.
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from ml.router import data as D
from ml.router.export_onnx import check_equivalence, export
from ml.router.features import embed, load_embedder
from ml.router.model_fns import (
    MODEL_NAMES,
    FittedModel,
    apply_temperature,
    evaluate_model,
    expected_calibration_error,
    fit_model,
    fit_temperature,
    predict_proba,
    to_indices,
)
from ml.router.schemas import CLASSES, N_FEATURES, LabeledQuestion
from ml.router.stub_data import stub_labeled

ARTIFACTS = Path("artifacts/router")
REPORTS = Path("eval/results/router")
MLRUNS = Path("ml/router/mlruns")
REAL_TEST = Path("eval/sets/router_test.jsonl")
EQUIVALENCE_N = 1000
LATENCY_N = 1000


def _next_version(root: Path) -> int:
    found = [int(p.name[1:]) for p in root.glob("v[0-9]*") if p.name[1:].isdigit()]
    return max(found, default=0) + 1


def _percentile(values: list[float], q: float) -> float:
    return float(np.percentile(np.array(values), q))


def _calibrate(
    model: FittedModel, x_val: np.ndarray, y_val: np.ndarray, x_test: np.ndarray, y_test: np.ndarray
) -> dict[str, Any]:
    pv = predict_proba(model, x_val)
    t = fit_temperature(pv, y_val)
    pt = predict_proba(model, x_test)
    return {
        "temperature": t,
        "ece_val_before": expected_calibration_error(pv, y_val),
        "ece_val_after": expected_calibration_error(apply_temperature(pv, t), y_val),
        "ece_test_before": expected_calibration_error(pt, y_test),
        "ece_test_after": expected_calibration_error(apply_temperature(pt, t), y_test),
    }


def _card(report: dict[str, Any], chosen: str, version: str) -> str:
    m = report["models"][chosen]
    cal = m["calibration"]
    lines = [
        f"# Router {version} ({'STUB RUN: not a result' if report['stub'] else chosen})",
        "",
        f"- Model: `{chosen}` on frozen query embeddings ({report['embedder']}), "
        f"seed {report['seed']}.",
        "- Classes: "
        + ", ".join(CLASSES)
        + ". A label is the planner's `intent` for the question.",
        f"- Data: {report['n_rows']} labelled questions (sha256 `{report['data_sha256'][:12]}`), "
        f"split by template group: {report['splits']['sizes']}; "
        f"{report['leakage']['dropped_from_train']} train rows dropped for cosine > "
        f"{D.SIM_THRESHOLD} to a val or test row.",
        f"- Held-out pool groups (synthetic, planner-labelled; inflated by construction): "
        f"macro-F1 {m['test']['macro_f1']:.3f}, accuracy {m['test']['accuracy']:.3f}.",
        f"- Calibration: temperature {cal['temperature']:.3f} fitted on val; test ECE "
        f"{cal['ece_test_before']:.3f} before, {cal['ece_test_after']:.3f} after.",
        "- tau: not set here. It is chosen from the end-to-end dev sweep (`ml/router/sweep.py`).",
        "- Known failure modes: the labels are the planner's, so the router inherits its mistakes; "
        "pool questions are templates and paraphrases, so unusual real phrasing is untested until "
        "`eval/sets/router_test.jsonl` exists; the numeric route trusts that a metric was named.",
        "- Retrain when the planner prompt, the metric catalog or the embedder changes, or when "
        "route confidence in `usage_log` drifts.",
        "",
    ]
    return "\n".join(lines)


def run(args: argparse.Namespace) -> dict[str, Any]:
    import os

    # MLflow 3 calls the file store 'in maintenance mode' and refuses it unless asked (ADR-074: a
    # file store was the instruction; a sqlite store is the move if MLflow drops the file one).
    os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    import mlflow

    seed: int = args.seed
    rows: list[LabeledQuestion] = (
        stub_labeled(seed) if args.stub else D.load_labeled(Path(args.labels))
    )
    if not args.stub:
        D.assert_disjoint(rows, D.forbidden_questions())
    embedder, embedder_name = load_embedder("stub" if args.stub else args.embedder)
    split = D.split_by_group(rows, seed)
    if args.split == "stratified":  # same test groups, train and val balanced by class
        split = D.rebalance_train_val(rows, seed, {r.group for r in split.test})

    def feats(part: list[LabeledQuestion]) -> tuple[np.ndarray, np.ndarray]:
        return embed(embedder, [r.question for r in part]), to_indices([r.label for r in part])

    x_tr, y_tr = feats(split.train)
    x_va, y_va = feats(split.val)
    x_te, y_te = feats(split.test)
    real: tuple[np.ndarray, np.ndarray] | None = None
    if not args.stub and REAL_TEST.exists():
        real_rows = [json.loads(ln) for ln in REAL_TEST.read_text().splitlines() if ln]
        real = (
            embed(embedder, [r["question"] for r in real_rows]),
            to_indices([r["label"] for r in real_rows]),
        )
    others = [x_va, x_te] + ([real[0]] if real else [])
    keep = D.drop_near_duplicates(x_tr, np.concatenate(others))
    leakage = {
        "threshold": D.SIM_THRESHOLD,
        "dropped_from_train": int((~keep).sum()),
        "train_before": int(len(keep)),
    }
    x_tr, y_tr = x_tr[keep], y_tr[keep]

    out_root = Path(args.out)
    version = args.version if args.version != "auto" else f"v{_next_version(out_root)}"
    vdir = out_root / version
    vdir.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(Path(args.mlruns).resolve().as_uri())
    mlflow.set_experiment("router-stub" if args.stub else "router")
    data_hash = D.data_sha256(rows)

    models: dict[str, Any] = {}
    fitted: dict[str, FittedModel] = {}
    run_ids: dict[str, str] = {}
    for name in MODEL_NAMES:
        with mlflow.start_run(run_name=f"{name}-seed{seed}") as active:
            model = fit_model(name, x_tr, y_tr, seed=seed, x_val=x_va, y_val=y_va)
            fitted[name] = model
            entry: dict[str, Any] = {
                "params": model.params,
                "val": evaluate_model(model, x_va, y_va),
                "test": evaluate_model(model, x_te, y_te),
            }
            if name != "majority":
                entry["calibration"] = _calibrate(model, x_va, y_va, x_te, y_te)
                entry["test_calibrated"] = evaluate_model(
                    model, x_te, y_te, temperature=entry["calibration"]["temperature"]
                )
            else:
                entry["calibration"] = {"note": "the floor predicts the prior; not calibrated"}
            if real is not None:
                entry["real_test"] = evaluate_model(model, real[0], real[1])
            models[name] = entry
            mlflow.log_params(
                {
                    "seed": seed,
                    "model": name,
                    "data_sha256": data_hash,
                    "stub": args.stub,
                    **{f"hp_{k}": v for k, v in model.params.items()},
                }
            )
            mlflow.log_metrics(
                {
                    "val_macro_f1": entry["val"]["macro_f1"],
                    "test_macro_f1": entry["test"]["macro_f1"],
                    "test_accuracy": entry["test"]["accuracy"],
                    **(
                        {
                            "test_ece_before": entry["calibration"]["ece_test_before"],
                            "test_ece_after": entry["calibration"]["ece_test_after"],
                        }
                        if name != "majority"
                        else {}
                    ),
                }
            )
            mlflow.log_dict(
                {"classes": list(CLASSES), "matrix": entry["test"]["confusion"]},
                "confusion_test.json",
            )
            run_ids[name] = active.info.run_id

    contenders = [n for n in MODEL_NAMES if n != "majority"]
    # best val macro-F1; a tie goes to the simpler model (logistic regression)
    chosen = max(contenders, key=lambda n: (models[n]["val"]["macro_f1"], n == "logreg"))

    rng = np.random.default_rng(seed)
    pool_x = np.concatenate([x_tr, x_va, x_te])
    sample = pool_x[rng.integers(0, len(pool_x), EQUIVALENCE_N)]
    equivalence: dict[str, Any] = {}
    for name in contenders:
        path = export(fitted[name], vdir / "models" / f"{name}.onnx")
        equivalence[name] = check_equivalence(fitted[name], path, sample)
    if not (equivalence[chosen]["within_tolerance"] and equivalence[chosen]["argmax_agrees"]):
        raise RuntimeError(
            f"the ONNX export of {chosen} differs from scikit-learn: {equivalence[chosen]}"
        )
    shutil.copy(vdir / "models" / f"{chosen}.onnx", vdir / "model.onnx")
    (vdir / "labels.json").write_text(
        json.dumps(
            {"classes": list(CLASSES), "n_features": N_FEATURES, "embedder": embedder_name},
            indent=2,
        )
        + "\n"
    )
    cal = models[chosen]["calibration"]
    (vdir / "calibration.json").write_text(
        json.dumps(
            {
                "method": "temperature",
                "temperature": cal["temperature"],
                "fit_on": "val",
                "ece_before": cal["ece_test_before"],
                "ece_after": cal["ece_test_after"],
                "ece_on": "test",
                "n_bins": 15,
                "n_val": int(len(y_va)),
            },
            indent=2,
        )
        + "\n"
    )

    from app.engine.router.classifier import OnnxClassifier

    clf = OnnxClassifier.load(vdir)
    queries = x_te[rng.integers(0, len(x_te), LATENCY_N)]
    times: list[float] = []
    for q in queries:
        t0 = time.perf_counter()
        clf.predict_proba(q)
        times.append((time.perf_counter() - t0) * 1000)
    latency = {
        "n": LATENCY_N,
        "p50": _percentile(times, 50),
        "p99": _percentile(times, 99),
        "note": "ONNX classifier only, one CPU thread, one vector at a time; "
        "the embedding is not included",
    }

    report: dict[str, Any] = {
        "kind": "router_train",
        "stub": args.stub,
        "status": "STUB RUN: planted data and hashed features; a check of the code, not a result"
        if args.stub
        else "held-out pool groups are synthetic and planner-labelled (inflated); "
        "tau comes from the dev sweep",
        "seed": seed,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "embedder": embedder_name,
        "data_sha256": data_hash,
        "n_rows": len(rows),
        "labels_file": None if args.stub else str(args.labels),
        "splits": {
            "mode": args.split,
            "sizes": split.sizes(),
            "class_counts": split.class_counts(),
        },
        "leakage": leakage,
        "test_kind": "held-out pool groups (synthetic, planner-labelled)",
        "models": models,
        "chosen": chosen,
        "chosen_rule": "best val macro-F1 among logreg and gboost; a tie goes to logreg",
        "onnx_equivalence": equivalence,
        "routing_latency_ms": latency,
        "artifacts": str(vdir),
        "mlflow": {"tracking_uri": str(args.mlruns), "run_ids": run_ids},
        "real_test": "NOT MEASURED: eval/sets/router_test.jsonl does not exist"
        if real is None and not args.stub
        else None,
    }
    (vdir / "card.md").write_text(_card(report, chosen, version))
    if not args.stub:
        latest = out_root / "latest"
        if latest.is_symlink() or latest.exists():
            latest.unlink()
        latest.symlink_to(version)
    report_dir = Path(args.reports)
    report_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    kind = "stub" if args.stub else ("train" if args.split == "legacy" else "train_stratified")
    path = report_dir / f"{stamp}_seed{seed}_{kind}.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    report["report_path"] = str(path)
    return report


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--labels", default=str(D.LABELS_PATH))
    ap.add_argument("--embedder", default="bge", choices=["bge", "stub"])
    ap.add_argument(
        "--split",
        default="stratified",
        choices=["stratified", "legacy"],
        help="legacy: groups balanced by row count only (the first run); stratified: the same "
        "test groups, train and val balanced by class (Sprint C)",
    )
    ap.add_argument(
        "--stub", action="store_true", help="planted data + hashed features (a code check)"
    )
    ap.add_argument("--out", default=str(ARTIFACTS))
    ap.add_argument("--version", default="auto")
    ap.add_argument("--reports", default=str(REPORTS))
    ap.add_argument("--mlruns", default=str(MLRUNS))
    return ap


def main(argv: list[str] | None = None) -> int:
    report = run(build_parser().parse_args(argv))
    print(f"chosen: {report['chosen']}  (artifacts {report['artifacts']})")
    for name, m in report["models"].items():
        print(
            f"{name:9} val macro-F1 {m['val']['macro_f1']:.3f}  "
            f"test macro-F1 {m['test']['macro_f1']:.3f}"
        )
    print(f"wrote {report['report_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
