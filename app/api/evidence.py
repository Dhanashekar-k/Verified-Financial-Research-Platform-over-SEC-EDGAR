"""Facts and chunks a response cites: the rows behind a citation (the drawer in the UI).

``PgEvidence`` reads the live ``facts`` and ``chunks`` views of the serving store;
``DictEvidence`` holds rows in memory (the mock engine and the tests).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import quote

from app.api.db import Database


@dataclass(frozen=True)
class FactInfo:
    fact_id: int
    cik: int
    company: str | None
    tag: str
    uom: str
    value: str
    fiscal_year: int
    fiscal_period: str
    period_start: str | None
    period_end: str
    form: str
    filed: str
    accession: str


@dataclass(frozen=True)
class ChunkInfo:
    chunk_id: str
    cik: int | None
    company: str | None
    form: str | None
    fiscal_year: int | None
    section: str | None
    section_title: str | None
    text: str
    source_url: str | None
    anchor: str | None


class Evidence(Protocol):
    def facts(self, ids: Iterable[int]) -> dict[int, FactInfo]: ...
    def chunks(self, ids: Iterable[str]) -> dict[str, ChunkInfo]: ...


def filing_url(cik: int, accession: str) -> str:
    """The filing's index page on sec.gov (a fact row records no primary document)."""
    return (
        f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/"
        f"{accession}-index.htm"
    )


def chunk_url(info: ChunkInfo, quote_text: str | None = None) -> str | None:
    """The filing document, with the stored anchor or else a text fragment of the quote's first
    words (browsers that do not support fragments open the document at the top)."""
    if not info.source_url:
        return None
    if info.anchor:
        return f"{info.source_url}#{info.anchor}"
    if quote_text:
        words = quote_text.split()[:8]
        return f"{info.source_url}#:~:text={quote(' '.join(words), safe='')}"
    return info.source_url


class PgEvidence:
    def __init__(self, db: Database) -> None:
        self._db = db

    def facts(self, ids: Iterable[int]) -> dict[int, FactInfo]:
        wanted = sorted(set(ids))
        if not wanted:
            return {}
        with self._db.conn() as c:
            rows = c.execute(
                "SELECT f.fact_id, f.cik, co.name, f.tag, f.uom, f.value::text, f.fiscal_year, "
                "f.fiscal_period, f.period_start::text, f.period_end::text, f.form, f.filed::text, "
                "f.accession FROM facts f LEFT JOIN companies co ON co.cik = f.cik "
                "WHERE f.fact_id = ANY(%s)",
                (wanted,),
            ).fetchall()
        return {r[0]: FactInfo(*r) for r in rows}

    def chunks(self, ids: Iterable[str]) -> dict[str, ChunkInfo]:
        wanted = sorted(set(ids))
        if not wanted:
            return {}
        with self._db.conn() as c:
            rows = c.execute(
                "SELECT k.chunk_id, k.cik, co.name, k.form, k.fiscal_year, k.section, "
                "k.section_title, k.text, k.source_url, k.anchor "
                "FROM chunks k LEFT JOIN companies co ON co.cik = k.cik "
                "WHERE k.chunk_id = ANY(%s)",
                (wanted,),
            ).fetchall()
        return {r[0]: ChunkInfo(*r) for r in rows}


class DictEvidence:
    def __init__(
        self,
        facts: Mapping[int, FactInfo] | None = None,
        chunks: Mapping[str, ChunkInfo] | None = None,
    ) -> None:
        self._facts, self._chunks = dict(facts or {}), dict(chunks or {})

    def facts(self, ids: Iterable[int]) -> dict[int, FactInfo]:
        return {i: self._facts[i] for i in set(ids) if i in self._facts}

    def chunks(self, ids: Iterable[str]) -> dict[str, ChunkInfo]:
        return {i: self._chunks[i] for i in set(ids) if i in self._chunks}
