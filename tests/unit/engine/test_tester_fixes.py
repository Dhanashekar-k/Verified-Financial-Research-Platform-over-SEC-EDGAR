"""Sprint U round 2 part B (ADR-109): the engine behaviour the testers' rows asked for, on made-up
cases. Doubles: the LLM boundary, the compiler, the database lookups (as in test_engine)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from app.engine.answer import Answer, ChunkProvenance, Claim, ExprProvenance, Refusal
from app.engine.compose import complete
from app.engine.compose.movement import fall_wording
from app.engine.compose.reader import (
    END_DOUBT,
    PERIOD_DOUBT,
    plain_wording,
    reader_text,
    without_sentences,
)
from app.engine.engine import ends_near
from app.engine.plan import fiscal_labels
from app.engine.plan.catalog import load_catalog
from app.engine.plan.compiler import UnsupportedPlan
from app.engine.plan.schema import CompanyRef, CompileOutcome, NumericResult, PeriodRef, QueryPlan
from app.engine.previous import PreviousTurn, in_own_labels
from app.engine.retrieval.query import RetrievalResult
from tests.unit.engine.test_engine import (
    APPLE,
    HOME_DEPOT,
    WALMART,
    Conn,
    ScriptedLLM,
    Spy,
    cfg,
    chunk,
    numeric_answer,
    numeric_plan,
    own_labels,  # noqa: F401 - a fixture: Walmart names a year by the year it ends in
    result,
    retrieved,
)
from tests.unit.engine.test_engine import FIXTURE as COMPANIES

NAMES = {APPLE: "Apple", WALMART: "Walmart", HOME_DEPOT: "Home Depot"}


def NO_BASE(r: NumericResult) -> str | None:
    return None


def made(
    spy: Spy,
    *,
    period_end: date | None = None,
    fact_ends: dict[int, date] | None = None,
) -> Any:
    from app.engine.engine import EngineSystem
    from app.engine.entities.resolve_company import CompanyIndex

    return EngineSystem(
        index=CompanyIndex.from_csv(COMPANIES),
        compile_fn=spy.compile,
        retrieve_fn=spy.retrieve,
        connect=lambda dsn: Conn(),
        period_end_fn=lambda conn, cik, year, period: period_end,
        fact_ends_fn=lambda conn, ids: fact_ends or {},
        embedder=object(),
        reranker=object(),
        tracked_ciks=[APPLE],
    )


def value(cik: int, year: int, fact_id: int, amount: str = "5000000000") -> NumericResult:
    return result(amount).model_copy(
        update={"cik": cik, "fiscal_year": year, "expr": f"f:{fact_id}", "fact_ids": [fact_id]}
    )


def said(llm: ScriptedLLM, role: str = "composer") -> str:
    (call,) = [c for c in llm.calls if (c["role"] == "planner") == (role == "planner")]
    return str(call["messages"][0]["content"])


# --- reader wording ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("written", "shown"),
    [
        ("Net income was $7.4 billion, per XBRL data [1].", "Net income was $7.4 billion [1]."),
        ("It was $3.0 billion, per the XBRL-derived figure [1].", "It was $3.0 billion [1]."),
        ("It was $72.9 billion, per XBRL facts [1].", "It was $72.9 billion [1]."),
        (
            "As reported in the filing text, not a figure computed from XBRL facts.",
            "As reported in the filing text, not from the structured financial data.",
        ),
        (
            "This figure is read from the filing text, not from XBRL.",
            "This figure is read from the filing text, not from the structured financial data.",
        ),
        ("The XBRL data show a rise.", "The structured data show a rise."),
        (
            "Revenue is not reported in XBRL.",
            "Revenue is not reported in structured financial data.",
        ),
        (
            "Segment sales are not reported in the XBRL data, so none is given.",
            "Segment sales are not reported in the structured data, so none is given.",
        ),
        (
            "Based on XBRL data, revenue was $5.0 billion [1].",
            "Based on structured data, revenue was $5.0 billion [1].",
        ),
        ('The filing says "our XBRL exhibit".', 'The filing says "our XBRL exhibit".'),
        ("Costs were $5 per share.", "Costs were $5 per share."),
    ],
)
def test_the_source_format_is_never_named_to_a_reader(written: str, shown: str) -> None:
    assert plain_wording(written) == shown


def test_reader_text_covers_every_text_and_says_no_caveat_twice() -> None:
    answer = numeric_answer().model_copy(
        update={
            "caveats": [
                "read from the filing text, not from XBRL",
                "Read from the filing text, not from the structured financial data.",
            ]
        }
    )
    assert len(reader_text(answer).caveats) == 1
    refused = Answer(
        answer_markdown="No XBRL fact.", claims=[], refusal=Refusal(reason="No XBRL fact.")
    )
    assert "XBRL" not in reader_text(refused).model_dump_json()


@pytest.mark.parametrize(
    "sentence",
    [
        "This is the only fiscal year in the material, so I cannot confirm it is the year before "
        "the one you have in mind.",
        "I cannot confirm that this is the period you mean.",
    ],
)
def test_a_doubt_about_the_period_code_chose_is_dropped(sentence: str) -> None:
    assert without_sentences(f"It was $6.3 billion [1]. {sentence}", PERIOD_DOUBT) == (
        "It was $6.3 billion [1]."
    )


@pytest.mark.parametrize(
    "kept",
    [
        "The material does not contain the FY2020 figure.",
        "The only figure in the filing text is for one segment.",
        "I cannot confirm the cause of the decline.",
        "The passages do not give a reason for the fall in the year ended January 2024.",
        "The filing does not say whether the inquiry has ended.",
        "The filing does not provide a segment split for the year ended January 2024.",
        "That is the only fiscal year in the data, so no change can be computed.",
        "The year-end is not stated, but sales were $5.0 billion [1].",
    ],
)
def test_a_real_limit_is_kept(kept: str) -> None:
    assert without_sentences(kept, PERIOD_DOUBT) == kept
    assert without_sentences(kept, END_DOUBT) == kept


@pytest.mark.parametrize(
    "doubt",
    [
        "The material does not confirm whether that year ended in March 2024.",
        "No filing passage in the material states the exact fiscal year end date.",
        "The two dates differ, so the March date is not confirmed.",
        "Acme's year-end is not stated.",
    ],
)
def test_other_wordings_of_the_same_doubt_are_dropped(doubt: str) -> None:
    assert without_sentences(f"It was $5.0 billion [1]. {doubt}", END_DOUBT) == (
        "It was $5.0 billion [1]."
    )


def test_a_claim_that_the_year_end_is_unknown_is_dropped() -> None:
    text = (
        "The material does not state Acme's fiscal year-end date, so it cannot confirm that "
        "fiscal 2024 ends in January 2024. Net income was $5.0 billion [1]."
    )
    assert without_sentences(text, END_DOUBT) == "Net income was $5.0 billion [1]."


@pytest.mark.parametrize(
    ("written", "shown"),
    [
        (
            "Income changed by -$2.8 billion (-2.8%) [1].",
            "Income fell by $2.8 billion (2.8%) [1].",
        ),
        ("It fell by -$2.8 billion [2] (-2.8%).", "It fell by $2.8 billion [2] (2.8%)."),
        ("Income was -$2.8 billion (-2.8%).", "Income was -$2.8 billion (-2.8%)."),
    ],
)
def test_the_percent_in_brackets_after_a_fall_loses_its_sign(written: str, shown: str) -> None:
    assert fall_wording(written, frozenset({"$2.8", "2.8"})) == shown


# --- never only a caveat -----------------------------------------------------------------------

CAVEAT_ONLY = "Acme's FY2024 net income was later restated; the figure used is as filed [1]."


def caveat_only() -> Answer:
    return Answer(answer_markdown=CAVEAT_ONLY, claims=[numeric_answer().claims[0]])


def test_an_answer_with_only_a_remark_gets_the_compilers_figures() -> None:
    results = [value(APPLE, 2024, 111, "96995000000"), value(WALMART, 2024, 222)]
    out = complete.never_empty(caveat_only(), results, NAMES, NO_BASE)
    assert "Apple, net income, FY2024: $97.0 billion [1]." in out.answer_markdown
    assert "$5.0 billion [2]." in out.answer_markdown
    assert [c.display for c in out.claims] == ["$97.0 billion", "$5.0 billion"]


def test_an_answer_that_states_a_figure_is_left_alone() -> None:
    answer = numeric_answer()
    assert complete.never_empty(answer, [result()], NAMES, NO_BASE) == answer


def test_the_writers_own_refusal_stands_and_an_emptied_draft_falls_back() -> None:
    own = Answer(answer_markdown="No.", claims=[], refusal=Refusal(reason="Not in the filings."))
    assert complete.never_empty(own, [result()], NAMES, NO_BASE) == own
    emptied = Answer(
        answer_markdown=complete.EMPTIED, claims=[], refusal=Refusal(reason=complete.EMPTIED)
    )
    out = complete.never_empty(emptied, [result()], NAMES, NO_BASE)
    assert out.refusal is None and "$97.0 billion [1]" in out.answer_markdown
    assert complete.never_empty(emptied, [], NAMES, NO_BASE) == emptied  # nothing to fall back on


def test_an_empty_answer_with_no_figure_is_a_plain_refusal() -> None:
    chunk = ChunkProvenance(type="chunk", chunk_id="c#1", quote="q")
    empty = Answer(
        answer_markdown="", claims=[Claim(id="c1", kind="text", text="q", provenance=chunk)]
    )
    out = complete.never_empty(empty, [], NAMES, NO_BASE)
    assert out.refusal is not None and out.claims == []


# --- a ratio's inputs --------------------------------------------------------------------------


def test_the_operands_of_a_ratio_are_numerator_first() -> None:
    plan = numeric_plan(metrics=["net_margin"])
    assert complete.input_metrics(plan, load_catalog()) == ["net_income", "revenue"]
    two = numeric_plan(metrics=["r_and_d", "revenue"], operation="ratio")
    assert complete.input_metrics(two, load_catalog()) == ["r_and_d", "revenue"]
    assert complete.input_metrics(numeric_plan(), load_catalog()) == []


@pytest.mark.parametrize(
    ("question", "asks"),
    [
        ("Acme's net margin; show the sales and profit used.", True),
        ("What numerator did you use for the margin?", True),
        ("How did you calculate it?", True),
        ("Give Acme's quick ratio and list both underlying amounts.", True),
        ("State the margin; include the two numbers behind it.", True),
        ("Does Acme give a reason? Numbers aside.", False),
        ("What was Acme's net margin?", False),
        ("What risks does Acme describe?", False),
    ],
)
def test_when_the_inputs_are_asked_for(question: str, asks: bool) -> None:
    assert bool(complete.ASKS_INPUTS.search(question)) is asks


def test_asked_inputs_are_compiled_and_shown() -> None:
    margin = NumericResult(
        metric="net_margin",
        cik=APPLE,
        fiscal_year=2024,
        fiscal_period="FY",
        operation="value",
        value=Decimal("0.25"),
        unit="ratio",
        expr="f:111 / f:222",
        fact_ids=[111, 222],
        kind="derived",
    )

    class Both(Spy):
        def compile(self, plan: QueryPlan, conn: Any, **kw: Any) -> CompileOutcome:
            super().compile(plan, conn, **kw)
            if plan.metrics == ["net_margin"]:
                return CompileOutcome(results=[margin])
            return CompileOutcome(results=[value(APPLE, 2024, 111), value(APPLE, 2024, 222)])

    written = Answer(
        answer_markdown="The margin was 25.0% [1].",
        claims=[
            Claim(
                id="c1",
                kind="numeric_derived",
                text="25.0%",
                value=Decimal("0.25"),
                unit="ratio",
                display="25.0%",
                provenance=margin.provenance(),
            )
        ],
    )
    spy = Both(CompileOutcome())
    plan = numeric_plan(metrics=["net_margin"], periods=[PeriodRef(fiscal_year=2024)])
    answer = made(spy).answer(
        "Apple's FY2024 net margin; show the figures used.", cfg(ScriptedLLM(plan, written))
    )
    assert [c[0].metrics for c in spy.compile_calls] == [["net_margin"], ["net_income", "revenue"]]
    assert len(answer.claims) == 3 and answer.answer_markdown.count("$5.0 billion") == 2


def test_a_question_about_a_restatement_gets_every_restated_note() -> None:
    spy = Spy(CompileOutcome(results=[result()]))
    plan = numeric_plan(periods=[PeriodRef(fiscal_year=2024)])
    made(spy).answer(
        "Was Apple's FY2024 net income restated?", cfg(ScriptedLLM(plan, numeric_answer()))
    )
    assert spy.compile_options == [{"every_restatement": True}]


# --- fiscal calendars ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("end", "month", "day", "year", "same"),
    [
        (date(2023, 11, 30), 11, None, 2023, True),
        (date(2024, 2, 3), 1, None, 2024, True),  # a 53 week year ending days into February
        (date(2024, 1, 31), 1, 31, 2024, True),
        (date(2023, 11, 30), 8, None, 2023, False),
        (date(2023, 11, 30), 11, None, 2022, False),
        (date(2023, 12, 31), 2, 30, 2023, False),
    ],
)
def test_ends_near(end: date, month: int, day: int | None, year: int, same: bool) -> None:
    assert ends_near(end, month, day, year) is same


def quarter() -> QueryPlan:
    return numeric_plan(periods=[PeriodRef(fiscal_year=2024, fiscal_period="Q2")])


def test_a_stated_end_date_of_the_named_quarter_is_not_a_second_year() -> None:
    spy = Spy(CompileOutcome(results=[result()]))
    answer = made(spy, period_end=date(2023, 11, 30)).answer(
        "Net income for Apple, second quarter of FY2024 (ended November 2023)?",
        cfg(ScriptedLLM(quarter(), numeric_answer())),
    )
    assert answer.refusal is None and len(spy.compile_calls) == 1


def test_an_end_date_that_matches_no_named_period_is_still_asked_about() -> None:
    spy = Spy(CompileOutcome(results=[result()]))
    answer = made(spy, period_end=date(2023, 12, 31)).answer(
        "Net income for Apple, second quarter of FY2024 (ended August 2023)?",
        cfg(ScriptedLLM(quarter(), numeric_answer())),
    )
    assert answer.refusal is not None and "2023" in answer.refusal.reason
    assert not spy.compile_calls


def test_a_question_about_the_end_date_is_told_it(own_labels: None) -> None:  # noqa: F811
    spy = Spy(CompileOutcome(results=[value(WALMART, 2023, 7)]))
    written = Answer(
        answer_markdown=(
            "The material does not state Walmart's fiscal year-end date. Net income was "
            "$5.0 billion [1]."
        ),
        claims=[
            Claim(
                id="c1",
                kind="numeric",
                text="x",
                value=Decimal("5000000000"),
                unit="USD",
                display="$5.0 billion",
                provenance=ExprProvenance(type="expr", expr="f:7", fact_ids=[7]),
            )
        ],
    )
    llm = ScriptedLLM(
        numeric_plan(
            companies=[CompanyRef(mention="Walmart")], periods=[PeriodRef(fiscal_year=2024)]
        ),
        written,
    )
    answer = made(spy, fact_ends={7: date(2024, 1, 31)}).answer(
        "For Walmart's FY2024 net income, also say when that year ended.", cfg(llm)
    )
    assert '"period_end": "about the end of January 2024"' in said(llm)
    assert "does not state" not in answer.answer_markdown
    assert "Walmart's FY2024 ended about the end of January 2024." in answer.answer_markdown


def test_a_comparison_across_calendars_states_each_end(own_labels: None) -> None:  # noqa: F811
    spy = Spy(CompileOutcome(results=[value(WALMART, 2023, 7), value(APPLE, 2024, 8)]))
    llm = ScriptedLLM(
        numeric_plan(
            companies=[CompanyRef(mention="Walmart"), CompanyRef(mention="Apple")],
            periods=[PeriodRef(fiscal_year=2024)],
            operation="compare",
        ),
        numeric_answer(),
    )
    answer = made(spy, fact_ends={7: date(2024, 1, 31), 8: date(2024, 9, 28)}).answer(
        "Who earned more in fiscal 2024, Walmart or Apple?", cfg(llm)
    )
    assert answer.refusal is None
    assert (
        "Fiscal years end on different dates: Walmart's FY2024 ended about the end of January "
        "2024; Apple's FY2024 ended September 28, 2024." in answer.caveats
    )


# --- follow-ups --------------------------------------------------------------------------------


def kept(cik: int, year: int) -> PreviousTurn:
    plan = numeric_plan(
        companies=[CompanyRef(mention="X", cik=cik)], periods=[PeriodRef(fiscal_year=year)]
    )
    return PreviousTurn(question="the turn before", plan=plan)


def test_the_planner_is_shown_the_previous_turn_in_the_companys_labels(
    own_labels: None,  # noqa: F811
) -> None:
    shifted = in_own_labels(kept(WALMART, 2023)).plan
    assert shifted is not None and shifted.periods[0].fiscal_year == 2024
    assert in_own_labels(kept(APPLE, 2023)) == kept(APPLE, 2023)
    llm = ScriptedLLM(
        numeric_plan(
            companies=[CompanyRef(mention="Walmart")], periods=[PeriodRef(fiscal_year=2022)]
        ),
        numeric_answer(),
    )
    spy = Spy(CompileOutcome(results=[value(WALMART, 2021, 7)]))
    made(spy).answer("two years earlier?", cfg(llm), previous=kept(WALMART, 2023))
    assert '"fiscal_year":2024' in said(llm, "planner")
    assert [p.fiscal_year for p in spy.compile_calls[0][0].periods] == [2021]  # label 2022
    assert "the period it asks for is FY2022 itself" in said(llm)


def test_a_first_question_gets_no_follow_up_note() -> None:
    llm = ScriptedLLM(numeric_plan(periods=[PeriodRef(fiscal_year=2024)]), numeric_answer())
    made(Spy(CompileOutcome(results=[result()]))).answer("Apple FY2024 net income?", cfg(llm))
    assert "follows an earlier one" not in said(llm)


def test_labels_are_read_from_the_patched_table(own_labels: None) -> None:  # noqa: F811
    assert fiscal_labels.label_shift(WALMART) == 1


def test_an_end_date_the_writer_already_gave_is_not_repeated() -> None:
    answer = numeric_answer().model_copy(
        update={"answer_markdown": "The quarter ending November 30, 2023 had $5.0 billion [1]."}
    )
    ends = {(APPLE, 2024, "Q2"): date(2023, 11, 30)}
    assert complete.state_ends(answer, ends, NAMES) == answer


@pytest.mark.parametrize(
    ("name", "owned"), [("Acme", "Acme's"), ("Zed Dynamics", "Zed Dynamics'"), ("Lo's", "Lo's")]
)
def test_possessive(name: str, owned: str) -> None:
    assert complete.possessive(name) == owned


# --- found in review ---------------------------------------------------------------------------


def passage(chunk_id: str) -> RetrievalResult:
    return retrieved(chunk(chunk_id))


class PerCompany(Spy):
    """Retrieval that returns one passage per call, so a merge of two searches is visible."""

    def retrieve(self, conn: Any, plan: QueryPlan, question: str, **kw: Any) -> RetrievalResult:
        self.retrieve_calls.append((plan, question, kw["cfg"]))
        return passage(f"0000000000-24-00000{len(self.retrieve_calls)}#7#0001")


def mixed(**update: Any) -> QueryPlan:
    base: dict[str, Any] = {
        "companies": [CompanyRef(mention="Walmart"), CompanyRef(mention="Home Depot")],
        "operation": "compare",
        "periods": [PeriodRef(fiscal_year=2023)],
        "intent": "hybrid",
    }
    return numeric_plan(**{**base, **update})


def test_mixed_calendars_search_each_companys_filings_by_its_own_key(
    own_labels: None,  # noqa: F811
) -> None:
    spy = PerCompany(CompileOutcome(results=[result()]))
    made(spy).answer(
        "Compare Walmart and Home Depot in fiscal 2023 and explain why.",
        cfg(ScriptedLLM(mixed(), numeric_answer())),
    )
    searched = {
        tuple(c.cik for c in plan.companies): [p.fiscal_year for p in plan.periods]
        for plan, _, _ in spy.retrieve_calls
    }
    assert searched == {(HOME_DEPOT,): [2023], (WALMART,): [2022]}
    half = -(-cfg(ScriptedLLM(mixed(), numeric_answer())).top_k // 2)
    assert {c.top_k for _, _, c in spy.retrieve_calls} == {half}


@pytest.mark.parametrize(
    "wording", ["the year before", "trailing twelve months", "fiscal 2023 and the year before"]
)
def test_mixed_calendars_never_drop_relative_wording_beside_a_year(
    own_labels: None,  # noqa: F811
    wording: str,
) -> None:
    spy = Spy(CompileOutcome(results=[result()]))
    answer = made(spy).answer(
        "Compare Walmart and Home Depot revenue in fiscal 2023 and so on.",
        cfg(ScriptedLLM(mixed(intent="numeric", period_text=wording), numeric_answer())),
    )
    assert answer.refusal is not None and not spy.compile_calls


def test_an_early_refusal_keeps_year_keys_for_the_next_turn(
    own_labels: None,  # noqa: F811
) -> None:
    spy = Spy(CompileOutcome(results=[result()]))
    eng = made(spy)
    plan = numeric_plan(
        companies=[CompanyRef(mention="Walmart")],
        periods=[PeriodRef(fiscal_year=2023)],
        needs_clarification="Which figure?",
    )
    question = "How is Walmart doing in fiscal 2023?"
    eng.answer(question, cfg(ScriptedLLM(plan, numeric_answer())))
    kept_plan = eng.plan_for(question)
    assert kept_plan is not None and [p.fiscal_year for p in kept_plan.periods] == [2022]
    shown = in_own_labels(PreviousTurn(question=question, plan=kept_plan)).plan
    assert shown is not None and [p.fiscal_year for p in shown.periods] == [2023]


def test_mixed_companies_with_relative_wording_keep_no_year(
    own_labels: None,  # noqa: F811
) -> None:
    """One key is a different label for each company, so the next turn must not copy a number."""
    eng = made(Spy(CompileOutcome(results=[result()])))
    plan = mixed(intent="numeric", periods=[], period_text="last year")
    question = "Compare Walmart and Home Depot revenue last year."
    eng.answer(question, cfg(ScriptedLLM(plan, numeric_answer())))
    kept_plan = eng.plan_for(question)
    assert kept_plan is not None and kept_plan.periods == []


def test_asking_for_inputs_never_costs_the_answer_already_computed() -> None:
    class RankOnly(Spy):
        def compile(self, plan: QueryPlan, conn: Any, **kw: Any) -> CompileOutcome:
            if plan.operation != "rank":
                raise UnsupportedPlan("the plan names no company")
            return super().compile(plan, conn, **kw)

    spy = RankOnly(CompileOutcome(results=[result()]))
    plan = numeric_plan(
        companies=[],
        metrics=["net_margin"],
        operation="rank",
        periods=[PeriodRef(fiscal_year=2023)],
    )
    answer = made(spy).answer(
        "Rank companies by net margin in FY2023 and show the inputs.",
        cfg(ScriptedLLM(plan, numeric_answer())),
    )
    assert answer.refusal is None


def test_a_code_written_growth_sentence_names_its_base_year() -> None:
    growth = result("0.4").model_copy(
        update={"operation": "growth", "unit": "ratio", "metric": "revenue", "kind": "derived"}
    )
    spy = Spy(CompileOutcome(results=[growth]))
    plan = numeric_plan(
        metrics=["revenue"],
        operation="growth",
        periods=[PeriodRef(fiscal_year=2020), PeriodRef(fiscal_year=2024)],
    )
    remark = Answer(answer_markdown="A later filing restated it.", claims=[])
    answer = made(spy).answer(
        "Apple's revenue growth from FY2020 to FY2024?", cfg(ScriptedLLM(plan, remark))
    )
    assert "FY2024 from FY2020: " in answer.answer_markdown


def test_a_short_name_is_answered_with_the_company_it_was_read_as() -> None:
    spy = Spy(CompileOutcome(results=[result()]))
    plan = numeric_plan(
        companies=[CompanyRef(mention="aapl")], periods=[PeriodRef(fiscal_year=2024)]
    )
    eng = made(spy)
    answer = eng.answer("aapl net income FY2024?", cfg(ScriptedLLM(plan, numeric_answer())))
    assert [c for c in answer.caveats if c.startswith("Read 'aapl' as Apple")]


def test_a_month_end_day_is_not_added_to_the_numbers_an_answer_may_state(
    own_labels: None,  # noqa: F811
) -> None:
    spy = Spy(CompileOutcome(results=[value(WALMART, 2023, 7), value(APPLE, 2024, 8)]))
    eng = made(spy, fact_ends={7: date(2024, 1, 31), 8: date(2024, 9, 30)})
    invented = numeric_answer().model_copy(
        update={"answer_markdown": "Net income was $97.0 billion [1], up 31%."}
    )
    question = "Who earned more in fiscal 2024, Walmart or Apple?"
    eng.answer(
        question,
        cfg(
            ScriptedLLM(
                mixed(
                    intent="numeric",
                    periods=[PeriodRef(fiscal_year=2024)],
                    companies=[CompanyRef(mention="Walmart"), CompanyRef(mention="Apple")],
                ),
                invented,
            )
        ),
    )
    assert any("31" in v.detail for v in eng.diagnostics[question].violations)
