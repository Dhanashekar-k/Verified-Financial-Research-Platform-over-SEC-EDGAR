"""The turn before a follow-up question (ADR-057, 05_data_contracts.md 4.3).

``Engine.answer(question, cfg, previous=None)`` takes one of these. The engine holds no
conversation state: the caller keeps the previous question and the plan the engine built for it
(``EngineSystem.plan_for``) and passes them back. With ``previous`` the planner may fill what an
elliptical follow-up leaves out ("And for operating income?"); without it nothing changes, so every
recorded planner call is byte-identical.

The API (lane 2) and the eval harness (family G) are the two callers.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.engine.plan.fiscal_labels import label_shift
from app.engine.plan.schema import QueryPlan


class PreviousTurn(BaseModel):
    model_config = ConfigDict(frozen=True)

    question: str
    plan: QueryPlan | None = None  # what the engine planned for ``question``; None when unknown
    # The earlier answer's text. The engine does not read it (it follows the plan); the naive
    # baseline B0, which has no plan, prepends it to its query and prompt.
    answer: str | None = None


def one_shift(plan: QueryPlan) -> int | None:
    """The label shift every resolved company of the plan shares, else None."""
    shifts = {label_shift(c.cik) for c in plan.companies if c.cik is not None}
    return shifts.pop() if len(shifts) == 1 else None


def in_own_labels(previous: PreviousTurn) -> PreviousTurn:
    """The kept plan holds the project's year keys; the planner and the user speak the company's own
    labels (ADR-087). Without this, "the year before" after a January year end starts from the
    wrong year. For companies that name years differently the engine keeps labels, or no periods
    at all, so those are shown as they are."""
    plan = previous.plan
    if plan is None:
        return previous
    shift = one_shift(plan)
    if not shift:
        return previous
    periods = [p.model_copy(update={"fiscal_year": p.fiscal_year + shift}) for p in plan.periods]
    return previous.model_copy(update={"plan": plan.model_copy(update={"periods": periods})})


def follow_up_message(previous: PreviousTurn, question: str) -> str:
    """The planner's user message for a follow-up: the earlier question and plan, then the new
    question."""
    parts = [f"PREVIOUS QUESTION: {previous.question}"]
    if previous.plan is not None:
        shown = previous.plan.model_dump_json(exclude_defaults=True, exclude_none=True)
        parts.append(f"PREVIOUS PLAN (JSON): {shown}")
    parts.append(f"QUESTION: {question}")
    return "\n".join(parts)


FOLLOW_UP_NOTE = """
FOLLOW-UP QUESTIONS
The user message may begin with the PREVIOUS QUESTION and the PREVIOUS PLAN made for it. The
QUESTION is then a follow-up. Carry over the companies, periods and metrics it leaves out ("And for
operating income?" keeps the company and the period and changes the metric; "and the year before?"
keeps the company and metric and moves the period back one year; "that company" is the one the
previous plan named). Whatever the QUESTION says itself replaces what it would carry. Return the
plan for the QUESTION alone, complete: never leave a company or period empty that the previous
plan supplies.
"""
