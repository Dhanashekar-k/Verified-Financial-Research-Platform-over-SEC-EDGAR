"""B0 and B1 (04_reframe.md, ADR-053): the baselines the engine is compared with, built so that the
comparison changes one thing. B0: the engine's writer, the engine's k, no filter, no reranker.
B1: one filing's Items 7, 7A and 8 in the window, not applicable when a question needs more."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import BaseModel

from app.engine.answer import Answer, ChunkProvenance, Claim
from app.engine.baseline import BaselineSystem, Passage
from app.engine.longctx import (
    ITEMS,
    DocumentTooLarge,
    FilingContextSystem,
    NotApplicable,
    select_within_cap,
)
from app.engine.retrieval.types import ChunkHit
from app.llm.client import LLMClient
from app.llm.stub import register_stub
from app.llm.types import LLMMode, Usage
from eval import run
from eval.analyst_filings import filings_for
from eval.schemas import AnalystRow
from eval.systems import SYSTEMS, AccountingLLM, EvalCfg

IDS = [f"c{i}" for i in range(40)]


class Emb:
    def embed_queries(self, qs: Sequence[str]) -> np.ndarray:
        return np.full((len(qs), 384), 0.05, dtype=np.float32)


class Ret:
    def __init__(self) -> None:
        self.calls: list[tuple[int, int]] = []

    def __call__(self, vector: Sequence[float], k: int, ef: int) -> list[ChunkHit]:
        self.calls.append((k, ef))
        return [ChunkHit(IDS[i], i + 1, 1.0) for i in range(k)]


def passage(i: str) -> Passage:
    return Passage(i, f"text {i}", "10-K", 2022, None, None)


# --- B0 ----------------------------------------


def test_b0_is_the_baseline_with_the_engines_writer_and_k_and_no_filter() -> None:
    system = SYSTEMS["b0"]()
    assert isinstance(system, BaselineSystem) and system.name == "b0"
    assert run.default_composer("b0") == run.default_composer("engine") == "haiku"
    assert run.default_composer("baseline") == "sonnet"  # the recorded baseline is unchanged
    ret = Ret()
    system = BaselineSystem(
        embedder=Emb(),  # type: ignore[arg-type]
        retrieve=ret,
        fetch_passages=lambda ids: {i: passage(i) for i in ids},
    )
    register_stub(Answer, lambda **_: Answer(answer_markdown="x"))
    cfg = EvalCfg(llm=AccountingLLM(LLMClient(mode=LLMMode.stub)))
    system.answer("q", cfg)
    assert ret.calls == [(24, 800)], (
        "k is the engine's k; the retrieval call has no filter argument"
    )
    from app.engine.retrieval.query import RetrievalConfig

    assert RetrievalConfig().top_k == cfg.top_k == 24


def test_b0_cannot_cite_fact_ids_or_calc() -> None:
    from app.engine.answer import CalcInput, CalcProvenance

    calc = Claim(
        id="c1",
        kind="numeric_derived",
        text="t",
        unit="ratio",
        provenance=CalcProvenance(type="calc", expr="x1", inputs=[CalcInput(ref="x1", fact_id=1)]),
    )
    register_stub(Answer, lambda **_: Answer(answer_markdown="x", claims=[calc]))
    system = BaselineSystem(
        embedder=Emb(),  # type: ignore[arg-type]
        retrieve=Ret(),
        fetch_passages=lambda ids: {i: passage(i) for i in ids},
    )
    cfg = EvalCfg(llm=AccountingLLM(LLMClient(mode=LLMMode.stub)))
    from app.engine.baseline import BaselineOutputError

    with pytest.raises(BaselineOutputError):
        system.answer("q", cfg)


# --- B1: selection within the window ----------------------------------------


def chunk(section: str, n: int, chars: int = 400) -> tuple[str, str, Passage]:
    return (
        section,
        f"a|{ITEMS.index(section)}|{n:04d}",
        Passage(f"{section}-{n}", "x" * chars, "10-K", 2022, section, None),
    )


def test_everything_fits_and_comes_back_in_reading_order() -> None:
    chunks = [chunk("8", 1), chunk("7", 1), chunk("7A", 1), chunk("7", 2)]
    got, dropped = select_within_cap(chunks, 10_000)
    assert [p.chunk_id for p in got] == ["7-1", "7-2", "7A-1", "8-1"] and not dropped


def test_when_it_does_not_fit_the_financial_statements_keep_their_room() -> None:
    chunks = (
        [chunk("7", i) for i in range(1, 6)]
        + [chunk("7A", 1)]
        + [chunk("8", i) for i in range(1, 4)]
    )
    # 9 chunks of 100 tokens; room for 5: Item 7 loses its tail first, then 7A
    got, dropped = select_within_cap(chunks, 500)
    ids = [p.chunk_id for p in got]
    assert dropped and len(ids) == 5
    assert all(f"8-{i}" in ids for i in (1, 2, 3)), "Item 8 is kept whole"
    assert "7A-1" in ids and "7-1" in ids
    assert ids == sorted(ids, key=lambda i: [c[1] for c in chunks if c[2].chunk_id == i][0])


def test_items_other_than_7_7a_8_never_reach_the_window() -> None:
    other = ("1A", "a|0|0001", Passage("1A-1", "risk", "10-K", 2022, "1A", None))
    got, _ = select_within_cap([other, chunk("8", 1)], 10_000)
    assert [p.chunk_id for p in got] == ["8-1"]


def test_a_filing_that_cannot_fit_even_item_8_raises() -> None:
    with pytest.raises(DocumentTooLarge):
        select_within_cap([chunk("8", 1, chars=4_000)], 500)


# --- B1: the system ----------------------------------------


class LLM:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, Any]]] = []
        self.ledger: list[Usage] = []

    def structured(
        self,
        role: str,
        system: str,
        messages: list[dict[str, Any]],
        schema: type[BaseModel],
        **_: Any,
    ):
        self.calls.append(messages)
        usage = Usage.model_construct(
            model="m",
            input_tokens=1,
            cache_write_tokens=0,
            cache_read_tokens=0,
            output_tokens=1,
            cost_usd=0,
            latency_ms=1,
        )
        ans = Answer(
            answer_markdown="x [1]",
            claims=[
                Claim(
                    id="c1",
                    kind="text",
                    text="t",
                    provenance=ChunkProvenance(type="chunk", chunk_id="8-1", quote="q"),
                )
            ],
        )
        return ans, usage


def b1(filings: dict[str, list[tuple[int, int]]]) -> FilingContextSystem:
    return FilingContextSystem(
        filings_of=filings.get,
        fetch_items=lambda cik, year: [chunk("8", 1), chunk("7", 1)],
    )


def test_b1_reads_the_one_filing_and_sends_its_items() -> None:
    llm = LLM()
    cfg = EvalCfg(llm=llm)  # type: ignore[arg-type]
    ans = b1({"q": [(1, 2022)]}).answer("q", cfg)
    assert ans.claims
    sent = llm.calls[0][0]["content"]
    assert "chunk_id=7-1" in sent and sent.index("7-1") < sent.index("8-1")


@pytest.mark.parametrize("filings", [[(1, 2022), (2, 2022)], [(1, 2021), (1, 2022)], []])
def test_b1_is_not_applicable_when_the_question_needs_other_than_one_filing(
    filings: list[tuple[int, int]],
) -> None:
    llm = LLM()
    with pytest.raises(NotApplicable):
        b1({"q": filings}).answer("q", EvalCfg(llm=llm))  # type: ignore[arg-type]
    assert llm.calls == [], "nothing is sent for an inapplicable question"


def test_b1_does_not_know_a_question_from_another_set() -> None:
    with pytest.raises(LookupError):
        b1({}).answer("q", EvalCfg(llm=LLM()))  # type: ignore[arg-type]


def test_filings_for_a_row_are_its_company_times_its_fiscal_years() -> None:
    def row(**kw: Any) -> AnalystRow:
        base: dict[str, Any] = {"ciks": [1], "fiscal_years": [], "primary_fiscal_year": None}
        return AnalystRow.model_construct(**{**base, **kw})

    assert filings_for(row(primary_fiscal_year=2022)) == [(1, 2022)]
    assert filings_for(row(fiscal_years=[2020, 2022])) == [(1, 2020), (1, 2022)]
    assert (
        filings_for(
            AnalystRow.model_construct(ciks=[], fiscal_years=[2022], primary_fiscal_year=None)
        )
        == []
    )


def test_the_harness_leaves_a_not_applicable_question_out_of_the_rates(tmp_path: Path) -> None:
    from eval.schemas import UnanswerableRow

    class Skips:
        name = "skips"

        def answer(self, question: str, cfg: EvalCfg) -> Answer:
            if question == "skip":
                raise NotApplicable("needs 2 filings")
            return Answer(answer_markdown="no", refusal=None)

    rows = [
        (
            "unanswerable",
            UnanswerableRow(id="un-1", question="skip", reason="r", expected="refuse"),
            None,
        ),
        (
            "unanswerable",
            UnanswerableRow(id="un-2", question="ok", reason="r", expected="refuse"),
            None,
        ),
    ]
    client = LLMClient(mode=LLMMode.stub)
    cfg = EvalCfg(llm=AccountingLLM(client))
    outcomes, _ = run.run_questions(Skips(), cfg, None, rows, {}, client)
    by_id = {o.row.id: o for o in outcomes}  # type: ignore[attr-defined]
    assert "not_applicable" in by_id["un-1"].scores and by_id["un-1"].error is None
    assert by_id["un-1"].scores.get("state") is None
    sets = run.aggregate(outcomes, None)
    s = sets["unanswerable"]
    assert s.n == 2 and s.not_applicable == 1 and s.n_states == 1  # type: ignore[union-attr]
