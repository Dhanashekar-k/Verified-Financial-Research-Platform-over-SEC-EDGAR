"""The engine behind ``POST /v1/ask``, behind one small interface (``AnswerEngine``).

- ``RealEngine``: a pool of ``EngineSystem`` instances. One instance is not thread-safe (it keeps a
  database connection per slot and a per-question diagnostics map), so each request borrows one
  for the whole question and returns it. The engine holds no conversation: a follow-up passes
  ``previous=PreviousTurn(question, plan, answer)`` that the caller sent back (ADR-057).
- ``MockEngine``: canned answers about a made-up company, for the UI in local development and for
  the integration tests. Nothing it returns comes from a filing.
- ``StubEngine``: the load-test path (an admin header, ``X-Stub-LLM``). It returns a fixed answer
  after a fixed delay, so a load run measures the API layer (auth, limits, cache, the database
  writes, serialization), not the model. It never reads a filing and never costs anything.
"""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Protocol

from app.api.errors import ApiError
from app.api.evidence import ChunkInfo, DictEvidence, FactInfo
from app.engine.answer import Answer, ChunkProvenance, Claim, ExprProvenance, Refusal
from app.engine.plan.schema import CompanyRef, PeriodRef, QueryPlan
from app.engine.previous import PreviousTurn
from app.engine.verify.models import VerificationReport
from app.llm.types import Usage


@dataclass
class EngineRun:
    answer: Answer
    plan: QueryPlan | None = None
    usage: list[Usage] = field(default_factory=list)
    timings_ms: dict[str, float] = field(default_factory=dict)
    verification: VerificationReport | None = None


class AnswerEngine(Protocol):
    version: str

    def run(self, question: str, previous: PreviousTurn | None, composer: str) -> EngineRun: ...

    def close(self) -> None: ...


class RealEngine:
    def __init__(
        self,
        dsn: str,
        *,
        size: int = 4,
        verifier: str = "off",
        corpus_version: Callable[[], int | None] = lambda: None,
        llm_client: Any = None,
        system_factory: Callable[[list[int]], Any] | None = None,
    ) -> None:
        from app.engine.engine import VERSION
        from app.llm.client import LLMClient

        self.version = VERSION
        self._dsn, self._verifier, self._corpus_version = dsn, verifier, corpus_version
        self._client = llm_client or LLMClient()
        self._factory = system_factory or self._default_factory
        self._slots: queue.Queue[Any] = queue.Queue()
        self._size, self._made = size, 0
        self._make_lock = threading.Lock()
        self._tracked: list[int] | None = None

    def _default_factory(self, tracked: list[int]) -> Any:
        from app.engine.factory import engine_system

        return engine_system("engine", tracked_ciks=tracked)

    def _tracked_ciks(self) -> list[int]:
        """The same company list the eval uses (ADR-108), not every row of ``companies``."""
        if self._tracked is None:
            from app.engine.engine import load_tracked_ciks

            self._tracked = load_tracked_ciks()
        return self._tracked

    def _borrow(self) -> Any:
        try:
            return self._slots.get_nowait()
        except queue.Empty:
            pass
        with self._make_lock:  # lazy: the first requests build the instances, never more than size
            build = self._made < self._size
            if build:
                self._made += 1
        if build:
            try:
                return self._factory(self._tracked_ciks())
            except Exception:
                with self._make_lock:
                    self._made -= 1
                raise
        try:
            return self._slots.get(timeout=30)
        except queue.Empty as err:
            raise ApiError(503, "busy", "All answer workers are busy; please retry.") from err

    def run(self, question: str, previous: PreviousTurn | None, composer: str) -> EngineRun:
        from app.engine.factory import AccountingLLM, EvalCfg

        system = self._borrow()
        try:
            llm = AccountingLLM(self._client)
            cfg = EvalCfg(
                llm=llm,
                composer=composer,
                dsn=self._dsn,
                verifier=self._verifier,
                corpus_version=self._corpus_version(),
            )
            answer = system.answer(question, cfg, previous)
            diag = system.diagnostics.pop(question, None)
        finally:
            self._slots.put(system)
        return EngineRun(
            answer=answer,
            plan=getattr(diag, "plan", None),
            usage=list(llm.ledger),
            timings_ms=dict(getattr(diag, "timings_ms", {})),
            verification=getattr(diag, "verification", None),
        )

    def close(self) -> None:
        while True:
            try:
                self._slots.get_nowait().close()
            except queue.Empty:
                return


# --- the mock and the stub ----------------------------------------------------------------------

MOCK_NOTE = "Mock engine: example data about a made-up company, not from any filing."
MOCK_CIK = 9_000_001
_OPINC, _REV = 9_001, 9_002
_QUOTE = "Operating income increased on higher services revenue and lower operating expenses."
_CHUNK = "9000001-23-000001#7#0001"

MOCK_EVIDENCE = DictEvidence(
    facts={
        _OPINC: FactInfo(
            _OPINC,
            MOCK_CIK,
            "Example Corp (mock)",
            "OperatingIncomeLoss",
            "USD",
            "1000000000",
            2023,
            "FY",
            "2022-10-01",
            "2023-09-30",
            "10-K",
            "2023-11-01",
            "9000001-23-000001",
        ),
        _REV: FactInfo(
            _REV,
            MOCK_CIK,
            "Example Corp (mock)",
            "Revenues",
            "USD",
            "4000000000",
            2023,
            "FY",
            "2022-10-01",
            "2023-09-30",
            "10-K",
            "2023-11-01",
            "9000001-23-000001",
        ),
    },
    chunks={
        _CHUNK: ChunkInfo(
            _CHUNK,
            MOCK_CIK,
            "Example Corp (mock)",
            "10-K",
            2023,
            "7",
            "Item 7. MD&A",
            "Fiscal 2023 results. " + _QUOTE + " Cash flow was steady.",
            "https://www.sec.gov/Archives/edgar/data/9000001/000900000123000001/example-index.htm",
            None,
        )
    },
)


def _mock_plan(intent: str, metric: str = "operating_margin") -> QueryPlan:
    return QueryPlan(
        intent=intent,  # type: ignore[arg-type]
        companies=[CompanyRef(mention="Example Corp", cik=MOCK_CIK)],
        periods=[PeriodRef(fiscal_year=2023)],
        metrics=[metric],
        operation="value",
    )


def canned_answer(question: str, previous: PreviousTurn | None) -> tuple[Answer, QueryPlan | None]:
    q = question.lower()
    if "guidance" in q or "stock price" in q or "forecast" in q:
        return (
            Answer(
                answer_markdown="I can't answer this from the filings.",
                refusal=Refusal(
                    reason="The filings do not contain forward guidance or prices.",
                    found=["Example Corp's FY2023 revenue was $4.0 billion."],
                    missing=["guidance for the next fiscal year"],
                ),
                caveats=[MOCK_NOTE],
            ),
            None,
        )
    numeric = Claim(
        id="c1",
        kind="numeric_derived",
        text="Example Corp's FY2023 operating margin was 25.0%.",
        value=Decimal("0.25"),
        unit="ratio",
        display="25.0%",
        primary=True,
        provenance=ExprProvenance(
            type="expr", expr=f"f:{_OPINC} / f:{_REV}", fact_ids=[_OPINC, _REV]
        ),
    )
    text = Claim(
        id="c2",
        kind="text",
        text="Management tied the change to services revenue and lower costs.",
        provenance=ChunkProvenance(type="chunk", chunk_id=_CHUNK, quote=_QUOTE),
    )
    follow = previous is not None
    lead = (
        f"For the same company and year as before ('{previous.question}'): "
        if previous is not None
        else ""
    )
    return (
        Answer(
            answer_markdown=f"{lead}Example Corp's FY2023 operating margin was **25.0%** [1]. "
            "Management tied the change to services revenue and lower costs [2].",
            claims=[numeric, text],
            caveats=[MOCK_NOTE],
        ),
        _mock_plan("hybrid" if not follow else "numeric"),
    )


class MockEngine:
    version = "mock"

    def run(self, question: str, previous: PreviousTurn | None, composer: str) -> EngineRun:
        answer, plan = canned_answer(question, previous)
        return EngineRun(answer=answer, plan=plan, timings_ms={"plan": 1.0, "compose": 1.0})

    def close(self) -> None:
        pass


class StubEngine:
    """The admin load path: a fixed answer after ``delay_ms``; no model, no database read."""

    version = "stub"

    def __init__(self, delay_ms: int = 0) -> None:
        self._delay = delay_ms / 1000.0

    def run(self, question: str, previous: PreviousTurn | None, composer: str) -> EngineRun:
        if self._delay:
            time.sleep(self._delay)
        answer, plan = canned_answer(question, previous)
        return EngineRun(answer=answer, plan=plan)

    def close(self) -> None:
        pass
