"""A narrative question planned without the planner (M07 section 3.3): the companies are the
unambiguous exact matches of the question's capitalised n-grams (``CompanyIndex``), the years are
the ones written. Anything the rules cannot place (no company, a quarter, relative wording such as
"last year" or "latest"), a capitalised name that is not a company, or a span of years such as
"2021 to 2023" returns None and the planner plans it as before. A decline is always safe.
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
_YEAR_SPAN = re.compile(
    r"(?:\b20\d\d|\bfy\s?'?\d\d)\s*(?:to|through|thru|until|-|–|—)\s*(?:fy\s?)?(?:20)?\d\d\b",
    re.IGNORECASE,
)
_JOINERS = {"and", "of", "the", "&", "or", "vs", "versus", "to"}
MAX_GRAM = 4


def _capitalised(token: str) -> bool:
    return token[:1].isupper()


def _looks_like_a_name(token: str) -> bool:
    """A capitalised word after the first that is not a year, a form or a fiscal-year mark."""
    return token[:1].isupper() and not token.lower().startswith("fy")


def rule_plan(question: str, index: CompanyIndex) -> QueryPlan | None:
    if _NOT_PLACEABLE.search(question) or _YEAR_SPAN.search(question):
        return None
    tokens = [m for m in _WORD.finditer(question)]
    used = [False] * len(tokens)
    found: list[CompanyRef] = []
    for n in range(min(MAX_GRAM, len(tokens)), 0, -1):  # longest names first
        for i in range(len(tokens) - n + 1):
            first, last = tokens[i].group(), tokens[i + n - 1].group()
            if any(used[i : i + n]) or not _capitalised(first):
                continue
            if first.lower() in _JOINERS or last.lower().rstrip("'s") in _JOINERS:
                continue
            mention = question[tokens[i].start() : tokens[i + n - 1].end()].strip(".,'")
            mention = re.sub(r"['’]s$", "", mention)
            matches = index.resolve(mention)
            # exact stages only: this scans a whole sentence, so a short form would claim words
            if len(matches) == 1 and matches[0].how in ("ticker", "name", "alias"):
                found.append(CompanyRef(mention=mention, cik=matches[0].cik))
                for j in range(i, i + n):
                    used[j] = True
    # a capitalised word that no company claimed (past the sentence's first word) is a company the
    # index does not know, or a name the rules do not understand: the planner decides
    for i, tok in enumerate(tokens):
        if i > 0 and not used[i] and _looks_like_a_name(tok.group()):
            return None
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
