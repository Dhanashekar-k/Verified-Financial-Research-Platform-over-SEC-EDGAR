"""Family E drafting through the LLM boundary, and family G's shape."""

from __future__ import annotations

from decimal import Decimal

from app.llm.client import LLMClient
from app.llm.types import LLMMode
from eval.gen.analyst import book as bk
from eval.gen.analyst import family_e, family_g
from eval.gen.analyst.ctx import Ctx
from tests.unit.eval import analyst_stub as st
from tests.unit.eval.analyst_run import StubText, register_text_stubs


def _picked(n: int = 3):  # type: ignore[no-untyped-def]
    src = st.build(n=30)
    ctx = Ctx(bk.build_book(src), src)
    text = StubText(src)
    e1 = family_e.build_e1(ctx, text)[:n]
    e2 = family_e.build_e2(ctx, text, 4)[:n]
    passages = text.passages([c.extra["text"] for c in (*e1, *e2)])
    return e1, e2, passages


def test_e1_questions_are_fixed_and_carry_the_sql_change() -> None:
    e1, _, _ = _picked()
    assert e1
    for c in e1:
        assert c.subtype == "E1" and "10-K" in c.question or "annual report" in c.question
        assert abs(c.extra["change"].value) >= Decimal("0.1") and c.extra["change"].unit == "ratio"
        assert c.extra["text"].section == "7" and len(c.facts) == 2


def test_e2_comes_from_a_stratified_text_sample_and_has_no_question_yet() -> None:
    _, e2, _ = _picked()
    assert e2 and all(c.question == "" and c.subtype == "E2" for c in e2)
    assert {c.template_id for c in e2} <= {"e2_risk_factors", "e2_litigation", "e2_mdna"}


def test_drafts_come_through_the_llm_boundary_and_are_not_gold() -> None:
    e1, e2, passages = _picked()
    undo = register_text_stubs()
    try:
        out = family_e.draft_all_e(e1, e2, passages, LLMClient(mode=LLMMode.stub))
    finally:
        undo()
    assert set(out.drafts) == {c.uid for c in (*e1, *e2)} and not out.errors
    d1 = out.drafts[e1[0].uid]
    assert d1.question == e1[0].question and d1.gold.change is not None and d1.usable
    assert d1.source_chunks and d1.source_chunks[0]["text"].startswith("Fake passage")
    assert out.drafts[e2[0].uid].question  # E2's question is the drafter's


def test_a_failed_draft_is_recorded_not_raised() -> None:
    e1, e2, passages = _picked()
    out = family_e.draft_all_e(e1, e2, passages, LLMClient(mode=LLMMode.stub))  # no stub registered
    assert out.drafts == {} and len(out.errors) == len(e1) + len(e2)


def test_drafted_chunk_ids_outside_the_given_passages_are_flagged() -> None:
    from app.llm.stub import _STUBS, register_stub

    e1, e2, passages = _picked(1)
    before = dict(_STUBS)
    register_stub(
        family_e.ExplainDraft,
        lambda: family_e.ExplainDraft(
            gold_points=["p"], gold_chunk_ids=["not-a-given-chunk"], usable=True, note=""
        ),
    )
    try:
        out = family_e.draft_all_e(e1, [], passages, LLMClient(mode=LLMMode.stub))
    finally:
        _STUBS.clear()
        _STUBS.update(before)
    d = out.drafts[e1[0].uid]
    assert d.invalid_chunk_ids == ["not-a-given-chunk"] and d.gold.gold_chunk_ids == []


def test_the_estimate_is_positive_for_real_prices() -> None:
    e1, e2, passages = _picked()
    typ, worst = family_e.estimate(e1, e2, passages, batch=True)
    assert 0 < typ < worst


def test_g_conversations_have_two_or_three_turns_of_fresh_draws() -> None:
    src = st.build(n=60)
    ctx = Ctx(bk.build_book(src), src)
    pools = family_g.build(ctx)
    assert all(pools[k] for k in ("GB3", "GD2", "GD3"))
    for cands in pools.values():
        for c in cands[:20]:
            turns = c.extra["turns"]
            assert 2 <= len(turns) <= 3 and c.subtype == "G"
            assert turns[0]["question"] == c.question
    some = pools["GB3"][0]
    used = {some.uid.removeprefix("G|")}
    again = family_g.build(ctx, used)
    assert all(c.uid != some.uid for c in again["GB3"])  # a draw already in B is not reused
