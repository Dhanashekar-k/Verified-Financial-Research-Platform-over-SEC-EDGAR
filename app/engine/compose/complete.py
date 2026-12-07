"""What code adds when the writer leaves it out (ADR-109): the figures, a ratio's inputs and a
period's end date. Every figure here is a compiler result with its provenance; code writes the
sentence and the claim, so nothing is estimated and nothing needs the model.

An answer must never be only a caveat: when the compiler gave figures and the prose states none
(a restatement remark alone, or a draft whose claims all had to be removed), the compiler's
figures are stated plainly. With no figure to fall back on, an empty answer is a refusal.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Mapping, Sequence
from datetime import date, timedelta
from typing import Any

from app.engine.answer import Answer, Claim, ExprProvenance, Refusal
from app.engine.compose.difference import comparison_sentence, metric_label
from app.engine.compose.fill import sentences
from app.engine.compose.format import format_result
from app.engine.plan.catalog import MetricDef, formula_refs
from app.engine.plan.fiscal_labels import own_label
from app.engine.plan.schema import NumericResult, QueryPlan

# The reason fill_placeholders gives when it removed every claim. A calculation that failed stays
# a refusal: the compiled figures are its inputs, not the answer.
EMPTIED = "The answer could not be completed from the material found."
NOTHING_TO_SAY = "The filings in the corpus do not support an answer to this question."

ASKS_INPUTS = re.compile(  # read for ratio plans only: nothing else has inputs to show
    r"(?i)(?:\b(?:cite|show|list|give|state|include)\b[^.?!]*\b(?:figures|numbers|values|amounts)\b"
    r"|\bnumerator\b|\bdenominator\b|\binputs?\b|\bshow\s+(?:your\s+|the\s+)?"
    r"(?:work(?:ing)?|math|calculation)\b|\b(?:figures?|numbers?|values?|amounts?)\s+"
    r"(?:you\s+|that\s+(?:you\s+|were\s+)?)?used\b|\bshow\b[^.?!]*\bused\b"
    r"|\bhow\s+(?:did\s+you|you)\s+(?:calculat|comput)\w*"
    r"|\bhow\s+(?:it|that|this)\s+(?:is|was)\s+(?:calculated|computed)\b)"
)
ASKS_END = re.compile(r"(?i)\b(?:ending|ended|ends|end\s+date)\b")
ASKS_RESTATED = re.compile(
    r"(?i)(?:restat|\brevised\b|\boriginally\b|\bas\s+first\b|\blatest\s+figure\b|\bamended\b)"
)

_MARKER = re.compile(r"\[\d+\]")
_PERIOD_WORDS = re.compile(
    r"(?i)\b(?:(?:january|february|march|april|may|june|july|august|september|october|november|"
    r"december)\s+(?:\d{1,2},?\s+)?)?(?:19|20)\d{2}\b|\bQ[1-4]\b|\bFY\s?\d{2,4}\b"
)
_RESTATEMENT = re.compile(r"(?i)restat")


def states_a_figure(markdown: str) -> bool:
    """Whether the prose gives any number besides period labels, markers and restatement remarks."""
    for line in markdown.split("\n"):
        for sentence, _ in sentences(line):
            if _RESTATEMENT.search(sentence):
                continue
            if re.search(r"\d", _PERIOD_WORDS.sub(" ", _MARKER.sub(" ", sentence))):
                return True
    return False


def _period(r: NumericResult, fiscal_year: int) -> str:
    year = own_label(r.cik, fiscal_year)
    return f"FY{year}" if r.fiscal_period == "FY" else f"{r.fiscal_period} FY{year}"


BaseOf = Callable[[NumericResult], str | None]  # the period a change or average starts from


def figure_sentence(r: NumericResult, names: Mapping[int, str], base_of: BaseOf) -> str:
    """One compiled result as one plain sentence."""
    if r.operation == "difference":
        return comparison_sentence(r, names)
    who = names.get(r.cik, f"CIK {r.cik}")
    what = metric_label(r.metric)
    if r.metric_b is not None:
        what = f"{what} divided by {metric_label(r.metric_b)}"
    when = _period(r, r.fiscal_year)
    if r.operation in ("growth", "change", "cagr"):
        kind = {
            "growth": "percentage change",
            "change": "change",
            "cagr": "compound annual growth",
        }[r.operation]
        base = base_of(r)
        what, when = f"{kind} in {what}", f"{when} from {base}" if base else when
    elif r.operation == "average":
        base = base_of(r)
        what, when = f"average {what}", f"{base} to {when}" if base else when
    return f"{who}, {what}, {when}: {format_result(r)}."


def _claim_for(r: NumericResult, claim_id: str, text: str) -> Claim:
    return Claim(
        id=claim_id,
        kind="numeric" if r.kind == "reported" else "numeric_derived",
        text=text,
        value=r.value,
        unit=r.unit,
        display=format_result(r),
        provenance=r.provenance(),
    )


def state_results(
    answer: Answer,
    results: Sequence[NumericResult],
    names: Mapping[int, str],
    base_of: BaseOf,
) -> Answer:
    """``answer`` with a sentence for every result whose figure its prose does not show. A claim
    that already copies the result is cited; otherwise one is added."""
    claims = list(answer.claims)
    by_prov = {
        (c.provenance.expr, tuple(sorted(c.provenance.fact_ids))): i
        for i, c in enumerate(claims, start=1)
        if isinstance(c.provenance, ExprProvenance)
    }
    added: list[str] = []
    for r in results:
        position = by_prov.get((r.expr, tuple(sorted(r.fact_ids))))
        shown = format_result(r)
        if position is not None and shown in answer.answer_markdown:
            continue
        sentence = figure_sentence(r, names, base_of)
        if position is None:
            used = {c.id for c in claims}
            claim_id = next(f"c{i}" for i in range(1, len(used) + 2) if f"c{i}" not in used)
            claims.append(_claim_for(r, claim_id, sentence))
            position = len(claims)
        added.append(f"{sentence[:-1]} [{position}].")
    if not added:
        return answer
    if claims and not any(c.primary for c in claims):
        claims[0] = claims[0].model_copy(update={"primary": True})
    markdown = "\n\n".join(t for t in (answer.answer_markdown.strip(), " ".join(added)) if t)
    return answer.model_copy(update={"answer_markdown": markdown, "claims": claims})


def never_empty(
    answer: Answer,
    results: Sequence[NumericResult],
    names: Mapping[int, str],
    base_of: BaseOf,
) -> Answer:
    """The compiler's figures when the writer's answer states none; else a plain refusal for an
    answer with no prose left. The writer's own refusal stands."""
    if answer.refusal is not None:
        if answer.refusal.reason != EMPTIED or not results:
            return answer
        answer = answer.model_copy(update={"answer_markdown": "", "claims": [], "refusal": None})
        return state_results(answer, results, names, base_of)
    if results:
        if states_a_figure(answer.answer_markdown):
            return answer
        return state_results(answer, results, names, base_of)
    if answer.answer_markdown.strip():
        return answer
    return answer.model_copy(
        update={
            "answer_markdown": NOTHING_TO_SAY,
            "claims": [],
            "refusal": Refusal(reason=NOTHING_TO_SAY, missing=["supporting data"]),
        }
    )


def input_metrics(plan: QueryPlan, catalog: Mapping[str, MetricDef]) -> list[str]:
    """The catalog metrics a ratio is made of: the plan's two, or a ratio metric's operands."""
    metrics = list(dict.fromkeys(plan.metrics))
    if plan.operation == "ratio" and len(metrics) == 2:
        if any(catalog[m].unit != "ratio" for m in metrics):
            return metrics
    found: dict[str, None] = {}
    for metric in metrics:
        formula = catalog[metric].formula if metric in catalog else None
        if formula is not None:  # in reading order: the numerator first
            refs = sorted(formula_refs(formula), key=lambda n: re.findall(r"\w+", formula).index(n))
            found.update(dict.fromkeys(refs))
    return [m for m in found if m in catalog]


# --- period ends --------------------------------------------------------------------------------

PeriodKey = tuple[int, int, str]  # cik, fiscal year (the project's key), fiscal period


def read_fact_ends(conn: Any, fact_ids: Collection[int]) -> dict[int, date]:
    if not fact_ids:
        return {}
    rows = conn.execute(
        "SELECT fact_id, period_end FROM facts WHERE fact_id = ANY(%s)", (sorted(fact_ids),)
    ).fetchall()
    return {int(i): end for i, end in rows}


def result_ends(
    results: Sequence[NumericResult], fact_ends: Mapping[int, date]
) -> dict[PeriodKey, date]:
    """The end date of each company period a result is for: the latest end among its facts (a
    growth rate also cites the earlier year). A difference mixes two companies and is skipped."""
    out: dict[PeriodKey, date] = {}
    for r in results:
        ends = [fact_ends[i] for i in r.fact_ids if i in fact_ends]
        if r.operation != "difference" and ends:
            out[(r.cik, r.fiscal_year, r.fiscal_period)] = max(ends)
    return out


def end_words(day: date) -> str:
    """The end date as far as the data knows it. The filing data rounds a period end to the month
    end (05 section 2), so a month-end date is only "about": a 52 or 53 week year can end days
    either side of it."""
    if (day + timedelta(days=1)).day == 1:
        return f"about the end of {day:%B} {day.year}"
    return f"{day:%B} {day.day}, {day.year}"


def possessive(name: str) -> str:
    if name.endswith(("'s", "\u2019s")):
        return name
    return f"{name}'" if name.endswith("s") else f"{name}'s"


def end_sentences(ends: Mapping[PeriodKey, date], names: Mapping[int, str]) -> list[str]:
    out = []
    for (cik, key, fiscal_period), day in sorted(ends.items(), key=lambda kv: (kv[1], kv[0])):
        year = own_label(cik, key)
        label = f"FY{year}" if fiscal_period == "FY" else f"{fiscal_period} FY{year}"
        out.append(f"{possessive(names.get(cik, f'CIK {cik}'))} {label} ended {end_words(day)}")
    return out


def different_calendars(ends: Mapping[PeriodKey, date]) -> bool:
    """Two companies whose same-named periods end more than a week apart."""
    by_label: dict[tuple[int, str], list[tuple[int, date]]] = {}
    for (cik, key, fiscal_period), day in ends.items():
        by_label.setdefault((own_label(cik, key), fiscal_period), []).append((cik, day))
    return any(
        len({c for c, _ in found}) > 1
        and (max(d for _, d in found) - min(d for _, d in found)).days > 7
        for found in by_label.values()
    )


def calendar_caveat(ends: Mapping[PeriodKey, date], names: Mapping[int, str]) -> str:
    return f"Fiscal years end on different dates: {'; '.join(end_sentences(ends, names))}."


def state_ends(answer: Answer, ends: Mapping[PeriodKey, date], names: Mapping[int, str]) -> Answer:
    """``answer`` with the period end dates said in its prose, unless the writer already gave the
    month and year."""
    if answer.refusal is not None:
        return answer
    prose = answer.answer_markdown
    unsaid = {
        key: day
        for key, day in ends.items()
        if not re.search(rf"\b{day:%B}\s+(?:\d{{1,2}},\s*)?{day.year}\b", prose)
    }
    if not unsaid:
        return answer
    text = " ".join(f"{s}." for s in end_sentences(unsaid, names))
    markdown = "\n\n".join(t for t in (prose.strip(), text) if t)
    return answer.model_copy(update={"answer_markdown": markdown})
