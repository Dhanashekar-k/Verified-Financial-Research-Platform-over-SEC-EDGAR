"""Equal-rules scoring (ADR-051): three outcome states, partial answers judged on content, the
legacy flag beside the new one, and ``eval.rejudge`` for the old results files."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from app.engine.answer import Answer, ChunkProvenance, Claim, Refusal
from app.llm.types import Usage
from eval import metrics, rejudge, run
from eval.judges.correctness import CorrectnessVerdict, judge_correctness
from eval.schemas import FinanceBenchRow, NarrativeRow, NumericRow, UnanswerableRow

D = Decimal
PROV = ChunkProvenance(type="chunk", chunk_id="a#1#0", quote="q")


def claim(value: str | None = "100", unit: str | None = "USD", kind: str = "numeric") -> Claim:
    return Claim(
        id="c1",
        kind=kind,  # type: ignore[arg-type]
        text="t",
        value=None if value is None else D(value),
        unit=unit,
        primary=True,
        provenance=PROV,
    )


def answer(
    *, claims: list[Claim] | None = None, refusal: bool = False, caveats: bool = False
) -> Answer:
    return Answer(
        answer_markdown="the answer text",
        claims=claims or [],
        refusal=Refusal(reason="partly unsupported") if refusal else None,
        caveats=["read from the filing text"] if caveats else [],
    )


def numeric_row(gold: str = "100") -> NumericRow:
    return NumericRow(
        id="n-1",
        question="q",
        qtype="single_value",
        cik=1,
        metric="m",
        fiscal_year=2022,
        fiscal_period="FY",
        gold_value=D(gold),
        unit="USD",
        tolerance_rel=D("0.0005"),
        tolerance_abs=D("0.5"),
        gold_fact_ids=[1],
        template_id="t",
        paraphrased=False,
        second_source_check="match",
    )


FB = FinanceBenchRow(
    id="fb-1",
    question="What was capex?",
    gold_answer="$1577.00",
    company="3M",
    doc_name="3M_2018_10K",
    evidence=[{"page": 60, "text": "capex 1,577"}],
    question_type="metrics-generated",
    reasoning="x",
)
UN = UnanswerableRow(id="un-1", question="Q?", reason="future_guidance", expected="refuse")


class FakeJudge:
    """Stands in for AccountingLLM: records each call, returns a fixed label."""

    mode = None

    def __init__(self, label: str = "correct") -> None:
        self.label, self.calls, self.ledger = label, 0, []

    def structured(
        self, role: str, system: str, messages: list[dict[str, Any]], schema: Any, **_: Any
    ):
        self.calls += 1
        usage = Usage(
            model="judge",
            input_tokens=10,
            cache_write_tokens=0,
            cache_read_tokens=0,
            output_tokens=5,
            cost_usd=D("0.001"),
            latency_ms=1,
        )
        self.ledger.append(usage)
        return CorrectnessVerdict(label=self.label, reason="r"), usage  # type: ignore[arg-type]


def scored(row: Any, ans: Answer | None, judge: FakeJudge | None = None, error: str | None = None):
    o = run.Outcome(row=row, set_name="x", split=None, answer=ans, error=error)
    run.score(o, judge, {})  # type: ignore[arg-type]
    return o


# --- states ----------------------------------------


@pytest.mark.parametrize(
    ("ans", "correct", "expected"),
    [
        (None, False, "abstained"),  # the system raised: no claim was made
        (answer(refusal=True), None, "abstained"),
        (answer(), None, "abstained"),  # no claim, no refusal: still no claim
        (answer(claims=[claim()]), True, "correct"),
        (answer(claims=[claim()]), False, "wrong"),
        (answer(claims=[claim()], refusal=True, caveats=True), True, "correct"),
        (answer(claims=[claim()], refusal=True), False, "wrong"),
        (answer(claims=[claim()]), None, None),  # the scorer failed: no state
    ],
)
def test_outcome_state(ans: Answer | None, correct: bool | None, expected: str | None) -> None:
    assert metrics.outcome_state(ans, correct) == expected


def test_unanswerable_states_keep_abstained_as_the_desired_one() -> None:
    assert metrics.outcome_state(answer(), None, unanswerable=True) == "abstained"
    assert (
        metrics.outcome_state(answer(claims=[claim()], refusal=True), None, unanswerable=True)
        == "correct"
    )
    assert metrics.outcome_state(answer(claims=[claim()]), None, unanswerable=True) == "wrong"


# --- scoring on content ----------------------------------------


def test_numeric_primary_claim_decides_whatever_refusal_or_caveats_it_carries() -> None:
    row = numeric_row()
    assert metrics.numeric_correct(answer(claims=[claim("100")], refusal=True, caveats=True), row)
    assert not metrics.numeric_correct(answer(claims=[claim("101")], refusal=True), row)
    assert not metrics.numeric_correct(answer(refusal=True), row)  # nothing was claimed
    assert not metrics.numeric_correct(answer(claims=[claim(kind="text", value=None)]), row)


def test_financebench_partial_answer_goes_to_the_judge_and_is_scored_on_content() -> None:
    judge = FakeJudge("correct")
    o = scored(FB, answer(claims=[claim(kind="text", value=None)], refusal=True), judge)
    assert judge.calls == 1
    assert o.scores["correct"] is True and o.scores["state"] == "correct"
    assert o.scores["refused"] is True and o.scores["correct_legacy"] is False  # old rule: zero


def test_financebench_answer_without_claims_costs_no_judge_call_and_abstains() -> None:
    judge = FakeJudge("correct")
    o = scored(FB, answer(refusal=True), judge)
    assert judge.calls == 0
    assert o.scores["correct"] is False and o.scores["state"] == "abstained"
    assert o.scores["correct_legacy"] is False


def test_judge_label_incorrect_on_a_claim_is_wrong_not_abstained() -> None:
    o = scored(FB, answer(claims=[claim(kind="text", value=None)]), FakeJudge("incorrect"))
    assert o.scores["state"] == "wrong"


def test_unanswerable_scoring_and_legacy_agree_with_the_old_flag() -> None:
    assert scored(UN, answer(refusal=True)).scores["state"] == "abstained"
    assert scored(UN, answer(refusal=True)).scores["correct"] is True
    fabricated = scored(UN, answer(claims=[claim()]))
    assert fabricated.scores["correct"] is False and fabricated.scores["state"] == "wrong"


def test_the_legacy_flag_on_unanswerable_is_only_a_refusal_object() -> None:
    """No claim, no refusal object: abstained (new rule), not a refusal (old rule)."""
    o = scored(UN, answer())
    assert o.scores["state"] == "abstained" and o.scores["correct"] is True
    assert o.scores["correct_legacy"] is False


def test_a_system_error_is_abstained_and_not_correct() -> None:
    o = scored(numeric_row(), None, error="RuntimeError: boom")
    assert o.scores["state"] == "abstained" and o.scores["correct"] is False


def test_judge_premise_correction_needs_a_claim() -> None:
    assert metrics.premise_corrected(answer(claims=[claim(kind="text", value=None)]), "correct")
    assert not metrics.premise_corrected(answer(), "correct")  # a refusal is not a correction
    assert not metrics.premise_corrected(answer(claims=[claim()]), "incorrect")
    with pytest.raises(ValueError):
        metrics.premise_corrected(answer(claims=[claim()]), "maybe")


def test_the_correctness_judge_short_circuits_only_on_no_claim() -> None:
    judge = FakeJudge("correct")
    verdict, usage = judge_correctness(judge, "q", "g", answer(refusal=True))  # type: ignore[arg-type]
    assert verdict.label == "refused" and usage.cost_usd == 0 and judge.calls == 0
    verdict, _ = judge_correctness(judge, "q", "g", answer(claims=[claim()], refusal=True))  # type: ignore[arg-type]
    assert verdict.label == "correct" and judge.calls == 1


# --- the results keys ----------------------------------------


def test_aggregate_reports_three_states_beside_every_old_key() -> None:
    judge = FakeJudge("correct")
    outcomes = [
        scored(numeric_row(), answer(claims=[claim("100")])),  # correct
        scored(numeric_row(), answer(claims=[claim("100")], refusal=True)),  # correct, legacy 0
        scored(numeric_row(), answer(claims=[claim("5")])),  # wrong
        scored(numeric_row(), answer(refusal=True)),  # abstained
    ]
    for o in outcomes:
        o.set_name = "numeric"
    fb = scored(FB, answer(claims=[claim(kind="text", value=None)], refusal=True), judge)
    fb.set_name = "financebench"
    nar = run.Outcome(
        row=NarrativeRow.model_construct(id="nar-1"), set_name="narrative", split=None
    )
    nar.answer = answer(refusal=True)
    nar.scores = {"coverage": 0.0, "state": "abstained"}
    nar2 = run.Outcome(
        row=NarrativeRow.model_construct(id="nar-2"), set_name="narrative", split=None
    )
    nar2.answer = answer(claims=[claim(kind="text", value=None)])
    nar2.scores = {"coverage": 1.0}
    run._finish_states(nar2)
    assert nar2.scores["state"] == "answered"
    sets = run.aggregate([*outcomes, fb, nar, nar2], None)

    n = sets["numeric"]
    assert (n.correct_rate, n.wrong_rate, n.abstain_rate) == (0.5, 0.25, 0.25)  # type: ignore[union-attr]
    assert n.correct_rate_ci95 is not None  # type: ignore[union-attr]
    assert n.accuracy == 0.5 and n.accuracy_legacy == 0.25  # type: ignore[union-attr]
    assert n.n_states == 4  # type: ignore[union-attr]
    assert sets["financebench"].accuracy == 1.0 and sets["financebench"].accuracy_legacy == 0.0  # type: ignore[union-attr]
    nr = sets["narrative"]
    assert nr.correct_rate is None and nr.wrong_rate is None and nr.abstain_rate == 0.5  # type: ignore[union-attr]
    assert sets["overall"].n == 5  # type: ignore[union-attr]  # narrative is not pooled
    assert "answerable_false_refusal" in sets and "claims" in sets


def test_a_failed_scorer_leaves_the_rates_alone() -> None:
    o = scored(numeric_row(), answer(claims=[claim("100")]))
    o.set_name = "numeric"
    bad = run.Outcome(row=numeric_row(), set_name="numeric", split=None, answer=answer())
    bad.scores = {"scoring_error": "ValueError: x", "state": "abstained"}
    res = run.state_rates([o, bad])
    assert res["n_states"] == 1 and res["correct_rate"] == 1.0


def test_per_question_rows_record_state_claims_and_caveats() -> None:
    o = scored(numeric_row(), answer(claims=[claim("100")], caveats=True))
    o.set_name = "numeric"
    from eval.schemas import RunConfig

    cfg = RunConfig(
        system="stub",
        system_version="0",
        composer="c",
        mode="replay",
        split="dev",
        sets=["numeric"],
    )
    pq = run.build_results([o], cfg, None, None, D(0)).per_question[0].model_dump()
    assert (
        pq["state"] == "correct"
        and pq["n_claims"] == 1
        and pq["caveats"] == ["read from the filing text"]
    )
    assert pq["correct_legacy"] is True


# --- rejudge ----------------------------------------


def _doc(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {"run_id": "2026-11-26T00-27-09Z_engine-0.6.1_haiku", "per_question": rows}


def _fb_row(i: str, *, correct: bool, refusal: str | None, md: str, **kw: Any) -> dict[str, Any]:
    return {
        "id": i,
        "set": "financebench",
        "correct": correct,
        "question": "q",
        "gold_answer": "g",
        "answer_markdown": md,
        "refusal": None if refusal is None else {"reason": refusal},
        **kw,
    }


def test_rejudge_picks_only_refusals_that_have_claims() -> None:
    doc = _doc(
        [
            _fb_row("a", correct=False, refusal="No data.", md="No data."),  # templated: no claim
            _fb_row("b", correct=False, refusal="Partly.", md="Capex was $1.5bn [1]. Partly."),
            _fb_row("c", correct=True, refusal=None, md="Capex was $1.5bn [1]."),  # no refusal
            _fb_row("d", correct=False, refusal="x", md="stuff", n_claims=0),  # exact: no claim
            _fb_row("e", correct=False, refusal="x", md="stuff", n_claims=2),  # exact: claims
            {
                "id": "n1",
                "set": "numeric",
                "correct": False,
                "refusal": {"reason": "r"},
                "answer_markdown": "t",
            },
        ]
    )
    assert [c.id for c in rejudge.candidates(doc)] == ["b", "e"]


def test_rejudge_rescoring_keeps_other_rows_and_marks_states() -> None:
    doc = _doc(
        [
            _fb_row("a", correct=False, refusal="No data.", md="No data."),
            _fb_row("b", correct=False, refusal="Partly.", md="Capex [1]. Partly."),
            _fb_row("c", correct=True, refusal=None, md="Capex [1]."),
            _fb_row("f", correct=False, refusal=None, md="Wrong [1]."),
            _fb_row("g", correct=False, refusal=None, md="", error="boom"),
        ]
    )
    rows = {r["id"]: r for r in rejudge.rescored_rows(doc, {"b": "correct"})}
    assert rows["a"]["state"] == "abstained" and rows["a"]["new_correct"] is False
    assert rows["b"]["old_correct"] is False and rows["b"]["new_correct"] is True
    assert rows["b"]["state"] == "correct"
    assert rows["c"]["state"] == "correct" and rows["f"]["state"] == "wrong"
    refused_label = {r["id"]: r for r in rejudge.rescored_rows(doc, {"b": "refused"})}
    assert refused_label["b"]["state"] == "abstained" and refused_label["b"]["new_correct"] is False
    assert rows["g"]["state"] == "abstained"
    s = rejudge.summarize(list(rows.values()))
    assert s["accuracy_old"] == 0.2 and s["accuracy_new"] == 0.4
    assert s["correct_rate"] == 0.4 and s["wrong_rate"] == 0.2 and s["abstain_rate"] == 0.4


def test_rejudge_end_to_end_writes_old_and_new_and_states_what_it_cannot_do(tmp_path: Path) -> None:
    doc = _doc(
        [
            _fb_row("b", correct=False, refusal="Partly.", md="Capex [1]. Partly."),
            _fb_row("a", correct=False, refusal="No data.", md="No data."),
            {
                "id": "n1",
                "set": "numeric",
                "correct": False,
                "refusal": {"reason": "r"},
                "answer_markdown": "t",
            },
        ]
    )
    src = tmp_path / "run.json"
    src.write_text(json.dumps(doc))
    found = rejudge.candidates(doc)
    judge = FakeJudge("correct")
    verdicts, errors = rejudge.run_judge(found, judge, None)  # type: ignore[arg-type]
    assert verdicts == {"b": "correct"} and errors == {} and judge.calls == 1
    out = rejudge.build_output(doc, src, found, verdicts, errors, "judge-model", D("0.001"))
    assert out["changed_ids"] == ["b"] and out["n_candidates"] == 1
    assert out["rubric_version"] == "correctness-v3"
    assert out["sets"]["financebench"]["accuracy_new"] == 0.5
    assert "NOT MEASURED" in out["numeric_rescore"]


def test_rejudge_judge_error_leaves_the_row_out_of_the_rates() -> None:
    doc = _doc(
        [
            _fb_row("b", correct=False, refusal="P.", md="Capex [1]. P."),
            _fb_row("c", correct=True, refusal=None, md="x [1]"),
        ]
    )
    out = rejudge.build_output(
        doc, Path("x.json"), rejudge.candidates(doc), {}, {"b": "LLMResponseError: x"}, "j", D(0)
    )
    assert out["n_judge_errors"] == 1 and out["sets"]["financebench"]["n_states"] == 1
