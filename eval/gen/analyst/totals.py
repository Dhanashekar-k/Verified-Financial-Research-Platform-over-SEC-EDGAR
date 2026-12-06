"""Is a company's face-statement line its TOTAL for a concept? (ADR-092)

The generator takes "whichever line carries the tag". For a cross-company comparison that is wrong
when the line is only a component: Coca-Cola's ``LongTermDebtCurrent`` (current maturities, 399M)
leaves out the 2,373M "Loans and notes payable" printed one line above it; Gallagher's only
``CostOfGoodsAndServicesSold`` line is "Cost of revenues from clean coal activities" (22.9M, against
total expenses of 7,223.6M). Two companies are then not being asked about the same kind of item.

This module holds the rule, as pure functions over the lines the filer printed on its face
statements (FSDS ``pre``: tag and the filer's own label) and the filing's facts:

- **current debt** is the company's total current debt on the balance sheet: current maturities of
  long-term debt + short-term borrowings + commercial paper + loans and notes payable, summed from
  the lines the filer prints, or the one line when only one is printed. When the filer prints a
  subtotal, a line this module cannot place, or a part whose value is not in the facts view, the
  total is not established and the company-year is not used for any current-debt comparison;
- **cost of revenue**, **noncurrent long-term debt** and **common dividends** are used only when
  the line is not a part (an activity, a product line, another class of holder, or a second debt
  line printed beside it);
- every other concept is treated as one total line: assets, liabilities, equity and the income
  lines are single taxonomy totals. A label scan of the admitted lines of every metric found no
  further part, but a scan is not a proof (capex and interest lines name inclusions and
  exclusions; the audit does not judge those).

Nothing here imports the engine (05_eval_design.md rule 2). ``eval/gen/analyst/audit.py`` applies
the rule to a ``ValueBook``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from eval.gen.analyst.source import StatementLine
from eval.gen.numeric_policy import Fact

# --- current debt --------------------------------------------------------------------------------

# The parts of a company's current debt that add up. Each is a us-gaap tag, so its value is in the
# facts view and in SEC companyfacts (the second source).
CURRENT_DEBT_PARTS: tuple[str, ...] = (
    "DebtCurrent",
    "LongTermDebtCurrent",
    "ShortTermBorrowings",
    "CommercialPaper",
    "NotesPayableCurrent",
    "LoansPayableCurrent",
    "OtherShortTermBorrowings",
    "ShortTermBankLoansAndNotesPayable",
    "LinesOfCreditCurrent",
    "ConvertibleNotesPayableCurrent",
    "SecuredDebtCurrent",
    "UnsecuredDebtCurrent",
    "NotesAndLoansPayableCurrent",
)
# Sibling lines of the noncurrent long-term debt line: a second debt line printed beside it makes
# the chain's line only part of the company's long-term debt.
NONCURRENT_DEBT_SIBLINGS: tuple[str, ...] = (
    "ConvertibleNotesPayable",
    "ConvertibleLongTermNotesPayable",
    "LongTermNotesPayable",
    "LongTermLineOfCredit",
    "NotesPayable",
    "SecuredDebt",
    "UnsecuredDebt",
    "SeniorNotes",
    "SubordinatedDebt",
    "ConvertibleSubordinatedDebt",
    "JuniorSubordinatedNotes",
    "LongTermLoansPayable",
    "OtherLongTermDebtNoncurrent",
)
# Tags (beyond the metric chains) whose facts the audit reads, and the second source must carry.
AUDIT_FACT_TAGS: tuple[str, ...] = tuple(sorted({*CURRENT_DEBT_PARTS, *NONCURRENT_DEBT_SIBLINGS}))

_NOT_CURRENT_DEBT = re.compile(
    r"Noncurrent|Receivable|Securit|Investment|Lease|Asset|Deferred|InterestPayable|Fair|"
    r"Capitalization|Issuance|Warrant|ContractWithCustomer|Warranty|Pension|Workers|"
    r"OtherLiabilitiesCurrent|AccountsPayable|AccruedLiabilities|DueTo|Regulat|Deposit|"
    r"CustomerFinancing|OtherFinancialLiabilities|BusinessCombination|Customer"
)
_DEBT_TAG = re.compile(
    r"Debt|Borrowing|NotesPayable|LoansPayable|NotesAndLoans|CommercialPaper|Credit"
)
_CURRENT_DEBT_LABEL = re.compile(
    r"(current|short[- ]term|due within|within one year|maturit)[^,;]*"
    r"(debt|borrowing|notes?|loans?|credit)|commercial paper|overdraft|"
    r"(notes?|loans?) payable|short[- ]term (debt|borrowing)|current debt",
    re.I,
)
_SUBTOTAL = re.compile(r"^\W*total\b", re.I)


def is_current_debt_line(line: StatementLine) -> bool:
    """A balance-sheet line that is some kind of current debt (so it belongs in the total or makes
    the total unknowable). Receivables, securities, leases and the like are not."""
    if line.stmt != "BS":
        return False
    if line.tag in CURRENT_DEBT_PARTS:
        return True
    if _NOT_CURRENT_DEBT.search(line.tag):
        return False
    if line.tag in ("LongTermDebt", "LongTermDebtAndCapitalLeaseObligations"):
        return False  # the noncurrent lines
    return bool(_DEBT_TAG.search(line.tag) or _CURRENT_DEBT_LABEL.search(line.label))


@dataclass(frozen=True)
class DebtTotal:
    """The result of the current-debt rule for one company-year."""

    status: str  # "line" (the chain's line is the only one), "sum", or a refusal reason
    value: Decimal | None
    parts: tuple[Fact, ...]  # the facts the total is made of (empty when refused)

    @property
    def ok(self) -> bool:
        return self.value is not None


def current_debt_total(
    lines: Sequence[StatementLine],
    facts: Mapping[str, Fact],
    chain: Fact,
) -> DebtTotal:
    """The company's total current debt for the filing that carries ``chain``.

    ``lines``: the filing's face-statement lines. ``facts``: this filing's facts at the chain's
    period end by tag (``chain`` included). Refusals (``status`` says why): ``subtotal`` (the filer
    prints a "Total ..." line beside parts), ``unplaced_line`` (a debt-like line whose tag is not a
    known part, e.g. the filer's own tag), ``part_not_in_facts`` (a printed part has no value in
    the facts view), ``debt_current_and_parts`` (``DebtCurrent`` beside ``LongTermDebtCurrent`` or
    ``ShortTermBorrowings`` and not equal to their sum: it may already include them)."""
    debt = [ln for ln in lines if is_current_debt_line(ln)]
    tags = list(dict.fromkeys(ln.tag for ln in debt))
    if any(_SUBTOTAL.match(ln.label) for ln in debt) and len(tags) > 1:
        return DebtTotal("subtotal", None, ())
    if any(t not in CURRENT_DEBT_PARTS for t in tags):
        return DebtTotal("unplaced_line", None, ())
    if chain.tag not in tags:
        return DebtTotal("chain_line_not_on_face", None, ())
    if len(tags) == 1:
        return DebtTotal("line", chain.value, (chain,))
    missing = [t for t in tags if t not in facts]
    if missing:
        return DebtTotal("part_not_in_facts", None, ())
    parts = tuple(facts[t] for t in tags)
    if "DebtCurrent" in tags:
        others = [
            facts[t].value for t in tags if t in ("LongTermDebtCurrent", "ShortTermBorrowings")
        ]
        if others and facts["DebtCurrent"].value != sum(others, Decimal(0)):
            return DebtTotal("debt_current_and_parts", None, ())
        if others:  # DebtCurrent is the subtotal of the others it equals: the total is that line
            rest = [
                t
                for t in tags
                if t not in ("DebtCurrent", "LongTermDebtCurrent", "ShortTermBorrowings")
            ]
            total = facts["DebtCurrent"].value + sum((facts[t].value for t in rest), Decimal(0))
            used = (facts["DebtCurrent"], *(facts[t] for t in rest))
            return DebtTotal("sum" if rest else "line", total, used)
    return DebtTotal("sum", sum((f.value for f in parts), Decimal(0)), parts)


# --- cost of revenue -----------------------------------------------------------------------------

COST_MIN_SHARE = Decimal("0.05")  # a cost line under 5% of revenue is not a company's total cost
_COST_COMPONENT_LABEL = re.compile(r"activit|segment", re.I)


def cost_line_is_total(label: str, cost: Decimal, revenue: Decimal | None) -> tuple[bool, str]:
    """(is the total, reason). A line is a part when its own label names an activity or a segment,
    or when it is under 5% of the same year's revenue. In the admitted book the 5% screen finds 7
    lines (Gallagher FY2022 0.3%, CenterPoint's "Non-utility cost of revenues" FY2021 to FY2023 at
    1% to 2%, a golf operator's "Golf expenses" FY2021 to FY2023 at under 1.5%) and the label
    screen adds Gallagher FY2021; every one of the eight is a part by its label."""
    if _COST_COMPONENT_LABEL.search(label):
        return False, "label_names_an_activity_or_segment"
    if revenue is not None and revenue > 0 and abs(cost) / revenue < COST_MIN_SHARE:
        return False, "under_5_percent_of_revenue"
    return True, ""


_DELIVERY_COST_TAG = re.compile(
    r"^(CostOf|DirectCosts|CostDirect|CostsOfServices|PolicyholderBenefits)"
)
_NOT_A_SECOND_COST = re.compile(
    r"Amortization|Depreciation|Percent|Overhead|Restructuring|CostOfRevenueAndOperating|"
    r"CostOfSalesOperatingExpenses|Material|Impairment|Excluding"
)


def second_cost_line(lines: Sequence[StatementLine], chain_tag: str) -> bool:
    """The income statement prints another cost-of-delivery line beside the chain's line (a claims
    line beside "cost of products sold" at UnitedHealth, "Site rental" beside "Services and other"
    at Crown Castle, "Cost of license revenue" beside "Cost of support"). Which of the lines is the
    company's total is then not established, so the value is not used (like a debt subtotal).

    Not a second line: the same item split by amortization, depreciation, overhead or a percent
    tag; and ``CostOfGoodsAndServicesSold`` beside a chain line of ``CostOfRevenue``, the
    taxonomy's total, of which it is the goods-only part.
    Measured on the admitted book: 34 of 758 FY values.
    """
    for ln in lines:
        if ln.stmt != "IS" or ln.tag == chain_tag or not _DELIVERY_COST_TAG.match(ln.tag):
            continue
        if _NOT_A_SECOND_COST.search(ln.tag):
            continue
        if chain_tag == "CostOfRevenue" and ln.tag == "CostOfGoodsAndServicesSold":
            continue
        return True
    return False


# --- common dividends ----------------------------------------------------------------------------

_DIVIDEND_OTHER_HOLDER = re.compile(r"noncontrolling|non-controlling|minority|subsidiar", re.I)


def dividend_line_is_common(label: str) -> bool:
    """Not a dividend paid to another class of holder (a noncontrolling interest)."""
    return not _DIVIDEND_OTHER_HOLDER.search(label)


# --- noncurrent long-term debt -------------------------------------------------------------------


def long_term_debt_is_total(lines: Sequence[StatementLine], chain_tag: str) -> bool:
    """No second long-term debt line printed beside the chain's line."""
    return not any(
        ln.stmt == "BS" and ln.tag != chain_tag and ln.tag in NONCURRENT_DEBT_SIBLINGS
        for ln in lines
    )
