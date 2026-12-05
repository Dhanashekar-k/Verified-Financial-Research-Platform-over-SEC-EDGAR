"""Check 1 and the period part of check 3 for compiled results that span more than one period.

Two false drops on dev were defects of the verifier, not of the claims (Sprint C, item 4):
- fb-03718/c1, a compiled CAGR ``(f:a / f:b) ** (1 / 2) - 1``: the re-execution did not know
  ``**`` and dropped every CAGR as "cannot be evaluated";
- fb-00711/c1, inventory turnover over an average inventory: the expression cites the prior year
  end by design, and the period check expected only the result's own year.
The matching wrong claims must still be caught.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.engine.verify.models import CheckOutcome, VerifyConfig
from app.engine.verify.numeric import check_numeric
from tests.unit.engine.verify import verify_cases as vc

D = Decimal
CFG = VerifyConfig()

END, START = 11, 12  # revenue FY2022 and FY2020 (a two-year span)
COGS, INV22, INV21, INV20 = 21, 22, 23, 24


def run(case: vc.Case) -> CheckOutcome:
    return check_numeric(case.claim, case.evidence, case.ctx, CFG)


def cagr_case(
    text: str = "Apple's revenue compound annual growth rate from FY2020 to FY2022 was 4.6%.",
    *,
    start_year: int = 2020,
) -> vc.Case:
    end, start = D("383285000000"), D("350000000000")
    value = (end / start) ** (D(1) / D(2)) - 1
    res = vc.result(
        value,
        [END, START],
        operation="cagr",
        unit="ratio",
        fiscal_year=2022,
        expr=f"(f:{END} / f:{START}) ** (1 / 2) - 1",
        periods=[vc.PeriodRef(fiscal_year=2020), vc.PeriodRef(fiscal_year=2022)],
    )
    return vc.Case(
        vc.numeric_claim(text, res, display="4.6%"),
        vc.evidence(
            vc.fact(END, end, fiscal_year=2022),
            vc.fact(START, start, fiscal_year=start_year),
        ),
        vc.context([res], vc.plan(years=[2020, 2022], operation="cagr")),
    )


def test_a_compiled_cagr_is_re_executed_and_kept() -> None:
    outcome = run(cagr_case())
    assert outcome.passed, outcome.reason


def test_a_cagr_whose_start_fact_is_of_another_year_is_caught() -> None:
    outcome = run(cagr_case(start_year=2019))
    assert outcome.checks.metadata_match == "fail"


def test_a_cagr_stating_another_value_is_caught() -> None:
    case = cagr_case()
    wrong = vc.edit(case.claim, value="0.2", display="20.0%")
    outcome = check_numeric(wrong, case.evidence, case.ctx, CFG)
    assert outcome.checks.provenance_exec == "fail"


def test_an_unbounded_power_is_refused_not_evaluated() -> None:
    bad = "(f:11 / f:12) ** 1000 - 1"
    from app.engine.verify import numeric

    facts = {
        11: vc.fact(11, "100", fiscal_year=2022),
        12: vc.fact(12, "50", fiscal_year=2020),
    }
    with pytest.raises((ValueError, ArithmeticError)):
        numeric._evaluate(bad, facts)


def turnover_case(*, prior_year: int = 2021, cogs_year: int = 2022) -> vc.Case:
    """Inventory turnover as the compiler builds it: cost of revenue over the mean of this and
    the prior year-end inventory (ADR-054)."""
    cogs, inv22, inv21 = D("31089000000"), D("12483000000"), D("10387000000")
    value = cogs / ((inv22 + inv21) / 2)
    res = vc.result(
        value,
        [COGS, INV22, INV21],
        metric="inventory_turnover",
        unit="ratio",
        fiscal_year=2022,
        expr=f"f:{COGS} / ((f:{INV22} + f:{INV21}) / 2)",
    )
    return vc.Case(
        vc.numeric_claim("Apple's inventory turnover for FY2022 was 2.72x.", res, display="2.72x"),
        vc.evidence(
            vc.fact(COGS, cogs, tag="CostOfGoodsAndServicesSold", fiscal_year=cogs_year),
            vc.fact(INV22, inv22, tag="InventoryNet", qtrs=0, fiscal_year=2022),
            vc.fact(INV21, inv21, tag="InventoryNet", qtrs=0, fiscal_year=prior_year),
        ),
        vc.context([res], vc.plan(metrics=("inventory_turnover",))),
    )


def test_a_ratio_over_an_average_balance_may_cite_the_prior_year_end() -> None:
    outcome = run(turnover_case())
    assert outcome.passed, outcome.reason


def test_the_prior_balance_must_be_exactly_one_year_back() -> None:
    outcome = run(turnover_case(prior_year=2020))
    assert outcome.checks.metadata_match == "fail"


def test_an_average_balance_does_not_license_a_flow_from_the_wrong_year() -> None:
    outcome = run(turnover_case(cogs_year=2021))
    assert outcome.checks.metadata_match == "fail"


def test_a_metric_without_an_average_balance_still_may_not_cite_the_prior_year() -> None:
    """The allowance is for ``average_of`` metrics only: a plain revenue claim citing FY2022's
    fact for FY2023 is still a wrong-year claim."""
    case = vc.revenue_case()
    wrong = vc.replace_fact(case.evidence, vc.REV23, fiscal_year=2022)
    outcome = check_numeric(case.claim, wrong, case.ctx, CFG)
    assert outcome.checks.metadata_match == "fail"
