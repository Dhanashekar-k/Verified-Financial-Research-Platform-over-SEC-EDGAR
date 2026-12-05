"""Systems the harness can score, behind one interface: ``answer(question, cfg) -> Answer``.

The baseline and the engine return the same ``Answer`` schema, so scoring is identical. Usage
and retrieval are observed around the call, not returned by it:

- ``AccountingLLM`` wraps the run's ``LLMClient`` and records every call's ``Usage`` (including
  billed-but-failed responses), so per-question cost comes from accounting, not estimates.
- ``record_retrieval(ids)`` lets a system report the chunk ids it retrieved, in rank order, for
  recall@k; it writes into a context variable that ``eval.run`` sets per question.
- ``record_compiled_facts(ids)`` lets the engine report the fact ids its compiler returned, so the
  harness can reject a claim that cites any other id. It is used in memory only.
"""

from __future__ import annotations

import contextvars
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel

from app.engine.answer import Answer, Refusal
from app.engine.previous import PreviousTurn
from app.llm.client import LLMClient, LLMResponseError
from app.llm.types import Usage


class AccountingLLM:
    """Delegates to an LLMClient and keeps a ledger of every call's Usage."""

    def __init__(self, client: LLMClient) -> None:
        self.client = client
        self.ledger: list[Usage] = []

    @property
    def mode(self) -> Any:
        return self.client.mode

    def structured(
        self,
        role_or_model: str,
        system: str,
        messages: list[dict[str, Any]],
        schema: type[BaseModel],
        *,
        max_tokens: int = 2048,
    ) -> tuple[Any, Usage]:
        try:
            obj, usage = self.client.structured(
                role_or_model, system, messages, schema, max_tokens=max_tokens
            )
        except LLMResponseError as err:
            self.ledger.append(err.usage)
            raise
        self.ledger.append(usage)
        return obj, usage


_RETRIEVED: contextvars.ContextVar[list[str] | None] = contextvars.ContextVar(
    "eval_retrieved", default=None
)


def record_retrieval(chunk_ids: list[str]) -> None:
    """Called by a system with the chunk ids it retrieved, best first."""
    sink = _RETRIEVED.get()
    if sink is not None:
        sink.extend(chunk_ids)


def retrieval_sink() -> tuple[list[str], contextvars.Token[list[str] | None]]:
    sink: list[str] = []
    return sink, _RETRIEVED.set(sink)


def reset_retrieval(token: contextvars.Token[list[str] | None]) -> None:
    _RETRIEVED.reset(token)


_COMPILED: contextvars.ContextVar[set[int] | None] = contextvars.ContextVar(
    "eval_compiled_facts", default=None
)


def record_compiled_facts(fact_ids: Iterable[int]) -> None:
    """Called by a system with every fact id its compiler handed to the composer."""
    sink = _COMPILED.get()
    if sink is not None:
        sink.update(fact_ids)


def compiled_facts_sink() -> tuple[set[int], contextvars.Token[set[int] | None]]:
    sink: set[int] = set()
    return sink, _COMPILED.set(sink)


def reset_compiled_facts(token: contextvars.Token[set[int] | None]) -> None:
    _COMPILED.reset(token)


_VERIFICATION: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "eval_verification", default=None
)


def record_verification(report: dict[str, Any]) -> None:
    """Called by a system whose verifier ran on this answer, with its report (05 4.4)."""
    sink = _VERIFICATION.get()
    if sink is not None:
        sink.update(report)


def verification_sink() -> tuple[dict[str, Any], contextvars.Token[dict[str, Any] | None]]:
    sink: dict[str, Any] = {}
    return sink, _VERIFICATION.set(sink)


def reset_verification(token: contextvars.Token[dict[str, Any] | None]) -> None:
    _VERIFICATION.reset(token)


_ROUTE: contextvars.ContextVar[dict[str, str] | None] = contextvars.ContextVar(
    "eval_route", default=None
)


def record_route(route: str) -> None:
    """Called by a system with the route it took (numeric | narrative | hybrid | dense ...)."""
    sink = _ROUTE.get()
    if sink is not None:
        sink["route"] = route


def route_sink_set() -> tuple[dict[str, str], contextvars.Token[dict[str, str] | None]]:
    sink: dict[str, str] = {}
    return sink, _ROUTE.set(sink)


def reset_route(token: contextvars.Token[dict[str, str] | None]) -> None:
    _ROUTE.reset(token)


@dataclass
class EvalCfg:
    """Runtime configuration handed to a system (the results file records a copy of it)."""

    llm: AccountingLLM
    composer: str = "composer"
    ef_search: int = 800  # ADR-040 default; pinned and recorded in every results file
    top_k: int = 24  # chunks to the writer (ADR-053; 8 before)
    embedder: str | None = None
    corpus_version: int | None = None
    dsn: str | None = None
    verifier: str = "off"  # "on" | "off" (engine only, ADR-049)
    extra: dict[str, Any] = field(default_factory=dict)


class System(Protocol):
    """``previous`` (ADR-057) is the turn before, for family G; the harness passes it only to a
    follow-up, so a system that takes no conversation may leave it out of its signature (and then
    says ``multi_turn = False``)."""

    name: str

    def answer(
        self, question: str, cfg: EvalCfg, previous: PreviousTurn | None = None
    ) -> Answer: ...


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
    from app.engine.engine import EngineSystem

    return EngineSystem()


# The ablation arms (ADR-053): the engine with exactly one part switched off. Each is its own
# system name, so a results file says which arm it is and ``eval.report`` keeps the runs apart.
ENGINE_ARMS: dict[str, dict[str, bool]] = {
    "engine_nosql": {"use_sql": False},  # numeric plans go to the text path (calculator still on)
    "engine_nocalc": {"use_calc": False},  # no calc claims, no calc option in the prompt
    "engine_nowide": {"wide_context": False},  # top-k chunks only; no filing statements
}


def engine_arm(name: str) -> System:
    from app.engine.engine import EngineSystem
    from app.engine.retrieval.query import RetrievalConfig

    flags = ENGINE_ARMS[name]
    system = EngineSystem(
        use_sql=flags.get("use_sql", True),
        use_calc=flags.get("use_calc", True),
        retrieval_cfg=RetrievalConfig(wide_context=flags.get("wide_context", True)),
    )
    system.name = name
    return system


def _arm(name: str) -> Callable[[], System]:
    return lambda: engine_arm(name)


SYSTEMS: dict[str, Callable[[], System]] = {
    "stub": StubSystem,
    "baseline": _baseline,
    "longctx": _longctx,
    "engine": _engine,
    "b0": b0,
    "b1": b1,
    **{name: _arm(name) for name in ENGINE_ARMS},
}
