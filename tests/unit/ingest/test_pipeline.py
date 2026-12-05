"""The whole day, end to end against moto and a SQLite Iceberg catalog: idempotency, catch-up and
the poison filing. Each test builds its own world (bucket, queues, lake) so final states compare."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import boto3
from pyiceberg.catalog.sql import SqlCatalog

from pipelines.common.ingest_models import DeltaMessage, DoneMarker, done_key, staging_prefix
from pipelines.fetch.sec_client import SecClient
from pipelines.ingest.companyfacts import run_companyfacts
from pipelines.ingest.config import IngestConfig
from pipelines.ingest.discover import run_discover
from pipelines.ingest.drain import check_drain
from pipelines.ingest.lake import Lake, create_curated_tables
from pipelines.ingest.merge import run_merge
from pipelines.ingest.staging import FAILED
from pipelines.ingest.storage import S3Storage
from tests.support.ingest_fixtures import Filing, fact, tenk_html, tenq_html
from tests.unit.ingest.conftest import REGION, World, run_worker

Embed = Callable[[list[str]], Any]
NOW = datetime(2026, 12, 10, 13, 0, tzinfo=UTC)
LATER = NOW + timedelta(hours=1)  # past the drain's settle time
DAYS = [date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)]

TENK = Filing(1, "0000000001-26-000001", "10-K", DAYS[0], date(2025, 12, 31))
TENQ = Filing(2, "0000000002-26-000001", "10-Q", DAYS[1], date(2026, 9, 30))
GOOD3 = Filing(3, "0000000003-26-000001", "10-K", DAYS[2], date(2025, 12, 31))
POISON = Filing(4, "0000000004-26-000001", "10-K", DAYS[2], date(2025, 12, 31))


@dataclass
class Env:
    cfg: IngestConfig
    storage: S3Storage
    sqs: Any
    lake: Lake
    sec: SecClient


def make_env(name: str, tmp_path: Path, sec: SecClient) -> Env:
    s3 = boto3.client("s3", region_name=REGION)
    bucket = f"lake-{name}"
    s3.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": REGION})
    storage = S3Storage(bucket, client=s3)
    storage.put("reference/tracked_ciks.csv", b"cik,ticker,name\n1,A,A\n2,B,B\n3,C,C\n4,D,D\n")
    sqs = boto3.client("sqs", region_name=REGION)
    dlq = sqs.create_queue(QueueName=f"{name}-dlq")["QueueUrl"]
    arn = sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"][
        "QueueArn"
    ]
    filings = sqs.create_queue(
        QueueName=f"{name}-filings",
        Attributes={
            "VisibilityTimeout": "0",
            "RedrivePolicy": f'{{"deadLetterTargetArn": "{arn}", "maxReceiveCount": "3"}}',
        },
    )["QueueUrl"]
    loads = sqs.create_queue(QueueName=f"{name}-loads")["QueueUrl"]
    cfg = IngestConfig(
        lake_bucket=bucket,
        filings_queue_url=filings,
        filings_dlq_url=dlq,
        serving_loads_queue_url=loads,
        catalog="sql",
        sec_rate=8.0,
    )
    catalog = SqlCatalog(
        name, uri=f"sqlite:///{tmp_path / (name + '.db')}", warehouse=f"file://{tmp_path / name}"
    )
    create_curated_tables(catalog, "curated")
    return Env(cfg, storage, sqs, Lake(catalog, "curated"), sec)


def build_world(world: World) -> None:
    docs = {TENK.accession: tenk_html("Alpha"), TENQ.accession: tenq_html()}
    world.add_day(DAYS[0], [TENK], docs)
    world.add_day(DAYS[1], [TENQ], docs)
    world.add_day(
        DAYS[2], [GOOD3, POISON], {GOOD3.accession: tenk_html("Gamma"), POISON.accession: b"x"}
    )
    world.router.get(POISON.url).respond(500)  # the poison filing can never be downloaded
    # cik 1: a Q3 10-Q earlier in the year (9M) and the 10-K (FY) -> a derived Q4
    world.companyfacts(1, [
        fact("Revenues", "2025-09-30", 700, "0000000001-25-000050", 2025, "Q3", "10-Q", "2025-11-01", "2025-01-01"),
        fact("Revenues", "2025-12-31", 1000, TENK.accession, 2025, "FY", "10-K", "2026-12-01", "2025-01-01"),
        fact("Assets", "2025-12-31", 5000, TENK.accession, 2025, "FY", "10-K", "2026-12-01"),
        fact("Assets", "2025-12-31", 5000, "0000000001-26-000099", 2026, "Q1", "10-Q", "2026-12-01"),
    ])  # fmt: skip
    world.companyfacts(2, [
        fact("Revenues", "2026-09-30", 400, TENQ.accession, 2026, "Q3", "10-Q", "2026-12-02", "2026-07-01"),
    ])  # fmt: skip
    world.router.get(url__regex=r".*daily-index.*").respond(404)  # every other day: no index
    world.router.get(url__regex=r".*companyfacts/CIK0*4\.json").respond(404)  # no XBRL yet
    world.companyfacts(3, [
        fact("Revenues", "2025-12-31", 90, GOOD3.accession, 2025, "FY", "10-K", "2026-12-03", "2025-01-01"),
    ])  # fmt: skip


def process(env: Env, event: dict[str, Any], embed: Embed) -> list[dict[str, Any]]:
    out = run_discover(
        event, cfg=env.cfg, storage=env.storage, sqs=env.sqs, client=env.sec, lake=env.lake, now=NOW
    )
    for item in out["days"]:
        day = date.fromisoformat(item["day"])
        run_worker(env.sqs, env.cfg, env.storage, env.sec, embed)
        status = check_drain(
            day, storage=env.storage, sqs=env.sqs, queue_url=env.cfg.filings_queue_url,
            dlq_url=env.cfg.filings_dlq_url, now=LATER,
        )  # fmt: skip
        assert status["drained"], status
        run_merge(day, storage=env.storage, lake=env.lake, sqs=env.sqs,
                  serving_loads_url=env.cfg.serving_loads_queue_url, now=NOW)  # fmt: skip
        run_companyfacts(day, storage=env.storage, lake=env.lake, client=env.sec, sqs=env.sqs,
                         serving_loads_url=env.cfg.serving_loads_queue_url, now=NOW)  # fmt: skip
    return out["all"]


def snapshot(env: Env) -> dict[str, Any]:
    """The lake's final state without clocks: row counts and sorted key sets per table."""
    out: dict[str, Any] = {}
    for name, key in (
        ("filings", "accession"),
        ("chunks", "chunk_id"),
        ("chunk_embeddings", "chunk_id"),
        ("facts", "fact_id"),
    ):
        rows = env.lake.table(name).scan().to_arrow().to_pylist()
        keys = sorted(r[key] for r in rows)
        out[name] = {"n": len(rows), "keys": keys}
        if name == "facts":
            out["fact_flags"] = sorted(
                (r["fact_id"], r["is_latest"], r["is_original"], r["n_versions"]) for r in rows
            )
    return out


def loads(env: Env) -> list[DeltaMessage]:
    got = []
    while True:
        resp = env.sqs.receive_message(
            QueueUrl=env.cfg.serving_loads_queue_url, MaxNumberOfMessages=10, VisibilityTimeout=60
        )
        if not resp.get("Messages"):
            return got
        got += [DeltaMessage.model_validate_json(m["Body"]) for m in resp["Messages"]]


# -- idempotency ---------------------------------------------------------------------------------


def test_processing_day_d_twice_changes_nothing(
    world: World, sec: SecClient, tmp_path: Path, embed: Embed
) -> None:
    build_world(world)
    env = make_env("idem", tmp_path, sec)
    for day in DAYS:
        process(env, {"date": day.isoformat()}, embed)
    first = snapshot(env)

    for day in DAYS:  # the same days again, forced
        process(env, {"date": day.isoformat()}, embed)
    second = snapshot(env)

    assert second == first
    chunk_ids = first["chunks"]["keys"]
    assert len(chunk_ids) == len(set(chunk_ids)) > 0
    assert first["chunk_embeddings"]["keys"] == sorted(
        c for c in chunk_ids if c.startswith(("0000000001-", "0000000003-"))
    )  # only 10-Ks are embedded (ADR-037); the 10-Q's chunks are in the lake without vectors
    assert first["filings"]["n"] == 3  # the poison filing never reached the lake


def test_a_reparsed_filing_replaces_its_chunks_instead_of_adding(
    world: World, sec: SecClient, tmp_path: Path, embed: Embed
) -> None:
    build_world(world)
    world.router.get(TENK.url).respond(200, content=tenk_html("Alpha", n=40))
    env = make_env("reparse", tmp_path, sec)
    process(env, {"date": DAYS[0].isoformat()}, embed)
    before = snapshot(env)
    # the filing is amended in place: fewer paragraphs, so fewer chunks
    world.router.get(TENK.url).respond(200, content=tenk_html("Alpha", n=2))
    for key in env.storage.list_keys(staging_prefix(DAYS[0], TENK.accession)):
        env.storage.delete(key)
    env.storage.delete(f"raw/filings/1/{TENK.accession}.htm.gz")

    process(env, {"date": DAYS[0].isoformat()}, embed)

    after = snapshot(env)
    assert 0 < after["chunks"]["n"] < before["chunks"]["n"]
    assert after["chunk_embeddings"]["keys"] == after["chunks"]["keys"]
    assert after["filings"]["n"] == 1


# -- catch-up --------------------------------------------------------------------------------------


def test_catching_up_over_d_minus_3_to_d_equals_running_each_day_once(
    world: World, sec: SecClient, tmp_path: Path, embed: Embed
) -> None:
    build_world(world)
    each = make_env("each", tmp_path, sec)
    for day in DAYS:
        process(each, {"date": day.isoformat()}, embed)

    catchup = make_env("catchup", tmp_path, sec)
    out = process(
        catchup, {"scheduled_time": "2026-12-04T13:00:00Z"}, embed
    )  # D = Dec 3, 3 days back

    # Nov 30 (a Monday with no index, more than 3 days old) is closed as a holiday on the way
    assert [r["day"] for r in out] == ["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"]
    assert snapshot(catchup) == snapshot(each)


def test_a_missed_day_is_backfilled_by_the_next_scheduled_run(
    world: World, sec: SecClient, tmp_path: Path, embed: Embed
) -> None:
    build_world(world)
    each = make_env("ref", tmp_path, sec)
    for day in DAYS:
        process(each, {"date": day.isoformat()}, embed)

    env = make_env("missed", tmp_path, sec)
    process(env, {"scheduled_time": "2026-12-02T13:00:00Z"}, embed)  # Dec 1 runs
    # Dec 2 and Dec 3 never ran (the scheduler was down); the Dec 4 run looks back
    assert not env.storage.exists(done_key(DAYS[1]))
    out = process(env, {"scheduled_time": "2026-12-04T13:00:00Z"}, embed)

    assert [r["day"] for r in out] == ["2026-12-02", "2026-12-03"]  # Nov 30 and Dec 1 are done
    assert snapshot(env) == snapshot(each)


# -- the poison filing -----------------------------------------------------------------------------


def test_a_poison_filing_goes_to_the_dlq_and_the_day_still_completes(
    world: World, sec: SecClient, tmp_path: Path, embed: Embed
) -> None:
    build_world(world)
    env = make_env("poison", tmp_path, sec)

    process(env, {"date": DAYS[2].isoformat()}, embed)

    marker = env.storage.get_model(done_key(DAYS[2]), DoneMarker)
    assert marker is not None and (marker.n_filings, marker.n_failed) == (2, 1)
    assert env.storage.exists(f"{staging_prefix(DAYS[2], POISON.accession)}{FAILED}")
    dlq = env.sqs.get_queue_attributes(
        QueueUrl=env.cfg.filings_dlq_url, AttributeNames=["ApproximateNumberOfMessages"]
    )["Attributes"]["ApproximateNumberOfMessages"]
    assert dlq == "1"
    assert {r["accession"] for r in env.lake.table("filings").scan().to_arrow().to_pylist()} == {
        GOOD3.accession
    }
    kinds = sorted((m.accession, m.kind) for m in loads(env))
    assert (GOOD3.accession, "chunks") in kinds and (GOOD3.accession, "facts") in kinds
    facts_msgs = [m for m in kinds if m[0] == POISON.accession]
    assert facts_msgs == [(POISON.accession, "facts")]  # its facts step still ran (and found none)


def test_the_drain_counts_a_dlq_message_even_when_the_worker_died_before_its_marker(
    world: World, sec: SecClient, tmp_path: Path, embed: Embed
) -> None:
    build_world(world)
    env = make_env("died", tmp_path, sec)
    run_discover({"date": DAYS[2].isoformat()}, cfg=env.cfg, storage=env.storage, sqs=env.sqs,
                 client=env.sec, lake=env.lake, now=NOW)  # fmt: skip
    run_worker(env.sqs, env.cfg, env.storage, env.sec, embed)
    env.storage.delete(f"{staging_prefix(DAYS[2], POISON.accession)}{FAILED}")  # a crash, no marker

    status = check_drain(
        DAYS[2], storage=env.storage, sqs=env.sqs, queue_url=env.cfg.filings_queue_url,
        dlq_url=env.cfg.filings_dlq_url, now=LATER,
    )  # fmt: skip

    assert status["drained"] and status["staged"] == 1 and status["failed"] == 1


def test_the_drain_waits_while_a_message_is_still_queued(
    world: World, sec: SecClient, tmp_path: Path
) -> None:
    build_world(world)
    env = make_env("waiting", tmp_path, sec)
    run_discover({"date": DAYS[0].isoformat()}, cfg=env.cfg, storage=env.storage, sqs=env.sqs,
                 client=env.sec, lake=env.lake, now=NOW)  # fmt: skip

    status = check_drain(
        DAYS[0], storage=env.storage, sqs=env.sqs, queue_url=env.cfg.filings_queue_url,
        dlq_url=env.cfg.filings_dlq_url, now=LATER,
    )  # fmt: skip

    assert not status["drained"] and not status["queue_empty"]


# -- facts -----------------------------------------------------------------------------------------


def test_the_facts_include_a_derived_q4_and_a_delta_is_sent_per_accession(
    world: World, sec: SecClient, tmp_path: Path, embed: Embed
) -> None:
    build_world(world)
    env = make_env("facts", tmp_path, sec)
    process(env, {"date": DAYS[0].isoformat()}, embed)

    rows = env.lake.table("facts").scan().to_arrow().to_pylist()
    q4 = [r for r in rows if r["fiscal_period"] == "Q4" and r["tag"] == "Revenues"]
    assert len(q4) == 1 and str(q4[0]["value"]) == "300.0000"
    assert q4[0]["dq_flags"] == ["q4_derived"] and len(q4[0]["derived_from"]) == 2
    assert q4[0]["accession"] == TENK.accession
    messages = loads(env)
    by_kind = {m.kind: m for m in messages}
    assert set(by_kind) == {"chunks", "facts"}
    assert by_kind["facts"].expected_kinds == ["chunks", "facts"]
    assert by_kind["chunks"].n_upserts > 0 and by_kind["facts"].n_upserts == 3  # FY rev, Q4, assets


def test_a_rerun_clears_the_old_failure_so_it_does_not_count_as_the_answer(
    world: World, sec: SecClient, tmp_path: Path, embed: Embed
) -> None:
    build_world(world)
    env = make_env("rerun", tmp_path, sec)
    process(env, {"date": DAYS[2].isoformat()}, embed)
    assert env.storage.exists(f"{staging_prefix(DAYS[2], POISON.accession)}{FAILED}")
    world.router.get(POISON.url).respond(200, content=tenk_html("Delta"))  # the cause is fixed
    world.companyfacts(4, [
        fact("Revenues", "2025-12-31", 70, POISON.accession, 2025, "FY", "10-K", "2026-12-03", "2025-01-01"),
    ])  # fmt: skip

    out = run_discover({"date": DAYS[2].isoformat()}, cfg=env.cfg, storage=env.storage,
                       sqs=env.sqs, client=env.sec, lake=env.lake, now=NOW)  # fmt: skip

    assert not env.storage.exists(f"{staging_prefix(DAYS[2], POISON.accession)}{FAILED}")
    # the manifest is minutes old: the drain does not trust the queue counts yet
    young = check_drain(DAYS[2], storage=env.storage, sqs=env.sqs, queue_url=env.cfg.filings_queue_url,
                        dlq_url=env.cfg.filings_dlq_url, now=NOW + timedelta(seconds=30))  # fmt: skip
    assert out["days"] and not young["drained"]
