"""Display text bugs of Sprint C part 1.5: a unit said twice, and a margin change in percent."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.engine.answer import Answer, CalcInput, CalcProvenance, Claim, ExprProvenance
from app.engine.compose.calc import resolve_calcs
from app.engine.compose.fill import fill_placeholders
from app.engine.compose.format import display_unit_of, format_result
from app.engine.compose.place import put
from app.engine.plan.schema import NumericResult, PeriodRef


@pytest.mark.parametrize(
    ("text", "display", "expected"),
    [
        # fb-04784: "0.2% percentage points"
        (
            "changed by {c1} percentage points from FY2018",
            "0.2%",
            "changed by 0.2 percentage points from FY2018",
        ),
        ("up {c1} points.", "1.5%", "up 1.5 points."),
        ("up {c1} percent.", "1.5%", "up 1.5 percent."),
        ("up {c1} Percentage Points", "-0.2%", "up -0.2 Percentage Points"),
        # fb-04417: "$5.2 billion million"
        ("USD {c1} million [1]", "$5.2 billion", "USD $5.2 billion [1]"),
        ("was {c1} billion", "$5.2 billion", "was $5.2 billion"),
        # untouched: no duplicate unit
        ("margin was {c1}.", "29.8%", "margin was 29.8%."),
        ("{c1} percentage of sales", "29.8%", "29.8% percentage of sales"),
        ("{c2} million", "$5.2 billion", "{c2} million"),
    ],
)
def test_a_unit_word_after_the_figure_is_not_said_twice(
    text: str, display: str, expected: str
) -> None:
    assert put(text, "c1", display) == expected


def _claim(text: str, unit: str, display_unit: str | None = None) -> Claim:
    prov = CalcProvenance(
        type="calc",
        expr="x1 - x2",
        inputs=[CalcInput(ref="x1", fact_id=1), CalcInput(ref="x2", fact_id=2)],
        display_unit=display_unit,  # type: ignore[arg-type]
    )
    return Claim(id="c1", kind="numeric_derived", text=text, unit=unit, provenance=prov)


def _numeric(text: str, display: str, unit: str, value: str) -> Claim:
    return Claim(
        id="c1", kind="numeric", text=text, display=display, unit=unit, value=Decimal(value),
        provenance=ExprProvenance(type="expr", expr="f:1", fact_ids=[1]),
    )  # fmt: skip


def test_fill_placeholders_applies_the_rule_in_markdown_and_claim_text() -> None:
    claim = _numeric("USD {c1} million", "$5.2 billion", "USD", "5200000000")
    answer = Answer(answer_markdown="Inventories were USD {c1} million [1].", claims=[claim])
    out, problems = fill_placeholders(answer)
    assert problems == []
    assert out.answer_markdown == "Inventories were USD $5.2 billion [1]."
    assert out.claims[0].text == "USD $5.2 billion"


def test_fill_placeholders_margin_change_wording() -> None:
    claim = _numeric("Changed by {c1} percentage points.", "0.2%", "ratio", "0.002")
    out, _ = fill_placeholders(
        Answer(answer_markdown="Margin changed by {c1} percentage points.", claims=[claim])
    )
    assert "0.2%" not in out.answer_markdown
    assert out.answer_markdown == "Margin changed by 0.2 percentage points."


def _result(operation: str, **kw: object) -> NumericResult:
    base: dict[str, object] = {
        "metric": "operating_margin", "cik": 104169, "fiscal_year": 2019, "fiscal_period": "FY",
        "operation": operation, "value": Decimal("0.002"), "unit": "ratio", "expr": "f:1 / f:2",
        "fact_ids": [1, 2], "kind": "derived",
    }  # fmt: skip
    return NumericResult(**{**base, **kw})  # type: ignore[arg-type]


def test_a_change_in_a_margin_is_in_points_not_percent() -> None:
    change = _result("change", periods=[PeriodRef(fiscal_year=2018), PeriodRef(fiscal_year=2019)])
    assert display_unit_of(change) == "points"
    assert format_result(change) == "0.2 percentage points"
    assert format_result(change, Decimal("-0.0123")) == "-1.2 percentage points"


def test_a_margin_itself_and_a_growth_rate_stay_percent() -> None:
    assert format_result(_result("value", kind="derived")) == "0.2%"
    growth = _result("growth", value=Decimal("0.125"))
    assert format_result(growth) == "12.5%"


def test_the_calc_path_uses_the_same_placement() -> None:
    claim = _claim("The margin changed by {c1} percentage points.", "ratio", "percent")
    answer = Answer(answer_markdown="It changed by {c1} percentage points [1].", claims=[claim])
    out, problems = resolve_calcs(answer, {1: Decimal("0.1"), 2: Decimal("0.098")}, {})
    assert problems == []
    assert out.answer_markdown == "It changed by 0.2 percentage points [1]."
    assert out.claims[0].display == "0.2%"  # the display the checks compare is unchanged
