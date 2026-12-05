"""Delta exports: the files the box's loader applies (one directory per accession and kind).

The columns are exactly the serving export's (`pipelines/spark/export_serving.py`), so the loader's
INSERT ... ON CONFLICT writes the same shape `load_snapshot` COPYs. Chunks are filtered as the
export filters them (served forms, `n_tokens > 5`, an embedding of the pinned size).
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from pipelines.common.ingest_models import (
    DELTA_FILES,
    DELTA_MANIFEST,
    MIN_TOKENS_EXCLUSIVE,
    DeltaManifest,
    Kind,
    delta_prefix,
)
from pipelines.ingest.storage import Storage

CHUNKS_SCHEMA = pa.schema(
    [
        ("chunk_id", pa.string()), ("cik", pa.int32()), ("accession", pa.string()),
        ("form", pa.string()), ("fiscal_year", pa.int32()), ("fiscal_period", pa.string()),
        ("section", pa.string()), ("section_title", pa.string()), ("chunk_index", pa.int32()),
        ("text", pa.string()), ("n_tokens", pa.int32()), ("is_table", pa.bool_()),
        ("source_url", pa.string()), ("anchor", pa.string()), ("page", pa.int32()),
        ("doc_source", pa.string()), ("tenant_id", pa.int32()),
        ("embedding", pa.list_(pa.float32())),
    ]
)  # fmt: skip
FACTS_SCHEMA = pa.schema(
    [
        ("fact_id", pa.int64()), ("fact_key", pa.int64()), ("cik", pa.int32()),
        ("tag", pa.string()), ("taxonomy", pa.string()), ("uom", pa.string()),
        ("qtrs", pa.int32()), ("period_start", pa.date32()), ("period_end", pa.date32()),
        ("fiscal_year", pa.int32()), ("fiscal_period", pa.string()),
        ("calendar_frame", pa.string()), ("value", pa.decimal128(28, 4)),
        ("accession", pa.string()), ("form", pa.string()), ("filed", pa.date32()),
        ("is_latest", pa.bool_()), ("is_original", pa.bool_()), ("is_restated", pa.bool_()),
        ("anomaly_score", pa.float32()), ("derived_from", pa.list_(pa.int64())),
    ]
)  # fmt: skip
_SCHEMAS = {"chunks": CHUNKS_SCHEMA, "facts": FACTS_SCHEMA}


def served_chunks(
    chunks: Sequence[dict[str, Any]], embeddings: Sequence[dict[str, Any]]
) -> list[dict[str, Any]]:
    """The chunks the export would serve: enough tokens and a vector (joined by chunk_id)."""
    vectors = {e["chunk_id"]: e["embedding"] for e in embeddings}
    out = []
    for c in chunks:
        if (c.get("n_tokens") or 0) <= MIN_TOKENS_EXCLUSIVE or c["chunk_id"] not in vectors:
            continue
        out.append({**c, "tenant_id": None, "embedding": vectors[c["chunk_id"]]})
    return out


def _write(
    storage: Storage,
    kind: Kind,
    day: date,
    accession: str,
    rows: Sequence[dict[str, Any]],
    manifest: DeltaManifest,
) -> str:
    schema = _SCHEMAS[kind]
    prefix = delta_prefix(day, accession, kind)
    table = pa.table({f.name: [r.get(f.name) for r in rows] for f in schema}, schema=schema)
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="zstd")
    storage.put(f"{prefix}{DELTA_FILES[kind]}", buf.getvalue())
    storage.put_model(f"{prefix}{DELTA_MANIFEST}", manifest)  # last: the loader reads it first
    return storage.uri(prefix.rstrip("/")) + "/"


def write_chunks_delta(
    storage: Storage, day: date, accession: str, rows: Sequence[dict[str, Any]]
) -> tuple[str, int]:
    manifest = DeltaManifest(
        kind="chunks",
        accession=accession,
        n_upserts=len(rows),
        keep_ids=sorted(r["chunk_id"] for r in rows),
    )
    return _write(storage, "chunks", day, accession, rows, manifest), len(rows)


def write_facts_delta(
    storage: Storage,
    day: date,
    accession: str,
    rows: Sequence[dict[str, Any]],
    delete_ids: Sequence[int],
) -> tuple[str, int]:
    rows = [{**r, "value": None if r["value"] is None else Decimal(r["value"])} for r in rows]
    manifest = DeltaManifest(
        kind="facts", accession=accession, n_upserts=len(rows), delete_ids=sorted(set(delete_ids))
    )
    return _write(storage, "facts", day, accession, rows, manifest), len(rows)
