"""A cross-company difference reads as a direction and a size, never "A minus B is -$X".

The compiler's value stays ``first - second`` (05 4.5), signed, with its provenance; code writes
the sentence. The companies and figures here are made up.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from app.engine.answer import Answer, Claim, ExprProvenance
from app.engine.compose.difference import comparison_sentence, word_differences
from app.engine.compose.fill import fill_placeholders, result_aliases
from app.engine.engine import said_names
from app.engine.plan.schema import CompanyRef, NumericResult, QueryPlan
from app.engine.verify.models import VerifyConfig
from app.engine.verify.numeric import check_numeric
from tests.unit.engine.verify import verify_cases as vc

NORTH, SOUTH = 11, 22
NAMES = {NORTH: "Northwind", SOUTH: "Southgate"}


def difference(value: str = "-5000000", metric: str = "interest_expense", **kw: Any) -> Any:
    base: dict[str, Any] = {
        "metric": metric,
        "cik": NORTH,
        "compare_cik": SOUTH,
        "fiscal_year": 2023,
        "fiscal_period": "FY",
        "operation": "difference",
        "value": Decimal(value),
        "unit": "USD",
        "expr": "f:1 - f:2",
        "fact_ids": [1, 2],
        "kind": "derived",
    }
    base.update(kw)
    return NumericResult(**base)


def claim(cid: str, display: str, expr: str, ids: list[int], value: str) -> Claim:
    return Claim(
        id=cid,
        kind="numeric_derived" if len(ids) > 1 else "numeric",
        text=f"The figure was {{{cid}}}.",
        value=Decimal(value),
        unit="USD",
        display=display,
        provenance=ExprProvenance(type="expr", expr=expr, fact_ids=ids),
    )


FIRST = claim("c1", "$12.0 million", "f:1", [1], "12000000")
SECOND = claim("c2", "$17.0 million", "f:2", [2], "17000000")
GAP = claim("c3", "-$5.0 million", "f:1 - f:2", [1, 2], "-5000000")


def reworded(
    markdown: str, r: NumericResult | None = None, claims: list[Claim] | None = None
) -> Answer:
    result = r or difference()
    answer = Answer(answer_markdown=markdown, claims=claims or [FIRST, SECOND, GAP])
    out = word_differences(answer, [result], NAMES)
    filled, _ = fill_placeholders(out, aliases=result_aliases(out, [result]))
    return filled


SENTENCE = "Northwind was $5.0 million lower than Southgate on interest expense for FY2023."


def said(markers: str = "[3]") -> str:
    return f"{SENTENCE[:-1]} {markers}."


def test_the_sentence_says_who_is_higher_and_by_how_much() -> None:
    assert comparison_sentence(difference(), NAMES) == SENTENCE
    assert comparison_sentence(difference("5000000"), NAMES) == (
        "Northwind was $5.0 million higher than Southgate on interest expense for FY2023."
    )
    assert comparison_sentence(difference("0"), NAMES) == (
        "Northwind and Southgate were the same on interest expense for FY2023."
    )


def test_a_margin_gap_is_in_percentage_points() -> None:
    r = difference("-0.021", "operating_margin", unit="ratio")
    assert "2.1 percentage points lower than" in comparison_sentence(r, NAMES)


@pytest.mark.parametrize(
    "bare",
    [
        "The difference, Northwind minus Southgate, is {c3} [3].",
        "The difference is -$5.0 million [3].",
        "The difference is {r1} [3].",
        "The gap in interest expense between the two companies was USD {c3} million [3].",
    ],
)
def test_a_sentence_about_the_difference_alone_is_replaced(bare: str) -> None:
    answer = reworded(f"Southgate spent more: {{c1}} against {{c2}} [1][2]. {bare}")
    assert answer.answer_markdown == (
        f"Southgate spent more: $12.0 million against $17.0 million [1][2]. {said()}"
    )
    assert answer.claims[2].text == SENTENCE
    assert answer.claims[2].value == Decimal("-5000000"), "the value stays the signed result"
    assert answer.claims[2].display == "-$5.0 million"


def test_citations_of_a_replaced_sentence_are_kept_and_a_bullet_stays_a_bullet() -> None:
    answer = reworded("- The difference between them is {c3} [1][2][3].")
    assert answer.answer_markdown == f"- {said('[1][2][3]')}"


def test_a_second_bare_statement_of_the_same_difference_is_not_repeated() -> None:
    answer = reworded("The difference is {c3} [3]. Northwind minus Southgate is {c3} [3].")
    assert answer.answer_markdown == said()


@pytest.mark.parametrize(
    "mixed",
    [
        "Northwind had {c1} [1] and Southgate {c2} [2], a gap of {c3} [3].",
        # the writer's direction is wrong: "-$5.0 million more" must not become "$5.0 million more"
        "Northwind reported {c1} [1], {c3} more than Southgate's {c2} [2][3].",
        "Southgate spent {c3} more, which it attributes to its notes issuance [3].",
        "The gap was {c3} [3], reflecting more borrowing at Southgate.",
    ],
)
def test_any_other_sentence_is_kept_as_written_and_the_comparison_added(mixed: str) -> None:
    plain = Answer(answer_markdown=mixed, claims=[FIRST, SECOND, GAP])
    as_written = fill_placeholders(plain)[0].answer_markdown
    assert reworded(mixed).answer_markdown == f"{as_written} {said()}"


def test_a_positive_difference_the_writer_already_explained_is_left_alone() -> None:
    gap = claim("c3", "$5.0 million", "f:1 - f:2", [1, 2], "5000000")
    text = "Northwind was higher than Southgate, by {c3} [3]."
    answer = reworded(text, difference("5000000"), [FIRST, SECOND, gap])
    assert answer.answer_markdown == "Northwind was higher than Southgate, by $5.0 million [3]."


def test_a_table_stays_a_table_and_the_sentence_follows_it() -> None:
    table = "| Year | Difference |\n|---|---|\n| FY2023 | {c3} [3] |"
    assert reworded(table).answer_markdown == (
        f"| Year | Difference |\n|---|---|\n| FY2023 | -$5.0 million [3] |\n\n{said()}"
    )


def test_a_figure_another_claim_shows_too_is_not_taken_for_the_difference() -> None:
    second = claim("c2", "$5.0 million", "f:2", [2], "5000000")
    gap = claim("c3", "$5.0 million", "f:1 - f:2", [1, 2], "5000000")
    text = "Southgate spent $5.0 million [2]. The difference is {c3} [3]."
    answer = reworded(text, difference("5000000"), [FIRST, second, gap])
    assert answer.answer_markdown.startswith("Southgate spent $5.0 million [2]. Northwind was ")
    assert answer.answer_markdown.count("higher than") == 1


def test_a_zero_difference_does_not_eat_a_figure_that_starts_the_same() -> None:
    gap = claim("c3", "$0", "f:1 - f:2", [1, 2], "0")
    answer = reworded("The dividend was $0.45 per share.", difference("0"), [FIRST, SECOND, gap])
    assert answer.answer_markdown == "The dividend was $0.45 per share."


def test_two_differences_each_keep_their_own_sentence() -> None:
    revenue = difference("-7000000", "revenue", expr="f:3 - f:4", fact_ids=[3, 4])
    other = claim("c4", "-$7.0 million", "f:3 - f:4", [3, 4], "-7000000")
    answer = Answer(
        answer_markdown="The interest gap was {c3} and the revenue gap was {c4} [3][4].",
        claims=[FIRST, SECOND, GAP, other],
    )
    out, _ = fill_placeholders(word_differences(answer, [difference(), revenue], NAMES))
    assert out.answer_markdown == (
        "The interest gap was -$5.0 million and the revenue gap was -$7.0 million [3][4]. "
        f"{said()} Northwind was $7.0 million lower than Southgate on revenue for FY2023 [4]."
    )


def test_initials_in_a_name_do_not_cut_a_sentence() -> None:
    names = {NORTH: "J. M. Northwind", SOUTH: "A. O. Southgate"}
    answer = Answer(answer_markdown="The difference is {c3} [3].", claims=[FIRST, SECOND, GAP])
    out = word_differences(answer, [difference()], names)
    assert out.answer_markdown.startswith("J. M. Northwind was $5.0 million lower than A. O. ")
    dropped, _ = fill_placeholders(
        Answer(
            answer_markdown="Net debt was {c1} [1]. The gap to A. O. Southgate was (not computed).",
            claims=[FIRST],
        )
    )
    assert dropped.answer_markdown == "Net debt was $12.0 million [1]."


def test_a_filing_form_before_a_full_stop_is_not_an_initial() -> None:
    answer = Answer(
        answer_markdown="Net debt was {c1} [1], from the 10-Q. The margin was (not computed).",
        claims=[FIRST],
    )
    shown, _ = fill_placeholders(answer)
    assert shown.answer_markdown == "Net debt was $12.0 million [1], from the 10-Q."


def test_the_added_sentence_does_not_run_onto_an_unfinished_line() -> None:
    answer = reworded("Northwind had {c1} [1], so the gap is {c3} [3]")
    assert answer.answer_markdown.endswith(f"[3]\n\n{said()}")


def test_an_answer_with_no_difference_is_untouched() -> None:
    answer = Answer(answer_markdown="x {c1}", claims=[FIRST])
    assert word_differences(answer, [], NAMES) is answer


def test_an_unsafe_claim_is_left_for_the_fill_step_to_remove() -> None:
    answer = Answer(answer_markdown="The difference is {c3} [3].", claims=[FIRST, SECOND, GAP])
    assert word_differences(answer, [difference()], NAMES, unsafe={"c3"}) == answer


def test_names_are_the_ones_the_question_used_unless_it_wrote_in_lower_case() -> None:
    plan = QueryPlan(
        intent="numeric",
        companies=[
            CompanyRef(mention="Northwind", cik=NORTH),
            CompanyRef(mention="southgate", cik=SOUTH),
        ],
    )
    filer = {NORTH: "NORTHWIND TRADERS INC", SOUTH: "SOUTHGATE CORP"}
    assert said_names(plan, filer) == {NORTH: "Northwind", SOUTH: "SOUTHGATE CORP"}


@pytest.mark.parametrize("build", [vc.compare_case, vc.reverse_compare_case])
def test_the_verifier_accepts_the_sentence_code_writes(build: Any) -> None:
    """Positive and negative differences, against the verifier's real numeric check."""
    case = build(2, "x") if build is vc.compare_case else build("x")
    (r,) = [r for r in case.ctx.results if r.operation == "difference"]
    names = {vc.APPLE: "Apple", vc.MICROSOFT: "Microsoft"}
    claim = vc.edit(case.claim, text=comparison_sentence(r, names))
    outcome = check_numeric(claim, case.evidence, case.ctx, VerifyConfig())
    assert outcome.passed, outcome.reason
