"""The calculator (ADR-052): scale parsing, input values, evaluation and the Answer rewrite.

A silent bug here corrupts a reported number (a table "in millions" read as units is off by
1,000,000), so each rule below has a case that fails without it.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.engine.answer import (
    Answer,
    CalcInput,
    CalcProvenance,
    ChunkProvenance,
    Claim,
    ExprProvenance,
)
from app.engine.compose.calc import (
    CalcError,
    check_scale,
    declared_scales,
    evaluate_arithmetic,
    evaluate_calc,
    input_value,
    provided_fact_values,
    resolve_calcs,
)
from app.engine.plan.schema import Note, NumericResult

D = Decimal

TABLE = (
    "CONSOLIDATED BALANCE SHEETS (in millions, except per share data)\n"
    "Total current assets 1,577 1,402\nTotal current liabilities 800 790"
)
THOUSANDS = "(Dollars in thousands) Net sales 5,000 4,000"
EXCEPT = "(in millions, except per share data) Revenue 1,577 EPS 2.31"
TWO_SCALES = "Segment A (in millions) 5 ... Segment B (in thousands) 7"
PROSE = "Revenue was $1.5 billion, up 12.5% from the prior year."


def quoted(ref: str, chunk: str, quote: str, number: str, scale: str = "units") -> CalcInput:
    return CalcInput(
        ref=ref,
        chunk_id=chunk,
        quote=quote,
        number=number,
        scale=scale,  # type: ignore[arg-type]
    )


# --- declared scales ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "scales", "exempts"),
    [
        ("(in millions)", {"millions"}, False),
        ("$ in thousands", {"thousands"}, False),
        ("Dollars in millions", {"millions"}, False),
        ("(USD millions)", {"millions"}, False),
        ("In Billions", {"billions"}, False),
        ("(in millions, except per share data)", {"millions"}, True),
        ("in millions, except share counts", {"millions"}, True),
        ("(in millions) and later, except where noted", {"millions"}, False),
        ("a 1.5 million increase in costs", set(), False),  # prose is not a declaration
        ("no scale at all", set(), False),
        ("(in millions) ... (in thousands)", {"millions", "thousands"}, False),
    ],
)
def test_declared_scales(text: str, scales: set[str], exempts: bool) -> None:
    assert declared_scales(text) == (scales, exempts)


@pytest.mark.parametrize(
    ("chunk", "quote", "number", "scale"),
    [
        (TABLE, "Total current assets 1,577", "1,577", "millions"),
        (THOUSANDS, "Net sales 5,000", "5,000", "thousands"),
        (EXCEPT, "EPS 2.31", "2.31", "units"),  # "except per share" leaves per-share cells in units
        (EXCEPT, "Revenue 1,577", "1,577", "millions"),
        ("capex of $1,577 in the year", "capex of $1,577", "1,577", "units"),  # prose, not a table
        (PROSE, "$1.5 billion", "1.5", "billions"),  # the number carries its own scale
        (PROSE, "up 12.5% from", "12.5", "percent"),
        ("Total 12 shares", "Total 12 shares", "12", "units"),  # nothing declared
    ],
)
def test_a_scale_the_passage_declares_is_accepted(
    chunk: str, quote: str, number: str, scale: str
) -> None:
    check_scale(chunk, quote, number, scale)


@pytest.mark.parametrize(
    ("chunk", "quote", "number", "scale", "why"),
    [
        (
            "(in millions) Net sales 5,000",
            "Net sales 5,000",
            "5,000",
            "units",
            "the passage declares millions",
        ),
        (THOUSANDS, "Net sales 5,000", "5,000", "millions", "declares thousands, not millions"),
        (TABLE, "Total current assets 1,577", "1,577", "billions", "not billions"),
        (TWO_SCALES, "Segment A (in millions) 5", "5", "millions", "more than one scale"),
        (PROSE, "$1.5 billion", "1.5", "millions", "its own scale"),
        (PROSE, "$1.5 billion", "1.5", "units", "its own scale"),
        (PROSE, "up 12.5% from", "12.5", "units", "its own scale"),
        ("Net sales 5,000", "Net sales 5,000", "5,000", "percent", "not followed by %"),
        ("Net sales 5,000", "Net sales 5,000", "5,000", "millions", "no scale"),
        # a table "in millions" read as units: the exception covers per-share cells only
        (EXCEPT, "Revenue 1,577", "1,577", "units", "not in units"),
        (EXCEPT, "EPS 2.31", "2.31", "millions", "per-share amount"),
        # no declaration in this chunk (the header may be in the previous one): a bare cell could
        # be in thousands or millions, so it is not taken as units
        (
            "Total current assets | 1,577 | 1,402",
            "Total current assets | 1,577",
            "1,577",
            "units",
            "no scale",
        ),
        ("capex of $1,577 | 1,402", "capex of $1,577", "1,577", "units", "no scale"),
        # the scale a number carries is its own: neighbours do not lend theirs
        (
            "Revenue 5 and 15 million shares",
            "Revenue 5 and 15 million shares",
            "5",
            "millions",
            "no scale",
        ),
        ("Margin 12.5% and units 5", "Margin 12.5% and units 5", "5", "percent", "not followed by"),
    ],
)
def test_a_scale_the_passage_does_not_declare_is_refused(
    chunk: str, quote: str, number: str, scale: str, why: str
) -> None:
    with pytest.raises(CalcError, match=why):
        check_scale(chunk, quote, number, scale)


# --- input values -------------------------------------------------------------------------------


def values(item: CalcInput, chunk: str = TABLE) -> Decimal:
    return input_value(item, {7: D(250)}, {"c#1": chunk})


def test_a_fact_input_is_the_provided_value() -> None:
    assert values(CalcInput(ref="x1", fact_id=7)) == 250
    with pytest.raises(CalcError, match="not one of the facts"):
        values(CalcInput(ref="x1", fact_id=8))


@pytest.mark.parametrize(
    ("chunk", "quote", "number", "scale", "expected"),
    [
        (TABLE, "Total current assets 1,577", "1,577", "millions", D(1_577_000_000)),
        (THOUSANDS, "Net sales 5,000", "5,000", "thousands", D(5_000_000)),
        (PROSE, "$1.5 billion", "1.5", "billions", D(1_500_000_000)),
        (PROSE, "up 12.5% from", "12.5", "percent", D("0.125")),
        ("Loss of (412) in (in millions)", "Loss of (412)", "(412)", "millions", D(-412_000_000)),
        ("Delta of -3 (in millions)", "Delta of -3", "-3", "millions", D(-3_000_000)),
        ("Cost $2,500 (in thousands)", "Cost $2,500", "$2,500", "thousands", D(2_500_000)),
    ],
)
def test_a_quoted_input_is_scaled_to_base_units(
    chunk: str, quote: str, number: str, scale: str, expected: Decimal
) -> None:
    assert values(quoted("x1", "c#1", quote, number, scale), chunk) == expected


def test_a_quoted_input_must_really_be_in_the_passage() -> None:
    with pytest.raises(CalcError, match="not in chunk"):
        values(quoted("x1", "c#1", "Total current assets 9,999", "9,999", "millions"))
    with pytest.raises(CalcError, match="not in the quote"):
        values(quoted("x1", "c#1", "Total current assets 1,577", "1,402", "millions"))
    with pytest.raises(CalcError, match="not one of the passages"):
        values(quoted("x1", "missing", "q", "1", "units"))


def test_a_number_is_not_matched_inside_a_longer_one() -> None:
    """'577' is not in '1,577' and '1.5' is not in '1.55': a substring would pick the wrong cell."""
    with pytest.raises(CalcError, match="not in the quote"):
        values(quoted("x1", "c#1", "Total current assets 1,577", "577", "millions"))
    with pytest.raises(CalcError, match="not in the quote"):
        values(quoted("x1", "c#1", "ratio 1.55 here", "1.5", "units"), "ratio 1.55 here")


def test_whitespace_in_the_quote_is_normalized_like_the_chunk() -> None:
    chunk = "Total   current\nassets  1,577 (in millions)"
    got = values(quoted("x1", "c#1", "current assets 1,577", "1,577", "millions"), chunk)
    assert got == D(1_577_000_000)


# --- evaluation ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("expr", "expected"),
    [
        ("x1 / x2", D(4) / D(6)),
        ("x1 + x2 * 2", D(16)),
        ("(x1 + x2) * 2", D(20)),
        ("-x1 + 10", D(6)),
        ("(x2 / x1) ** (1 / 2) - 1", D("0.224744871391589049098642037")),
        ("x1 ** 2", D(16)),
        ("0.1 + 0.2", D("0.3")),  # Decimal: no float artefacts
    ],
)
def test_evaluation_is_exact_decimal_arithmetic(expr: str, expected: Decimal) -> None:
    got = evaluate_arithmetic(expr, {"x1": D(4), "x2": D(6)} if "x2" in expr else {"x1": D(4)})
    assert got == expected


@pytest.mark.parametrize("expr", ["x1 / (x1 - x1)", "(0 - x1) ** (1 / 2)"])
def test_a_value_with_no_result_raises(expr: str) -> None:
    with pytest.raises(ArithmeticError):
        evaluate_arithmetic(expr, {"x1": D(4)})


def test_plain_unit_evidence_must_sit_next_to_the_number() -> None:
    """A row with a sales figure and a share count is two numbers in two units: 'shares' beside
    15,744 says nothing about 383,285 (a millions figure read as units is off by 10^6)."""
    row = "Net sales | $ 383,285 | " + "x " * 30 + "| weighted-average shares | 15,744"
    with pytest.raises(CalcError, match="no scale"):
        check_scale(row, row, "383,285", "units")
    check_scale(row, row, "15,744", "units")


def test_the_sign_is_part_of_the_number() -> None:
    """A loss must not become a gain: "412" is not "(412)" or "-412"."""
    chunk = "Net loss (412) and delta -3 (in millions)"
    for printed, number in (("Net loss (412)", "412"), ("delta -3", "3")):
        with pytest.raises(CalcError, match="not in the quote"):
            values(quoted("x1", "c#1", printed, number, "millions"), chunk)
    assert values(quoted("x1", "c#1", "Net loss (412)", "(412)", "millions"), chunk) == D(
        -412_000_000
    )


def test_a_calc_never_divides_by_a_non_positive_number() -> None:
    """The compiler refuses ratios and growth over a zero or negative base; so does a calc."""
    prov = CalcProvenance(
        type="calc",
        expr="x1 / x2",
        inputs=[CalcInput(ref="x1", fact_id=7), CalcInput(ref="x2", fact_id=8)],
    )
    with pytest.raises(CalcError, match="no result"):
        evaluate_calc(prov, {7: D(20), 8: D(-50)}, {})
    assert evaluate_calc(prov, {7: D(20), 8: D(50)}, {}) == D("0.4")
    assert evaluate_arithmetic("x1 / x2", {"x1": D(1), "x2": D(-2)}) == D(
        "-0.5"
    )  # the evaluator alone


def test_a_decimal_literal_keeps_every_digit() -> None:
    assert evaluate_arithmetic("0.1234567890123456789 + 0", {}) == D("0.1234567890123456789")


@pytest.mark.parametrize(
    "expr",
    [
        "abs(x1)",
        "x1 ** x1",
        "x1 ** 1000",
        "x1 ** (1 / x1)",
        "__import__('os')",
        "x1 % 2",
        "x1 // 2",
        "'a'",
        "x1 x2",
        "y1 + x1",
        "",
        "x1 +",
        "(x1",
        "x1 if x1 else x1",
        "[x1]",
        "x1.real",
    ],
)
def test_the_expression_grammar_is_closed(expr: str) -> None:
    with pytest.raises(ValidationError):
        CalcProvenance(
            type="calc",
            expr=expr,
            inputs=[CalcInput(ref="x1", fact_id=1), CalcInput(ref="x2", fact_id=2)],
        )


def test_inputs_and_expression_must_name_the_same_things() -> None:
    with pytest.raises(ValidationError, match="uses"):
        CalcProvenance(
            type="calc",
            expr="x1",
            inputs=[CalcInput(ref="x1", fact_id=1), CalcInput(ref="x2", fact_id=2)],
        )
    with pytest.raises(ValidationError, match="uses"):
        CalcProvenance(type="calc", expr="x1 / x2", inputs=[CalcInput(ref="x1", fact_id=1)])
    with pytest.raises(ValidationError, match="repeat"):
        CalcProvenance(type="calc", expr="x1", inputs=[CalcInput(ref="x1", fact_id=1)] * 2)
    with pytest.raises(ValidationError):
        CalcProvenance(type="calc", expr="1 + 1", inputs=[])
    with pytest.raises(ValidationError, match="quoted input needs"):
        CalcInput(ref="x1", chunk_id="c#1", quote="q")  # no number
    with pytest.raises(ValidationError, match="fact input carries"):
        CalcInput(ref="x1", fact_id=1, number="5")
    with pytest.raises(ValidationError, match="x1, x2"):
        CalcInput(ref="a", fact_id=1)


def test_a_fact_expression_may_take_a_constant_root_but_nothing_else() -> None:
    ExprProvenance(type="expr", expr="(f:2 / f:1) ** (1 / 4) - 1", fact_ids=[1, 2])
    for bad in ("f:1 ** f:2", "f:1 ** (1 / f:2)", "f:1 ** 1000"):
        with pytest.raises(ValidationError):
            ExprProvenance(type="expr", expr=bad, fact_ids=[1, 2][: 2 if "f:2" in bad else 1])


def test_evaluate_calc_combines_a_fact_and_a_quoted_number() -> None:
    prov = CalcProvenance(
        type="calc",
        expr="x2 / x1",
        inputs=[
            CalcInput(ref="x1", fact_id=7),
            quoted("x2", "c#1", "Total current assets 1,577", "1,577", "millions"),
        ],
    )
    got = evaluate_calc(prov, {7: D(1_577_000_000) * 2}, {"c#1": TABLE})
    assert got == D("0.5")


def test_a_zero_divisor_is_a_calc_error() -> None:
    prov = CalcProvenance(
        type="calc",
        expr="x1 / x2",
        inputs=[CalcInput(ref="x1", fact_id=7), CalcInput(ref="x2", fact_id=8)],
    )
    with pytest.raises(CalcError, match="no result"):
        evaluate_calc(prov, {7: D(1), 8: D(0)}, {})


# --- resolving an Answer ------------------------------------------------------------------------


def calc_claim(cid: str = "c2", expr: str = "x1 / x2", unit: str = "ratio", **kw: object) -> Claim:
    prov = CalcProvenance(
        type="calc",
        expr=expr,
        inputs=[
            quoted("x1", "c#1", "Total current assets 1,577", "1,577", "millions"),
            quoted("x2", "c#1", "Total current liabilities 800", "800", "millions"),
        ],
    )
    return Claim(
        id=cid,
        kind="numeric_derived",
        text=f"The current ratio was {{{cid}}}.",
        unit=unit,
        provenance=prov,
        **kw,  # type: ignore[arg-type]
    )


def text_claim(cid: str = "c1") -> Claim:
    return Claim(
        id=cid,
        kind="text",
        text="Assets are listed.",
        provenance=ChunkProvenance(
            type="chunk", chunk_id="c#1", quote="Total current assets 1,577"
        ),
    )


def test_resolve_fills_value_and_display_and_the_placeholders() -> None:
    ans = Answer(
        answer_markdown="Assets are listed [1]. The current ratio was {c2} [2].",
        claims=[text_claim(), calc_claim()],
    )
    out, problems = resolve_calcs(ans, {}, {"c#1": TABLE})
    assert problems == []
    c = out.claims[1]
    assert c.value == D(1577) / D(800) and c.display == "197.1%" and c.unit == "ratio"
    assert c.text == "The current ratio was 197.1%."
    assert out.answer_markdown == "Assets are listed [1]. The current ratio was 197.1% [2]."
    assert out.claims[0] == ans.claims[0]


def test_a_calc_is_written_in_the_writers_display_unit() -> None:
    """ADR-057: a current ratio asked as a multiple reads 1.97x; the value and unit are as before;
    a missing display unit is a percent for a ratio."""
    claim = calc_claim()
    prov = claim.provenance.model_copy(update={"display_unit": "multiple"})  # type: ignore[union-attr]
    ans = Answer(
        answer_markdown="The current ratio was {c2} [1].",
        claims=[claim.model_copy(update={"provenance": prov})],
    )
    out, problems = resolve_calcs(ans, {}, {"c#1": TABLE})
    assert problems == []
    c = out.claims[0]
    assert c.display == "1.97x" and c.unit == "ratio" and c.value == D(1577) / D(800)
    assert out.answer_markdown == "The current ratio was 1.97x [1]."


def test_a_display_unit_that_does_not_fit_the_unit_removes_the_calc() -> None:
    claim = calc_claim()
    prov = claim.provenance.model_copy(update={"display_unit": "usd"})  # type: ignore[union-attr]
    ans = Answer(
        answer_markdown="The current ratio was {c2} [1].",
        claims=[claim.model_copy(update={"provenance": prov})],
    )
    out, problems = resolve_calcs(ans, {}, {"c#1": TABLE})
    assert out.claims == [] and "does not fit" in problems[0]


def test_a_value_the_writer_put_on_a_calc_claim_is_discarded() -> None:
    ans = Answer(
        answer_markdown="{c2} [1]",
        claims=[calc_claim(value=D(999), display="999%")],
    )
    out, _ = resolve_calcs(ans, {}, {"c#1": TABLE})
    assert out.claims[0].value == D(1577) / D(800) and out.claims[0].display == "197.1%"


def test_a_calc_that_cannot_be_checked_is_removed_with_its_marker_and_a_caveat() -> None:
    bad = calc_claim("c2", unit="USD")
    bad = bad.model_copy(
        update={
            "provenance": CalcProvenance(
                type="calc",
                expr="x1 / x2",
                inputs=[
                    quoted("x1", "c#1", "Total current assets 1,577", "1,577", "billions"),  # scale
                    quoted("x2", "c#1", "Total current liabilities 800", "800", "millions"),
                ],
            )
        }
    )
    ans = Answer(
        answer_markdown="A [1]. Bad {c2} [2]. Later [3].",
        claims=[text_claim("c1"), bad, text_claim("c3")],
    )
    out, problems = resolve_calcs(ans, {}, {"c#1": TABLE})
    assert [c.id for c in out.claims] == ["c1", "c3"]
    assert out.answer_markdown == "A [1]. Bad (not computed) . Later [2]."
    assert len(problems) == 1 and "declares millions" in problems[0]
    assert any("could not be checked" in c for c in out.caveats)
    assert out.refusal is None, "other claims survive"


def test_when_every_claim_is_removed_the_answer_says_it_has_none() -> None:
    ans = Answer(answer_markdown="{c2} [1]", claims=[calc_claim(unit="percent")])
    out, problems = resolve_calcs(ans, {}, {"c#1": TABLE})
    assert out.claims == [] and out.refusal is not None and problems
    assert "unit must be one of" in problems[0]


def test_the_calculator_ablation_removes_every_calc() -> None:
    ans = Answer(answer_markdown="{c2} [1]", claims=[calc_claim()])
    out, problems = resolve_calcs(ans, {}, {"c#1": TABLE}, enabled=False)
    assert out.claims == [] and "calculator disabled" in problems[0]


def test_an_answer_without_calcs_is_returned_unchanged() -> None:
    ans = Answer(answer_markdown="A [1]", claims=[text_claim()])
    out, problems = resolve_calcs(ans, {}, {})
    assert out is ans and problems == []


def test_provided_fact_values_are_reported_facts_and_restated_latest_values() -> None:
    reported = NumericResult(
        metric="net_income",
        cik=1,
        fiscal_year=2023,
        fiscal_period="FY",
        operation="value",
        value=D(100),
        unit="USD",
        expr="f:5",
        fact_ids=[5],
        kind="reported",
        notes=[
            Note(code="restated", text="x", latest_value=D(90), latest_fact_id=6),
        ],
    )
    derived = reported.model_copy(
        update={"kind": "derived", "expr": "f:5 + f:8", "fact_ids": [5, 8], "notes": []}
    )
    assert provided_fact_values([reported, derived]) == {5: D(100), 6: D(90)}


# --- grounding and the schema ---------------------------------------------------------------------


def test_grounding_flags_an_unevaluated_calc_and_numbers_the_words_add() -> None:
    from app.engine.compose.grounding import check_grounding

    ans = Answer(answer_markdown="{c2} [1]", claims=[calc_claim()])
    assert [v.rule for v in check_grounding(ans, [], {"c#1": TABLE})] == ["calc_not_evaluated"]
    done, _ = resolve_calcs(ans, {}, {"c#1": TABLE})
    assert check_grounding(done, [], {"c#1": TABLE}) == []
    padded = done.claims[0].model_copy(update={"text": "It rose 12% to 197.1%."})
    bad = done.model_copy(update={"claims": [padded]})
    assert [v.rule for v in check_grounding(bad, [], {"c#1": TABLE})] == ["number_not_in_calc"]


def test_the_new_plan_operations_validate_and_a_result_needs_its_periods() -> None:
    from app.engine.plan.schema import PeriodRef, QueryPlan

    for op in ("average", "cagr", "change", "ratio"):
        assert QueryPlan(intent="numeric", operation=op).operation == op  # type: ignore[arg-type]
    base: dict[str, object] = dict(
        metric="revenue",
        cik=1,
        fiscal_year=2023,
        fiscal_period="FY",
        value=D(1),
        unit="ratio",
        expr="f:1 / f:2",
        fact_ids=[1, 2],
        kind="derived",
    )
    with pytest.raises(ValidationError, match="at least two periods"):
        NumericResult(**base, operation="cagr")  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="metric_b"):
        NumericResult(**base, operation="ratio")  # type: ignore[arg-type]
    ok = NumericResult(**base, operation="ratio", metric_b="cost_of_revenue")  # type: ignore[arg-type]
    assert ok.metric_b == "cost_of_revenue"
    two = [PeriodRef(fiscal_year=2021), PeriodRef(fiscal_year=2023)]
    NumericResult(**base, operation="cagr", periods=two)  # type: ignore[arg-type]
