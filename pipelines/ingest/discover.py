"""Step 1 of a day: read the daily index, write the manifest, fill the queue.

    event = {"date": "2026-12-07"}
        one named day (forced; reruns it)
    event = {"scheduled_time": "2026-12-08T13:00:00Z"}
        the daily schedule: the target is the day before, plus every earlier day of the lookback
        window that is not done yet (catch-up)

For each day: `master.{day}.idx` -> forms 10-K, 10-K/A, 10-Q, 10-Q/A of tracked CIKs -> the
submissions API gives the primary document, the acceptance time and the fiscal year end -> the
manifest in S3 -> one SQS message per filing. A 404 is success with no filings (a weekend, a
holiday), except on a weekday that is still inside the publication window: that is left undone so
the next run looks again (M10 section 8).
"""

from __future__ import annotations

import csv
import io
import logging
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

from pipelines.common.ingest_models import (
    FILING_FORMS,
    DayManifest,
    DoneMarker,
    FilingMessage,
    ManifestEntry,
    SkippedFiling,
    as_utc,
    done_key,
    first_seen_key,
    manifest_key,
    staging_prefix,
    utcnow,
)
from pipelines.fetch.list_filings import ARCHIVE_URL, SUBMISSIONS_URL
from pipelines.fetch.sec_client import SecClient, SecRequestError
from pipelines.ingest.config import IngestConfig
from pipelines.ingest.ingest_log import new_record, update_record
from pipelines.ingest.lake import Lake
from pipelines.ingest.master_index import IndexRow, fetch_index, index_url
from pipelines.ingest.staging import FAILED
from pipelines.ingest.storage import Storage

log = logging.getLogger(__name__)


class ConcurrentExecutionError(RuntimeError):
    """Another execution of the state machine is running (two would double the SEC request rate)."""


def read_tracked_ciks(storage: Storage, key: str) -> set[int]:
    raw = storage.get(key).decode("utf-8")
    return {int(r["cik"]) for r in csv.DictReader(io.StringIO(raw)) if r.get("cik", "").strip()}


def target_days(event: dict[str, Any], lookback_days: int, storage: Storage) -> list[date]:
    """The days this run should look at, oldest first."""
    if event.get("date"):
        return [date.fromisoformat(event["date"])]
    scheduled = as_utc(datetime.fromisoformat(str(event["scheduled_time"]).replace("Z", "+00:00")))
    target = scheduled.date() - timedelta(days=1)
    window = [target - timedelta(days=i) for i in range(lookback_days, -1, -1)]
    return [d for d in window if not _is_done(storage, d)]


def _is_done(storage: Storage, day: date) -> bool:
    marker = storage.get_model(done_key(day), DoneMarker)
    return marker is not None and marker.complete


def _submission_rows(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """accession -> the columns of `filings.recent` for it."""
    recent = (doc.get("filings") or {}).get("recent") or {}
    accessions = recent.get("accessionNumber") or []
    out: dict[str, dict[str, Any]] = {}
    for i, accession in enumerate(accessions):
        out[accession] = {
            name: (recent.get(name) or [None] * len(accessions))[i]
            for name in ("primaryDocument", "reportDate", "acceptanceDateTime")
        }
    return out


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return as_utc(datetime.fromisoformat(value.replace("Z", "+00:00")))
    except ValueError:
        return None


def _parse_date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


def build_entries(
    rows: list[IndexRow],
    client: SecClient,
    lake: Lake | None,
) -> tuple[list[ManifestEntry], list[SkippedFiling]]:
    """Resolve each index row through the submissions API (one request per CIK)."""
    entries: list[ManifestEntry] = []
    skipped: list[SkippedFiling] = []
    by_cik: dict[int, list[IndexRow]] = {}
    for row in rows:
        by_cik.setdefault(row.cik, []).append(row)
    for cik, cik_rows in sorted(by_cik.items()):
        try:
            doc = client.get_json(SUBMISSIONS_URL.format(cik=cik))
        except (SecRequestError, ValueError) as exc:
            skipped += [
                SkippedFiling(
                    accession=r.accession, cik=cik, form=r.form, reason=f"submissions: {exc}"
                )
                for r in cik_rows
            ]
            continue
        known = _submission_rows(doc)
        fye = doc.get("fiscalYearEnd") or None
        offset = None
        if lake is not None and fye:
            try:
                offset = lake.label_offset(cik, fye)
            except Exception:  # noqa: BLE001 - a missing offset only degrades labels (flagged)
                log.exception("label offset lookup failed for CIK %d; using the default", cik)
        for row in cik_rows:
            hit = known.get(row.accession)
            if hit is None or not hit["primaryDocument"]:
                reason = "not_in_submissions_recent" if hit is None else "no_primary_document"
                skipped.append(
                    SkippedFiling(accession=row.accession, cik=cik, form=row.form, reason=reason)
                )
                continue
            entries.append(
                ManifestEntry(
                    accession=row.accession,
                    cik=cik,
                    form=row.form,
                    filed=row.filed,
                    accepted_at=_parse_dt(hit["acceptanceDateTime"]),
                    period_of_report=_parse_date(hit["reportDate"]),
                    primary_doc_url=ARCHIVE_URL.format(
                        cik=cik,
                        accession_nodash=row.accession.replace("-", ""),
                        primary_doc=hit["primaryDocument"],
                    ),
                    fye_mmdd=fye,
                    label_offset=offset.offset if offset else None,
                    label_offset_is_constant=offset.is_constant if offset else True,
                )
            )
    return entries, skipped


def _first_404_key(day: date) -> str:
    return first_seen_key(day).removesuffix(".json") + ".404"


def record_first_seen(storage: Storage, day: date, now: datetime) -> bool:
    """Write `first_seen/{day}.json` once, the first time the PROBE saw the index answer 200 (the
    gate in M10 section 4, step 7). `earlier_404_seen` says whether the probe had seen a 404 for
    that day before: only then is `first_200_at` close to the publication time; without it the
    index was already there when the probe first looked and the time is only an upper bound."""
    key = first_seen_key(day)
    if storage.exists(key):
        return False
    storage.put_json(
        key,
        {
            "day": day.isoformat(),
            "first_200_at": now.isoformat(),
            "index_url": index_url(day),
            "source": "probe",
            "earlier_404_seen": storage.exists(_first_404_key(day)),
        },
    )
    return True


def _send(sqs: Any, queue_url: str, messages: list[FilingMessage]) -> None:
    for start in range(0, len(messages), 10):
        batch = messages[start : start + 10]
        result = sqs.send_message_batch(
            QueueUrl=queue_url,
            Entries=[
                {"Id": str(i), "MessageBody": m.model_dump_json()} for i, m in enumerate(batch)
            ],
        )
        if result.get("Failed"):
            raise RuntimeError(f"SQS refused {len(result['Failed'])} messages: {result['Failed']}")


def discover_day(
    day: date,
    *,
    cfg: IngestConfig,
    storage: Storage,
    sqs: Any,
    client: SecClient,
    lake: Lake | None,
    tracked: set[int],
    now: datetime,
) -> dict[str, Any]:
    rows = fetch_index(client, day)
    if rows is None:
        age = (now.date() - day).days
        weekend = day.weekday() >= 5
        final = weekend or age >= cfg.gave_up_after_days
        if final:
            storage.put_model(
                done_key(day),
                DoneMarker(day=day, completed_at=now, n_filings=0, index_status="absent"),
            )
        return {"day": day.isoformat(), "n_filings": 0, "index": "absent", "done": final}
    wanted = [r for r in rows if r.form in FILING_FORMS and r.cik in tracked]
    wanted = list({r.accession: r for r in wanted}.values())
    entries, skipped = build_entries(wanted, client, lake)
    manifest = DayManifest(
        day=day, generated_at=now, index_url=index_url(day), filings=entries, skipped=skipped
    )
    storage.put_model(manifest_key(day), manifest)
    for entry in entries:
        update_record(storage, new_record(entry, day))
        # a rerun re-sends the message: the failure of the earlier run must not count as the answer
        storage.delete(f"{staging_prefix(day, entry.accession)}{FAILED}")
    _send(sqs, cfg.filings_queue_url, [FilingMessage(day=day, entry=e) for e in entries])

    if not entries:  # nothing to wait for: the day is finished here
        complete = not skipped or (now.date() - day).days >= cfg.gave_up_after_days
        storage.put_model(
            done_key(day),
            DoneMarker(
                day=day, completed_at=now, n_filings=0, n_skipped=len(skipped), complete=complete
            ),
        )
    return {
        "day": day.isoformat(),
        "n_filings": len(entries),
        "n_skipped": len(skipped),
        "index": "ok",
        "done": not entries,
    }


def run_discover(
    event: dict[str, Any],
    *,
    cfg: IngestConfig,
    storage: Storage,
    sqs: Any,
    client: SecClient,
    lake: Lake | None,
    running_executions: Callable[[], int] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """The state machine's first state. Returns `{"days": [{"day", "n_filings"}, ...]}`: the days
    that still have work for the later states (a day with nothing to wait for is closed here)."""
    now = now or utcnow()
    if running_executions is not None and running_executions() > 1:
        raise ConcurrentExecutionError("another execution is running; refusing to double the load")
    tracked = read_tracked_ciks(storage, cfg.tracked_ciks_key)
    results = [
        discover_day(
            d, cfg=cfg, storage=storage, sqs=sqs, client=client, lake=lake, tracked=tracked, now=now
        )
        for d in target_days(event, cfg.lookback_days, storage)
    ]
    return {"days": [r for r in results if r["n_filings"] > 0], "all": results}


def run_probe(
    day: date, *, storage: Storage, client: SecClient, now: datetime | None = None
) -> dict[str, Any]:
    """The decision-gate probe (M10 section 4, step 7): has `master.{day}.idx` appeared yet?"""
    now = now or utcnow()
    if storage.exists(first_seen_key(day)):
        return {"day": day.isoformat(), "seen": True, "new": False}
    try:
        rows = fetch_index(client, day)
    except SecRequestError as exc:
        return {"day": day.isoformat(), "seen": False, "error": str(exc)}
    if rows is None:
        if not storage.exists(_first_404_key(day)):
            storage.put_json(
                _first_404_key(day), {"day": day.isoformat(), "first_404_at": now.isoformat()}
            )
        return {"day": day.isoformat(), "seen": False}
    record_first_seen(storage, day, now)
    return {"day": day.isoformat(), "seen": True, "new": True}
