"""Add the company's own fiscal-year label and the 10-K cover date to every row of a review sheet.

    uv run python -m eval.gen.review_fy_lines [--sheet <path to review_numeric.md>]

A reviewer who opens a filing needs to know which year the question means in the company's own
words (ADR-087) and to see the same words on the 10-K cover: "fiscal year ended January 31, 2022".
For each row this reads the family files for the row's companies and fiscal-year keys, finds the
10-K that reports that fiscal year in the serving database, reads its cover from the raw filing in
S3 (read only) and inserts one line per company and year before the row's ``Verdict:`` line.

The sheet is bound by hash to the family files, ``splits.json`` and ``summary.json``, not to its own
text, so this does not unbind it. It never changes a ``Verdict:`` line.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from app.engine.plan.fiscal_labels import label_shift, own_label
from eval.fy_labels_scan import BUCKET, parse_cover_date

DRAFTS = Path("eval/sets/drafts/analyst_v2")
MARK = "- Company's own year label:"
ROW_RE = re.compile(r"^### (?:F1-)?\d+\. (\S+)")

# (cik, fiscal-year key) -> (company name, 10-K accession or None, cover date or None)
CoverLookup = Callable[[int, int], tuple[str, str | None, str | None]]


def year_lines(cik: int, key: int, lookup: CoverLookup) -> str:
    """One reviewer line: the company's label for a key and what the 10-K cover says."""
    name, accession, cover = lookup(cik, key)
    label = own_label(cik, key)
    naming = (
        "the year it ends in, one more than the project key"
        if label_shift(cik)
        else "the same number as the project key"
    )
    where = f"10-K {accession}" if accession else "no 10-K for this year in the database"
    said = f"fiscal year ended {cover}" if cover else "cover date not read"
    return (
        f"{MARK} {name}: fiscal year {label} (project key {key}; its label is {naming}); "
        f"10-K cover: {said} ({where})"
    )


def insert_lines(sheet: str, lines_by_id: Mapping[str, Sequence[str]]) -> str:
    """The sheet with each row's lines placed before its ``- Verdict:`` line. Idempotent: a line
    this tool wrote earlier is replaced, so running it twice gives the same text."""
    out: list[str] = []
    cur: str | None = None
    for line in sheet.splitlines():
        if line.startswith(MARK):
            continue
        if m := ROW_RE.match(line):
            cur = m.group(1)
        elif line.startswith("- Verdict:") and cur is not None:
            out += list(lines_by_id.get(cur, []))
            cur = None
        out.append(line)
    return "\n".join(out) + "\n"


def row_keys(drafts: Path) -> dict[str, list[tuple[int, int]]]:
    """Every row id of the family files -> the (cik, fiscal-year key) pairs it is about."""
    out: dict[str, list[tuple[int, int]]] = {}
    for path in sorted(drafts.glob("family_*.jsonl")):
        for ln in path.read_text().splitlines():
            if not ln:
                continue
            r = json.loads(ln)
            years = r.get("fiscal_years") or [r.get("primary_fiscal_year")]
            out[r["id"]] = [(int(c), int(y)) for c in r["ciks"] for y in years if y is not None]
    return out


def lines_for(sheet: str, drafts: Path, lookup: CoverLookup) -> dict[str, list[str]]:
    keys = row_keys(drafts)
    ids = [m.group(1) for ln in sheet.splitlines() if (m := ROW_RE.match(ln))]
    return {i: [year_lines(c, y, lookup) for c, y in dict.fromkeys(keys[i])] for i in ids}


class DbLookup:
    """The serving database and the raw filings in S3, both read only."""

    def __init__(self, dsn: str, region: str = "us-east-2") -> None:
        import boto3
        import psycopg

        self.conn = psycopg.connect(dsn, autocommit=True)
        self.conn.read_only = True
        self.s3 = boto3.client("s3", region_name=region)
        self.cache: dict[tuple[int, int], tuple[str, str | None, str | None]] = {}

    def __call__(self, cik: int, key: int) -> tuple[str, str | None, str | None]:
        if (cik, key) in self.cache:
            return self.cache[(cik, key)]
        name = self.conn.execute("SELECT name FROM companies WHERE cik=%s", [cik]).fetchone()
        row = self.conn.execute(
            "SELECT accession FROM facts WHERE cik=%s AND fiscal_year=%s AND fiscal_period='FY' "
            "AND qtrs=4 AND form='10-K' GROUP BY accession ORDER BY min(filed) LIMIT 1",
            [cik, key],
        ).fetchone()
        accession = row[0] if row else None
        cover = None
        if accession:
            try:
                body = self.s3.get_object(
                    Bucket=BUCKET, Key=f"raw/filings/{cik}/{accession}.htm.gz"
                )["Body"].read()
                cover = parse_cover_date(gzip.decompress(body).decode("utf8", "ignore"))
            except Exception:  # noqa: BLE001 - a missing object is reported as "not read"
                cover = None
        result = (name[0] if name else f"CIK {cik}", accession, cover)
        self.cache[(cik, key)] = result
        return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sheet", type=Path, default=DRAFTS / "review_numeric.md")
    ap.add_argument("--drafts", type=Path, default=DRAFTS)
    ap.add_argument("--dsn", default=os.environ.get("EDGARQA_SERVING_DSN"))
    args = ap.parse_args(argv)
    if not args.dsn:
        ap.error("no DSN: set EDGARQA_SERVING_DSN or pass --dsn")
    sheet = args.sheet.read_text()
    lookup: Any = DbLookup(args.dsn)
    new = insert_lines(sheet, lines_for(sheet, args.drafts, lookup))
    args.sheet.write_text(new)
    n = sum(1 for ln in new.splitlines() if ln.startswith(MARK))
    unread = sum("cover date not read" in ln for ln in new.splitlines())
    print(f"wrote {args.sheet}: {n} lines added, {unread} without a cover date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
