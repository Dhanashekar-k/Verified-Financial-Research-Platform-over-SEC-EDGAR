"""ONNX export of a fitted router model and the equivalence check against scikit-learn.

The ONNX graph outputs the model's (uncalibrated) class probabilities for float32 input
``(n, 384)``; temperature scaling is applied in code (``app/engine/router/classifier.py``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from skl2onnx import to_onnx

from ml.router.model_fns import FittedModel, predict_proba
from ml.router.schemas import N_FEATURES

EQUIVALENCE_TOLERANCE = 1e-5  # M07 section 3.4
OPSET = {"": 17, "ai.onnx.ml": 3}


def export(model: FittedModel, path: Path) -> Path:
    """Write ``model`` as ONNX at ``path``. The majority baseline has no features to export."""
    if model.name == "majority":
        raise ValueError("the majority baseline is not exported")
    est = model.estimator
    sample = np.zeros((1, N_FEATURES), dtype=np.float32)
    onx = to_onnx(est, sample, options={id(est): {"zipmap": False}}, target_opset=OPSET)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(onx.SerializeToString())
    return path


def session(path: Path) -> Any:
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    return ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])


def onnx_proba(sess: Any, x: np.ndarray, n_classes: int) -> np.ndarray:
    """(n, n_classes) probabilities from the session, columns by class index."""
    inp = sess.get_inputs()[0].name
    _, probs = sess.run(None, {inp: np.asarray(x, dtype=np.float32)})
    return np.asarray(probs, dtype=np.float64)[:, :n_classes]


def check_equivalence(model: FittedModel, onnx_path: Path, x: np.ndarray) -> dict[str, Any]:
    """The largest absolute probability difference between the ONNX graph and scikit-learn on
    ``x`` (the M07 test uses 1,000 rows), and whether every argmax agrees."""
    ref = predict_proba(model, x.astype(np.float32))
    got = onnx_proba(session(onnx_path), x, ref.shape[1])
    diff = float(np.abs(ref - got).max())
    return {
        "n": int(len(x)),
        "max_abs_diff": diff,
        "tolerance": EQUIVALENCE_TOLERANCE,
        "within_tolerance": diff < EQUIVALENCE_TOLERANCE,
        "argmax_agrees": bool((ref.argmax(axis=1) == got.argmax(axis=1)).all()),
    }
