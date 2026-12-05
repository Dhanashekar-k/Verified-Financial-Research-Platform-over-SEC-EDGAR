"""Candidates -> typed rows -> JSON lines (Decimals written exactly, never through a float)."""

from __future__ import annotations

import json
from typing import Any

from eval.gen.analyst.core import Cand
from eval.gen.analyst.family_e import TextDraft
from eval.gen.draft_narrative import DRAFT_MODEL
from eval.gen.make_numeric_set import dumps_exact
from eval.schemas import AnalystConversation, AnalystRow, AnalystTurn

SetName = str


def set_name(family: str) -> str:
    return f"analyst_{family.lower()}"


def row_id(subtype: str, n: int, *, written: bool = False) -> str:
    return f"av2-{subtype}-{'W' if written else ''}{n:03d}"


def to_row(
    c: Cand,
    rid: str,
    status: str,
    *,
    question: str | None = None,
    paraphrased: bool = False,
    draft: TextDraft | None = None,
) -> AnalystRow:
    gold = draft.gold if draft is not None else c.gold
    return AnalystRow(
        id=rid,
        family=c.family,  # type: ignore[arg-type]
        subtype=c.subtype,  # type: ignore[arg-type]
        question=(question or (draft.question if draft else c.question)).replace("\x00", ""),
        author=c.author,  # type: ignore[arg-type]
        template_id=c.template_id,
        paraphrased=paraphrased,
        ciks=list(c.ciks),
        fiscal_years=list(c.fiscal_years),
        primary_fiscal_year=c.primary_fy,
        fiscal_period=c.fiscal_period,
        sic_division=c.division,
        metrics=list(c.metrics),
        gold=gold,
        gold_fact_ids=c.fact_ids,
        source_tags=c.source_tags,
        second_source_check=status,  # type: ignore[arg-type]
        period_end=c.period_end,
        drafted_by=DRAFT_MODEL if draft is not None else None,
    )


def to_conversation(c: Cand, rid: str, status: str) -> AnalystConversation:
    turns = []
    for t in c.extra["turns"]:
        facts = t["facts"]
        turns.append(
            AnalystTurn(
                question=t["question"],
                subtype=t["subtype"],
                template_id=t["template_id"],
                metrics=t["metrics"],
                gold=t["gold"],
                gold_fact_ids=[f.fact_id for f in facts],
                source_tags=[f.tag for f in facts],
                second_source_check=status,  # type: ignore[arg-type]
            )
        )
    return AnalystConversation(
        id=rid,
        author=c.author,  # type: ignore[arg-type]
        source_subtype=c.extra["source_subtype"],
        ciks=list(c.ciks),
        primary_fiscal_year=c.primary_fy,
        sic_division=c.division,
        turns=turns,
    )


def dump(item: AnalystRow | AnalystConversation, review: dict[str, Any] | None = None) -> str:
    """One JSON line. ``review`` adds review-only ``_`` fields (stripped on promotion)."""
    data = item.model_dump(mode="python")
    if review:
        data.update({f"_{k}": v for k, v in review.items()})
    return dumps_exact(data)


def parse_line(line: str) -> dict[str, Any]:
    return json.loads(line)
