"""The learned router inside the engine (ADR-074): out-of-scope with no model call, a narrative
question planned by rules, the numeric route without passages, deferral below tau, follow-ups and
the default (no router) untouched. Doubles: the LLM, the compiler, retrieval, the embedder and the
classifier's probabilities; everything else is real."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel

from app.engine.answer import Answer, ChunkProvenance, Claim, ExprProvenance
from app.engine.engine import OUT_OF_SCOPE_REASON, EngineSystem
from app.engine.entities.resolve_company import CompanyIndex
from app.engine.plan.schema import (
    CompanyRef,
    CompileOutcome,
    NumericResult,
    PeriodRef,
    QueryPlan,
)
from app.engine.previous import PreviousTurn
from app.engine.retrieval.query import RankedChunk, RetrievalResult
from app.engine.router.cascade import Cascade
from app.llm.types import Usage
from eval.systems import EvalCfg, reset_route, route_sink_set

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "entities" / "companies.csv"
APPLE = 320193
CLASSES = ("numeric", "narrative", "hybrid", "out_of_scope")


class FixedClassifier:
    classes = CLASSES

    def __init__(self, label: str, p: float) -> None:
        rest = (1 - p) / 3
        self.probs = np.array([p if c == label else rest for c in CLASSES])

    def predict_proba(self, embedding: np.ndarray) -> np.ndarray:
        return self.probs


class Embedder:
    def embed_queries(self, questions: list[str]) -> np.ndarray:
        return np.ones((len(questions), 384), dtype=np.float32)


class LLM:
    def __init__(self, plan: QueryPlan, answer: Answer | None = None) -> None:
        self.plan, self.answer = plan, answer
        self.calls: list[str] = []
        self.ledger: list[Usage] = []

    def structured(
        self,
        role: str,
        system: str,
        messages: list[dict[str, Any]],
        schema: type[BaseModel],
        **kw: Any,
    ) -> tuple[Any, Usage]:
        self.calls.append(role)
        usage = Usage.model_construct(
            model="m", input_tokens=1, cache_write_tokens=0, cache_read_tokens=0,
            output_tokens=1, cost_usd=Decimal("0.001"), latency_ms=1,
        )  # fmt: skip
        self.ledger.append(usage)
        if schema is QueryPlan:
            return self.plan, usage
        assert self.answer is not None
        return self.answer, usage


class Conn:
    closed = False

    def execute(self, sql: str, params: Any = None) -> Conn:
        return self

    def fetchone(self) -> tuple[Any, ...] | None:
        return (2024, "FY", None)

    def close(self) -> None: ...


CHUNK = RankedChunk("0000320193-24-000123#7#0001", 1, 1.0, "7", "Services revenue grew.")
TEXT_ANSWER = Answer(
    answer_markdown="Services grew [1].",
    claims=[
        Claim(
            id="c1", kind="text", text="Services revenue grew.", primary=True,
            provenance=ChunkProvenance(type="chunk", chunk_id=CHUNK.chunk_id, quote=CHUNK.text),
        )
    ],
)  # fmt: skip
NUM_ANSWER = Answer(
    answer_markdown="Apple's FY2024 net income was $97.0 billion [1].",
    claims=[
        Claim(
            id="c1", kind="numeric", text="Net income was $97.0 billion.",
            value=Decimal("96995000000"), unit="USD", display="$97.0 billion", primary=True,
            provenance=ExprProvenance(type="expr", expr="f:111", fact_ids=[111]),
        )
    ],
)  # fmt: skip
RESULT = NumericResult(
    metric="net_income", cik=APPLE, fiscal_year=2024, fiscal_period="FY", operation="value",
    value=Decimal("96995000000"), unit="USD", expr="f:111", fact_ids=[111], kind="reported",
)  # fmt: skip


class Spy:
    def __init__(self) -> None:
        self.compiled: list[QueryPlan] = []
        self.retrieved: list[QueryPlan] = []

    def compile(self, plan: QueryPlan, conn: Any, *, universe: Any = None) -> CompileOutcome:
        self.compiled.append(plan)
        return CompileOutcome(results=[RESULT])

    def retrieve(self, conn: Any, plan: QueryPlan, question: str, **kw: Any) -> RetrievalResult:
        self.retrieved.append(plan)
        return RetrievalResult(
            chunks=[CHUNK], queries=["q"], filters={"ciks": [], "fiscal_years": []}
        )


def engine(spy: Spy, label: str | None = None, p: float = 0.97, tau: float = 0.8) -> EngineSystem:
    cascade = Cascade(FixedClassifier(label, p), tau) if label else None
    return EngineSystem(
        index=CompanyIndex.from_csv(FIXTURE),
        compile_fn=spy.compile,
        retrieve_fn=spy.retrieve,
        connect=lambda dsn: Conn(),
        embedder=Embedder(),
        reranker=object(),  # type: ignore[arg-type]
        tracked_ciks=[APPLE],
        router=cascade,
    )


def cfg(llm: LLM) -> EvalCfg:
    return EvalCfg(llm=llm, dsn="postgres://x", top_k=8, ef_search=800)  # type: ignore[arg-type]


def ask(
    eng: EngineSystem, llm: LLM, q: str, previous: PreviousTurn | None = None
) -> tuple[Answer, dict[str, Any]]:
    sink, token = route_sink_set()
    try:
        ans = eng.answer(q, cfg(llm), previous)
    finally:
        reset_route(token)
    return ans, dict(sink)


def narrative_plan() -> QueryPlan:
    return QueryPlan(
        intent="narrative", companies=[CompanyRef(mention="Apple")], narrative_topics=["services"]
    )


def numeric_plan(intent: str = "numeric") -> QueryPlan:
    return QueryPlan(
        intent=intent,  # type: ignore[arg-type]
        companies=[CompanyRef(mention="Apple")],
        periods=[PeriodRef(fiscal_year=2024)],
        metrics=["net_income"],
        operation="value",
    )


def test_a_confident_out_of_scope_route_refuses_with_no_model_call() -> None:
    llm, spy = LLM(narrative_plan()), Spy()
    eng = engine(spy, "out_of_scope")
    ans, route = ask(eng, llm, "Should I buy Apple stock?")
    assert ans.refusal is not None and ans.refusal.reason == OUT_OF_SCOPE_REASON
    assert llm.calls == [] and not spy.compiled and not spy.retrieved
    assert route == {"route": "out_of_scope", "route_source": "classifier", "route_conf": 0.97}


def test_a_confident_narrative_route_is_planned_by_rules_without_the_planner() -> None:
    llm, spy = LLM(narrative_plan(), TEXT_ANSWER), Spy()
    eng = engine(spy, "narrative")
    q = "What did Apple say about services in its fiscal year 2024 10-K?"
    ans, route = ask(eng, llm, q)
    assert ans.refusal is None and llm.calls == ["composer"], "no planner call"
    plan = spy.retrieved[0]
    assert [c.cik for c in plan.companies] == [APPLE]
    assert [p.fiscal_year for p in plan.periods] == [2024]
    diag = eng.diagnostics[q]
    assert diag.rule_planned and diag.route is not None and diag.timings_ms["route"] >= 0
    assert route["route"] == "narrative" and route["route_source"] == "classifier"


def test_a_narrative_route_the_rules_cannot_place_falls_back_to_the_planner() -> None:
    for q in (
        "What did Zzyzx Quantum say about services?",  # no company the index knows
        "What did Apple say about services last year?",  # relative wording
        "What did Apple say about services in Q3 2024?",  # a quarter
    ):
        llm, spy = LLM(narrative_plan(), TEXT_ANSWER), Spy()
        ans, _ = ask(engine(spy, "narrative"), llm, q)
        assert llm.calls[0] == "planner", q


def test_a_confident_numeric_route_skips_the_passages_and_uses_the_cheaper_writer() -> None:
    llm, spy = LLM(numeric_plan("hybrid"), NUM_ANSWER), Spy()  # the planner says hybrid
    eng = engine(spy, "numeric")
    ans, route = ask(eng, llm, "How much net income did Apple report for FY2024?")
    assert ans.refusal is None and spy.compiled and not spy.retrieved
    assert llm.calls == ["planner", "claude-haiku-5-5"]
    assert route["route"] == "numeric" and route["route_source"] == "classifier"


def test_without_the_numeric_route_a_hybrid_plan_still_retrieves() -> None:
    llm, spy = LLM(numeric_plan("hybrid"), NUM_ANSWER), Spy()
    eng = engine(spy, "hybrid")
    ask(eng, llm, "How much net income did Apple report for FY2024, and why?")
    assert spy.compiled and spy.retrieved and llm.calls == ["planner", "composer"]


def test_below_tau_the_planner_decides_and_the_confidence_is_logged() -> None:
    llm, spy = LLM(numeric_plan(), NUM_ANSWER), Spy()
    eng = engine(spy, "out_of_scope", p=0.5, tau=0.8)
    ans, route = ask(eng, llm, "How much net income did Apple report for FY2024?")
    assert ans.claims and llm.calls == ["planner", "composer"], "the classifier did not decide"
    assert route == {"route": "numeric", "route_source": "planner", "route_conf": 0.5}


def test_a_follow_up_is_not_routed() -> None:
    llm, spy = LLM(numeric_plan(), NUM_ANSWER), Spy()
    eng = engine(spy, "out_of_scope")  # would refuse, if it were consulted
    prev = PreviousTurn(question="Apple net income FY2024?", plan=numeric_plan())
    ans, route = ask(eng, llm, "And for last year?", prev)
    assert llm.calls[0] == "planner" and "route_source" not in route


def test_no_router_leaves_the_route_record_as_it_was() -> None:
    llm, spy = LLM(numeric_plan(), NUM_ANSWER), Spy()
    _, route = ask(engine(spy), llm, "How much net income did Apple report for FY2024?")
    assert route == {"route": "numeric"}


def test_the_router_named_in_cfg_extra_is_loaded_from_its_directory(tmp_path: Path) -> None:
    import pytest

    llm, spy = LLM(numeric_plan(), NUM_ANSWER), Spy()
    c = cfg(llm)
    c.extra = {"router": "onnx+llm@0.8", "router_dir": str(tmp_path / "missing")}
    with pytest.raises(Exception):  # noqa: B017 - the artifacts are not there; it must try to load
        engine(spy).answer("How much net income did Apple report?", c)
    c.extra = {"router": "bogus"}
    with pytest.raises(ValueError, match="unknown router"):
        engine(spy).answer("How much net income did Apple report?", c)


def test_the_recorded_route_is_the_one_the_engine_ran() -> None:
    # classifier says numeric, the planner's plan is narrative: the engine runs the narrative plan
    llm, spy = LLM(narrative_plan(), TEXT_ANSWER), Spy()
    _, route = ask(engine(spy, "numeric"), llm, "What did Apple say about services?")
    assert route["route"] == "narrative" and route["route_source"] == "classifier"
