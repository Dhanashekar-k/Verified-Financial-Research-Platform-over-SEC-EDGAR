"""Staging Parquet: what a worker leaves for the merge step (workers never touch Iceberg).

One directory per (day, accession). `_META.json` is written LAST, so a directory without it is a
half-finished attempt that nobody reads; a retry overwrites the part files and then writes the
marker. S3 puts are atomic per object, which gives the "temp then final" guarantee at the level
that matters here: a reader either sees a complete directory (marker present, part sha256 values
match) or does not use it.
"""

from __future__ import annotations

import hashlib
import io
from collections.abc import Sequence
from datetime import date
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from pipelines.common.ingest_models import (
    FailureMarker,
    StagingMeta,
    day_staging_prefix,
    staging_prefix,
)
from pipelines.ingest import lake
from pipelines.ingest.storage import Storage

SCHEMAS: dict[str, pa.Schema] = {
    "filing": lake.FILINGS.as_arrow(),
    "chunks": lake.CHUNKS.as_arrow(),
    "embeddings": lake.CHUNK_EMBEDDINGS.as_arrow(),
}
META = "_META.json"
FAILED = "_FAILED.json"


def to_parquet_bytes(schema: pa.Schema, rows: Sequence[dict[str, Any]]) -> bytes:
    table = pa.table({f.name: [r.get(f.name) for r in rows] for f in schema}, schema=schema)
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="zstd")
    return buf.getvalue()


def from_parquet_bytes(data: bytes) -> list[dict[str, Any]]:
    return pq.read_table(io.BytesIO(data)).to_pylist()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_staging(
    storage: Storage,
    day: date,
    accession: str,
    parts: dict[str, Sequence[dict[str, Any]]],
    meta: StagingMeta,
) -> None:
    prefix = staging_prefix(day, accession)
    for name, rows in parts.items():
        storage.put(f"{prefix}{name}.parquet", to_parquet_bytes(SCHEMAS[name], rows))
    storage.put_model(f"{prefix}{META}", meta)  # the completion marker, last
    storage.delete(f"{prefix}{FAILED}")


def read_meta(storage: Storage, day: date, accession: str) -> StagingMeta | None:
    return storage.get_model(f"{staging_prefix(day, accession)}{META}", StagingMeta)


def read_part(storage: Storage, day: date, accession: str, name: str) -> list[dict[str, Any]]:
    return from_parquet_bytes(storage.get(f"{staging_prefix(day, accession)}{name}.parquet"))


def write_failure(storage: Storage, marker: FailureMarker) -> None:
    storage.put_model(f"{staging_prefix(marker.day, marker.accession)}{FAILED}", marker)


def accessions_with(storage: Storage, day: date, marker_name: str) -> set[str]:
    """Accessions of `day` whose staging directory holds `marker_name`."""
    prefix = day_staging_prefix(day)
    found: set[str] = set()
    for key in storage.list_keys(prefix):
        parts = key[len(prefix) :].split("/")
        if len(parts) == 2 and parts[1] == marker_name:
            found.add(parts[0])
    return found
