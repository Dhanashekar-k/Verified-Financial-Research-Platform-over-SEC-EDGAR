"""No ``{cN}`` placeholder leaves the engine or the API (Sprint B part 2).

The composer writes ``{<claim id>}`` where a figure belongs. Code filled only a calc claim's, so a
numeric claim's came back as the literal ``{c1}`` and the correctness judge, which reads
``answer_markdown``, scored the unfilled text. These tests pin the fix: every claim kind is
filled, what cannot be filled is removed with its claim and a caveat, the verifier on or off.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from app.api.assemble import build_response
from app.api.engines import EngineRun
from app.engine.answer import Answer, ChunkProvenance, Claim, ExprProvenance, Refusal
from app.engine.compose.fill import PLACEHOLDER, REMOVED_CAVEAT, fill_placeholders, has_placeholder
from app.engine.plan.schema import CompileOutcome, PeriodRef
from eval.systems import EvalCfg
from tests.support.fake_verifier import FakeVerifier
from tests.unit.engine.test_engine import ScriptedLLM, Spy, engine_with, numeric_plan, result
from tests.unit.engine.test_engine_verifier import VerifierConn


def numeric(
    cid: str = "c1", display: str | None = "$97.0 billion", text: str | None = None
) -> Claim:
    return Claim(
        id=cid,
        kind="numeric",
        text=text if text is not None else f"Net income was {{{cid}}}.",
        value=Decimal("96995000000") if display else None,
        unit="USD",
        display=display,
        primary=True,
        provenance=ExprProvenance(type="expr", expr="f:111", fact_ids=[111]),
    )


def text_claim(cid: str, text: str) -> Claim:
    return Claim(
        id=cid,
        kind="text",
        text=text,
        provenance=ChunkProvenance(type="chunk", chunk_id="x#1", quote="Services grew."),
    )


def test_a_numeric_claims_placeholder_is_filled_everywhere() -> None:
    answer = Answer(
        answer_markdown="Apple's net income was {c1} [1].",
        claims=[numeric()],
        caveats=["Measured as {c1}."],
    )
    filled, problems = fill_placeholders(answer)
    assert problems == []
    assert filled.answer_markdown == "Apple's net income was $97.0 billion [1]."
    assert filled.claims[0].text == "Net income was $97.0 billion."
    assert filled.caveats == ["Measured as $97.0 billion."]
    assert filled.claims[0].value == Decimal("96995000000"), "only text is touched"
    assert not has_placeholder(filled)


def test_a_clean_answer_is_returned_unchanged() -> None:
    answer = Answer(answer_markdown="Net income was $97.0 billion. [1]", claims=[])
    filled, problems = fill_placeholders(answer)
    assert filled is answer and problems == []


def test_a_text_claim_that_cites_another_claims_figure_is_filled() -> None:
    answer = Answer(
        answer_markdown="Net income was {c1} [1], and services grew, see {c1} [2].",
        claims=[numeric(), text_claim("c2", "Services grew against {c1}.")],
    )
    filled, problems = fill_placeholders(answer)
    assert problems == [] and not has_placeholder(filled)
    assert filled.claims[1].text == "Services grew against $97.0 billion."


def test_a_placeholder_with_no_display_is_removed_with_its_claim_and_a_caveat() -> None:
    answer = Answer(
        answer_markdown="Services grew {c2} [2]. Net income was {c1} [1].",
        claims=[numeric(), text_claim("c2", "Services grew by {c2}.")],
    )
    filled, problems = fill_placeholders(answer)
    assert len(problems) == 1 and "{c2}" in problems[0]
    assert [c.id for c in filled.claims] == ["c1"]
    assert filled.answer_markdown == "Net income was $97.0 billion [1]."
    assert REMOVED_CAVEAT in filled.caveats
    assert not has_placeholder(filled)


def test_a_numeric_claim_with_no_display_is_removed_not_shown_as_a_brace() -> None:
    answer = Answer(
        answer_markdown="Net income was {c1} [1].",
        claims=[numeric(display=None)],
    )
    filled, problems = fill_placeholders(answer)
    assert problems and filled.claims == []
    assert filled.refusal is not None, "an answer left with no claim says so"
    assert not has_placeholder(filled)


def test_a_placeholder_for_a_claim_that_does_not_exist_is_not_shown() -> None:
    answer = Answer(answer_markdown="Net income was {c9} [1].", claims=[numeric()])
    filled, problems = fill_placeholders(answer)
    assert problems and not has_placeholder(filled)
    assert filled.answer_markdown == "Net income was $97.0 billion. [1]", "the claims stand in"
    assert [c.id for c in filled.claims] == ["c1"], "no claim carried the missing id"
    assert REMOVED_CAVEAT in filled.caveats


def test_a_refusal_and_its_lists_never_show_a_brace() -> None:
    answer = Answer(
        answer_markdown="No.",
        claims=[],
        refusal=Refusal(reason="Cannot give {c1}.", found=["{c2} found"], missing=["{c3}"]),
    )
    filled, _ = fill_placeholders(answer)
    assert not has_placeholder(filled)


def test_it_is_idempotent() -> None:
    answer = Answer(answer_markdown="Net income was {c1} [1].", claims=[numeric()])
    once, _ = fill_placeholders(answer)
    twice, problems = fill_placeholders(once)
    assert twice == once and problems == []


@pytest.mark.parametrize("flag", ["off", "on"])
def test_no_answer_the_engine_returns_contains_a_placeholder(flag: str) -> None:
    """The engine's whole path, with the verifier off and on: a numeric claim written with the
    placeholder in its text and in the markdown comes back filled."""
    raw = Answer(answer_markdown="Net income was {c1} [1].", claims=[numeric()])
    conn = VerifierConn()
    eng = engine_with(Spy(CompileOutcome(results=[result()])), lambda: conn)
    if flag == "on":
        eng._verifier = FakeVerifier().verifier()
    llm = ScriptedLLM(numeric_plan(periods=[PeriodRef(fiscal_year=2024)]), raw)
    cfg: Any = EvalCfg(llm=llm, dsn="postgres://x", verifier=flag)  # type: ignore[arg-type]
    answer = eng.answer("q", cfg)
    assert not has_placeholder(answer)
    assert not PLACEHOLDER.search(answer.answer_markdown)
    assert "$97.0 billion" in answer.answer_markdown
    assert answer.claims and answer.claims[0].display == "$97.0 billion"


def test_the_engines_last_guard_catches_a_placeholder_the_verifier_stage_wrote() -> None:
    """Whatever the stages produced, ``aanswer`` returns a filled answer."""
    raw = Answer(answer_markdown="Net income was {c1} [1].", claims=[numeric()])
    eng = engine_with(Spy(CompileOutcome(results=[result()])), lambda: VerifierConn())
    leaky = raw.model_copy(update={"answer_markdown": "Leaked {c1} [1]."})

    async def inner(question: str, cfg: Any, previous: Any = None) -> Answer:
        return leaky

    eng._aanswer = inner  # type: ignore[method-assign]
    llm = ScriptedLLM(numeric_plan(), raw)
    answer = eng.answer("q", EvalCfg(llm=llm, dsn="postgres://x"))  # type: ignore[arg-type]
    assert answer.answer_markdown == "Leaked $97.0 billion [1]."


class NoEvidence:
    def facts(self, ids: Any) -> dict[int, Any]:
        return {}

    def chunks(self, ids: Any) -> dict[str, Any]:
        return {}


def test_the_api_response_never_carries_a_placeholder() -> None:
    raw = Answer(
        answer_markdown="Net income was {c1} [1].",
        claims=[numeric()],
        caveats=["See {c1}."],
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
    dumped = response.model_dump_json()
    assert not PLACEHOLDER.search(dumped)
    assert response.answer_markdown == "Net income was $97.0 billion [1]."
    assert response.claims[0].text == "Net income was $97.0 billion."


def test_a_removed_claim_does_not_leak_its_own_figure_into_the_markdown() -> None:
    """c2 has a display but its text cites c1, which has none: c2 goes, and so does its figure."""
    answer = Answer(
        answer_markdown="Revenue {c2} [2].",
        claims=[
            numeric("c1", display=None, text="Costs were {c1}."),
            numeric("c2", display="$5B", text="Revenue {c2}, up from {c1}."),
        ],
    )
    filled, problems = fill_placeholders(answer)
    assert problems and filled.claims == []
    assert "$5B" not in filled.answer_markdown and not has_placeholder(filled)


def test_removing_a_middle_claim_renumbers_the_markers_after_it() -> None:
    answer = Answer(
        answer_markdown="A {c1} [1]. B {c2} [2]. C {c3} [3].",
        claims=[numeric("c1", "$1B"), numeric("c2", None, "B was {c2}."), numeric("c3", "$3B")],
    )
    filled, _ = fill_placeholders(answer)
    assert [c.id for c in filled.claims] == ["c1", "c3"]
    assert filled.answer_markdown == "A $1B [1]. C $3B [2]."
    assert filled.caveats.count(REMOVED_CAVEAT) == 1


def test_ids_that_are_not_cN_are_filled_and_detected_too() -> None:
    answer = Answer(
        answer_markdown="Net income was {claim_1} [1].",
        claims=[numeric("claim_1", "$97.0 billion")],
    )
    assert has_placeholder(answer)
    filled, problems = fill_placeholders(answer)
    assert problems == [] and not has_placeholder(filled)
    assert filled.answer_markdown == "Net income was $97.0 billion [1]."


def test_a_display_the_compiler_does_not_agree_with_is_never_put_into_the_text() -> None:
    """The writer's display ($970 billion) differs from the result's ($97.0 billion): grounding
    names it unsafe, so its claim is removed and no figure of the writer's reaches the user. The
    compiler's own figure is stated in its place (ADR-109)."""
    raw = Answer(
        answer_markdown="Net income was {c1} [1].", claims=[numeric(display="$970 billion")]
    )
    conn = VerifierConn()
    eng = engine_with(Spy(CompileOutcome(results=[result()])), lambda: conn)
    llm = ScriptedLLM(numeric_plan(periods=[PeriodRef(fiscal_year=2024)]), raw)
    answer = eng.answer("q", EvalCfg(llm=llm, dsn="postgres://x"))  # type: ignore[arg-type]
    assert "$970" not in answer.answer_markdown and not has_placeholder(answer)
    assert [c.display for c in answer.claims] == ["$97.0 billion"]
    assert "$97.0 billion [1]" in answer.answer_markdown and answer.refusal is None
    assert REMOVED_CAVEAT in answer.caveats
