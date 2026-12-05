"""The incremental loader against a REAL Postgres 17 + pgvector (Testcontainers; Docker needed).

The deltas are written by the production writers (`pipelines.ingest.deltas`) to moto S3 and read
back by the loader, so the Parquet shape contract is exercised on both sides. The container is
memory-capped (the Docker VM is shared with other projects).
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import boto3
import psycopg
import pytest
from moto import mock_aws

from pipelines.common.ingest_models import DeltaMessage, IngestLogRecord, expected_kinds, log_key
from pipelines.ingest.deltas import write_chunks_delta, write_facts_delta
from pipelines.ingest.storage import S3Storage
from serving.load.incremental import IncrementalLoader, LoaderError, ensure_schema
from serving.load.load_snapshot import _create_tables

DAY = date(2026, 12, 3)
T = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
ACC_K, ACC_Q = "0000000001-26-000001", "0000000002-26-000001"


@pytest.fixture(scope="module")
def pg_url() -> Iterator[str]:
    try:
        from testcontainers.community.postgres import PostgresContainer
    except ImportError:
        from testcontainers.postgres import PostgresContainer  # type: ignore[no-redef]
    box = PostgresContainer("pgvector/pgvector:pg17", driver=None).with_kwargs(mem_limit="768m")
    with box as pg:
        yield pg.get_connection_url()


@pytest.fixture
def dsn(pg_url: str) -> Iterator[str]:
    name = f"t_{uuid4().hex[:12]}"
    with psycopg.connect(pg_url, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    url = urlsplit(pg_url)._replace(path=f"/{name}").geturl()
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute(
            "CREATE TABLE corpus_state (id int PRIMARY KEY DEFAULT 1 CHECK (id = 1), "
            "live_version int NOT NULL, previous_version int, swapped_at timestamptz)"
        )
        for v in (1, 2):
            _create_tables(conn, v)
        conn.execute("INSERT INTO corpus_state (live_version) VALUES (1)")
        conn.execute("CREATE VIEW facts AS SELECT * FROM facts_v1")
        conn.execute("CREATE VIEW chunks AS SELECT * FROM chunks_v1")
        conn.execute("CREATE TABLE api_cache (cache_key text PRIMARY KEY, response jsonb)")
        ensure_schema(conn)
    yield url
    with psycopg.connect(pg_url, autocommit=True) as admin:
        admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture
def storage() -> Iterator[S3Storage]:
    with mock_aws():
        s3 = boto3.client("s3", region_name="us-east-2")
        s3.create_bucket(
            Bucket="lake", CreateBucketConfiguration={"LocationConstraint": "us-east-2"}
        )
        yield S3Storage("lake", client=s3)


def q(dsn: str, sql: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    with psycopg.connect(dsn, autocommit=True) as conn:
        cur = conn.execute(sql, params)
        return cur.fetchall() if cur.description else []


def chunk(accession: str, i: int, text: str = "revenue grew") -> dict[str, Any]:
    vec = [0.0] * 384
    vec[i % 384] = 1.0
    return {
        "chunk_id": f"{accession}#1#{i:04d}", "cik": int(accession[:10]), "accession": accession,
        "form": "10-K", "fiscal_year": 2025, "fiscal_period": "FY", "section": "1",
        "section_title": "Business", "chunk_index": i, "text": f"{text} {i}", "n_tokens": 50,
        "is_table": False, "source_url": "https://www.sec.gov/x", "anchor": None, "page": None,
        "doc_source": "edgar_html", "tenant_id": None, "embedding": vec,
    }  # fmt: skip


def fact_row(
    fid: int, accession: str, *, latest: bool = True, orig: bool = True, value: str = "10"
) -> dict[str, Any]:
    return {
        "fact_id": fid, "fact_key": 7, "cik": int(accession[:10]), "tag": "Revenues",
        "taxonomy": "us-gaap", "uom": "USD", "qtrs": 4, "period_start": date(2025, 1, 1),
        "period_end": date(2025, 12, 31), "fiscal_year": 2025, "fiscal_period": "FY",
        "calendar_frame": "CY2025", "value": Decimal(value), "accession": accession,
        "form": "10-K", "filed": date(2026, 2, 1), "is_latest": latest, "is_original": orig,
        "is_restated": False, "anomaly_score": None, "derived_from": [1, 2],
    }  # fmt: skip


def chunks_msg(
    storage: S3Storage, accession: str, rows: list[dict[str, Any]], form: str = "10-K"
) -> DeltaMessage:
    uri, n = write_chunks_delta(storage, DAY, accession, rows)
    return DeltaMessage(
        kind="chunks", day=DAY, accession=accession, cik=int(accession[:10]), form=form,
        delta_uri=uri, n_upserts=n, n_deletes=0, expected_kinds=expected_kinds(form),
        accepted_at=T, processed_at=T, merged_at=T,
    )  # fmt: skip


def facts_msg(
    storage: S3Storage,
    accession: str,
    rows: list[dict[str, Any]],
    deletes: list[int],
    form: str = "10-K",
) -> DeltaMessage:
    uri, n = write_facts_delta(storage, DAY, accession, rows, deletes)
    return DeltaMessage(kind="facts", day=DAY, accession=accession, cik=int(accession[:10]),
                        form=form, delta_uri=uri, n_upserts=n, n_deletes=len(deletes),
                        expected_kinds=expected_kinds(form), accepted_at=T, processed_at=T,
                        merged_at=T)  # fmt: skip


def loader(dsn: str, storage: S3Storage, now: datetime = T) -> IncrementalLoader:
    return IncrementalLoader(dsn, storage, clock=lambda: now)


def test_chunks_are_upserted_into_the_live_table_and_searchable_through_the_view(
    dsn: str, storage: S3Storage
) -> None:
    rows = [chunk(ACC_K, 0, "supply chain risk"), chunk(ACC_K, 1, "liquidity")]

    loader(dsn, storage).apply(chunks_msg(storage, ACC_K, rows))

    assert q(dsn, "SELECT count(*) FROM chunks")[0][0] == 2
    hit = q(dsn, "SELECT chunk_id FROM chunks WHERE tsv @@ plainto_tsquery('english', 'supply')")
    assert hit == [(f"{ACC_K}#1#0000",)]
    nearest = q(dsn, "SELECT chunk_id FROM chunks ORDER BY embedding <=> %s::halfvec LIMIT 1",
                ("[" + ",".join(["1"] + ["0"] * 383) + "]",))  # fmt: skip
    assert nearest == [(f"{ACC_K}#1#0000",)]


def test_applying_a_delta_twice_changes_nothing_and_a_changed_text_is_replaced(
    dsn: str, storage: S3Storage
) -> None:
    msg = chunks_msg(storage, ACC_K, [chunk(ACC_K, 0), chunk(ACC_K, 1)])
    ld = loader(dsn, storage)
    ld.apply(msg)
    before = q(dsn, "SELECT chunk_id, text FROM chunks_v1 ORDER BY 1")

    ld.apply(msg)

    assert q(dsn, "SELECT chunk_id, text FROM chunks_v1 ORDER BY 1") == before
    ld.apply(chunks_msg(storage, ACC_K, [chunk(ACC_K, 0, "edited"), chunk(ACC_K, 1)]))
    assert q(dsn, "SELECT text FROM chunks_v1 WHERE chunk_id = %s", (f"{ACC_K}#1#0000",)) == [
        ("edited 0",)
    ]


def test_a_reparse_with_fewer_chunks_removes_the_stale_ones_of_that_accession_only(
    dsn: str, storage: S3Storage
) -> None:
    other = "0000000003-26-000001"
    ld = loader(dsn, storage)
    ld.apply(chunks_msg(storage, other, [chunk(other, 0)]))
    ld.apply(chunks_msg(storage, ACC_K, [chunk(ACC_K, i) for i in range(4)]))

    ld.apply(chunks_msg(storage, ACC_K, [chunk(ACC_K, 0), chunk(ACC_K, 1)]))

    ids = [r[0] for r in q(dsn, "SELECT chunk_id FROM chunks_v1 ORDER BY 1")]
    assert ids == [f"{ACC_K}#1#0000", f"{ACC_K}#1#0001", f"{other}#1#0000"]


def test_facts_are_upserted_and_versions_that_stopped_being_selected_are_deleted(
    dsn: str, storage: S3Storage
) -> None:
    ld = loader(dsn, storage)
    ld.apply(facts_msg(storage, ACC_K, [fact_row(100, ACC_K)], []))

    # a restatement: the old row stops being the latest, a new latest arrives
    ld.apply(
        facts_msg(
            storage,
            ACC_Q,
            [fact_row(100, ACC_K, latest=False), fact_row(200, ACC_Q, orig=False, value="12")],
            [],
        )
    )
    flags = q(dsn, "SELECT fact_id, is_latest, is_original, value FROM facts_v1 ORDER BY 1")
    assert flags == [(100, False, True, Decimal("10")), (200, True, False, Decimal("12"))]

    # a second restatement removes the middle version
    ld.apply(
        facts_msg(
            storage,
            "0000000001-27-000001",
            [fact_row(300, "0000000001-27-000001", orig=False, value="13")],
            [200],
        )
    )
    assert [r[0] for r in q(dsn, "SELECT fact_id FROM facts_v1 ORDER BY 1")] == [100, 300]
    assert q(dsn, "SELECT derived_from FROM facts_v1 WHERE fact_id = 300") == [([1, 2],)]


def test_a_failing_delta_leaves_the_tables_the_log_and_the_minor_version_unchanged(
    dsn: str, storage: S3Storage
) -> None:
    ld = loader(dsn, storage)
    ld.apply(facts_msg(storage, ACC_K, [fact_row(100, ACC_K)], []))
    minor = q(dsn, "SELECT minor FROM corpus_state")[0][0]
    bad = fact_row(400, ACC_K)
    bad["value"] = None  # NOT NULL in facts_vN: the upsert fails AFTER the delete ran

    with pytest.raises(psycopg.Error):
        ld.apply(facts_msg(storage, ACC_Q, [bad], [100]))

    assert [r[0] for r in q(dsn, "SELECT fact_id FROM facts_v1")] == [100]
    assert q(dsn, "SELECT minor FROM corpus_state")[0][0] == minor
    assert q(dsn, "SELECT count(*) FROM ingest_log WHERE accession = %s", (ACC_Q,))[0][0] == 0


def test_searchable_at_is_set_once_by_the_last_expected_delta(dsn: str, storage: S3Storage) -> None:
    t1, t2, t3 = (datetime(2026, 12, 4, h, tzinfo=UTC) for h in (9, 10, 11))

    loader(dsn, storage, t1).apply(chunks_msg(storage, ACC_K, [chunk(ACC_K, 0)]))
    row = q(
        dsn,
        "SELECT status, searchable_at, applied_kinds FROM ingest_log WHERE accession = %s",
        (ACC_K,),
    )[0]
    assert row == ("merged", None, ["chunks"])

    loader(dsn, storage, t2).apply(facts_msg(storage, ACC_K, [fact_row(100, ACC_K)], []))
    row = q(
        dsn,
        "SELECT status, searchable_at, applied_kinds FROM ingest_log WHERE accession = %s",
        (ACC_K,),
    )[0]
    assert row == ("searchable", t2, ["chunks", "facts"])

    loader(dsn, storage, t3).apply(facts_msg(storage, ACC_K, [fact_row(100, ACC_K)], []))  # a rerun
    assert q(dsn, "SELECT searchable_at FROM ingest_log WHERE accession = %s", (ACC_K,))[0][0] == t2
    mirror = storage.get_model(log_key(ACC_K), IngestLogRecord)
    assert mirror is not None and mirror.searchable_at == t2 and mirror.status == "searchable"


def test_a_10q_is_searchable_after_its_facts_alone(dsn: str, storage: S3Storage) -> None:
    loader(dsn, storage).apply(facts_msg(storage, ACC_Q, [fact_row(500, ACC_Q)], [], form="10-Q"))

    row = q(dsn, "SELECT status, searchable_at FROM ingest_log WHERE accession = %s", (ACC_Q,))[0]
    assert row == ("searchable", T)


def test_every_applied_delta_bumps_the_minor_version_and_empties_the_answer_cache(
    dsn: str, storage: S3Storage
) -> None:
    q(dsn, "INSERT INTO api_cache VALUES ('k1', '{}'), ('k2', '{}')")
    ld = loader(dsn, storage)

    ld.apply(chunks_msg(storage, ACC_K, [chunk(ACC_K, 0)]))
    ld.apply(facts_msg(storage, ACC_K, [fact_row(100, ACC_K)], []))

    assert q(dsn, "SELECT live_version, minor FROM corpus_state") == [(1, 2)]
    assert q(dsn, "SELECT count(*) FROM api_cache")[0][0] == 0


def test_writes_go_to_the_live_version_even_after_a_swap(dsn: str, storage: S3Storage) -> None:
    q(dsn, "UPDATE corpus_state SET live_version = 2, previous_version = 1")

    loader(dsn, storage).apply(facts_msg(storage, ACC_K, [fact_row(100, ACC_K)], []))

    assert q(dsn, "SELECT count(*) FROM facts_v2")[0][0] == 1
    assert q(dsn, "SELECT count(*) FROM facts_v1")[0][0] == 0


def test_without_a_live_version_the_loader_refuses(dsn: str, storage: S3Storage) -> None:
    q(dsn, "DELETE FROM corpus_state")

    with pytest.raises(LoaderError):
        loader(dsn, storage).apply(facts_msg(storage, ACC_K, [fact_row(100, ACC_K)], []))


def test_a_message_whose_delta_files_are_missing_is_an_error_not_a_silent_skip(
    dsn: str, storage: S3Storage
) -> None:
    msg = facts_msg(storage, ACC_K, [fact_row(100, ACC_K)], [])
    for key in storage.list_keys("exports/"):
        storage.delete(key)

    with pytest.raises(LoaderError):
        loader(dsn, storage).apply(msg)


def test_an_empty_facts_delta_does_not_make_a_filing_searchable_until_a_rerun_brings_numbers(
    dsn: str, storage: S3Storage
) -> None:
    t1, t2 = datetime(2026, 12, 4, 9, tzinfo=UTC), datetime(2026, 12, 6, 9, tzinfo=UTC)
    empty = facts_msg(storage, ACC_Q, [], [], form="10-Q").model_copy(
        update={"facts_missing": True}
    )

    loader(dsn, storage, t1).apply(empty)
    row = q(
        dsn,
        "SELECT status, searchable_at, facts_missing FROM ingest_log WHERE accession = %s",
        (ACC_Q,),
    )[0]
    assert row == ("merged", None, True)

    loader(dsn, storage, t2).apply(
        facts_msg(storage, ACC_Q, [fact_row(500, ACC_Q)], [], form="10-Q")
    )
    row = q(
        dsn,
        "SELECT status, searchable_at, facts_missing FROM ingest_log WHERE accession = %s",
        (ACC_Q,),
    )[0]
    assert row == ("searchable", t2, False)  # the lag includes the wait for the numbers


def test_a_failing_s3_mirror_does_not_fail_the_applied_delta(
    dsn: str, storage: S3Storage, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*args: Any, **kwargs: Any) -> None:
        raise PermissionError("AccessDenied")

    monkeypatch.setattr("pipelines.ingest.ingest_log.update_record", boom)

    loader(dsn, storage).apply(facts_msg(storage, ACC_K, [fact_row(100, ACC_K)], []))

    assert q(dsn, "SELECT count(*) FROM facts_v1")[0][0] == 1
