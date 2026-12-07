"""A claim that cites a numeric result but leaves its figure empty gets the compiler's figure.

Seen on dev: the writer returned both claims of a change question with no ``value`` and no
``display``, so both were removed and the question was refused. Code owns the numbers, so it copies
them from the result the claim cites. The figures here are made up.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.engine.answer import Answer, Claim, ExprProvenance
from app.engine.compose.fill import copy_figures
from app.engine.plan.schema import CompileOutcome, NumericResult, PeriodRef
from eval.systems import EvalCfg
from tests.unit.engine.test_engine import ScriptedLLM, Spy, engine_with, numeric_plan, result
from tests.unit.engine.test_engine_verifier import VerifierConn

AMOUNT = NumericResult(
    metric="sga",
    cik=7,
    fiscal_year=2023,
    fiscal_period="FY",
    operation="change",
    value=Decimal("297000000"),
    unit="USD",
    expr="f:2 - f:1",
    fact_ids=[2, 1],
    kind="derived",
    periods=[PeriodRef(fiscal_year=2022), PeriodRef(fiscal_year=2023)],
)


def claim(**kw: Any) -> Claim:
    base: dict[str, Any] = {
        "id": "c1",
        "kind": "numeric_derived",
        "text": "The change was {c1}.",
        "unit": "USD",
        "provenance": ExprProvenance(type="expr", expr="f:2 - f:1", fact_ids=[1, 2]),
    }
    base.update(kw)
    return Claim(**base)


def copied(c: Claim) -> Claim:
    return copy_figures(Answer(answer_markdown="x", claims=[c]), [AMOUNT]).claims[0]


def test_an_empty_figure_is_copied_from_the_result_the_claim_cites() -> None:
    got = copied(claim())
    assert (got.value, got.display) == (Decimal("297000000"), "$297.0 million")


def test_a_figure_the_writer_did_give_is_not_overwritten() -> None:
    wrong = claim(value=Decimal("1"), display="$1")
    assert copied(wrong) == wrong, "the grounding check still sees what the writer said"
    half = claim(value=Decimal("1"))
    assert copied(half) == half, "no display is added beside a value that is not the result's"


def test_a_claim_that_cites_no_result_is_left_alone() -> None:
    other = claim(provenance=ExprProvenance(type="expr", expr="f:9", fact_ids=[9]))
    assert copied(other) == other


def test_the_engine_answers_when_the_writer_left_the_figure_out() -> None:
    """The whole path: before, the claim had no display, was removed and the answer refused."""
    r = result()
    empty = Claim(
        id="c1",
        kind="numeric",
        text="Net income was {c1}.",
        primary=True,
        provenance=ExprProvenance(type="expr", expr=r.expr, fact_ids=r.fact_ids),
    )
    eng = engine_with(Spy(CompileOutcome(results=[r])), lambda: VerifierConn())
    llm = ScriptedLLM(
        numeric_plan(periods=[PeriodRef(fiscal_year=2024)]),
        Answer(answer_markdown="Net income was {c1} [1].", claims=[empty]),
    )
    cfg: Any = EvalCfg(llm=llm, dsn="postgres://x")  # type: ignore[arg-type]
    answer = eng.answer("q", cfg)
    assert answer.refusal is None
    assert answer.answer_markdown == "Net income was $97.0 billion [1]."
    assert answer.claims[0].value == r.value
