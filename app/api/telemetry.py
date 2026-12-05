"""OpenTelemetry for the API (M8 section 3.5).

The engine already opens a span per stage (``engine.plan``, ``engine.compile``,
``engine.retrieve``, ``engine.compose``, ``engine.verify``; ``app/engine/telemetry.py``) with
``model``, ``input_tokens``, ``output_tokens`` and ``cost_usd`` where a model is called. This
module adds the SDK around them:

- spans export over OTLP/HTTP to Jaeger when ``EDGARQA_API_OTLP_ENDPOINT`` is set;
- a ``StageCollector`` keeps the finished ``engine.*`` and ``api.*`` spans of the requests being
  served, so the API can write one ``api_stage_log`` row per span after the response
  (``make llm-spend`` and ``make latency-report`` read ``usage_log`` and ``api_stage_log``);
- JSON log lines carry ``trace_id`` and ``request_id``.
"""

from __future__ import annotations

import json
import logging
import threading
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

_TRACER = trace.get_tracer("edgarqa.api")
_lock = threading.Lock()
_collector: StageCollector | None = None


@dataclass(frozen=True)
class StageRow:
    stage: str
    duration_ms: float
    model: str | None
    input_tokens: int | None
    output_tokens: int | None
    cost_usd: float | None
    attrs: dict[str, Any]


class StageCollector(SpanProcessor):
    """Keeps the finished spans of the traces that were ``watch``ed, until ``pop``."""

    def __init__(self) -> None:
        self._rows: dict[int, list[StageRow]] = defaultdict(list)
        self._watched: set[int] = set()
        self._mutex = threading.Lock()

    def watch(self, trace_id: int) -> None:
        with self._mutex:
            self._watched.add(trace_id)

    def pop(self, trace_id: int) -> list[StageRow]:
        with self._mutex:
            self._watched.discard(trace_id)
            return self._rows.pop(trace_id, [])

    def on_end(self, span: ReadableSpan) -> None:
        ctx = span.get_span_context()
        if ctx is None or span.name == "api.ask" or not span.name.startswith(("engine.", "api.")):
            return
        with self._mutex:
            if ctx.trace_id not in self._watched:
                return
            a = dict(span.attributes or {})
            start, end = span.start_time or 0, span.end_time or 0
            self._rows[ctx.trace_id].append(
                StageRow(
                    stage=span.name,
                    duration_ms=(end - start) / 1e6,
                    model=a.pop("model", None),
                    input_tokens=a.pop("input_tokens", None),
                    output_tokens=a.pop("output_tokens", None),
                    cost_usd=a.pop("cost_usd", None),
                    attrs=a,
                )
            )


def setup_tracing(otlp_endpoint: str = "") -> StageCollector:
    """Install the tracer provider once per process; later calls return the same collector."""
    global _collector
    with _lock:
        if _collector is not None:
            return _collector
        provider = TracerProvider(resource=Resource.create({"service.name": "edgarqa-api"}))
        _collector = StageCollector()
        provider.add_span_processor(_collector)
        if otlp_endpoint:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

            exporter = OTLPSpanExporter(endpoint=otlp_endpoint.rstrip("/") + "/v1/traces")
            provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        return _collector


@contextmanager
def api_span(name: str, **attrs: Any) -> Any:
    with _TRACER.start_as_current_span(name) as span:
        for k, v in attrs.items():
            span.set_attribute(k, v)
        yield span


def current_trace_id() -> int:
    return trace.get_current_span().get_span_context().trace_id


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        ctx = trace.get_current_span().get_span_context()
        out: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "trace_id": f"{ctx.trace_id:032x}" if ctx.trace_id else None,
            "request_id": getattr(record, "request_id", None),
        }
        if record.exc_info:  # server-side log only; a response never carries it
            out["exc"] = self.formatException(record.exc_info)
        return json.dumps(out)


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
