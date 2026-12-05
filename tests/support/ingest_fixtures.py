"""Recorded-shape SEC responses and builders for the ingestion tests (no network, no real filings
beyond the repo's fixture files).

`tenk_html` is a small synthetic 10-K whose text varies with `topic`, so two filings never share a
chunk. `submissions_json` and `companyfacts_json` follow the real APIs' shapes
(https://data.sec.gov/submissions/CIK##########.json and /api/xbrl/companyfacts/).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from pipelines.fetch.list_filings import ARCHIVE_URL, SUBMISSIONS_URL
from pipelines.ingest.master_index import index_url

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "filings"


def para(n: int, topic: str) -> str:
    return "".join(
        f"<p>{topic} sentence {i} says that revenue and margins moved because of demand, supply "
        f"chains, currency and pricing across segments and regions of the {topic} business.</p>"
        for i in range(n)
    )


def tenk_html(topic: str = "Alpha", n: int = 6) -> bytes:
    return f"""<html><body>
<table>
<tr><td><a href="#b1">Item 1.</a></td><td>Business</td></tr>
<tr><td><a href="#b1a">Item 1A.</a></td><td>Risk Factors</td></tr>
<tr><td><a href="#b7">Item 7.</a></td><td>MD&amp;A</td></tr>
<tr><td><a href="#b8">Item 8.</a></td><td>Financial Statements</td></tr>
</table>
<div id="b1">Item 1. Business</div>{para(n, topic + " business")}
<div id="b1a">Item 1A. Risk Factors</div>{para(n, topic + " risk")}
<div id="b7">Item 7. Management's Discussion and Analysis</div>{para(n, topic + " liquidity")}
<div id="b8">Item 8. Financial Statements and Supplementary Data</div>
<table><tr><td>In millions</td><td>2024</td><td>2023</td></tr>
<tr><td>Net sales</td><td>$</td><td>383,285</td><td>$</td><td>394,328</td></tr></table>
{para(2, topic + " notes")}
<div>SIGNATURES</div><p>Pursuant to the requirements, the registrant signed.</p>
</body></html>""".encode()


def tenq_html() -> bytes:
    return (FIXTURES / "aapl_10q_q3_fy2026.htm").read_bytes()


def index_text(rows: list[tuple[int, str, str, date, str]]) -> bytes:
    """`master.idx` text: (cik, company, form, filed, accession)."""
    lines = [
        "Description:           Master Index of EDGAR Dissemination Feed by Form Type",
        "Last Data Received:    December 5, 2026",
        "",
        "CIK|Company Name|Form Type|Date Filed|Filename",
        "-" * 80,
    ]
    for cik, company, form, filed, accession in rows:
        lines.append(f"{cik}|{company}|{form}|{filed.isoformat()}|edgar/data/{cik}/{accession}.txt")
    return ("\n".join(lines) + "\n").encode("latin-1")


@dataclass(frozen=True)
class Filing:
    cik: int
    accession: str
    form: str
    filed: date
    report: date
    doc: str = "primary.htm"
    accepted: str = "2026-12-04T13:00:00.000Z"
    company: str = "Test Co"

    @property
    def url(self) -> str:
        return ARCHIVE_URL.format(
            cik=self.cik, accession_nodash=self.accession.replace("-", ""), primary_doc=self.doc
        )

    @property
    def row(self) -> tuple[int, str, str, date, str]:
        return (self.cik, self.company, self.form, self.filed, self.accession)


def submissions_json(cik: int, filings: list[Filing], fye: str = "1231") -> dict[str, Any]:
    return {
        "cik": str(cik),
        "fiscalYearEnd": fye,
        "filings": {
            "recent": {
                "accessionNumber": [f.accession for f in filings],
                "form": [f.form for f in filings],
                "filingDate": [f.filed.isoformat() for f in filings],
                "reportDate": [f.report.isoformat() for f in filings],
                "acceptanceDateTime": [f.accepted for f in filings],
                "primaryDocument": [f.doc for f in filings],
            },
            "files": [],
        },
    }


def submissions_url(cik: int) -> str:
    return SUBMISSIONS_URL.format(cik=cik)


def idx_url(day: date) -> str:
    return index_url(day)


def fact(
    tag: str,
    end: str,
    val: Any,
    accn: str,
    fy: int,
    fp: str,
    form: str,
    filed: str,
    start: str | None = None,
    uom: str = "USD",
    taxonomy: str = "us-gaap",
) -> dict[str, Any]:
    item = {"end": end, "val": val, "accn": accn, "fy": fy, "fp": fp, "form": form, "filed": filed}
    if start:
        item["start"] = start
    return {"taxonomy": taxonomy, "tag": tag, "uom": uom, "item": item}


def companyfacts_json(cik: int, facts: list[dict[str, Any]]) -> bytes:
    tree: dict[str, dict[str, Any]] = {}
    for f in facts:
        tag = tree.setdefault(f["taxonomy"], {}).setdefault(
            f["tag"], {"label": f["tag"], "units": {}}
        )
        tag["units"].setdefault(f["uom"], []).append(f["item"])
    return json.dumps({"cik": cik, "entityName": "Test Co", "facts": tree}).encode()
