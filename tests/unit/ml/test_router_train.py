"""Router models, calibration, ONNX equivalence, the training run end to end (stub data only)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app.engine.router.classifier import OnnxClassifier
from ml.router import train
from ml.router.export_onnx import EQUIVALENCE_TOLERANCE, check_equivalence, export
from ml.router.features import StubEmbedder, embed
from ml.router.model_fns import (
    apply_temperature,
    evaluate_model,
    expected_calibration_error,
    fit_model,
    fit_temperature,
    predict_proba,
    to_indices,
)
from ml.router.schemas import CLASSES
from ml.router.stub_data import stub_labeled


def planted(n: int = 300, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Four well-separated Gaussian clusters on the unit sphere."""
    rng = np.random.default_rng(seed)
    centres = np.eye(4, 384) * 3
    y = rng.integers(0, 4, n)
    x = centres[y] + rng.normal(0, 0.5, (n, 384))
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    return x.astype(np.float32), y


def test_ece_is_zero_when_confidence_matches_accuracy_and_large_when_it_does_not() -> None:
    y = np.array([0, 1, 2, 3])
    sure_and_right = np.eye(4)
    assert expected_calibration_error(sure_and_right, y) == pytest.approx(0.0)
    sure_and_wrong = np.eye(4)[[1, 2, 3, 0]]
    assert expected_calibration_error(sure_and_wrong, y) == pytest.approx(1.0)
    # 80% confident and right 3 of 4: ECE is |0.75 - 0.8|
    p = np.tile([0.8, 0.2 / 3, 0.2 / 3, 0.2 / 3], (4, 1))
    assert expected_calibration_error(p, np.array([0, 0, 0, 1])) == pytest.approx(0.05)


def test_temperature_scaling_softens_an_overconfident_model_and_never_moves_the_argmax() -> None:
    rng = np.random.default_rng(1)
    y = rng.integers(0, 4, 2000)
    logits = rng.normal(0, 1, (2000, 4))
    logits[np.arange(2000), y] += 1.0  # a weak signal ...
    sharp = np.exp(logits * 6) / np.exp(logits * 6).sum(axis=1, keepdims=True)  # ... said loudly
    t = fit_temperature(sharp, y)
    assert t > 1.5
    soft = apply_temperature(sharp, t)
    assert (soft.argmax(axis=1) == sharp.argmax(axis=1)).all()
    assert expected_calibration_error(soft, y) < expected_calibration_error(sharp, y)
    assert np.allclose(soft.sum(axis=1), 1.0)
    assert fit_temperature(soft, y) == pytest.approx(1.0, abs=0.15)  # already calibrated


def test_the_three_models_and_the_majority_floor() -> None:
    x, y = planted()
    xv, yv = planted(120, seed=5)
    scores = {}
    for name in ("majority", "logreg", "gboost"):
        m = fit_model(name, x, y, seed=13, x_val=xv, y_val=yv)
        probs = predict_proba(m, xv)
        assert probs.shape == (120, 4) and np.allclose(probs.sum(axis=1), 1.0)
        scores[name] = evaluate_model(m, xv, yv)
    assert scores["majority"]["macro_f1"] < 0.3
    assert scores["logreg"]["macro_f1"] > 0.9 and scores["gboost"]["macro_f1"] > 0.85
    cm = np.array(scores["logreg"]["confusion"])
    assert cm.shape == (4, 4) and cm.sum() == 120
    assert set(scores["logreg"]["per_class"]) == set(CLASSES)
    with pytest.raises(ValueError, match="unknown model"):
        fit_model("svm", x, y, seed=1)


def test_fitting_is_deterministic_in_the_seed() -> None:
    x, y = planted()
    a = predict_proba(fit_model("gboost", x, y, seed=13), x[:50])
    b = predict_proba(fit_model("gboost", x, y, seed=13), x[:50])
    assert np.array_equal(a, b)


def test_onnx_matches_scikit_learn_within_the_tolerance_for_both_models(tmp_path: Path) -> None:
    x, y = planted()
    sample = planted(1000, seed=9)[0]
    for name in ("logreg", "gboost"):
        m = fit_model(name, x, y, seed=13)
        path = export(m, tmp_path / f"{name}.onnx")
        got = check_equivalence(m, path, sample)
        assert got["n"] == 1000 and got["max_abs_diff"] < EQUIVALENCE_TOLERANCE, (name, got)
        assert got["argmax_agrees"]
    with pytest.raises(ValueError, match="majority"):
        export(fit_model("majority", x, y, seed=1), tmp_path / "m.onnx")


@pytest.fixture(scope="module")
def stub_run(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("router")
    args = train.build_parser().parse_args(
        [
            "--seed", "13", "--stub",
            "--out", str(root / "art"),
            "--reports", str(root / "rep"),
            "--mlruns", str(root / "mlruns"),
        ]
    )  # fmt: skip
    report = train.run(args)
    report["root"] = root
    return report


def test_a_stub_run_writes_the_artifacts_the_engine_loads(stub_run: dict) -> None:
    v = Path(stub_run["artifacts"])
    assert {p.name for p in v.iterdir()} >= {
        "model.onnx",
        "labels.json",
        "calibration.json",
        "card.md",
    }
    assert json.loads((v / "labels.json").read_text())["classes"] == list(CLASSES)
    cal = json.loads((v / "calibration.json").read_text())
    assert cal["method"] == "temperature" and cal["temperature"] > 0
    assert "STUB RUN" in (v / "card.md").read_text().splitlines()[0]
    clf = OnnxClassifier.load(v)
    x = embed(StubEmbedder(), ["What did Alpha Corp say about inflation in fiscal 2022?"] * 3)
    p = clf.predict_proba(x)
    assert p.shape == (3, 4) and np.allclose(p.sum(axis=1), 1.0)
    assert clf.predict_proba(x[0]).shape == (4,)
    with pytest.raises(ValueError, match="384"):
        clf.predict_proba(np.zeros(10))


def test_the_report_has_every_number_the_milestone_asks_for(stub_run: dict) -> None:
    r = stub_run
    assert r["stub"] is True and "STUB RUN" in r["status"]
    assert set(r["models"]) == {"majority", "logreg", "gboost"}
    for name in ("logreg", "gboost"):
        cal = r["models"][name]["calibration"]
        assert {"ece_test_before", "ece_test_after", "temperature"} <= set(cal)
        assert r["onnx_equivalence"][name]["within_tolerance"]
    assert r["chosen"] in ("logreg", "gboost")
    assert r["routing_latency_ms"]["n"] == 1000 and r["routing_latency_ms"]["p99"] > 0
    assert r["test_kind"].startswith("held-out pool groups")
    sizes = r["splits"]["sizes"]
    assert sizes["train"] > sizes["val"] > 0 and sizes["test"] > 0
    assert Path(r["report_path"]).exists()
    assert len(r["mlflow"]["run_ids"]) == 3 and (r["root"] / "mlruns").exists()
    # the chosen model beat the floor on val
    assert r["models"][r["chosen"]]["val"]["macro_f1"] > r["models"]["majority"]["val"]["macro_f1"]


def test_the_same_seed_gives_the_same_numbers(stub_run: dict, tmp_path: Path) -> None:
    args = train.build_parser().parse_args(
        [
            "--seed", "13", "--stub",
            "--out", str(tmp_path / "art"),
            "--reports", str(tmp_path / "rep"),
            "--mlruns", str(tmp_path / "mlruns"),
        ]
    )  # fmt: skip
    again = train.run(args)
    for name in ("majority", "logreg", "gboost"):
        assert again["models"][name]["val"] == stub_run["models"][name]["val"]
        assert again["models"][name]["test"] == stub_run["models"][name]["test"]
    assert again["data_sha256"] == stub_run["data_sha256"] and again["chosen"] == stub_run["chosen"]


def test_a_real_run_without_labels_says_what_to_do(tmp_path: Path) -> None:
    args = train.build_parser().parse_args(
        ["--seed", "13", "--labels", str(tmp_path / "none.jsonl"), "--out", str(tmp_path)]
    )
    with pytest.raises(FileNotFoundError, match="label job"):
        train.run(args)


def test_stub_labels_have_all_four_classes() -> None:
    assert {r.label for r in stub_labeled(13)} == set(CLASSES)
    assert to_indices(["numeric", "out_of_scope"]).tolist() == [0, 3]


def test_a_chosen_model_whose_onnx_differs_from_scikit_learn_is_never_shipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = train.check_equivalence

    def broken(*a: object, **k: object) -> dict:
        out = real(*a, **k)  # type: ignore[arg-type]
        return {**out, "within_tolerance": False}

    monkeypatch.setattr(train, "check_equivalence", broken)
    args = train.build_parser().parse_args(
        ["--seed", "13", "--stub", "--out", str(tmp_path / "a"), "--reports", str(tmp_path / "r"),
         "--mlruns", str(tmp_path / "m")]
    )  # fmt: skip
    with pytest.raises(RuntimeError, match="differs from scikit-learn"):
        train.run(args)
    assert not list((tmp_path / "a").rglob("model.onnx"))
