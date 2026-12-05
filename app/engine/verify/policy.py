"""Keep, drop and refuse (M06 3.4, ADR-049 D5-D7 and its spec decisions H0, H, I and J).
**Shekar-owned.**

decide
  One claim's ``CheckOutcome`` -> ``VerifierResult``. No failed check: ``supported`` / ``keep``.
  Any failed check: ``unsupported`` / ``drop``, with the outcome's checks and reason carried
  over. ``partial``, ``error`` and ``rewrite`` are never produced (no entailment stage).

apply: which claims survive
  ``kept`` = the answer's claims whose result is ``keep``, **unchanged and in composer order**.
  Results are matched to claims by position, never by id (the composer may repeat one).

apply: sufficiency (D5). Refuse when what survives does not answer the question.
  A *numeric slot* comes from ``ctx.results``; a slot is met when a kept claim's
  ``(expr, set(fact_ids))`` equals that result's. A kept claim over a restated note's latest
  value does not meet a slot.
  - ``ctx.not_found`` not empty, or ``ctx.unsupported`` set: a requested figure is unmet.
  - value, ratio, trend, rank: every result is a slot.
  - growth: the growth result only; no separate claim for the base year is needed.
  - compare: the ``difference`` result, **or** every ``value`` result.
  - **I:** a numeric or hybrid plan with no results and no text-only fallback is unmet.
  - The answer's primary claim (``answer.primary_claim()``) was dropped: refuse. Scoring must
    not fall back to another claim. **J:** ``missing`` then names its metric and period.
  - Text is wanted when the intent is ``narrative`` or ``hybrid``, or ``ctx.text_only``: at
    least **one** kept text claim. (``Claim`` has no topic field, so M06's "one per narrative
    topic" cannot be checked: a recorded departure.)
  A rank over the whole universe has ``plan.companies == []``: its slots still come from
  ``ctx.results``, so an empty company list never makes sufficiency pass by itself.

apply: refusals (ADR-041 shape; **H0** replaces D6)
  - A refusal the **composer** set stays a refusal even when every claim passes.
  - **None of the composer's words are used.** ``reason`` is one of two templates, ``missing``
    is built from the plan's and compiler's typed slots (metric, company, period) and fixed
    phrases, and ``found`` is exactly the ``text`` of each kept claim. So no text that only a
    dropped claim has can appear (H). No free text from ``ctx`` is copied.

apply: status
  ``refused`` when there is a refusal; else ``verified`` when nothing was dropped; else
  ``partially_verified``. Without a refusal at least one claim is kept: an answer whose every
  claim was dropped, or that had none, is refused.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.engine.answer import Answer, Claim, ExprProvenance, Refusal
from app.engine.plan.schema import NotFound, NumericResult
from app.engine.verify.models import (
    CheckOutcome,
    PolicyDecision,
    VerificationStatus,
    VerifierResult,
    VerifyConfig,
    VerifyContext,
)

IMPLEMENTED = True

PARTIAL_REASON = (
    "The filings searched support only part of this answer, so it is not a complete answer "
    "to the question."
)
NOTHING_REASON = "No statement answering this question could be verified in the filings searched."

_NEEDS_TEXT = "a supported passage from the filings that answers the question"
_NEEDS_FIGURE = "a computed figure for the numeric part of the question"
_NEEDS_ANSWER = "a complete, verified answer to the question"


def decide(claim: Claim, outcome: CheckOutcome, cfg: VerifyConfig) -> VerifierResult:
    """Keep or drop one checked claim."""
    dropped = not outcome.passed
    return VerifierResult(
        claim_id=claim.id,
        status="unsupported" if dropped else "supported",
        checks=outcome.checks,
        action="drop" if dropped else "keep",
        reason=outcome.reason,
    )


# --- naming a slot, from typed fields only --------------------------------------------------------


def _metric(ctx: VerifyContext, name: str) -> str:
    definition = ctx.catalog.get(name)
    return (definition.label if definition else None) or name.replace("_", " ")


def _company(ctx: VerifyContext, cik: int) -> str:
    company = ctx.companies.get(cik)
    return company.name if company else f"CIK {cik}"


def _period(fiscal_year: int, fiscal_period: str) -> str:
    return f"FY{fiscal_year}" if fiscal_period == "FY" else f"{fiscal_period} FY{fiscal_year}"


def _describe(ctx: VerifyContext, r: NumericResult) -> str:
    what = _metric(ctx, r.metric)
    who = _company(ctx, r.cik)
    if r.operation == "growth":
        what += " growth"
    elif r.compare_cik is not None:
        what += " difference"
        who += f" minus {_company(ctx, r.compare_cik)}"
    return f"{what}, {who}, {_period(r.fiscal_year, r.fiscal_period)}"


def _describe_not_found(ctx: VerifyContext, n: NotFound) -> str:
    period = _period(n.fiscal_year, n.fiscal_period)
    return f"{_metric(ctx, n.metric)}, {_company(ctx, n.cik)}, {period}"


# --- sufficiency ---------------------------------------------------------------------------------

_Slot = tuple[str, frozenset[int]]


def _slot(r: NumericResult) -> _Slot:
    return r.expr, frozenset(r.fact_ids)


def _unmet_results(ctx: VerifyContext, kept: Sequence[Claim]) -> list[str]:
    """One entry per compiled figure the question asks for that no kept claim states."""
    met = {
        (c.provenance.expr, frozenset(c.provenance.fact_ids))
        for c in kept
        if isinstance(c.provenance, ExprProvenance)
    }

    def unmet(results: Sequence[NumericResult]) -> list[str]:
        return [_describe(ctx, r) for r in results if _slot(r) not in met]

    results = ctx.results
    if ctx.plan.operation == "growth":
        growth = [r for r in results if r.operation == "growth"]
        if results and not growth and not ctx.not_found and not ctx.unsupported:
            return ["the growth rate the question asks for"]
        return unmet(growth)
    if ctx.plan.operation == "compare":
        differences = [r for r in results if r.operation == "difference"]
        values = [r for r in results if r.operation == "value"]
        if (differences and not unmet(differences)) or (values and not unmet(values)):
            return []
    return unmet(results)


def _primary_entry(ctx: VerifyContext, primary: Claim) -> str:
    """What the dropped main claim was about, without a word of its text (decision J)."""
    provenance = primary.provenance
    if isinstance(provenance, ExprProvenance):
        cited = (provenance.expr, frozenset(provenance.fact_ids))
        for r in ctx.results:
            restated = {(f"f:{n.latest_fact_id}", frozenset([n.latest_fact_id])) for n in r.notes}
            if cited == _slot(r) or cited in restated:
                return _describe(ctx, r)
    if primary.kind == "text":
        return "a supported statement for the main point of the question"
    metrics = ", ".join(_metric(ctx, m) for m in ctx.plan.metrics) or "the figure asked for"
    periods = ", ".join(_period(p.fiscal_year, p.fiscal_period) for p in ctx.plan.periods)
    return f"a verified figure for {metrics}" + (f", {periods}" if periods else "")


def _unmet(
    answer: Answer, results: Sequence[VerifierResult], ctx: VerifyContext, kept: Sequence[Claim]
) -> list[str]:
    """Everything the question needs that the surviving claims do not give."""
    entries = _unmet_results(ctx, kept)
    entries += [_describe_not_found(ctx, n) for n in ctx.not_found]
    if ctx.unsupported:
        entries.append(_NEEDS_FIGURE)
    asks_numbers = ctx.plan.intent in ("numeric", "hybrid")
    if asks_numbers and not (ctx.results or ctx.not_found or ctx.unsupported or ctx.text_only):
        entries.append(_NEEDS_FIGURE)
    wants_text = ctx.plan.intent in ("narrative", "hybrid") or ctx.text_only
    if wants_text and not any(c.kind == "text" for c in kept):
        entries.append(_NEEDS_TEXT)

    primary = answer.primary_claim()
    if primary is not None:
        # By identity: two claims may be equal, or share an id.
        position = next(i for i, c in enumerate(answer.claims) if c is primary)
        if results[position].action == "drop":
            covered = primary.kind == "text" and _NEEDS_TEXT in entries
            entry = _primary_entry(ctx, primary)
            if not covered and entry not in entries:
                entries.append(entry)
    return list(dict.fromkeys(entries))


def apply(
    answer: Answer,
    results: Sequence[VerifierResult],
    ctx: VerifyContext,
    cfg: VerifyConfig,
) -> PolicyDecision:
    """``results`` has one entry per ``answer.claims``, in the same order."""
    kept = [c for c, r in zip(answer.claims, results, strict=True) if r.action == "keep"]
    missing = _unmet(answer, results, ctx, kept)
    if not missing and answer.refusal is None and kept:
        status: VerificationStatus = (
            "verified" if len(kept) == len(answer.claims) else "partially_verified"
        )
        return PolicyDecision(kept=kept, status=status)
    refusal = Refusal(
        reason=PARTIAL_REASON if kept else NOTHING_REASON,
        found=[c.text for c in kept],
        missing=missing or [_NEEDS_ANSWER],
    )
    return PolicyDecision(kept=kept, refusal=refusal, status="refused")
