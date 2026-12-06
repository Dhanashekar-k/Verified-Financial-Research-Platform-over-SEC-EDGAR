"""The ablation arms (ADR-053): each changes exactly one path, and the harness can name them."""

from __future__ import annotations

import argparse
from typing import Any

import pytest

from app.engine.engine import EngineSystem
from eval import run
from eval.systems import ENGINE_ARMS, SYSTEMS, engine_arm


def test_every_arm_is_a_registered_system_with_its_own_name() -> None:
    for name in ENGINE_ARMS:
        system = SYSTEMS[name]()
        assert isinstance(system, EngineSystem) and system.name == name
    assert SYSTEMS["engine"]().name == "engine"


@pytest.mark.parametrize(
    ("arm", "use_sql", "use_calc", "wide"),
    [
        ("engine_nosql", False, True, True),
        ("engine_nocalc", True, False, True),
        ("engine_nowide", True, True, False),
    ],
)
def test_an_arm_switches_off_exactly_one_part(
    arm: str, use_sql: bool, use_calc: bool, wide: bool
) -> None:
    system = engine_arm(arm)
    assert isinstance(system, EngineSystem)
    assert (system.use_sql, system.use_calc, system.retrieval_cfg.wide_context) == (
        use_sql,
        use_calc,
        wide,
    )
    full = SYSTEMS["engine"]()
    assert isinstance(full, EngineSystem)
    assert (full.use_sql, full.use_calc, full.retrieval_cfg.wide_context) == (True, True, True)


def test_the_noscope_arm_switches_off_only_the_scoped_lists() -> None:
    arm, full = engine_arm("engine_noscope"), SYSTEMS["engine"]()
    assert isinstance(arm, EngineSystem) and isinstance(full, EngineSystem)
    assert arm.retrieval_cfg.scoped is False and full.retrieval_cfg.scoped is True
    assert (arm.use_sql, arm.use_calc, arm.retrieval_cfg.wide_context) == (True, True, True)


def test_the_year_filter_flag_reaches_retrieval_and_the_results_config() -> None:
    parser_args = argparse.Namespace(year_filter=True)
    assert run.extra_from_args(parser_args) == {"year_mode": "hard"}
    assert run.extra_from_args(argparse.Namespace(year_filter=False)) == {}


def test_the_year_filter_flag_overrides_the_engines_retrieval_config() -> None:
    """The engine builds its retrieval config per call from ``cfg.extra``."""
    import asyncio

    from app.engine.plan.schema import PeriodRef
    from eval.systems import EvalCfg
    from tests.unit.engine.test_engine import (  # type: ignore[import-not-found]
        ScriptedLLM,
        Spy,
        chunk,
        engine,
        numeric_plan,
        retrieved,
    )

    plan = numeric_plan(
        metrics=[], operation=None, narrative_topics=["x"], periods=[PeriodRef(fiscal_year=2024)]
    )
    llm = ScriptedLLM(plan, None)
    spy = Spy(retrieved=retrieved(chunk()))
    eng = engine(spy)
    extra: dict[str, Any] = {"year_mode": "hard"}
    cfg = EvalCfg(llm=llm, dsn="postgres://x", extra=extra)  # type: ignore[arg-type]
    with pytest.raises(AssertionError):  # the composer is not scripted: we stop after retrieval
        asyncio.run(eng.aanswer("q", cfg))
    assert spy.retrieve_calls[0][2].year_mode == "hard"
    spy2 = Spy(retrieved=retrieved(chunk()))
    cfg2 = EvalCfg(llm=ScriptedLLM(plan, None), dsn="postgres://x")  # type: ignore[arg-type]
    with pytest.raises(AssertionError):
        asyncio.run(engine(spy2).aanswer("q", cfg2))
    assert spy2.retrieve_calls[0][2].year_mode == "boost"


def test_top_k_defaults_to_24_except_for_the_recorded_baseline() -> None:
    assert run.DEFAULT_TOP_K == 24 and run.RECORDED_BASELINE_TOP_K == 8
