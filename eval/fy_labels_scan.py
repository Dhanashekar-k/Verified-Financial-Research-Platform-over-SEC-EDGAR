"""Build ``app/engine/plan/fiscal_label_shift.json`` from the filings' own DEI year (ADR-087).

For each tracked company it reads up to five 10-K filings (raw HTML in the lake bucket, read-only
S3 GETs), takes ``dei:DocumentFiscalYearFocus`` (the company's own label) and compares it with
the project's key for the same filing (``facts.fiscal_year``, the largest FY key among the facts
the accession supplied). The shift is the majority of ``label - key`` over filings whose DEI is
plausible (the end year of the period or the one before it, shift 0 or 1). Filings whose DEI is
off (a stale copy, ``2027``) are listed, not voted. A company with fewer than two agreeing
filings is ``unverified`` and keeps shift 0. Evidence for every filing goes to
``eval/results/fiscal_labels/``.

Run (box on, port-forward to 15432, AWS credentials exported):
    uv run python -m eval.fy_labels_scan --dsn "$EDGARQA_SERVING_DSN"
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import gzip
import html
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

from app.engine.plan.fiscal_labels import SHIFT_FILE

BUCKET = "edgarqa-lake-019593222039"
DEI_RE = re.compile(r'name="dei:DocumentFiscalYearFocus"[^>]*>(?:\s*<[^>]+>)*\s*(\d{4})', re.I)
COVER_RE = re.compile(r"fiscal year ended:?\s+([A-Z][a-z]+ \d{1,2} ?, ?\d{4})", re.I)
OUT_DIR = Path("eval/results/fiscal_labels")


def parse_dei_fiscal_year(raw_html: str) -> int | None:
    """The filing's ``dei:DocumentFiscalYearFocus`` (inline XBRL), or None (older filings)."""
    m = DEI_RE.search(raw_html)
    return int(m.group(1)) if m else None


def parse_cover_date(raw_html: str) -> str | None:
    """The 'fiscal year ended' date on the cover, as written (tags stripped), or None."""
    # strip the tags of the whole document first: an inline-XBRL header can be several hundred
    # thousand characters of markup before the cover's first word
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw_html)).replace("\xa0", " ")
    m = COVER_RE.search(re.sub(r"\s+", " ", text)[:150_000])
    return re.sub(r"\s+,", ",", m.group(1)) if m else None


def plausible(dei: int, period_end: date) -> bool:
    """A label is the end year or the year before it; anything else is a typo in the filing."""
    return dei in (period_end.year - 1, period_end.year)


def company_shift(evidence: Iterable[Mapping[str, Any]]) -> tuple[int, str]:
    """(shift, status) from per-filing rows with ``dei``, ``key`` and ``period_end`` (ISO)."""
    votes: collections.Counter[int] = collections.Counter()
    for row in evidence:
        dei = row.get("dei")
        if dei is None or not plausible(int(dei), date.fromisoformat(row["period_end"])):
            continue
        diff = int(dei) - int(row["key"])
        if diff in (0, 1):
            votes[diff] += 1
    if not votes:
        return 0, "unverified"
    (shift, n), *rest = votes.most_common()
    if n < 2 or (rest and rest[0][1] == n):
        return 0, "unverified"
    return shift, "verified" if not rest else "verified_with_dissent"


def build_shifts(
    evidence: Sequence[Mapping[str, Any]],
) -> tuple[dict[int, int], dict[int, str]]:
    by_cik: dict[int, list[Mapping[str, Any]]] = collections.defaultdict(list)
    for row in evidence:
        by_cik[int(row["cik"])].append(row)
    shifts, status = {}, {}
    for cik, rows in sorted(by_cik.items()):
        shift, st = company_shift(rows)
        status[cik] = st
        if shift:
            shifts[cik] = shift
    return shifts, status


def _filings(conn: Any) -> dict[int, list[tuple[str, str, int, str]]]:
    rows = conn.execute(
        "SELECT cik, accession, max(fiscal_year), max(period_end), min(filed) FROM facts "
        "WHERE fiscal_period='FY' AND qtrs=4 AND form='10-K' GROUP BY cik, accession"
    ).fetchall()
    by: dict[int, list[tuple[str, str, int, str]]] = collections.defaultdict(list)
    for cik, acc, key, pe, filed in rows:
        by[int(cik)].append((str(filed), acc, int(key), str(pe)))
    return by


def pick(filings: list[tuple[str, str, int, str]]) -> list[tuple[str, str, int, str]]:
    """Up to five filings spread over 2019-06 onward (the first iXBRL years), newest included."""
    ordered = sorted(f for f in filings if f[0] >= "2019-06-01") or sorted(filings)
    step = max(1, len(ordered) // 4)
    return sorted(set(ordered[::step][:4] + [ordered[-1]]))


def _scan(s3: Any, cik: int, filing: tuple[str, str, int, str]) -> dict[str, Any]:
    filed, acc, key, pe = filing
    row: dict[str, Any] = {
        "cik": cik, "accession": acc, "filed": filed, "key": key, "period_end": pe,
    }  # fmt: skip
    try:
        body = s3.get_object(Bucket=BUCKET, Key=f"raw/filings/{cik}/{acc}.htm.gz")["Body"].read()
    except Exception as exc:  # noqa: BLE001 - a missing object is evidence, not a crash
        return row | {"error": str(exc)[:80]}
    text = gzip.decompress(body).decode("utf8", "ignore")
    return row | {"dei": parse_dei_fiscal_year(text), "cover": parse_cover_date(text)}


def main() -> None:
    import boto3
    import psycopg

    ap = argparse.ArgumentParser()
    ap.add_argument("--dsn", required=True)
    ap.add_argument("--region", default="us-east-2")
    ap.add_argument("--out-date", default=date.today().isoformat())
    args = ap.parse_args()
    with psycopg.connect(args.dsn) as conn:
        by = _filings(conn)
    s3 = boto3.client("s3", region_name=args.region)
    jobs = [(cik, f) for cik, fl in by.items() for f in pick(fl)]
    with cf.ThreadPoolExecutor(16) as ex:
        evidence = list(ex.map(lambda j: _scan(s3, *j), jobs))
    shifts, status = build_shifts([e for e in evidence if "error" not in e])
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"scan_{args.out_date}.json").write_text(
        json.dumps(
            {
                "n_filings": len(evidence),
                "status": {str(k): v for k, v in status.items()},
                "evidence": evidence,
            },
            indent=1,
        )  # fmt: skip
    )
    SHIFT_FILE.write_text(
        json.dumps(
            {
                "rule": "own label = dei:DocumentFiscalYearFocus majority; shift = label - key",
                "scan": f"eval/results/fiscal_labels/scan_{args.out_date}.json",
                "unverified": sorted(c for c, s in status.items() if s == "unverified"),
                "shifts": {str(k): v for k, v in sorted(shifts.items())},
            },
            indent=1,
        )
        + "\n"
    )
    print(f"{len(evidence)} filings, {len(shifts)} companies with shift 1,",
          f"{sum(s == 'unverified' for s in status.values())} unverified")  # fmt: skip


if __name__ == "__main__":
    main()
