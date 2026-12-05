"""The wait loop's question: have all of the day's filings reached a final state?

Done means the filings queue is empty (nothing visible, in flight or delayed) AND every manifest
accession is accounted for as staged (`_META.json`), failed (`_FAILED.json`) or sitting in the DLQ.
A day with one poison filing therefore still drains: its marker (or its DLQ message, if the worker
died before it could write one) counts. The DLQ is read with `VisibilityTimeout=0`, so peeking
does not hide the messages from the operator who redrives them.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pipelines.common.ingest_models import (
    DayManifest,
    FilingMessage,
    as_utc,
    manifest_key,
    utcnow,
)
from pipelines.ingest.staging import FAILED, META, accessions_with
from pipelines.ingest.storage import Storage

PEEKS = 60  # receive calls of up to 10 messages each; SQS samples, so one call can miss messages
QUIET_PEEKS = 6  # stop after this many calls in a row that showed nothing new
SETTLE_SECONDS = (
    150  # queue attributes are eventually consistent: do not trust a count right after sending
)


def queue_is_empty(sqs: Any, queue_url: str) -> bool:
    attrs = sqs.get_queue_attributes(
        QueueUrl=queue_url,
        AttributeNames=[
            "ApproximateNumberOfMessages",
            "ApproximateNumberOfMessagesNotVisible",
            "ApproximateNumberOfMessagesDelayed",
        ],
    )["Attributes"]
    return sum(int(v) for v in attrs.values()) == 0


def dlq_accessions(sqs: Any, dlq_url: str, day: date) -> set[str]:
    if not dlq_url:
        return set()
    found: set[str] = set()
    seen_ids: set[str] = set()
    quiet = 0
    for _ in range(PEEKS):
        resp = sqs.receive_message(
            QueueUrl=dlq_url, MaxNumberOfMessages=10, VisibilityTimeout=0, WaitTimeSeconds=0
        )
        messages = resp.get("Messages", [])
        new = [m for m in messages if m["MessageId"] not in seen_ids]
        if not new:
            quiet += 1
            if quiet >= QUIET_PEEKS:
                break
            continue
        quiet = 0
        for m in new:
            seen_ids.add(m["MessageId"])
            msg = FilingMessage.model_validate_json(m["Body"])
            if msg.day == day:
                found.add(msg.entry.accession)
    return found


def check_drain(
    day: date,
    *,
    storage: Storage,
    sqs: Any,
    queue_url: str,
    dlq_url: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    manifest = storage.get_model(manifest_key(day), DayManifest)
    if manifest is None:
        raise FileNotFoundError(f"no manifest for {day}")
    settled = ((now or utcnow()) - as_utc(manifest.generated_at)).total_seconds() >= SETTLE_SECONDS
    expected = {e.accession for e in manifest.filings}
    staged = accessions_with(storage, day, META) & expected
    failed = (accessions_with(storage, day, FAILED) | dlq_accessions(sqs, dlq_url, day)) & expected
    failed -= staged
    empty = queue_is_empty(sqs, queue_url)
    return {
        "day": day.isoformat(),
        "drained": bool(settled and empty and len(staged) + len(failed) == len(expected)),
        "queue_empty": empty,
        "expected": len(expected),
        "staged": len(staged),
        "failed": len(failed),
    }
