"""The incremental loader: apply one accession's delta to the LIVE tables in one transaction.

    python -m serving.load.incremental            # systemd: edgarqa-incremental-loader.service

It long-polls the `serving-loads` queue. For each message it reads the delta files the merge or
companyfacts step wrote, then in ONE transaction:

  1. share-locks the `corpus_state` row (a swap must wait for us) and resolves `facts_v<live>` /
     `chunks_v<live>`: the views are not written through, the live tables are;
  2. removes what the delta says is gone (chunks of the accession that a re-parse no longer
     produces; fact versions that stopped being the latest or the original) and upserts the rest
     with INSERT ... ON CONFLICT DO UPDATE, so applying a delta twice changes nothing;
  3. records the kind in `ingest_log` and, if that completes the filing's expected kinds, sets
     `searchable_at` (once, never moved);
  4. bumps `corpus_state.minor`.

After the commit the answer cache is purged (the API keys it on the live version only, so a minor
bump alone would leave stale answers; ADR-080) and the S3 mirror of the log record is updated.
HNSW and GIN indexes accept inserts, so nothing is rebuilt; at tens of filings a day the writes
are small next to the read load (ADR-080 records this).
"""

from __future__ import annotations

import io
import logging
import os
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import psycopg
import pyarrow.parquet as pq

from pipelines.common.ingest_models import (
    DELTA_CHUNK_COLUMNS,
    DELTA_FACT_COLUMNS,
    DELTA_FILES,
    DELTA_MANIFEST,
    DeltaManifest,
    DeltaMessage,
    IngestLogRecord,
)
from pipelines.ingest.storage import Storage, open_storage, split_uri

log = logging.getLogger(__name__)

SQL_DIR = Path(__file__).resolve().parents[1] / "sql" / "ingest"
PURGE_AGAIN_AFTER_S = 90.0  # an answer computed from the old corpus may still be in flight


class LoaderError(Exception):
    """The delta cannot be applied (the live tables are missing, the files are unreadable)."""


def ensure_schema(conn: psycopg.Connection[Any]) -> None:
    for path in sorted(SQL_DIR.glob("*.sql")):
        conn.execute(path.read_text(encoding="utf-8").encode())


def _vector(values: Sequence[float]) -> str:
    """halfvec text; cast to float16 first because halfvec stores half precision anyway."""
    return "[" + ",".join(map(repr, np.asarray(values, dtype=np.float16).tolist())) + "]"


def _upsert_sql(table: str, columns: Sequence[str], key: str) -> str:
    marks = ", ".join(
        {"derived_from": "%s::bigint[]", "embedding": "%s::halfvec"}.get(c, "%s") for c in columns
    )
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns if c != key)
    return (
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks}) "
        f"ON CONFLICT ({key}) DO UPDATE SET {updates}"
    )


def _rows(data: bytes, columns: Sequence[str]) -> list[tuple[Any, ...]]:
    table = pq.read_table(io.BytesIO(data), columns=list(columns))
    out = []
    for rec in table.to_pylist():
        row = []
        for c in columns:
            v = rec[c]
            if c == "embedding" and v is not None:
                v = _vector(v)
            row.append(v)
        out.append(tuple(row))
    return out


class IncrementalLoader:
    def __init__(
        self,
        dsn: str,
        storage: Storage,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._dsn, self._storage, self._clock = dsn, storage, clock

    # -- reading a delta

    def _read_delta(self, msg: DeltaMessage) -> tuple[DeltaManifest, bytes]:
        _, prefix = split_uri(msg.delta_uri)
        manifest = self._storage.get_model(f"{prefix}{DELTA_MANIFEST}", DeltaManifest)
        if manifest is None or manifest.kind != msg.kind or manifest.accession != msg.accession:
            raise LoaderError(f"{msg.delta_uri}: no matching {DELTA_MANIFEST}")
        data = self._storage.get_optional(f"{prefix}{DELTA_FILES[msg.kind]}")
        if data is None:
            raise LoaderError(f"{msg.delta_uri}: {DELTA_FILES[msg.kind]} is missing")
        return manifest, data

    # -- one transaction

    def apply(self, msg: DeltaMessage) -> IngestLogRecord:
        manifest, data = self._read_delta(msg)
        with psycopg.connect(self._dsn) as conn, conn.transaction():
            row = conn.execute(
                "SELECT live_version FROM corpus_state WHERE id = 1 FOR SHARE"
            ).fetchone()
            if row is None:
                raise LoaderError("corpus_state has no live version: load a snapshot first")
            live = int(row[0])
            if msg.kind == "chunks":
                self._apply_chunks(conn, live, msg, manifest, data)
            else:
                self._apply_facts(conn, live, manifest, data)
            record = self._record(conn, msg)
            conn.execute("UPDATE corpus_state SET minor = minor + 1 WHERE id = 1")
        self.purge_cache()
        self._mirror(record)
        return record

    @staticmethod
    def _apply_chunks(
        conn: psycopg.Connection[Any], live: int, msg: DeltaMessage, m: DeltaManifest, data: bytes
    ) -> None:
        table = f"chunks_v{live}"
        conn.execute(
            f"DELETE FROM {table} WHERE cik = %s AND accession = %s AND chunk_id <> ALL(%s)",
            (msg.cik, msg.accession, m.keep_ids or []),
        )
        rows = _rows(data, DELTA_CHUNK_COLUMNS)
        with conn.cursor() as cur:
            cur.executemany(_upsert_sql(table, DELTA_CHUNK_COLUMNS, "chunk_id"), rows)

    @staticmethod
    def _apply_facts(
        conn: psycopg.Connection[Any], live: int, m: DeltaManifest, data: bytes
    ) -> None:
        table = f"facts_v{live}"
        if m.delete_ids:
            conn.execute(f"DELETE FROM {table} WHERE fact_id = ANY(%s)", (m.delete_ids,))
        rows = _rows(data, DELTA_FACT_COLUMNS)
        with conn.cursor() as cur:
            cur.executemany(_upsert_sql(table, DELTA_FACT_COLUMNS, "fact_id"), rows)

    def _record(self, conn: psycopg.Connection[Any], msg: DeltaMessage) -> IngestLogRecord:
        now = self._clock()
        cur = conn.execute(
            "SELECT applied_kinds, searchable_at, facts_missing FROM ingest_log "
            "WHERE accession = %s FOR UPDATE",
            (msg.accession,),
        ).fetchone()
        applied = sorted(set(cur[0] if cur else []) | {msg.kind})
        searchable_at = cur[1] if cur else None
        # a facts delta says whether companyfacts had the accession; a rerun that finds it clears
        # the flag (a chunks delta leaves it alone)
        facts_missing = msg.facts_missing if msg.kind == "facts" else bool(cur[2] if cur else False)
        # an accession whose numbers are missing is not searchable yet: the freshness clock keeps
        # running until a later delta brings them (T10 must not count an empty facts delta)
        if searchable_at is None and not facts_missing and set(msg.expected_kinds) <= set(applied):
            searchable_at = now
        status = "searchable" if searchable_at else "merged"
        conn.execute(
            "INSERT INTO ingest_log (accession, cik, form, day, accepted_at, processed_at, "
            "merged_at, searchable_at, status, expected_kinds, applied_kinds, facts_missing) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (accession) DO UPDATE SET "
            "accepted_at = COALESCE(ingest_log.accepted_at, EXCLUDED.accepted_at), "
            "processed_at = COALESCE(ingest_log.processed_at, EXCLUDED.processed_at), "
            "merged_at = COALESCE(ingest_log.merged_at, EXCLUDED.merged_at), "
            "searchable_at = EXCLUDED.searchable_at, status = EXCLUDED.status, "
            "applied_kinds = EXCLUDED.applied_kinds, facts_missing = EXCLUDED.facts_missing, "
            "updated_at = now()",
            (
                msg.accession, msg.cik, msg.form, msg.day, msg.accepted_at, msg.processed_at,
                msg.merged_at, searchable_at, status, list(msg.expected_kinds), applied,
                facts_missing,
            ),
        )  # fmt: skip
        return IngestLogRecord(
            accession=msg.accession,
            cik=msg.cik,
            form=msg.form,
            filed=msg.day,  # the Postgres row has no `filed`; the S3 record keeps the manifest's
            day=msg.day,
            accepted_at=msg.accepted_at,
            processed_at=msg.processed_at,
            merged_at=msg.merged_at,
            searchable_at=searchable_at,
            status=status,
            expected_kinds=list(msg.expected_kinds),
            applied_kinds=applied,
            facts_missing=facts_missing,
        )

    # -- after the commit

    def purge_cache(self) -> int:
        """Drop every cached answer: any new filing can change any answer (ADR-080)."""
        with psycopg.connect(self._dsn, autocommit=True) as conn:
            if conn.execute("SELECT to_regclass('api_cache')").fetchone()[0] is None:  # type: ignore[index]
                return 0
            return conn.execute("DELETE FROM api_cache").rowcount

    def _mirror(self, record: IngestLogRecord) -> None:
        """Copy the searchable time into the S3 record (the freshness report reads S3)."""
        from pipelines.ingest.ingest_log import update_record

        try:
            update_record(
                self._storage,
                record,
                status=record.status,
                searchable_at=record.searchable_at,
                facts_missing=record.facts_missing,
            )
        except Exception:  # noqa: BLE001 - the database commit is done; Postgres is the record
            log.exception("could not mirror the log record of %s to S3", record.accession)


def run_forever(  # pragma: no cover - the polling loop is exercised on the box
    loader: IncrementalLoader, sqs: Any, queue_url: str, stop: Callable[[], bool] = lambda: False
) -> None:
    purge_at: float | None = None
    while not stop():
        resp = sqs.receive_message(
            QueueUrl=queue_url, MaxNumberOfMessages=1, WaitTimeSeconds=20, VisibilityTimeout=300
        )
        for m in resp.get("Messages", []):
            msg = DeltaMessage.model_validate_json(m["Body"])
            try:
                loader.apply(msg)
            except Exception:
                log.exception(
                    "applying %s %s failed; the message returns to the queue",
                    msg.kind,
                    msg.accession,
                )
                continue
            sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=m["ReceiptHandle"])
            purge_at = time.monotonic() + PURGE_AGAIN_AFTER_S
        if purge_at is not None and time.monotonic() >= purge_at:
            loader.purge_cache()
            purge_at = None


def main() -> int:  # pragma: no cover
    import boto3

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    dsn = os.environ["EDGARQA_PG_DSN"]
    bucket = os.environ["EDGARQA_LAKE_BUCKET"]
    queue = os.environ["EDGARQA_SERVING_LOADS_QUEUE_URL"]
    with psycopg.connect(dsn, autocommit=True) as conn:
        ensure_schema(conn)
    loader = IncrementalLoader(dsn, open_storage(f"s3://{bucket}"))
    run_forever(
        loader, boto3.client("sqs", region_name=os.environ.get("AWS_REGION", "us-east-2")), queue
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
