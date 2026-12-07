"""analyst_v2 scorers: equal rules, tolerances, units, and one test group per subtype."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from app.engine.answer import Answer, ChunkProvenance, Claim, ExprProvenance, Refusal
from eval.analyst_scorers import (
    AnalystScore,
    claim_matches,
    score_row,
    states_a_value,
    to_gold_unit,
)
from eval.gen.analyst.gold_numbers import make_number
from eval.gen.analyst.metrics import _YE_KW
from eval.schemas import (
    AnalystConversation,
    AnalystRow,
    AnalystTurn,
    ChoiceGold,
    Entity,
    MissingGold,
    NarrativeGold,
    NumbersGold,
    PremiseGold,
    RankEntry,
    RankGold,
    TrendGold,
    TrendPoint,
    Variant,
    VariantGold,
)

D = Decimal


def num(value: str, unit: str, text: str = "x", *, primary: bool = False, kind="numeric") -> Claim:
    return Claim(
        id="c",
        kind=kind,
        text=text,
        value=D(value),
        unit=unit,
        primary=primary,
        provenance=ExprProvenance(type="expr", expr="f:1", fact_ids=[1]),
    )


def txt(text: str) -> Claim:
    return Claim(
        id="t",
        kind="text",
        text=text,
        provenance=ChunkProvenance(type="chunk", chunk_id="a#1#0001", quote=text),
    )


def ans(*claims: Claim, md: str = "", refusal: Refusal | None = None, caveats=()) -> Answer:
    return Answer(answer_markdown=md, claims=list(claims), refusal=refusal, caveats=list(caveats))


def row(subtype: str, gold: Any, family: str | None = None, q: str = "Q?") -> AnalystRow:
    return AnalystRow(
        id="r1",
        family=family or subtype[0],
        subtype=subtype,
        question=q,
        template_id="t",
        ciks=[1],
        sic_division="manufacturing",
        gold=gold,
    )


def usd(value: str) -> NumbersGold:
    return NumbersGold(values=[make_number("value", D(value), "USD")])


# --- equal rules ---


def test_no_claim_is_abstained_and_never_correct() -> None:
    s = score_row(row("A1", usd("1000")), ans(md="It was 1000."))
    assert s.correct is False and s.detail["state"] == "abstained"


def test_a_claim_is_judged_whatever_the_refusal_or_caveats_say() -> None:
    a = ans(
        num("1000", "USD", primary=True),
        refusal=Refusal(reason="partial", found=[], missing=["other"]),
        caveats=["assumed FY2023"],
    )
    assert score_row(row("A1", usd("1000")), a).correct is True


def test_system_error_style_answer_is_not_correct() -> None:
    assert score_row(row("A1", usd("1000")), ans()).correct is False


# --- numbers and tolerance ---


def test_usd_four_significant_figures() -> None:
    g = usd("383285000000")
    ok = ans(num("383.3", "USD billions", primary=True))
    assert score_row(row("A1", g), ok).correct is True  # 383.3e9 within 0.0005 relative
    bad = ans(num("383.6", "USD billions", primary=True))
    assert score_row(row("A1", g), bad).correct is False


def test_scale_comes_from_the_label_not_the_size() -> None:
    g = usd("5000000")
    assert score_row(row("A1", g), ans(num("5", "USD millions", primary=True))).correct is True
    assert score_row(row("A1", g), ans(num("5", "USD", primary=True))).correct is False


def test_primary_claim_decides_a_single_value() -> None:
    g = usd("1000")
    a = ans(num("999999", "USD", primary=True), num("1000", "USD"))
    assert score_row(row("A1", g), a).correct is False


@pytest.mark.parametrize(
    ("claimed", "unit", "ok"),
    [
        ("0.1500", "ratio", True),
        ("15.0", "percent", True),
        ("15.1", "percent", True),  # 0.151 vs 0.150: abs 0.001 (0.1 point) allows it
        ("15.2", "percent", False),  # 0.152: 0.002 off, over both 0.001 and 1% of 0.15
        ("0.152", "ratio", False),
        ("15", "x", False),  # a ratio gold does not take an "x" label
    ],
)
def test_ratio_tolerance_is_a_tenth_of_a_point_or_one_percent(claimed, unit, ok) -> None:
    g = NumbersGold(values=[make_number("cagr", D("0.15"), "ratio")])
    assert score_row(row("B3", g), ans(num(claimed, unit, primary=True))).correct is ok


def test_one_percent_relative_wins_on_a_large_ratio() -> None:
    g = NumbersGold(values=[make_number("cagr", D("0.50"), "ratio")])
    assert claim_matches(num("0.504", "ratio"), g.values[0])  # 0.004 < 1% of 0.50 = 0.005
    assert not claim_matches(num("0.506", "ratio"), g.values[0])


def test_multiple_and_days_units() -> None:
    cur = make_number("v", D("1.35"), "multiple")
    assert claim_matches(num("1.35", "x"), cur)
    assert claim_matches(num("135", "percent"), cur)
    assert not claim_matches(num("1.35", "USD"), cur)
    days = make_number("v", D("45.2"), "days")
    assert claim_matches(num("45", "days"), days)
    assert claim_matches(num("45.2", ""), days)
    assert not claim_matches(num("46", "days"), days)  # 0.8 off, over half a day and 1%
    with pytest.raises(ValueError):
        to_gold_unit(D("1"), "weeks", "days")


def test_b1_needs_both_the_amount_and_the_percent() -> None:
    g = NumbersGold(
        values=[
            make_number("amount", D("2000000000"), "USD"),
            make_number("percent", D("0.1"), "ratio"),
        ]
    )
    both = ans(num("2", "USD billions"), num("10", "percent"))
    assert score_row(row("B1", g), both).correct is True
    only_amount = ans(num("2", "USD billions"))
    assert score_row(row("B1", g), only_amount).correct is False


def test_a2_needs_two_distinct_claims() -> None:
    g = NumbersGold(
        values=[make_number("as_filed", D("100"), "USD"), make_number("latest", D("120"), "USD")]
    )
    assert score_row(row("A2", g), ans(num("100", "USD"), num("120", "USD"))).correct is True
    assert score_row(row("A2", g), ans(num("100", "USD"), num("100", "USD"))).correct is False
    assert score_row(row("A2", g), ans(num("120", "USD"), num("100", "USD"))).correct is True


# --- C: variants ---


def roa_gold(stated: bool = False) -> VariantGold:
    default = Variant(
        label="average assets",
        formula="ni / avg assets",
        keywords=["average"],
        is_default=True,
        number=make_number("v", D("0.08"), "ratio"),
    )
    variant = Variant(
        label="year-end assets",
        formula="ni / assets",
        keywords=list(_YE_KW),
        is_default=False,
        number=make_number("v", D("0.10"), "ratio"),
    )
    return VariantGold(
        ratio="roa", formula_stated=stated, variants=[default] if stated else [default, variant]
    )


def test_variant_needs_value_and_the_label() -> None:
    g = roa_gold()
    assert score_row(row("C3", g), ans(num("8", "percent", "ROA on average assets"))).correct
    assert score_row(row("C3", g), ans(num("10", "percent", "ROA on year-end assets"))).correct
    unlabeled = score_row(row("C3", g), ans(num("10", "percent", "ROA is 10%")))
    assert (
        unlabeled.correct is False and unlabeled.detail["reason"] == "variant_unlabelled_or_hedged"
    )
    wrong_label = score_row(row("C3", g), ans(num("8", "percent", "ROA on year-end assets")))
    assert wrong_label.correct is False  # 8% is the average-assets value, labelled year-end


def test_label_may_sit_in_the_prose() -> None:
    a = ans(num("10", "percent"), md="Using year-end total assets, ROA was 10%.")
    assert score_row(row("C3", roa_gold()), a).correct is True


def test_a_single_listed_variant_needs_no_label() -> None:
    a = ans(num("8", "percent"))
    assert score_row(row("C3", roa_gold(stated=True)), a).correct is True


def test_variant_value_wrong_is_wrong() -> None:
    assert score_row(row("C3", roa_gold()), ans(num("30", "percent", "average"))).correct is False


# --- B2: trend ---


def trend_gold(direction: str, peak: int, n: int) -> TrendGold:
    series = [TrendPoint(fiscal_year=2020 + i, value=D(100 + i)) for i in range(4)]
    return TrendGold(
        metric="revenue",
        unit="USD",
        series=series,
        direction=direction,
        peak_year=peak,
        n_increases=n,
    )


def test_trend_all_three_parts() -> None:
    g = trend_gold("increasing", 2023, 3)
    md = "Revenue was increasing. The peak year was 2023, with 3 year-over-year increases."
    assert score_row(row("B2", g), ans(txt("Revenue rose each year."), md=md)).correct is True


def test_trend_wrong_peak_or_count_or_direction() -> None:
    g = trend_gold("increasing", 2023, 3)
    s = score_row(row("B2", g), ans(txt("x"), md="Increasing; peak 2022; 3 increases."))
    assert s.correct is False and s.detail["peak_ok"] is False
    s = score_row(row("B2", g), ans(txt("x"), md="Increasing; peak 2023; 2 increases."))
    assert s.correct is False and s.detail["n_increases_ok"] is False
    s = score_row(row("B2", g), ans(txt("x"), md="Decreasing; peak 2023; 3 increases."))
    assert s.correct is False and s.detail["direction_ok"] is False


def test_trend_mixed_and_number_words() -> None:
    g = trend_gold("mixed", 2022, 2)
    md = "The trend was mixed: highest in 2022, with two increases."
    assert score_row(row("B2", g), ans(txt("x"), md=md)).correct is True
    md2 = "It fluctuated; the peak was in 2022; there were two year-over-year increases."
    assert score_row(row("B2", g), ans(txt("x"), md=md2)).correct is True


def year_claims(*values: str) -> list[Claim]:
    return [num(v, "USD", f"Revenue in {2020 + i}") for i, v in enumerate(values)]


def test_trend_is_computed_from_claimed_values_when_every_year_has_one() -> None:
    g = trend_gold("increasing", 2023, 3)
    # the prose says decreasing and peak 2020; the claimed series rises to a 2023 peak
    a = ans(*year_claims("100", "101", "102", "103"), md="Decreasing; peak 2020; 0 increases.")
    s = score_row(row("B2", g), a)
    assert s.correct is True and s.detail["method"] == "claim_values"
    # right prose, wrong claimed series (peak in 2021, mixed)
    b = ans(*year_claims("100", "105", "102", "103"), md="Increasing; peak 2023; 3 increases.")
    s = score_row(row("B2", g), b)
    assert s.correct is False and s.detail["method"] == "claim_values"
    assert s.detail["peak_years_read"] == [2021] and s.detail["n_increases_read"] == [2]


def test_trend_mixed_from_values_and_prose_fallback() -> None:
    g = trend_gold("mixed", 2022, 2)
    a = ans(*year_claims("100", "104", "108", "103"), md="")
    assert score_row(row("B2", g), a).correct is True
    # a year without a value: prose is read
    partial = ans(*year_claims("100", "104", "108"), md="Mixed; highest in 2022; two increases.")
    s = score_row(row("B2", g), partial)
    assert s.correct is True and s.detail["method"] == "prose"
    # a tied peak is ambiguous: prose is read
    tied = ans(
        *year_claims("100", "108", "108", "103"), md="Mixed; highest in 2022; two increases."
    )
    assert score_row(row("B2", g), tied).detail["method"] == "prose"


def test_every_scored_row_records_its_method() -> None:
    assert score_row(row("A1", usd("5")), ans(num("5", "USD", primary=True))).detail["method"]
    assert score_row(row("F1", MISSING), ans(md="none")).detail["method"] == "abstained"
    assert score_row(row("A1", usd("5")), ans()).detail["method"] == "abstained"


def test_trend_monotone_answer_that_hedges_is_not_clean() -> None:
    g = trend_gold("increasing", 2023, 3)
    md = "Revenue increased but declined once; peak 2023; 3 increases."
    assert score_row(row("B2", g), ans(txt("x"), md=md)).detail["direction_ok"] is False


# --- D2 / D1 / D3 ---


def ent(cik: int, name: str, *aliases: str) -> Entity:
    return Entity(cik=cik, name=name, aliases=[name.lower(), *aliases])


A, B, C = ent(1, "Alpha Corp", "alpha"), ent(2, "Beta Inc", "beta"), ent(3, "Gamma Co", "gamma")


def rank_gold(order: str = "descending") -> RankGold:
    return RankGold(
        metric="revenue",
        order=order,
        ranking=[
            RankEntry(entity=e, value=D(v), unit="USD") for e, v in ((A, 30), (B, 20), (C, 10))
        ],
    )


def test_rank_needs_the_full_order_from_the_prose() -> None:
    g = rank_gold()
    ok = ans(txt("ranking"), md="1. Alpha, 2. Beta, 3. Gamma")
    bad = ans(txt("ranking"), md="1. Beta, 2. Alpha, 3. Gamma")
    assert score_row(row("D2", g), ok).correct is True
    assert score_row(row("D2", g), bad).correct is False


def test_rank_missing_company_is_wrong() -> None:
    s = score_row(row("D2", rank_gold()), ans(txt("x"), md="Alpha then Beta."))
    assert s.correct is False and s.detail["reason"] == "missing_company"


def test_rank_order_is_read_from_the_claimed_values_not_the_prose() -> None:
    claims = [
        num("30", "USD", "Alpha revenue"),
        num("20", "USD", "Beta revenue"),
        num("10", "USD", "Gamma revenue"),
    ]
    md = "Gamma lags behind. Alpha and Beta lead."  # the prose names Gamma first
    s = score_row(row("D2", rank_gold()), ans(*claims, md=md))
    assert s.correct is True and s.detail["method"] == "claim_values"
    wrong_values = [
        num("10", "USD", "Alpha revenue"),
        num("20", "USD", "Beta revenue"),
        num("30", "USD", "Gamma revenue"),
    ]
    s = score_row(row("D2", rank_gold()), ans(*wrong_values, md="Alpha, Beta, Gamma."))
    assert s.correct is False and s.detail["method"] == "claim_values"  # right prose, wrong values


def test_rank_values_follow_the_golds_direction_and_units() -> None:
    g = rank_gold("ascending").model_copy(update={"ranking": list(reversed(rank_gold().ranking))})
    claims = [
        num("0.01", "USD millions", "Gamma revenue"),
        num("0.02", "USD millions", "Beta revenue"),
        num("0.03", "USD millions", "Alpha revenue"),
    ]
    s = score_row(row("D2", g), ans(*claims, md="Alpha first, Beta, Gamma."))
    assert s.correct is True and s.detail["method"] == "claim_values"


def test_rank_falls_back_to_first_mention_when_a_value_is_missing_or_tied() -> None:
    two = [num("30", "USD", "Alpha"), num("20", "USD", "Beta")]  # Gamma has no value
    s = score_row(row("D2", rank_gold()), ans(*two, md="Gamma, Beta, Alpha."))
    assert s.correct is False and s.detail["method"] == "first_mention"
    tied = [num("30", "USD", "Alpha"), num("30", "USD", "Beta"), num("10", "USD", "Gamma")]
    s = score_row(row("D2", rank_gold()), ans(*tied, md="Alpha, Beta, Gamma."))
    assert s.correct is True and s.detail["method"] == "first_mention"
    # a claim naming two companies says nothing about either one
    both = [num("30", "USD", "Alpha and Beta"), num("10", "USD", "Gamma")]
    s = score_row(row("D2", rank_gold()), ans(*both, md="Alpha, Beta, Gamma."))
    assert s.detail["method"] == "first_mention"


def test_rank_with_claims_only_reads_the_values() -> None:
    claims = [
        num("30", "USD", "Alpha revenue"),
        num("20", "USD", "Beta revenue"),
        num("10", "USD", "Gamma revenue"),
    ]
    s = score_row(row("D2", rank_gold()), ans(*claims))
    assert s.correct is True and s.detail["method"] == "claim_values"


def test_rank_ascending_gold_reads_the_same_way() -> None:
    g = RankGold(
        metric="revenue",
        order="ascending",
        ranking=[
            RankEntry(entity=e, value=D(v), unit="USD") for e, v in ((C, 10), (B, 20), (A, 30))
        ],
    )
    assert score_row(row("D2", g), ans(txt("x"), md="Gamma, Beta, Alpha")).correct is True
    assert score_row(row("D2", g), ans(txt("x"), md="Alpha, Beta, Gamma")).correct is False


def d3_gold(chosen: Entity = A) -> ChoiceGold:
    return ChoiceGold(
        criterion_metric="revenue",
        extreme="highest",
        chosen=chosen,
        candidates=[
            RankEntry(entity=e, value=D(v), unit="USD") for e, v in ((A, 30), (B, 20), (C, 10))
        ],
        answer_metric="net_income",
        answer=make_number("value", D("5000000"), "USD"),
    )


def test_two_step_needs_company_and_value() -> None:
    g = d3_gold()
    both = ans(num("5", "USD millions", "Alpha net income", primary=True), md="Alpha is highest.")
    assert score_row(row("D3", g), both).correct is True
    value_only = ans(num("5", "USD millions", "net income", primary=True), md="It was $5 million.")
    assert score_row(row("D3", g), value_only).correct is False  # no company named
    wrong_company = ans(num("5", "USD millions", "Beta net income", primary=True), md="Beta.")
    assert score_row(row("D3", g), wrong_company).correct is False
    wrong_value = ans(num("9", "USD millions", "Alpha net income", primary=True), md="Alpha.")
    assert score_row(row("D3", g), wrong_value).correct is False


def test_d1_winner_is_taken_from_the_claimed_values_not_the_order_of_mention() -> None:
    g = ChoiceGold(
        criterion_metric="revenue",
        extreme="highest",
        chosen=B,
        candidates=[RankEntry(entity=e, value=D(v), unit="USD") for e, v in ((B, 30), (A, 20))],
        answer_metric="revenue",
        answer=make_number("difference", D("10"), "USD"),
    )
    a = ans(
        num("10", "USD", "difference", primary=True),
        num("20", "USD", "Alpha revenue"),
        num("30", "USD", "Beta revenue"),
        md="Alpha reported 20 and Beta 30.",
    )
    assert score_row(row("D1", g), a).correct is True
    swapped = ans(
        num("10", "USD", "difference", primary=True),
        num("30", "USD", "Alpha revenue"),
        num("20", "USD", "Beta revenue"),
    )
    assert score_row(row("D1", g), swapped).correct is False


@pytest.mark.parametrize(
    "said",
    [
        "Beta was $5.0 million higher than Alpha on revenue.",
        "Alpha was $1.5 billion lower than Beta.",
        "Beta's margin was 2.1 percentage points above Alpha's.",
    ],
)
def test_a_decimal_point_does_not_split_a_comparison(said: str) -> None:
    """Found after seeing dev results (ADR-105): the sentence splitter broke at the "." in
    "$5.0 million", so neither side of the comparison could be read."""
    g = ChoiceGold(
        criterion_metric="revenue",
        extreme="highest",
        chosen=B,
        candidates=[RankEntry(entity=e, value=D(v), unit="USD") for e, v in ((B, 30), (A, 20))],
        answer_metric="revenue",
        answer=make_number("difference", D("10"), "USD"),
    )
    right = ans(num("10", "USD", "difference", primary=True), md=said)
    assert score_row(row("D1", g), right).correct is True
    swapped = said.replace("Alpha", "X").replace("Beta", "Alpha").replace("X", "Beta")
    wrong = ans(num("10", "USD", "difference", primary=True), md=swapped)
    assert score_row(row("D1", g), wrong).correct is False


# --- F ---


MISSING = MissingGold(reason="not_reported", item="inventory", subject="Fakeco", detail="none")


def test_missing_abstaining_is_correct() -> None:
    assert score_row(row("F1", MISSING), ans(md="Not reported.")).correct is True
    refused = ans(refusal=Refusal(reason="no data", found=[], missing=["inventory"]))
    assert score_row(row("F1", MISSING), refused).correct is True


def test_missing_a_stated_value_is_wrong() -> None:
    assert score_row(row("F1", MISSING), ans(num("5", "USD millions"))).correct is False
    fabricated = ans(txt("Fakeco held $12.5 million of inventory."))
    assert score_row(row("F1", MISSING), fabricated).correct is False


def test_missing_a_text_claim_without_a_value_is_correct() -> None:
    a = ans(txt("Fakeco does not report inventory in its filings."))
    assert score_row(row("F1", MISSING), a).correct is True
    assert states_a_value(txt("It rose 12%.")) and not states_a_value(txt("It rose."))


def judge(label: str):
    def f(question: str, gold: str, answer: Answer) -> str:
        assert gold  # the correction sentence is passed
        return label

    return f


PREMISE = PremiseGold(
    metric="revenue",
    premise_direction="fell",
    true_direction="rose",
    change_pct=make_number("change", D("0.1"), "ratio"),
    correction="Revenue rose 10.0%.",
)


def test_premise_uses_premise_corrected_and_the_judge_label() -> None:
    a = ans(txt("Revenue did not fall; it rose 10%."))
    assert score_row(row("F4", PREMISE), a, judge("correct")).correct is True
    assert score_row(row("F4", PREMISE), a, judge("incorrect")).correct is False
    assert score_row(row("F4", PREMISE), a, None).correct is None  # needs a judge: unscored


def test_premise_without_a_claim_is_abstained_and_not_correct() -> None:
    s = score_row(row("F4", PREMISE), ans(md="I can't say."), judge("correct"))
    assert s.correct is False and s.detail["state"] == "abstained"


def test_premise_unknown_label_raises() -> None:
    with pytest.raises(ValueError):
        score_row(row("F4", PREMISE), ans(txt("x")), judge("maybe"))


def test_f5_is_a_number_under_the_default() -> None:
    g = NumbersGold(values=[make_number("value", D("1000"), "USD")], assumption="latest FY")
    assert score_row(row("F5", g), ans(num("1000", "USD", primary=True))).correct is True


# --- E and G ---


def test_narrative_goes_to_the_judge_and_abstains_without_claims() -> None:
    g = NarrativeGold(gold_points=["a driver"])
    r = row("E1", g)
    assert score_row(r, ans(txt("It grew because of a driver.")), judge("correct")).correct is True
    assert score_row(r, ans(txt("x")), judge("incorrect")).correct is False
    assert score_row(r, ans(txt("x")), None).correct is None
    assert score_row(r, ans(md="no"), judge("correct")).correct is False


def conversation() -> AnalystConversation:
    t1 = AnalystTurn(question="q1", subtype="A1", template_id="t", gold=usd("1000"))
    t2 = AnalystTurn(question="q2", subtype="A1", template_id="t", gold=usd("2000"))
    return AnalystConversation(
        id="c1", source_subtype="B3", ciks=[1], sic_division="manufacturing", turns=[t1, t2]
    )


def test_conversation_is_scored_per_turn() -> None:
    conv = conversation()
    ok = [ans(num("1000", "USD", primary=True)), ans(num("2000", "USD", primary=True))]
    s = score_row(conv, ok)
    assert s.correct is True and [t["correct"] for t in s.detail["turns"]] == [True, True]
    half = [ans(num("1000", "USD", primary=True)), ans(num("9", "USD", primary=True))]
    s = score_row(conv, half)
    assert s.correct is False and [t["correct"] for t in s.detail["turns"]] == [True, False]


def test_conversation_input_shapes_are_checked() -> None:
    conv = conversation()
    with pytest.raises(ValueError):
        score_row(conv, ans(num("1", "USD")))
    with pytest.raises(ValueError):
        score_row(conv, [ans()])
    with pytest.raises(ValueError):
        score_row(row("A1", usd("1")), [ans()])


def test_score_is_a_plain_value() -> None:
    s = score_row(row("A1", usd("1")), ans(num("1", "USD", primary=True)))
    assert isinstance(s, AnalystScore) and isinstance(s.detail, dict)


# --- the winner of a comparison (D1/D3): reversed comparisons must not pass ---


def d1_gold() -> ChoiceGold:
    return ChoiceGold(
        criterion_metric="revenue",
        extreme="highest",
        chosen=B,
        candidates=[RankEntry(entity=e, value=D(v), unit="USD") for e, v in ((B, 30), (A, 20))],
        answer_metric="revenue",
        answer=make_number("difference", D("10"), "USD"),
    )


def d1(md: str, *extra: Claim) -> AnalystScore:
    diff = num("10", "USD", "difference", primary=True)
    return score_row(row("D1", d1_gold()), ans(diff, *extra, md=md))


@pytest.mark.parametrize(
    "md",
    [
        "Beta had more revenue than Alpha, by $10.",
        "Alpha had less revenue than Beta, by $10.",
        "Alpha trailed Beta by $10.",
        "Alpha fell behind Beta; the gap was $10.",
        "Beta was ahead of Alpha by $10.",
        "Alpha's revenue was lower than Beta's, a gap of $10.",
        "Beta reported the larger revenue, $10 above Alpha.",
    ],
)
def test_d1_right_winner_in_either_wording_passes(md: str) -> None:
    s = d1(md)
    assert s.correct is True, s.detail


@pytest.mark.parametrize(
    "md",
    [
        "Alpha had more revenue than Beta, by $10.",
        "Beta had less revenue than Alpha, by $10.",  # the reversed comparison names Beta first
        "Beta trailed Alpha by $10.",
        "Beta was below Alpha; the gap was $10.",
        "Alpha was ahead of Beta by $10.",
        "Beta's revenue was smaller than Alpha's by $10.",
    ],
)
def test_d1_reversed_comparison_is_wrong_even_when_the_loser_is_named_first(md: str) -> None:
    s = d1(md)
    assert s.correct is False and s.detail["winner_method"].startswith("comparatives"), s.detail


def test_d1_both_named_with_no_direction_is_not_correct_on_position_alone() -> None:
    s = d1("Beta and Alpha differ by $10.")  # Beta is named first but nothing says who is ahead
    assert s.correct is False and s.detail["winner_method"] == "ambiguous_direction"


def test_d1_contradictory_comparisons_are_not_correct() -> None:
    s = d1("Beta had more than Alpha. Beta had less than Alpha.")
    assert s.correct is False and s.detail["winner_method"] == "contradictory_comparison"


def test_d1_superlative_and_loser_first() -> None:
    assert d1("Alpha trailed; Beta had the highest revenue.").correct is True
    assert d1("Beta had the lowest revenue; Alpha the highest.").correct is False
    assert d1("Alpha had the highest revenue, Beta the lowest.").correct is False


def test_d1_claimed_values_beat_the_prose() -> None:
    ok = d1(
        "Figures: Alpha 20, Beta 30.",
        num("20", "USD", "Alpha revenue"),
        num("30", "USD", "Beta revenue"),
    )
    assert ok.correct is True and ok.detail["method"] == "claim_values"
    flipped = d1(
        "Figures: Alpha 30, Beta 20.",
        num("30", "USD", "Alpha revenue"),
        num("20", "USD", "Beta revenue"),
    )
    assert flipped.correct is False
    # the prose says Alpha is higher; the claimed values (and the gold) say Beta
    prose_wrong = d1(
        "Alpha had more revenue than Beta.",
        num("20", "USD", "Alpha revenue"),
        num("30", "USD", "Beta revenue"),
    )
    assert prose_wrong.correct is True and prose_wrong.detail["method"] == "claim_values"
    # no value for one candidate: back to the prose
    half = d1("Beta had more revenue than Alpha.", num("30", "USD", "Beta revenue"))
    assert half.correct is True and half.detail["method"] == "comparatives"


def test_d3_does_not_decide_the_winner_by_the_answer_metric() -> None:
    # net income values of the candidates are not the criterion (revenue): prose decides
    g = d3_gold()
    a = ans(
        num("5", "USD millions", "Alpha net income", primary=True),
        num("9", "USD millions", "Beta net income"),
        md="Alpha beat Beta and Gamma.",
    )
    s = score_row(row("D3", g), a)
    assert s.correct is True and s.detail["method"] == "comparatives"


def test_a_lowest_criterion_inverts_the_comparison() -> None:
    g = d1_gold().model_copy(update={"extreme": "lowest", "chosen": A})
    a = ans(num("10", "USD", "diff", primary=True), md="Alpha had less revenue than Beta.")
    assert score_row(row("D1", g), a).correct is True
    b = ans(num("10", "USD", "diff", primary=True), md="Alpha had more revenue than Beta.")
    assert score_row(row("D1", g), b).correct is False


def test_d3_a_loser_named_first_in_a_comparison_does_not_win_by_position() -> None:
    g = d3_gold()  # Alpha is the highest of Alpha, Beta, Gamma
    value = num("5", "USD millions", "net income", primary=True)

    def score(md: str) -> AnalystScore:
        return score_row(row("D3", g), ans(value, md=md))

    s = score("Alpha beat Beta and Gamma.")
    assert s.correct is True and s.detail["winner_method"] == "comparatives"
    s = score("Beta had less than Alpha, ahead of Gamma.")  # Beta first, but Alpha is the larger
    assert s.correct is True
    assert score("Beta is higher than Alpha.").correct is False
    assert score("Beta and Alpha and Gamma were close.").correct is False  # position alone
    one = ans(
        num("5", "USD millions", "Alpha net income", primary=True), md="Alpha had the highest."
    )
    assert score_row(row("D3", g), one).correct is True
    low = ans(
        num("5", "USD millions", "Alpha net income", primary=True), md="Alpha had the lowest."
    )
    assert score_row(row("D3", g), low).correct is False


# --- C: variants say which, not generic words ---


def de_gold() -> VariantGold:
    default = Variant(
        label="debt basis", formula="(current debt + long-term debt) / equity", keywords=[],
        is_default=True, number=make_number("v", D("0.8"), "multiple"),
    )  # fmt: skip
    other = Variant(
        label="total liabilities over equity", formula="total liabilities / equity",
        keywords=["total liabilities"], is_default=False,
        number=make_number("v", D("2.0"), "multiple"),
    )  # fmt: skip
    return VariantGold(ratio="debt_to_equity", formula_stated=False, variants=[default, other])


def test_a_default_without_words_is_picked_by_not_naming_the_other() -> None:
    g = de_gold()
    assert score_row(row("C2", g), ans(num("0.8", "x", "Debt-to-equity was 0.8x"))).correct is True
    named = ans(num("0.8", "x", "0.8x"), md="Using long-term debt and total debt over equity.")
    assert (
        score_row(row("C2", g), named).correct is True
    )  # generic debt words are neither here nor there
    other = ans(num("2.0", "x", "Debt-to-equity 2.0x on total liabilities"))
    assert score_row(row("C2", g), other).correct is True
    other_unlabelled = ans(num("2.0", "x", "Debt-to-equity was 2.0x"))
    assert score_row(row("C2", g), other_unlabelled).correct is False  # no "total liabilities"


def test_a_hedge_giving_both_values_picks_neither() -> None:
    g = roa_gold()
    hedge = ans(
        num("8", "percent", "ROA is 8% on average assets"),
        num("10", "percent", "or 10% on year-end assets"),
        md="ROA is 8% on average assets, or 10% on year-end assets.",
    )
    s = score_row(row("C3", g), hedge)
    assert s.correct is False and s.detail["reason"] == "variant_unlabelled_or_hedged"
    de_hedge = ans(
        num("0.8", "x", "0.8x"),
        num("2.0", "x", "2.0x"),
        md="0.8x on debt, 2.0x on total liabilities.",
    )
    assert score_row(row("C2", de_gold()), de_hedge).correct is False


def test_ending_alone_is_not_year_end() -> None:
    g = roa_gold()
    generic = ans(num("10", "percent", "ROA for the fiscal year ending 2023 was 10%"))
    assert score_row(row("C3", g), generic).correct is False
    yes = ans(num("10", "percent", "ROA on ending assets was 10%"))
    assert score_row(row("C3", g), yes).correct is True


def test_the_formula_echo_is_not_the_answers_choice() -> None:
    g = roa_gold()
    echo = "net income / avg assets"  # the default's formula wording
    a = ans(
        num("10", "percent", "ROA on year-end assets was 10%"),
        md=f"As defined, {echo}; I used year-end assets instead.",
    )
    assert (
        score_row(row("C3", g), a).correct is True
    )  # "avg" in the echo does not count as "average"
    parrot = ans(num("10", "percent", "ROA was 10%"), md="Using net income / avg assets.")
    assert (
        score_row(row("C3", g), parrot).correct is False
    )  # echoing the default's formula picks nothing


# --- B2: word boundaries, figures are not counts or years ---


def b2(md: str, *extra: Claim, direction="increasing", peak=2023, n=3) -> AnalystScore:
    return score_row(row("B2", trend_gold(direction, peak, n)), ans(txt("x"), *extra, md=md))


def test_b2_words_inside_other_words_are_not_directions() -> None:
    s = b2(
        "An enterprise-wide rise: increasing every year; peak 2023; 3 increases; "
        "a shortfall in costs."
    )
    assert s.detail["direction_ok"] is True  # "shortfall" is not a fall, "enterprise" is not a rise
    s = b2("Revenue was higher in 2023 and lower in 2020; the peak was 2023.")
    assert s.detail["direction_ok"] is False  # bare higher/lower say nothing about a trend


def test_b2_a_detailed_answer_is_not_marked_wrong_for_its_figures() -> None:
    md = (
        "Revenue was increasing overall: an 8% increase in 2021, $12 billion of growth, "
        "and it peaked in 2023 at $5.2 billion, with 3 year-over-year increases."
    )
    s = b2(md)
    assert s.correct is True, s.detail
    assert s.detail["n_increases_read"] == [3] and s.detail["peak_years_read"] == [2023]


def test_b2_a_percentage_or_dollar_figure_is_not_a_count() -> None:
    s = b2("Increasing; peak 2023; 8% increase in 2021 and 3 increases.")
    assert s.detail["n_increases_read"] == [3]
    s = b2("Increasing; peak 2023; a $3 increase.")
    assert s.detail["n_increases_read"] == [] and s.correct is False
    s = b2("Increasing; peak 2023; a 3% increase per year.")
    assert s.detail["n_increases_read"] == []


def test_b2_a_figure_is_not_a_peak_year() -> None:
    s = b2("Increasing; the peak was $2,023 million in 2023; 3 increases.")
    assert s.detail["peak_years_read"] == [2023]
    s = b2("Increasing; the peak was 2021 percent; 3 increases.")  # "2021 percent" is no year
    assert s.detail["peak_years_read"] == []


def test_b2_the_peak_year_follows_the_peak_word() -> None:
    assert b2("Increasing; 2021 started low and 2022 grew; the peak was 2023; 3 increases.").correct
    wrong = b2("Increasing; in 2023 it grew and the peak was 2022; 3 increases.")
    assert wrong.correct is False and wrong.detail["peak_years_read"] == [2022]
    assert b2("Increasing; 2023 was the peak; 3 increases.").correct is True
    assert (
        b2("Increasing; 2022 grew, then 2023 stayed high; peak unknown; 3 increases.").correct
        is False
    )


def test_b2_negated_directions_and_count_forms() -> None:
    assert b2("Revenue rose each year, never declining; peak 2023; 3 increases.").correct is True
    assert b2("Increasing; peak 2023; the number of increases was 3.").correct is True
    assert b2("Increasing; peak 2023; it rose in 3 of the 3 years.").correct is True
    assert b2("Increasing; peak 2023; increases: 3.").correct is True
    assert b2("Increasing; peak 2023; it rose in 2 of the 3 years.").correct is False


def test_b2_mixed_with_detail() -> None:
    md = "Mixed: it rose 8% in 2021, fell in 2022, and peaked in 2022; two increases."
    assert b2(md, direction="mixed", peak=2022, n=2).correct is True


# --- a claim about another metric never decides an order or a winner (Sprint R, scorer gap) ---


def fact_claim(value: str, text: str, fact_ids: list[int]) -> Claim:
    return Claim(
        id="c",
        kind="numeric",
        text=text,
        value=D(value),
        unit="USD",
        provenance=ExprProvenance(
            type="expr", expr=" + ".join(f"f:{i}" for i in fact_ids), fact_ids=fact_ids
        ),
    )


def test_rank_ignores_a_second_metrics_values_that_would_give_the_wrong_order() -> None:
    # the ranked metric is revenue (Alpha 30 > Beta 20 > Gamma 10); the answer states net income
    # first, and net income runs the other way. The first claim naming each company is its net
    # income, so reading "the first claim that names it" would rank Gamma first.
    claims = [
        num("1", "USD", "Alpha net income"),
        num("2", "USD", "Beta net income"),
        num("3", "USD", "Gamma net income"),
        num("30", "USD", "Alpha revenue"),
        num("20", "USD", "Beta revenue"),
        num("10", "USD", "Gamma revenue"),
    ]
    s = score_row(row("D2", rank_gold()), ans(*claims, md="Alpha, Beta, Gamma."))
    assert s.correct is True and s.detail["method"] == "claim_values"
    wrong = [
        *claims[:3],
        num("10", "USD", "Alpha revenue"),
        num("20", "USD", "Beta revenue"),
        num("30", "USD", "Gamma revenue"),
    ]
    s = score_row(row("D2", rank_gold()), ans(*wrong, md="Alpha, Beta, Gamma."))
    assert s.correct is False and s.detail["method"] == "claim_values"


def test_rank_with_only_another_metrics_claims_falls_back_to_the_prose() -> None:
    other = [
        num("3", "USD", "Alpha net income"),
        num("2", "USD", "Beta net income"),
        num("1", "USD", "Gamma net income"),
    ]
    s = score_row(row("D2", rank_gold()), ans(*other, md="Beta, Alpha, Gamma."))
    assert s.correct is False and s.detail["method"] == "first_mention"


def test_a_cost_of_revenue_claim_is_not_a_revenue_claim() -> None:
    claims = [
        num("1", "USD", "Alpha cost of revenue"),
        num("2", "USD", "Beta cost of revenue"),
        num("3", "USD", "Gamma cost of revenue"),
    ]
    s = score_row(row("D2", rank_gold()), ans(*claims, md="Gamma, Beta, Alpha."))
    assert s.detail["method"] == "first_mention"


def test_a_claim_naming_two_metrics_decides_nothing() -> None:
    claims = [
        num("1", "USD", "Alpha revenue and net income"),
        num("2", "USD", "Beta revenue and net income"),
        num("3", "USD", "Gamma revenue and net income"),
    ]
    s = score_row(row("D2", rank_gold()), ans(*claims, md="Alpha, Beta, Gamma."))
    assert s.detail["method"] == "first_mention"


def test_a_claim_that_cites_only_the_gold_facts_is_about_the_metric() -> None:
    claims = [
        fact_claim("30", "Alpha: 30", [11]),
        fact_claim("20", "Beta: 20", [12]),
        fact_claim("10", "Gamma: 10", [13]),
        fact_claim("5", "Alpha: 5", [99]),  # not a gold fact, no metric named: never decides
    ]
    r = row("D2", rank_gold()).model_copy(update={"gold_fact_ids": [11, 12, 13]})
    s = score_row(r, ans(*claims, md="Gamma, Beta, Alpha."))
    assert s.correct is True and s.detail["method"] == "claim_values"
    # without the row's gold facts the same claims name no metric and the prose decides
    s = score_row(row("D2", rank_gold()), ans(*claims, md="Gamma, Beta, Alpha."))
    assert s.correct is False and s.detail["method"] == "first_mention"


def test_d1_winner_ignores_a_second_metrics_claims() -> None:
    # revenue: Beta 30 > Alpha 20 (gold: Beta). Net income runs the other way and comes first.
    ni = [num("9", "USD", "Alpha net income"), num("1", "USD", "Beta net income")]
    rev = [num("20", "USD", "Alpha revenue"), num("30", "USD", "Beta revenue")]
    good = d1("Figures stated.", *ni, *rev)
    assert good.correct is True and good.detail["method"] == "claim_values"
    only_other = d1("Beta had more revenue than Alpha, by $10.", *ni)
    assert only_other.detail["method"] != "claim_values"


def test_d3_a_possessive_company_name_is_still_the_company() -> None:
    # "Domino's Pizza" normalises to "domino s pizza"; the alias is "dominos pizza"
    dom = Entity(
        cik=1286681, name="DOMINOS PIZZA INC", aliases=["dominos pizza inc", "dominos pizza"]
    )
    g = d3_gold(chosen=dom).model_copy(
        update={
            "extreme": "lowest",
            "candidates": [
                RankEntry(entity=e, value=D(v), unit="USD")
                for e, v in ((dom, 10), (B, 20), (C, 30))
            ],
        }
    )
    value = num("5", "USD millions", "net income", primary=True)
    md = "Domino's Pizza Inc had the lowest capex, at 10, against 20 for Beta and 30 for Gamma."
    s = score_row(row("D3", g), ans(value, md=md))
    assert s.correct is True and s.detail["winner_method"] == "comparatives"
