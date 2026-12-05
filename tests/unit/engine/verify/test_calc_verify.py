"""Check 1 for a ``calc`` claim (ADR-057): the verifier re-runs the calculator over the live facts
and the passages the composer was shown, and compares with the stated value. Each error type of
the injected set has a test here: a scale error and an arithmetic error on a calc's inputs."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.engine.answer import Answer, CalcInput, CalcProvenance, Claim
from app.engine.compose.calc import resolve_calcs
from app.engine.verify.models import CheckOutcome, Evidence, VerifyConfig
from app.engine.verify.numeric import check_numeric
from app.engine.verify.pipeline import verify_answer
from tests.unit.engine.verify import verify_cases as vc

D = Decimal
CFG = VerifyConfig()
CHUNK_ID = "calc-chunk"
TABLE = (
    "CONSOLIDATED BALANCE SHEETS (in millions, except per share data)\n"
    "Total current assets 1,577 1,402\nTotal current liabilities 800 790"
)
ASSET_FACT = 5001


def inputs(**changes: object) -> list[CalcInput]:
    x1 = {
        "ref": "x1",
        "chunk_id": CHUNK_ID,
        "quote": "Total current assets 1,577",
        "number": "1,577",
        "scale": "millions",
    }
    x2 = {"ref": "x2", "fact_id": ASSET_FACT}
    return [CalcInput(**{**x1, **changes}), CalcInput(**x2)]


def evidence(*, table: str = TABLE, cik: int | None = vc.APPLE, fact_value: str = "800000000"):
    return vc.evidence(
        vc.fact(ASSET_FACT, fact_value, tag="LiabilitiesCurrent"),
        chunks=[vc.chunk(table, chunk_id=CHUNK_ID, cik=cik)],
    )


def calc_claim(
    expr: str = "x1 / x2",
    *,
    ins: list[CalcInput] | None = None,
    table: str = TABLE,
    display_unit: str | None = "multiple",
    unit: str = "ratio",
    text: str = "Apple's current ratio was {c1}.",
) -> Claim:
    """A calc claim as the engine leaves it: ``resolve_calcs`` has filled ``value`` and
    ``display`` from code."""
    claim = Claim(
        id="c1",
        kind="numeric_derived",
        text=text,
        unit=unit,
        provenance=CalcProvenance(
            type="calc",
            expr=expr,
            inputs=ins or inputs(),
            display_unit=display_unit,  # type: ignore[arg-type]
        ),
    )
    answer, problems = resolve_calcs(
        Answer(answer_markdown="{c1}", claims=[claim]),
        {ASSET_FACT: D(800_000_000)},
        {CHUNK_ID: table},
    )
    assert not problems, problems
    return answer.claims[0]


def run(claim: Claim, ev: Evidence | None = None, *, allowed: frozenset[int] | None = None):
    ctx = vc.context([], vc.plan(intent="hybrid"), allowed=allowed)
    return check_numeric(claim, ev or evidence(), ctx, CFG)


def assert_passes(outcome: CheckOutcome) -> None:
    checks = outcome.checks
    assert (checks.provenance_exec, checks.metadata_match, checks.number_in_text) == ("pass",) * 3
    assert outcome.passed and not outcome.reason


def test_a_correct_calc_is_kept_and_written_in_its_display_unit() -> None:
    claim = calc_claim()
    assert claim.display == "1.97x" and claim.value == D(1577_000_000) / D(800_000_000)
    assert_passes(run(claim))


def test_a_percent_calc_is_kept_too() -> None:
    claim = calc_claim(
        "x1 / x2", display_unit=None, text="Apple's current assets were {c1} of its liabilities."
    )
    assert claim.display == "197.1%"
    assert_passes(run(claim))


def test_bad_arithmetic_on_the_inputs_is_dropped() -> None:
    """The expression is changed after the value was computed: re-execution disagrees."""
    claim = calc_claim()
    changed = claim.provenance.model_copy(update={"expr": "x1 * x2"})  # type: ignore[union-attr]
    outcome = run(claim.model_copy(update={"provenance": changed}))
    assert outcome.checks.provenance_exec == "fail" and not outcome.passed


def test_a_stated_value_that_is_not_what_the_inputs_give_is_dropped() -> None:
    claim = calc_claim().model_copy(update={"value": D("19.7125"), "display": "19.71x"})
    assert run(claim).checks.provenance_exec == "fail"


@pytest.mark.parametrize("scale", ["thousands", "billions", "units"])
def test_a_scale_the_passage_does_not_declare_is_dropped(scale: str) -> None:
    """The writer's scale is wrong for the table ("in millions"): code refuses to evaluate it, so
    the verifier cannot reproduce the value (``CalcError`` -> a failed provenance_exec)."""
    claim = calc_claim()
    ins = inputs(scale=scale)
    changed = claim.provenance.model_copy(update={"inputs": ins})  # type: ignore[union-attr]
    outcome = run(claim.model_copy(update={"provenance": changed}))
    assert outcome.checks.provenance_exec == "fail"
    assert "cannot be re-run" in outcome.reason


def test_a_number_misread_in_the_quote_is_dropped() -> None:
    claim = calc_claim()
    changed = claim.provenance.model_copy(  # type: ignore[union-attr]
        update={"inputs": inputs(number="157")}
    )
    assert run(claim.model_copy(update={"provenance": changed})).checks.provenance_exec == "fail"


def test_a_passage_whose_scale_changed_is_dropped() -> None:
    """The live passage says thousands where the claim was computed with millions."""
    ev = evidence(table=TABLE.replace("in millions", "in thousands"))
    assert run(calc_claim(), ev).checks.provenance_exec == "fail"


def test_a_fact_input_that_is_not_on_record_is_dropped() -> None:
    ev = Evidence(chunks=evidence().chunks)
    outcome = run(calc_claim(), ev)
    assert outcome.checks.provenance_exec == "fail" and "not on record" in outcome.reason


def test_a_fact_input_that_changed_in_the_live_row_is_dropped() -> None:
    assert run(calc_claim(), evidence(fact_value="900000000")).checks.provenance_exec == "fail"


def test_a_passage_the_composer_was_not_shown_is_dropped() -> None:
    assert run(calc_claim(), Evidence(facts=evidence().facts)).checks.provenance_exec == "fail"


def test_an_input_from_another_companys_passage_fails_metadata() -> None:
    outcome = run(calc_claim(), evidence(cik=vc.MICROSOFT), allowed=frozenset({vc.APPLE}))
    assert outcome.checks.provenance_exec == "pass" and outcome.checks.metadata_match == "fail"


def test_a_fact_of_another_company_fails_metadata() -> None:
    ev = vc.evidence(
        vc.fact(ASSET_FACT, "800000000", cik=vc.MICROSOFT, tag="LiabilitiesCurrent"),
        chunks=[vc.chunk(TABLE, chunk_id=CHUNK_ID)],
    )
    assert run(calc_claim(), ev, allowed=frozenset({vc.APPLE})).checks.metadata_match == "fail"


def test_a_text_that_states_another_number_fails_number_in_text() -> None:
    claim = calc_claim().model_copy(update={"text": "Apple's current ratio was 3.50x."})
    outcome = run(claim)
    assert outcome.checks.provenance_exec == "pass" and outcome.checks.number_in_text == "fail"


def test_a_calc_with_no_valid_unit_is_dropped() -> None:
    claim = calc_claim().model_copy(update={"unit": "EUR"})
    assert run(claim).checks.provenance_exec == "fail"


def test_through_the_pipeline_a_bad_calc_is_dropped_with_a_caveat_and_the_rest_stays() -> None:
    good = calc_claim()
    bad = good.model_copy(update={"id": "c2", "value": D("9"), "display": "9.00x"})
    answer = Answer(answer_markdown="composer prose", claims=[good, bad])
    ctx = vc.context([], vc.plan(intent="hybrid"))
    verified, report = verify_answer(answer, evidence(), ctx, CFG)
    assert [c.id for c in verified.claims] == ["c1"] and verified.refusal is None
    assert report.status == "partially_verified" and report.dropped_by_check == {
        "provenance_exec": 1
    }
    assert verified.caveats == [
        "One statement was removed from this answer (its figure could not be recomputed from "
        "the facts it cites)."
    ]


# --- what else the text of a calc claim may say (review findings, ADR-057) -----------------------


@pytest.mark.parametrize(
    "text",
    [
        "Apple's current ratio was {c1}, up from 9.99x last year.",  # an invented second figure
        "Apple's current ratio was {c1} on revenue of $999 billion.",
        "Apple's current ratio fell 40% to {c1}.",
    ],
)
def test_another_number_in_a_calc_text_must_be_the_result_or_an_input(text: str) -> None:
    outcome = run(calc_claim(text=text))
    assert outcome.checks.number_in_text == "fail" and "nothing supports" in outcome.reason


def test_an_input_figure_may_be_named_in_the_text() -> None:
    text = "Apple's current assets of $1,577 million over liabilities gave {c1}."
    assert_passes(run(calc_claim(text=text)))


def test_a_calc_text_may_not_name_another_year() -> None:
    outcome = run(calc_claim(text="Apple's FY2019 current ratio was {c1}."))
    assert outcome.checks.metadata_match == "fail" and "wrong year (2019)" in outcome.reason


def test_a_calc_text_may_not_name_another_company() -> None:
    outcome = run(calc_claim(text="Microsoft's current ratio was {c1}."))
    assert outcome.checks.metadata_match == "fail" and "another company" in outcome.reason


def test_a_calc_unit_must_be_what_its_fact_inputs_give() -> None:
    """Two USD facts divided are a ratio; a claim that calls the result USD is dropped (its display
    would read "$2")."""
    ins = [CalcInput(ref="x1", fact_id=ASSET_FACT), CalcInput(ref="x2", fact_id=ASSET_FACT + 1)]
    ev = vc.evidence(
        vc.fact(ASSET_FACT, "1577000000", tag="AssetsCurrent"),
        vc.fact(ASSET_FACT + 1, "800000000", tag="LiabilitiesCurrent"),
    )
    claim = Claim(
        id="c1", kind="numeric_derived", text="Apple's current ratio was {c1}.", unit="ratio",
        provenance=CalcProvenance(type="calc", expr="x1 / x2", inputs=ins),
    )  # fmt: skip
    good = resolve_calcs(
        Answer(answer_markdown="{c1}", claims=[claim]),
        {i.fact_id: ev.facts[i.fact_id].value for i in ins}, {},
    )[0].claims[0]  # fmt: skip
    assert_passes(run(good, ev))
    bad = good.model_copy(update={"unit": "USD", "display": "$2"})
    outcome = run(bad, ev)
    assert outcome.checks.metadata_match == "fail" and "unit" in outcome.reason


def test_a_difference_of_two_usd_facts_is_usd_not_a_ratio() -> None:
    ins = [CalcInput(ref="x1", fact_id=ASSET_FACT), CalcInput(ref="x2", fact_id=ASSET_FACT + 1)]
    ev = vc.evidence(
        vc.fact(ASSET_FACT, "1577000000", tag="AssetsCurrent"),
        vc.fact(ASSET_FACT + 1, "800000000", tag="LiabilitiesCurrent"),
    )
    claim = Claim(
        id="c1", kind="numeric_derived", text="Apple's working capital was {c1}.", unit="USD",
        provenance=CalcProvenance(type="calc", expr="x1 - x2", inputs=ins),
    )  # fmt: skip
    done = resolve_calcs(
        Answer(answer_markdown="{c1}", claims=[claim]),
        {i.fact_id: ev.facts[i.fact_id].value for i in ins}, {},
    )[0].claims[0]  # fmt: skip
    assert_passes(run(done, ev))
    wrong = done.model_copy(update={"unit": "ratio", "display": "77700.0%"})
    assert run(wrong, ev).checks.metadata_match == "fail"
