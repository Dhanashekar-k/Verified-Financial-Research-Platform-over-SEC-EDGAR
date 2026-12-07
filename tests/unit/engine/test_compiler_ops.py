"""The compiler's new operations (ADR-052/054): ratio over any two metrics, average, cagr, change,
and catalog metrics that average a balance over two year ends.

The compiler runs against a fake connection that serves ``facts`` rows from a dict, so the SQL text
is not exercised here (tests/integration/test_compiler_pg.py does that); the rules are. Every
result's ``expr`` is re-executed from its facts and must equal its value: that is the property the
verifier and the calculator rely on.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from app.engine.answer import ExprProvenance
from app.engine.compose.calc import evaluate_arithmetic
from app.engine.plan.catalog import MetricDef, definition_sha, load_catalog
from app.engine.plan.compiler import compile_plan
from app.engine.plan.schema import (
    CompanyRef,
    NotFound,
    NumericResult,
    PeriodRef,
    QueryPlan,
    UnsupportedPlan,
)

D = Decimal
CIK = 1
CATALOG: dict[str, MetricDef] = {
    "revenue": MetricDef(unit="USD", period_type="duration", tags=["Revenues"]),
    "net_income": MetricDef(unit="USD", period_type="duration", tags=["NetIncomeLoss"]),
    "total_assets": MetricDef(unit="USD", period_type="instant", tags=["Assets"]),
    "avg_total_assets": MetricDef(unit="USD", average_of="total_assets"),
    "roa": MetricDef(unit="ratio", formula="net_income / avg_total_assets"),
    "net_margin": MetricDef(unit="ratio", formula="net_income / revenue"),
}
TAGS = {"revenue": "Revenues", "net_income": "NetIncomeLoss", "total_assets": "Assets"}
INSTANT = {"total_assets"}


class FakeConn:
    """Serves the compiler's two queries from ``facts[(cik, metric, fiscal_year)] = value``."""

    def __init__(self, facts: dict[tuple[int, str, int], str | int]) -> None:
        self.rows: list[tuple[Any, ...]] = []
        self.ids: dict[int, Decimal] = {}
        for n, ((cik, metric, fy), value) in enumerate(sorted(facts.items()), start=1):
            qtrs = 0 if metric in INSTANT else 4
            self.rows.append(
                (
                    n,
                    n,
                    cik,
                    TAGS[metric],
                    "USD",
                    qtrs,
                    date(fy, 12, 31),
                    D(value),
                    "10-K",
                    False,
                    None,
                )
            )
            self.ids[n] = D(value)
        self._result: list[tuple[Any, ...]] = []

    def execute(self, sql: str, params: Any = None) -> FakeConn:
        if "is_latest" in sql:
            self._result = []
            return self
        ciks, tags, fy, fp, _taxonomy = params
        assert fp == "FY"
        self._result = [r for r in self.rows if r[2] in ciks and r[3] in tags and r[6].year == fy]
        return self

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self._result


def fy(*years: int) -> list[PeriodRef]:
    return [PeriodRef(fiscal_year=y) for y in years]


def plan(op: str, metrics: list[str], periods: list[PeriodRef]) -> QueryPlan:
    # model_construct: this file's catalog has metrics the shipped catalog does not
    return QueryPlan.model_construct(
        intent="numeric",
        companies=[CompanyRef(mention="X", cik=CIK)],
        periods=periods,
        metrics=metrics,
        operation=op,
        narrative_topics=[],
        section_hints=[],
        period_text=None,
        needs_clarification=None,
        assumptions=[],
    )


def run(
    facts: dict[tuple[int, str, int], str | int], op: str, metrics: list[str], *years: int
) -> tuple[list[NumericResult], list[NotFound], FakeConn]:
    conn = FakeConn(facts)
    out = compile_plan(
        plan(op, metrics, fy(*years)),
        conn,
        catalog=CATALOG,
        verified=set(),  # type: ignore[arg-type]
    )
    return out.results, out.not_found, conn


def reexecute(result: NumericResult, conn: FakeConn) -> Decimal:
    """The result's expression over its own facts: what a verifier would recompute."""
    names: dict[str, int] = {}

    def name(m: re.Match[str]) -> str:
        names[f"_f{len(names)}"] = int(m[1])
        return f" _f{len(names) - 1} "

    py = re.sub(r"f:(-?[0-9]+)", name, result.expr)
    return evaluate_arithmetic(py, {k: conn.ids[v] for k, v in names.items()})


def facts(**series: dict[int, int | str]) -> dict[tuple[int, str, int], str | int]:
    return {(CIK, m, y): v for m, by_year in series.items() for y, v in by_year.items()}


# --- ratio over any two metrics -----------------------------------------------------------------


def test_ratio_divides_the_first_metric_by_the_second_and_re_executes() -> None:
    results, missing, conn = run(
        facts(net_income={2023: 30}, revenue={2023: 200_000_000}),
        "ratio",
        ["net_income", "revenue"],
        2023,
    )
    (r,) = results
    assert missing == [] and r.operation == "ratio" and r.metric == "net_income"
    assert r.metric_b == "revenue" and r.unit == "ratio" and r.kind == "derived"
    assert r.value == D(30) / D(200_000_000) and reexecute(r, conn) == r.value
    assert len(r.fact_ids) == 2


def test_ratio_of_a_balance_over_a_flow_does_not_need_matching_dates_inside_the_year() -> None:
    results, missing, _ = run(
        facts(total_assets={2023: 400_000_000}, revenue={2023: 200_000_000}),
        "ratio",
        ["revenue", "total_assets"],
        2023,
    )
    assert missing == [] and results[0].value == D("0.5")


@pytest.mark.parametrize(
    ("denominator", "reason"),
    [
        (0, "division_by_zero"),
        (-5_000_000, "nonpositive_denominator"),
        (10, "near_zero_denominator"),
    ],
)
def test_ratio_refuses_a_bad_divisor(denominator: int, reason: str) -> None:
    results, missing, _ = run(
        facts(net_income={2023: 30}, revenue={2023: denominator}),
        "ratio",
        ["net_income", "revenue"],
        2023,
    )
    assert results == [] and [n.reason for n in missing] == [reason]
    assert missing[0].metric == "net_income / revenue"


def test_ratio_names_the_input_it_could_not_find() -> None:
    _, missing, _ = run(facts(net_income={2023: 30}), "ratio", ["net_income", "revenue"], 2023)
    assert missing[0].reason == "missing_input" and missing[0].missing_inputs == ["revenue"]


def test_one_ratio_metric_is_still_a_plain_value() -> None:
    results, _, _ = run(
        facts(net_income={2023: 30_000_000}, revenue={2023: 200_000_000}),
        "ratio",
        ["net_margin"],
        2023,
    )
    assert results[0].operation == "value" and results[0].metric == "net_margin"


@pytest.mark.parametrize("metrics", [["net_income"], ["net_income", "revenue", "total_assets"]])
def test_a_ratio_plan_that_is_neither_a_pair_nor_ratio_metrics_is_unsupported(
    metrics: list[str],
) -> None:
    with pytest.raises(UnsupportedPlan):
        run({}, "ratio", metrics, 2023)


# --- average, change, cagr ----------------------------------------------------------------------


def test_average_is_the_mean_over_the_named_periods() -> None:
    series = {2021: 100_000_000, 2022: 200_000_000, 2023: 600_000_000}
    results, _, conn = run(facts(revenue=series), "average", ["revenue"], 2021, 2022, 2023)
    (r,) = results
    assert r.value == D(300_000_000) and r.operation == "average" and r.fiscal_year == 2023
    assert [p.fiscal_year for p in r.periods] == [2021, 2022, 2023]
    assert r.expr.endswith(") / 3") and reexecute(r, conn) == r.value


def test_average_with_a_missing_year_says_which_one() -> None:
    results, missing, _ = run(
        facts(revenue={2021: 1, 2023: 3}), "average", ["revenue"], 2021, 2022, 2023
    )
    assert results == [] and missing[0].reason == "missing_input" and "FY2022" in missing[0].detail


def test_change_is_the_last_period_minus_the_first() -> None:
    results, _, conn = run(
        facts(revenue={2021: 100_000_000, 2023: 130_000_000}), "change", ["revenue"], 2021, 2023
    )
    r = results[0]
    assert r.value == D(30_000_000) and r.unit == "USD" and r.operation == "change"
    assert reexecute(r, conn) == r.value and not r.companion


# --- a movement in both forms (ADR-103) ---------------------------------------------------------


@pytest.mark.parametrize(("op", "other"), [("growth", "change"), ("change", "growth")])
def test_a_movement_plan_returns_the_asked_form_and_then_the_other(op: str, other: str) -> None:
    results, missing, conn = run(
        facts(revenue={2022: 100_000_000, 2023: 125_000_000}), op, ["revenue"], 2022, 2023
    )
    first, second = results
    assert missing == [] and (first.operation, second.operation) == (op, other)
    assert (first.companion, second.companion) == (False, True)
    values = {r.operation: r.value for r in results}
    assert values == {"change": D(25_000_000), "growth": D("0.25")}
    assert {r.operation: r.unit for r in results} == {"change": "USD", "growth": "ratio"}
    assert [p.fiscal_year for p in second.periods] == [2022, 2023]
    assert all(reexecute(r, conn) == r.value for r in results), "each has its own provenance"
    assert set(first.fact_ids) == set(second.fact_ids)


def test_a_one_period_growth_plan_also_gives_the_amount_over_the_year_before() -> None:
    results, _, _ = run(
        facts(revenue={2022: 100_000_000, 2023: 90_000_000}), "growth", ["revenue"], 2023
    )
    assert [(r.operation, r.value) for r in results] == [
        ("growth", D("-0.1")),
        ("change", D(-10_000_000)),
    ]
    assert [p.fiscal_year for p in results[1].periods] == [2022, 2023]


def test_the_companion_rate_of_a_long_change_is_measured_from_the_first_period() -> None:
    results, _, _ = run(
        facts(revenue={2021: 100_000_000, 2022: 500_000_000, 2023: 150_000_000}),
        "change",
        ["revenue"],
        2021,
        2022,
        2023,
    )
    assert results[1].value == D("0.5")
    assert [p.fiscal_year for p in results[1].periods] == [2021, 2023]


@pytest.mark.parametrize(
    ("base", "reason"), [(-5_000_000, "growth_base_nonpositive"), (10, "near_zero_denominator")]
)
def test_an_amount_whose_percent_means_nothing_says_why(base: int, reason: str) -> None:
    results, missing, _ = run(
        facts(net_income={2022: base, 2023: 20_000_000}), "change", ["net_income"], 2022, 2023
    )
    assert [r.operation for r in results] == ["change"]
    assert [n.reason for n in missing] == [reason]
    assert missing[0].detail.startswith("percent change: ") and missing[0].fiscal_year == 2023


def test_a_refused_growth_plan_gains_nothing() -> None:
    results, missing, _ = run(
        facts(net_income={2022: -5_000_000, 2023: 20_000_000}), "growth", ["net_income"], 2023
    )
    assert results == [] and [n.reason for n in missing] == ["growth_base_nonpositive"]


def test_a_ratio_metrics_change_has_no_companion() -> None:
    results, missing, _ = run(
        facts(
            net_income={2022: 10_000_000, 2023: 30_000_000},
            revenue={2022: 100_000_000, 2023: 120_000_000},
        ),
        "change",
        ["net_margin"],
        2022,
        2023,
    )
    assert [r.operation for r in results] == ["change"] and missing == []


@pytest.mark.parametrize("op", ["value", "trend", "average", "cagr"])
def test_no_other_operation_gains_a_result(op: str) -> None:
    results, _, _ = run(
        facts(revenue={2021: 100_000_000, 2022: 110_000_000, 2023: 130_000_000}),
        op,
        ["revenue"],
        2021,
        2022,
        2023,
    )
    assert results and not any(r.companion for r in results)


def test_change_of_a_ratio_metric_is_in_fractions_of_a_point() -> None:
    results, _, _ = run(
        facts(
            net_income={2022: 10_000_000, 2023: 30_000_000},
            revenue={2022: 100_000_000, 2023: 120_000_000},
        ),
        "change",
        ["net_margin"],
        2022,
        2023,
    )
    assert results[0].unit == "ratio" and results[0].value == D("0.25") - D("0.1")


def test_change_with_no_base_year_is_growth_base_missing() -> None:
    _, missing, _ = run(facts(revenue={2023: 1_000_000}), "change", ["revenue"], 2021, 2023)
    assert missing[0].reason == "growth_base_missing"


def test_cagr_is_the_compound_rate_and_re_executes_exactly() -> None:
    results, _, conn = run(
        facts(revenue={2020: 100_000_000, 2023: 250_000_000}), "cagr", ["revenue"], 2020, 2023
    )
    (r,) = results
    expected = (D(250) / D(100)) ** (D(1) / D(3)) - 1
    assert r.value == expected and r.unit == "ratio" and r.operation == "cagr"
    assert r.expr == f"(f:{r.fact_ids[0]} / f:{r.fact_ids[1]}) ** (1 / 3) - 1".replace(
        f"f:{r.fact_ids[0]} / f:{r.fact_ids[1]}", r.expr[1 : r.expr.index(")")]
    )
    assert reexecute(r, conn) == r.value
    ExprProvenance(type="expr", expr=r.expr, fact_ids=r.fact_ids)  # inside the 4.3 grammar


def test_cagr_ignores_the_years_between_the_ends() -> None:
    both, _, _ = run(
        facts(revenue={2020: 100_000_000, 2021: 1, 2022: 7, 2023: 250_000_000}),
        "cagr",
        ["revenue"],
        2020,
        2021,
        2022,
        2023,
    )
    assert both[0].value == (D(250) / D(100)) ** (D(1) / D(3)) - 1


@pytest.mark.parametrize(
    ("start", "end"), [(0, 100_000_000), (-5_000_000, 100_000_000), (100_000_000, -1)]
)
def test_cagr_needs_a_positive_value_at_both_ends(start: int, end: int) -> None:
    results, missing, _ = run(
        facts(revenue={2020: start, 2023: end}), "cagr", ["revenue"], 2020, 2023
    )
    assert results == [] and missing[0].reason == "growth_base_nonpositive"


def test_cagr_from_a_tiny_base_is_refused() -> None:
    _, missing, _ = run(
        facts(revenue={2020: 10, 2023: 100_000_000}), "cagr", ["revenue"], 2020, 2023
    )
    assert missing[0].reason == "near_zero_denominator"


@pytest.mark.parametrize(
    ("op", "metrics", "years"),
    [
        ("cagr", ["revenue"], (2022, 2023)),  # fewer than three fiscal years
        ("cagr", ["net_margin"], (2020, 2023)),  # a rate of a ratio
        ("cagr", ["revenue"], (2023,)),
        ("average", ["revenue"], (2023,)),
        ("change", ["revenue"], (2023,)),
    ],
)
def test_ops_that_cannot_be_computed_are_unsupported(
    op: str, metrics: list[str], years: tuple[int, ...]
) -> None:
    with pytest.raises(UnsupportedPlan):
        run({}, op, metrics, *years)


def test_cagr_and_average_of_quarters_are_rejected_or_like() -> None:
    quarterly = QueryPlan(
        intent="numeric",
        companies=[CompanyRef(mention="X", cik=CIK)],
        periods=[
            PeriodRef(fiscal_year=2020, fiscal_period="Q1"),
            PeriodRef(fiscal_year=2023, fiscal_period="Q1"),
        ],
        metrics=["revenue"],
        operation="cagr",
    )
    with pytest.raises(UnsupportedPlan, match="fiscal years"):
        compile_plan(quarterly, FakeConn({}), catalog=CATALOG, verified=set())  # type: ignore[arg-type]


# --- catalog metrics that average a balance (ADR-054) -------------------------------------------


def test_a_catalog_average_feeds_a_ratio_like_roa() -> None:
    results, missing, conn = run(
        facts(
            net_income={2023: 60_000_000},
            total_assets={2022: 400_000_000, 2023: 800_000_000},
        ),
        "value",
        ["roa"],
        2023,
    )
    (r,) = results
    assert missing == [] and r.value == D(60_000_000) / D(600_000_000)
    assert len(r.fact_ids) == 3 and r.kind == "derived"
    assert "/ 2" in r.expr and reexecute(r, conn) == r.value


def test_a_catalog_average_without_the_prior_year_end_is_missing_input() -> None:
    results, missing, _ = run(
        facts(net_income={2023: 60_000_000}, total_assets={2023: 800_000_000}),
        "value",
        ["roa"],
        2023,
    )
    assert results == [] and missing[0].reason == "missing_input"
    assert "FY2022" in missing[0].detail


def test_the_average_balance_is_itself_a_metric() -> None:
    results, _, _ = run(
        facts(total_assets={2022: 400_000_000, 2023: 800_000_000}),
        "value",
        ["avg_total_assets"],
        2023,
    )
    assert results[0].value == D(600_000_000)


def test_catalog_average_rules(tmp_path: Any) -> None:
    from app.engine.plan.catalog import load_catalog as load

    def write(body: str) -> Any:
        path = tmp_path / "c.yaml"
        path.write_text(body)
        return path

    base = "a:\n  unit: USD\n  period_type: instant\n  tags: [T]\n"
    assert load(write(base + "b:\n  unit: USD\n  average_of: a\n"))["b"].average_of == "a"
    with pytest.raises(ValueError, match="not another catalog metric"):
        load(write(base + "b:\n  unit: USD\n  average_of: zzz\n"))
    with pytest.raises(ValueError, match="not another catalog metric"):
        load(write(base + "b:\n  unit: USD\n  average_of: b\n"))
    with pytest.raises(ValueError, match="not itself an average"):
        load(write(base + "b:\n  unit: USD\n  average_of: a\nc:\n  unit: USD\n  average_of: b\n"))
    with pytest.raises(ValueError, match="stands alone"):
        load(
            write(base + "b:\n  unit: USD\n  average_of: a\n  tags: [T]\n  period_type: instant\n")
        )


def test_adding_average_of_did_not_move_any_existing_definition_sha() -> None:
    """The reviewed list pins each metric's sha; a new field that entered the payload would
    invalidate every verification."""
    shipped = load_catalog()
    from app.engine.plan.catalog import load_verified_metrics

    assert load_verified_metrics(catalog=shipped), "the verified list still matches the catalog"
    assert definition_sha(shipped["revenue"]) == definition_sha(
        MetricDef.model_validate(shipped["revenue"].model_dump())
    )


# --- the metrics added for analyst_v2 compile from the shipped catalog (ADR-054) -----------------


class TagConn(FakeConn):
    """Facts keyed by (cik, tag, fiscal_year); instant or duration follows the shipped catalog."""

    def __init__(self, by_tag: dict[tuple[int, str, int], int]) -> None:
        shipped = load_catalog()
        instants = {t for m in shipped.values() if m.period_type == "instant" for t in m.tags or []}
        self.rows = []
        self.ids = {}
        for n, ((cik, tag, year), value) in enumerate(sorted(by_tag.items()), start=1):
            qtrs = 0 if tag in instants else 4
            self.rows.append(
                (n, n, cik, tag, "USD", qtrs, date(year, 12, 31), D(value), "10-K", False, None)
            )
            self.ids[n] = D(value)
        self._result = []


def shipped(by_tag: dict[tuple[int, str, int], int], metric: str, year: int = 2023) -> Any:
    out = compile_plan(
        QueryPlan(
            intent="numeric",
            companies=[CompanyRef(mention="X", cik=CIK)],
            periods=fy(year),
            metrics=[metric],
            operation="value",
        ),
        TagConn(by_tag),  # type: ignore[arg-type]
        verified=set(),
    )
    return out, TagConn(by_tag)


M = 1_000_000
PRETAX = (
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"
)


@pytest.mark.parametrize(
    ("metric", "tags", "expected"),
    [
        (
            "current_ratio",
            {"AssetsCurrent": 150 * M, "LiabilitiesCurrent": 100 * M},
            D("1.5"),
        ),
        (
            "quick_ratio",
            {"AssetsCurrent": 150 * M, "InventoryNet": 50 * M, "LiabilitiesCurrent": 100 * M},
            D("1"),
        ),
        ("working_capital", {"AssetsCurrent": 150 * M, "LiabilitiesCurrent": 100 * M}, D(50 * M)),
        (
            "total_debt",
            {"DebtCurrent": 10 * M, "LongTermDebtNoncurrent": 90 * M},
            D(100 * M),
        ),
        (
            "debt_to_equity",
            {
                "DebtCurrent": 10 * M,
                "LongTermDebtNoncurrent": 90 * M,
                "StockholdersEquity": 200 * M,
            },
            D("0.5"),
        ),
        (
            "interest_coverage",
            {"OperatingIncomeLoss": 60 * M, "InterestExpense": 20 * M},
            D(3),
        ),
        (
            "free_cash_flow",
            {
                "NetCashProvidedByUsedInOperatingActivities": 90 * M,
                "PaymentsToAcquirePropertyPlantAndEquipment": 30 * M,
            },
            D(60 * M),
        ),
        (
            "capex_intensity",
            {"PaymentsToAcquirePropertyPlantAndEquipment": 30 * M, "Revenues": 300 * M},
            D("0.1"),
        ),
        (
            "payout_ratio",
            {"PaymentsOfDividendsCommonStock": 20 * M, "NetIncomeLoss": 80 * M},
            D("0.25"),
        ),
        (
            "effective_tax_rate",
            {
                "IncomeTaxExpenseBenefit": 20 * M,
                PRETAX: 80 * M,
            },
            D("0.25"),
        ),
    ],
)
def test_the_added_single_year_metrics_compile(
    metric: str, tags: dict[str, int], expected: Decimal
) -> None:
    by_tag = {(CIK, tag, 2023): v for tag, v in tags.items()}
    out, conn = shipped(by_tag, metric)
    assert out.not_found == [], out.not_found
    (r,) = out.results
    assert r.value == expected and reexecute(r, conn) == r.value


@pytest.mark.parametrize(
    ("metric", "extra", "expected"),
    [
        (
            "roa",
            {"NetIncomeLoss": {2023: 60 * M}, "Assets": {2022: 400 * M, 2023: 800 * M}},
            D("0.1"),
        ),
        (
            "roe",
            {"NetIncomeLoss": {2023: 60 * M}, "StockholdersEquity": {2022: 100 * M, 2023: 300 * M}},
            D("0.3"),
        ),
        (
            "asset_turnover",
            {"Revenues": {2023: 300 * M}, "Assets": {2022: 400 * M, 2023: 600 * M}},
            D("0.6"),
        ),
        (
            "inventory_turnover",
            {"CostOfRevenue": {2023: 90 * M}, "InventoryNet": {2022: 20 * M, 2023: 40 * M}},
            D(3),
        ),
        (
            "days_sales_outstanding",
            {
                "Revenues": {2023: 365 * M},
                "AccountsReceivableNetCurrent": {2022: 20 * M, 2023: 40 * M},
            },
            D(30),
        ),
    ],
)
def test_the_added_ratios_over_an_average_balance_compile(
    metric: str, extra: dict[str, dict[int, int]], expected: Decimal
) -> None:
    by_tag = {(CIK, tag, y): v for tag, series in extra.items() for y, v in series.items()}
    out, conn = shipped(by_tag, metric)
    assert out.not_found == [], out.not_found
    (r,) = out.results
    assert r.value == expected and reexecute(r, conn) == r.value


def test_negative_equity_abstains_on_debt_to_equity() -> None:
    by_tag = {
        (CIK, "DebtCurrent", 2023): 10 * M,
        (CIK, "LongTermDebtNoncurrent", 2023): 90 * M,
        (CIK, "StockholdersEquity", 2023): -50 * M,
    }
    out, _ = shipped(by_tag, "debt_to_equity")
    assert out.results == [] and out.not_found[0].reason == "nonpositive_denominator"


@pytest.mark.parametrize("every", [False, True])
def test_a_restated_prior_year_end_in_an_average_is_noted_when_asked(every: bool) -> None:
    conn = TagConn(
        {
            (CIK, "NetIncomeLoss", 2023): 60 * M,
            (CIK, "Assets", 2022): 400 * M,
            (CIK, "Assets", 2023): 800 * M,
        }
    )
    conn.rows = [
        (*r[:9], True, None) if r[3] == "Assets" and r[6].year == 2022 else r for r in conn.rows
    ]
    calls = {"n": 0}
    original = conn.execute

    def execute(sql: str, params: Any = None) -> Any:
        if "is_latest" in sql:  # the restated version of the 2022 balance
            calls["n"] += 1
            conn._result = [(99, D(390 * M))]
            return conn
        return original(sql, params)

    conn.execute = execute  # type: ignore[method-assign]
    out = compile_plan(
        QueryPlan(
            intent="numeric",
            companies=[CompanyRef(mention="X", cik=CIK)],
            periods=fy(2023),
            metrics=["roa"],
            operation="value",
        ),
        conn,  # type: ignore[arg-type]
        verified=set(),
        every_restatement=every,
    )
    (r,) = out.results
    restated = [n for n in r.notes if n.code == "restated"]
    assert calls["n"] >= 1
    if every:
        assert restated and "the year before FY2023" in restated[0].text
    else:  # the prior year end is not a year the answer is about
        assert restated == []


@pytest.mark.parametrize(
    ("latest", "noted"), [(6_177_000_000, False), (6_190_000_000, False), (6_300_000_000, True)]
)
def test_a_restatement_is_noted_only_when_the_shown_figure_changes(
    latest: int, noted: bool
) -> None:
    conn = TagConn({(CIK, "NetIncomeLoss", 2023): 6_177_400_000})
    conn.rows = [(*r[:9], True, None) for r in conn.rows]
    original = conn.execute

    def execute(sql: str, params: Any = None) -> Any:
        if "is_latest" in sql:
            conn._result = [(99, D(latest))]
            return conn
        return original(sql, params)

    conn.execute = execute  # type: ignore[method-assign]
    out = compile_plan(
        QueryPlan(
            intent="numeric",
            companies=[CompanyRef(mention="X", cik=CIK)],
            periods=fy(2023),
            metrics=["net_income"],
            operation="value",
        ),
        conn,  # type: ignore[arg-type]
        verified=set(),
    )
    assert bool(out.results[0].notes) is noted


def test_label_shifts_turn_each_companys_own_year_into_its_own_key() -> None:
    """Company 1 names a year by the calendar year it ends in (shift 1), company 2 does not. The
    plan's 2024 is key 2023 for the first and key 2024 for the second."""
    conn = TagConn(
        {
            (1, "NetIncomeLoss", 2023): 15 * M,
            (1, "NetIncomeLoss", 2024): 99 * M,
            (2, "NetIncomeLoss", 2023): 98 * M,
            (2, "NetIncomeLoss", 2024): 7 * M,
        }
    )
    both = [CompanyRef(mention="A", cik=1), CompanyRef(mention="B", cik=2)]
    ask = QueryPlan(
        intent="numeric",
        companies=both,
        periods=fy(2024),
        metrics=["net_income"],
        operation="compare",
    )
    out = compile_plan(ask, conn, label_shifts={1: 1, 2: 0}, verified=set())  # type: ignore[arg-type]
    values = {(r.cik, r.operation): (r.fiscal_year, r.value) for r in out.results}
    assert values[(1, "value")] == (2023, D(15 * M))
    assert values[(2, "value")] == (2024, D(7 * M))
    assert values[(1, "difference")] == (2023, D(8 * M))  # keyed as the higher company's year
    ranked = compile_plan(
        ask.model_copy(update={"operation": "rank"}),
        conn,  # type: ignore[arg-type]
        label_shifts={1: 1, 2: 0},
        verified=set(),
    )
    assert [(r.cik, r.fiscal_year, r.rank) for r in ranked.results] == [(1, 2023, 1), (2, 2024, 2)]
    grown = compile_plan(
        QueryPlan(
            intent="numeric",
            companies=both[:1],
            periods=fy(2024, 2025),
            metrics=["net_income"],
            operation="growth",
        ),
        conn,  # type: ignore[arg-type]
        label_shifts={1: 1},
        verified=set(),
    )
    assert grown.results[0].fiscal_year == 2024 and grown.results[0].value == D("5.6")
