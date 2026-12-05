"""Lambda entry points. One container image; each function sets its own command, e.g.
`pipelines.ingest.handlers.discover`. All logic lives in the modules these call; this file only
builds the clients from the environment.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

import boto3

from pipelines.common.embedding_artifact import ARTIFACT_ONNX_SHA256
from pipelines.common.ingest_models import utcnow
from pipelines.fetch.sec_client import SecClient
from pipelines.ingest.companyfacts import run_companyfacts
from pipelines.ingest.config import IngestConfig
from pipelines.ingest.discover import run_discover, run_probe
from pipelines.ingest.drain import check_drain
from pipelines.ingest.lake import Lake, load_lake_catalog
from pipelines.ingest.merge import run_merge
from pipelines.ingest.process_filing import EmbedFn, handle_record
from pipelines.ingest.storage import S3Storage

log = logging.getLogger(__name__)
logging.getLogger().setLevel(logging.INFO)


@lru_cache(maxsize=1)
def _cfg() -> IngestConfig:
    return IngestConfig()


def _storage() -> S3Storage:
    return S3Storage(_cfg().lake_bucket)


@lru_cache(maxsize=1)
def _sec() -> SecClient:
    return SecClient(rate=_cfg().sec_rate)  # SEC_USER_AGENT comes from the environment


def _lake() -> Lake:
    return Lake(load_lake_catalog(_cfg()), _cfg().namespace)


def _running_executions() -> int | None:
    arn = _cfg().state_machine_arn
    if not arn:
        return None
    sfn = boto3.client("stepfunctions")
    resp = sfn.list_executions(stateMachineArn=arn, statusFilter="RUNNING", maxResults=10)
    return len(resp["executions"])


def discover(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    guard = (lambda: _running_executions() or 0) if _cfg().state_machine_arn else None
    return run_discover(
        event,
        cfg=_cfg(),
        storage=_storage(),
        sqs=boto3.client("sqs"),
        client=_sec(),
        lake=_lake(),
        running_executions=guard,
    )


def probe(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Scheduled hourly: has today's (and yesterday's) daily index appeared yet?"""
    today = utcnow().date()
    storage, client = _storage(), _sec()
    return {
        "results": [
            run_probe(d, storage=storage, client=client) for d in (today, today - timedelta(days=1))
        ]
    }


@lru_cache(maxsize=1)
def _embed_fn() -> EmbedFn:
    from pipelines.common.embedding import get_embedder

    embedder = get_embedder(
        _cfg().embed_model_dir, threads=2, expected_onnx_sha256=ARTIFACT_ONNX_SHA256
    )
    return lambda texts: embedder.embed_passages(texts, batch_size=32)


def process_filing(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """SQS event source mapping, batch size 1; an exception returns the message to the queue."""
    storage, client = _storage(), _sec()
    for record in event["Records"]:
        attrs = {"attributes": record.get("attributes", {})}
        handle_record(
            {**record, **attrs},
            cfg=_cfg(),
            storage=storage,
            client=client,
            embed=_embed_fn(),
            onnx_sha256=ARTIFACT_ONNX_SHA256,
        )
    return {"processed": len(event["Records"])}


def drain(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    cfg = _cfg()
    return check_drain(
        date.fromisoformat(event["day"]),
        storage=_storage(),
        sqs=boto3.client("sqs"),
        queue_url=cfg.filings_queue_url,
        dlq_url=cfg.filings_dlq_url,
    )


def merge(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    return run_merge(
        date.fromisoformat(event["day"]),
        storage=_storage(),
        lake=_lake(),
        sqs=boto3.client("sqs"),
        serving_loads_url=_cfg().serving_loads_queue_url,
    )


def companyfacts(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    return run_companyfacts(
        date.fromisoformat(event["day"]),
        storage=_storage(),
        lake=_lake(),
        client=_sec(),
        sqs=boto3.client("sqs"),
        serving_loads_url=_cfg().serving_loads_queue_url,
        gave_up_after_days=_cfg().gave_up_after_days,
    )
