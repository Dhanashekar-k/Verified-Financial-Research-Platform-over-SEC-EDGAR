"""Shapes that cross module boundaries in the incremental ingestion path (M10, ADR-080).

Contract: `docs/plan/05_data_contracts.md` section 3.1. Pure Pydantic and the standard library, so
the Lambdas and the serving box's loader (whose code bundle carries `pipelines/common` only) import
the same definitions.

S3 layout under the lake bucket (one place, so a rename is one edit):

    ingest/manifests/{day}.json                    DayManifest   (discover)
    ingest/done/{day}.json                         DoneMarker    (the last state of a day)
    ingest/first_seen/{day}.json                   when master.{day}.idx first answered 200
    ingest/staging/{day}/{accession}/              filing.parquet chunks.parquet embeddings.parquet
                                                   and _META.json LAST (the completion marker)
    ingest/staging/{day}/{accession}/_FAILED.json  FailureMarker (the last attempt gave up)
    ingest/log/{accession}.json                    IngestLogRecord (every stage updates its fields)
    exports/serving/incremental/{day}/{accession}/{kind}/   the delta files for the loader
    raw/filings/{cik}/{accession}.htm.gz           the fetched document (same layout as M2)
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = 1
FILING_FORMS = ("10-K", "10-K/A", "10-Q", "10-Q/A")
ANNUAL_FORMS = ("10-K", "10-K/A")  # the forms whose chunks are embedded and served (ADR-037)

Kind = Literal["chunks", "facts"]
Status = Literal["accepted", "processed", "merged", "searchable", "failed"]


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    """A timezone-aware UTC datetime (a naive one is taken to be UTC already)."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def expected_kinds(form: str) -> list[Kind]:
    """Which deltas make a filing fully searchable: a 10-K's text and numbers, a 10-Q's numbers."""
    return ["chunks", "facts"] if form in ANNUAL_FORMS else ["facts"]


# ----------------------------------------------------------------------------- keys


def manifest_key(day: date) -> str:
    return f"ingest/manifests/{day.isoformat()}.json"


def done_key(day: date) -> str:
    return f"ingest/done/{day.isoformat()}.json"


def first_seen_key(day: date) -> str:
    return f"ingest/first_seen/{day.isoformat()}.json"


def staging_prefix(day: date, accession: str) -> str:
    return f"ingest/staging/{day.isoformat()}/{accession}/"


def day_staging_prefix(day: date) -> str:
    return f"ingest/staging/{day.isoformat()}/"


def log_key(accession: str) -> str:
    return f"ingest/log/{accession}.json"


def raw_key(cik: int, accession: str) -> str:
    return f"raw/filings/{cik}/{accession}.htm.gz"


def delta_prefix(day: date, accession: str, kind: Kind) -> str:
    return f"exports/serving/incremental/{day.isoformat()}/{accession}/{kind}/"


# ----------------------------------------------------------------------------- models


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ManifestEntry(_Frozen):
    """One filing discover decided to process (what `process_filing` needs, nothing else)."""

    accession: str
    cik: int
    form: str
    filed: date
    accepted_at: datetime | None = (
        None  # the SEC acceptance time, UTC: the freshness clock starts here
    )
    period_of_report: date | None = None
    primary_doc_url: str
    fye_mmdd: str | None = None
    fye_from_companies: bool = False
    label_offset: int | None = None  # None: the company has no 10-K in curated.filings (default 0)
    label_offset_is_constant: bool = True


class SkippedFiling(_Frozen):
    accession: str
    cik: int
    form: str
    reason: str


class DayManifest(_Frozen):
    schema_version: int = SCHEMA_VERSION
    day: date
    generated_at: datetime
    index_url: str
    filings: list[ManifestEntry]
    skipped: list[SkippedFiling] = Field(default_factory=list)  # in the index, not processable


class DoneMarker(_Frozen):
    day: date
    completed_at: datetime
    n_filings: int
    n_failed: int = 0
    n_skipped: int = 0
    index_status: Literal["ok", "absent"] = "ok"
    complete: bool = True  # False: something may still arrive for this day (rerun it)


class FilingMessage(_Frozen):
    """The body of one SQS message on `filings`."""

    day: date
    entry: ManifestEntry


class StagingMeta(_Frozen):
    accession: str
    day: date
    cik: int
    form: str
    raw_uri: str | None
    raw_sha256: str | None
    parse_status: str
    parse_error: str | None = None
    n_chunks: int
    n_embedded: int
    embedding_onnx_sha256: str | None = None
    processed_at: datetime


class FailureMarker(_Frozen):
    accession: str
    day: date
    attempts: int
    error: str
    failed_at: datetime


class DeltaMessage(_Frozen):
    """The body of one SQS message on `serving-loads` (one accession, one kind)."""

    schema_version: int = SCHEMA_VERSION
    kind: Kind
    day: date
    accession: str
    cik: int
    form: str
    delta_uri: str  # s3://<lake>/exports/serving/incremental/{day}/{accession}/{kind}/
    n_upserts: int
    n_deletes: int
    expected_kinds: list[Kind]
    accepted_at: datetime | None = None
    processed_at: datetime | None = None
    merged_at: datetime | None = None
    facts_missing: bool = (
        False  # kind == facts only: companyfacts had no facts for the accession yet
    )


class IngestLogRecord(BaseModel):
    """`ingest_log` (Postgres) and `ingest/log/{accession}.json` (S3): one row per accession."""

    accession: str
    cik: int
    form: str
    filed: date
    day: date
    accepted_at: datetime | None = None
    processed_at: datetime | None = None
    merged_at: datetime | None = None
    searchable_at: datetime | None = None
    status: Status = "accepted"
    expected_kinds: list[Kind] = Field(default_factory=list)
    applied_kinds: list[Kind] = Field(default_factory=list)
    facts_missing: bool = False
    error: str | None = None


# ----------------------------------------------------------------------------- delta files

DELTA_FACT_COLUMNS = (
    "fact_id", "fact_key", "cik", "tag", "taxonomy", "uom", "qtrs", "period_start", "period_end",
    "fiscal_year", "fiscal_period", "calendar_frame", "value", "accession", "form", "filed",
    "is_latest", "is_original", "is_restated", "anomaly_score", "derived_from",
)  # fmt: skip
DELTA_CHUNK_COLUMNS = (
    "chunk_id", "cik", "accession", "form", "fiscal_year", "fiscal_period", "section",
    "section_title", "chunk_index", "text", "n_tokens", "is_table", "source_url", "anchor", "page",
    "doc_source", "tenant_id", "embedding",
)  # fmt: skip
DELTA_FILES = {"chunks": "chunks.parquet", "facts": "facts.parquet"}
DELTA_MANIFEST = "_DELTA.json"
MIN_TOKENS_EXCLUSIVE = (
    5  # chunks with n_tokens <= 5 are embedded in the lake, never served (ADR-035)
)


class DeltaManifest(_Frozen):
    """`_DELTA.json` next to the Parquet file: what the loader must remove besides the upserts.

    chunks: the loader deletes the accession's served chunks whose id is NOT in `keep_ids` (a
    re-parse that produced fewer chunks leaves no stale ones). facts: it deletes `delete_ids`
    (versions that stopped being the latest or the original of their fact).
    """

    kind: Kind
    accession: str
    n_upserts: int
    keep_ids: list[str] | None = None
    delete_ids: list[int] | None = None
