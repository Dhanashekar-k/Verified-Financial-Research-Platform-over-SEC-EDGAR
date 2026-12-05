"""PyIceberg access to the curated tables (the ONLY writer is the merge step; ADR-080).

Spark created `curated.filings`, `chunks`, `chunk_embeddings` and `facts` (`pipelines/spark/
curated_schemas.py`); here they are loaded by name through the Glue catalog. The schemas below are
used only to create the tables in tests (a SQLite catalog) and are checked against the Spark
schemas by `tests/unit/ingest/test_lake_schemas.py`.

Every write is ONE transaction per table: delete the rows that are being replaced, then append the
new ones. A rerun of a day deletes what the previous run appended and appends the same rows again,
so the final state does not change (never a blind append, `data-pipelines.md`).
"""

from __future__ import annotations

import warnings
from collections.abc import Iterable, Sequence
from typing import Any

import pyarrow as pa
from pyiceberg.catalog import Catalog, load_catalog
from pyiceberg.expressions import And, BooleanExpression, EqualTo, In
from pyiceberg.partitioning import PartitionField, PartitionSpec
from pyiceberg.schema import Schema
from pyiceberg.table import Table
from pyiceberg.transforms import BucketTransform, IdentityTransform
from pyiceberg.types import (
    BooleanType,
    DateType,
    DecimalType,
    FloatType,
    IntegerType,
    ListType,
    LongType,
    NestedField,
    StringType,
    TimestamptzType,
)

from pipelines.common.fiscal_ref import LabelOffset, SubmissionPeriod, label_offsets
from pipelines.ingest.config import IngestConfig

DOC_SOURCE_HTML = "edgar_html"


def _f(field_id: int, name: str, kind: Any) -> NestedField:
    return NestedField(field_id, name, kind, required=False)


def _list(field_id: int, element_id: int, name: str, element: Any) -> NestedField:
    return NestedField(
        field_id, name, ListType(element_id, element, element_required=False), required=False
    )


_S, _I, _L, _B, _D = StringType(), IntegerType(), LongType(), BooleanType(), DateType()

FILINGS = Schema(
    _f(1, "accession", _S), _f(2, "cik", _I), _f(3, "form", _S), _f(4, "filed", _D),
    _f(5, "accepted_at", TimestamptzType()), _f(6, "period_of_report", _D),
    _f(7, "fiscal_year", _I), _f(8, "fiscal_period", _S), _f(9, "primary_doc_url", _S),
    _f(10, "html_s3_uri", _S), _f(11, "parse_status", _S), _f(12, "parse_error", _S),
    _f(13, "n_sections", _I), _f(14, "n_chunks", _I), _f(15, "doc_source", _S),
    _list(16, 17, "dq_flags", _S),
)  # fmt: skip

CHUNKS = Schema(
    _f(1, "chunk_id", _S), _f(2, "cik", _I), _f(3, "accession", _S), _f(4, "form", _S),
    _f(5, "fiscal_year", _I), _f(6, "fiscal_period", _S), _f(7, "section", _S),
    _f(8, "section_title", _S), _f(9, "chunk_index", _I), _f(10, "text", _S),
    _f(11, "n_tokens", _I), _f(12, "is_table", _B), _f(13, "source_url", _S),
    _f(14, "anchor", _S), _f(15, "page", _I), _f(16, "doc_source", _S),
    _f(17, "corpus_version", _I),
)  # fmt: skip

CHUNK_EMBEDDINGS = Schema(
    _f(1, "chunk_id", _S), _f(2, "model_name", _S), _f(3, "dim", _I),
    _list(4, 5, "embedding", FloatType()), _f(6, "embedded_at", TimestamptzType()),
)  # fmt: skip

FACTS = Schema(
    _f(1, "fact_id", _L), _f(2, "fact_key", _L), _f(3, "cik", _I), _f(4, "tag", _S),
    _f(5, "taxonomy", _S), _f(6, "is_custom", _B), _f(7, "uom", _S), _f(8, "qtrs", _I),
    _f(9, "period_start", _D), _f(10, "period_end", _D), _f(11, "fiscal_year", _I),
    _f(12, "fiscal_period", _S), _f(13, "calendar_frame", _S), _f(14, "value", DecimalType(28, 4)),
    _f(15, "accession", _S), _f(16, "form", _S), _f(17, "filed", _D), _f(18, "is_latest", _B),
    _f(19, "is_original", _B), _f(20, "n_versions", _I), _f(21, "is_restated", _B),
    _list(22, 23, "dq_flags", _S), _list(24, 25, "derived_from", _L),
    _f(26, "anomaly_score", FloatType()),
)  # fmt: skip

SCHEMAS = {
    "filings": FILINGS,
    "chunks": CHUNKS,
    "chunk_embeddings": CHUNK_EMBEDDINGS,
    "facts": FACTS,
}


def _specs() -> dict[str, PartitionSpec]:
    def spec(*fields: PartitionField) -> PartitionSpec:
        return PartitionSpec(*fields)

    return {
        "filings": spec(PartitionField(7, 1000, IdentityTransform(), "fiscal_year")),
        "chunks": spec(
            PartitionField(16, 1000, IdentityTransform(), "doc_source"),
            PartitionField(5, 1001, IdentityTransform(), "fiscal_year"),
        ),
        "chunk_embeddings": spec(PartitionField(1, 1000, BucketTransform(16), "chunk_id_bucket")),
        "facts": spec(PartitionField(11, 1000, IdentityTransform(), "fiscal_year")),
    }


def create_curated_tables(catalog: Catalog, namespace: str) -> None:
    """Create the four tables with Spark's layout. Tests only: the real ones already exist."""
    catalog.create_namespace_if_not_exists(namespace)
    for name, spec in _specs().items():
        catalog.create_table_if_not_exists(
            f"{namespace}.{name}", schema=SCHEMAS[name], partition_spec=spec
        )


def load_lake_catalog(cfg: IngestConfig) -> Catalog:
    if cfg.catalog == "glue":
        return load_catalog("glue", **{"type": "glue", "glue.region": cfg.region})
    return load_catalog(
        "sql",
        **{"type": "sql", "uri": cfg.catalog_sql_uri, "warehouse": cfg.catalog_warehouse},
    )


def to_arrow(table: Table, rows: Sequence[dict[str, Any]]) -> pa.Table:
    """Rows as an Arrow table in the table's own schema (a missing key is NULL)."""
    schema = table.schema().as_arrow()
    columns = {f.name: [r.get(f.name) for r in rows] for f in schema}
    return pa.table(columns, schema=schema)


def _in(column: str, values: Iterable[Any]) -> BooleanExpression:
    return In(column, set(values))


class Lake:
    """The four curated tables of one namespace."""

    def __init__(self, catalog: Catalog, namespace: str = "curated") -> None:
        self._catalog, self.namespace = catalog, namespace

    def table(self, name: str) -> Table:
        return self._catalog.load_table(f"{self.namespace}.{name}")

    # -- reads

    def label_offset(self, cik: int, fye_mmdd: str) -> LabelOffset | None:
        """Rule 3 over the company's 10-K rows of `curated.filings` (None: none, so offset 0).

        A filing's own `fiscal_year` is `y_end(period) + offset` (ADR-023), so feeding it back as
        `sub_fy` returns the offset the batch job used.
        """
        arrow = (
            self.table("filings")
            .scan(
                row_filter=And(EqualTo("cik", cik), EqualTo("form", "10-K")),
                selected_fields=("accession", "form", "fiscal_year", "period_of_report"),
            )
            .to_arrow()
        )
        subs = [
            SubmissionPeriod(
                cik, r["accession"], r["form"], r["fiscal_year"], r["period"], fye_mmdd
            )
            for r in ({**row, "period": row["period_of_report"]} for row in arrow.to_pylist())
            if r["period"] is not None and r["fiscal_year"] is not None
        ]
        return label_offsets(subs).get(cik)

    def existing_filings(self, accessions: Iterable[str]) -> dict[str, int | None]:
        """accession -> fiscal_year for the filings already in `curated.filings`."""
        wanted = set(accessions)
        if not wanted:
            return {}
        arrow = (
            self.table("filings")
            .scan(row_filter=_in("accession", wanted), selected_fields=("accession", "fiscal_year"))
            .to_arrow()
        )
        return {r["accession"]: r["fiscal_year"] for r in arrow.to_pylist()}

    def chunk_ids_of(
        self, accessions: Iterable[str], fiscal_years: Iterable[int | None]
    ) -> set[str]:
        wanted = set(accessions)
        if not wanted:
            return set()
        flt: BooleanExpression = And(
            EqualTo("doc_source", DOC_SOURCE_HTML), _in("accession", wanted)
        )
        years = {y for y in fiscal_years if y is not None}
        if years and None not in set(fiscal_years):
            flt = And(flt, _in("fiscal_year", years))
        arrow = self.table("chunks").scan(row_filter=flt, selected_fields=("chunk_id",)).to_arrow()
        return set(arrow.column("chunk_id").to_pylist())

    # -- writes (merge step only)

    @staticmethod
    def replace(
        table: Table, delete_filter: BooleanExpression | None, rows: Sequence[dict[str, Any]]
    ) -> None:
        """Delete then append in ONE commit; with no rows and no filter nothing is committed."""
        arrow = to_arrow(table, rows)
        if delete_filter is None and arrow.num_rows == 0:
            return
        with table.transaction() as tx:
            if delete_filter is not None:
                with warnings.catch_warnings():  # "matched no records" is the normal first run
                    warnings.simplefilter("ignore", UserWarning)
                    tx.delete(delete_filter)
            if arrow.num_rows:
                tx.append(arrow)

    def replace_filings(
        self, rows: Sequence[dict[str, Any]], *, existing: dict[str, int | None]
    ) -> None:
        flt = _in("accession", existing) if existing else None
        self.replace(self.table("filings"), flt, rows)

    def replace_chunks(
        self,
        rows: Sequence[dict[str, Any]],
        *,
        existing: dict[str, int | None],
        new_years: Iterable[int | None],
    ) -> set[str]:
        """Replace the chunks of the day's accessions; returns the old chunk ids that went."""
        old_ids: set[str] = set()
        flt: BooleanExpression | None = None
        if existing:
            old_ids = self.chunk_ids_of(existing, [*existing.values(), *new_years])
            # No fiscal_year prune: the filings row may already carry the NEW year when an earlier
            # run crashed between the filings and chunks commits, so the old chunks can sit in
            # another partition. This is the rerun path only (an accession already in the lake).
            flt = And(EqualTo("doc_source", DOC_SOURCE_HTML), _in("accession", existing))
        self.replace(self.table("chunks"), flt, rows)
        return old_ids

    def replace_embeddings(
        self, rows: Sequence[dict[str, Any]], stale_ids: Iterable[str], *, replace: bool
    ) -> None:
        """`replace`: some of these filings were already in the lake, so delete before appending."""
        ids = {r["chunk_id"] for r in rows} | set(stale_ids)
        flt = _in("chunk_id", ids) if replace and ids else None
        self.replace(self.table("chunk_embeddings"), flt, rows)

    def replace_facts(
        self, rows: Sequence[dict[str, Any]], delete_ids: Iterable[int], fiscal_years: Iterable[int]
    ) -> None:
        """Replace the rows of these fact ids: delete `delete_ids` and the ids of `rows` themselves,
        then append `rows` (a rerun re-sends rows that are already there)."""
        ids = set(delete_ids) | {r["fact_id"] for r in rows}
        if not ids:
            self.replace(self.table("facts"), None, rows)
            return
        # Years are pruned to the new rows' fiscal years +-1: a fact the batch build labelled with a
        # neighbouring year (the label offset can differ, ADR-082) sits in the neighbouring
        # partition. A wider mismatch would leave a duplicate; parity is NOT MEASURED.
        years = {y + d for y in fiscal_years for d in (-1, 0, 1)}
        flt: BooleanExpression = And(_in("fact_id", ids), _in("fiscal_year", years))
        self.replace(self.table("facts"), flt, rows)
