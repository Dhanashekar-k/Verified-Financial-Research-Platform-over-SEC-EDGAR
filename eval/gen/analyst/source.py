"""The data interface of the generator: ``FactSource`` (and ``TextSource`` for family E).

Gold numbers are computed over a ``FactSource`` only. The real implementation reads the serving
``facts`` / ``companies`` views read-only (the same query ``make_numeric_set`` uses) and the FSDS
``pre`` table; ``InMemoryFactSource`` is the stub the tests use. Nothing here imports the engine.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from eval.gen.draft_narrative import Candidate as TextCandidate
from eval.gen.numeric_policy import Fact


@dataclass(frozen=True)
class CompanyInfo:
    cik: int
    name: str
    ticker: str | None = None
    sic: int | None = None
    fye_mmdd: str | None = None
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class StatementLine:
    """One line of a face statement as the filer presented it (FSDS ``pre``: ``plabel``)."""

    tag: str  # us-gaap or the company's own extension tag
    label: str
    stmt: str


def label_from_tag(tag: str) -> str:
    """A readable label for a tag when the filer's own is not on record: ``InventoryNet`` ->
    ``Inventory Net``."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", tag.split(":")[-1])


class FactSource(Protocol):
    def facts(self, tags: Sequence[str], min_fy: int) -> list[Fact]:
        """Consolidated us-gaap facts (``facts`` view, never ``facts_dimensional``) of the tags."""
        ...

    def companies(self) -> list[CompanyInfo]: ...

    def statement_tags(
        self, accessions: set[str], stmts: Sequence[str]
    ) -> dict[str, frozenset[str]]:
        """Tags FSDS ``pre`` shows (not parenthetical) on the given statements, per accession.
        An accession absent from the result is UNKNOWN, which the face rule treats as failing."""
        ...

    def statement_lines(
        self, accessions: set[str], stmts: Sequence[str]
    ) -> dict[str, tuple[StatementLine, ...]]:
        """The lines (any tag, extension tags included, with the filer's label) FSDS ``pre`` shows
        on the given statements, not parenthetical, per accession. An accession absent from the
        result is UNKNOWN; a caller that needs the lines treats it as failing."""
        ...

    def filing_url(self, cik: int, accession: str) -> str: ...


class TextSource(Protocol):
    def candidates(self, sections: Sequence[str]) -> list[TextCandidate]: ...

    def passages(self, picked: Sequence[TextCandidate]) -> dict[str, list[tuple[str, str]]]: ...


def edgar_index_url(cik: int, accession: str) -> str:
    """The filing's index page on sec.gov, built from the accession number (no network)."""
    bare = accession.replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{bare}/{accession}-index.htm"


@dataclass
class InMemoryFactSource:
    """Stub source for tests: lists of facts and companies; ``pre`` is accession -> stmt -> tags."""

    fact_rows: list[Fact] = field(default_factory=list)
    company_rows: list[CompanyInfo] = field(default_factory=list)
    pre: dict[str, dict[str, set[str]]] = field(default_factory=dict)
    # accession -> stmt -> (tag, label) lines; a line known only from ``pre`` gets a tag-derived
    # label
    pre_labels: dict[str, dict[str, list[tuple[str, str]]]] = field(default_factory=dict)

    def facts(self, tags: Sequence[str], min_fy: int) -> list[Fact]:
        want = set(tags)
        return [f for f in self.fact_rows if f.tag in want and f.fiscal_year >= min_fy]

    def companies(self) -> list[CompanyInfo]:
        return list(self.company_rows)

    def statement_tags(
        self, accessions: set[str], stmts: Sequence[str]
    ) -> dict[str, frozenset[str]]:
        out: dict[str, frozenset[str]] = {}
        for acc in accessions:
            if acc in self.pre:
                out[acc] = frozenset(t for s in stmts for t in self.pre[acc].get(s, set()))
        return out

    def statement_lines(
        self, accessions: set[str], stmts: Sequence[str]
    ) -> dict[str, tuple[StatementLine, ...]]:
        out: dict[str, tuple[StatementLine, ...]] = {}
        for acc in accessions:
            if acc not in self.pre and acc not in self.pre_labels:
                continue
            lines: list[StatementLine] = []
            for stmt in stmts:
                labelled = self.pre_labels.get(acc, {}).get(stmt, [])
                lines += [StatementLine(t, label, stmt) for t, label in labelled]
                seen = {t for t, _ in labelled}
                lines += [
                    StatementLine(t, label_from_tag(t), stmt)
                    for t in sorted(self.pre.get(acc, {}).get(stmt, set()) - seen)
                ]
            out[acc] = tuple(lines)
        return out

    def filing_url(self, cik: int, accession: str) -> str:
        return edgar_index_url(cik, accession)


@dataclass
class PostgresFactSource:
    """The real source: serving Postgres (read-only session) plus the local FSDS ``pre`` table."""

    dsn: str
    pre_table: Path = Path("warehouse/raw/fsds_pre")
    _conn: Any = None

    def _connection(self) -> Any:
        if self._conn is None:
            import psycopg

            self._conn = psycopg.connect(
                self.dsn, autocommit=True, options="-c default_transaction_read_only=on"
            )
        return self._conn

    def facts(self, tags: Sequence[str], min_fy: int) -> list[Fact]:
        from eval.gen.make_numeric_set import fact_from_row, facts_query

        sql, params = facts_query(list(tags), min_fy)
        return [fact_from_row(r) for r in self._connection().execute(sql, params).fetchall()]

    def companies(self) -> list[CompanyInfo]:
        rows = (
            self._connection()
            .execute("SELECT cik, name, ticker, sic, fye_mmdd, aliases FROM companies")
            .fetchall()
        )
        return [
            CompanyInfo(int(r[0]), str(r[1]), r[2], r[3], r[4], tuple(r[5] or ())) for r in rows
        ]

    def statement_tags(
        self, accessions: set[str], stmts: Sequence[str]
    ) -> dict[str, frozenset[str]]:
        from eval.gen.make_numeric_set import fsds_pre_presentation

        return fsds_pre_presentation(self.pre_table, stmts=tuple(stmts))(accessions)

    def statement_lines(
        self, accessions: set[str], stmts: Sequence[str]
    ) -> dict[str, tuple[StatementLine, ...]]:
        import duckdb

        from eval.gen.iceberg_files import snapshot_files

        snap = snapshot_files(self.pre_table)
        rows = (
            duckdb.connect()
            .execute(
                "SELECT adsh, tag, coalesce(plabel, ''), stmt FROM read_parquet(?) "
                "WHERE stmt IN (SELECT unnest(?::VARCHAR[])) AND inpth = 0 "
                "AND adsh IN (SELECT unnest(?::VARCHAR[]))",
                [snap.files, list(stmts), sorted(accessions)],
            )
            .fetchall()
        )
        out: dict[str, list[StatementLine]] = {}
        for adsh, tag, label, stmt in rows:
            out.setdefault(adsh, []).append(StatementLine(tag, label or label_from_tag(tag), stmt))
        return {k: tuple(v) for k, v in out.items()}

    def filing_url(self, cik: int, accession: str) -> str:
        return edgar_index_url(cik, accession)


@dataclass
class PostgresTextSource:
    """Chunks of 10-K sections from the serving ``chunks`` view (read-only)."""

    dsn: str
    _conn: Any = None

    def _connection(self) -> Any:
        if self._conn is None:
            import psycopg

            self._conn = psycopg.connect(
                self.dsn, autocommit=True, options="-c default_transaction_read_only=on"
            )
        return self._conn

    def candidates(self, sections: Sequence[str]) -> list[TextCandidate]:
        rows = (
            self._connection()
            .execute(
                """
                SELECT c.chunk_id, c.cik, c.fiscal_year, c.section, co.sic, co.name, c.accession,
                       c.chunk_index
                FROM chunks c JOIN companies co ON co.cik = c.cik
                WHERE c.form IN ('10-K', '10-K/A') AND c.doc_source = 'edgar_html'
                  AND c.section = ANY(%s) AND c.fiscal_year BETWEEN 2020 AND 2025
                  AND c.n_tokens >= 150 AND NOT coalesce(c.is_table, false)
                """,
                [list(sections)],
            )
            .fetchall()
        )
        return [TextCandidate(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7]) for r in rows]

    def passages(self, picked: Sequence[TextCandidate]) -> dict[str, list[tuple[str, str]]]:
        from eval.gen.draft_narrative import _fetch_passages

        return _fetch_passages(self._connection(), list(picked))
