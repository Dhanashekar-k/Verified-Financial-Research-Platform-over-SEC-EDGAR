"""The cascade (M07 section 3.3, ADR-074): trust the classifier when its calibrated top
probability is at least ``tau``, otherwise let the planner decide as before.

``tau`` is chosen from an end-to-end dev sweep (``ml/router/sweep.py``), not from classifier
accuracy: a wrong route costs accuracy and a right one saves a model call, and only the full
pipeline shows the trade. Pure and cheap: no model call, no I/O, one vector in.

Owned by Shekar (CLAUDE.md). Written in the Sprint R session at his request; he reviews it and
runs ``/interview-me`` on it in Sprint E.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

import numpy as np

RouteSource = Literal["classifier", "planner"]


class RouteClassifier(Protocol):
    classes: tuple[str, ...]

    def predict_proba(self, embedding: np.ndarray) -> np.ndarray: ...


@dataclass(frozen=True)
class Route:
    """``label`` is None only when the classifier deferred and no fallback was given (the planner
    will decide); ``confidence`` is the classifier's calibrated top probability either way, so a
    deferral can be logged with the number that caused it."""

    label: str | None
    source: RouteSource
    confidence: float
    top: str  # the classifier's best guess, whether or not it was trusted


class Cascade:
    def __init__(self, classifier: RouteClassifier, tau: float) -> None:
        if not 0.0 < tau <= 1.0:
            raise ValueError(f"tau must be in (0, 1], got {tau}")
        self.classifier = classifier
        self.tau = tau

    def route(
        self,
        embedding: np.ndarray,
        question: str,
        fallback: Callable[[str], str] | None = None,
    ) -> Route:
        probs = np.asarray(self.classifier.predict_proba(embedding), dtype=float)
        best = int(probs.argmax())
        top, conf = self.classifier.classes[best], float(probs[best])
        if conf >= self.tau:
            return Route(top, "classifier", conf, top)
        label = fallback(question) if fallback is not None else None
        return Route(label, "planner", conf, top)


_SPEC = re.compile(r"^onnx\+llm@(?P<tau>[0-9]*\.?[0-9]+)$")


def parse_router_spec(spec: str | None) -> float | None:
    """``planner`` (or empty) -> None, no router; ``onnx+llm@0.8`` -> 0.8."""
    if not spec or spec == "planner":
        return None
    m = _SPEC.match(spec)
    if m is None:
        raise ValueError(f"unknown router {spec!r}: 'planner' or 'onnx+llm@<tau>' (0 < tau <= 1)")
    tau = float(m["tau"])
    if not 0.0 < tau <= 1.0:
        raise ValueError(f"tau must be in (0, 1], got {tau}")
    return tau
