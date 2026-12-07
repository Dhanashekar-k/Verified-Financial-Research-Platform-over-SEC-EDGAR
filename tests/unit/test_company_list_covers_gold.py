"""The company list is the tracked companies plus every company a promoted gold set names that has
facts loaded (ADR-108).

Today every gold company has facts, so the list must hold all of them. If one is ever promoted
without facts, name it in ``NO_FACTS``. Reads company identifiers only. FinanceBench names its
companies in words and the section gold by accession; those were checked once (ADR-108).
"""

from __future__ import annotations

import json
from pathlib import Path

from app.engine.engine import NOT_SP500_CIKS, EngineSystem, load_tracked_ciks
from app.engine.plan.schema import QueryPlan

ROOT = Path(__file__).resolve().parents[2]
SETS = ROOT / "eval" / "sets"
NO_FACTS: frozenset[int] = frozenset()


def _ciks(node: object) -> set[int]:
    """Every value under a ``cik``, ``compare_cik`` or ``ciks`` key, at any depth."""
    if isinstance(node, list):
        return set().union(*(_ciks(v) for v in node))
    if not isinstance(node, dict):
        return set()
    found: set[int] = set()
    for key, value in node.items():
        if key in ("cik", "compare_cik") and value:
            found.add(int(value))
        elif key == "ciks":
            found.update(int(c) for c in value)
        else:
            found |= _ciks(value)
    return found


def _named() -> set[int]:
    """Over every promoted set, so a new gold file is covered without editing this test."""
    named: set[int] = set()
    for path in sorted(SETS.rglob("*.jsonl")):
        if "drafts" not in path.relative_to(SETS).parts:
            for line in path.read_text().splitlines():
                if line.strip():
                    named |= _ciks(json.loads(line))
    return named


def test_every_company_a_gold_set_names_is_on_the_list() -> None:
    missing = _named() - set(load_tracked_ciks()) - NO_FACTS
    assert not missing, f"named in eval/sets but not in tracked_ciks.csv: {sorted(missing)}"


def test_a_ranking_over_the_index_leaves_out_the_gold_only_companies() -> None:
    listed = load_tracked_ciks()
    plan = QueryPlan(
        intent="numeric",
        companies=[],
        periods=[{"fiscal_year": 2023}],
        metrics=["net_income"],
        operation="rank",
    )
    universe = EngineSystem(tracked_ciks=listed)._universe_for(plan)
    assert universe is not None and len(universe) == 500
    assert not NOT_SP500_CIKS & set(universe) and NOT_SP500_CIKS <= set(listed)
