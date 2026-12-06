"""Sprint C part 1.5, step 6: refit the router's calibration on the validation split only, a
router-only tau sweep on the held-out rows, and a check for a cheap out-of-scope recall gain.

    uv run python -m ml.router.recalibrate --seed 13

Same data, split and model as ``make router-train SEED=13`` (stratified split, same 615 test rows;
the run reproduces the existing report's numbers and says so). Nothing here writes ``artifacts/``;
the candidate calibration goes into the results file for Shekar to adopt or not.

Rules, written before the run:

* Calibrators (temperature, Platt on the top-class confidence) are fitted on ``val`` only. The
  held-out ``test`` rows are never fitted on. The calibrator is **chosen** by out-of-fold ECE on
  val,
  leaving whole template groups out (4 folds over val's 12 groups); within ``CHOICE_MARGIN`` the
  simpler one (temperature) wins. Held-out ECE is reported for the chosen calibrator.
* The tau sweep is router-only and chooses no tau: the end-to-end sweep is Sprint C part 2. The
  cascade defers to the planner when the calibrated top probability is below tau.
* An out-of-scope candidate (extra class weight, a multiplier on the out-of-scope probability) is
  scored by leave-template-out cross-validation over train+val (6 folds), never on test, and is
  adopted only if its CV macro-F1 beats the baseline by ``ADOPT_MARGIN``. The held-out score is
  reported once, for the single CV-best candidate, adopted or not.

Held-out rows are synthetic and planner-labelled: every table says so (``CAVEAT``).
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

from ml.router import data as D
from ml.router.features import embed, load_embedder
from ml.router.model_fns import (
    apply_temperature,
    evaluate_model,
    expected_calibration_error,
    fit_model,
    fit_temperature,
    macro_f1,
    predict_proba,
    to_indices,
)
from ml.router.schemas import CLASSES
from ml.router.sweep import DEFAULT_TAUS

CAVEAT = "held-out rows are synthetic and planner-labelled"
REPORTS = Path("eval/results/router")
EXISTING_REPORT = REPORTS / "2026-12-05_seed13_train_stratified.json"
TAUS = (*DEFAULT_TAUS, 0.99)
CHOICE_MARGIN = 0.005  # out-of-fold ECE: the simpler calibrator wins within this
ADOPT_MARGIN = 0.01  # CV macro-F1: a candidate must beat the baseline by this to be adopted
VAL_FOLDS = 4
CV_FOLDS = 6
OOS = CLASSES.index("out_of_scope")
_EPS = 1e-12


# --- calibration ---------------------------------------------------------------------------------


def ece_confidence(conf: np.ndarray, hit: np.ndarray, n_bins: int = 15) -> float:
    """ECE on a top-class confidence and a 0/1 hit, with ``model_fns.expected_calibration_error``'s
    bins (15 equal-width, upper edge inclusive), for calibrators that output a confidence only."""
    if len(conf) == 0:
        raise ValueError("ECE of no rows")
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:], strict=True):
        inside = (conf > lo) & (conf <= hi) if lo > 0 else (conf >= lo) & (conf <= hi)
        if inside.any():
            ece += inside.mean() * abs(hit[inside].mean() - conf[inside].mean())
    return float(ece)


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, _EPS, 1 - _EPS)
    out: np.ndarray = np.log(p / (1 - p))
    return out


def fit_platt(conf: np.ndarray, hit: np.ndarray) -> tuple[float, float]:
    """Platt scaling of the top-class confidence: ``P(correct) = sigmoid(a * logit(conf) + b)``,
    fitted by (practically unregularised) logistic regression on 0/1 hits. Needs both outcomes."""
    if len(np.unique(hit)) < 2:
        raise ValueError("Platt scaling needs both correct and wrong rows")
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(_logit(conf)[:, None], hit.astype(int))
    return float(lr.coef_[0, 0]), float(lr.intercept_[0])


def apply_platt(conf: np.ndarray, a: float, b: float) -> np.ndarray:
    out: np.ndarray = 1.0 / (1.0 + np.exp(-(a * _logit(conf) + b)))
    return out


def calibrated_confidence(method: str, params: Sequence[float], probs: np.ndarray) -> np.ndarray:
    """The calibrated top-class confidence for ``probs`` ((n, 4)) under ``method``."""
    if method == "none":
        out: np.ndarray = probs.max(axis=1)
        return out
    if method == "temperature":
        out = apply_temperature(probs, params[0]).max(axis=1)
        return out
    if method == "platt":
        return apply_platt(probs.max(axis=1), params[0], params[1])
    raise ValueError(f"unknown calibration {method!r}")


def fit_calibrator(method: str, probs: np.ndarray, y: np.ndarray) -> list[float]:
    if method == "temperature":
        return [fit_temperature(probs, y)]
    if method == "platt":
        a, b = fit_platt(probs.max(axis=1), probs.argmax(axis=1) == y)
        return [a, b]
    raise ValueError(f"unknown calibration {method!r}")


def out_of_fold_confidence(
    method: str, probs: np.ndarray, y: np.ndarray, groups: np.ndarray, n_folds: int
) -> np.ndarray:
    """Calibrated top confidence for every row of ``probs`` from a calibrator fitted on the other
    folds, with whole groups left out together (a template in the fold is never in the fit)."""
    out = np.zeros(len(y))
    n_folds = min(n_folds, len(set(groups.tolist())))
    for fit_idx, held in GroupKFold(n_folds).split(probs, y, groups):
        params = fit_calibrator(method, probs[fit_idx], y[fit_idx])
        out[held] = calibrated_confidence(method, params, probs[held])
    return out


def choose_calibrator(
    probs_val: np.ndarray, y_val: np.ndarray, groups_val: np.ndarray, n_folds: int = VAL_FOLDS
) -> dict[str, Any]:
    """Compare temperature and Platt on val: in-sample ECE after fitting on all of val, and the
    out-of-fold ECE with groups left out. The choice is the lower out-of-fold ECE; the simpler
    (temperature) wins unless Platt is better by more than ``CHOICE_MARGIN``."""
    hit = probs_val.argmax(axis=1) == y_val
    table: dict[str, Any] = {
        "none": {"ece_val": ece_confidence(probs_val.max(axis=1), hit), "params": []}
    }
    for method in ("temperature", "platt"):
        params = fit_calibrator(method, probs_val, y_val)
        oof = out_of_fold_confidence(method, probs_val, y_val, groups_val, n_folds)
        table[method] = {
            "params": params,
            "ece_val_in_sample": ece_confidence(
                calibrated_confidence(method, params, probs_val), hit
            ),
            "ece_val_out_of_fold": ece_confidence(oof, hit),
        }
    t_oof = table["temperature"]["ece_val_out_of_fold"]
    p_oof = table["platt"]["ece_val_out_of_fold"]
    chosen = "platt" if p_oof < t_oof - CHOICE_MARGIN else "temperature"
    return {
        "table": table,
        "chosen": chosen,
        "rule": f"lower out-of-fold ECE on val ({n_folds} folds, whole groups left out); "
        f"temperature unless Platt is better by more than {CHOICE_MARGIN}",
        "n_val_groups": len(set(groups_val.tolist())),
    }


# --- the router-only tau sweep -------------------------------------------------------------------


def tau_sweep(
    conf: np.ndarray, pred: np.ndarray, y: np.ndarray, taus: Sequence[float]
) -> list[dict[str, Any]]:
    """The cascade at each tau on rows with labels ``y``: a row is decided by the classifier
    (``conf >= tau``, the cascade's own test) or deferred to the planner. Shares are of all rows.

    ``macro_f1_decided`` scores the classifier on the rows it decides;
    ``macro_f1_if_planner_agrees``
    scores the whole cascade assuming the planner returns the row's label on every deferred row,
    which is true by construction here (the label is the planner's intent) and says nothing about
    the planner on real questions."""
    n = len(y)
    rows = []
    for tau in taus:
        decided = conf >= tau
        routed = {c: int(((pred == i) & decided).sum()) for i, c in enumerate(CLASSES)}
        oos_rows = y == OOS
        final = np.where(decided, pred, y)
        rows.append(
            {
                "tau": tau,
                "n_decided": int(decided.sum()),
                "n_planner": int((~decided).sum()),
                "share_classifier": float(decided.mean()),
                "share_routed": {c: routed[c] / n for c in CLASSES},
                "share_planner": float((~decided).mean()),
                "accuracy_decided": float((pred[decided] == y[decided]).mean())
                if decided.any()
                else None,
                "macro_f1_decided": macro_f1(y[decided], pred[decided]) if decided.any() else None,
                "macro_f1_if_planner_agrees": macro_f1(y, final),
                "oos_rows": int(oos_rows.sum()),
                "oos_recall_routed": float(
                    (decided & (pred == OOS) & oos_rows).sum() / oos_rows.sum()
                ),
                "oos_deferred_to_planner": float((~decided & oos_rows).sum() / oos_rows.sum()),
                "oos_misrouted_to_other": float(
                    (decided & (pred != OOS) & oos_rows).sum() / oos_rows.sum()
                ),
                "false_refusals": int((decided & (pred == OOS) & ~oos_rows).sum()),
                "caveat": CAVEAT,
            }
        )
    return rows


# --- out-of-scope candidates ---------------------------------------------------------------------


def _fit_weighted(x: np.ndarray, y: np.ndarray, *, c: float, oos_weight: float, seed: int) -> Any:
    """Logistic regression like ``model_fns`` (balanced class weights) with the out-of-scope class
    weight multiplied by ``oos_weight``; ``oos_weight == 1`` is the production model."""
    counts = Counter(y.tolist())
    weights = {k: len(y) / (len(counts) * v) for k, v in counts.items()}
    if OOS in weights:
        weights[OOS] *= oos_weight
    return LogisticRegression(C=c, class_weight=weights, max_iter=3000, random_state=seed).fit(x, y)


def _expand(probs: np.ndarray, classes: np.ndarray) -> np.ndarray:
    out = np.zeros((len(probs), len(CLASSES)))
    out[:, classes.astype(int)] = probs
    return out


def predict_with_multiplier(probs: np.ndarray, multiplier: float) -> np.ndarray:
    """Argmax after scaling the out-of-scope probability: a lower bar for refusing."""
    scaled = probs.copy()
    scaled[:, OOS] *= multiplier
    out: np.ndarray = scaled.argmax(axis=1)
    return out


def cv_oos_candidates(
    x: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    *,
    c: float,
    seed: int,
    weights: Sequence[float] = (1.0, 2.0, 4.0),
    multipliers: Sequence[float] = (1.0, 2.0, 4.0),
    n_folds: int = CV_FOLDS,
) -> list[dict[str, Any]]:
    """Leave-template-out CV over ``(x, y, groups)``: macro-F1, out-of-scope recall and precision
    for each (extra class weight, out-of-scope multiplier). (1, 1) is the baseline."""
    out = []
    oos_rows = y == OOS
    for w in weights:
        probs = np.zeros((len(y), len(CLASSES)))
        for fit_idx, held in GroupKFold(min(n_folds, len(set(groups.tolist())))).split(
            x, y, groups
        ):
            m = _fit_weighted(x[fit_idx], y[fit_idx], c=c, oos_weight=w, seed=seed)
            probs[held] = _expand(m.predict_proba(x[held]), m.classes_)
        for mult in multipliers:
            pred = predict_with_multiplier(probs, mult)
            hit = (pred == OOS) & oos_rows
            out.append(
                {
                    "oos_class_weight_multiplier": w,
                    "oos_probability_multiplier": mult,
                    "cv_macro_f1": macro_f1(y, pred),
                    "cv_oos_recall": float(hit.sum() / oos_rows.sum()),
                    "cv_oos_precision": float(hit.sum() / max(int((pred == OOS).sum()), 1)),
                }
            )
    return out


def best_candidate(cands: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Highest CV macro-F1; a tie goes to the smaller change (lower weight, then multiplier)."""
    return max(
        cands,
        key=lambda r: (
            round(r["cv_macro_f1"], 9),
            -r["oos_class_weight_multiplier"],
            -r["oos_probability_multiplier"],
        ),
    )


# --- the run -------------------------------------------------------------------------------------


def _scores(y: np.ndarray, pred: np.ndarray) -> dict[str, Any]:
    labels = list(range(len(CLASSES)))
    tp = int(((pred == OOS) & (y == OOS)).sum())
    return {
        "macro_f1": macro_f1(y, pred),
        "accuracy": float((pred == y).mean()),
        "oos_recall": tp / int((y == OOS).sum()),
        "oos_precision": tp / max(int((pred == OOS).sum()), 1),
        "oos_rows_routed_numeric": int(((y == OOS) & (pred == 0)).sum()),
        "n_labels": len(labels),
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    seed: int = args.seed
    rows = D.load_labeled(Path(args.labels))
    D.assert_disjoint(rows, D.forbidden_questions())
    embedder, embedder_name = load_embedder(args.embedder)
    legacy = D.split_by_group(rows, seed)
    test_groups = {r.group for r in legacy.test}
    split = D.rebalance_train_val(rows, seed, test_groups)

    def feats(part: list[Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        return (
            embed(embedder, [r.question for r in part]),
            to_indices([r.label for r in part]),
            np.array([r.group for r in part]),
        )

    x_tr, y_tr, g_tr = feats(split.train)
    x_va, y_va, g_va = feats(split.val)
    x_te, y_te, _ = feats(split.test)
    keep = D.drop_near_duplicates(x_tr, np.concatenate([x_va, x_te]))
    x_trk, y_trk, g_trk = x_tr[keep], y_tr[keep], g_tr[keep]

    model = fit_model("logreg", x_trk, y_trk, seed=seed, x_val=x_va, y_val=y_va)
    p_val, p_test = predict_proba(model, x_va), predict_proba(model, x_te)
    base_test = evaluate_model(model, x_te, y_te)

    # the run must reproduce the existing report, or nothing below is comparable
    reproduces: dict[str, Any] = {"existing_report": str(EXISTING_REPORT)}
    if EXISTING_REPORT.exists():
        old = json.loads(EXISTING_REPORT.read_text())["models"]["logreg"]
        t_val = fit_temperature(p_val, y_va)
        reproduces |= {
            "macro_f1_test": [old["test"]["macro_f1"], base_test["macro_f1"]],
            "temperature": [old["calibration"]["temperature"], t_val],
            "ece_test_after_temperature": [
                old["calibration"]["ece_test_after"],
                expected_calibration_error(apply_temperature(p_test, t_val), y_te),
            ],
        }
        reproduces["identical"] = all(
            abs(a - b) < 1e-9 for a, b in (v for k, v in reproduces.items() if isinstance(v, list))
        )

    # 1. calibration, fitted on val only
    choice = choose_calibrator(p_val, y_val=y_va, groups_val=g_va)
    chosen = choice["chosen"]
    hit_val = p_val.argmax(axis=1) == y_va
    hit_test = p_test.argmax(axis=1) == y_te
    methods: dict[str, Any] = {}
    for method in ("none", "temperature", "platt"):
        params = choice["table"][method]["params"]
        methods[method] = {
            "params": params,
            "ece_val": ece_confidence(calibrated_confidence(method, params, p_val), hit_val),
        }
    # held-out ECE: the chosen calibrator, and the uncalibrated and previously served (temperature)
    # numbers that were already in the stratified report, for the before/after
    for method in dict.fromkeys(("none", "temperature", chosen)):
        params = methods[method]["params"]
        methods[method]["ece_test"] = ece_confidence(
            calibrated_confidence(method, params, p_test), hit_test
        )
    accuracy = {"val": float(hit_val.mean()), "test": float(hit_test.mean())}

    # 2. router-only tau sweep on the held-out rows (no tau is chosen)
    sweeps = {
        method: tau_sweep(
            calibrated_confidence(method, methods[method]["params"], p_test),
            p_test.argmax(axis=1),
            y_te,
            TAUS,
        )
        for method in dict.fromkeys(("none", "temperature", chosen))
    }

    # 3. a cheap out-of-scope change, chosen by leave-template-out CV on train+val
    x_pool = np.concatenate([x_trk, x_va])
    y_pool = np.concatenate([y_trk, y_va])
    g_pool = np.concatenate([g_trk, g_va])
    c = float(model.params["C"])
    cands = cv_oos_candidates(x_pool, y_pool, g_pool, c=c, seed=seed)
    base = next(
        r
        for r in cands
        if r["oos_class_weight_multiplier"] == 1 and r["oos_probability_multiplier"] == 1
    )
    best = best_candidate(cands)
    gain = best["cv_macro_f1"] - base["cv_macro_f1"]
    adopted = gain >= ADOPT_MARGIN
    m_best = _fit_weighted(
        x_trk, y_trk, c=c, oos_weight=best["oos_class_weight_multiplier"], seed=seed
    )
    p_best = _expand(m_best.predict_proba(x_te), m_best.classes_)
    pred_best = predict_with_multiplier(p_best, best["oos_probability_multiplier"])
    pred_base = p_test.argmax(axis=1)
    oos_change = {
        "rule": f"adopt only if CV macro-F1 beats the baseline by {ADOPT_MARGIN}; CV is "
        f"leave-template-out, {CV_FOLDS} folds over train+val "
        f"({len(set(g_pool.tolist()))} groups); "
        "held-out is scored once, for the CV-best candidate",
        "cv_candidates": cands,
        "cv_baseline": base,
        "cv_best": best,
        "cv_gain_over_baseline": gain,
        "adopted": adopted,
        "held_out_baseline": _scores(y_te, pred_base),
        "held_out_cv_best": _scores(y_te, pred_best),
        "note": "held-out rows are scored once for the CV-best candidate; they did not choose it",
    }

    report: dict[str, Any] = {
        "kind": "router_recalibrate",
        "caveat": CAVEAT,
        "seed": seed,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "embedder": embedder_name,
        "data_sha256": D.data_sha256(rows),
        "n_test": int(len(y_te)),
        "split": {
            "mode": "stratified",
            "sizes": split.sizes(),
            "val_groups": choice["n_val_groups"],
        },
        "reproduces_existing_report": reproduces,
        "model": {"name": "logreg", "params": model.params},
        "top_class_accuracy": accuracy,
        "calibration": {
            "fit_on": "val",
            "choice": choice,
            "methods": methods,
            "chosen": chosen,
            "note": "the temperature refit on the same val rows is the temperature already served; "
            "only a different method can change the held-out ECE",
        },
        "tau_sweep": {
            "scope": "router only, held-out rows; no tau is chosen (end-to-end sweep: part 2)",
            "caveat": CAVEAT,
            "n": int(len(y_te)),
            "classes": list(CLASSES),
            "chosen_calibration": chosen,
            "by_calibration": sweeps,
        },
        "out_of_scope_change": oos_change,
    }
    out = (
        Path(args.reports) / f"{datetime.now(UTC).strftime('%Y-%m-%d')}_seed{seed}_recalibrate.json"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n")
    report["report_path"] = str(out)
    return report


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--labels", default=str(D.LABELS_PATH))
    ap.add_argument("--embedder", default="bge", choices=["bge", "stub"])
    ap.add_argument("--reports", default=str(REPORTS))
    return ap


def main(argv: list[str] | None = None) -> int:
    report = run(build_parser().parse_args(argv))
    print(json.dumps({k: report[k] for k in ("reproduces_existing_report",)}, indent=2))
    print(f"wrote {report['report_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
