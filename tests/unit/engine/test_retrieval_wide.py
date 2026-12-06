"""Retrieval after ADR-053: the year is a bonus, and one filing's primary statements join the
writer's context. The search functions and the database are doubles; the fusing, boosting, picking
and capping are the code under test."""

from __future__ import annotations

import re
from typing import Any

import pytest

from app.engine.plan.schema import CompanyRef, PeriodRef, QueryPlan
from app.engine.retrieval import query
from app.engine.retrieval.query import (
    DEFAULT_YEAR_BONUS,
    STATEMENT_HEADING,
    FilingChunk,
    RetrievalConfig,
    pick_statement_chunks,
    retrieve,
    wide_applies,
    year_boosts,
    year_offsets_for,
)
from app.engine.retrieval.types import ChunkHit


def plan(years: list[int], ciks: list[int | None] | None = None) -> QueryPlan:
    return QueryPlan(
        intent="narrative",
        companies=[CompanyRef(mention="X", cik=c) for c in (ciks if ciks is not None else [1])],
        periods=[PeriodRef(fiscal_year=y) for y in years],
    )


# --- the pure parts -------------------------------------------------------------------------------


def test_year_boosts_prefer_the_plan_year_and_the_next_filing() -> None:
    got = year_boosts({"a": 2022, "b": 2023, "c": 2024, "d": None, "e": 2020}, [2023], 0.5)
    assert got == {"b": 0.5, "c": 0.5}  # 2023 itself and 2024, which holds 2023 as its comparative


def test_year_boosts_over_two_years() -> None:
    got = year_boosts({"a": 2021, "b": 2022, "c": 2023, "d": 2024}, [2021, 2023], 1.0)
    assert set(got) == {"a", "b", "c", "d"}


def test_the_defaults_are_the_new_behaviour_and_the_old_one_is_a_flag() -> None:
    cfg = RetrievalConfig()
    assert (cfg.top_k, cfg.year_mode, cfg.wide_context) == (24, "boost", True)
    old = RetrievalConfig(top_k=8, year_mode="hard", wide_context=False)
    assert (old.top_k, old.year_mode, old.wide_context) == (8, "hard", False)


@pytest.mark.parametrize(
    ("p", "expected"),
    [
        (plan([2023]), True),
        (plan([2022, 2023]), True),
        (plan([2021, 2022, 2023]), False),  # a trend is not one filing
        (plan([]), False),  # no year: no filing to name
        (plan([2023], [1, 2]), False),  # two companies
        (plan([2023], [None]), False),  # an unresolved company
        (plan([2023], []), False),
        (
            QueryPlan(
                intent="narrative",
                companies=[CompanyRef(mention="X", cik=1)],
                periods=[PeriodRef(fiscal_year=2023, fiscal_period="Q2")],
            ),
            False,
        ),  # a quarter: not a 10-K
    ],
)
def test_wide_context_needs_one_company_and_one_or_two_years(p: QueryPlan, expected: bool) -> None:
    assert wide_applies(p) is expected


@pytest.mark.parametrize(
    "text",
    [
        "CONSOLIDATED BALANCE SHEETS",
        "Consolidated Statements of Operations",
        "statement of cash flows",
        "Consolidated Statements of Comprehensive Income",
        "Consolidated Statements of Financial Position",
        "STATEMENTS OF EARNINGS",
    ],
)
def test_the_statement_heading_pattern_matches_the_primary_statements(text: str) -> None:
    assert re.search(STATEMENT_HEADING, text, re.IGNORECASE)


@pytest.mark.parametrize(
    "text", ["Item 7 Management's discussion", "balance of the notes", "income taxes"]
)
def test_it_does_not_match_other_text(text: str) -> None:
    assert not re.search(STATEMENT_HEADING, text, re.IGNORECASE)


def fc(
    cid: str, n: int, *, heading: bool = False, table: bool = True, tokens: int = 100
) -> FilingChunk:
    return FilingChunk(cid, ("acc", 0, "8", n, cid), heading, table, tokens)


def test_pick_takes_each_heading_and_the_tables_that_follow_it_in_reading_order() -> None:
    filing = [
        fc("c5", 5),
        fc("c1", 1, heading=True),
        fc("c2", 2),
        fc("c3", 3),
        fc("c4", 4, table=False),
        fc("c6", 6, heading=True),
        fc("c7", 7),
    ]
    assert pick_statement_chunks(filing, [], 10_000) == ["c1", "c2", "c3", "c6", "c7"]


def test_pick_stops_at_the_next_heading_and_at_prose() -> None:
    filing = [fc("a", 1, heading=True), fc("b", 2, table=False), fc("c", 3)]
    assert pick_statement_chunks(filing, [], 10_000) == ["a"]


def test_pick_skips_what_the_writer_already_has_and_respects_the_budget() -> None:
    filing = [fc("a", 1, heading=True), fc("b", 2), fc("c", 3), fc("d", 4)]
    assert pick_statement_chunks(filing, ["b"], 10_000) == ["a", "c", "d"]
    assert pick_statement_chunks(filing, [], 250) == ["a", "b"]
    assert pick_statement_chunks(filing, [], 50) == []


# --- retrieve -------------------------------------------------------------------------------------


class Rows:
    def __init__(self, rows: list[tuple[Any, ...]]) -> None:
        self.rows = rows

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self.rows


class Conn:
    """The chunk table: id -> (section, fiscal_year, text, is_table, heading)."""

    def __init__(self, table: dict[str, tuple[str | None, int, str, bool, bool]]) -> None:
        self.table = table
        self.filing_queries = 0

    def execute(self, sql: str, params: list[Any]) -> Rows:
        if "ANY(%s)" in sql and "SELECT chunk_id, section, fiscal_year" in sql:
            return Rows([(c, *self.table[c][:2]) for c in params[0] if c in self.table])
        if "SELECT chunk_id, section, text" in sql:
            return Rows(
                [(c, self.table[c][0], self.table[c][2]) for c in params[0] if c in self.table]
            )
        assert "fiscal_year = ANY" in sql and "10-K" in sql
        self.filing_queries += 1
        rows = [
            (c, "acc", 0, v[0], i, v[3], 40, v[4])
            for i, (c, v) in enumerate(sorted(self.table.items()))
            if v[1] in params[2]
        ]
        return Rows(rows)


def run(
    table: dict[str, tuple[str | None, int, str, bool, bool]],
    ranked: list[str],
    p: QueryPlan,
    monkeypatch: pytest.MonkeyPatch,
    **cfg: Any,
) -> tuple[Any, list[dict[str, Any]]]:
    seen: list[dict[str, Any]] = []

    def lexical(conn: Any, q: str, *, limit: int, **kw: Any) -> list[ChunkHit]:
        seen.append(kw)
        return [ChunkHit(c, i, 1.0) for i, c in enumerate(ranked, start=1)]

    monkeypatch.setattr(query, "lexical_search", lexical)
    config = RetrievalConfig(dense=False, rerank=False, second_query=False, **cfg)
    result = retrieve(Conn(table), p, "question", embedder=None, reranker=None, cfg=config)  # type: ignore[arg-type]
    return result, seen


TABLE = {
    "old": ("7", 2021, "an older filing", False, False),
    "cur": ("7", 2023, "the filing of the year", False, False),
    "nxt": ("7", 2024, "the next filing", False, False),
    "bs": ("8", 2023, "Consolidated Balance Sheets", True, True),
    "bs2": ("8", 2023, "Total assets 100", True, False),
    "notes": ("8", 2023, "Note 4. Leases", False, False),
}


def test_the_year_is_a_bonus_not_a_filter(monkeypatch: pytest.MonkeyPatch) -> None:
    ranked = ["old", "cur", "nxt"]  # the wrong year is first in the list
    boosted, seen = run(TABLE, ranked, plan([2023]), monkeypatch, wide_context=False)
    global_calls = [
        kw for kw in seen if "doc_sources" not in kw
    ]  # the scoped lists (ADR-091) filter
    assert global_calls and all("fiscal_years" not in kw for kw in global_calls), (
        "no year filter reaches the global search"
    )
    assert [c.chunk_id for c in boosted.chunks] == ["cur", "nxt", "old"]
    assert not boosted.relaxed_year_filter and not boosted.wide


def test_the_old_year_filter_is_still_there_for_the_ablation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result, seen = run(
        TABLE, ["old", "cur"], plan([2023]), monkeypatch, year_mode="hard", wide_context=False
    )
    assert seen[0]["fiscal_years"] == [2023]
    assert [c.chunk_id for c in result.chunks] == ["old", "cur"]  # the stub ignores the filter


def test_a_year_bonus_of_zero_changes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    result, _ = run(
        TABLE, ["old", "cur", "nxt"], plan([2023]), monkeypatch, year_bonus=0.0, wide_context=False
    )
    assert [c.chunk_id for c in result.chunks] == ["old", "cur", "nxt"]
    assert DEFAULT_YEAR_BONUS > 0


def test_wide_context_adds_the_statements_after_the_ranked_chunks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result, _ = run(TABLE, ["cur", "notes"], plan([2023]), monkeypatch, top_k=2)
    ids = [c.chunk_id for c in result.chunks]
    assert ids[:2] == ["cur", "notes"] and ids[2:] == ["bs", "bs2"]
    assert [c.via for c in result.chunks] == ["search", "search", "statement", "statement"]
    assert result.wide and [c.rank for c in result.chunks] == [1, 2, 3, 4]


def test_a_statement_already_ranked_is_not_sent_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    result, _ = run(TABLE, ["bs", "cur"], plan([2023]), monkeypatch, top_k=2)
    ids = [c.chunk_id for c in result.chunks]
    assert len(ids) == len(set(ids)) and "bs2" in ids


def test_wide_context_is_off_for_a_trend_and_with_the_flag_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trend, _ = run(TABLE, ["cur"], plan([2021, 2022, 2023]), monkeypatch)
    assert not trend.wide
    off, _ = run(TABLE, ["cur"], plan([2023]), monkeypatch, wide_context=False)
    assert not off.wide and [c.chunk_id for c in off.chunks] == ["cur"]


def test_the_token_cap_covers_what_search_already_shows(monkeypatch: pytest.MonkeyPatch) -> None:
    big = {**TABLE, "cur": ("7", 2023, "x" * 4_000, False, False)}  # about 1,000 tokens
    tight, _ = run(big, ["cur"], plan([2023]), monkeypatch, wide_token_cap=1_030)
    assert [c.chunk_id for c in tight.chunks] == ["cur"], "no room left for statements"
    room, _ = run(big, ["cur"], plan([2023]), monkeypatch, wide_token_cap=1_500)
    assert [c.chunk_id for c in room.chunks][0] == "cur" and room.wide
    assert room.shown_tokens <= 1_500


@pytest.mark.parametrize(
    "question",
    [
        "What guidance did Apple give for fiscal 2023?",
        "What is the revenue forecast for FY2023?",
        "What is management's outlook for 2023?",
        "What does Tesla expect for capital expenditures in 2023?",
        "Which products does Intel plan to launch in 2023?",
    ],
)
def test_a_forward_looking_question_also_boosts_the_filing_before(question: str) -> None:
    """ADR-057: FY2023 guidance sits in the FY2022 filing, so offset -1 earns the bonus."""
    offsets = year_offsets_for(question)
    assert offsets == (-1, 0, 1)
    got = year_boosts({"a": 2022, "b": 2023, "c": 2024, "d": 2021}, [2023], 0.5, offsets)
    assert set(got) == {"a", "b", "c"}


def test_a_question_about_the_past_keeps_the_two_offsets() -> None:
    assert year_offsets_for("What was Apple's revenue in FY2023?") == (0, 1)
    got = year_boosts({"a": 2022, "b": 2023, "c": 2024}, [2023], 0.5, (0, 1))
    assert set(got) == {"b", "c"}
