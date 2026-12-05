"""Family E: text and explanation (E1 number to explanation, E2 narrative).

The numbers (E1's change) come from SQL like every other family. The text gold points are drafts
from the LLM boundary (``draft_narrative.draft_all`` for E2, the same loop with an explanation
prompt for E1), written to ``review_text.md`` for Shekar to verify one by one. Nothing here is
gold until he promotes it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from app.llm.client import BatchPending, LLMClient
from app.llm.prices import cost_usd
from app.llm.types import LLMMode
from eval.gen.analyst.book import MAX_FY, MIN_FY
from eval.gen.analyst.core import Cand, choose, stable_int
from eval.gen.analyst.ctx import Ctx, lower_label, value_facts
from eval.gen.analyst.metrics import METRICS
from eval.gen.analyst.source import TextSource
from eval.gen.draft_narrative import (
    DRAFT_MODEL,
    MAX_TOKENS,
    Candidate,
    draft_all,
    estimate_usd,
    stratified_sample,
    user_message,
)
from eval.schemas import NarrativeGold

PLAN = [("E1", "E1", 35), ("E2", "E2", 25)]
E1_METRICS = ("revenue", "net_income", "operating_income", "cost_of_revenue", "sga")
MIN_CHANGE = Decimal("0.10")  # E1 asks about a change that is big enough to have an explanation
OVERSAMPLE = 3  # text candidates drawn per wanted item; company caps and unusable drafts eat some
CASSETTES_E1 = "eval/cassettes/analyst_v2_e1"

E1_TEMPLATES = [
    (
        "e1_t1",
        "Why did {co}'s {label} change from fiscal year {y0} to fiscal year {y1}, according "
        "to its 10-K?",
    ),
    (
        "e1_t2",
        "What does {co}'s fiscal year {y1} 10-K say drove the change in its {label} compared "
        "with fiscal year {y0}?",
    ),
    (
        "e1_t3",
        "According to management in the fiscal year {y1} annual report, what explains the "
        "movement in {co}'s {label} since fiscal year {y0}?",
    ),
]
E2_TOPIC = {"1A": "e2_risk_factors", "3": "e2_litigation", "7": "e2_mdna", "7A": "e2_market_risk"}

SYSTEM_E1 = """You write gold points for an evaluation question over SEC 10-K filings: why a
company's financial line item changed between two fiscal years, according to its 10-K.
You are given one or two consecutive passages from Item 7 (MD&A) of the later year's 10-K.
List 2 to 4 gold_points: short phrases (under 15 words each) naming a reason or driver the
passages themselves give for the change. Each point must be stated in the passages; do not use
outside knowledge and do not state any number that is not in the passages.
gold_chunk_ids: the chunk_id of every passage a point comes from.
If the passages do not explain the change, still return your best attempt and set usable to
false with a one-line note."""


class ExplainDraft(BaseModel):
    gold_points: list[str]
    gold_chunk_ids: list[str]
    usable: bool
    note: str


@dataclass
class TextDraft:
    """What the LLM drafted for one E item (all of it review material, none of it gold)."""

    question: str
    gold: NarrativeGold
    usable: bool
    note: str
    invalid_chunk_ids: list[str]
    source_chunks: list[dict[str, str]]


@dataclass
class DraftBatch:
    drafts: dict[str, TextDraft] = field(default_factory=dict)  # by Cand.uid
    errors: dict[str, str] = field(default_factory=dict)
    cost_usd: Decimal = Decimal(0)


def build_e1(ctx: Ctx, text: TextSource) -> list[Cand]:
    item7: dict[tuple[int, int], list[Candidate]] = {}
    for c in text.candidates(("7",)):
        item7.setdefault((c.cik, c.fiscal_year), []).append(c)
    out: list[Cand] = []
    for (metric, cik, y1, fp), v1 in ctx.book.values.items():
        if fp != "FY" or metric not in E1_METRICS or not MIN_FY <= y1 <= MAX_FY:
            continue
        chunks = item7.get((cik, y1))
        v0 = ctx.book.get(metric, cik, y1 - 1)
        if not chunks or v0 is None or v0.value <= 0:
            continue
        change = (v1.value - v0.value) / v0.value
        if abs(change) < MIN_CHANGE:
            continue
        pick = sorted(chunks, key=lambda c: stable_int("E1", c.chunk_id, ctx.seed))[0]
        tid, tpl = choose(E1_TEMPLATES, "E1", metric, cik, y1, ctx.seed)
        q = tpl.format(co=ctx.name(cik), label=lower_label(METRICS[metric].label), y0=y1 - 1, y1=y1)
        out.append(
            Cand(
                "E", "E1", f"E1|{metric}|{cik}|{y1}", tid, q, (cik,), ctx.division(cik), y1,
                (y1 - 1, y1), "FY", (metric,), None, value_facts(v1, v0), v1.period_end,
                (METRICS[metric].words,),
                extra={"text": pick, "change": ctx.number("change", change, "ratio")},
            )
        )  # fmt: skip
    return out


def build_e2(ctx: Ctx, text: TextSource, n: int) -> list[Cand]:
    """A stratified sample (division x section) of 10-K chunks; the draft supplies the question."""
    cands = text.candidates(("1A", "3", "7", "7A"))
    cands = [c for c in cands if MIN_FY <= c.fiscal_year <= MAX_FY]
    picked = stratified_sample(cands, n * OVERSAMPLE, ctx.seed)
    out: list[Cand] = []
    for c in picked:
        out.append(
            Cand(
                "E", "E2", f"E2|{c.chunk_id}", E2_TOPIC.get(c.section, "e2_mdna"), "",
                (c.cik,), ctx.division(c.cik), c.fiscal_year, (c.fiscal_year,), "FY", (),
                None, (), None, (), extra={"text": c},
            )
        )  # fmt: skip
    return out


# --- drafting ------------------------------------------------------------------------------------


def _e1_message(c: Cand, passages: list[tuple[str, str]]) -> str:
    t: Candidate = c.extra["text"]
    blocks = "\n\n".join(f"chunk_id={cid}\n{txt}" for cid, txt in passages)
    return (
        f"Company: {t.company} (CIK {t.cik}); fiscal year {t.fiscal_year}; 10-K Item 7.\n"
        f"Question: {c.question}\n\n{blocks}"
    )


def estimate(
    e1: Sequence[Cand], e2: Sequence[Cand], passages: dict[str, list[tuple[str, str]]], batch: bool
) -> tuple[Decimal, Decimal]:
    """(typical, worst case) dollars for drafting these items, printed before any paid call."""
    msgs2 = [user_message(c.extra["text"], passages[c.extra["text"].chunk_id]) for c in e2]
    typ = estimate_usd(msgs2, batch=batch) if msgs2 else Decimal(0)
    worst = estimate_usd(msgs2, batch=batch, output_tokens=MAX_TOKENS) if msgs2 else Decimal(0)
    for c in e1:
        n = (len(SYSTEM_E1) + len(_e1_message(c, passages[c.extra["text"].chunk_id]))) // 4 + 400
        typ += cost_usd(DRAFT_MODEL, n, 0, 0, 350, batch=batch)
        worst += cost_usd(DRAFT_MODEL, n, 0, 0, MAX_TOKENS, batch=batch)
    return typ, worst


def _explain_all(
    client: LLMClient, reqs: dict[str, str]
) -> tuple[dict[str, tuple[ExplainDraft, Any]], dict[str, str]]:
    """The two-pass batch loop of ``draft_all`` for the E1 prompt, keyed by chunk id."""
    results: dict[str, tuple[ExplainDraft, Any]] = {}
    errors: dict[str, str] = {}
    for attempt in range(2):
        for key, msg in reqs.items():
            if key in results:
                continue
            try:
                results[key] = client.structured(
                    "composer",
                    SYSTEM_E1,
                    [{"role": "user", "content": msg}],
                    ExplainDraft,
                    max_tokens=MAX_TOKENS,
                )
                errors.pop(key, None)
            except BatchPending:
                if attempt == 1:
                    errors.setdefault(key, "no result after batch")
            except Exception as err:  # noqa: BLE001 (recorded per draft, never aborts the run)
                errors[key] = f"{type(err).__name__}: {err}"
        if client.mode is LLMMode.batch and client.pending and attempt == 0:
            client.run_pending_batch(poll_interval_s=20)
        else:
            break
    return results, errors


def draft_all_e(
    e1: Sequence[Cand],
    e2: Sequence[Cand],
    passages: dict[str, list[tuple[str, str]]],
    client: LLMClient,
) -> DraftBatch:
    """Draft gold points for the picked E items through the LLM boundary."""
    out = DraftBatch()
    # E2: the existing narrative drafter, unchanged
    texts2 = {c.extra["text"].chunk_id: c for c in e2}
    res2, err2 = draft_all(client, [c.extra["text"] for c in e2], passages)
    for chunk_id, (d, usage) in res2.items():
        c = texts2[chunk_id]
        given = {cid for cid, _ in passages[chunk_id]}
        out.cost_usd += usage.cost_usd
        out.drafts[c.uid] = TextDraft(
            d.question,
            NarrativeGold(
                gold_points=d.gold_points or ["(no point drafted)"],
                gold_chunk_ids=[x for x in d.gold_chunk_ids if x in given],
            ),
            d.usable and bool(d.gold_points),
            d.note,
            sorted(set(d.gold_chunk_ids) - given),
            [{"chunk_id": cid, "text": t} for cid, t in passages[chunk_id]],
        )
    out.errors.update({texts2[k].uid: v for k, v in err2.items() if k in texts2})
    # E1: same loop, explanation prompt, the question is already fixed
    by_key = {c.extra["text"].chunk_id + "|" + c.uid: c for c in e1}
    res1, err1 = _explain_all(
        client, {k: _e1_message(c, passages[c.extra["text"].chunk_id]) for k, c in by_key.items()}
    )
    for key, (d1, usage) in res1.items():
        c = by_key[key]
        chunk_id = c.extra["text"].chunk_id
        given = {cid for cid, _ in passages[chunk_id]}
        out.cost_usd += usage.cost_usd
        out.drafts[c.uid] = TextDraft(
            c.question,
            NarrativeGold(
                gold_points=d1.gold_points or ["(no point drafted)"],
                gold_chunk_ids=[x for x in d1.gold_chunk_ids if x in given],
                change=c.extra["change"],
            ),
            d1.usable and bool(d1.gold_points),
            d1.note,
            sorted(set(d1.gold_chunk_ids) - given),
            [{"chunk_id": cid, "text": t} for cid, t in passages[chunk_id]],
        )
    out.errors.update({by_key[k].uid: v for k, v in err1.items() if k in by_key})
    out.cost_usd += client.failed_usage_usd
    return out
