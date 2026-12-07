"""A scorer that reads claim values must not call an answer correct when the text a reader sees
still holds an unfilled placeholder (Track L). 11 of 12 answers with a raw ``{r1}`` were scored
correct because the claim carried the right value.
"""

from __future__ import annotations

from decimal import Decimal

from app.engine.answer import Answer, Claim, ExprProvenance
from eval.analyst_scorers import score_row
from eval.gen.analyst.gold_numbers import make_number
from eval.metrics import numeric_correct
from eval.schemas import AnalystRow, MissingGold, NumbersGold
from tests.unit.eval.test_metrics import row as numeric_row

D = Decimal


def claim(value: str = "383285000000") -> Claim:
    return Claim(
        id="c1",
        kind="numeric",
        text="Revenue was $383.3 billion.",
        value=D(value),
        unit="USD",
        primary=True,
        provenance=ExprProvenance(type="expr", expr="f:1", fact_ids=[1]),
    )


def answer(markdown: str, *, caveats: list[str] | None = None) -> Answer:
    return Answer(answer_markdown=markdown, claims=[claim()], caveats=caveats or [])


def analyst_row(gold: object, family: str = "A", subtype: str = "A1") -> AnalystRow:
    return AnalystRow(
        id="r1", family=family, subtype=subtype, question="Q?", template_id="t", ciks=[1],
        sic_division="manufacturing", gold=gold,
    )  # fmt: skip


def usd() -> NumbersGold:
    return NumbersGold(values=[make_number("value", D("383285000000"), "USD")])


def test_the_numeric_scorer_marks_a_leaked_placeholder_wrong() -> None:
    assert numeric_correct(answer("Revenue was $383.3 billion [1]."), numeric_row()) is True
    assert numeric_correct(answer("Revenue was {r1} [1]."), numeric_row()) is False


def test_the_analyst_scorer_marks_a_leaked_placeholder_wrong() -> None:
    ok = score_row(analyst_row(usd()), answer("Revenue was $383.3 billion [1]."))
    bad = score_row(analyst_row(usd()), answer("Revenue was {r1} [1]."))
    assert ok.correct is True
    assert bad.correct is False and bad.detail["state"] == "unfilled_placeholder"
    assert bad.detail["method"] == "rendered_text"


def test_a_placeholder_in_a_caveat_counts_too() -> None:
    bad = score_row(analyst_row(usd()), answer("Revenue was $383.3 billion [1].", caveats=["{x1}"]))
    assert bad.correct is False


def test_a_correct_abstention_with_a_leaked_placeholder_is_wrong_too() -> None:
    gold = MissingGold(reason="not_reported", item="inventory", subject="Fakeco", detail="none")
    s = score_row(
        analyst_row(gold, "F", "F1"),
        Answer(answer_markdown="Not reported, see {r2}.", claims=[claim()]),
    )
    assert s.correct is False
