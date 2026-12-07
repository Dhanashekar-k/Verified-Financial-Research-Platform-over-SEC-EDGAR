"""Composer: question + typed numbers + passages -> Answer (M05 section 3.7).

The model writes prose and copies provenance; it never computes and never writes SQL. Numbers
arrive as ``NumericResult``s with a ready-made display string and provenance, text arrives as
passages with chunk ids. The system prompt is cached by the LLM client. The output is the same
``Answer`` schema the baseline writes, so one set of metrics scores both.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from app.engine.answer import Answer
from app.engine.compose.complete import end_words
from app.engine.compose.format import format_result
from app.engine.plan.fiscal_labels import own_label
from app.engine.plan.planner import LLM
from app.engine.plan.schema import NotFound, NumericResult, QueryPlan
from app.engine.retrieval.query import RankedChunk
from app.llm.types import Usage

COMPOSER_ROLE = "composer"
# Thinking counts toward this limit. At 2048, 31 of the Haiku writer's dev replies were cut off and
# 12 questions failed after a retry. A higher limit costs nothing unless a reply uses it.
MAX_ANSWER_TOKENS = 8192
TEXT_ONLY_NOTE = (
    "The question's measure could not be computed from XBRL facts, so there are no NUMERIC "
    "RESULTS. Rule 9 applies."
)
_RULE_9_PLAIN = """\
9. When TEXT ONLY is present, no figure was computed from XBRL for what was asked. Answer from
   PASSAGES with claims of kind "text" and verbatim quotes (rules 3 and 4); a number that is not
   in a passage is not stated. Add the caveat "read from the filing text, not from XBRL". Put any
   other limit in `caveats`; set `refusal` only if the passages do not answer the question.
"""
COMPANION_NOTE = (
    "This is the movement of the result before it in the other form (an amount or a rate). State "
    "both, each in its own claim. Mark as primary the one the question asks for; when it asks for "
    "both or for neither form in particular, the result before this one."
)
# The ablation "engine_nocalc" (ADR-052): rule 2 without the calc option, as before the calculator.
_CALC_PARAGRAPH_START = "   YOU NEVER DO ARITHMETIC"

COMPOSER_SYSTEM = """\
You answer a question about public companies from two kinds of material only: NUMERIC RESULTS
(figures computed from XBRL facts) and PASSAGES (text from SEC filings). Nothing else is evidence.

Rules, all of them binding:
1. Every claim has exactly one provenance and every sentence of the answer rests on a claim.
2. A numeric claim (kind "numeric", or "numeric_derived" for a computed one) may state only a
   value from NUMERIC RESULTS. Copy that result's `provenance` object verbatim (type, expr,
   fact_ids), copy its `value` exactly, and use its `display` string as the claim's `display`.
   YOU NEVER DO ARITHMETIC: no sums, differences, ratios, percentages, rounding, unit changes or
   growth rates of your own, and you never write a number that is not in NUMERIC RESULTS or
   quoted from a passage. When the question needs a number that follows from such numbers, ask
   for a CALC and code will compute it: a claim of kind "numeric_derived" with `unit` one of
   USD, ratio, shares, USD/shares (what the result is: a ratio or growth rate is "ratio"), no
   `value` and no `display`, whose provenance is
   {"type": "calc", "expr": <arithmetic over the input names>, "display_unit": <how the result is
   written: percent (a margin or growth rate), multiple (a current ratio or turnover, "1.97x"),
   days, usd, shares or usd_per_share; it must fit the claim's unit>, "inputs": [...]}. Input
   names are x1, x2, ...; expr uses them with numbers, + - * / and parentheses, and ** with a
   constant exponent. An input is either {"ref": "x1", "fact_id": <the single fact id of a
   NUMERIC RESULTS entry whose kind is "numeric">}, or a number from a passage:
   {"ref": "x2", "chunk_id": <a passage id>, "quote": <an exact substring of that passage that
   contains the number>, "number": <the number exactly as printed inside the quote>, "scale":
   <the scale that passage declares for it>}. scale is "units", "thousands", "millions",
   "billions" or "percent". A table headed "(in millions)" or "$ in thousands" declares that scale
   for every cell in it; a number followed by "million" or "%" carries its own. Never state a
   scale the passage does not declare. In the claim's `text` and in `answer_markdown`, write
   {<claim id>} (for claim c3, the text {c3}) where the number belongs, never the number.
3. A number that appears only in a passage may be stated only in a claim of kind "text" whose
   `quote` contains that number, and the number must appear in the claim text exactly as it
   appears in the quote.
4. A text claim's provenance is {"type": "chunk", "chunk_id": <a passage id>, "quote": <an exact,
   contiguous substring of that passage>}. Copy the quote character for character.
5. A result with a note marked must_mention (restated, derived fallback, derived Q4) must be
   mentioned in the answer. A restated value is as originally reported; state the latest
   restated value only through the note's own latest_provenance, and when a note has none, say
   that it was restated without giving a number. For a growth result, say which period it is
   measured from (`growth_from`).
6. Answer as much as the material supports. If it supports part of the question, state that part
   in claims and put each limit in `caveats` (a list of short strings: what is missing, an
   assumed period, a restatement, "read from the filing text, not from XBRL"); do NOT set
   `refusal` for a partial answer. Set `refusal` {"reason": one sentence, "found": [what the
   material does support], "missing": [what would have been needed]} only when no claim in the
   material addresses the question, and then leave `claims` empty. List a NOT FOUND result under
   `caveats` (or `missing` in a refusal). Never fill a gap from memory or guess.
7. `answer_markdown` cites claims with [n] markers in the order of `claims`. Mark the claim that
   answers the question directly with "primary": true (one claim).
8. State a period the user did not name only when a PERIOD NOTE says how it was chosen: then say
   which fiscal period the figures are for.
9. When TEXT ONLY is present, no figure was computed from XBRL for what was asked. Answer from
   PASSAGES: a number stated in a passage goes in a claim of kind "text" (rules 3 and 4); a number
   that follows from passage numbers goes in a calc claim (rule 2) whose inputs are quoted
   numbers with their declared scale. Add the caveat "read from the filing text, not from XBRL".
   Put any other limit in `caveats`; set `refusal` only if the passages do not answer the
   question.
"""


def _without_calc(system: str) -> str:
    """The system prompt with no calc option (the ``engine_nocalc`` arm): the writer states only
    what NUMERIC RESULTS or a quote gives, and names a missing number under `caveats`."""
    start = system.index(_CALC_PARAGRAPH_START)
    end = system.index("3. A number that appears only")
    plain = (
        "   DO NOT DO ARITHMETIC: no sums, differences, ratios, percentages, rounding, unit\n"
        "   changes or growth rates of your own. If a number you would like to state is not in\n"
        "   NUMERIC RESULTS, do not state it.\n"
    )
    out = system[:start] + plain + system[end:]
    rule9 = out.index("9. When TEXT ONLY")
    return out[:rule9] + _RULE_9_PLAIN


def system_prompt(*, calc: bool = True) -> str:
    return COMPOSER_SYSTEM if calc else _without_calc(COMPOSER_SYSTEM)


def _shows_latest(r: NumericResult) -> bool:
    """Whether a restated note's latest value and fact id go to the composer. On a ratio or growth
    result the restated figure is an INPUT in a unit the note does not carry: showing it in the
    result's unit would be wrong."""
    return r.unit != "ratio"


def citable_fact_ids(results: Sequence[NumericResult]) -> set[int]:
    """Every fact id the composer is handed: each result's ``fact_ids``, and the id of a restated
    value it is shown. The harness rejects a claim citing any other id."""
    ids = {i for r in results for i in r.fact_ids}
    ids |= {
        n.latest_fact_id
        for r in results
        if _shows_latest(r)
        for n in r.notes
        if n.latest_fact_id is not None
    }
    return ids


def _label(fiscal_year: int, fiscal_period: str, cik: int | None = None) -> str:
    """The period as the company names it (ADR-087): ``fiscal_year`` is the project's key."""
    year = own_label(cik, fiscal_year)
    return f"FY{year}" if fiscal_period == "FY" else f"{fiscal_period} FY{year}"


def growth_base(
    r: NumericResult, plan: QueryPlan, label_shifts: Mapping[int, int] | None = None
) -> str:
    """The period a growth rate is measured from, as the compiler chose it (05 4.5): the earlier
    of two named periods, else the same period a year before. A companion rate (ADR-103) carries
    its own base: the first period of the change it sits beside."""
    if r.periods:
        return _label(r.periods[0].fiscal_year, r.periods[0].fiscal_period, r.cik)
    # with ``label_shifts`` the plan's years are each company's labels, not keys (ADR-109)
    shift = (label_shifts or {}).get(r.cik, 0)
    years = sorted({p.fiscal_year - shift for p in plan.periods})
    year = years[0] if len(years) == 2 else r.fiscal_year - 1
    return _label(year, r.fiscal_period, r.cik)


def result_view(
    r: NumericResult,
    names: Mapping[int, str],
    rid: str,
    compared_with: str | None = None,
    period_end: date | None = None,
) -> dict[str, Any]:
    prov = r.provenance()
    view: dict[str, Any] = {
        "id": rid,
        "metric": r.metric,
        "company": names.get(r.cik, f"CIK {r.cik}"),
        "period": _label(r.fiscal_year, r.fiscal_period, r.cik),
        "operation": r.operation,
        "value": str(r.value),
        "unit": r.unit,
        "display": format_result(r),
        "kind": "numeric" if r.kind == "reported" else "numeric_derived",
        "provenance": {"type": prov.type, "expr": prov.expr, "fact_ids": prov.fact_ids},
    }
    if period_end is not None:  # only when the question speaks of an end date
        view["period_end"] = end_words(period_end)
    if compared_with is not None:
        view["growth_from"] = compared_with
    if r.compare_cik is not None:
        view["minus_company"] = names.get(r.compare_cik, f"CIK {r.compare_cik}")
    if r.metric_b is not None:
        view["divided_by"] = r.metric_b
    if r.periods:
        view["periods"] = [_label(p.fiscal_year, p.fiscal_period, r.cik) for p in r.periods]
    if r.rank is not None:
        view["rank"] = r.rank
    if r.companion:  # per result, so no other question's prompt changes
        view["companion"] = COMPANION_NOTE
    if r.notes:
        view["notes"] = [
            {
                "code": n.code,
                "text": n.text,
                "must_mention": n.must_mention,
                **(
                    {
                        "latest_value": str(n.latest_value),
                        "latest_display": format_result(r, n.latest_value),
                        "latest_provenance": {
                            "type": "expr",
                            "expr": f"f:{n.latest_fact_id}",
                            "fact_ids": [n.latest_fact_id],
                        },
                    }
                    if n.latest_value is not None
                    and n.latest_fact_id is not None
                    and _shows_latest(r)
                    else {}
                ),
            }
            for n in r.notes
        ]
    return view


def build_messages(
    question: str,
    plan: QueryPlan,
    results: Sequence[NumericResult],
    not_found: Sequence[NotFound],
    chunks: Sequence[RankedChunk],
    names: Mapping[int, str],
    assumed_period: str | None = None,
    unsupported: str | None = None,
    text_only: bool = False,
    period_ends: Mapping[tuple[int, int, str], date] | None = None,
    label_shifts: Mapping[int, int] | None = None,
) -> list[dict[str, Any]]:
    parts = [f"QUESTION\n{question}"]
    if text_only:
        parts.append(f"TEXT ONLY\n{TEXT_ONLY_NOTE}")
    if assumed_period:
        parts.append(f"PERIOD NOTE\n{assumed_period}")
    if results:
        views = [
            result_view(
                r,
                names,
                f"r{i}",
                growth_base(r, plan, label_shifts) if r.operation == "growth" else None,
                (period_ends or {}).get((r.cik, r.fiscal_year, r.fiscal_period))
                if r.operation != "difference"
                else None,
            )
            for i, r in enumerate(results, start=1)
        ]
        parts.append("NUMERIC RESULTS\n" + json.dumps(views, indent=1, ensure_ascii=False))
    if not_found or unsupported:
        nf = [
            {
                "metric": n.metric,
                "company": names.get(n.cik, f"CIK {n.cik}"),
                "period": _label(n.fiscal_year, n.fiscal_period, n.cik),
                "reason": n.reason,
                "detail": n.detail,
            }
            for n in not_found
        ]
        if unsupported:  # the whole numeric part could not be computed: say so, never skip it
            nf.append(
                {
                    "metric": "(the numeric part of the question)",
                    "company": "-",
                    "period": "-",
                    "reason": "unsupported_plan",
                    "detail": unsupported,
                }
            )
        parts.append("NOT FOUND\n" + json.dumps(nf, indent=1, ensure_ascii=False))
    if chunks:
        passages = [
            f"[chunk_id: {c.chunk_id} | section: {c.section or '-'}]\n{c.text}" for c in chunks
        ]
        parts.append("PASSAGES\n" + "\n\n".join(passages))
    return [{"role": "user", "content": "\n\n".join(parts)}]


def compose(
    question: str,
    plan: QueryPlan,
    results: Sequence[NumericResult],
    not_found: Sequence[NotFound],
    chunks: Sequence[RankedChunk],
    names: Mapping[int, str],
    llm: LLM,
    *,
    assumed_period: str | None = None,
    unsupported: str | None = None,
    text_only: bool = False,
    role: str = COMPOSER_ROLE,
    calc: bool = True,
    period_ends: Mapping[tuple[int, int, str], date] | None = None,
    label_shifts: Mapping[int, int] | None = None,
) -> tuple[Answer, Usage]:
    answer, usage = llm.structured(
        role,
        system_prompt(calc=calc),
        build_messages(
            question,
            plan,
            results,
            not_found,
            chunks,
            names,
            assumed_period,
            unsupported,
            text_only,
            period_ends,
            label_shifts,
        ),
        Answer,
        max_tokens=MAX_ANSWER_TOKENS,
    )
    if not isinstance(answer, Answer):
        raise TypeError(f"composer returned {type(answer).__name__}")
    return answer, usage
