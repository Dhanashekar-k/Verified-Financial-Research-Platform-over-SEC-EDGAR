"""Generation context: the value book plus company naming helpers, shared by every family."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from eval.gen.analyst.book import ValueBook
from eval.gen.analyst.core import SEED, normalize_question
from eval.gen.analyst.gold_numbers import make_number
from eval.gen.analyst.source import CompanyInfo, FactSource
from eval.gen.make_numeric_set import Value
from eval.schemas import AnalystNumber, Entity

_SUFFIX = {"inc", "corp", "corporation", "co", "company", "ltd", "plc", "llc", "the"}


def aliases_for(c: CompanyInfo) -> list[str]:
    """Lower-case names a scorer looks for in an answer: full name, name without legal suffix
    and leading "the", and the ticker when it has three or more letters."""
    words = normalize_question(c.name).split()
    out = [" ".join(words)]
    core = [w for w in words if w not in _SUFFIX]
    if core:
        out.append(" ".join(core))
    if c.ticker and len(c.ticker) >= 3:
        out.append(c.ticker.lower())
    for a in c.aliases:
        n = normalize_question(a)
        if n:
            out.append(n)
    return list(dict.fromkeys(a for a in out if a))


@dataclass
class Ctx:
    book: ValueBook
    source: FactSource
    seed: int = SEED
    _entities: dict[int, Entity] = field(default_factory=dict)

    def name(self, cik: int) -> str:
        c = self.book.companies.get(cik)
        return c.name if c else f"CIK {cik}"

    def division(self, cik: int) -> str:
        return self.book.division_of(cik)

    def entity(self, cik: int) -> Entity:
        if cik not in self._entities:
            c = self.book.companies.get(cik)
            self._entities[cik] = Entity(
                cik=cik, name=self.name(cik), aliases=aliases_for(c) if c else []
            )
        return self._entities[cik]

    def number(self, label: str, value: Decimal, unit: str) -> AnalystNumber:
        return make_number(label, value, unit)


def value_facts(*values: Value) -> tuple:
    facts = []
    for v in values:
        facts += ValueBook.facts_of(v)
    return tuple(dict.fromkeys(facts))


def when(metric: str, fy: int, fp: str = "FY") -> str:
    """ "in fiscal year 2023" for a flow, "at the end of fiscal year 2023" for a balance."""
    from eval.gen.analyst.core import per
    from eval.gen.analyst.metrics import METRICS

    if METRICS[metric].period_type == "instant":
        return f"at {per(fy, fp, instant=True)}"
    return f"in {per(fy, fp)}"


def lower_label(label: str) -> str:
    return label if label[:2].isupper() else label[0].lower() + label[1:]
