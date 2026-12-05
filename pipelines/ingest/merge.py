"""Step 3 of a day: the single writer. staging Parquet into the curated tables.

Only this step (and the companyfacts step that follows it) commits to Iceberg; the workers write
staging only, so there are never two writers racing on a table's metadata (M10 section 8). The
tables are committed in the order filings, chunks, embeddings, one transaction each. That order
is what makes a rerun after a crash converge: once `filings` holds an accession, the next run
treats it as "already in the lake" and deletes its old chunk and embedding rows before appending.

After the commit, each 10-K gets a delta export (its served chunks with their vectors) and one
message on `serving-loads`. A 10-Q has no text delta (serving is 10-K-only, ADR-037); its numbers
arrive with the companyfacts step.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

from pipelines.common.ingest_models import (
    ANNUAL_FORMS,
    DayManifest,
    DeltaMessage,
    ManifestEntry,
    expected_kinds,
    manifest_key,
    utcnow,
)
from pipelines.ingest.deltas import served_chunks, write_chunks_delta
from pipelines.ingest.ingest_log import new_record, update_record
from pipelines.ingest.lake import Lake
from pipelines.ingest.staging import META, accessions_with, read_meta, read_part
from pipelines.ingest.storage import Storage

log = logging.getLogger(__name__)


def send_delta(sqs: Any, queue_url: str, message: DeltaMessage) -> None:
    sqs.send_message(QueueUrl=queue_url, MessageBody=message.model_dump_json())


def run_merge(
    day: date,
    *,
    storage: Storage,
    lake: Lake,
    sqs: Any,
    serving_loads_url: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or utcnow()
    manifest = storage.get_model(manifest_key(day), DayManifest)
    if manifest is None:
        raise FileNotFoundError(f"no manifest for {day}")
    by_accession = {e.accession: e for e in manifest.filings}
    ready = sorted(accessions_with(storage, day, META) & set(by_accession))

    filings: list[dict[str, Any]] = []
    chunks: list[dict[str, Any]] = []
    embeddings: list[dict[str, Any]] = []
    per: dict[str, tuple[list[dict[str, Any]], list[dict[str, Any]]]] = {}
    for accession in ready:
        filings += read_part(storage, day, accession, "filing")
        c = read_part(storage, day, accession, "chunks")
        e = read_part(storage, day, accession, "embeddings")
        chunks, embeddings = chunks + c, embeddings + e
        per[accession] = (c, e)

    existing = lake.existing_filings(ready)
    new_years = [f["fiscal_year"] for f in filings]
    lake.replace_filings(filings, existing=existing)
    old_ids = lake.replace_chunks(chunks, existing=existing, new_years=new_years)
    lake.replace_embeddings(embeddings, old_ids, replace=bool(existing))

    sent = 0
    for accession in ready:
        entry: ManifestEntry = by_accession[accession]
        meta = read_meta(storage, day, accession)
        assert meta is not None
        record = update_record(storage, new_record(entry, day), status="merged", merged_at=now)
        if entry.form not in ANNUAL_FORMS:
            continue
        c, e = per[accession]
        rows = served_chunks(c, e)
        uri, n = write_chunks_delta(storage, day, accession, rows)
        removed = len(
            {i for i in old_ids if i.startswith(f"{accession}#")} - {r["chunk_id"] for r in c}
        )
        send_delta(
            sqs,
            serving_loads_url,
            DeltaMessage(
                kind="chunks",
                day=day,
                accession=accession,
                cik=entry.cik,
                form=entry.form,
                delta_uri=uri,
                n_upserts=n,
                n_deletes=removed,
                expected_kinds=expected_kinds(entry.form),
                accepted_at=record.accepted_at,
                processed_at=record.processed_at,
                merged_at=record.merged_at,
            ),
        )
        sent += 1
    return {
        "day": day.isoformat(),
        "merged": len(ready),
        "filings_replaced": len(existing),
        "chunks": len(chunks),
        "embeddings": len(embeddings),
        "delta_messages": sent,
    }
