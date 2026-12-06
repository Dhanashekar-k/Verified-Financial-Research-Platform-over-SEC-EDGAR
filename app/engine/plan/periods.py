"""Period normalization: free text -> PeriodRef, relative to the company's latest FILED period.

Shekar-owned module. Implemented by Claude at Shekar's request (2026-11-25, ADR-047) against
`tests/unit/engine/test_periods.py`; Shekar reviews it with /interview-me.

M05 section 3.2: relative periods never use today's date, only what the company has filed; with no
period given the latest FY is used and the answer must say so; "trailing" and other unsupported
forms ask for clarification.

The rule is a closed grammar: a phrase is either matched in full by one form below or it asks for
clarification. Nothing is guessed from a partial match, and nothing is inferred from a calendar
date, because the fiscal year of a date depends on the company's own year end. A year the user
writes is the company's own label; ``LatestFiled.label_shift`` turns it into the project's key
(ADR-087, ``fiscal_labels.py``).
"""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict

from app.engine.plan.schema import FiscalPeriodName, PeriodRef

MIN_FISCAL_YEAR = 1993  # EDGAR's first year; nothing earlier can be in the filings


class LatestFiled(BaseModel):
    """What the company has filed (read from `facts`/`filings`), the anchor for relative periods."""

    model_config = ConfigDict(frozen=True)

    fiscal_year: int  # latest fiscal year with an annual (FY) filing
    latest: PeriodRef  # the most recent filed period of any kind (FY, or Q1 to Q3)
    # own label - project key for this company (ADR-087): a year written in the question is the
    # company's own label, the filed periods above are project keys.
    label_shift: int = 0

    @property
    def latest_quarter(self) -> PeriodRef | None:
        return self.latest if self.latest.fiscal_period != "FY" else None


class PeriodResolution(BaseModel):
    model_config = ConfigDict(frozen=True)

    periods: list[PeriodRef] = []
    clarification: str | None = None  # set when the text is unsupported or ambiguous
    assumed: bool = False  # no period given: the latest FY was used, the answer must state it


ASK_PERIOD = (
    "Which fiscal period do you mean? Name one, for example FY2023, Q3 2022, last year or most "
    "recent quarter."
)
ASK_NO_TRAILING = (
    "Trailing and year-to-date totals are not supported. Do you want a fiscal year (for example "
    "FY2023) or a single quarter (for example Q3 2022)?"
)
ASK_ONE_PERIOD = "Which fiscal years or quarters do you mean? Please name each one."
ASK_NO_QUARTER = (
    "The latest filing on record is an annual report, so there is no newer quarter. Which quarter "
    "do you mean (for example Q3 2022)?"
)

_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4}
_YEAR = r"(?P<year>[0-9]{4})"
# "fy2023", "fy 2023", "fiscal 2023", "fiscal year 2023"
_FY_WORD = r"(?:fy ?|fiscal (?:year )?)"
_ORD = r"(?P<ord>first|second|third|fourth)"

_FISCAL_YEAR = re.compile(rf"{_FY_WORD}?{_YEAR}")
_QUARTERS = tuple(
    re.compile(pattern)
    for pattern in (
        # "q3 2022", "q3 fy2022", "q3 of fiscal 2022"
        rf"q(?P<n>[1-4]) (?:of )?{_FY_WORD}?{_YEAR}",
        # "fy2022 q3", "fiscal 2022 q3"
        rf"{_FY_WORD}{_YEAR} q(?P<n>[1-4])",
        # "third quarter 2022", "third quarter of fiscal year 2022"
        rf"{_ORD} (?:fiscal )?quarter (?:of )?{_FY_WORD}?{_YEAR}",
    )
)
# Leading words that change nothing: "in fiscal 2023", "the latest year".
_FILLER = re.compile(r"^(?:(?:in|for|during) )?(?:the )?")

_LATEST_FY = frozenset(
    {
        "last year",
        "last fiscal year",
        "latest year",
        "latest fiscal year",
        "most recent year",
        "most recent fiscal year",
    }
)
_PRIOR_FY = frozenset({"prior year", "prior fiscal year", "year before"})
_LATEST_QUARTER = frozenset(
    {"last quarter", "latest quarter", "most recent quarter", "most recent fiscal quarter"}
)
_TRAILING = re.compile(r"\b(?:trailing|ttm|ltm|ytd|year to date|last twelve months)\b")
_WINDOW = re.compile(
    r"\b(?:last|past|previous) (?P<n>[0-9]+|two|three|four|five|six|seven|eight|nine|ten) "
    r"(?:fiscal )?(?P<unit>years|quarters)\b"
)
_NUMBER_WORDS = {
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
MAX_WINDOW_YEARS = 10
# The default span when the user wants history without a number: the fiscal years a 10-K's income
# statement covers (ADR-052).
HISTORY_YEARS = 3
_HISTORICAL = re.compile(
    r"^(?:historically|over the years|in recent years|recent years|the past few years|"
    r"past few years|the last few years|last few years|over time|the trend|its history)$"
)


def _ask(question: str) -> PeriodResolution:
    return PeriodResolution(clarification=question)


def _checked(year: int, fiscal_period: FiscalPeriodName, upper: int) -> PeriodResolution:
    """One period, or a clarification when the year is outside what has been filed."""
    if not MIN_FISCAL_YEAR <= year <= upper:
        return _ask(
            f"The filings on record cover fiscal years {MIN_FISCAL_YEAR} to {upper}. Which of "
            "those do you mean?"
        )
    return PeriodResolution(periods=[PeriodRef(fiscal_year=year, fiscal_period=fiscal_period)])


def _fiscal_years(n: int, latest: LatestFiled, upper: int) -> PeriodResolution:
    """The ``n`` fiscal years ending at the latest annual filing, earliest first. A stated
    default, so the answer says which years were used (``assumed``)."""
    first = latest.fiscal_year - n + 1
    if first < MIN_FISCAL_YEAR or latest.fiscal_year > upper:
        return _ask(ASK_ONE_PERIOD)
    return PeriodResolution(
        periods=[
            PeriodRef(fiscal_year=y, fiscal_period="FY")
            for y in range(first, latest.fiscal_year + 1)
        ],
        assumed=True,
    )


def resolve_period(text: str | None, latest: LatestFiled) -> PeriodResolution:
    """Normalize ``text`` ("FY2023", "fiscal 2023", "2023", "Q3 2022", "last year", "most recent
    quarter", None, "trailing twelve months", ...) against ``latest``."""
    if text is None or not text.strip():
        return PeriodResolution(
            periods=[PeriodRef(fiscal_year=latest.fiscal_year, fiscal_period="FY")], assumed=True
        )
    # A newer 10-Q can carry a later fiscal year than the latest 10-K.
    upper = max(latest.fiscal_year, latest.latest.fiscal_year)
    phrase = " ".join(text.split()).lower()
    if _TRAILING.search(phrase):
        return _ask(ASK_NO_TRAILING)
    phrase = _FILLER.sub("", phrase, count=1)
    if window := _WINDOW.search(phrase):
        if window["unit"] == "quarters":
            return _ask(ASK_ONE_PERIOD)
        n = int(window["n"]) if window["n"].isdigit() else _NUMBER_WORDS[window["n"]]
        if not 1 <= n <= MAX_WINDOW_YEARS or phrase != window.group(0):
            return _ask(ASK_ONE_PERIOD)
        return _fiscal_years(n, latest, upper)
    if _HISTORICAL.match(phrase):
        return _fiscal_years(HISTORY_YEARS, latest, upper)

    if phrase in _LATEST_FY:
        return _checked(latest.fiscal_year, "FY", upper)
    if phrase in _PRIOR_FY:
        return _checked(latest.fiscal_year - 1, "FY", upper)
    if phrase in _LATEST_QUARTER:
        quarter = latest.latest_quarter
        if quarter is None:
            return _ask(ASK_NO_QUARTER)
        return _checked(quarter.fiscal_year, quarter.fiscal_period, upper)

    shift = latest.label_shift
    if match := _FISCAL_YEAR.fullmatch(phrase):
        return _checked(int(match["year"]) - shift, "FY", upper)
    for pattern in _QUARTERS:
        if match := pattern.fullmatch(phrase):
            groups = match.groupdict()
            n = int(groups["n"]) if groups.get("n") else _ORDINALS[groups["ord"]]
            names: tuple[FiscalPeriodName, ...] = ("Q1", "Q2", "Q3", "Q4")
            return _checked(int(groups["year"]) - shift, names[n - 1], upper)
    return _ask(ASK_PERIOD)


__all__ = ["FiscalPeriodName", "LatestFiled", "PeriodResolution", "resolve_period"]
