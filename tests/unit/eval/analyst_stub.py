"""Stub data for the analyst_v2 generator tests: obviously fake companies and numbers.

160 "Fakeco" companies over eight SIC divisions, fiscal years 2019 to 2025, every metric of the
generator's table as an annual fact, Q1 to Q3 facts, nine-month facts, a few restated facts, FSDS
``pre`` rows for every accession and a matching fake SEC companyfacts document. Nothing here is a
real figure.
"""

from __future__ import annotations

import hashlib
from datetime import date
from decimal import Decimal
from typing import Any

from eval.gen.analyst.metrics import METRICS
from eval.gen.analyst.source import CompanyInfo, InMemoryFactSource
from eval.gen.numeric_policy import Fact

SICS = (2000, 6000, 7000, 5300, 4500, 1300, 5000, 1500)
SCALE = {  # fake magnitudes in USD
    "revenue": 9e9,
    "cost_of_revenue": 5e9,
    "gross_profit": 4e9,
    "operating_income": 1.5e9,
    "net_income": 1e9,
    "interest_expense": 2e8,
    "r_and_d": 6e8,
    "sga": 1.2e9,
    "income_tax": 3e8,
    "eps_diluted": 5,
    "total_assets": 2e10,
    "current_assets": 6e9,
    "current_liabilities": 4e9,
    "total_liabilities": 1.2e10,
    "inventory": 1.5e9,
    "receivables": 1.1e9,
    "stockholders_equity": 8e9,
    "cash": 2e9,
    "current_debt": 5e8,
    "long_term_debt": 4e9,
    "operating_cash_flow": 2e9,
    "capex": 7e8,
    "dividends_paid": 4e8,
}
NO_INVENTORY_DIVISIONS = {6000, 7000}  # their companies never report inventory


def _h(*parts: object) -> float:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


WORDS_A = ("Alder", "Birch", "Cedar", "Dune", "Ember", "Fjord", "Grove", "Harbor", "Iris", "Juno")
WORDS_B = ("Anvil", "Beacon", "Cobalt", "Delta", "Echo", "Forge", "Glacier", "Helix")
WORDS_C = ("Labs", "Works", "Group", "Systems", "Partners", "Dynamics", "Industries", "Capital")


def companies(n: int = 160) -> list[CompanyInfo]:
    out = []
    for i in range(n):
        out.append(
            CompanyInfo(
                1000 + i,
                f"Fakeco {WORDS_A[i % 10]} {WORDS_B[(i // 10) % 8]} {WORDS_C[(i // 3) % 8]} Inc.",
                f"FK{i:02d}X",
                SICS[i % len(SICS)],
                "0131" if i % 9 == 0 else "1231",
            )
        )
    return out


def _value(metric: str, cik: int, year: int) -> Decimal:
    growth = (1 + 0.15 * (_h("g", metric, cik, year) - 0.45)) if year > 2019 else 1
    level = 1 + _h("lvl", metric, cik)  # companies differ by a factor of up to 2
    drift = 1 + 0.04 * (year - 2019) * (1 if _h("trend", cik) > 0.3 else -1)
    return Decimal(str(round(SCALE[metric] * level * drift * growth, 2)))


def build(n: int = 160, years: range = range(2019, 2026)) -> InMemoryFactSource:
    cos = companies(n)
    facts: list[Fact] = []
    pre: dict[str, dict[str, set[str]]] = {}
    nid = 0

    def add(
        cik,
        m,
        year,
        fp,
        qtrs,
        start,
        end,
        form,
        acc,
        filed,
        value,
        *,
        orig,
        latest,
        rest,
        derived=None,
    ):
        nonlocal nid
        nid += 1
        uom = "USD" if m.unit.startswith("USD") else m.unit
        facts.append(
            Fact(
                nid,
                cik,
                m.tags[0],
                "us-gaap",
                uom,
                qtrs,
                start,
                end,
                year,
                fp,
                value,
                acc,
                form,
                filed,
                latest,
                orig,
                rest,
                derived,
            )
        )
        pre.setdefault(acc, {"BS": set(), "IS": set(), "CF": set()})[m.stmt].add(m.tags[0])

    for co in cos:
        for m in METRICS.values():
            if m.name == "inventory" and co.sic in NO_INVENTORY_DIVISIONS:
                continue
            for y in years:
                v = _value(m.name, co.cik, y)
                acc = f"{co.cik:010d}-{y % 100:02d}-000001"
                fy_end = date(y, 12, 31)
                dur = m.period_type == "duration"
                restated = m.name == "revenue" and _h("rs", co.cik, y) > 0.8 and y < 2025
                if restated:
                    acc2 = f"{co.cik:010d}-{(y + 1) % 100:02d}-000009"
                    add(
                        co.cik,
                        m,
                        y,
                        "FY",
                        4 if dur else 0,
                        date(y, 1, 1) if dur else None,
                        fy_end,
                        "10-K",
                        acc,
                        date(y + 1, 2, 15),
                        v,
                        orig=True,
                        latest=False,
                        rest=True,
                    )
                    add(
                        co.cik,
                        m,
                        y,
                        "FY",
                        4 if dur else 0,
                        date(y, 1, 1) if dur else None,
                        fy_end,
                        "10-K",
                        acc2,
                        date(y + 2, 2, 15),
                        v * Decimal("1.2"),
                        orig=False,
                        latest=True,
                        rest=True,
                    )
                    pre.setdefault(acc2, {"BS": set(), "IS": set(), "CF": set()})["IS"].add(
                        m.tags[0]
                    )
                else:
                    add(
                        co.cik,
                        m,
                        y,
                        "FY",
                        4 if dur else 0,
                        date(y, 1, 1) if dur else None,
                        fy_end,
                        "10-K",
                        acc,
                        date(y + 1, 2, 15),
                        v,
                        orig=True,
                        latest=True,
                        rest=False,
                    )
                for qi, (qs, qe) in enumerate(
                    [((1, 1), (3, 31)), ((4, 1), (6, 30)), ((7, 1), (9, 30))], 1
                ):
                    qacc = f"{co.cik:010d}-{y % 100:02d}-1000{qi}"
                    qv = (v / 4).quantize(Decimal("0.01"))
                    add(
                        co.cik,
                        m,
                        y,
                        f"Q{qi}",
                        1 if dur else 0,
                        date(y, *qs) if dur else None,
                        date(y, *qe),
                        "10-Q",
                        qacc,
                        date(y, qe[0] + 1, 15),
                        qv,
                        orig=True,
                        latest=True,
                        rest=False,
                    )
                if dur and m.unit == "USD":
                    nacc = f"{co.cik:010d}-{y % 100:02d}-10003"
                    add(
                        co.cik,
                        m,
                        y,
                        "9M",
                        3,
                        date(y, 1, 1),
                        date(y, 9, 30),
                        "10-Q",
                        nacc,
                        date(y, 10, 15),
                        (v * Decimal("0.7")).quantize(Decimal("0.01")),
                        orig=True,
                        latest=True,
                        rest=False,
                    )
    return InMemoryFactSource(facts, cos, pre)


def companyfacts_for(src: InMemoryFactSource, corrupt: set[int] | None = None):
    """A fake SEC companyfacts function built from the same facts (one tag family per company);
    ``corrupt`` lists fact ids whose value is changed so the second-source check mismatches."""
    corrupt = corrupt or set()
    docs: dict[int, dict[str, Any]] = {}
    for f in src.fact_rows:
        uom = "USD/shares" if f.tag == "EarningsPerShareDiluted" else f.uom
        e = {
            "accn": f.accession,
            "end": f.period_end.isoformat(),
            "val": float(f.value) + (1 if f.fact_id in corrupt else 0),
        }
        if f.qtrs and f.period_start:
            e["start"] = f.period_start.isoformat()
        docs.setdefault(f.cik, {"facts": {"us-gaap": {}}})["facts"]["us-gaap"].setdefault(
            f.tag, {"units": {}}
        )["units"].setdefault(uom, []).append(e)

    def get(cik: int) -> dict[str, Any] | None:
        return docs.get(cik)

    return get
