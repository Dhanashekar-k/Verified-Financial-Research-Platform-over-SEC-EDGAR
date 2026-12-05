"""Keep, drop and say so (M06 3.4, reshaped in ADR-057; ADR-049 H0, H and J still hold).
**Shekar-owned.**

The sufficiency policy is gone. It turned dropped claims into refusals (a dropped primary claim,
an unmet slot, a missing text claim), and on the dev ablation it cost correct answers
(``eval/results/verifier/ablation_dev.json``: 72 to 69 numeric, four answerable questions newly
refused). What is left is two assertions, made one claim at a time, and what a failed one costs:
that claim.

decide
  One claim's ``CheckOutcome`` -> ``VerifierResult``. No failed check: ``supported`` / ``keep``.
  Any failed check: ``unsupported`` / ``drop``, with the outcome's checks and reason carried
  over. ``partial``, ``error`` and ``rewrite`` are never produced (no entailment stage).

apply
  ``kept`` = the answer's claims whose result is ``keep``, **unchanged and in composer order**
  (results are matched to claims by position, never by id). Each dropped claim adds to
  ``caveats``: one sentence per first failed check naming the check and how many claims it
  removed, never a word of a dropped claim's text (H).
  - A refusal the **composer** set stays a refusal even when every claim passes. None of the
    composer's words are used (H0): ``reason`` is one of two templates, ``missing`` is built from
    the compiler's typed slots (a metric, company and period that were not found) and
    ``found`` is exactly the ``text`` of each kept claim.
  - With no composer refusal, a claim dropped is a caveat and the answer stands. Only when
    **nothing** survives is there a refusal (the same templates): an answer with no claim has
    nothing to show, and the verifier does not decide whether what survives is enough.
  - status: ``refused`` when there is a refusal; else ``verified`` when nothing was dropped; else
    ``partially_verified``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from app.engine.answer import Answer, Claim, Refusal
from app.engine.plan.schema import NotFound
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

_NEEDS_FIGURE = "a computed figure for the numeric part of the question"
_NEEDS_ANSWER = "a complete, verified answer to the question"

# What each check asserts, written for a reader: (one claim, several claims). A caveat names the
# check, never the claim.
CHECK_CAVEATS = {
    "provenance_exec": (
        "its figure could not be recomputed from the facts it cites",
        "their figures could not be recomputed from the facts they cite",
    ),
    "quote_substring": (
        "its quote was not found in the passage it cites",
        "their quotes were not found in the passages they cite",
    ),
    "metadata_match": (
        "its company, period, unit or wording did not match what it cites",
        "their company, period, unit or wording did not match what they cite",
    ),
    "number_in_text": (
        "the number it states was not the figure it cites",
        "the numbers they state were not the figures they cite",
    ),
}
UNKNOWN_CAVEAT = ("it failed a verification check", "they failed a verification check")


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


def drop_caveats(results: Sequence[VerifierResult]) -> list[str]:
    """One caveat per first failed check, with how many claims it removed. No claim text."""
    first = Counter(
        (r.checks.failed() or [""])[0] for r in results if r.action == "drop"
    )  # a drop with no failed check cannot happen after ``decide``
    out = []
    for check, n in first.items():
        one, many = CHECK_CAVEATS.get(check, UNKNOWN_CAVEAT)
        what = "One statement was" if n == 1 else f"{n} statements were"
        out.append(f"{what} removed from this answer ({one if n == 1 else many}).")
    return out


def _missing(ctx: VerifyContext) -> list[str]:
    """What a refusal says is missing, from typed fields only (no free text from ``ctx``)."""
    entries = [_describe_not_found(ctx, n) for n in ctx.not_found]
    if ctx.unsupported:
        entries.append(_NEEDS_FIGURE)
    return list(dict.fromkeys(entries)) or [_NEEDS_ANSWER]


def _metric(ctx: VerifyContext, name: str) -> str:
    definition = ctx.catalog.get(name)
    return (definition.label if definition else None) or name.replace("_", " ")


def _company(ctx: VerifyContext, cik: int) -> str:
    company = ctx.companies.get(cik)
    return company.name if company else f"CIK {cik}"


def _period(fiscal_year: int, fiscal_period: str) -> str:
    return f"FY{fiscal_year}" if fiscal_period == "FY" else f"{fiscal_period} FY{fiscal_year}"


def _describe_not_found(ctx: VerifyContext, n: NotFound) -> str:
    period = _period(n.fiscal_year, n.fiscal_period)
    return f"{_metric(ctx, n.metric)}, {_company(ctx, n.cik)}, {period}"


def apply(
    answer: Answer,
    results: Sequence[VerifierResult],
    ctx: VerifyContext,
    cfg: VerifyConfig,
) -> PolicyDecision:
    """``results`` has one entry per ``answer.claims``, in the same order."""
    kept = [c for c, r in zip(answer.claims, results, strict=True) if r.action == "keep"]
    caveats = drop_caveats(results)
    if kept and answer.refusal is None:
        status: VerificationStatus = (
            "verified" if len(kept) == len(answer.claims) else "partially_verified"
        )
        return PolicyDecision(kept=kept, status=status, caveats=caveats)
    refusal = Refusal(
        reason=PARTIAL_REASON if kept else NOTHING_REASON,
        found=[c.text for c in kept],
        missing=_missing(ctx),
    )
    return PolicyDecision(kept=kept, refusal=refusal, status="refused", caveats=caveats)
