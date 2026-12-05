"""The admitted values: every number a gold row may start from.

Pipeline (05_eval_design.md rules 2 to 4 and "Revenue (Path B)"):
1. facts for the generator's own tag chains, from the ``FactSource``;
2. ``numeric_policy`` screening and the as-filed version policy (via ``build_values``);
3. multi-tag metrics through ``revenue_resolver`` in AGREEMENT-ONLY mode: a value is admitted when
   one candidate exists, the candidates agree, or exactly one is on the income statement;
4. the FACE-STATEMENT rule: every input tag must be on a primary statement (BS, IS, CF) of the
   filing that carries the fact. An accession unknown to FSDS ``pre`` fails (fail closed);
5. Q4 = fiscal year minus nine months, computed here from the FY and 9M facts.
The second-source check (SEC companyfacts) runs later, on the selected items only.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Literal

from eval.gen.analyst.metrics import FACE_STATEMENTS, METRICS
from eval.gen.analyst.source import CompanyInfo, FactSource
from eval.gen.catalog_review import MetricDef
from eval.gen.make_numeric_set import Value, build_values
from eval.gen.numeric_policy import TAXONOMY, Fact, Versioned, select_versions

LOAD_MIN_FY = 2019  # one year before the first reported year, for averages and changes
MIN_FY = 2020
MAX_FY = 2025
AGREEMENT_ONLY = frozenset(
    {"single_candidate", "candidates_agree", "presented_on_income_statement"}
)
Key = tuple[str, int, int, str]  # (metric, cik, fiscal_year, fiscal_period)
DATE_SLACK = timedelta(days=7)


def metric_catalog() -> dict[str, MetricDef]:
    return {
        n: MetricDef(
            label=m.label,
            unit=m.unit,  # type: ignore[arg-type]
            period_type=m.period_type,  # type: ignore[arg-type]
            tags=list(m.tags),
        )
        for n, m in METRICS.items()
    }


def all_tags() -> list[str]:
    return sorted({t for m in METRICS.values() for t in m.tags})


@dataclass
class ValueBook:
    values: dict[Key, Value] = field(default_factory=dict)
    drops: Counter[str] = field(default_factory=Counter)
    restated_unusable: set[Key] = field(default_factory=set)
    companies: dict[int, CompanyInfo] = field(default_factory=dict)
    _years: dict[tuple[str, int], list[int]] = field(default_factory=dict)

    def get(self, metric: str, cik: int, fy: int, fp: str = "FY") -> Value | None:
        return self.values.get((metric, cik, fy, fp))

    def years(self, metric: str, cik: int) -> list[int]:
        """Fiscal years with an admitted FY value, ascending."""
        if not self._years:
            tmp: dict[tuple[str, int], list[int]] = defaultdict(list)
            for m, c, y, p in self.values:
                if p == "FY":
                    tmp[(m, c)].append(y)
            self._years = {k: sorted(v) for k, v in tmp.items()}
        return self._years.get((metric, cik), [])

    def ciks(self) -> list[int]:
        return sorted({k[1] for k in self.values})

    @staticmethod
    def facts_of(v: Value) -> list[Fact]:
        """Every fact the value rests on, including the later (restated) version when one is
        carried, so the second-source check covers both."""
        out: list[Fact] = []
        for ver in v.inputs:
            out.append(ver.fact)
            if ver.other is not None:
                out.append(ver.other)
        return out

    def division_of(self, cik: int) -> str:
        from eval.gen.draft_narrative import sic_division

        c = self.companies.get(cik)
        return sic_division(c.sic if c else None)


def _face_ok(ver: Versioned, face: dict[str, frozenset[str]]) -> tuple[bool, str]:
    for f in (ver.fact,):
        if f.accession not in face:
            return False, "face_unknown_filing"
        if f.tag not in face[f.accession]:
            return False, "not_on_primary_statement"
    return True, ""


def _other_face_ok(ver: Versioned, face: dict[str, frozenset[str]]) -> bool:
    o = ver.other
    return o is None or (o.accession in face and o.tag in face[o.accession])


def _nine_month(facts: Iterable[Fact]) -> dict[tuple[int, str, int], Versioned]:
    groups: dict[tuple[int, str, int], list[Fact]] = defaultdict(list)
    for f in facts:
        if f.fiscal_period == "9M" and f.qtrs == 3 and f.taxonomy == TAXONOMY and f.uom == "USD":
            groups[(f.cik, f.tag, f.fiscal_year)].append(f)
    out: dict[tuple[int, str, int], Versioned] = {}
    for key, rows in groups.items():
        picks = select_versions(rows)
        if len(picks) == 1:  # one 9M period per (company, tag, year); anything else is ambiguous
            out[key] = picks[0]
    return out


def build_book(source: FactSource, *, min_fy: int = LOAD_MIN_FY, max_fy: int = MAX_FY) -> ValueBook:
    catalog = metric_catalog()
    facts = [f for f in source.facts(all_tags(), min_fy) if f.fiscal_year <= max_fy]
    book = ValueBook(companies={c.cik: c for c in source.companies()})
    table = build_values(
        catalog,
        set(catalog),
        facts,
        presentation=lambda accs: source.statement_tags(accs, ("IS",)),
    )
    for a in table.abstentions:
        book.drops[f"resolver:{a.reason}"] += 1
    admitted: dict[Key, Value] = {}
    for (m, c, y, p), v in table.values.items():
        if v.resolution not in AGREEMENT_ONLY:
            book.drops[f"not_agreement_only:{v.resolution}"] += 1
            continue
        admitted[(m, c, y, p)] = v
    nine = _nine_month(facts)
    accessions = {f.accession for v in admitted.values() for f in ValueBook.facts_of(v)} | {
        n.fact.accession for n in nine.values()
    }
    face = source.statement_tags(accessions, FACE_STATEMENTS)
    for key, v in admitted.items():
        ok, why = _face_ok(v.inputs[0], face)
        if not ok:
            book.drops[why] += 1
            continue
        if not _other_face_ok(v.inputs[0], face):
            book.restated_unusable.add(key)
        book.values[key] = v
    # Q4 = FY - 9M, duration metrics, same tag, aligned periods, both on a face statement
    for (m, c, y, p), fy in list(book.values.items()):
        if p != "FY" or METRICS[m].period_type != "duration" or METRICS[m].unit != "USD":
            continue
        fyv = fy.inputs[0]
        nv = nine.get((c, fyv.fact.tag, y))
        if nv is None:
            continue
        ok, _ = _face_ok(nv, face)
        s0, s1 = fyv.fact.period_start, nv.fact.period_start
        if not ok or s0 is None or s1 is None or abs(s0 - s1) > DATE_SLACK:
            book.drops["q4_parents_rejected"] += 1
            continue
        gap = (fyv.fact.period_end - nv.fact.period_end).days
        if not 60 <= gap <= 120:
            book.drops["q4_period_misaligned"] += 1
            continue
        book.values[(m, c, y, "Q4")] = Value(
            m,
            c,
            y,
            "Q4",
            fyv.value - nv.value,
            fy.unit,
            fyv.fact.period_end,
            "derived",
            (fyv, nv),
            "fy_minus_9m",
        )
    return book


def restated_pair(book: ValueBook, v: Value) -> tuple[Decimal, Decimal] | None:
    """(as_filed, latest) when the value was restated, its later version is on a face
    statement, and the two differ materially; else None."""
    from eval.gen.numeric_policy import agree

    key = (v.metric, v.cik, v.fiscal_year, v.fiscal_period)
    if key in book.restated_unusable or v.kind != "reported" or v.resolution not in AGREEMENT_ONLY:
        return None
    latest = v.inputs[0].latest_value
    if latest is None or agree(v.value, latest, v.unit):
        return None
    return v.value, latest


Policy = Literal["as_filed"]
