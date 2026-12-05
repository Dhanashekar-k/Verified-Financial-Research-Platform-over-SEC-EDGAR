"""The generator's own metric and ratio tables (independent of the engine's catalog).

Gold must not come from the engine's plan compiler or its metric catalog (05_eval_design.md rule
2), so the tag chains below are this generator's own, written from the us-gaap taxonomy. Each
metric also names the primary statement it must appear on (rule 3: the face-statement rule).
Ratio formulas are the fixed table of the pre-registration (``05_eval_design.md``, "Ratio
formulas"); the two margins are not in that table and are standard definitions (see the README).
"""

from __future__ import annotations

from dataclasses import dataclass

Stmt = str  # FSDS pre.stmt: BS (balance sheet), IS (income statement), CF (cash flow)
FACE_STATEMENTS: tuple[str, ...] = ("BS", "IS", "CF")
STATEMENT_NAME = {"BS": "balance sheet", "IS": "income statement", "CF": "cash flow statement"}


@dataclass(frozen=True)
class AMetric:
    name: str
    label: str  # the noun phrase used in questions
    tags: tuple[str, ...]  # candidate us-gaap tags, preferred first
    unit: str  # USD | USD/shares
    period_type: str  # duration | instant
    stmt: Stmt
    words: tuple[str, ...]  # any one must survive a paraphrase (lower case substrings)
    aliases: tuple[str, ...]  # what a person may write (matcher; lower case)


_M = AMetric
METRICS: dict[str, AMetric] = {
    m.name: m
    for m in (
        _M(
            "revenue",
            "revenue",
            ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues"),
            "USD",
            "duration",
            "IS",
            ("revenue", "sales"),
            ("revenue", "revenues", "net sales", "sales", "top line"),
        ),
        _M(
            "cost_of_revenue",
            "cost of revenue",
            ("CostOfRevenue", "CostOfGoodsAndServicesSold"),
            "USD",
            "duration",
            "IS",
            ("cost",),
            ("cost of revenue", "cost of sales", "cost of goods sold", "cogs"),
        ),
        _M(
            "gross_profit",
            "gross profit",
            ("GrossProfit",),
            "USD",
            "duration",
            "IS",
            ("gross",),
            ("gross profit",),
        ),
        _M(
            "operating_income",
            "operating income",
            ("OperatingIncomeLoss",),
            "USD",
            "duration",
            "IS",
            ("operating",),
            ("operating income", "operating profit", "ebit"),
        ),
        _M(
            "net_income",
            "net income",
            ("NetIncomeLoss",),
            "USD",
            "duration",
            "IS",
            ("net income", "net earnings", "profit"),
            ("net income", "net earnings", "net profit", "profit", "bottom line"),
        ),
        _M(
            "interest_expense",
            "interest expense",
            ("InterestExpense",),
            "USD",
            "duration",
            "IS",
            ("interest",),
            ("interest expense", "interest cost"),
        ),
        _M(
            "r_and_d",
            "research and development expense",
            ("ResearchAndDevelopmentExpense",),
            "USD",
            "duration",
            "IS",
            ("research", "r&d"),
            ("research and development", "r&d", "r and d"),
        ),
        _M(
            "sga",
            "selling, general and administrative expense",
            ("SellingGeneralAndAdministrativeExpense",),
            "USD",
            "duration",
            "IS",
            ("administrative", "sg&a", "sga"),
            ("sg&a", "sga", "selling general and administrative"),
        ),
        _M(
            "income_tax",
            "income tax expense",
            ("IncomeTaxExpenseBenefit",),
            "USD",
            "duration",
            "IS",
            ("tax",),
            ("income tax", "tax expense", "provision for income taxes"),
        ),
        _M(
            "eps_diluted",
            "diluted earnings per share",
            ("EarningsPerShareDiluted",),
            "USD/shares",
            "duration",
            "IS",
            ("diluted", "eps", "per share"),
            ("diluted eps", "eps", "earnings per share", "diluted earnings per share"),
        ),
        _M(
            "total_assets",
            "total assets",
            ("Assets",),
            "USD",
            "instant",
            "BS",
            ("assets",),
            ("total assets", "assets"),
        ),
        _M(
            "current_assets",
            "total current assets",
            ("AssetsCurrent",),
            "USD",
            "instant",
            "BS",
            ("current assets",),
            ("current assets",),
        ),
        _M(
            "current_liabilities",
            "total current liabilities",
            ("LiabilitiesCurrent",),
            "USD",
            "instant",
            "BS",
            ("current liabilities",),
            ("current liabilities",),
        ),
        _M(
            "total_liabilities",
            "total liabilities",
            ("Liabilities",),
            "USD",
            "instant",
            "BS",
            ("liabilities",),
            ("total liabilities", "liabilities"),
        ),
        _M(
            "inventory",
            "inventory",
            ("InventoryNet",),
            "USD",
            "instant",
            "BS",
            ("inventor",),
            ("inventory", "inventories"),
        ),
        _M(
            "receivables",
            "accounts receivable",
            ("AccountsReceivableNetCurrent",),
            "USD",
            "instant",
            "BS",
            ("receivable",),
            ("accounts receivable", "receivables"),
        ),
        _M(
            "stockholders_equity",
            "total stockholders' equity",
            ("StockholdersEquity",),
            "USD",
            "instant",
            "BS",
            ("equity",),
            ("stockholders' equity", "shareholders' equity", "stockholders equity", "equity"),
        ),
        _M(
            "cash",
            "cash and cash equivalents",
            ("CashAndCashEquivalentsAtCarryingValue",),
            "USD",
            "instant",
            "BS",
            ("cash",),
            ("cash and cash equivalents", "cash"),
        ),
        _M(
            "current_debt",
            "current portion of debt",
            ("DebtCurrent", "LongTermDebtCurrent"),
            "USD",
            "instant",
            "BS",
            ("debt",),
            ("current debt", "current portion of debt"),
        ),
        _M(
            "long_term_debt",
            "noncurrent long-term debt",
            ("LongTermDebtNoncurrent",),
            "USD",
            "instant",
            "BS",
            ("debt",),
            ("long-term debt", "long term debt"),
        ),
        _M(
            "operating_cash_flow",
            "net cash provided by operating activities",
            ("NetCashProvidedByUsedInOperatingActivities",),
            "USD",
            "duration",
            "CF",
            ("operating",),
            ("operating cash flow", "cash from operations", "cash flow from operations"),
        ),
        _M(
            "capex",
            "capital expenditures",
            ("PaymentsToAcquirePropertyPlantAndEquipment",),
            "USD",
            "duration",
            "CF",
            ("capital expenditure", "capex", "property"),
            ("capital expenditures", "capex", "capital spending"),
        ),
        _M(
            "dividends_paid",
            "dividends paid on common stock",
            ("PaymentsOfDividendsCommonStock",),
            "USD",
            "duration",
            "CF",
            ("dividend",),
            ("dividends paid", "common dividends", "dividends"),
        ),
    )
}

# What F1 probes: metrics a company in a given SIC division usually does not report at all. The
# probe tags are wider than the chain, so "no value" means the whole concept family is absent.
ABSENCE_PROBES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "inventory": (
        (
            "InventoryNet",
            "InventoryFinishedGoods",
            "InventoryFinishedGoodsNetOfReserves",
            "InventoryGross",
            "InventoryRawMaterials",
            "InventoryWorkInProcess",
            "InventoryFinishedGoodsAndWorkInProcess",
            "RetailRelatedInventoryMerchandise",
        ),
        ("finance", "services"),
    ),
    "r_and_d": (
        (
            "ResearchAndDevelopmentExpense",
            "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost",
            "ResearchAndDevelopmentInProcess",
            "ResearchAndDevelopmentExpenseSoftwareExcludingAcquiredInProcessCost",
        ),
        ("finance", "retail", "transport_utilities", "wholesale", "mining"),
    ),
    "cost_of_revenue": (
        ("CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices"),
        ("finance",),
    ),
    "gross_profit": (("GrossProfit",), ("finance",)),
}


def metric_label(name: str) -> str:
    return METRICS[name].label if name in METRICS else RATIOS[name].label


# --- ratios --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class VariantDef:
    label: str
    expr: str
    formula_text: str
    keywords: tuple[str, ...]


@dataclass(frozen=True)
class RatioDef:
    name: str
    group: str  # C1 liquidity .. C5 cash flow
    label: str
    unit: str  # USD | ratio | multiple | days
    aliases: tuple[str, ...]
    expr: str  # over metric names, ``avg_<m>`` (mean of FY and FY-1) and numbers
    formula_text: str
    default_label: str
    default_keywords: tuple[str, ...]
    denominators: tuple[str, ...]  # env names that must be strictly positive (and not near zero)
    variant: VariantDef | None = None


_AVG_KW = ("average", "avg", "mean of")
_YE_KW = (
    "year-end", "year end", "ending assets", "ending balance", "ending equity",
    "ending inventory", "ending receivables", "period-end", "end-of-year", "end of year",
)  # fmt: skip

_R = RatioDef
RATIOS: dict[str, RatioDef] = {
    r.name: r
    for r in (
        _R(
            "current_ratio", "C1", "current ratio", "multiple", ("current ratio",),
            "current_assets / current_liabilities",
            "current assets divided by current liabilities",
            "current assets / current liabilities", ("current assets",),
            ("current_liabilities",),
        ),
        _R(
            "quick_ratio", "C1", "quick ratio", "multiple", ("quick ratio", "acid test"),
            "(current_assets - inventory) / current_liabilities",
            "(current assets minus inventory) divided by current liabilities",
            "(current assets - inventory) / current liabilities", ("inventory",),
            ("current_liabilities",),
        ),
        _R(
            "working_capital", "C1", "working capital", "USD", ("working capital",),
            "current_assets - current_liabilities",
            "current assets minus current liabilities",
            "current assets - current liabilities", ("current liabilities",),
            (),
        ),
        _R(
            "debt_to_equity", "C2", "debt-to-equity ratio", "multiple",
            ("debt to equity", "debt-to-equity", "d/e"),
            "(current_debt + long_term_debt) / stockholders_equity",
            "(current debt plus noncurrent long-term debt) divided by stockholders' equity",
            "(current debt + noncurrent long-term debt) / equity",
            (),  # the default has no words of its own: it is picked by not naming the variant
            ("stockholders_equity",),
            VariantDef(
                "total liabilities over equity",
                "total_liabilities / stockholders_equity",
                "total liabilities divided by stockholders' equity",
                ("total liabilities",),
            ),
        ),
        _R(
            "debt_to_assets", "C2", "debt-to-assets ratio", "ratio",
            ("debt to assets", "debt-to-assets"),
            "(current_debt + long_term_debt) / total_assets",
            "(current debt plus noncurrent long-term debt) divided by total assets",
            "(current debt + noncurrent long-term debt) / total assets",
            (),  # the default has no words of its own: it is picked by not naming the variant
            ("total_assets",),
        ),
        _R(
            "interest_coverage", "C2", "interest coverage ratio", "multiple",
            ("interest coverage", "times interest earned"),
            "operating_income / interest_expense",
            "operating income divided by interest expense",
            "operating income / interest expense", ("operating income",),
            ("interest_expense",),
        ),
        _R(
            "roa", "C3", "return on assets", "ratio", ("return on assets", "roa"),
            "net_income / avg_total_assets",
            "net income divided by the average of total assets at the start and end of the year",
            "net income / average total assets", _AVG_KW,
            ("avg_total_assets",),
            VariantDef(
                "year-end total assets", "net_income / total_assets",
                "net income divided by year-end total assets", _YE_KW,
            ),
        ),
        _R(
            "roe", "C3", "return on equity", "ratio", ("return on equity", "roe"),
            "net_income / avg_stockholders_equity",
            "net income divided by the average of stockholders' equity at the start and end "
            "of the year",
            "net income / average stockholders' equity", _AVG_KW,
            ("avg_stockholders_equity",),
            VariantDef(
                "year-end stockholders' equity", "net_income / stockholders_equity",
                "net income divided by year-end stockholders' equity", _YE_KW,
            ),
        ),
        _R(
            "operating_margin", "C3", "operating margin", "ratio", ("operating margin",),
            "operating_income / revenue", "operating income divided by revenue",
            "operating income / revenue", ("operating income",), ("revenue",),
        ),
        _R(
            "net_margin", "C3", "net profit margin", "ratio",
            ("net margin", "net profit margin", "profit margin"),
            "net_income / revenue", "net income divided by revenue",
            "net income / revenue", ("net income",), ("revenue",),
        ),
        _R(
            "asset_turnover", "C4", "asset turnover", "multiple", ("asset turnover",),
            "revenue / avg_total_assets",
            "revenue divided by the average of total assets at the start and end of the year",
            "revenue / average total assets", _AVG_KW,
            ("avg_total_assets",),
            VariantDef(
                "year-end total assets", "revenue / total_assets",
                "revenue divided by year-end total assets", _YE_KW,
            ),
        ),
        _R(
            "inventory_turnover", "C4", "inventory turnover", "multiple", ("inventory turnover",),
            "cost_of_revenue / avg_inventory",
            "cost of revenue divided by the average of inventory at the start and end of the year",
            "cost of revenue / average inventory", _AVG_KW,
            ("avg_inventory",),
            VariantDef(
                "year-end inventory", "cost_of_revenue / inventory",
                "cost of revenue divided by year-end inventory", _YE_KW,
            ),
        ),
        _R(
            "dso", "C4", "days sales outstanding", "days",
            ("days sales outstanding", "dso"),
            "365 * avg_receivables / revenue",
            "365 times the average of accounts receivable at the start and end of the year, "
            "divided by revenue",
            "365 x average receivables / revenue", _AVG_KW,
            ("revenue",),
            VariantDef(
                "year-end receivables", "365 * receivables / revenue",
                "365 times year-end accounts receivable divided by revenue", _YE_KW,
            ),
        ),
        _R(
            "fcf", "C5", "free cash flow", "USD", ("free cash flow", "fcf"),
            "operating_cash_flow - capex",
            "operating cash flow minus capital expenditures",
            "operating cash flow - capital expenditures", ("operating cash flow",), (),
        ),
        _R(
            "capex_intensity", "C5", "capital expenditure intensity", "ratio",
            ("capex intensity", "capital intensity", "capex as a share of revenue"),
            "capex / revenue", "capital expenditures divided by revenue",
            "capital expenditures / revenue", ("capital expenditures",), ("revenue",),
        ),
        _R(
            "payout_ratio", "C5", "dividend payout ratio", "ratio",
            ("payout ratio", "dividend payout"),
            "dividends_paid / net_income", "common dividends paid divided by net income",
            "common dividends paid / net income", ("dividends",), ("net_income",),
        ),
    )
}  # fmt: skip
RATIO_GROUPS: dict[str, tuple[str, ...]] = {
    g: tuple(r.name for r in RATIOS.values() if r.group == g)
    for g in ("C1", "C2", "C3", "C4", "C5")
}


def ratio_inputs(expr: str) -> list[tuple[str, bool]]:
    """(metric, is_average) pairs named by a ratio expression, in reading order."""
    import re

    out: list[tuple[str, bool]] = []
    for tok in re.findall(r"[a-z_]+", expr):
        avg = tok.startswith("avg_")
        name = tok[4:] if avg else tok
        if name in METRICS and (name, avg) not in out:
            out.append((name, avg))
    return out
