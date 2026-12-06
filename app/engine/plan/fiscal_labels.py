"""A company's own fiscal-year label versus the project's fiscal-year key (ADR-087).

``facts.fiscal_year`` is the project's key (``fiscal_ref``: the period's end year plus the
company's FSDS label offset). Companies with a January, February or March year end do not all
name years the way that key does: Walmart, Salesforce, Nvidia and Best Buy name a year by the
calendar year it ENDS in (the year ended 2022-01-31 is "fiscal 2022", key 2021); Home Depot,
Lowe's and Target name it by the year it STARTS in (the same dates are "fiscal 2021", key 2021).

A year label in a question is the company's own. It is never derived from the calendar year of a
period end. The per-company shift ``label - key`` (0 or 1) is read from the filings' own
``dei:DocumentFiscalYearFocus`` by ``eval/fy_labels_scan.py`` and frozen in
``fiscal_label_shift.json`` next to this file (it ships with ``app/``; ``data/`` does not reach
the box). A company missing from the table has shift 0.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path

SHIFT_FILE = Path(__file__).with_name("fiscal_label_shift.json")


@lru_cache(maxsize=4)
def _load(path: Path) -> dict[int, int]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text())
    return {int(cik): int(shift) for cik, shift in raw["shifts"].items()}


def label_shift(cik: int | None, path: Path | None = None) -> int:
    """``own label - project key`` for the company; 0 when unknown or not a company."""
    if cik is None:
        return 0
    return _load(path or SHIFT_FILE).get(int(cik), 0)


def own_label(cik: int | None, fiscal_year: int, path: Path | None = None) -> int:
    """The year the company itself calls the period whose project key is ``fiscal_year``."""
    return fiscal_year + label_shift(cik, path)


def fiscal_key(cik: int | None, label: int, path: Path | None = None) -> int:
    """The project key of the period the company calls fiscal ``label``."""
    return label - label_shift(cik, path)


def label_years(ciks: Iterable[int | None], years: Iterable[int]) -> set[int]:
    """Every year the companies may call the periods whose keys are ``years`` (keys included)."""
    shifts = {label_shift(c) for c in ciks} or {0}
    return {y + s for y in years for s in shifts} | set(years)


__all__ = ["SHIFT_FILE", "fiscal_key", "label_shift", "label_years", "own_label"]
