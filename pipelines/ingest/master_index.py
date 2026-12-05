"""The EDGAR daily index `master.{YYYYMMDD}.idx` (M10 section 3, step 1).

URL: https://www.sec.gov/Archives/edgar/daily-index/{YYYY}/QTR{q}/master.{YYYYMMDD}.idx

The file is pipe-delimited after a header block that ends in a line of dashes:
`CIK|Company Name|Form Type|Date Filed|Filename`. A 404 means the day has no index: a weekend, a
federal holiday, or a day that is not published yet. Callers decide which (see `discover`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from pipelines.fetch.sec_client import SecClient, SecRequestError

INDEX_URL = "https://www.sec.gov/Archives/edgar/daily-index/{year}/QTR{quarter}/master.{ymd}.idx"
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
    """The day's rows, or None when the SEC answers 404 (no index for that day)."""
    try:
        body = client.get(index_url(day))
    except SecRequestError as exc:
        if exc.status_code == 404:
            return None
        raise
    return parse_index(body.decode("latin-1"))
