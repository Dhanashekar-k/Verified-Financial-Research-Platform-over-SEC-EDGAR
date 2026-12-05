"""The T10 report (no data means NOT MEASURED), the Iceberg schemas against Spark's, the hash."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from pipelines.common.ingest_models import IngestLogRecord, log_key
from pipelines.ingest import lake
from pipelines.ingest.freshness import compute, main, nearest_rank
from pipelines.ingest.spark_hash import xxh64
from pipelines.ingest.storage import LocalStorage
from pipelines.spark import curated_schemas as spark_schemas

T0 = datetime(2026, 12, 7, 14, 0, tzinfo=UTC)


def rec(
    n: int, lag_h: float | None, *, status: str = "searchable", day: int = 7
) -> IngestLogRecord:
    accepted = datetime(2026, 12, day, 14, 0, tzinfo=UTC)
    return IngestLogRecord(
        accession=f"0000000001-26-{n:06d}",
        cik=1,
        form="10-K",
        filed=date(2026, 12, day),
        day=date(2026, 12, day),
        accepted_at=accepted,
        searchable_at=accepted + timedelta(hours=lag_h) if lag_h is not None else None,
        status=status,  # type: ignore[arg-type]
    )


def test_no_data_is_not_measured_and_carries_no_numbers() -> None:
    report = compute([])

    assert report["status"] == "NOT MEASURED"
    assert not any(k in report for k in ("overall", "by_day", "p50_hours"))


def test_accessions_that_never_became_searchable_are_counted_not_timed() -> None:
    report = compute([rec(1, None), rec(2, None, status="failed")])

    assert report["status"] == "NOT MEASURED"
    assert (report["n_pending"], report["n_failed"], report["n_searchable"]) == (1, 1, 0)


def test_percentiles_are_nearest_rank_by_day_of_acceptance() -> None:
    records = [rec(i, h) for i, h in enumerate([1, 2, 3, 4, 10], start=1)]
    records.append(rec(9, 30, day=8))  # a second day, over 24 hours

    report = compute(records)

    assert report["by_day"]["2026-12-07"] == {
        "n": 5,
        "p50_hours": 3,
        "p95_hours": 10,
        "max_hours": 10,
    }
    assert report["by_day"]["2026-12-08"]["max_hours"] == 30
    assert report["overall"]["n"] == 6 and report["overall"]["max_hours"] == 30
    assert [o["lag_hours"] for o in report["over_24h"]] == [30]


def test_nearest_rank_definition() -> None:
    assert nearest_rank([1.0, 2.0, 3.0, 4.0], 50) == 2.0
    assert nearest_rank([1.0, 2.0, 3.0, 4.0], 95) == 4.0
    assert nearest_rank([7.0], 50) == 7.0


def test_the_command_reads_a_directory_and_writes_the_dated_file(tmp_path: Path) -> None:
    source = LocalStorage(tmp_path / "lake")
    for r in (rec(1, 2.0), rec(2, 4.0)):
        source.put_model(log_key(r.accession), r)
    out_dir = tmp_path / "out"

    assert main(["--source", str(tmp_path / "lake"), "--out-dir", str(out_dir)]) == 0

    (written,) = out_dir.glob("*_freshness.json")
    data = json.loads(written.read_text())
    assert data["status"] == "MEASURED" and data["overall"]["n"] == 2


def test_the_command_on_an_empty_source_writes_not_measured(tmp_path: Path) -> None:
    main(["--source", str(tmp_path / "nothing"), "--out-dir", str(tmp_path / "out")])

    (written,) = (tmp_path / "out").glob("*_freshness.json")
    assert json.loads(written.read_text())["status"] == "NOT MEASURED"


@pytest.mark.parametrize(
    ("iceberg", "spark"),
    [
        (lake.FILINGS, spark_schemas.FILINGS),
        (lake.CHUNKS, spark_schemas.CHUNKS),
        (lake.CHUNK_EMBEDDINGS, spark_schemas.CHUNK_EMBEDDINGS),
        (lake.FACTS, spark_schemas.FACTS),
    ],
)
def test_the_iceberg_schemas_have_sparks_column_names_in_order(iceberg, spark) -> None:  # type: ignore[no-untyped-def]
    assert [f.name for f in iceberg.fields] == [f.name for f in spark.fields]


def test_xxh64_matches_the_published_vectors() -> None:
    assert xxh64(b"", 0) == 0xEF46DB3751D8E999
    assert xxh64(b"a", 0) == 0xD24EC4F1A98C6E5B
    assert xxh64(b"abc", 0) == 0x44BC2CF5AD770999
