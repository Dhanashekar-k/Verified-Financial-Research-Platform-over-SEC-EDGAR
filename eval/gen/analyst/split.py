"""The frozen, company-disjoint dev/test split (05_eval_design.md rule 8).

Stratified by subtype and SIC division, seed 13, dev fraction 0.3. All items of one primary
company land in the same split, so company aliases tuned on dev cannot reach test. Companies with
a person-written question are forced into test. The output has the shape of
``eval/sets/splits.json`` (``{seed, dev_fraction, sets: {analyst_a: {dev, test}, ...}}``), so
``eval.splits.ids_for`` reads it.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from eval.gen.analyst.core import stable_int
from eval.gen.analyst.rows import set_name
from eval.schemas import AnalystConversation, AnalystRow

SEED = 13
DEV_FRACTION = 0.3


@dataclass(frozen=True)
class SplitItem:
    id: str
    company: str  # the primary company (or the name for F2)
    subtype: str
    division: str
    set: str
    forced_test: bool = False


def split_item(item: AnalystRow | AnalystConversation) -> SplitItem:
    company = str(item.ciks[0]) if item.ciks else f"name:{_subject(item)}"
    return SplitItem(
        id=item.id,
        company=company,
        subtype=item.subtype,
        division=item.sic_division,
        set=set_name(item.family),
        forced_test=item.author != "generator",
    )


def _subject(item: AnalystRow | AnalystConversation) -> str:
    gold = getattr(item, "gold", None)
    return str(getattr(gold, "subject", "") or item.id)


def split(
    items: Iterable[SplitItem], *, seed: int = SEED, dev_fraction: float = DEV_FRACTION
) -> dict[str, Any]:
    """Greedy company assignment: each company (seeded order) goes to dev when that moves the
    per-subtype and per-division dev counts closer to their targets."""
    items = list(items)
    by_company: dict[str, list[SplitItem]] = defaultdict(list)
    for it in items:
        by_company[it.company].append(it)
    totals_sub = Counter(it.subtype for it in items)
    totals_div = Counter(it.division for it in items)
    target = {("s", k): v * dev_fraction for k, v in totals_sub.items()}
    target |= {("d", k): v * dev_fraction for k, v in totals_div.items()}
    have: Counter[tuple[str, str]] = Counter()
    forced = {c for c, its in by_company.items() if any(i.forced_test for i in its)}
    assign: dict[str, str] = dict.fromkeys(forced, "test")
    for company in sorted(by_company, key=lambda c: stable_int("split", c, seed)):
        if company in assign:
            continue
        add: Counter[tuple[str, str]] = Counter()
        for it in by_company[company]:
            add[("s", it.subtype)] += 1
            add[("d", it.division)] += 1

        def loss(extra: Counter[tuple[str, str]]) -> float:
            return sum((have[k] + extra[k] - t) ** 2 for k, t in target.items())

        take_dev = loss(add) < loss(Counter())
        assign[company] = "dev" if take_dev else "test"
        if take_dev:
            have.update(add)
    sets: dict[str, dict[str, list[str]]] = {}
    for it in items:
        sets.setdefault(it.set, {"dev": [], "test": []})[assign[it.company]].append(it.id)
    for s in sets.values():
        s["dev"].sort()
        s["test"].sort()
    return {"seed": seed, "dev_fraction": dev_fraction, "sets": dict(sorted(sets.items()))}


def company_disjoint(splits: dict[str, Any], items: Iterable[SplitItem]) -> bool:
    where = {i: sp for s in splits["sets"].values() for sp in ("dev", "test") for i in s[sp]}
    seen: dict[str, str] = {}
    for it in items:
        sp = where[it.id]
        if seen.setdefault(it.company, sp) != sp:
            return False
    return True
