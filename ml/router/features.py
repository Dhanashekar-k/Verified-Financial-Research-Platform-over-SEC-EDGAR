"""Features: the frozen bge-small query embedding the engine already computes for dense retrieval
(unit-norm, 384 floats), so routing adds a classifier on a vector that exists anyway.

``stub`` is a deterministic hashed bag of words for tests and ``--stub`` runs: it has no semantics
beyond word overlap and its numbers are never reported.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from typing import Any, Protocol

import numpy as np

from ml.router.schemas import N_FEATURES


class QueryEmbedder(Protocol):
    def embed_queries(self, questions: Sequence[str]) -> np.ndarray: ...


class StubEmbedder:
    """Hashed unigrams and bigrams into 384 dimensions, L2-normalised. Deterministic."""

    name = "stub-hashed-bow"

    def embed_queries(self, questions: Sequence[str]) -> np.ndarray:
        out = np.zeros((len(questions), N_FEATURES), dtype=np.float32)
        for i, q in enumerate(questions):
            words = re.findall(r"[a-z0-9]+", q.lower())
            for tok in [*words, *(f"{a}_{b}" for a, b in zip(words, words[1:], strict=False))]:
                h = int.from_bytes(hashlib.blake2b(tok.encode(), digest_size=8).digest(), "big")
                out[i, h % N_FEATURES] += 1.0 if (h >> 63) == 0 else -1.0
            norm = float(np.linalg.norm(out[i]))
            if norm > 0:
                out[i] /= norm
        return out


def load_embedder(name: str) -> tuple[Any, str]:
    """``(embedder, display name)``: ``bge`` is the pinned local ONNX model (the engine's
    ``default_model_dir``), ``stub`` the hashed bag of words."""
    if name == "stub":
        e = StubEmbedder()
        return e, e.name
    if name != "bge":
        raise ValueError(f"unknown embedder {name!r}: bge or stub")
    from app.engine.engine import default_model_dir
    from pipelines.common.embedding import ARTIFACT_ONNX_SHA256, get_embedder
    from pipelines.common.embedding_artifact import ARTIFACT_HF_REPO, ARTIFACT_ONNX_FILE

    emb = get_embedder(default_model_dir(), threads=2, expected_onnx_sha256=ARTIFACT_ONNX_SHA256)
    return emb, f"{ARTIFACT_HF_REPO}/{ARTIFACT_ONNX_FILE} (quantized) + BGE query instruction"


def embed(embedder: QueryEmbedder, questions: Sequence[str], batch: int = 256) -> np.ndarray:
    """(n, 384) float32 unit vectors, in input order."""
    if not questions:
        return np.zeros((0, N_FEATURES), dtype=np.float32)
    parts = [
        embedder.embed_queries(list(questions[i : i + batch]))
        for i in range(0, len(questions), batch)
    ]
    out = np.concatenate(parts).astype(np.float32)
    if out.shape[1] != N_FEATURES:
        raise ValueError(f"the embedder gave {out.shape[1]} features, not {N_FEATURES}")
    return out
