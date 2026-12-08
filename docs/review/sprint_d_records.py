"""Read-only records for Sprint D: the live corpus's row counts, and what the new cassettes cost.

    uv run python docs/review/sprint_d_records.py corpus <label>   appends to corpus_counts.jsonl
    uv run python docs/review/sprint_d_records.py spend            writes spend.json

``spend`` sums the recorded usage of every cassette git does not track yet, so run it before the
test cassettes are committed. It counts calls an interrupted run paid for; billed calls with no
usable output have no cassette and are in each results file's ``failed_usage_usd``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

OUT = Path("eval/results/test")


def corpus(label: str) -> None:
    import psycopg

    with psycopg.connect(
        os.environ["EDGARQA_SERVING_DSN"], options="-c default_transaction_read_only=on"
    ) as conn:
        row: dict[str, object] = {
            "utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "label": label,
        }
        row["live_version"] = conn.execute("SELECT live_version FROM corpus_state").fetchone()[0]  # type: ignore[index]
        for table in ("facts", "chunks"):
            row[table] = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # type: ignore[index]  # noqa: S608
    with (OUT / "corpus_counts.jsonl").open("a") as fh:
        fh.write(json.dumps(row) + "\n")
    print(row)


def spend() -> None:
    listed = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard", "eval/cassettes"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    total, n = Decimal(0), 0
    for name in listed:
        usage = json.loads(Path(name).read_text()).get("usage")
        if usage:
            total, n = total + Decimal(str(usage["cost_usd"])), n + 1
    failed = Decimal(0)
    for path in OUT.rglob("*.json"):
        config = json.loads(path.read_text()).get("config")
        if config:
            failed += Decimal(str(config.get("failed_usage_usd") or 0))
    doc = {
        "new_cassettes": n,
        "cassette_cost_usd": str(total),
        "failed_usage_usd": str(failed),
        "total_usd": str(total + failed),
    }
    (OUT / "spend.json").write_text(json.dumps(doc, indent=2) + "\n")
    print(doc)


if __name__ == "__main__":
    corpus(sys.argv[2]) if sys.argv[1] == "corpus" else spend()
