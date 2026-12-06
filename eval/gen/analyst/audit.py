"""Apply the total-for-the-concept rule (``totals.py``, ADR-092) to a ``ValueBook``.

``audit_book`` returns a NEW book in which

- every FY ``current_debt`` value is the company's total current debt (a sum of the parts the
  filer prints, or the chain's line when it is the only one), or is gone when the total is not
  established;
- FY ``cost_of_revenue``, ``long_term_debt`` and ``dividends_paid`` values whose line is only a part
  (an activity, a second cost line, a second debt line, another class of holder)
  are gone;
- everything else, including every non-FY value, is the same object as before.

The generator draws from the OLD book and then fixes or replaces only the picks whose content
differs under the NEW one (``make_analyst_set``), so no other row moves.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from typing import Any

from eval.gen.analyst.book import LOAD_MIN_FY, ValueBook
from eval.gen.analyst.source import FactSource, StatementLine
from eval.gen.analyst.totals import (
    AUDIT_FACT_TAGS,
    cost_line_is_total,
    current_debt_total,
    dividend_line_is_common,
    long_term_debt_is_total,
    second_cost_line,
)
from eval.gen.make_numeric_set import Value
from eval.gen.numeric_policy import Fact, Versioned

AUDITED = ("current_debt", "cost_of_revenue", "long_term_debt", "dividends_paid")
Key = tuple[str, int, int, str]


@dataclass
class AuditLog:
    """What the audit did, by metric: kept, corrected (current debt became a sum) or removed."""

    entries: dict[Key, dict[str, Any]] = field(default_factory=dict)

    def count(self) -> dict[str, dict[str, int]]:
        out: dict[str, Counter[str]] = defaultdict(Counter)
        for (metric, *_), e in self.entries.items():
            out[metric][e["action"] if e["action"] != "removed" else f"removed:{e['reason']}"] += 1
        return {m: dict(c) for m, c in sorted(out.items())}


def _label_of(lines: Sequence[StatementLine], tag: str, stmt: str) -> str:
    return next((ln.label for ln in lines if ln.tag == tag and ln.stmt == stmt), "")


def _parts_index(
    facts: Sequence[Fact], accessions: set[str]
) -> dict[tuple[str, date], dict[str, Fact]]:
    """(accession, period end) -> tag -> the one fact (instant, USD). Conflicting duplicates are
    left out, so a part with two different values counts as missing."""
    seen: dict[tuple[str, date, str], list[Fact]] = defaultdict(list)
    for f in facts:
        if f.accession in accessions and f.uom == "USD" and f.qtrs == 0:
            seen[(f.accession, f.period_end, f.tag)].append(f)
    out: dict[tuple[str, date], dict[str, Fact]] = defaultdict(dict)
    for (acc, end, tag), fs in seen.items():
        if len({f.value for f in fs}) == 1:
            out[(acc, end)][tag] = min(fs, key=lambda f: f.fact_id)
    return out


def _sum_value(v: Value, parts: tuple[Fact, ...], total: Decimal) -> Value:
    return replace(
        v,
        value=total,
        kind="derived",
        inputs=tuple(Versioned(p, None, "as_filed") for p in parts),
        resolution="face_total_sum",
    )


def audit_book(
    book: ValueBook, source: FactSource, *, min_fy: int = LOAD_MIN_FY
) -> tuple[ValueBook, AuditLog]:
    keys = [k for k in book.values if k[3] == "FY" and k[0] in AUDITED]
    accessions = {book.values[k].inputs[0].fact.accession for k in keys}
    lines = source.statement_lines(accessions, ("BS", "IS", "CF"))
    parts = _parts_index(source.facts(list(AUDIT_FACT_TAGS), min_fy), accessions)
    log = AuditLog()
    values = dict(book.values)

    def remove(k: Key, reason: str) -> None:
        values.pop(k, None)
        log.entries[k] = {"action": "removed", "reason": reason}

    for k in sorted(keys):
        metric, cik, fy, _ = k
        v = book.values[k]
        chain = v.inputs[0].fact
        face = lines.get(chain.accession)
        if face is None:
            remove(k, "face_lines_unknown")
            continue
        if metric == "current_debt":
            at_end = {**parts.get((chain.accession, chain.period_end), {}), chain.tag: chain}
            t = current_debt_total(face, at_end, chain)
            if not t.ok:
                remove(k, t.status)
            elif t.value == v.value and t.parts == (chain,):
                log.entries[k] = {"action": "kept", "reason": t.status}
            else:
                assert t.value is not None
                values[k] = _sum_value(v, t.parts, t.value)
                log.entries[k] = {
                    "action": "corrected",
                    "reason": t.status,
                    "was": str(v.value),
                    "now": str(t.value),
                    "tags": [p.tag for p in t.parts],
                }
        elif metric == "cost_of_revenue":
            rev = book.values.get(("revenue", cik, fy, "FY"))
            ok, why = cost_line_is_total(
                _label_of(face, chain.tag, "IS"), v.value, rev.value if rev else None
            )
            if ok and second_cost_line(face, chain.tag):
                ok, why = False, "second_cost_line_on_face"
            if ok:
                log.entries[k] = {"action": "kept", "reason": ""}
            else:
                remove(k, why)
        elif metric == "long_term_debt":
            if long_term_debt_is_total(face, chain.tag):
                log.entries[k] = {"action": "kept", "reason": ""}
            else:
                remove(k, "second_debt_line_on_face")
        elif metric == "dividends_paid":
            if dividend_line_is_common(_label_of(face, chain.tag, "CF")):
                log.entries[k] = {"action": "kept", "reason": ""}
            else:
                remove(k, "dividend_to_another_class_of_holder")
    out = ValueBook(
        values=values,
        drops=Counter(book.drops),
        restated_unusable=set(book.restated_unusable),
        companies=book.companies,
    )
    return out, log
