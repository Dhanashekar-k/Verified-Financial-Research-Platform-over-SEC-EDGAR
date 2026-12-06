"""What the engine needs at run time, with nothing under ``eval/`` (ADR-075).

The harness and the API both run an ``EngineSystem``; both need the same small set of things around
it, so they live here and ``eval/systems.py`` re-exports them:

- ``AccountingLLM`` wraps the run's ``LLMClient`` and records every call's ``Usage`` (including
  billed-but-failed responses), so per-question cost comes from accounting, not estimates.
- ``EvalCfg`` is the runtime configuration handed to a system (the results file records a copy).
- ``record_retrieval(ids)`` lets a system report the chunk ids it retrieved, in rank order, for
  recall@k; it writes into a context variable that ``eval.run`` sets per question. The same holds
  for ``record_compiled_facts`` (the fact ids the compiler returned, so the harness can reject a
  claim that cites any other id), ``record_verification`` and ``record_route``. Outside the
  harness no sink is set and each call does nothing.
- ``System`` is the interface a scored system implements.
- ``ENGINE_ARMS`` and ``engine_system(name)`` build the engine and its ablation arms (ADR-053).
"""

from __future__ import annotations

import contextvars
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel

from app.engine.answer import Answer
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


_ROUTE: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "eval_route", default=None
)


def record_route(route: str, source: str | None = None, confidence: float | None = None) -> None:
    """Called by a system with the route it took (numeric | narrative | hybrid | dense ...) and,
    when a learned router ran (ADR-074), who decided it (``classifier`` | ``planner``) and the
    classifier's calibrated top probability. A later call keeps what an earlier one set for
    ``source`` and ``confidence`` unless it passes them."""
    sink = _ROUTE.get()
    if sink is not None:
        sink["route"] = route
        if source is not None:
            sink["route_source"] = source
            sink["route_conf"] = confidence


def route_sink_set() -> tuple[dict[str, Any], contextvars.Token[dict[str, Any] | None]]:
    sink: dict[str, Any] = {}
    return sink, _ROUTE.set(sink)


def reset_route(token: contextvars.Token[dict[str, Any] | None]) -> None:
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


# The ablation arms (ADR-053): the engine with exactly one part switched off. Each is its own
# system name, so a results file says which arm it is and ``eval.report`` keeps the runs apart.
ENGINE_ARMS: dict[str, dict[str, bool]] = {
    "engine_nosql": {"use_sql": False},  # numeric plans go to the text path (calculator still on)
    "engine_nocalc": {"use_calc": False},  # no calc claims, no calc option in the prompt
    "engine_nowide": {"wide_context": False},  # top-k chunks only; no filing statements
    "engine_noscope": {
        "scoped": False
    },  # no scoped lists for the plan's company and period (ADR-091)
}


def engine_system(name: str = "engine", **kwargs: Any) -> System:
    """The engine (``name == "engine"``) or one of its ablation arms, as the harness and the API
    build it. ``kwargs`` go to ``EngineSystem`` (``tracked_ciks`` for the API)."""
    from app.engine.engine import EngineSystem
    from app.engine.retrieval.query import RetrievalConfig

    if name != "engine" and name not in ENGINE_ARMS:
        raise KeyError(f"unknown engine system {name!r}; known: engine, {', '.join(ENGINE_ARMS)}")
    flags = ENGINE_ARMS.get(name, {})
    system = EngineSystem(
        use_sql=flags.get("use_sql", True),
        use_calc=flags.get("use_calc", True),
        retrieval_cfg=RetrievalConfig(
            wide_context=flags.get("wide_context", True), scoped=flags.get("scoped", True)
        ),
        **kwargs,
    )
    system.name = name
    return system
