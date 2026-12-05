"""Step 4 of a day: facts of the companies that filed, from the companyfacts API (M10 section 3).

For each CIK that filed on the day the whole company is recomputed with the M1 reference
(`pipelines.common.fiscal_ref`: `derive_fiscal`, then `select_versions_ref`), and only the fact
keys that the new accessions touch are written. The reference needs a company's facts together
(the label offset is a per-company statistic, a derived Q4 needs its FY and 9M parents), and
companyfacts carries every version of every fact with the accession that reported it, so no
history has to be read back from the lake. Ids are `fact_key` / `fact_id` as Spark computes them
(`spark_hash`), so a fact that is already in the lake is replaced, never duplicated.

Differences from the batch build (recorded in ADR-080): companyfacts has no custom-extension tags
(`is_custom` is always false here) and no dimensional facts; `sub_period` is the filing's
`reportDate` for the new accessions and the latest period end seen in an accession for older ones;
only 10-K and 10-Q family forms are kept.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pipelines.common.fiscal_ref import (
    FactInput,
    FactVersion,
    FiscalFact,
    derive_fiscal,
    select_versions_ref,
)
from pipelines.common.ingest_models import (
    DayManifest,
    DeltaMessage,
    DoneMarker,
    ManifestEntry,
    done_key,
    expected_kinds,
    manifest_key,
    utcnow,
)
from pipelines.fetch.sec_client import SecClient, SecRequestError
from pipelines.ingest.deltas import write_facts_delta
from pipelines.ingest.ingest_log import new_record, update_record
from pipelines.ingest.lake import Lake
from pipelines.ingest.merge import send_delta
from pipelines.ingest.spark_hash import fact_id, fact_key
from pipelines.ingest.staging import FAILED, META, accessions_with
from pipelines.ingest.storage import Storage

log = logging.getLogger(__name__)

COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
KEEP_FORMS = frozenset({"10-K", "10-K/A", "10-KT", "10-KT/A", "10-Q", "10-Q/A"})
SERVED_TAXONOMIES = frozenset({"us-gaap", "dei", "srt"})  # the serving export's filter
SERVED_UOMS = frozenset({"USD", "shares", "USD/shares", "pure"})
_QUARTER_DAYS = 91.3125
_VALUE_STEP = Decimal("0.0001")


def parse_companyfacts(raw: bytes) -> dict[str, Any]:
    """JSON with exact decimals (a float would turn 0.1 into 0.1000000000000000055)."""
    parsed = json.loads(raw, parse_float=Decimal)
    if not isinstance(parsed, dict):
        raise ValueError("companyfacts JSON is not an object")
    return parsed


def qtrs_of(start: str | None, end: str) -> int | None:
    """FSDS `qtrs`: 0 for an instant, else the duration in quarters (1 to 4); None if odd."""
    if not start:
        return 0
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days
    q = round(days / _QUARTER_DAYS)
    return q if 1 <= q <= 4 else None


def fact_inputs(
    cik: int,
    doc: Mapping[str, Any],
    fye_mmdd: str,
    report_dates: Mapping[str, date],
) -> list[FactInput]:
    raw: dict[tuple[str, str, str, date, int, str], FactInput] = {}
    latest_end: dict[str, date] = {}
    entries: list[tuple[str, str, str, str, dict[str, Any]]] = []
    for taxonomy, tags in (doc.get("facts") or {}).items():
        for tag, body in tags.items():
            for uom, items in (body.get("units") or {}).items():
                for item in items:
                    if item.get("form") not in KEEP_FORMS or item.get("val") is None:
                        continue
                    entries.append((taxonomy, tag, uom, item["accn"], item))
                    end = date.fromisoformat(item["end"])
                    if end > latest_end.get(item["accn"], date.min):
                        latest_end[item["accn"]] = end
    for taxonomy, tag, uom, accn, item in entries:
        qtrs = qtrs_of(item.get("start"), item["end"])
        if qtrs is None:
            continue
        end = date.fromisoformat(item["end"])
        key = (accn, tag, taxonomy, end, qtrs, uom)
        value = Decimal(str(item["val"])).quantize(_VALUE_STEP)
        if key in raw and raw[key].value is not None and raw[key].value <= value:  # type: ignore[operator]
            continue  # one row per natural key; the smaller value wins, so the pick is stable
        raw[key] = FactInput(
            cik=cik,
            adsh=accn,
            tag=tag,
            taxonomy=taxonomy,
            uom=uom,
            qtrs=qtrs,
            period_end=end,
            value=value,
            form=item["form"],
            filed=date.fromisoformat(item["filed"]),
            fye_mmdd=fye_mmdd,
            sub_fy=int(item["fy"]) if item.get("fy") is not None else None,
            sub_period=report_dates.get(accn) or latest_end[accn],
        )
    return list(raw.values())


@dataclass(frozen=True)
class Version:
    """One candidate row of `curated.facts` before version selection."""

    fiscal: FiscalFact
    key: int
    id: int
    parent_ids: tuple[int, int] | None
    nine_month_accession: str | None

    @property
    def accession(self) -> str:
        return self.fiscal.fact.adsh


def versions_of(facts: Iterable[FactInput]) -> list[Version]:
    out: list[Version] = []
    for ff in derive_fiscal(list(facts)):
        f = ff.fact
        key = fact_key(f.cik, f.tag, f.taxonomy, f.period_end, f.qtrs, f.uom)
        if ff.derived_from is None:
            out.append(Version(ff, key, fact_id(key, f.adsh), None, None))
            continue
        (fy_end, fy_qtrs, fy_adsh), (nm_end, nm_qtrs, nm_adsh) = ff.derived_from
        parents = tuple(
            fact_id(fact_key(f.cik, f.tag, f.taxonomy, end, q, f.uom), adsh)
            for end, q, adsh in ((fy_end, fy_qtrs, fy_adsh), (nm_end, nm_qtrs, nm_adsh))
        )
        out.append(
            Version(ff, key, fact_id(key, f.adsh, nm_adsh), parents, nm_adsh)  # type: ignore[arg-type]
        )
    return out


def select(versions: list[Version]) -> tuple[list[dict[str, Any]], dict[int, set[int]]]:
    """Rows of `curated.facts` for these versions, and every candidate fact_id per fact_key."""
    by_id = {v.id: v for v in versions}
    candidates: dict[int, set[int]] = defaultdict(set)
    reference = []
    for v in versions:
        candidates[v.key].add(v.id)
        f = v.fiscal.fact
        reference.append(
            FactVersion(
                fact_key=v.key,
                fact_id=v.id,
                period_end=f.period_end,
                value=f.value,
                accession=f.adsh,
                form=f.form,
                filed=f.filed,
                is_amendment=f.form.endswith("/A"),
                filing_period=f.sub_period,
            )
        )
    rows = []
    for sel in select_versions_ref(reference):
        v = by_id[sel.version.fact_id]
        f, ff = v.fiscal.fact, v.fiscal
        rows.append(
            {
                "fact_id": v.id,
                "fact_key": v.key,
                "cik": f.cik,
                "tag": f.tag,
                "taxonomy": f.taxonomy,
                "is_custom": False,
                "uom": f.uom,
                "qtrs": f.qtrs,
                "period_start": ff.period_start,
                "period_end": f.period_end,
                "fiscal_year": ff.fiscal_year,
                "fiscal_period": ff.fiscal_period,
                "calendar_frame": ff.calendar_frame,
                "value": f.value,
                "accession": f.adsh,
                "form": f.form,
                "filed": f.filed,
                "is_latest": sel.is_latest,
                "is_original": sel.is_original,
                "n_versions": sel.n_versions,
                "is_restated": sel.is_restated,
                "dq_flags": list(ff.dq_flags),
                "derived_from": list(v.parent_ids) if v.parent_ids else None,
                "anomaly_score": None,
            }
        )
    return rows, candidates


@dataclass
class CompanyResult:
    cik: int
    rows: dict[str, list[dict[str, Any]]]  # new accession -> rows to upsert (all taxonomies)
    deletes: dict[str, list[int]]  # new accession -> fact_ids to delete
    years: set[int]
    missing: set[str]  # new accessions with no facts in companyfacts


def company_facts(
    cik: int,
    doc: Mapping[str, Any],
    fye_mmdd: str,
    new_accessions: Mapping[str, date | None],
) -> CompanyResult:
    """The rows and deletes for `new_accessions` (accession -> its reportDate if known)."""
    report_dates = {a: d for a, d in new_accessions.items() if d is not None}
    versions = versions_of(fact_inputs(cik, doc, fye_mmdd, report_dates))
    rows, candidates = select(versions)
    by_key: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_key[r["fact_key"]].append(r)
    new = set(new_accessions)
    touched: dict[str, set[int]] = defaultdict(set)
    for v in versions:
        for accession in new & {v.accession, v.nine_month_accession}:
            touched[str(accession)].add(v.key)
    all_keys = {k for keys in touched.values() for k in keys}
    years = {v.fiscal.fiscal_year for v in versions if v.key in all_keys}
    result = CompanyResult(cik, {}, {}, years, set())
    for accession in new_accessions:
        keys = touched.get(accession, set())
        if not keys:
            result.missing.add(accession)
        selected = [r for k in sorted(keys) for r in by_key[k]]
        kept = {r["fact_id"] for r in selected}
        result.rows[accession] = selected
        result.deletes[accession] = sorted({i for k in keys for i in candidates[k]} - kept)
    return result


def served(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The serving export's filter: taxonomy and unit allow-lists (latest or original always)."""
    return [
        r
        for r in rows
        if r["taxonomy"] in SERVED_TAXONOMIES
        and r["uom"] in SERVED_UOMS
        and (r["is_latest"] or r["is_original"])
    ]


def run_companyfacts(
    day: date,
    *,
    storage: Storage,
    lake: Lake,
    client: SecClient,
    sqs: Any,
    serving_loads_url: str,
    fetch_doc: Callable[[SecClient, int], bytes] | None = None,
    now: datetime | None = None,
    gave_up_after_days: int = 3,
) -> dict[str, Any]:
    now = now or utcnow()
    manifest = storage.get_model(manifest_key(day), DayManifest)
    if manifest is None:
        raise FileNotFoundError(f"no manifest for {day}")
    fetch = fetch_doc or (lambda c, cik: c.get(COMPANYFACTS_URL.format(cik=cik)))
    by_cik: dict[int, list[ManifestEntry]] = defaultdict(list)
    for e in manifest.filings:
        by_cik[e.cik].append(e)

    all_rows: list[dict[str, Any]] = []
    all_deletes: set[int] = set()
    years: set[int] = set()
    per_accession: dict[str, tuple[ManifestEntry, list[dict[str, Any]], list[int], bool]] = {}
    for cik, entries in sorted(by_cik.items()):
        fye = next((e.fye_mmdd for e in entries if e.fye_mmdd), None)
        doc: dict[str, Any] | None = None
        if fye:
            try:
                doc = parse_companyfacts(fetch(client, cik))
            except SecRequestError as exc:
                if exc.status_code != 404:
                    raise
        if doc is None:
            for e in entries:
                per_accession[e.accession] = (e, [], [], True)
            continue
        result = company_facts(cik, doc, fye, {e.accession: e.period_of_report for e in entries})
        for e in entries:
            rows = result.rows[e.accession]
            all_rows += rows
            all_deletes |= set(result.deletes[e.accession])
            per_accession[e.accession] = (
                e,
                rows,
                result.deletes[e.accession],
                e.accession in result.missing,
            )
        years |= result.years

    unique = {r["fact_id"]: r for r in all_rows}
    lake.replace_facts(list(unique.values()), all_deletes, years)

    for accession, (entry, rows, deletes, missing) in sorted(per_accession.items()):
        out_rows = served(rows)
        uri, n = write_facts_delta(storage, day, accession, out_rows, deletes)
        record = update_record(storage, new_record(entry, day), facts_missing=missing)
        send_delta(
            sqs,
            serving_loads_url,
            DeltaMessage(
                kind="facts",
                day=day,
                accession=accession,
                cik=entry.cik,
                form=entry.form,
                delta_uri=uri,
                n_upserts=n,
                n_deletes=len(deletes),
                expected_kinds=expected_kinds(entry.form),
                accepted_at=record.accepted_at,
                processed_at=record.processed_at,
                merged_at=record.merged_at,
                facts_missing=missing,
            ),
        )

    expected = {e.accession for e in manifest.filings}
    staged = accessions_with(storage, day, META) & expected
    failed = (accessions_with(storage, day, FAILED) & expected) - staged
    storage.put_model(
        done_key(day),
        DoneMarker(
            day=day,
            completed_at=now,
            n_filings=len(expected),
            n_failed=len(failed),
            n_skipped=len(manifest.skipped),
            complete=not manifest.skipped
            # skipped filings may still appear: look again until the day is old enough
            or (now.date() - day).days >= gave_up_after_days,
        ),
    )
    return {
        "day": day.isoformat(),
        "ciks": len(by_cik),
        "facts_upserted": len(unique),
        "facts_deleted": len(all_deletes),
        "facts_missing": sorted(a for a, v in per_accession.items() if v[3]),
    }
