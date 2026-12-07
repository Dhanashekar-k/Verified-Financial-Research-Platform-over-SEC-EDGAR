"""A fall is written as a fall: never "changed by -$2.8 billion" (Sprint U round 2).

Code rewords the movement phrase and drops the sign beside it. The claim's ``value`` and
``display`` stay signed. The companies and figures here are made up.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.engine.answer import Answer, ChunkProvenance, Claim, ExprProvenance
from app.engine.compose.movement import word_movements
from app.engine.verify.models import VerifyConfig
from app.engine.verify.numeric import check_numeric
from tests.unit.engine.verify import verify_cases as vc


def claim(cid: str, display: str, value: str, text: str = "x") -> Claim:
    return Claim(
        id=cid,
        kind="numeric_derived",
        text=text,
        value=Decimal(value),
        unit="USD",
        display=display,
        provenance=ExprProvenance(type="expr", expr="f:2 - f:1", fact_ids=[1, 2]),
    )


AMOUNT = claim("c1", "-$2.8 billion", "-2800000000")
PERCENT = claim("c2", "-2.8%", "-0.028")


def said(markdown: str, *claims: Claim) -> str:
    answer = Answer(answer_markdown=markdown, claims=list(claims) or [AMOUNT, PERCENT])
    return word_movements(answer).answer_markdown


@pytest.mark.parametrize(
    ("written", "read"),
    [
        (
            "Net income changed by -$2.8 billion [1], a change of -2.8% [2].",
            "Net income fell by $2.8 billion [1], a fall of 2.8% [2].",
        ),
        ("Capex fell by -$2.8 billion.", "Capex fell by $2.8 billion."),
        ("Capex decreased by -$2.8 billion.", "Capex decreased by $2.8 billion."),
        ("Capex increased by -$2.8 billion.", "Capex fell by $2.8 billion."),
        ("Capex rose -2.8% in the year.", "Capex fell 2.8% in the year."),
        ("Sales were up -2.8%.", "Sales were down 2.8%."),
        ("Sales were down -2.8%.", "Sales were down 2.8%."),
        ("That is an increase of -2.8%.", "That is a fall of 2.8%."),
        ("That is a decline of -2.8%.", "That is a decline of 2.8%."),
        ("It was a -2.8% change.", "It was a fall of 2.8%."),
        ("Net income fell by $2.8 billion, or -2.8%.", "Net income fell by $2.8 billion, or 2.8%."),
        ("The dollar change was -$2.8 billion.", "The dollar change was a fall of $2.8 billion."),
    ],
)
def test_the_sign_becomes_a_word(written: str, read: str) -> None:
    assert said(written) == read


@pytest.mark.parametrize(
    "untouched",
    [
        "Net income was -$2.8 billion.",  # a loss is a level, not a movement
        "Dollar change: -$2.8 billion.",  # a labelled figure keeps its sign
        "Capex rose by $2.8 billion.",
        "Net income after the accounting change was -$2.8 billion.",
        "Free cash flow ended up -$2.8 billion.",
        "Working capital changes -$2.8 billion in FY2023.",
        "The net loss changed by -$2.8 billion.",
        "Revenue declined. Earnings were -$2.8 billion, or -$3.10 per share.",
        'The filing says sales "changed by -2.8%".',
        "The change in working capital left cash flow at -$2.8 billion.",
    ],
)
def test_a_figure_that_is_not_said_as_a_movement_is_left_alone(untouched: str) -> None:
    assert said(untouched) == untouched


def test_claim_texts_and_caveats_are_reworded_and_the_figures_are_not() -> None:
    c = claim("c1", "-$2.8 billion", "-2800000000", "Capex changed by -$2.8 billion.")
    answer = Answer(answer_markdown="x", claims=[c], caveats=["Capex changed by -$2.8 billion."])
    out = word_movements(answer)
    assert out.claims[0].text == "Capex fell by $2.8 billion."
    assert (out.claims[0].value, out.claims[0].display) == (c.value, "-$2.8 billion")
    assert out.caveats == ["Capex fell by $2.8 billion."]
    assert word_movements(out) == out, "idempotent"


def test_a_quoted_filing_claim_is_not_edited() -> None:
    quote = Claim(
        id="t",
        kind="text",
        text="The filing says sales changed by -2%.",
        provenance=ChunkProvenance(type="chunk", chunk_id="x#1", quote="sales changed by -2%"),
    )
    answer = Answer(answer_markdown="x", claims=[quote])
    assert word_movements(answer).claims[0].text == quote.text


def test_the_verifier_accepts_a_fall_said_this_way() -> None:
    """The reworded sentence, against the verifier's real numeric check."""
    case = vc.growth_case("Apple's revenue changed by -36.7% from fiscal 2022 to fiscal 2023.")
    claim_ = case.claim.model_copy(update={"display": "-36.7%"})
    out = word_movements(Answer(answer_markdown="x", claims=[claim_])).claims[0]
    assert out.text == "Apple's revenue fell by 36.7% from fiscal 2022 to fiscal 2023."
    outcome = check_numeric(out, case.evidence, case.ctx, VerifyConfig())
    assert outcome.passed, outcome.reason
