"""Routing latency with the question embedding included (Sprint C item 6).

    uv run python -m ml.router.latency [--n 1000] [--threads 2]

``train.py`` times the ONNX classifier alone. A routed question also pays for embedding itself, so
the cost of the decision is the embedding plus the classifier. This runs the pinned bge-small
embedder (the engine's own, ``default_model_dir``) and the trained router one question at a time
on the machine it runs on, and writes ``eval/results/router/latency_<date>.json`` with the machine.
It is a laptop number, not a serving-box number: rerun it on the box for that.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import random
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from app.engine.router.classifier import DEFAULT_ARTIFACTS, OnnxClassifier
from ml.router import data as D
from pipelines.common.embedding import ARTIFACT_ONNX_SHA256, get_embedder


def _pct(values: list[float]) -> dict[str, float]:
    a = np.array(values)
    return {f"p{q}": round(float(np.percentile(a, q)), 3) for q in (50, 95, 99)}


def main(argv: list[str] | None = None) -> int:
    from app.engine.engine import default_model_dir

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--threads", type=int, default=2, help="embedder threads (train.py uses 2)")
    ap.add_argument("--router-dir", type=Path, default=DEFAULT_ARTIFACTS)
    ap.add_argument("--out-dir", type=Path, default=Path("eval/results/router"))
    args = ap.parse_args(argv)

    questions = [r.question for r in D.load_labeled()]
    random.Random(13).shuffle(questions)
    questions = questions[: args.n]
    embedder = get_embedder(
        default_model_dir(), threads=args.threads, expected_onnx_sha256=ARTIFACT_ONNX_SHA256
    )
    clf = OnnxClassifier.load(args.router_dir)
    for q in questions[:25]:  # warm-up: first calls pay session and allocator set-up
        clf.predict_proba(embedder.embed_queries([q])[0])
    emb_ms: list[float] = []
    clf_ms: list[float] = []
    total_ms: list[float] = []
    for q in questions:
        t0 = time.perf_counter()
        vec = embedder.embed_queries([q])[0]
        t1 = time.perf_counter()
        clf.predict_proba(vec)
        t2 = time.perf_counter()
        emb_ms.append((t1 - t0) * 1000)
        clf_ms.append((t2 - t1) * 1000)
        total_ms.append((t2 - t0) * 1000)
    report = {
        "kind": "router_latency",
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "router": str(args.router_dir.resolve().name),
        "n": len(questions),
        "embedder_threads": args.threads,
        "classifier_threads": 1,
        "one_question_at_a_time": True,
        "embedding_ms": _pct(emb_ms),
        "classifier_ms": _pct(clf_ms),
        "total_ms": _pct(total_ms),
        "machine": {
            "platform": platform.platform(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
        },
        "note": "this machine (a laptop), not the serving box; questions are the labelled "
        "router pool's, drawn with seed 13",
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    path = args.out_dir / f"latency_{datetime.now(UTC).strftime('%Y-%m-%d')}.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("embedding_ms", "classifier_ms", "total_ms")}))
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
