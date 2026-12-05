"""The SQS worker: one filing -> raw HTML in S3 -> parsed chunks -> embeddings -> staging Parquet.

Idempotent by accession: if the staging directory already holds a `_META.json` the message does
nothing (not even a request to the SEC). The raw object is keyed by accession as well and is
reused when present, with its sha256 recorded in the marker. The only HTTP goes through
`SecClient` (Hard rule 9).

Embeddings follow ADR-037: only 10-K and 10-K/A chunks are embedded; a 10-Q's chunks are parsed and
kept in the lake but get no vector (serving is 10-K-only, quarterly numbers come from facts).
"""

from __future__ import annotations

import gzip
import hashlib
import io
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import numpy as np

from pipelines.common.fiscal_ref import LabelOffset
from pipelines.common.ingest_models import (
    ANNUAL_FORMS,
    FailureMarker,
    FilingMessage,
    StagingMeta,
    raw_key,
    utcnow,
)
from pipelines.fetch.sec_client import SecClient
from pipelines.ingest.config import IngestConfig
from pipelines.ingest.ingest_log import new_record, update_record
from pipelines.ingest.staging import read_meta, write_failure, write_staging
from pipelines.ingest.storage import Storage
from pipelines.parsing.document import FilingMeta, parse_document

log = logging.getLogger(__name__)

EmbedFn = Callable[[list[str]], np.ndarray]
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
EMBED_DIM = 384


class FilingProcessingError(Exception):
    """The filing cannot be turned into chunks (the parser reported `error`); worth a retry."""


def gzip_deterministic(data: bytes) -> bytes:
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        gz.write(data)
    return buf.getvalue()


def _fetch_raw(msg: FilingMessage, storage: Storage, client: SecClient) -> tuple[bytes, str, str]:
    """(html, stored uri, sha256 of the stored gzip); reuses the object when it is already there."""
    entry = msg.entry
    key = raw_key(entry.cik, entry.accession)
    stored = storage.get_optional(key)
    if stored is None:
        html = client.get(entry.primary_doc_url)
        stored = gzip_deterministic(html)
        storage.put(key, stored)
    else:
        html = gzip.decompress(stored)
    return html, storage.uri(key), hashlib.sha256(stored).hexdigest()


def process_filing(
    msg: FilingMessage,
    *,
    storage: Storage,
    client: SecClient,
    embed: EmbedFn | None,
    now: datetime | None = None,
    onnx_sha256: str | None = None,
) -> StagingMeta:
    entry = msg.entry
    done = read_meta(storage, msg.day, entry.accession)
    if done is not None:
        return done

    html, raw_uri, raw_sha = _fetch_raw(msg, storage, client)
    meta = FilingMeta(
        accession=entry.accession,
        cik=entry.cik,
        form=entry.form,
        filed=entry.filed,
        accepted_at=(
            entry.accepted_at.astimezone(UTC).replace(tzinfo=None) if entry.accepted_at else None
        ),
        period_of_report=entry.period_of_report,
        primary_doc_url=entry.primary_doc_url,
        html_s3_uri=raw_uri,
        fye_mmdd=entry.fye_mmdd,
        label_offset=(
            LabelOffset(entry.label_offset, entry.label_offset_is_constant)
            if entry.label_offset is not None
            else None
        ),
    )
    filing, chunks = parse_document(html, meta)
    if filing.parse_status == "error":
        raise FilingProcessingError(filing.parse_error or "parse error")

    filing_row = filing.model_dump()
    filing_row["accepted_at"] = entry.accepted_at.astimezone(UTC) if entry.accepted_at else None
    chunk_rows = [c.model_dump() for c in chunks]
    embeddings: list[dict[str, Any]] = []
    if entry.form in ANNUAL_FORMS and chunk_rows:
        if embed is None:
            raise FilingProcessingError("no embedder configured for an annual filing")
        vectors = embed([c["text"] for c in chunk_rows])
        embedded_at = now or utcnow()
        embeddings = [
            {
                "chunk_id": c["chunk_id"],
                "model_name": EMBED_MODEL,
                "dim": EMBED_DIM,
                "embedding": [float(x) for x in v],
                "embedded_at": embedded_at,
            }
            for c, v in zip(chunk_rows, vectors, strict=True)
        ]
    staged = StagingMeta(
        accession=entry.accession,
        day=msg.day,
        cik=entry.cik,
        form=entry.form,
        raw_uri=raw_uri,
        raw_sha256=raw_sha,
        parse_status=filing.parse_status,
        parse_error=filing.parse_error,
        n_chunks=len(chunk_rows),
        n_embedded=len(embeddings),
        embedding_onnx_sha256=onnx_sha256,
        processed_at=now or utcnow(),
    )
    write_staging(
        storage,
        msg.day,
        entry.accession,
        {"filing": [filing_row], "chunks": chunk_rows, "embeddings": embeddings},
        staged,
    )
    update_record(
        storage, new_record(entry, msg.day), status="processed", processed_at=staged.processed_at
    )
    return staged


def handle_record(
    record: dict[str, Any],
    *,
    cfg: IngestConfig,
    storage: Storage,
    client: SecClient,
    embed: EmbedFn | None,
    onnx_sha256: str | None = None,
) -> None:
    """One SQS record. On the LAST attempt (the next failure sends it to the DLQ) a marker is
    written first, so the day's drain condition can count the filing as finished-and-failed."""
    msg = FilingMessage.model_validate_json(record["body"])
    attempt = int(record.get("attributes", {}).get("ApproximateReceiveCount", "1"))
    try:
        process_filing(msg, storage=storage, client=client, embed=embed, onnx_sha256=onnx_sha256)
    except Exception as exc:
        log.exception("attempt %d for %s failed", attempt, msg.entry.accession)
        if attempt >= cfg.max_receive_count:
            error = f"{type(exc).__name__}: {exc}"[:500]
            write_failure(
                storage,
                FailureMarker(
                    accession=msg.entry.accession,
                    day=msg.day,
                    attempts=attempt,
                    error=error,
                    failed_at=utcnow(),
                ),
            )
            update_record(storage, new_record(msg.entry, msg.day), status="failed", error=error)
        raise
