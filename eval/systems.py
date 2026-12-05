"""Systems the harness can score, behind one interface: ``answer(question, cfg) -> Answer``.

The runtime pieces (``AccountingLLM``, ``EvalCfg``, the record sinks, ``System``, the engine and its
ablation arms) live in ``app.engine.factory`` so the API image needs nothing under ``eval/``
(ADR-075); they are re-exported here, and this module adds only what the harness alone uses: the
stub system, B1 (which reads ``eval.analyst_filings``) and the name registry.
"""

from __future__ import annotations

from collections.abc import Callable

from app.engine.answer import Answer, Refusal
from app.engine.factory import (  # noqa: F401 - re-exported for eval and its tests
    ENGINE_ARMS,
    AccountingLLM,
    EvalCfg,
    System,
    compiled_facts_sink,
    engine_system,
    record_compiled_facts,
    record_retrieval,
    record_route,
    record_verification,
    reset_compiled_facts,
    reset_retrieval,
    reset_route,
    reset_verification,
    retrieval_sink,
    route_sink_set,
    verification_sink,
)
from app.engine.previous import PreviousTurn

engine_arm = engine_system  # the name the harness and its tests used before ADR-075


class StubSystem:
    """Refuses everything with no LLM call: exercises the harness end to end at $0."""

    name = "stub"

    def answer(self, question: str, cfg: EvalCfg, previous: PreviousTurn | None = None) -> Answer:
        return Answer(
            answer_markdown="(stub system)",
            claims=[],
            refusal=Refusal(reason="stub system answers nothing"),
        )


def _baseline() -> System:
    from app.engine.baseline import BaselineSystem

    return BaselineSystem()


def _longctx() -> System:
    from app.engine.longctx import LongContextSystem

    return LongContextSystem()


def b0() -> System:
    """B0, naive RAG (04_reframe.md): the baseline run with the engine's writer (the composer
    default for this name is Haiku, ``eval.run``) and the engine's k (``EvalCfg.top_k``, 24): the
    question embedded, top k by cosine over all chunks, no filter, no reranker, arithmetic
    allowed."""
    from app.engine.baseline import BaselineSystem

    system = BaselineSystem()
    system.name = "b0"
    return system


def b1() -> System:
    """B1, long context, for ``analyst_v2``: the gold filing's Items 7, 7A and 8."""
    from app.engine.longctx import FilingContextSystem
    from eval.analyst_filings import filings_of

    return FilingContextSystem(filings_of=filings_of)


def _engine() -> System:
    return engine_system("engine")


def _arm(name: str) -> Callable[[], System]:
    return lambda: engine_system(name)


SYSTEMS: dict[str, Callable[[], System]] = {
    "stub": StubSystem,
    "baseline": _baseline,
    "longctx": _longctx,
    "engine": _engine,
    "b0": b0,
    "b1": b1,
    **{name: _arm(name) for name in ENGINE_ARMS},
}
