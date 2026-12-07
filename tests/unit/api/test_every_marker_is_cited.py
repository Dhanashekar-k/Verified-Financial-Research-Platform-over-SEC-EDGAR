"""Every ``[n]`` marker in an answer has a citation, however many claims there are.

``max_citations`` (default 8) used to cut the list, so a longer answer showed markers that led
nowhere. It now limits only the citations nothing in the text points to.
"""

from __future__ import annotations

import re
from decimal import Decimal

from app.api.assemble import build_response, with_cited
from app.api.engines import EngineRun
from app.api.schemas import Citation
from app.engine.answer import Answer, Claim, ExprProvenance


class NoEvidence:
    def facts(self, ids: object) -> dict[int, object]:
        return {}

    def chunks(self, ids: object) -> dict[str, object]:
        return {}


def claim(i: int) -> Claim:
    return Claim(
        id=f"c{i}",
        kind="numeric",
        text=f"Figure {i}.",
        value=Decimal(i),
        unit="USD",
        display=f"${i}",
        provenance=ExprProvenance(type="expr", expr=f"f:{i}", fact_ids=[i]),
    )


def respond(markdown: str, claims: int, max_citations: int = 8):  # type: ignore[no-untyped-def]
    return build_response(
        EngineRun(
            answer=Answer(answer_markdown=markdown, claims=[claim(i) for i in range(1, claims + 1)])
        ),
        NoEvidence(),  # type: ignore[arg-type]
        request_id="r",
        trace_id="t",
        corpus_version=1,
        engine_version="x",
        max_citations=max_citations,
        include_plan=False,
        total_ms=1.0,
    )


def markers(markdown: str) -> set[int]:
    return {int(n) for n in re.findall(r"\[(\d+)\]", markdown)}


def test_twelve_cited_claims_get_twelve_citations() -> None:
    out = respond(" ".join(f"x [{i}]." for i in range(1, 13)), 12)
    assert markers(out.answer_markdown) == {c.n for c in out.citations} == set(range(1, 13))


def test_more_claims_than_the_stored_list_holds_are_still_cited() -> None:
    out = respond(" ".join(f"x [{i}]." for i in range(1, 26)), 25, max_citations=20)
    assert {c.n for c in out.citations} == set(range(1, 26))


def test_the_limit_still_applies_to_citations_nothing_points_to() -> None:
    out = respond("Only the last one [12].", 12, max_citations=2)
    assert [c.n for c in out.citations] == [1, 2, 12]


def test_a_marker_with_no_claim_behind_it_is_removed() -> None:
    out = respond("One [1]. Nothing [9].", 1)
    assert out.answer_markdown == "One [1]. Nothing."
    assert [c.n for c in out.citations] == [1]


def test_cutting_a_cached_response_keeps_the_cited_ones() -> None:
    full = [Citation(n=i, kind="fact", fact_ids=[i], label="x") for i in range(1, 13)]
    assert [c.n for c in with_cited("see [11]", full, 3)] == [1, 2, 3, 11]
