"""process_filing: raw -> parse -> embed -> staging, idempotent, with the poison-message path."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

import pytest

from pipelines.common.ingest_models import (
    FailureMarker,
    FilingMessage,
    ManifestEntry,
    raw_key,
    staging_prefix,
)
from pipelines.fetch.sec_client import SecClient, SecRequestError
from pipelines.ingest.config import IngestConfig
from pipelines.ingest.ingest_log import read_record
from pipelines.ingest.process_filing import FilingProcessingError, handle_record, process_filing
from pipelines.ingest.staging import FAILED, read_meta, read_part
from pipelines.ingest.storage import S3Storage
from tests.support.ingest_fixtures import Filing, tenk_html, tenq_html
from tests.unit.ingest.conftest import World

D = date(2026, 12, 3)
Embed = Callable[[list[str]], Any]


def message(filing: Filing, **kw: Any) -> FilingMessage:
    entry = ManifestEntry(
        accession=filing.accession,
        cik=filing.cik,
        form=filing.form,
        filed=filing.filed,
        period_of_report=filing.report,
        primary_doc_url=filing.url,
        fye_mmdd="1231",
        label_offset=0,
        **kw,
    )
    return FilingMessage(day=D, entry=entry)


def test_a_10k_is_parsed_embedded_and_staged_with_real_vectors(
    world: World, storage: S3Storage, sec: SecClient, embed: Embed
) -> None:
    filing = Filing(1, "0000000001-26-000001", "10-K", D, date(2026, 9, 30))
    world.add_day(D, [filing], {filing.accession: tenk_html()})

    meta = process_filing(message(filing), storage=storage, client=sec, embed=embed)

    chunks = read_part(storage, D, filing.accession, "chunks")
    vectors = read_part(storage, D, filing.accession, "embeddings")
    assert meta.parse_status == "ok" and meta.n_chunks == len(chunks) > 0
    assert meta.n_embedded == len(vectors) == len(chunks)
    assert {v["chunk_id"] for v in vectors} == {c["chunk_id"] for c in chunks}
    assert all(len(v["embedding"]) == 384 and v["dim"] == 384 for v in vectors)
    assert storage.exists(raw_key(1, filing.accession))
    record = read_record(storage, filing.accession)
    assert record is None or record.processed_at is not None
    (row,) = read_part(storage, D, filing.accession, "filing")
    assert (row["fiscal_year"], row["fiscal_period"]) == (2026, "FY")


def test_a_second_delivery_does_nothing_not_even_a_request(
    world: World, storage: S3Storage, sec: SecClient, embed: Embed
) -> None:
    filing = Filing(1, "0000000001-26-000001", "10-K", D, date(2026, 9, 30))
    world.add_day(D, [filing], {filing.accession: tenk_html()})
    first = process_filing(message(filing), storage=storage, client=sec, embed=embed)
    calls = world.router.calls.call_count

    second = process_filing(message(filing), storage=storage, client=sec, embed=embed)

    assert second == first
    assert world.router.calls.call_count == calls


def test_a_retry_after_a_crash_reuses_the_raw_object_and_finishes(
    world: World, storage: S3Storage, sec: SecClient, embed: Embed
) -> None:
    """The raw object landed but the staging marker did not: no second download."""
    filing = Filing(1, "0000000001-26-000001", "10-K", D, date(2026, 9, 30))
    world.add_day(D, [filing], {filing.accession: tenk_html()})
    process_filing(message(filing), storage=storage, client=sec, embed=embed)
    storage.delete(f"{staging_prefix(D, filing.accession)}_META.json")
    calls = world.router.calls.call_count

    process_filing(message(filing), storage=storage, client=sec, embed=embed)

    assert world.router.calls.call_count == calls
    assert read_meta(storage, D, filing.accession) is not None


def test_a_10q_is_parsed_but_not_embedded(world: World, storage: S3Storage, sec: SecClient) -> None:
    filing = Filing(2, "0000000002-26-000001", "10-Q", D, date(2026, 9, 30))
    world.add_day(D, [filing], {filing.accession: tenq_html()})

    meta = process_filing(message(filing), storage=storage, client=sec, embed=None)

    assert meta.n_chunks > 0 and meta.n_embedded == 0
    assert read_part(storage, D, filing.accession, "embeddings") == []


def test_fiscal_labels_use_the_manifests_label_offset(
    world: World, storage: S3Storage, sec: SecClient, embed: Embed
) -> None:
    filing = Filing(1, "0000000001-26-000001", "10-K", D, date(2026, 9, 30))
    world.add_day(D, [filing], {filing.accession: tenk_html()})
    msg = message(filing)
    msg = FilingMessage(day=D, entry=msg.entry.model_copy(update={"label_offset": 1}))

    process_filing(msg, storage=storage, client=sec, embed=embed)

    (row,) = read_part(storage, D, filing.accession, "filing")
    assert row["fiscal_year"] == 2027


def test_a_document_the_parser_cannot_read_is_an_error_and_a_marker_comes_on_the_last_attempt(
    world: World,
    cfg: IngestConfig,
    storage: S3Storage,
    sec: SecClient,
    embed: Embed,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    filing = Filing(3, "0000000003-26-000001", "10-K", D, date(2026, 9, 30))
    world.add_day(D, [filing], {filing.accession: tenk_html()})

    def explode(data: bytes) -> list[Any]:
        raise ValueError("unreadable markup")

    # the parser's own handler turns this into parse_status='error', as for a real corrupt document
    monkeypatch.setattr("pipelines.parsing.document.html_to_blocks", explode)
    record = {"body": message(filing).model_dump_json(), "attributes": {}}

    def attempt(n: int) -> None:
        handle_record(
            {**record, "attributes": {"ApproximateReceiveCount": str(n)}},
            cfg=cfg, storage=storage, client=sec, embed=embed,
        )  # fmt: skip

    for n in (1, 2):
        with pytest.raises(FilingProcessingError):
            attempt(n)
        assert not storage.exists(f"{staging_prefix(D, filing.accession)}{FAILED}")
    with pytest.raises(FilingProcessingError):
        attempt(3)

    marker = storage.get_model(f"{staging_prefix(D, filing.accession)}{FAILED}", FailureMarker)
    assert marker is not None and marker.attempts == 3
    log = read_record(storage, filing.accession)
    assert log is not None and log.status == "failed" and log.error
    assert read_meta(storage, D, filing.accession) is None


def test_a_failed_download_is_retried_by_the_queue_not_swallowed(
    world: World, storage: S3Storage, sec: SecClient, embed: Embed
) -> None:
    filing = Filing(3, "0000000003-26-000002", "10-K", D, date(2026, 9, 30))
    world.router.get(filing.url).respond(503)

    with pytest.raises(SecRequestError):
        process_filing(message(filing), storage=storage, client=sec, embed=embed)

    assert read_meta(storage, D, filing.accession) is None


def test_a_success_after_a_failure_clears_the_marker(
    world: World, cfg: IngestConfig, storage: S3Storage, sec: SecClient, embed: Embed
) -> None:
    filing = Filing(1, "0000000001-26-000001", "10-K", D, date(2026, 9, 30))
    world.add_day(D, [filing], {filing.accession: tenk_html()})
    from pipelines.common.ingest_models import utcnow
    from pipelines.ingest.staging import write_failure

    write_failure(
        storage,
        FailureMarker(accession=filing.accession, day=D, attempts=3, error="x", failed_at=utcnow()),
    )

    process_filing(message(filing), storage=storage, client=sec, embed=embed)

    assert not storage.exists(f"{staging_prefix(D, filing.accession)}{FAILED}")
