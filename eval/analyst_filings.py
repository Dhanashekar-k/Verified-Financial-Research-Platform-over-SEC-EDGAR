"""Which 10-K filings an ``analyst_v2`` question needs (for B1, the long-context baseline).

B1 puts one filing's Items 7, 7A and 8 in the context window, so a question qualifies only when
its gold rests on exactly one filing: one company, one fiscal year. Anything else (a comparison,
a rank, a trend over years, a company outside the corpus, a conversation) needs more than a window
holds, and ``FilingContextSystem`` marks it not applicable. The fiscal year is the filing's: the
row's ``primary_fiscal_year``, else its only entry in ``fiscal_years``.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache
from pathlib import Path

from eval.schemas import ANALYST_DIR, AnalystConversation, AnalystRow, load_analyst_set

PROMOTED = Path("eval/sets") / ANALYST_DIR
DRAFTS = Path("eval/sets/drafts") / ANALYST_DIR


def filings_for(row: AnalystRow | AnalystConversation) -> list[tuple[int, int]]:
    """The (cik, fiscal_year) filings the row's gold needs; empty when it needs none that exist
    or cannot be told. A conversation needs its earlier turns, so it is never one filing."""
    if isinstance(row, AnalystConversation):
        return []
    years = set(row.fiscal_years) or (
        {row.primary_fiscal_year} if row.primary_fiscal_year is not None else set()
    )
    return sorted((cik, year) for cik in row.ciks for year in years)


def index(directory: Path) -> dict[str, list[tuple[int, int]]]:
    out: dict[str, list[tuple[int, int]]] = {}
    for rows in load_analyst_set(directory).values():
        for row in rows:
            if isinstance(row, AnalystConversation):
                for turn in row.turns:
                    out[turn.question] = []
            else:
                out[row.question] = filings_for(row)
    return out


@cache
def _index() -> dict[str, list[tuple[int, int]]]:
    directory = PROMOTED if PROMOTED.exists() else DRAFTS
    return index(directory)


def filings_of(question: str) -> Sequence[tuple[int, int]] | None:
    """Filings for ``question``; None when it is not an analyst_v2 question."""
    return _index().get(question)
