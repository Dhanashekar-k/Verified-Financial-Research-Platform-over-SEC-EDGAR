"""The calculator's "(not computed)" mark never reaches reader text (Sprint U).

The calculator removes a claim it cannot check and leaves "(not computed)" where the figure was
to go, so a reader saw "the margin was (not computed) in 2022". The sentence that carries it is
now dropped, as for an unfilled placeholder, and the caveat stays. The questions and companies
here are made up.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.engine.answer import Answer, CalcInput, CalcProvenance, Claim, Refusal
from app.engine.compose.calc import NOT_COMPUTED, resolve_calcs
from app.engine.compose.fill import REMOVED_CAVEAT, fill_placeholders, has_stray
from app.engine.plan.schema import CompileOutcome, PeriodRef
from eval.systems import EvalCfg
from tests.support.fake_verifier import FakeVerifier
from tests.unit.engine.test_engine import ScriptedLLM, Spy, engine_with, numeric_plan, result
from tests.unit.engine.test_engine_verifier import VerifierConn
from tests.unit.engine.test_fill_placeholders import numeric

CALC_CAVEAT = "A calculation in the draft answer could not be checked and was removed."


def unchecked_calc(cid: str = "c2") -> Claim:
    """A calc whose input fact was never provided, so code cannot check it."""
    return Claim(
        id=cid,
        kind="numeric_derived",
        text=f"The margin was {{{cid}}}.",
        unit="ratio",
        provenance=CalcProvenance(
            type="calc",
            expr="x1 * 2",
            display_unit="percent",
            inputs=[CalcInput(ref="x1", fact_id=999)],
        ),
    )


def test_the_sentence_of_a_removed_calculation_is_dropped_and_the_caveat_kept() -> None:
    raw = Answer(
        answer_markdown="Net income was {c1} [1]. The margin was {c2} [2].",
        claims=[numeric(), unchecked_calc()],
    )
    computed, problems = resolve_calcs(raw, {}, {})
    assert problems and NOT_COMPUTED in computed.answer_markdown, "the calculator left the mark"
    shown, _ = fill_placeholders(computed)
    assert shown.answer_markdown == "Net income was $97.0 billion [1]."
    assert NOT_COMPUTED not in shown.model_dump_json()
    assert CALC_CAVEAT in shown.caveats and REMOVED_CAVEAT in shown.caveats


def test_an_answer_that_was_only_the_removed_figure_says_so_instead() -> None:
    computed, _ = resolve_calcs(
        Answer(answer_markdown="The margin was {c1} [1].", claims=[unchecked_calc("c1")]), {}, {}
    )
    shown, _ = fill_placeholders(computed)
    assert shown.refusal is not None
    assert shown.answer_markdown == shown.refusal.reason
    assert NOT_COMPUTED not in shown.model_dump_json()


def test_a_mark_the_writer_typed_itself_is_removed_too() -> None:
    raw = Answer(
        answer_markdown=f"Net income was {{c1}} [1]. The gap was {NOT_COMPUTED}.",
        claims=[numeric()],
        caveats=[f"The ratio is {NOT_COMPUTED}.", "Figures are as filed."],
    )
    shown, _ = fill_placeholders(raw)
    assert shown.answer_markdown == "Net income was $97.0 billion [1]."
    assert shown.caveats == ["Figures are as filed.", REMOVED_CAVEAT]


def test_a_mark_in_an_answer_with_no_claim_becomes_a_refusal() -> None:
    shown, _ = fill_placeholders(Answer(answer_markdown=f"It is {NOT_COMPUTED}.", claims=[]))
    assert shown.refusal is not None and shown.answer_markdown == shown.refusal.reason


def test_a_refusal_never_carries_the_mark() -> None:
    shown, _ = fill_placeholders(
        Answer(
            answer_markdown="No.",
            claims=[],
            refusal=Refusal(
                reason=f"No. The ratio is {NOT_COMPUTED}.",
                found=[f"a ratio of {NOT_COMPUTED}"],
                missing=["a dividend figure"],
            ),
        )
    )
    assert NOT_COMPUTED not in shown.model_dump_json()
    assert shown.refusal is not None and shown.refusal.missing == ["a dividend figure"]


def test_the_scorers_token_rule_is_not_widened() -> None:
    """``has_stray`` feeds the scorers (ADR-100): this change is to what readers see only."""
    assert not has_stray(Answer(answer_markdown=f"It is {NOT_COMPUTED}.", claims=[]))


@pytest.mark.parametrize("flag", ["off", "on"])
def test_the_engine_never_returns_the_mark(flag: str) -> None:
    raw = Answer(
        answer_markdown="Net income was {c1} [1]. The margin was {c2} [2].",
        claims=[numeric(), unchecked_calc()],
    )
    eng = engine_with(Spy(CompileOutcome(results=[result()])), lambda: VerifierConn())
    if flag == "on":
        eng._verifier = FakeVerifier().verifier()
    llm = ScriptedLLM(numeric_plan(periods=[PeriodRef(fiscal_year=2024)]), raw)
    cfg: Any = EvalCfg(llm=llm, dsn="postgres://x", verifier=flag)  # type: ignore[arg-type]
    answer = eng.answer("q", cfg)
    assert NOT_COMPUTED not in answer.model_dump_json()
    assert "$97.0 billion" in answer.answer_markdown
