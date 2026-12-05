"""``eval.run --router`` (ADR-074): validated, engine only, passed to the system through
``cfg.extra``, and the route's source and confidence reach the per-question rows."""

from __future__ import annotations

import argparse
from pathlib import Path

import pytest

from eval import run
from eval.systems import record_route, reset_route, route_sink_set


def test_a_bad_router_spec_or_a_non_engine_system_is_refused() -> None:
    with pytest.raises(SystemExit):
        run.main(["--system", "engine", "--router", "bogus", "--mode", "stub"])
    with pytest.raises(SystemExit):
        run.main(["--system", "baseline", "--router", "onnx+llm@0.7", "--mode", "stub"])


def test_the_router_reaches_the_system_through_cfg_extra_only_when_set() -> None:
    off = argparse.Namespace(year_filter=False, router="planner", router_dir=Path("a"))
    on = argparse.Namespace(year_filter=True, router="onnx+llm@0.7", router_dir=Path("a"))
    assert run.extra_from_args(off) == {}
    assert run.extra_from_args(on) == {
        "year_mode": "hard",
        "router": "onnx+llm@0.7",
        "router_dir": "a",
    }


def test_the_route_sink_carries_source_and_confidence_when_a_router_ran() -> None:
    sink, token = route_sink_set()
    try:
        record_route("numeric")
        assert sink == {"route": "numeric"}
        record_route("narrative", "classifier", 0.93)
        assert sink == {"route": "narrative", "route_source": "classifier", "route_conf": 0.93}
    finally:
        reset_route(token)
    record_route("ignored outside a run")  # no sink: a no-op, never an error
