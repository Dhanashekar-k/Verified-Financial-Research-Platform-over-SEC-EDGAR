"""Scale of a displayed number, for every compiler operation, every display unit and the calc path.

Why (Sprint C, item 2): dev fb-02608 read 2.8% as 281.4%, fb-04784 0.2 points as 18.4%, and
fb-04417 "$5.2 billion" as "$5,174". Each is the same class of defect: a number scaled twice,
once by
the writer's calc expression (``(x1/x2)*100``, ``x1/1000000``) and once by ``format_value``, which
applies the display unit's scale itself. The contract is that a value is in base units (a ratio is
a fraction, an amount is dollars or shares) and only ``format_value`` scales it for a reader.

Three layers, each checked at known inputs:
1. the compiler's operations (value, growth, ratio, average, change, cagr) produce values in base
   units and ``format_result`` writes them;
2. ``format_value`` for every unit and display unit it accepts;
3. the calc claim: writer expressions with and without their own scale conversion.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.engine.answer import Answer, CalcInput, CalcProvenance, Claim
from app.engine.compose.calc import resolve_calcs, strip_rescale
from app.engine.compose.format import format_result, format_value
from app.engine.plan.catalog import FITS_UNIT
from tests.unit.engine.test_compiler_ops import facts, run

D = Decimal

# --- 1. compiler operations ---------------------------------------------------------------------

REVENUE = {2021: 1_000_000_000, 2022: 1_100_000_000, 2023: 1_210_000_000}


def only(results: list) -> object:  # type: ignore[type-arg]
    asked = [r for r in results if not r.companion]  # ADR-103 adds the other form
    assert len(asked) == 1
    return asked[0]


@pytest.mark.parametrize(
    ("op", "metrics", "years", "series", "value", "shown"),
    [
        ("value", ["revenue"], (2023,), {"revenue": REVENUE}, D(1_210_000_000), "$1.2 billion"),
        ("growth", ["revenue"], (2022, 2023), {"revenue": REVENUE}, D("0.1"), "10.0%"),
        ("cagr", ["revenue"], (2021, 2023), {"revenue": REVENUE}, D("0.1"), "10.0%"),
        ("average", ["revenue"], (2021, 2022, 2023), {"revenue": REVENUE}, None, "$1.1 billion"),
        (
            "change",
            ["revenue"],
            (2021, 2023),
            {"revenue": REVENUE},
            D(210_000_000),
            "$210.0 million",
        ),
        (
            "ratio",
            ["net_income", "revenue"],
            (2023,),
            {"net_income": {2023: 121_000_000}, "revenue": REVENUE},
            D("0.1"),
            "10.0%",
        ),
        (
            "value",
            ["net_margin"],
            (2023,),
            {"net_income": {2023: 121_000_000}, "revenue": REVENUE},
            D("0.1"),
            "10.0%",
        ),
        (
            "change",
            ["net_margin"],
            (2022, 2023),
            {"net_income": {2022: 66_000_000, 2023: 121_000_000}, "revenue": REVENUE},
            D("0.04"),
            "4.0 percentage points",  # a change in a margin is in points, not percent
        ),
        (
            "value",
            ["roa"],
            (2023,),
            {
                "net_income": {2023: 60_000_000},
                "total_assets": {2022: 400_000_000, 2023: 800_000_000},
            },
            D("0.1"),
            "10.0%",
        ),
    ],
)
def test_a_compiled_value_is_in_base_units_and_written_once(
    op: str,
    metrics: list[str],
    years: tuple[int, ...],
    series: dict[str, dict[int, int]],
    value: D | None,
    shown: str,
) -> None:
    results, missing, _ = run(facts(**series), op, metrics, *years)  # type: ignore[arg-type]
    assert missing == []
    r = only(results)
    if value is not None:
        assert abs(r.value - value) < D("1e-12"), r.value  # type: ignore[attr-defined]
    assert format_result(r) == shown  # type: ignore[arg-type]


# --- 2. every unit and display unit -------------------------------------------------------------

FORMATS = [
    ("USD", "usd", D(5_174_000_000), "$5.2 billion"),
    ("USD", "usd", D(1_500_000), "$1.5 million"),
    ("USD", "usd", D(999), "$999"),
    ("USD", "usd", D(-2_300_000_000), "-$2.3 billion"),
    ("USD", None, D(5_174_000_000), "$5.2 billion"),
    ("ratio", "percent", D("0.028"), "2.8%"),
    ("ratio", "percent", D("-0.0004"), "0.0%"),  # never "-0.0%"
    ("ratio", None, D("0.028"), "2.8%"),
    ("ratio", "points", D("0.004"), "0.4 percentage points"),
    ("ratio", "points", D("-0.0004"), "0.0 percentage points"),  # never "-0.0"
    ("ratio", "multiple", D("1.97125"), "1.97x"),
    ("ratio", "days", D("45.34"), "45.3 days"),
    ("shares", "shares", D(15_700_000_000), "15.7 billion shares"),
    ("shares", None, D(15_700_000_000), "15.7 billion shares"),
    ("USD/shares", "usd_per_share", D("6.13"), "$6.13 per share"),
    ("USD/shares", None, D("6.13"), "$6.13 per share"),
]


@pytest.mark.parametrize(("unit", "display", "value", "shown"), FORMATS)
def test_format_value_writes_each_display_unit_once(
    unit: str, display: str | None, value: D, shown: str
) -> None:
    assert format_value(value, unit, display) == shown


def test_every_display_unit_a_unit_accepts_is_covered_above() -> None:
    covered = {(u, d) for u, d, _, _ in FORMATS if d is not None}
    assert covered == {(u, d) for u, ds in FITS_UNIT.items() for d in ds}


@pytest.mark.parametrize(
    ("unit", "display"), [("USD", "percent"), ("ratio", "usd"), ("shares", "days")]
)
def test_a_display_unit_that_does_not_fit_the_unit_is_refused(unit: str, display: str) -> None:
    with pytest.raises(ValueError):
        format_value(D(1), unit, display)


# --- 3. the calc claim --------------------------------------------------------------------------

TABLE = "Revenue | $ | 39,403 | $ | 39,528 | $ | 40,339 | Net earnings | 1,228 | 897 | 1,233"
PASSAGES = {"c#1": "(in millions) " + TABLE}


def quoted(ref: str, number: str, quote: str) -> CalcInput:
    return CalcInput(ref=ref, chunk_id="c#1", quote=quote, number=number, scale="millions")


def one_calc(expr: str, unit: str, display: str | None, inputs: list[CalcInput]) -> Claim:
    return Claim(
        id="c1",
        kind="numeric_derived",
        text="The figure is {c1}.",
        unit=unit,  # type: ignore[arg-type]
        provenance=CalcProvenance(type="calc", expr=expr, inputs=inputs, display_unit=display),  # type: ignore[arg-type]
    )


def resolved(claim: Claim) -> Claim:
    out, problems = resolve_calcs(Answer(answer_markdown="{c1}", claims=[claim]), {}, PASSAGES)
    assert problems == [], problems
    return out.claims[0]


MARGIN_INPUTS = [
    quoted("x1", "1,228", "Net earnings | 1,228"),
    quoted("x2", "39,403", "Revenue | $ | 39,403"),
]


@pytest.mark.parametrize(
    "expr",
    ["x1/x2", "(x1/x2)*100", "100*(x1/x2)", "x1/x2*100", "((x1/x2)*100)"],
)
def test_a_percentage_is_written_once_whatever_the_writer_did(expr: str) -> None:
    got = resolved(one_calc(expr, "ratio", "percent", MARGIN_INPUTS))
    assert got.display == "3.1%", (expr, got.display)
    assert abs(got.value - D(1228) / D(39403)) < D("1e-12")  # type: ignore[operator]


def test_the_three_year_average_margin_of_fb_02608_is_2_8_percent() -> None:
    inputs = [
        quoted("x1", "1,228", "Net earnings | 1,228"),
        quoted("x2", "39,403", "Revenue | $ | 39,403"),
        quoted("x3", "897", "Net earnings | 1,228 | 897"),
        quoted("x4", "39,528", "Revenue | $ | 39,403 | $ | 39,528"),
        quoted("x5", "1,233", "Net earnings | 1,228 | 897 | 1,233"),
        quoted("x6", "40,339", "Revenue | $ | 39,403 | $ | 39,528 | $ | 40,339"),
    ]
    got = resolved(one_calc("((x1/x2+x3/x4+x5/x6)/3)*100", "ratio", "percent", inputs))
    assert got.display == "2.8%" and got.text == "The figure is 2.8%."
    assert got.provenance.expr == "(x1/x2+x3/x4+x5/x6)/3"  # type: ignore[union-attr]


def test_a_change_in_margin_of_fb_04784_is_a_fraction_before_it_is_shown() -> None:
    inputs = [
        quoted("x1", "1,228", "Net earnings | 1,228"),
        quoted("x2", "39,403", "Revenue | $ | 39,403"),
        quoted("x3", "897", "Net earnings | 1,228 | 897"),
        quoted("x4", "39,528", "Revenue | $ | 39,403 | $ | 39,528"),
    ]
    got = resolved(one_calc("(x1/x2-x3/x4)*100", "ratio", "percent", inputs))
    assert got.display == "0.8%" and abs(got.value - D("0.0084724")) < D("0.000001")  # type: ignore[operator]


@pytest.mark.parametrize("expr", ["x1", "x1/1000000", "x1*1000", "x1/1000"])
def test_an_amount_is_in_base_units_whatever_scale_the_writer_divided_by(expr: str) -> None:
    got = resolved(one_calc(expr, "USD", "usd", [quoted("x1", "39,403", "Revenue | $ | 39,403")]))
    assert got.value == D(39_403_000_000) and got.display == "$39.4 billion"


def test_a_share_count_is_in_base_units_too() -> None:
    claim = one_calc(
        "x1/1000000", "shares", "shares", [quoted("x1", "1,228", "Net earnings | 1,228")]
    )
    got = resolved(claim)
    assert got.value == D(1_228_000_000) and got.display == "1.2 billion shares"


@pytest.mark.parametrize(
    ("expr", "shown_as", "stays"),
    [
        ("x1/x2*365", "days", True),  # a day count is not a fraction: the constant is the writer's
        ("x1/x2*100", "multiple", True),  # only a percentage display applies the factor of 100
        ("x1/x2*52", "percent", True),  # not a power of ten
        (
            "(x1*100)/x2",
            "percent",
            True,
        ),  # inner constant: the writer's own arithmetic, not guessed
        ("x1/100", "usd_per_share", True),
        ("x1/x2*100", "percent", False),
        ("x1/1000000", "usd", False),
        ("1000000000*x1", "shares", False),
    ],
)
def test_strip_rescale_touches_only_a_top_level_power_of_ten_the_display_applies(
    expr: str, shown_as: str, stays: bool
) -> None:
    assert (strip_rescale(expr, shown_as) == expr) is stays


def test_the_stored_provenance_reproduces_the_stored_value() -> None:
    """The verifier re-runs ``claim.provenance``: it must give ``claim.value``, not the writer's."""
    from app.engine.compose.calc import evaluate_calc

    got = resolved(one_calc("(x1/x2)*100", "ratio", "percent", MARGIN_INPUTS))
    assert evaluate_calc(got.provenance, {}, PASSAGES) == got.value  # type: ignore[arg-type]
