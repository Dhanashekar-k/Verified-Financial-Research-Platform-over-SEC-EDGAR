"""Family G through the harness (ADR-057): a conversation is asked turn by turn, each turn with
the previous turn's question, plan and answer, and scored against its own gold."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.engine.answer import Answer, Refusal
from app.engine.plan.schema import QueryPlan
from app.engine.previous import FOLLOW_UP_NOTE, PreviousTurn, follow_up_message
from app.llm.client import LLMClient
from app.llm.types import LLMMode
from eval import run
from eval.schemas import AnalystTurnRow
from eval.systems import AccountingLLM, EvalCfg
from tests.unit.eval import analyst_stub as st
from tests.unit.eval.analyst_run import run as generate


@pytest.fixture(scope="module")
def sets_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    tmp = tmp_path_factory.mktemp("analyst_g")
    generate(tmp, st.build())
    return tmp / "eval/sets"


def items(sets_dir: Path) -> list[Any]:
    return run._load_rows(["analyst_g"], "all", sets_dir, sets_dir / "nope.json")


class Recorder:
    """Answers every question with a refusal and keeps what each turn was given."""

    name = "recorder"

    def __init__(self) -> None:
        self.calls: list[tuple[str, PreviousTurn | None]] = []

    def answer(self, question: str, cfg: EvalCfg, previous: PreviousTurn | None = None) -> Answer:
        self.calls.append((question, previous))
        return Answer(answer_markdown=f"answer to {question}", refusal=Refusal(reason="no"))

    def plan_for(self, question: str) -> QueryPlan | None:
        return None


def go(system: Any, rows: list[Any]) -> list[run.Outcome]:
    client = LLMClient(mode=LLMMode.stub)
    outcomes, _ = run.run_questions(
        system, EvalCfg(llm=AccountingLLM(client)), None, rows, {}, client
    )
    return outcomes


def test_a_conversation_loads_as_one_item_per_turn_in_order(sets_dir: Path) -> None:
    rows = items(sets_dir)
    assert rows and all(isinstance(r, AnalystTurnRow) for _, r, _ in rows)
    first = rows[0][1]
    assert first.id.endswith("#t1") and first.previous_id is None and first.turn == 1
    second = rows[1][1]
    assert second.previous_id == first.id and second.conversation_id == first.conversation_id


def test_each_follow_up_is_given_the_turn_before_it(sets_dir: Path) -> None:
    system = Recorder()
    rows = items(sets_dir)
    go(system, rows)
    assert len(system.calls) == len(rows)  # in the order of the rows, turn after turn
    for (_, row, _), (question, previous) in zip(rows, system.calls, strict=True):
        assert question == row.question
        if row.previous_id is None:
            assert previous is None
        else:
            before = next(r for _, r, _ in rows if r.id == row.previous_id)
            assert previous is not None and previous.question == before.question
            assert previous.answer == f"answer to {before.question}"


def test_every_turn_is_scored_against_its_own_gold_and_a_conversation_needs_all_of_them(
    sets_dir: Path,
) -> None:
    outcomes = go(Recorder(), items(sets_dir))
    assert all(o.scores.get("correct") is False for o in outcomes)  # a refusal states nothing
    assert all(o.scores["detail"]["method"] for o in outcomes)
    sets = run.aggregate(outcomes, None)
    g = sets["analyst_g"]
    assert g.n == len(outcomes) and g.turn_correct_rate == 0.0  # type: ignore[union-attr]
    assert g.conversations["conversation_correct_rate"] == 0.0  # type: ignore[union-attr]
    assert g.conversations["n"] == len({o.row.conversation_id for o in outcomes})  # type: ignore[union-attr]
    assert "analyst_g" not in {o.set_name for o in outcomes if run.is_answerable(o.set_name)}


def test_a_system_with_no_conversation_is_not_applicable_to_family_g(sets_dir: Path) -> None:
    class OneShot:
        name = "one-shot"
        multi_turn = False

        def answer(self, question: str, cfg: EvalCfg) -> Answer:
            raise AssertionError("must not be asked")

    outcomes = go(OneShot(), items(sets_dir))
    assert all("not_applicable" in o.scores and o.error is None for o in outcomes)
    g = run.aggregate(outcomes, None)["analyst_g"]
    assert g.not_applicable == len(outcomes)  # type: ignore[union-attr]
    assert g.conversations["n_scored"] == 0  # type: ignore[union-attr]


def test_the_planner_message_carries_the_earlier_question_and_plan() -> None:
    plan = QueryPlan.model_validate(
        {"intent": "numeric", "operation": "value", "companies": [{"mention": "Apple"}],
         "metrics": ["revenue"], "periods": [{"fiscal_year": 2023, "fiscal_period": "FY"}]}
    )  # fmt: skip
    msg = follow_up_message(
        PreviousTurn(question="Apple revenue FY2023?", plan=plan), "And net income?"
    )
    assert msg.startswith("PREVIOUS QUESTION: Apple revenue FY2023?")
    assert "PREVIOUS PLAN (JSON):" in msg and "revenue" in msg
    assert msg.endswith("QUESTION: And net income?")
    assert "FOLLOW-UP" in FOLLOW_UP_NOTE


class PlanKeeper(Recorder):
    """Like the engine: one plan per question TEXT, so a repeated follow-up overwrites it."""

    def __init__(self) -> None:
        super().__init__()
        self.by_text: dict[str, QueryPlan] = {}
        self.made: list[QueryPlan] = []

    def answer(self, question: str, cfg: EvalCfg, previous: PreviousTurn | None = None) -> Answer:
        plan = QueryPlan(intent="numeric", period_text=f"call-{len(self.made)}")
        self.made.append(plan)
        self.by_text[question] = plan
        return super().answer(question, cfg, previous)

    def plan_for(self, question: str) -> QueryPlan | None:
        return self.by_text.get(question)


def test_a_follow_up_gets_the_plan_its_own_conversation_made_not_the_last_with_that_text(
    sets_dir: Path,
) -> None:
    """Several conversations share follow-up wording ("And the year before?"); the plan is taken
    when the turn answered, so a later conversation cannot overwrite it (batch rounds, resume)."""
    system = PlanKeeper()
    rows = items(sets_dir)
    go(system, rows)
    texts = [r.question for _, r, _ in rows]
    assert len(set(texts)) < len(texts), "the stub world must repeat a follow-up text"
    for k, (_, row, _) in enumerate(rows):
        if row.previous_id is None:
            continue
        before = next(i for i, (_, r, _) in enumerate(rows) if r.id == row.previous_id)
        assert system.calls[k][1].plan == system.made[before]  # type: ignore[union-attr]


def test_a_sample_keeps_whole_conversations(sets_dir: Path) -> None:
    rows = items(sets_dir)
    got = run.sample_items(rows, 2, 7)
    ids = {r.conversation_id for _, r, _ in got}
    assert len(ids) == 2
    for _, r, _ in rows:
        if r.conversation_id in ids:
            assert any(g.id == r.id for _, g, _ in got)
    assert go(Recorder(), got)  # no KeyError on a missing previous turn


def test_a_turn_after_a_not_applicable_turn_is_not_applicable_too(sets_dir: Path) -> None:
    from app.engine.longctx import NotApplicable

    class SecondTurnNA(Recorder):
        def answer(self, question, cfg, previous=None):  # type: ignore[no-untyped-def]
            if previous is None:
                raise NotApplicable("no")
            raise AssertionError("must not be asked after a not-applicable turn")

    outcomes = go(SecondTurnNA(), items(sets_dir))
    assert all("not_applicable" in o.scores and o.error is None for o in outcomes)
