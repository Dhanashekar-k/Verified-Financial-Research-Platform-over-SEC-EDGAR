"""Helpers that run the analyst_v2 generator on stub data inside a tmp drafts root."""

from __future__ import annotations

import json
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.llm.client import LLMClient
from app.llm.stub import _STUBS, register_stub
from app.llm.types import LLMMode, Usage
from eval.gen import make_analyst_set
from eval.gen.analyst.family_e import ExplainDraft
from eval.gen.analyst.source import InMemoryFactSource
from eval.gen.draft_narrative import Candidate, NarrativeDraft
from eval.gen.make_numeric_set import Paraphrase
from tests.unit.eval import analyst_stub as st

REPO = Path(__file__).resolve().parents[3]
PIN = json.loads((REPO / "eval/gen/analyst_v2_prereg.json").read_text())["pinned_commit"]


class StubText:
    """A fake TextSource: one Item 1A, 3 and 7 chunk per company and fiscal year."""

    def __init__(self, src: InMemoryFactSource) -> None:
        self.cands = [
            Candidate(f"{c.cik}-{y}#{s}#0001", c.cik, y, s, c.sic, c.name, f"acc-{c.cik}-{y}", 1)
            for c in src.company_rows
            for y in range(2020, 2026)
            for s in ("1A", "3", "7")
        ]

    def candidates(self, sections):  # type: ignore[no-untyped-def]
        return [c for c in self.cands if c.section in sections]

    def passages(self, picked):  # type: ignore[no-untyped-def]
        return {
            c.chunk_id: [(c.chunk_id, f"Fake passage for {c.company} item {c.section}.")]
            for c in picked
        }


class EchoParaphraser:
    """A fake LLM client: 'paraphrases' by prefixing the question, so every fact survives."""

    mode = LLMMode.stub
    pending = 0
    failed_usage_usd = Decimal(0)

    def __init__(self, transform: Callable[[str], str] | None = None) -> None:
        self.transform = transform or (lambda q: f"Please tell me: {q}")
        self.calls = 0

    def resolve(self, role: str) -> str:
        return "claude-haiku-5-5"

    def structured(self, role, system, messages, schema, *, max_tokens=0):  # type: ignore[no-untyped-def]
        self.calls += 1
        q = messages[0]["content"].split("Question: ", 1)[1]
        usage = Usage(
            model="stub",
            input_tokens=0,
            cache_write_tokens=0,
            cache_read_tokens=0,
            output_tokens=0,
            cost_usd=Decimal(0),
            latency_ms=0,
        )
        return Paraphrase(question=self.transform(q)), usage


def register_text_stubs() -> Callable[[], None]:
    """Register stub drafts for the two text prompts; returns an undo function."""
    before = dict(_STUBS)
    register_stub(
        NarrativeDraft,
        lambda: NarrativeDraft(
            question="What did the company say about its risks in this fiscal year?",
            gold_points=["a stub point"],
            gold_chunk_ids=[],
            uses_second_chunk=False,
            usable=True,
            note="stub",
        ),
    )
    register_stub(
        ExplainDraft,
        lambda: ExplainDraft(
            gold_points=["a stub driver"], gold_chunk_ids=[], usable=True, note="stub"
        ),
    )

    def undo() -> None:
        _STUBS.clear()
        _STUBS.update(before)

    return undo


def run(
    tmp: Path,
    src: InMemoryFactSource,
    *,
    corrupt: set[int] | None = None,
    with_text: bool = True,
    paraphrase: bool = False,
    written: dict[str, str] | None = None,
    **kw: Any,
) -> tuple[Any, Path]:
    drafts = tmp / "eval/sets/drafts"
    (drafts / "analyst_v2").mkdir(parents=True, exist_ok=True)
    for name, body in (written or {}).items():
        (drafts / "analyst_v2" / name).write_text(body)
    text = StubText(src) if with_text else None
    client = LLMClient(mode=LLMMode.stub) if with_text else None
    args: dict[str, Any] = {
        "out_dir": drafts / "analyst_v2",
        "pool_out": drafts / "router_pool.jsonl",
        "drafts_root": drafts,
        "root": REPO,
        "git_lookup": lambda p: PIN,
        "companyfacts": st.companyfacts_for(src, corrupt),
        "text": text,
        "draft_client": client,
        "paraphrase_client": EchoParaphraser() if paraphrase else None,
        "pool_n": 120,
    }
    args.update(kw)
    undo = register_text_stubs()
    try:
        res = make_analyst_set.generate(src, **args)
    finally:
        undo()
    return res, drafts
