"""The trained router: an ONNX model on the unit-norm bge-small query embedding, calibrated by
temperature scaling (``artifacts/router/v<n>/``: ``model.onnx``, ``labels.json``,
``calibration.json``). Loaded once per process; CPU, one thread.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

DEFAULT_ARTIFACTS = Path("artifacts/router/latest")
N_FEATURES = 384


class OnnxClassifier:
    """``predict_proba(embedding)`` -> calibrated probabilities in ``classes`` order."""

    def __init__(self, session: Any, classes: tuple[str, ...], temperature: float, name: str):
        if temperature <= 0:
            raise ValueError(f"temperature must be positive, got {temperature}")
        self._session = session
        self._input = session.get_inputs()[0].name
        self.classes = classes
        self.temperature = temperature
        self.name = name

    @classmethod
    def load(cls, directory: Path = DEFAULT_ARTIFACTS) -> OnnxClassifier:
        import onnxruntime as ort

        directory = Path(directory)
        labels = json.loads((directory / "labels.json").read_text())
        if labels.get("n_features", N_FEATURES) != N_FEATURES:
            raise ValueError(f"{directory}: the router expects {N_FEATURES} features")
        calibration = json.loads((directory / "calibration.json").read_text())
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        session = ort.InferenceSession(
            str(directory / "model.onnx"), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        return cls(
            session,
            tuple(labels["classes"]),
            float(calibration["temperature"]),
            name=directory.resolve().name,
        )

    def predict_proba(self, embedding: np.ndarray) -> np.ndarray:
        """Calibrated probabilities for one vector (shape ``(384,)`` -> ``(n_classes,)``) or a
        batch (``(n, 384)`` -> ``(n, n_classes)``)."""
        x = np.asarray(embedding, dtype=np.float32)
        single = x.ndim == 1
        if single:
            x = x[None, :]
        if x.shape[1] != N_FEATURES:
            raise ValueError(f"expected {N_FEATURES} features, got {x.shape[1]}")
        _, raw = self._session.run(None, {self._input: x})
        p = np.clip(np.asarray(raw, dtype=np.float64), 1e-12, 1.0)
        logits = np.log(p) / self.temperature
        logits -= logits.max(axis=1, keepdims=True)
        e = np.exp(logits)
        out: np.ndarray = e / e.sum(axis=1, keepdims=True)
        return out[0] if single else out
