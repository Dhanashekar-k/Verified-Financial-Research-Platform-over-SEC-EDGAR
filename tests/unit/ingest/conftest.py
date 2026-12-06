"""Fixtures for the ingestion tests: moto S3 and SQS, a SQLite Iceberg catalog, respx for the SEC.

Nothing here reaches AWS or the SEC. The embedding model is the real quantized bge model (a local
artifact, like the JVM: absent means FAIL, never skip), so vectors in these tests are real.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from typing import Any

import boto3
import pytest
import respx
from moto import mock_aws
from pyiceberg.catalog.sql import SqlCatalog

from pipelines.common.embedding import Embedder
from pipelines.common.embedding_artifact import ARTIFACT_ONNX_FILE, ARTIFACT_ONNX_SHA256
from pipelines.fetch.sec_client import SecClient, TokenBucket
from pipelines.ingest.config import IngestConfig
from pipelines.ingest.lake import Lake, create_curated_tables
from pipelines.ingest.process_filing import handle_record
from pipelines.ingest.storage import S3Storage
from tests.support.ingest_fixtures import (
    Filing,
    companyfacts_json,
    idx_url,
    index_text,
    submissions_json,
    submissions_url,
)

REGION = "us-east-2"
BUCKET = "edgarqa-lake-test"


@pytest.fixture(autouse=True)
def aws(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for name, value in {
        "AWS_ACCESS_KEY_ID": "testing",
        "AWS_SECRET_ACCESS_KEY": "testing",
        "AWS_DEFAULT_REGION": REGION,
        "AWS_REGION": REGION,
    }.items():
        monkeypatch.setenv(name, value)
    with mock_aws():
        yield


@pytest.fixture
def storage() -> S3Storage:
    s3 = boto3.client("s3", region_name=REGION)
    s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION})
    return S3Storage(BUCKET, client=s3)


@pytest.fixture
def sqs() -> Any:
    return boto3.client("sqs", region_name=REGION)


@pytest.fixture
def cfg(sqs: Any, tmp_path: Path) -> IngestConfig:
    dlq = sqs.create_queue(QueueName="filings-dlq")["QueueUrl"]
    dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"][
        "QueueArn"
    ]
    filings = sqs.create_queue(
        QueueName="filings",
        Attributes={
            "VisibilityTimeout": "0",  # a failed message is visible again at once (no waiting)
            "RedrivePolicy": f'{{"deadLetterTargetArn": "{dlq_arn}", "maxReceiveCount": "3"}}',
        },
    )["QueueUrl"]
    loads = sqs.create_queue(QueueName="serving-loads")["QueueUrl"]
    return IngestConfig(
        lake_bucket=BUCKET,
        filings_queue_url=filings,
        filings_dlq_url=dlq,
        serving_loads_queue_url=loads,
        catalog="sql",
        catalog_sql_uri=f"sqlite:///{tmp_path / 'catalog.db'}",
        catalog_warehouse=f"file://{tmp_path / 'warehouse'}",
        sec_rate=8.0,
    )


@pytest.fixture
def lake(cfg: IngestConfig) -> Lake:
    catalog = SqlCatalog("test", uri=cfg.catalog_sql_uri, warehouse=cfg.catalog_warehouse)
    create_curated_tables(catalog, "curated")
    return Lake(catalog, "curated")


@pytest.fixture
def sec() -> SecClient:
    bucket = TokenBucket(rate=8.0, capacity=10_000)  # never waits: the rate cap has its own tests
    return SecClient(user_agent="Test Suite test@example.org", bucket=bucket, sleep=lambda s: None)


@pytest.fixture
def sec_http() -> Iterator[respx.MockRouter]:
    with respx.mock(assert_all_called=False) as router:
        yield router


@pytest.fixture(scope="session")
def model_dir() -> Path:
    path = Path(os.environ.get("EDGARQA_EMBED_MODEL_DIR", "data/models/bge-small-en-v1.5"))
    if not (path / ARTIFACT_ONNX_FILE).is_file():
        pytest.fail(f"embedding model not found at {path}: run `make fetch-model`")
    return path


@pytest.fixture(scope="session")
def embed(model_dir: Path) -> Callable[[list[str]], Any]:
    embedder = Embedder(model_dir, threads=1, expected_onnx_sha256=ARTIFACT_ONNX_SHA256)
    return lambda texts: embedder.embed_passages(texts, batch_size=32)


# -- a world of SEC responses ------------------------------------------------------------------


S3_ACCESS_DENIED = (
    b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>AccessDenied</Code>'
    b"<Message>Access Denied</Message><RequestId>X</RequestId><HostId>Y</HostId></Error>"
)


class World:
    """Serves one daily index, submissions, documents and companyfacts through respx."""

    def __init__(self, router: respx.MockRouter) -> None:
        self.router = router
        self.filings: dict[int, list[Filing]] = {}
        self.docs: dict[str, bytes] = {}
        self.days: dict[date, list[Filing]] = {}

    def add_day(self, day: date, filings: list[Filing], docs: dict[str, bytes]) -> None:
        self.days[day] = filings
        for f in filings:
            self.filings.setdefault(f.cik, []).append(f)
            self.docs[f.url] = docs[f.accession]
        rows = [f.row for fs in self.days.values() for f in fs if f.filed == day]
        self.router.get(idx_url(day)).respond(200, content=index_text(rows))
        for cik, fs in self.filings.items():
            self.router.get(submissions_url(cik)).respond(200, json=submissions_json(cik, fs))
        for f in filings:
            self.router.get(f.url).respond(200, content=self.docs[f.url])

    def no_index(self, day: date) -> None:
        self.router.get(idx_url(day)).respond(404)

    def no_index_s3(self, day: date) -> None:
        """What www.sec.gov actually answers for a day with no daily index (a weekend, a holiday): the
        bucket behind it denies the missing key with a 403 and an S3 XML error (measured 2026-12-06)."""
        self.router.get(idx_url(day)).respond(403, content=S3_ACCESS_DENIED)

    def blocked(self, day: date) -> None:
        """A real SEC block: a 403 with an HTML page, not the S3 missing-key error."""
        self.router.get(idx_url(day)).respond(
            403, content=b"<html><body>Request Rate Threshold Exceeded</body></html>"
        )

    def companyfacts(self, cik: int, facts: list[dict[str, Any]]) -> None:
        from pipelines.ingest.companyfacts import COMPANYFACTS_URL

        self.router.get(COMPANYFACTS_URL.format(cik=cik)).respond(
            200, content=companyfacts_json(cik, facts)
        )


@pytest.fixture
def world(sec_http: respx.MockRouter) -> World:
    return World(sec_http)


def run_worker(
    sqs: Any,
    cfg: IngestConfig,
    storage: S3Storage,
    sec: SecClient,
    embed: Callable[[list[str]], Any] | None,
    *,
    limit: int = 200,
) -> int:
    """What the event source mapping does: receive, call the handler, delete on success."""
    done = 0
    for _ in range(limit):
        resp = sqs.receive_message(
            QueueUrl=cfg.filings_queue_url,
            MaxNumberOfMessages=1,
            AttributeNames=["ApproximateReceiveCount"],
        )
        messages = resp.get("Messages", [])
        if not messages:
            break
        m = messages[0]
        record = {"body": m["Body"], "attributes": m["Attributes"]}
        try:
            handle_record(record, cfg=cfg, storage=storage, client=sec, embed=embed)
        except Exception:  # noqa: BLE001 - the ESM leaves the message for another attempt
            continue
        sqs.delete_message(QueueUrl=cfg.filings_queue_url, ReceiptHandle=m["ReceiptHandle"])
        done += 1
    return done
