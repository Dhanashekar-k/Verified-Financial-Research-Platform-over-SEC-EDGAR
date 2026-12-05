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
        keywords=["year-end", "year end"],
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
    assert unlabeled.correct is False and unlabeled.detail["reason"] == "variant_unlabelled"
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


def test_rank_reads_claim_order_when_every_company_has_a_claim() -> None:
    claims = [
        num("30", "USD", "Alpha revenue"),
        num("20", "USD", "Beta revenue"),
        num("10", "USD", "Gamma revenue"),
    ]
    md = "Gamma lags behind. Alpha and Beta lead."  # the prose order is misleading
    s = score_row(row("D2", rank_gold()), ans(*claims, md=md))
    assert s.correct is True and s.detail["method"] == "claims"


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
