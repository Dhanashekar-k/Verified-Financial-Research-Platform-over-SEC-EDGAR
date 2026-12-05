"""The router's models and their scores: ``fit_model`` and ``evaluate_model`` (M07 section 3.2).

Three models over the frozen bge-small query embedding: the **majority** class (the floor),
**logistic regression** (multinomial, class-weighted, C picked on val) and **gradient boosting**.
Calibration is temperature scaling fitted on val: probabilities ``p`` become
``softmax(log p / T)``; ECE (15 equal-width bins on the top probability) is reported before and
after. Everything is deterministic in ``seed``.

Owned by Shekar (CLAUDE.md). Written in the Sprint R session at his request; he reviews it and
runs ``/interview-me`` on it in Sprint E.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from ml.router.schemas import CLASSES

MODEL_NAMES: tuple[str, ...] = ("majority", "logreg", "gboost")
LOGREG_GRID: tuple[float, ...] = (0.1, 1.0, 10.0, 100.0)
N_BINS = 15
_EPS = 1e-12


@dataclass
class FittedModel:
    name: str
    estimator: Any
    params: dict[str, Any]


def to_indices(labels: list[str]) -> np.ndarray:
    """Class indices in ``CLASSES`` order."""
    index = {c: i for i, c in enumerate(CLASSES)}
    return np.array([index[x] for x in labels], dtype=np.int64)


def predict_proba(model: FittedModel, x: np.ndarray) -> np.ndarray:
    """(n, 4) probabilities in ``CLASSES`` order; a class the model never saw gets 0."""
    raw = model.estimator.predict_proba(x)
    out = np.zeros((len(x), len(CLASSES)))
    for col, cls in enumerate(model.estimator.classes_):
        out[:, int(cls)] = raw[:, col]
    return out


def macro_f1(y: np.ndarray, pred: np.ndarray) -> float:
    _, _, f1, _ = precision_recall_fscore_support(
        y, pred, labels=list(range(len(CLASSES))), average="macro", zero_division=0
    )
    return float(f1)


def fit_model(
    name: str,
    x: np.ndarray,
    y: np.ndarray,
    *,
    seed: int,
    x_val: np.ndarray | None = None,
    y_val: np.ndarray | None = None,
) -> FittedModel:
    """Fit one of ``MODEL_NAMES`` on ``(x, y)`` (``y`` as class indices). Logistic regression picks
    C from ``LOGREG_GRID`` by macro-F1 on ``(x_val, y_val)`` when given, else uses 10."""
    if name == "majority":
        est = DummyClassifier(strategy="prior").fit(x, y)
        return FittedModel(name, est, {})
    if name == "logreg":

        def make(c: float) -> LogisticRegression:
            return LogisticRegression(
                C=c, class_weight="balanced", max_iter=3000, random_state=seed
            )

        best_c = 10.0
        if x_val is not None and y_val is not None:
            scored = [
                (macro_f1(y_val, make(c).fit(x, y).predict(x_val)), -c, c) for c in LOGREG_GRID
            ]
            best_c = max(scored)[2]
        return FittedModel(name, make(best_c).fit(x, y), {"C": best_c, "class_weight": "balanced"})
    if name == "gboost":
        params = {"n_estimators": 100, "max_depth": 3, "learning_rate": 0.1, "subsample": 0.8}
        est = GradientBoostingClassifier(random_state=seed, **params).fit(x, y)
        return FittedModel(name, est, params)
    raise ValueError(f"unknown model {name!r}: one of {MODEL_NAMES}")


def expected_calibration_error(probs: np.ndarray, y: np.ndarray, n_bins: int = N_BINS) -> float:
    """Mean over bins of |accuracy - confidence|, weighted by bin size, on the top probability."""
    if len(y) == 0:
        raise ValueError("ECE of no rows")
    conf = probs.max(axis=1)
    hit = (probs.argmax(axis=1) == y).astype(float)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:], strict=True):
        inside = (conf > lo) & (conf <= hi) if lo > 0 else (conf >= lo) & (conf <= hi)
        if inside.any():
            ece += inside.mean() * abs(hit[inside].mean() - conf[inside].mean())
    return float(ece)


def apply_temperature(probs: np.ndarray, temperature: float) -> np.ndarray:
    """``softmax(log p / T)``: T above 1 softens, below 1 sharpens; the argmax never changes."""
    logits = np.log(np.clip(probs, _EPS, 1.0)) / temperature
    logits -= logits.max(axis=1, keepdims=True)
    e = np.exp(logits)
    return e / e.sum(axis=1, keepdims=True)


def fit_temperature(probs: np.ndarray, y: np.ndarray) -> float:
    """The T in [0.05, 20] that minimises the negative log-likelihood of ``y`` on ``probs``."""

    def nll(t: float) -> float:
        p = apply_temperature(probs, t)
        return float(-np.log(np.clip(p[np.arange(len(y)), y], _EPS, 1.0)).mean())

    return float(minimize_scalar(nll, bounds=(0.05, 20.0), method="bounded").x)


def evaluate_model(
    model: FittedModel, x: np.ndarray, y: np.ndarray, *, temperature: float | None = None
) -> dict[str, Any]:
    """Accuracy, macro-F1, per-class precision/recall/F1, the confusion matrix (rows = true,
    columns = predicted, ``CLASSES`` order) and ECE, on ``(x, y)``. With ``temperature`` the
    probabilities are calibrated first."""
    probs = predict_proba(model, x)
    if temperature is not None:
        probs = apply_temperature(probs, temperature)
    pred = probs.argmax(axis=1)
    labels = list(range(len(CLASSES)))
    p, r, f, support = precision_recall_fscore_support(
        y, pred, labels=labels, average=None, zero_division=0
    )
    return {
        "n": int(len(y)),
        "accuracy": float((pred == y).mean()),
        "macro_f1": macro_f1(y, pred),
        "per_class": {
            c: {
                "precision": float(p[i]),
                "recall": float(r[i]),
                "f1": float(f[i]),
                "support": int(support[i]),
            }
            for i, c in enumerate(CLASSES)
        },
        "confusion": confusion_matrix(y, pred, labels=labels).tolist(),
        "ece": expected_calibration_error(probs, y),
    }
