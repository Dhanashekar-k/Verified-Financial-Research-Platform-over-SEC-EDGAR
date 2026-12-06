"""Calibration refit, the router-only tau sweep and the out-of-scope candidates (pure functions on
planted data; the real run needs the labels file and the embedder)."""

from __future__ import annotations

import numpy as np
import pytest

from app.engine.router.cascade import Cascade
from ml.router.model_fns import apply_temperature, expected_calibration_error
from ml.router.recalibrate import (
    CAVEAT,
    CHOICE_MARGIN,
    OOS,
    apply_platt,
    best_candidate,
    choose_calibrator,
    cv_oos_candidates,
    ece_confidence,
    fit_platt,
    predict_with_multiplier,
    tau_sweep,
)
from ml.router.schemas import CLASSES


def overconfident(n: int = 1200, seed: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Probabilities that say much more than the data support, in 12 template groups."""
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 4, n)
    logits = rng.normal(0, 1, (n, 4))
    logits[np.arange(n), y] += 1.0
    z = logits * 5
    p = np.exp(z - z.max(axis=1, keepdims=True))
    return p / p.sum(axis=1, keepdims=True), y, rng.integers(0, 12, n)


def test_ece_on_a_confidence_matches_the_model_fns_ece() -> None:
    p, y, _ = overconfident()
    assert ece_confidence(p.max(axis=1), p.argmax(axis=1) == y) == pytest.approx(
        expected_calibration_error(p, y)
    )
    with pytest.raises(ValueError, match="no rows"):
        ece_confidence(np.array([]), np.array([]))


def test_platt_lowers_ece_of_an_overconfident_model_and_needs_both_outcomes() -> None:
    p, y, _ = overconfident()
    conf, hit = p.max(axis=1), p.argmax(axis=1) == y
    a, b = fit_platt(conf, hit)
    assert ece_confidence(apply_platt(conf, a, b), hit) < ece_confidence(conf, hit)
    with pytest.raises(ValueError, match="both"):
        fit_platt(conf, np.ones(len(conf), dtype=bool))


def test_the_choice_follows_the_out_of_fold_rule_and_reports_every_method() -> None:
    p, y, g = overconfident()
    got = choose_calibrator(p, y, g)
    t = got["table"]["temperature"]
    platt = got["table"]["platt"]
    assert set(got["table"]) == {"none", "temperature", "platt"}
    assert got["n_val_groups"] == 12
    assert t["params"][0] > 1.5  # the model is overconfident: T above 1 softens it
    assert t["ece_val_in_sample"] < got["table"]["none"]["ece_val"]
    platt_wins = platt["ece_val_out_of_fold"] < t["ece_val_out_of_fold"] - CHOICE_MARGIN
    assert got["chosen"] == ("platt" if platt_wins else "temperature")


def test_a_tie_within_the_margin_goes_to_temperature() -> None:
    rng = np.random.default_rng(2)
    y = rng.integers(0, 4, 1200)
    logits = rng.normal(0, 1, (1200, 4))
    logits[np.arange(1200), y] += 1.0
    p = np.exp(logits - logits.max(axis=1, keepdims=True))
    p /= p.sum(axis=1, keepdims=True)  # already near-calibrated: nothing for Platt to win by
    got = choose_calibrator(p, y, rng.integers(0, 12, 1200))
    gap = (
        got["table"]["platt"]["ece_val_out_of_fold"]
        - got["table"]["temperature"]["ece_val_out_of_fold"]
    )
    assert got["chosen"] == "temperature" or gap < -CHOICE_MARGIN


def test_tau_sweep_agrees_with_the_cascade_and_its_shares_add_up() -> None:
    p, y, _ = overconfident(400, seed=3)
    p = apply_temperature(p, 2.0)

    class Fixed:
        classes = CLASSES

        def __init__(self) -> None:
            self.rows = iter(p)

        def predict_proba(self, embedding: np.ndarray) -> np.ndarray:
            return next(self.rows)

    for row in tau_sweep(p.max(axis=1), p.argmax(axis=1), y, (0.5, 0.8, 0.95)):
        cascade = Cascade(Fixed(), row["tau"])
        sources = [cascade.route(np.zeros(1), "q").source for _ in range(len(y))]
        assert row["n_decided"] == sources.count("classifier")
        assert row["n_planner"] == sources.count("planner")
        total = sum(row["share_routed"].values()) + row["share_planner"]
        assert total == pytest.approx(1.0)
        assert row["share_classifier"] == pytest.approx(sum(row["share_routed"].values()))
        assert row["caveat"] == CAVEAT


def test_a_higher_tau_defers_more_and_decided_accuracy_does_not_fall_on_calibrated_confidence() -> (
    None
):
    p, y, _ = overconfident(2000, seed=5)
    p = apply_temperature(p, 5.0)
    rows = tau_sweep(p.max(axis=1), p.argmax(axis=1), y, (0.4, 0.6, 0.8))
    assert rows[0]["n_decided"] >= rows[1]["n_decided"] >= rows[2]["n_decided"]
    assert rows[2]["accuracy_decided"] >= rows[0]["accuracy_decided"]


def test_a_multiplier_on_the_out_of_scope_probability_only_adds_out_of_scope_calls() -> None:
    p = np.array([[0.5, 0.1, 0.1, 0.3], [0.1, 0.1, 0.1, 0.7], [0.7, 0.1, 0.1, 0.1]])
    assert predict_with_multiplier(p, 1.0).tolist() == [0, OOS, 0]
    assert predict_with_multiplier(p, 2.0).tolist() == [OOS, OOS, 0]


def test_best_candidate_takes_the_highest_cv_f1_and_a_tie_goes_to_the_smaller_change() -> None:
    def cand(w: float, m: float, f1: float) -> dict[str, float]:
        return {
            "oos_class_weight_multiplier": w,
            "oos_probability_multiplier": m,
            "cv_macro_f1": f1,
        }

    cands = [cand(1, 1, 0.80), cand(2, 1, 0.80), cand(4, 2, 0.79)]
    assert best_candidate(cands) == cands[0]
    cands.append(cand(4, 1, 0.81))
    assert best_candidate(cands) == cands[-1]


def test_cv_candidates_on_planted_groups_report_the_baseline_and_every_pair() -> None:
    rng = np.random.default_rng(0)
    y = rng.integers(0, 4, 360)
    x = np.eye(4, 384)[y] * 3 + rng.normal(0, 0.5, (360, 384))
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    groups = np.array([f"g{i % 12}" for i in range(360)])
    got = cv_oos_candidates(
        x, y, groups, c=10.0, seed=1, weights=(1.0, 2.0), multipliers=(1.0, 2.0)
    )
    assert {(r["oos_class_weight_multiplier"], r["oos_probability_multiplier"]) for r in got} == {
        (1.0, 1.0), (1.0, 2.0), (2.0, 1.0), (2.0, 2.0)
    }  # fmt: skip
    base = next(
        r for r in got if r["oos_class_weight_multiplier"] == 1 == r["oos_probability_multiplier"]
    )
    assert base["cv_macro_f1"] > 0.9 and base["cv_oos_recall"] > 0.9
