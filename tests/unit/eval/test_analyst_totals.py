"""ADR-092: a line counts for a cross-company comparison only when it is the company's total."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from eval.gen.analyst.source import StatementLine
from eval.gen.analyst.totals import (
    cost_line_is_total,
    current_debt_total,
    dividend_line_is_common,
    is_current_debt_line,
    long_term_debt_is_total,
    second_cost_line,
)
from eval.gen.numeric_policy import Fact

END = date(2022, 12, 31)


def fact(tag: str, value: int, fid: int = 0) -> Fact:
    return Fact(
        fact_id=fid or abs(hash(tag)) % 10_000,
        cik=1,
        tag=tag,
        taxonomy="us-gaap",
        uom="USD",
        qtrs=0,
        period_start=None,
        period_end=END,
        fiscal_year=2022,
        fiscal_period="FY",
        value=Decimal(value),
        accession="0000000001-23-000001",
        form="10-K",
        filed=date(2023, 2, 1),
        is_latest=True,
        is_original=True,
        is_restated=False,
    )


def bs(tag: str, label: str) -> StatementLine:
    return StatementLine(tag, label, "BS")


def facts_of(*fs: Fact) -> dict[str, Fact]:
    return {f.tag: f for f in fs}


# --- current debt --------------------------------------------------------------------------------


def test_coca_cola_total_includes_loans_and_notes_payable() -> None:
    """The review's row 29: 399M is current maturities only; the face also prints 2,373M."""
    lines = [
        bs("ShortTermBorrowings", "Loans and notes payable"),
        bs("LongTermDebtCurrent", "Current maturities of long-term debt"),
        bs("LongTermDebtNoncurrent", "Long-term debt"),
    ]
    chain = fact("LongTermDebtCurrent", 399_000_000)
    t = current_debt_total(
        lines, facts_of(chain, fact("ShortTermBorrowings", 2_373_000_000)), chain
    )
    assert t.ok and t.status == "sum"
    assert t.value == Decimal(2_772_000_000)
    assert {p.tag for p in t.parts} == {"LongTermDebtCurrent", "ShortTermBorrowings"}


def test_a_single_current_debt_line_is_already_the_total() -> None:
    lines = [
        bs("DebtCurrent", "Notes payable and short-term borrowings"),
        bs("LongTermDebtNoncurrent", "Long-term debt"),
    ]
    chain = fact("DebtCurrent", 218_000_000)
    t = current_debt_total(lines, facts_of(chain), chain)
    assert (t.status, t.value, t.parts) == ("line", Decimal(218_000_000), (chain,))


def test_commercial_paper_beside_the_chain_line_is_added() -> None:
    """Apple prints "Commercial paper" and "Term debt" as separate current lines."""
    lines = [bs("CommercialPaper", "Commercial paper"), bs("LongTermDebtCurrent", "Term debt")]
    chain = fact("LongTermDebtCurrent", 11_128)
    t = current_debt_total(lines, facts_of(chain, fact("CommercialPaper", 9_982)), chain)
    assert t.value == Decimal(21_110)


def test_a_total_line_beside_parts_is_a_subtotal_and_refused() -> None:
    """AEP prints "Total Short-term Debt" among its short-term lines: summing would double count."""
    lines = [
        bs("LongTermDebtCurrent", "Long-term Debt Due Within One Year"),
        bs("ShortTermBorrowings", "Total Short-term Debt"),
        bs("ShortTermBankLoansAndNotesPayable", "Other Short-term Debt"),
    ]
    chain = fact("LongTermDebtCurrent", 2_490)
    t = current_debt_total(lines, facts_of(chain, fact("ShortTermBorrowings", 100)), chain)
    assert not t.ok and t.status == "subtotal"


def test_a_debt_line_with_a_tag_we_cannot_place_is_refused() -> None:
    """IFF's commercial paper carries the filer's own tag; its value is not in the facts view."""
    lines = [
        bs("DebtCurrent", "Bank borrowings and current portion of long-term debt"),
        bs("CommercialPaperCurrent", "Commercial paper"),
    ]
    chain = fact("DebtCurrent", 410)
    t = current_debt_total(lines, facts_of(chain), chain)
    assert not t.ok and t.status == "unplaced_line"


def test_a_printed_part_without_a_value_is_refused() -> None:
    lines = [
        bs("ShortTermBorrowings", "Short-term borrowings"),
        bs("LongTermDebtCurrent", "Current portion of long-term debt"),
    ]
    chain = fact("LongTermDebtCurrent", 10)
    t = current_debt_total(lines, facts_of(chain), chain)
    assert not t.ok and t.status == "part_not_in_facts"


def test_debt_current_that_equals_its_parts_is_the_total() -> None:
    lines = [
        bs("DebtCurrent", "Short-term debt and current portion of long-term debt"),
        bs("LongTermDebtCurrent", "Current portion of long-term debt"),
        bs("ShortTermBorrowings", "Short-term borrowings"),
    ]
    chain = fact("DebtCurrent", 300)
    fs = facts_of(chain, fact("LongTermDebtCurrent", 100), fact("ShortTermBorrowings", 200))
    t = current_debt_total(lines, fs, chain)
    assert t.value == Decimal(300) and t.parts == (chain,)


def test_debt_current_that_differs_from_its_parts_is_ambiguous() -> None:
    lines = [
        bs("DebtCurrent", "Current debt"),
        bs("LongTermDebtCurrent", "Current portion of long-term debt"),
    ]
    chain = fact("DebtCurrent", 300)
    t = current_debt_total(lines, facts_of(chain, fact("LongTermDebtCurrent", 100)), chain)
    assert not t.ok and t.status == "debt_current_and_parts"


def test_the_chain_line_must_be_on_the_face() -> None:
    chain = fact("DebtCurrent", 5)
    assert current_debt_total([], facts_of(chain), chain).status == "chain_line_not_on_face"


@pytest.mark.parametrize(
    ("tag", "label", "expected"),
    [
        ("OperatingLeaseLiabilityCurrent", "Current portion of operating lease liabilities", False),
        ("ContractWithCustomerLiabilityCurrent", "Deferred revenue, current portion", False),
        ("AccountsNotesAndLoansReceivableNetCurrent", "Accounts and notes receivable, net", False),
        ("AvailableForSaleSecuritiesDebtSecuritiesCurrent", "Short-term investments", False),
        ("LongTermDebtNoncurrent", "Long-term debt", False),
        ("LongTermDebtCurrent", "Current maturities of long-term debt", True),
        ("CommercialPaper", "Commercial paper", True),
    ],
)
def test_which_balance_sheet_lines_are_current_debt(tag: str, label: str, expected: bool) -> None:
    assert is_current_debt_line(bs(tag, label)) is expected


def test_a_line_on_another_statement_is_never_current_debt() -> None:
    assert not is_current_debt_line(StatementLine("DebtCurrent", "Current debt", "CF"))


# --- cost of revenue -----------------------------------------------------------------------------


def test_gallagher_activity_line_is_not_a_total() -> None:
    """Review row 28: 22.9M "Cost of revenues from clean coal activities" is 0.3% of revenue."""
    ok, why = cost_line_is_total(
        "Cost of revenues from clean coal activities", Decimal("22.9"), Decimal("8600")
    )
    assert not ok and why == "label_names_an_activity_or_segment"


def test_a_cost_line_far_below_revenue_is_a_part_whatever_its_label() -> None:
    ok, why = cost_line_is_total("Golf expenses", Decimal("22"), Decimal("2600"))
    assert not ok and why == "under_5_percent_of_revenue"


def test_an_ordinary_cost_of_sales_line_is_the_total() -> None:
    assert cost_line_is_total("Cost of sales", Decimal("5000"), Decimal("9000")) == (True, "")


def test_cost_without_a_revenue_figure_is_judged_on_its_label_only() -> None:
    assert cost_line_is_total("Cost of revenues", Decimal("1"), None)[0]
    assert not cost_line_is_total("Cost of revenues, segment", Decimal("1"), None)[0]


def test_a_cost_above_revenue_is_still_a_total() -> None:
    """A company with a negative gross profit (Micron FY2023, 109%) has a real total."""
    assert cost_line_is_total("Cost of goods sold", Decimal("109"), Decimal("100"))[0]


def il(tag: str) -> StatementLine:
    return StatementLine(tag, tag, "IS")


def test_a_cost_of_products_line_beside_medical_costs_is_not_the_total() -> None:
    """UnitedHealth prints "Medical costs" and a 33.7B "Cost of products sold" beside it."""
    chain = "CostOfGoodsAndServicesSold"
    assert second_cost_line(
        [il("PolicyholderBenefitsAndClaimsIncurredHealthCare"), il(chain)], chain
    )
    assert not second_cost_line([il(chain)], chain)
    # a claims-named tag on another statement does not count
    assert not second_cost_line([StatementLine("PolicyholderBenefitsX", "x", "CF")], chain)


def test_a_split_of_the_same_cost_is_not_a_second_line() -> None:
    chain = "CostOfGoodsAndServicesSold"
    assert not second_cost_line([il(chain), il("CostOfGoodsAndServicesSoldAmortization")], chain)
    assert not second_cost_line([il(chain), il("CostOfGoodsAndServicesSoldOverhead")], chain)


def test_goods_sold_beside_a_cost_of_revenue_total_is_its_part() -> None:
    assert not second_cost_line(
        [il("CostOfRevenue"), il("CostOfGoodsAndServicesSold")], "CostOfRevenue"
    )
    assert second_cost_line(
        [il("CostOfRevenue"), il("CostOfServicesAndOtherRevenue")], "CostOfRevenue"
    )
    assert second_cost_line(
        [il("CostOfGoodsAndServicesSold"), il("DirectCostsOfLeasedAndRentedPropertyOrEquipment")],
        "CostOfGoodsAndServicesSold",
    )


# --- the other two screens -----------------------------------------------------------------------


def test_dividends_to_a_noncontrolling_interest_are_not_common_dividends() -> None:
    assert not dividend_line_is_common(
        "Cash dividends paid to noncontrolling interest of subsidiary"
    )
    assert dividend_line_is_common("Cash dividends paid on common and preferred stock")


def test_a_second_long_term_debt_line_makes_the_chain_line_a_part() -> None:
    lines = [
        bs("LongTermDebtNoncurrent", "Long-term debt"),
        bs("ConvertibleNotesPayable", "Convertible notes"),
    ]
    assert not long_term_debt_is_total(lines, "LongTermDebtNoncurrent")
    assert long_term_debt_is_total(lines[:1], "LongTermDebtNoncurrent")
    # a finance lease or a short-term line is not a second long-term debt line
    assert long_term_debt_is_total(
        [*lines[:1], bs("FinanceLeaseLiabilityNoncurrent", "Finance lease")],
        "LongTermDebtNoncurrent",
    )
