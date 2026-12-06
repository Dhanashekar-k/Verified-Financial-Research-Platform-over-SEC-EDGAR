"""The EDGAR daily index `master.{YYYYMMDD}.idx` (M10 section 3, step 1).

URL: https://www.sec.gov/Archives/edgar/daily-index/{YYYY}/QTR{q}/master.{YYYYMMDD}.idx

The file is pipe-delimited after a header block that ends in a line of dashes:
`CIK|Company Name|Form Type|Date Filed|Filename`. No index for a day means a weekend, a federal
holiday, or a day that is not published yet; callers decide which (see `discover`). SEC says so
with a 404 or, measured 2026-12-06 for a Saturday (a Sunday gave the same status to the probe
Lambda), with a 403 whose body is the S3 error `<Code>AccessDenied</Code>`: the bucket behind the
site does not reveal that a key is missing. Any other 403 (an HTML block page) is a real
refusal and stays an error.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from pipelines.fetch.sec_client import SecClient, SecRequestError

INDEX_URL = "https://www.sec.gov/Archives/edgar/daily-index/{year}/QTR{quarter}/master.{ymd}.idx"
_S3_MISSING_KEY = "<Code>AccessDenied</Code>"
_ACCESSION = re.compile(r"(\d{10}-\d{2}-\d{6})")


@dataclass(frozen=True)
class IndexRow:
    cik: int
    company: str
    form: str
    filed: date
    accession: str


def index_url(day: date) -> str:
    return INDEX_URL.format(
        year=day.year, quarter=(day.month - 1) // 3 + 1, ymd=day.strftime("%Y%m%d")
    )


def parse_index(text: str) -> list[IndexRow]:
    """Every data row of a master index. Malformed lines are skipped (the header, blank lines)."""
    rows: list[IndexRow] = []
    started = False
    for line in text.splitlines():
        if not started:
            started = line.startswith("-----")
            continue
        parts = line.split("|")
        if len(parts) != 5:
            continue
        cik, company, form, filed, filename = (p.strip() for p in parts)
        match = _ACCESSION.search(filename)
        if not cik.isdigit() or match is None:
            continue
        try:
            rows.append(IndexRow(int(cik), company, form, date.fromisoformat(filed), match[1]))
        except ValueError:
            continue
    return rows


def fetch_index(client: SecClient, day: date) -> list[IndexRow] | None:
    """The day's rows, or None when the SEC has no index for that day (404, or the S3 403)."""
    try:
        body = client.get(index_url(day))
    except SecRequestError as exc:
        if exc.status_code == 404 or (exc.status_code == 403 and _S3_MISSING_KEY in exc.body_head):
            return None
        raise
    return parse_index(body.decode("latin-1"))
