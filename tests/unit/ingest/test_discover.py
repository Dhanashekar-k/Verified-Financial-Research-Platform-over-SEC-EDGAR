"""discover: the daily index -> manifest -> SQS, the 404 rules, catch-up and the guards."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import pytest

from pipelines.common.ingest_models import DayManifest, DoneMarker, done_key, manifest_key
from pipelines.fetch.sec_client import SecClient, SecRequestError
from pipelines.ingest.config import IngestConfig
from pipelines.ingest.discover import (
    ConcurrentExecutionError,
    run_discover,
    run_probe,
    target_days,
)
from pipelines.ingest.lake import Lake
from pipelines.ingest.master_index import fetch_index, parse_index
from pipelines.ingest.storage import S3Storage
from tests.support.ingest_fixtures import (
    Filing,
    idx_url,
    index_text,
    submissions_url,
    tenk_html,
)
from tests.unit.ingest.conftest import World

D = date(2026, 12, 3)  # a Thursday
NOW = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def f(cik: int, accession: str, form: str = "10-K", filed: date = D, **kw: Any) -> Filing:
    return Filing(cik, accession, form, filed, report=date(2026, 9, 30), **kw)


def tracked(storage: S3Storage, ciks: list[int]) -> None:
    body = "cik,ticker,name\n" + "".join(f"{c},T{c},Co {c}\n" for c in ciks)
    storage.put("reference/tracked_ciks.csv", body.encode())


def queue_depth(sqs: Any, url: str) -> int:
    return int(
        sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["ApproximateNumberOfMessages"])[
            "Attributes"
        ]["ApproximateNumberOfMessages"]
    )


def run(event: dict[str, Any], *, cfg: IngestConfig, storage: S3Storage, sqs: Any, sec: SecClient,
        lake: Lake | None = None, **kw: Any) -> dict[str, Any]:  # fmt: skip
    return run_discover(
        event, cfg=cfg, storage=storage, sqs=sqs, client=sec, lake=lake, now=NOW, **kw
    )


def test_parse_index_skips_the_header_and_reads_the_accession_from_the_filename() -> None:
    text = index_text([(320193, "Apple Inc.", "10-K", D, "0000320193-26-000106")]).decode()

    (row,) = parse_index(text)

    assert (row.cik, row.form, row.filed, row.accession) == (
        320193, "10-K", D, "0000320193-26-000106",
    )  # fmt: skip


def test_a_404_index_is_none_not_an_error(world: World, sec: SecClient) -> None:
    world.no_index(D)

    assert fetch_index(sec, D) is None


def test_an_s3_access_denied_index_is_absent_like_a_404(world: World, sec: SecClient) -> None:
    """SEC answers 403 + an S3 AccessDenied XML for a day with no index (the probe Lambda saw this
    on a Saturday and a Sunday and it was misread as SEC blocking AWS)."""
    world.no_index_s3(D)

    assert fetch_index(sec, D) is None


def test_a_real_403_block_is_still_an_error(world: World, sec: SecClient) -> None:
    world.blocked(D)

    with pytest.raises(SecRequestError) as err:
        fetch_index(sec, D)
    assert err.value.status_code == 403


def test_a_weekend_s3_403_closes_the_day_with_no_filings(
    cfg: IngestConfig, storage: S3Storage, sqs: Any, sec: SecClient, world: World
) -> None:
    sunday = date(2026, 12, 6)
    world.no_index_s3(sunday)
    tracked(storage, [1])

    out = run({"date": "2026-12-06"}, cfg=cfg, storage=storage, sqs=sqs, sec=sec)

    marker = storage.get_model(done_key(sunday), DoneMarker)
    assert marker is not None and marker.index_status == "absent"
    assert out["days"] == []


def test_the_manifest_holds_only_tracked_ciks_and_the_four_forms(
    world: World, cfg: IngestConfig, storage: S3Storage, sqs: Any, sec: SecClient, lake: Lake
) -> None:
    keep = f(1, "0000000001-26-000001")
    ten_q = f(2, "0000000002-26-000001", "10-Q")
    other_form = f(1, "0000000001-26-000002", "8-K")
    untracked = f(3, "0000000003-26-000001")
    world.add_day(D, [keep, ten_q, other_form, untracked], {
        a.accession: tenk_html() for a in (keep, ten_q, other_form, untracked)
    })  # fmt: skip
    tracked(storage, [1, 2])

    out = run({"date": "2026-12-03"}, cfg=cfg, storage=storage, sqs=sqs, sec=sec, lake=lake)

    manifest = storage.get_model(manifest_key(D), DayManifest)
    assert manifest is not None
    assert [e.accession for e in manifest.filings] == [keep.accession, ten_q.accession]
    assert manifest.filings[0].primary_doc_url == keep.url
    assert manifest.filings[0].accepted_at == datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
    assert manifest.filings[0].fye_mmdd == "1231"
    assert queue_depth(sqs, cfg.filings_queue_url) == 2
    assert out["days"] == [{"day": "2026-12-03", "n_filings": 2, "n_skipped": 0, "index": "ok",
                            "done": False}]  # fmt: skip


def test_a_weekend_404_closes_the_day_with_no_filings(
    cfg: IngestConfig, storage: S3Storage, sqs: Any, sec: SecClient, world: World
) -> None:
    saturday = date(2026, 12, 5)
    world.no_index(saturday)
    tracked(storage, [1])

    run({"date": "2026-12-05"}, cfg=cfg, storage=storage, sqs=sqs, sec=sec)

    marker = storage.get_model(done_key(saturday), DoneMarker)
    assert marker is not None and marker.n_filings == 0 and marker.index_status == "absent"


def test_a_weekday_404_inside_the_publication_window_stays_open(
    cfg: IngestConfig, storage: S3Storage, sqs: Any, sec: SecClient, world: World
) -> None:
    yesterday = date(2026, 12, 4)  # a Friday, one day before NOW's date... not published yet
    world.no_index(yesterday)
    tracked(storage, [1])

    run({"date": "2026-12-04"}, cfg=cfg, storage=storage, sqs=sqs, sec=sec)

    assert not storage.exists(done_key(yesterday))


def test_an_old_weekday_404_is_a_holiday_and_closes(
    cfg: IngestConfig, storage: S3Storage, sqs: Any, sec: SecClient, world: World
) -> None:
    holiday = date(2026, 11, 26)  # Thanksgiving, a Thursday, more than 3 days before NOW
    world.no_index(holiday)
    tracked(storage, [1])

    run({"date": "2026-11-26"}, cfg=cfg, storage=storage, sqs=sqs, sec=sec)

    assert storage.exists(done_key(holiday))


def test_a_filing_missing_from_submissions_is_reported_and_keeps_the_day_open(
    world: World, cfg: IngestConfig, storage: S3Storage, sqs: Any, sec: SecClient, lake: Lake
) -> None:
    ghost = f(1, "0000000001-26-000009")
    world.router.get(idx_url(D)).respond(200, content=index_text([ghost.row]))
    world.router.get(submissions_url(1)).respond(
        200, json={"fiscalYearEnd": "1231", "filings": {"recent": {}}}
    )
    tracked(storage, [1])

    out = run({"date": "2026-12-03"}, cfg=cfg, storage=storage, sqs=sqs, sec=sec, lake=lake)

    manifest = storage.get_model(manifest_key(D), DayManifest)
    assert manifest is not None and manifest.filings == []
    assert [s.reason for s in manifest.skipped] == ["not_in_submissions_recent"]
    assert queue_depth(sqs, cfg.filings_queue_url) == 0
    assert out["days"] == []  # nothing to wait for
    marker = storage.get_model(done_key(D), DoneMarker)
    assert marker is not None and marker.complete is False  # look again tomorrow


def test_the_schedule_looks_back_and_skips_days_that_are_done(
    cfg: IngestConfig, storage: S3Storage
) -> None:
    storage.put_model(
        done_key(date(2026, 12, 2)),
        DoneMarker(day=date(2026, 12, 2), completed_at=NOW, n_filings=0),
    )

    days = target_days({"scheduled_time": "2026-12-04T13:00:00Z"}, 3, storage)

    # target = Dec 3; window Nov 30..Dec 3; Dec 2 is done
    assert days == [date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 3)]


def test_a_named_day_is_forced_even_when_done(cfg: IngestConfig, storage: S3Storage) -> None:
    storage.put_model(
        done_key(D), DoneMarker(day=D, completed_at=NOW, n_filings=0),
    )  # fmt: skip

    assert target_days({"date": "2026-12-03"}, 3, storage) == [D]


def test_first_seen_is_recorded_once(world: World, storage: S3Storage, sec: SecClient) -> None:
    world.router.get(idx_url(D)).respond(200, content=index_text([]))

    first = run_probe(D, storage=storage, client=sec, now=NOW)
    second = run_probe(D, storage=storage, client=sec, now=datetime(2026, 12, 4, 20, tzinfo=UTC))

    assert first == {"day": "2026-12-03", "seen": True, "new": True}
    assert second["new"] is False
    assert b"2026-12-04T13:00:00" in storage.get("ingest/first_seen/2026-12-03.json")


def test_probe_before_the_index_exists_records_nothing(
    world: World, storage: S3Storage, sec: SecClient
) -> None:
    world.no_index(D)

    assert run_probe(D, storage=storage, client=sec, now=NOW)["seen"] is False
    assert not storage.exists("ingest/first_seen/2026-12-03.json")


def test_first_seen_says_whether_the_probe_saw_the_index_appear(
    world: World, storage: S3Storage, sec: SecClient
) -> None:
    import json

    world.no_index(D)
    run_probe(D, storage=storage, client=sec, now=NOW)  # a 404 first
    world.router.get(idx_url(D)).respond(200, content=index_text([]))
    run_probe(D, storage=storage, client=sec, now=datetime(2026, 12, 4, 14, tzinfo=UTC))
    seen = json.loads(storage.get("ingest/first_seen/2026-12-03.json"))
    assert seen["source"] == "probe" and seen["earlier_404_seen"] is True

    # a day that was already there when the probe first looked is only an upper bound
    other = date(2026, 12, 2)
    world.router.get(idx_url(other)).respond(200, content=index_text([]))
    run_probe(other, storage=storage, client=sec, now=NOW)
    assert json.loads(storage.get("ingest/first_seen/2026-12-02.json"))["earlier_404_seen"] is False


def test_discover_does_not_write_first_seen(
    cfg: IngestConfig, storage: S3Storage, sqs: Any, sec: SecClient, world: World
) -> None:
    tracked(storage, [1])
    world.router.get(idx_url(D)).respond(200, content=index_text([]))

    run({"date": "2026-12-03"}, cfg=cfg, storage=storage, sqs=sqs, sec=sec)

    assert not storage.exists("ingest/first_seen/2026-12-03.json")


def test_two_running_executions_refuse_to_start(
    cfg: IngestConfig, storage: S3Storage, sqs: Any, sec: SecClient
) -> None:
    tracked(storage, [1])

    with pytest.raises(ConcurrentExecutionError):
        run({"date": "2026-12-03"}, cfg=cfg, storage=storage, sqs=sqs, sec=sec,
            running_executions=lambda: 2)  # fmt: skip
