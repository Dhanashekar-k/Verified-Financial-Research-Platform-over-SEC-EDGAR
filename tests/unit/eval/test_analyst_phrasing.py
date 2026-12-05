"""Paraphrase drift checks, the cost cap, the 70% share, and the router pool."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.llm.client import LLMClient
from app.llm.stub import _STUBS, register_stub
from app.llm.types import LLMMode
from eval.gen.analyst import phrasing, pool
from eval.gen.analyst.core import Cand, normalize_question
from eval.gen.analyst.gold_numbers import make_number
from eval.gen.analyst.source import CompanyInfo
from eval.gen.make_numeric_set import Paraphrase
from eval.schemas import MissingGold, NumbersGold
from tests.unit.eval.analyst_run import EchoParaphraser

NAMES = {1: "Alderco Inc.", 2: "Birchco Corp."}
TICKERS: dict[int, str | None] = {1: "FKA", 2: "FKB"}
GOLD = NumbersGold(values=[make_number("v", Decimal(1), "USD")])


def cand(**kw) -> Cand:  # type: ignore[no-untyped-def]
    base = dict(
        family="A",
        subtype="A1",
        uid="u",
        template_id="t",
        question="q",
        ciks=(1,),
        division="retail",
        primary_fy=2023,
        fiscal_years=(2023,),
        fiscal_period="FY",
        metrics=("revenue",),
        gold=GOLD,
        must_keep=(("revenue", "sales"),),
    )
    base.update(kw)
    return Cand(**base)


def check(c: Cand, text: str) -> str | None:
    return phrasing.drift_check_for(c, NAMES, TICKERS)(text)


def test_a_faithful_paraphrase_passes() -> None:
    assert check(cand(), "Hey, how much sales did Alderco book in 2023?") is None


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("How much revenue did the firm book in 2023?", "company_lost:1"),
        ("How much revenue did Alderco book last year?", "year_lost:2023"),
        ("How much profit did Alderco book in 2023?", "lost:revenue"),
    ],
)
def test_drift_is_reported_with_its_reason(text: str, why: str) -> None:
    assert check(cand(), text) == why


def test_the_ticker_can_stand_in_for_the_name() -> None:
    assert check(cand(), "FKA revenue 2023?") is None


def test_every_year_of_a_multi_year_question_must_survive() -> None:
    c = cand(subtype="B3", fiscal_years=(2020, 2023))
    assert check(c, "Alderco revenue CAGR 2020 to 2023") is None
    assert check(c, "Alderco revenue CAGR since 2020") == "year_lost:2023"


def test_every_company_of_a_pair_must_survive() -> None:
    c = cand(subtype="D1", ciks=(1, 2))
    assert check(c, "Alderco or Birchco: more revenue in 2023?") is None
    assert check(c, "Alderco: more revenue in 2023?") == "company_lost:2"


def test_a_no_period_question_must_not_gain_a_year() -> None:
    c = cand(subtype="F5", fiscal_years=(2023,), extra={"no_year": True})
    assert check(c, "What is Alderco's revenue?") is None
    assert check(c, "What was Alderco's revenue in 2022?") == "year_invented"


def test_a_future_period_question_keeps_the_asked_year() -> None:
    c = cand(subtype="F3", fiscal_years=(), primary_fy=None, extra={"asked_year": 2026})
    assert check(c, "Alderco revenue for 2026?") is None
    assert check(c, "Alderco revenue for next year?") == "year_lost:2026"


def test_an_outside_company_must_keep_its_name() -> None:
    c = cand(subtype="F2", ciks=(), extra={"company_key": "name:Cargill"}, fiscal_years=(2023,))
    assert check(c, "What was Cargill's revenue in 2023?") is None
    assert check(c, "What was the firm's revenue in 2023?") == "company_lost"


def test_quarter_and_version_qualifiers_survive() -> None:
    q = cand(fiscal_period="Q2", subtype="A3")
    assert check(q, "Alderco revenue Q2 2023?") is None
    assert check(q, "Alderco revenue in the second quarter of 2023?") == "quarter_lost"
    r = cand(subtype="A2", must_keep=())
    assert check(r, "Alderco 2023, as originally reported and as restated?") is None
    assert check(r, "Alderco 2023?") == "version_qualifier_lost"


def test_false_premise_direction_survives() -> None:
    c = cand(subtype="F4", must_keep=(("revenue",), ("fall", "fell", "declin", "drop")))
    assert check(c, "Why did Alderco's revenue drop in 2023?") is None
    assert check(c, "Why did Alderco's revenue grow in 2023?") == "lost:fall"


def test_the_share_is_seeded_and_stable() -> None:
    ids = [f"id{i}" for i in range(100)]
    a = phrasing.choose_for_paraphrase(ids, 0.7, 13)
    assert len(a) == 70 and a == phrasing.choose_for_paraphrase(ids, 0.7, 13)
    assert a != phrasing.choose_for_paraphrase(ids, 0.7, 14)
    assert phrasing.choose_for_paraphrase(ids, 0.0, 13) == []


def test_run_paraphrase_keeps_accepted_and_reports_rejected() -> None:
    c = cand()
    items = {
        "ok": (
            "What was Alderco's revenue in 2023?",
            phrasing.drift_check_for(c, NAMES, TICKERS),
        ),
        "bad": (
            "What was Alderco's revenue in 2023?",
            phrasing.drift_check_for(c, NAMES, TICKERS),
        ),
    }
    n = {"i": 0}

    def alternate(q: str) -> str:
        n["i"] += 1
        return f"Please tell me: {q}" if n["i"] == 1 else "How is the company doing?"

    out, drift, spent = phrasing.run_paraphrase(
        EchoParaphraser(alternate),
        items,
        seed=13,
        max_usd=Decimal("1"),  # type: ignore[arg-type]
    )
    assert list(out) == ["ok"] and out["ok"].startswith("Please tell me")
    assert drift == {"bad": "year_lost:2023"} and spent == 0


def test_run_paraphrase_refuses_above_the_cap() -> None:
    items = {f"i{k}": ("What was Alderco's revenue in 2023?", lambda t: None) for k in range(50)}
    client = LLMClient(mode=LLMMode.stub)
    with pytest.raises(SystemExit, match="exceeds the cap"):
        phrasing.run_paraphrase(client, items, seed=13, max_usd=Decimal("0.0000001"))


def test_run_paraphrase_through_the_stub_llm_boundary() -> None:
    before = dict(_STUBS)
    register_stub(Paraphrase, lambda: Paraphrase(question="Alderco revenue 2023?"))
    try:
        items = {
            "a": (
                "What was Alderco's revenue in 2023?",
                phrasing.drift_check_for(cand(), NAMES, TICKERS),
            )
        }
        out, drift, _ = phrasing.run_paraphrase(
            LLMClient(mode=LLMMode.stub), items, seed=13, max_usd=Decimal("1")
        )
    finally:
        _STUBS.clear()
        _STUBS.update(before)
    assert out == {"a": "Alderco revenue 2023?"} and drift == {}


def test_f_missing_rows_can_be_paraphrased_too() -> None:
    c = cand(
        subtype="F1",
        gold=MissingGold(reason="not_reported", item="x", detail="d"),
        must_keep=(("inventor",),),
    )
    assert check(c, "How much inventory did Alderco have in 2023?") is None


# --- router pool ---


COS = [
    CompanyInfo(i, f"Fakeco {w} Inc.", f"FK{i}")
    for i, w in enumerate(["Alder", "Birch", "Cedar", "Dune", "Ember"])
]


def test_pool_is_deterministic_and_uses_a_different_seed_from_the_set() -> None:
    a = pool.build_pool(COS, set(), n=300)
    assert a == pool.build_pool(COS, set(), n=300)
    assert a != pool.build_pool(COS, set(), n=300, seed=13)
    assert pool.POOL_SEED == 29 != 13


def test_pool_covers_the_three_route_styles_and_has_no_label() -> None:
    rows = pool.build_pool(COS, set(), n=300)
    kinds = {r.kind for r in rows}
    assert kinds == {"numeric", "narrative", "hybrid"}
    assert {r.source for r in rows} == {"template_numeric", "template_narrative", "template_hybrid"}
    assert len(rows) == 300 and len({normalize_question(r.question) for r in rows}) == 300
    text = pool.pool_jsonl(rows)
    assert '"label"' not in text and '"kind"' not in text


def test_pool_never_emits_a_forbidden_question() -> None:
    first = pool.build_pool(COS, set(), n=200)
    forbidden = {normalize_question(r.question) for r in first[:150]}
    again = pool.build_pool(COS, forbidden, n=200)
    assert not forbidden & {normalize_question(r.question) for r in again}
    assert len(again) == 200


def test_paraphrases_join_the_pool_without_repeating_a_question() -> None:
    rows = pool.build_pool(COS, set(), n=50)
    by = {rows[0].id: "Totally new wording " + rows[0].question, rows[1].id: rows[1].question}
    out = pool.add_paraphrases(rows, by, forbidden=set())
    assert len(out) == 51 and out[-1].source == "paraphrase" and out[-1].id == "rp-00051"
    out2 = pool.add_paraphrases(rows, by, forbidden={normalize_question(by[rows[0].id])})
    assert len(out2) == 50  # a paraphrase that hits a forbidden question is dropped


def test_pool_paraphrase_drift_keeps_company_and_year() -> None:
    chk = pool.pool_drift_check("What was Fakeco Alder Inc.'s revenue in fiscal year 2023?", COS)
    assert chk("Fakeco Alder revenue FY2023?") is None
    assert chk("Fakeco Alder revenue last year?") == "year_lost:2023"
    assert chk("The company's revenue in 2023?") == "company_lost"


def test_a_pool_needs_three_companies() -> None:
    with pytest.raises(ValueError):
        pool.build_pool(COS[:2], set())


def test_the_readme_states_what_is_not_measured_and_the_cap_arithmetic() -> None:
    from pathlib import Path

    text = (Path(__file__).resolve().parents[3] / "eval/gen/analyst/README.md").read_text()
    assert "Time: `NOT MEASURED`" in text and "10 to 20 minutes" not in text
    assert "0.6 + 1.5 + 0.4 = $2.50" in text and "plus $0.4" not in text
    assert "cassettes under `eval/cassettes/analyst_v2_" in text
    assert "protected by the edit hook" in text and "not protected by a hook" not in text
    assert "extension tags" in text  # the F1 limit
