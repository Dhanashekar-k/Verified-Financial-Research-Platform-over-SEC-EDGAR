"""Generation context: the value book plus company naming helpers, shared by every family."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from eval.gen.analyst.book import ValueBook
from eval.gen.analyst.core import SEED, normalize_question, stable_int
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
    forced_test: set[str] = field(default_factory=set)  # company keys held in test (written)
    _dev: set[str] = field(default_factory=set)
    _dev_stamp: tuple[int, int] | None = None
    drops: Counter[str] = field(default_factory=Counter)  # candidates a family refused, by reason
    sides_from: Ctx | None = None  # take every split side from this context (see ``with_book``)

    def with_book(self, book: ValueBook) -> Ctx:
        """A context over another book that keeps this one's split sides, so a company stays on the
        side it was drawn on even when the new book has fewer companies (ADR-092)."""
        return Ctx(book, self.source, self.seed, sides_from=self)

    def side(self, key: int | str) -> str:
        """The split side of a company (key: CIK or ``name:...``), fixed before any pick.

        Inside each SIC division the 30% of companies with the smallest seeded hash are dev (so the
        division stratification holds at the company level); a company held in test (a written
        question) is test; a name key (F2) is on the hash alone."""
        if self.sides_from is not None:
            return self.sides_from.side(key)
        from eval.gen.analyst.split import side_of

        k = str(key)
        if k in self.forced_test:
            return "test"
        if not k.isdigit():
            return side_of(k)
        stamp = (len(self.forced_test), len(self.book.values))
        if self._dev_stamp != stamp:
            by_div: dict[str, list[str]] = defaultdict(list)
            for cik in self.book.ciks():
                if str(cik) not in self.forced_test:
                    by_div[self.division(cik)].append(str(cik))
            self._dev = set()
            for keys in by_div.values():
                keys.sort(key=lambda x: stable_int("side", SEED, x))
                self._dev |= set(keys[: round(0.3 * len(keys))])
            self._dev_stamp = stamp
        return "dev" if k in self._dev else "test"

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


def when(metric: str, fy: int, fp: str = "FY", cik: int | None = None) -> str:
    """ "in fiscal year 2023" for a flow, "at the end of fiscal year 2023" for a balance."""
    from eval.gen.analyst.core import per
    from eval.gen.analyst.metrics import METRICS

    if METRICS[metric].period_type == "instant":
        return f"at {per(fy, fp, instant=True, cik=cik)}"
    return f"in {per(fy, fp, cik=cik)}"


def lower_label(label: str) -> str:
    return label if label[:2].isupper() else label[0].lower() + label[1:]
