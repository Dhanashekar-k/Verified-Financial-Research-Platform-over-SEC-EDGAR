"""The cascade, the router spec, the narrative rules and the ONNX classifier (ADR-074)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.engine.entities.resolve_company import CompanyIndex
from app.engine.router.cascade import Cascade, parse_router_spec
from app.engine.router.rules import rule_plan

CLASSES = ("numeric", "narrative", "hybrid", "out_of_scope")
FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "entities" / "companies.csv"


class Probs:
    classes = CLASSES

    def __init__(self, *p: float) -> None:
        self.p = np.array(p)

    def predict_proba(self, embedding: np.ndarray) -> np.ndarray:
        return self.p


VEC = np.zeros(384, dtype=np.float32)


def test_at_or_above_tau_the_classifier_decides() -> None:
    r = Cascade(Probs(0.1, 0.8, 0.05, 0.05), 0.8).route(VEC, "q")  # exactly tau counts
    assert (r.label, r.source, r.top) == ("narrative", "classifier", "narrative")
    assert r.confidence == pytest.approx(0.8)


def test_below_tau_it_defers_and_keeps_the_number_that_caused_it() -> None:
    r = Cascade(Probs(0.4, 0.3, 0.2, 0.1), 0.8).route(VEC, "q")
    assert (r.label, r.source, r.top) == (None, "planner", "numeric")
    assert r.confidence == pytest.approx(0.4)


def test_a_fallback_supplies_the_label_below_tau_and_is_never_called_above_it() -> None:
    calls: list[str] = []

    def fallback(q: str) -> str:
        calls.append(q)
        return "hybrid"

    assert Cascade(Probs(0.4, 0.3, 0.2, 0.1), 0.8).route(VEC, "why?", fallback).label == "hybrid"
    Cascade(Probs(0.97, 0.01, 0.01, 0.01), 0.8).route(VEC, "again", fallback)
    assert calls == ["why?"]


def test_the_share_decided_locally_falls_as_tau_rises() -> None:
    rng = np.random.default_rng(0)
    rows = rng.dirichlet(np.ones(4) * 0.4, size=400)
    shares = []
    for tau in (0.5, 0.7, 0.9, 0.99):
        c = Cascade(Probs(*rows[0]), tau)
        local = 0
        for p in rows:
            c.classifier = Probs(*p)  # type: ignore[assignment]
            local += c.route(VEC, "q").source == "classifier"
        shares.append(local / len(rows))
    assert shares == sorted(shares, reverse=True) and shares[0] > shares[-1]


@pytest.mark.parametrize("tau", [0.0, -0.1, 1.01])
def test_a_tau_outside_zero_to_one_is_refused(tau: float) -> None:
    with pytest.raises(ValueError, match="tau"):
        Cascade(Probs(1, 0, 0, 0), tau)


def test_the_router_spec() -> None:
    assert parse_router_spec(None) is None and parse_router_spec("planner") is None
    assert parse_router_spec("onnx+llm@0.7") == 0.7
    for bad in ("onnx", "onnx+llm@", "onnx+llm@1.5", "onnx+llm@0", "classifier@0.5"):
        with pytest.raises(ValueError):
            parse_router_spec(bad)


# --- the narrative rules -------------------------------------------------------------------------


def idx() -> CompanyIndex:
    return CompanyIndex.from_csv(FIXTURE)


def test_rules_place_a_company_and_the_years_written() -> None:
    plan = rule_plan(
        "What did Apple say about supply chain risk in its fiscal year 2023 10-K?", idx()
    )
    assert plan is not None and plan.intent == "narrative"
    assert [c.cik for c in plan.companies] == [320193]
    assert [p.fiscal_year for p in plan.periods] == [2023]
    assert plan.narrative_topics and plan.metrics == []
    both = rule_plan("Compare what Apple said about inflation in FY2022 and 2023", idx())
    assert both is not None and [p.fiscal_year for p in both.periods] == [2022, 2023]


def test_rules_decline_what_they_cannot_place() -> None:
    i = idx()
    assert rule_plan("what did the company say about tariffs", i) is None  # no company
    assert rule_plan("What did Apple say about tariffs last year?", i) is None  # relative
    assert rule_plan("What did Apple say about tariffs in Q3?", i) is None  # a quarter
    assert rule_plan("What did Zzyzx Quantum say about tariffs?", i) is None  # unknown company


def test_a_word_that_is_a_ticker_in_lower_case_is_not_a_company() -> None:
    assert rule_plan("what did all the analysts say about it", idx()) is None


def test_rules_decline_a_name_they_cannot_place_and_a_span_of_years() -> None:
    i = idx()
    # one company is known, the other is not: the planner decides, never "Apple only"
    assert rule_plan("What did Apple and Zzyzx Quantum say about tariffs in 2023?", i) is None
    # a span would lose the middle year
    assert rule_plan("How did Apple describe risks from 2021 to 2023?", i) is None
    assert rule_plan("How did Apple describe risks in 2021-2023?", i) is None
    # a capitalised word that is not a company is a reason to decline too
    assert rule_plan("What did Apple say about Risk Factors in 2023?", i) is None


def test_rules_read_a_possessive_and_a_conjunction_without_eating_them() -> None:
    plan = rule_plan("Compare Apple's and Microsoft's risk factors in 2023", idx())
    assert plan is not None
    assert [c.mention for c in plan.companies] == ["Apple", "Microsoft"]
