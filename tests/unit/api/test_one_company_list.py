"""The API and the eval resolve companies against the same list, and Exxon resolves to the filer
that has its history (ADR-108)."""

from __future__ import annotations

import pytest

from app.api.engines import RealEngine
from app.engine.engine import load_tracked_ciks
from app.engine.entities.resolve_company import CompanyIndex, CompanyRecord, load_aliases

EXXON_FILER, EXXON_HOLDCO = 34088, 2115436


def test_the_api_reads_the_list_the_eval_reads() -> None:
    engine = RealEngine("postgres://unused", llm_client=object())
    assert engine._tracked_ciks() == load_tracked_ciks()


def test_the_list_names_the_exxon_filer_with_history() -> None:
    tracked = load_tracked_ciks()
    assert EXXON_FILER in tracked and EXXON_HOLDCO not in tracked


@pytest.mark.parametrize(
    "mention", ["Exxon", "Exxon Mobil", "ExxonMobil", "XOM", "Exxon Mobil Corp"]
)
def test_every_way_of_naming_exxon_finds_the_filer(mention: str) -> None:
    record = CompanyRecord(cik=EXXON_FILER, name="EXXON MOBIL CORP")
    aliases = [(a, c) for a, c in load_aliases() if c == EXXON_FILER]
    (match,) = CompanyIndex([record], aliases).resolve(mention)
    assert match.cik == EXXON_FILER
