"""`ingest/log/{accession}.json`: the per-accession timeline every stage adds its timestamp to.

Writers: discover (accepted), process_filing (processed, or failed), merge (merged), the loader on
the box (searchable). Each stage only fills its own fields and never moves a status backwards, so
a rerun of a stage (a retried message, a rerun day) cannot erase a later stage's timestamp. The
stages of one accession run one after another, so a read-modify-write needs no lock.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pipelines.common.ingest_models import (
    IngestLogRecord,
    ManifestEntry,
    Status,
    as_utc,
    expected_kinds,
    log_key,
)
from pipelines.ingest.storage import Storage

_RANK: dict[Status, int] = {
    "accepted": 0,
    "processed": 1,
    "merged": 2,
    "searchable": 3,
    "failed": 1,
}
_TIMESTAMPS = ("accepted_at", "processed_at", "merged_at", "searchable_at")


def new_record(entry: ManifestEntry, day: Any) -> IngestLogRecord:
    return IngestLogRecord(
        accession=entry.accession,
        cik=entry.cik,
        form=entry.form,
        filed=entry.filed,
        day=day,
        accepted_at=as_utc(entry.accepted_at) if entry.accepted_at else None,
        expected_kinds=expected_kinds(entry.form),
    )


def read_record(storage: Storage, accession: str) -> IngestLogRecord | None:
    return storage.get_model(log_key(accession), IngestLogRecord)


def update_record(
    storage: Storage,
    base: IngestLogRecord,
    *,
    status: Status | None = None,
    **fields: datetime | bool | str | list[str] | None,
) -> IngestLogRecord:
    """Merge `fields` into the stored record (created from `base` if absent) and write it back.

    A timestamp that is already set is kept (the first one wins: `searchable_at` is the first time
    the filing was searchable, not the last time its delta was applied). Other fields overwrite.
    """
    current = read_record(storage, base.accession) or base
    data = current.model_dump()
    for name, value in fields.items():
        if value is None:
            continue
        if name in _TIMESTAMPS:
            if data.get(name) is None:
                data[name] = as_utc(value)  # type: ignore[arg-type]
        else:
            data[name] = value
    if status is not None and (
        _RANK[status] >= _RANK[current.status] or current.status == "failed"
    ):
        if not (current.status == "searchable"):
            data["status"] = status
    record = IngestLogRecord.model_validate(data)
    storage.put_model(log_key(record.accession), record)
    return record
