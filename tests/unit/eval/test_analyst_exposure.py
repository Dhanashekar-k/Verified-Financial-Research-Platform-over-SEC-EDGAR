"""exposure.py: which rows still cite a fact under a refused or corrected value (ADR-092)."""

from __future__ import annotations

from eval.gen.analyst.exposure import cited_fact_ids, exposed_rows

STALE = {
    10: ("current_debt", "corrected", frozenset({10, 11})),  # a sum of facts 10 and 11
    20: ("cost_of_revenue", "removed", frozenset()),
}


def row(rid: str, ids: list[int]) -> dict:
    return {"id": rid, "gold_fact_ids": ids}


def test_ids_of_a_single_turn_row_and_of_every_conversation_turn() -> None:
    assert cited_fact_ids({"gold_fact_ids": [1, 2]}) == {1, 2}
    assert cited_fact_ids({"turns": [{"gold_fact_ids": [3]}, {"gold_fact_ids": [4, 3]}]}) == {3, 4}
    assert cited_fact_ids({}) == set()


def test_a_row_citing_a_refused_fact_is_exposed() -> None:
    hits = exposed_rows([row("av2-B1-001", [20, 99])], STALE)
    assert [h["id"] for h in hits] == ["av2-B1-001"]
    assert hits[0]["why"] == [("cost_of_revenue", "removed")]


def test_a_row_citing_only_the_old_part_of_a_corrected_value_is_exposed() -> None:
    assert [h["id"] for h in exposed_rows([row("av2-A4-003", [10])], STALE)] == ["av2-A4-003"]


def test_a_row_already_citing_every_part_is_fixed_and_not_listed() -> None:
    assert exposed_rows([row("av2-C2-001", [10, 11, 5])], STALE) == []


def test_conversation_turns_count_and_the_family_is_read_from_the_id() -> None:
    conv = {"id": "av2-G-020", "turns": [{"gold_fact_ids": [1]}, {"gold_fact_ids": [20]}]}
    (hit,) = exposed_rows([conv], STALE)
    assert hit["family"] == "G"
