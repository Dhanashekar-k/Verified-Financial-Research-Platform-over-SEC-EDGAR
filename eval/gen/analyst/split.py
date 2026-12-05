"""The frozen, company-disjoint dev/test split (05_eval_design.md rule 8).

Stratified by subtype and SIC division, seed 13, dev fraction 0.3. Items are CONNECTED through
every company they name (a D2 ranking of A, B and C and another of C, D and E are one unit), so
all items of one component land in the same split and no company, primary or not, appears on both
sides. Companies with a person-written question are forced into test. The output has the shape of
``eval/sets/splits.json`` (``{seed, dev_fraction, sets: {analyst_a: {dev, test}, ...}}``), so
``eval.splits.ids_for`` reads it.

``side_of`` is how the GENERATOR keeps components small: it decides each company's side from a
seeded hash before picking, and only builds multi-company items from companies on one side, so
the components are already single-sided and ``split`` simply honours them (``preassigned``).
Without ``preassigned`` the components are placed greedily toward the per-subtype and
per-division targets; one giant component then forces a deviation, which ``report`` measures.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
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
    companies: tuple[str, ...] = ()  # every company the item names (default: just ``company``)

    @property
    def keys(self) -> tuple[str, ...]:
        return self.companies or (self.company,)


def side_of(key: str, forced_test: Iterable[str] = (), *, seed: int = SEED) -> str:
    """The side a company is on: a seeded hash, test when forced."""
    if key in set(forced_test):
        return "test"
    return "dev" if stable_int("side", seed, key) % 1000 < int(DEV_FRACTION * 1000) else "test"


def split_item(item: AnalystRow | AnalystConversation) -> SplitItem:
    keys = tuple(str(c) for c in item.ciks) or (f"name:{_subject(item)}",)
    return SplitItem(
        id=item.id,
        company=keys[0],
        subtype=item.subtype,
        division=item.sic_division,
        set=set_name(item.family),
        forced_test=item.author != "generator",
        companies=keys,
    )


def _subject(item: AnalystRow | AnalystConversation) -> str:
    gold = getattr(item, "gold", None)
    return str(getattr(gold, "subject", "") or item.id)


def components(items: Sequence[SplitItem]) -> list[list[SplitItem]]:
    """Union-find over items that share ANY company."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for it in items:
        first = find(it.keys[0])
        for k in it.keys[1:]:
            parent[find(k)] = first
    groups: dict[str, list[SplitItem]] = defaultdict(list)
    for it in items:
        groups[find(it.keys[0])].append(it)
    return [groups[k] for k in sorted(groups)]


def split(
    items: Iterable[SplitItem],
    *,
    seed: int = SEED,
    dev_fraction: float = DEV_FRACTION,
    preassigned: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Assign each connected component to dev or test.

    ``preassigned`` (company key -> side) is honoured; a component whose companies disagree, or
    that holds a forced-test item, goes to test."""
    items = list(items)
    comps = components(items)
    totals_sub = Counter(it.subtype for it in items)
    totals_div = Counter(it.division for it in items)
    target = {("s", k): v * dev_fraction for k, v in totals_sub.items()}
    target |= {("d", k): v * dev_fraction for k, v in totals_div.items()}
    have: Counter[tuple[str, str]] = Counter()
    side: dict[int, str] = {}
    pre = preassigned or {}
    todo: list[int] = []
    for n, comp in enumerate(comps):
        sides = {pre[k] for it in comp for k in it.keys if k in pre}
        if any(it.forced_test for it in comp) or len(sides) > 1:
            side[n] = "test"
        elif sides:
            side[n] = sides.pop()
        else:
            todo.append(n)
    for n, comp in enumerate(comps):
        if side.get(n) == "dev":
            for it in comp:
                have[("s", it.subtype)] += 1
                have[("d", it.division)] += 1
    for n in sorted(todo, key=lambda n: stable_int("split", comps[n][0].keys[0], seed)):
        add: Counter[tuple[str, str]] = Counter()
        for it in comps[n]:
            add[("s", it.subtype)] += 1
            add[("d", it.division)] += 1

        def loss(extra: Counter[tuple[str, str]]) -> float:
            return sum((have[k] + extra[k] - t) ** 2 for k, t in target.items())

        side[n] = "dev" if loss(add) < loss(Counter()) else "test"
        if side[n] == "dev":
            have.update(add)
    sets: dict[str, dict[str, list[str]]] = {}
    for n, comp in enumerate(comps):
        for it in comp:
            sets.setdefault(it.set, {"dev": [], "test": []})[side[n]].append(it.id)
    for s in sets.values():
        s["dev"].sort()
        s["test"].sort()
    return {"seed": seed, "dev_fraction": dev_fraction, "sets": dict(sorted(sets.items()))}


def _where(splits: dict[str, Any]) -> dict[str, str]:
    return {i: sp for s in splits["sets"].values() for sp in ("dev", "test") for i in s[sp]}


def company_disjoint(splits: dict[str, Any], items: Iterable[SplitItem]) -> bool:
    """True when NO company, primary or not, has items on both sides."""
    where = _where(splits)
    seen: dict[str, str] = {}
    for it in items:
        sp = where[it.id]
        for k in it.keys:
            if seen.setdefault(k, sp) != sp:
                return False
    return True


def report(splits: dict[str, Any], items: Sequence[SplitItem]) -> dict[str, Any]:
    """How close the split is to its targets (written to summary.json, honestly)."""
    where = _where(splits)
    by_sub: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_div: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for it in items:
        d = where[it.id] == "dev"
        for table, key in ((by_sub, it.subtype), (by_div, it.division)):
            table[key][0] += d
            table[key][1] += 1
    comps = components(list(items))
    share = lambda t: {k: round(v[0] / v[1], 3) for k, v in sorted(t.items())}  # noqa: E731
    n_dev = sum(v[0] for v in by_sub.values())
    return {
        "overall_dev_share": round(n_dev / max(1, len(items)), 4),
        "dev_share_by_subtype": share(by_sub),
        "dev_share_by_division": share(by_div),
        "max_subtype_deviation": round(
            max((abs(v[0] / v[1] - DEV_FRACTION) for v in by_sub.values()), default=0.0), 3
        ),
        "components": len(comps),
        "largest_component_items": max((len(c) for c in comps), default=0),
    }
