"""A result id (``{r1}``) or any other ``{letters digits}`` token never reaches a reader (Track L).

The composer's NUMERIC RESULTS blocks are named r1, r2, ...; its rule 2 asks for the claim's id
(``{c1}``) where a figure belongs. In 12 of 244 recorded dev answers the writer wrote the result's
id, which ``fill_placeholders`` did not know, so "Accenture plc at {r1}" went to the reader and the
claim-value scorers marked it correct. Fix: map ``rN`` to the claim that copies result N (same
``expr`` and fact ids, as the grounding check does) and fill from that claim's display; the last
guard drops the sentence of any placeholder that still cannot be filled and adds a caveat.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.api.assemble import build_response
from app.api.engines import EngineRun
from app.engine.answer import Answer, Refusal
from app.engine.compose.fill import (
    REMOVED_CAVEAT,
    STRAY,
    fill_placeholders,
    has_placeholder,
    result_aliases,
)
from app.engine.plan.schema import CompileOutcome, PeriodRef
from eval.systems import EvalCfg
from tests.unit.engine.test_engine import ScriptedLLM, Spy, engine_with, numeric_plan, result
from tests.unit.engine.test_engine_verifier import VerifierConn
from tests.unit.engine.test_fill_placeholders import NoEvidence, numeric


def test_the_alias_of_a_result_is_the_claim_that_copies_it() -> None:
    answer = Answer(answer_markdown="x", claims=[numeric("c1"), numeric("c2", "$1B")])
    assert result_aliases(answer, [result()]) == {"r1": "c1"}
    assert result_aliases(answer, []) == {}


def test_a_result_id_is_filled_from_the_claim_that_copies_the_result() -> None:
    answer = Answer(
        answer_markdown="Net income was {r1} [1].",
        claims=[numeric("c1", text="Net income was {r1}.")],
        caveats=["Measured as {r1}."],
    )
    filled, problems = fill_placeholders(answer, aliases={"r1": "c1"})
    assert problems == []
    assert filled.answer_markdown == "Net income was $97.0 billion [1]."
    assert filled.claims[0].text == "Net income was $97.0 billion."
    assert filled.caveats == ["Measured as $97.0 billion."]
    assert not has_placeholder(filled)


def test_the_engine_fills_a_result_id_the_writer_used_instead_of_a_claim_id() -> None:
    """The recorded failure: the whole engine path, ``{r1}`` in markdown and claim text."""
    raw = Answer(
        answer_markdown="Net income was {r1} [1].",
        claims=[numeric("c1", text="Net income was {r1}.")],
    )
    eng = engine_with(Spy(CompileOutcome(results=[result()])), lambda: VerifierConn())
    llm = ScriptedLLM(numeric_plan(periods=[PeriodRef(fiscal_year=2024)]), raw)
    cfg: Any = EvalCfg(llm=llm, dsn="postgres://x")  # type: ignore[arg-type]
    answer = eng.answer("q", cfg)
    assert not has_placeholder(answer)
    assert answer.answer_markdown == "Net income was $97.0 billion [1]."


def test_the_engine_drops_a_token_nothing_can_fill_through_the_real_path() -> None:
    """Only the writer is scripted: ``{r9}`` has no result, so its sentence and claim go."""
    raw = Answer(
        answer_markdown="Net income was {r9} [1]. Revenue was {c2} [2].",
        claims=[numeric("c1", text="Net income was {r9}."), numeric("c2", "$2B")],
    )
    eng = engine_with(Spy(CompileOutcome(results=[result()])), lambda: VerifierConn())
    llm = ScriptedLLM(numeric_plan(periods=[PeriodRef(fiscal_year=2024)]), raw)
    cfg: Any = EvalCfg(llm=llm, dsn="postgres://x")  # type: ignore[arg-type]
    answer = eng.answer("q", cfg)
    assert not STRAY.search(answer.model_dump_json())
    assert "Net income" not in answer.answer_markdown
    assert REMOVED_CAVEAT in answer.caveats


@pytest.mark.parametrize("token", ["{r9}", "{x12}", "{claim7}", "{R2}"])
def test_a_placeholder_nothing_can_fill_loses_its_sentence_and_its_claim(token: str) -> None:
    answer = Answer(
        answer_markdown=f"Revenue was {token} [1]. Net income was {{c2}} [2]. Cash was {{c3}} [3].",
        claims=[
            numeric("c1", text=f"Revenue was {token}."),
            numeric("c2", "$2B"),
            numeric("c3", "$3B"),
        ],
        caveats=[f"Based on {token}.", "Kept."],
    )
    filled, problems = fill_placeholders(answer)
    assert problems
    assert not STRAY.search(filled.model_dump_json()) and not has_placeholder(filled)
    assert filled.answer_markdown == "Net income was $2B [1]. Cash was $3B [2]."
    assert [c.id for c in filled.claims] == ["c2", "c3"]
    assert filled.caveats == ["Kept.", REMOVED_CAVEAT]


def test_a_stray_placeholder_in_a_refusal_is_dropped_not_shown() -> None:
    answer = Answer(
        answer_markdown="Cannot say.",
        refusal=Refusal(
            reason="No figure.", found=["Seen {r1} in the filing.", "Other."], missing=["{r2}"]
        ),
    )
    filled, _ = fill_placeholders(answer)
    assert filled.refusal is not None
    assert not STRAY.search(filled.model_dump_json())
    assert filled.refusal.found == ["Other."]
    assert REMOVED_CAVEAT in filled.caveats


def test_an_answer_with_nothing_left_after_the_guard_is_a_refusal() -> None:
    answer = Answer(answer_markdown="Revenue was {r1} [1].", claims=[numeric("c1", text="R {r1}.")])
    filled, _ = fill_placeholders(answer)
    assert filled.claims == [] and filled.refusal is not None
    assert not STRAY.search(filled.model_dump_json())


def test_the_api_response_never_carries_a_stray_placeholder() -> None:
    raw = Answer(
        answer_markdown="Net income was {r1} [1]. Revenue was {r5} [2].",
        claims=[numeric("c1", text="Net income was {r1}."), numeric("c2", "$5B", "Revenue {r5}.")],
        caveats=["See {r1}."],
    )
    response = build_response(
        EngineRun(answer=raw),
        NoEvidence(),  # type: ignore[arg-type]
        request_id="r",
        trace_id="t",
        corpus_version=1,
        engine_version="x",
        max_citations=5,
        include_plan=False,
        total_ms=1.0,
    )
    assert not STRAY.search(response.model_dump_json())


def test_a_clean_answer_is_untouched_and_braces_without_digits_are_not_placeholders() -> None:
    answer = Answer(
        answer_markdown="Set {A} and {1} and {}.",
        claims=[numeric("c1", text="Net income was $97.0 billion.")],
    )
    filled, problems = fill_placeholders(answer)
    assert filled == answer and problems == []


def _drop(markdown: str, claims: list[Any] | None = None) -> Answer:
    claims = claims or [numeric("c1", "$1B"), numeric("c2", "$2B")]
    return fill_placeholders(Answer(answer_markdown=markdown, claims=claims))[0]


def test_a_bullet_list_loses_only_the_bullet_with_the_token() -> None:
    out = _drop("Results:\n- Revenue: {r9}\n- Net income: $5B [1]\n- Cash: $3B [2]")
    assert out.answer_markdown == "Results:\n- Net income: $5B [1]\n- Cash: $3B [2]"


def test_a_table_loses_only_the_row_with_the_token() -> None:
    table = "| item | value |\n|---|---|\n| revenue | {r9} |\n| cash | $3B [1] |"
    out = _drop(table)
    assert out.answer_markdown == "| item | value |\n|---|---|\n| cash | $3B [1] |"


def test_a_ranking_in_one_sentence_keeps_its_other_items() -> None:
    out = _drop("Ranking: (1) A at {r9} [1]; (2) B at $2B [2]; (3) C at $1B [3].")
    assert "B at $2B" in out.answer_markdown and "{r9}" not in out.answer_markdown


def test_a_company_suffix_or_us_does_not_end_a_sentence() -> None:
    out = _drop("Dell Technologies Inc. reported {r9} [1]. U.S. cash was $3B [2].")
    assert out.answer_markdown == "U.S. cash was $3B [2]."
    out = _drop("U.S. revenue was {r9} [1]. Cash was $3B [2].")
    assert out.answer_markdown == "Cash was $3B [2]."


def test_paragraph_breaks_survive_a_drop() -> None:
    out = _drop("First para. {r9} bad.\n\nSecond para [2].")
    assert out.answer_markdown == "First para.\n\nSecond para [2]."


def test_the_prose_is_never_left_empty() -> None:
    out = _drop("Revenue was {r9} [1]", [numeric("c1", text="Revenue was {r9}."), numeric("c2")])
    assert out.answer_markdown.strip() and not STRAY.search(out.model_dump_json())
    out = _drop("Revenue was {r9}", [numeric("c1", "$1B"), numeric("c2", "$2B")])
    assert out.answer_markdown.strip() and "[1]" in out.answer_markdown


def test_a_figure_is_not_left_in_the_prose_when_only_its_claim_text_leaked() -> None:
    claims = [numeric("c1", text="Revenue was {r9}."), numeric("c2", "$2B")]
    out = _drop("Revenue was $1B [1]. Cash was $2B [2].", claims)
    assert out.answer_markdown == "Cash was $2B [1]."
    assert [c.id for c in out.claims] == ["c2"]
