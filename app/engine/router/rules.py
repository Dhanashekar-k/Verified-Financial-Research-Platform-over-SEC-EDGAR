"""A narrative question planned without the planner (M07 section 3.3): the companies are the
unambiguous exact matches of the question's capitalised n-grams (``CompanyIndex``), the years are
the ones written. Anything the rules cannot place (no company, a quarter, relative wording such as
"last year" or "latest") returns None and the planner plans it as before.
"""

from __future__ import annotations

import re

from app.engine.entities.resolve_company import CompanyIndex
from app.engine.plan.schema import CompanyRef, PeriodRef, QueryPlan

_WORD = re.compile(r"[A-Za-z0-9&.'\-]+")
_YEAR = re.compile(r"\b(20[0-3][0-9])\b")
_FY = re.compile(r"\bfy\s?'?(?:20)?(\d{2})\b", re.IGNORECASE)
_NOT_PLACEABLE = re.compile(
    r"\b(q[1-4]|quarter|quarterly|last|latest|recent|recently|current|currently|this|next|prior|"
    r"previous|ago|since|ytd|trailing)\b",
    re.IGNORECASE,
)
MAX_GRAM = 4


def _capitalised(token: str) -> bool:
    return token[:1].isupper() or token[:1].isdigit()


def rule_plan(question: str, index: CompanyIndex) -> QueryPlan | None:
    if _NOT_PLACEABLE.search(question):
        return None
    tokens = [m for m in _WORD.finditer(question)]
    used = [False] * len(tokens)
    found: list[CompanyRef] = []
    for n in range(min(MAX_GRAM, len(tokens)), 0, -1):  # longest names first
        for i in range(len(tokens) - n + 1):
            if any(used[i : i + n]) or not _capitalised(tokens[i].group()):
                continue
            mention = question[tokens[i].start() : tokens[i + n - 1].end()].strip(".,'")
            matches = index.resolve(mention)
            if len(matches) == 1 and matches[0].how != "fuzzy":
                found.append(CompanyRef(mention=mention, cik=matches[0].cik))
                for j in range(i, i + n):
                    used[j] = True
    ciks: dict[int, CompanyRef] = {}
    for ref in found:
        assert ref.cik is not None
        ciks.setdefault(ref.cik, ref)
    if not ciks:
        return None
    years = sorted(
        {int(y) for y in _YEAR.findall(question)} | {2000 + int(y) for y in _FY.findall(question)}
    )
    return QueryPlan(
        intent="narrative",
        companies=list(ciks.values()),
        periods=[PeriodRef(fiscal_year=y) for y in years],
        narrative_topics=[question.strip()],
    )
