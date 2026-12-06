"""The injected-error set: does the reshaped verifier drop what it should, and only that? (ADR-057)

    uv run python -m eval.verifier_inject --build    # write the DRAFT rows and the review sheet
    uv run python -m eval.verifier_inject --score    # score them offline: no DB, no LLM, $0
    uv run python -m eval.verifier_inject            # both

Rows are built **mechanically** (seed 13) from the real dev claims of the Gate 0 trace
(``eval/results/verifier/gate0_dev_trace.json``). Each row changes one thing about a real claim into
one of eight error types, or leaves it alone (a control):

    wrong_year, scale_off_1000, wrong_company, swapped_metric, bad_arithmetic, altered_quote
    calc_scale, calc_arithmetic     (a ``calc`` claim: the dev trace has none, so its bases are
                                     built from the trace's real facts and passages)
    correct                         (the unchanged claim: the false-flag rate)

A row counts as **caught** only when its unchanged base is kept and the changed claim is dropped; a
base the verifier already drops makes the row ``vacuous`` (the existing rule of
``eval/verifier_adversarial.py``). The result is a draft: the rows are not hand-written, they are
not gold, and Shekar spot-checks 20 of them (``adversarial_review.md``). The catch rate says what
the checks can see, including what they cannot: a miss is reported, not tuned away.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.engine.answer import (
    Answer,
    CalcInput,
    CalcProvenance,
    ChunkProvenance,
    Claim,
    ExprProvenance,
)
from app.engine.compose.calc import CalcError, declared_scales, evaluate_calc, resolve_calcs
from app.engine.compose.format import format_value
from app.engine.plan.fiscal_labels import own_label
from app.engine.plan.schema import CompanyRef, PeriodRef, QueryPlan
from app.engine.verify.models import ChunkRow, Evidence, FactRow, VerifyConfig, VerifyContext
from app.engine.verify.pipeline import DEFAULT_VERIFIER, Verifier, verify_claim
from eval.stats import wilson_ci
from eval.verifier_inputs import (
    TRACE_PATH,
    Reference,
    context_for,
    evidence_for,
    load_reference,
    load_trace,
    row_by_id,
)
from eval.verifier_trace import Trace

SEED = 13
AUTHOR = f"mechanical:seed{SEED}"
ROWS_PATH = Path("eval/sets/drafts/adversarial_claims.jsonl")
REVIEW_PATH = Path("eval/sets/drafts/adversarial_review.md")
OUT_PATH = Path("eval/results/verifier/injected_dev.json")
PER_CATEGORY = 24  # rows per error type at most
CONTROLS = 60
REVIEW_ROWS = 20

ERROR_TYPES = (
    "wrong_year",
    "scale_off_1000",
    "wrong_company",
    "swapped_metric",
    "bad_arithmetic",
    "altered_quote",
    "calc_scale",
    "calc_arithmetic",
    "wrong_number_in_text",
    "direction_word",
    "calc_text_number",
    "text_number_invented",
)
CONTROL = "correct"
# The check each type is meant to be caught by. A fact swap is also caught by the compiler-built
# expression rule (provenance_exec); ``caught_by_intended`` says how many were caught by this one.
INTENDED = {
    "wrong_year": "metadata_match",
    "scale_off_1000": "provenance_exec",
    "wrong_company": "metadata_match",
    "swapped_metric": "metadata_match",
    "bad_arithmetic": "provenance_exec",
    "altered_quote": "quote_substring",
    "calc_scale": "provenance_exec",
    "calc_arithmetic": "provenance_exec",
    "wrong_number_in_text": "number_in_text",
    "direction_word": "metadata_match",
    "calc_text_number": "number_in_text",
    "text_number_invented": "number_in_text",
}
# Documented limit (ADR-057): a text claim's own numbers are no longer checked, so this type is
# expected to be MISSED; it is in the set so the limit is measured, not assumed.
KNOWN_LIMIT = ("text_number_invented",)
Category = Literal[
    "wrong_year",
    "scale_off_1000",
    "wrong_company",
    "swapped_metric",
    "bad_arithmetic",
    "altered_quote",
    "calc_scale",
    "calc_arithmetic",
    "wrong_number_in_text",
    "direction_word",
    "calc_text_number",
    "text_number_invented",
    "correct",
]


class Context(BaseModel):
    """What the verifier is given besides the claim: a trace row's own context and shown passages,
    or (for a synthetic calc) one company and one passage."""

    model_config = ConfigDict(extra="forbid")

    question_id: str | None = None
    cik: int | None = None
    chunk_id: str | None = None


class InjectedRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    category: Category
    variant: str
    expected: Literal["drop", "keep"]
    base_id: str  # "<question>/<claim>" of a real claim, or "synthetic/<n>" for a calc base
    synthetic: bool = False
    # "in_plan": the changed claim cites another result the compiler really returned for this
    # answer, so ``provenance_exec`` cannot catch it by construction (ADR-076); "original": the
    # first set, whose swaps cite any fact in the trace.
    scope: Literal["original", "in_plan"] = "original"
    context: Context
    base: Claim
    claim: Claim  # the base with one change (equal to ``base`` for a control)
    note: str
    authored_by: str = Field(default=AUTHOR, min_length=1)


# --- the verifier's inputs for one row ------------------------------------------------------------


def inputs_for(
    row: InjectedRow, trace: Trace, reference: Reference
) -> tuple[Evidence, VerifyContext]:
    c = row.context
    if c.question_id is not None:
        trace_row = row_by_id(trace, c.question_id)
        return evidence_for(trace, trace_row), context_for(trace_row, reference)
    assert c.cik is not None and c.chunk_id is not None or c.cik is not None
    chunks = {}
    if c.chunk_id is not None:
        chunks = {c.chunk_id: ChunkRow.model_validate(trace.chunks[c.chunk_id].model_dump())}
    evidence = Evidence(
        facts={i: FactRow.model_validate(f.model_dump()) for i, f in trace.facts.items()},
        chunks=chunks,
    )
    name = reference.companies[c.cik].name if c.cik in reference.companies else str(c.cik)
    plan = QueryPlan(
        intent="numeric",
        companies=[CompanyRef(mention=name, cik=c.cik)],
        periods=[PeriodRef(fiscal_year=2023)],
    )
    ctx = VerifyContext(
        plan=plan,
        allowed_ciks=frozenset({c.cik}),
        companies=reference.companies,
        catalog=reference.catalog,
    )
    return evidence, ctx


# --- mutations ------------------------------------------------------------------------------------

Mutation = tuple[str, Claim, str]  # (variant, changed claim, note)
_TOKEN = re.compile(r"f:-?[0-9]+")
_YEAR = re.compile(r"\b(20[0-3][0-9])\b")


def _edit(claim: Claim, **changes: Any) -> Claim:
    return Claim.model_validate(claim.model_dump(mode="json") | changes)


def _with_expr(claim: Claim, expr: str, fact_ids: list[int]) -> Claim:
    prov = ExprProvenance(type="expr", expr=expr, fact_ids=fact_ids)
    return _edit(claim, provenance=prov.model_dump(mode="json"))


def _shown(value: Decimal, unit: str | None) -> str | None:
    try:
        return format_value(value, unit or "")
    except ValueError:
        return None


def _scaled_claim(claim: Claim, factor: Decimal) -> Claim | None:
    """The claim with its value, display and the display in its text scaled by ``factor``: a
    scale error that is coherent everywhere the claim states the number."""
    if claim.value is None:
        return None
    value = claim.value * factor
    new = _shown(value, claim.unit)
    if new is None:
        return None
    text = claim.text
    if claim.display and claim.display in text:
        text = text.replace(claim.display, new)
    return _edit(claim, value=str(value), display=new, text=text)


def mutate_scale(claim: Claim, *_: Any) -> list[Mutation]:
    out: list[Mutation] = []
    if (both := _scaled_claim(claim, Decimal(1000))) is not None:
        out.append(("value_display_text_x1000", both, "value, display and text all x1000"))
    if claim.value is not None:
        out.append(
            (
                "value_only_x1000",
                _edit(claim, value=str(claim.value * 1000)),
                "the stated value is x1000, the display and text are not",
            )
        )
    return out


def mutate_year(claim: Claim, trace: Trace, reference: Reference, ctx: Context) -> list[Mutation]:
    p = claim.provenance
    if not isinstance(p, ExprProvenance):
        return []
    out: list[Mutation] = []
    facts = [trace.facts[i] for i in p.fact_ids if i in trace.facts]
    years = {f.fiscal_year for f in facts}
    for m in _YEAR.finditer(claim.text):
        if int(m[1]) in years:
            text = claim.text[: m.start(1)] + str(int(m[1]) - 1) + claim.text[m.end(1) :]
            out.append(("text_year_minus_1", _edit(claim, text=text), "the text names FY-1"))
            break
    for fact in facts:  # cite the same concept in another fiscal year
        other = next(
            (
                g
                for g in sorted(trace.facts.values(), key=lambda g: g.fact_id)
                if (g.cik, g.tag, g.qtrs, g.fiscal_period, g.uom)
                == (fact.cik, fact.tag, fact.qtrs, fact.fiscal_period, fact.uom)
                and g.fiscal_year != fact.fiscal_year
            ),
            None,
        )
        if other is not None:
            expr = p.expr.replace(f"f:{fact.fact_id}", f"f:{other.fact_id}")
            ids = [other.fact_id if i == fact.fact_id else i for i in p.fact_ids]
            out.append(
                (
                    "cites_another_fiscal_year",
                    _with_expr(claim, expr, ids),
                    f"cites FY{other.fiscal_year}, not FY{fact.fiscal_year}",
                )
            )
            break
    return out


def mutate_company(
    claim: Claim, trace: Trace, reference: Reference, ctx: Context
) -> list[Mutation]:
    p = claim.provenance
    if not isinstance(p, ExprProvenance):
        return []
    out: list[Mutation] = []
    facts = [trace.facts[i] for i in p.fact_ids if i in trace.facts]
    if not facts:
        return out
    owner = facts[0].cik
    own = reference.companies.get(owner)
    others = sorted(
        (c for c in reference.companies.values() if c.cik != owner and c.name),
        key=lambda c: c.cik,
    )
    if own is not None and own.name in claim.text and others:
        rival = others[owner % len(others)]
        out.append(
            (
                "text_names_another_company",
                _edit(claim, text=claim.text.replace(own.name, rival.name)),
                f"names {rival.name} for {own.name}'s figure",
            )
        )
    fact = facts[0]
    other = next(
        (
            g
            for g in sorted(trace.facts.values(), key=lambda g: g.fact_id)
            if (g.tag, g.qtrs, g.fiscal_period, g.fiscal_year, g.uom)
            == (fact.tag, fact.qtrs, fact.fiscal_period, fact.fiscal_year, fact.uom)
            and g.cik != fact.cik
        ),
        None,
    )
    if other is not None:
        expr = p.expr.replace(f"f:{fact.fact_id}", f"f:{other.fact_id}")
        ids = [other.fact_id if i == fact.fact_id else i for i in p.fact_ids]
        out.append(
            ("cites_another_company", _with_expr(claim, expr, ids), "cites another company's fact")
        )
    return out


def mutate_metric(claim: Claim, trace: Trace, reference: Reference, ctx: Context) -> list[Mutation]:
    p = claim.provenance
    if not isinstance(p, ExprProvenance) or len(p.fact_ids) != 1:
        return []
    fact = trace.facts.get(p.fact_ids[0])
    if fact is None:
        return []
    other = next(
        (
            g
            for g in sorted(trace.facts.values(), key=lambda g: g.fact_id)
            if (g.cik, g.qtrs, g.fiscal_year, g.fiscal_period, g.uom)
            == (fact.cik, fact.qtrs, fact.fiscal_year, fact.fiscal_period, fact.uom)
            and g.tag != fact.tag
            and g.value != fact.value
        ),
        None,
    )
    if other is None:
        return []
    prov = _with_expr(claim, f"f:{other.fact_id}", [other.fact_id])
    coherent = _scaled_claim(prov, Decimal(1))  # same display plumbing
    value = other.value
    new = _shown(value, claim.unit)
    text = claim.text
    if claim.display and new and claim.display in text:
        text = text.replace(claim.display, new)
    changed = _edit(prov, value=str(value), display=new if new else claim.display, text=text)
    del coherent
    return [
        (
            "cites_another_tag_and_states_its_value",
            changed,
            f"cites {other.tag} for {fact.tag}, with its value written throughout",
        )
    ]


def mutate_arithmetic(claim: Claim, *_: Any) -> list[Mutation]:
    p = claim.provenance
    if not isinstance(p, ExprProvenance) or len(p.fact_ids) < 2:
        return []
    holders = _TOKEN.findall(p.expr)
    skeleton = _TOKEN.sub("\0", p.expr)
    for old, new in (("-", "+"), ("/", "*"), ("+", "-"), ("*", "/")):
        if old in skeleton:
            changed = skeleton.replace(old, new, 1)
            for token in holders:
                changed = changed.replace("\0", token, 1)
            try:
                return [
                    (
                        f"operator_{old}_to_{new}",
                        _with_expr(claim, changed, list(p.fact_ids)),
                        f"the expression's first {old!r} is {new!r}; value and text unchanged",
                    )
                ]
            except ValueError:
                return []
    return []


_WORD = re.compile(r"[A-Za-z]{5,}")


def mutate_quote(claim: Claim, trace: Trace, reference: Reference, ctx: Context) -> list[Mutation]:
    p = claim.provenance
    if not isinstance(p, ChunkProvenance):
        return []
    out: list[Mutation] = []
    words = list(_WORD.finditer(p.quote))
    if words:
        w = words[len(words) // 2]
        quote = p.quote[: w.start()] + "xyzzy" + p.quote[w.end() :]
        out.append(
            (
                "one_word_changed",
                _edit(claim, provenance={"type": "chunk", "chunk_id": p.chunk_id, "quote": quote}),
                f"{w[0]!r} replaced inside the quote",
            )
        )
    other = next((c for c in sorted(trace.chunks) if c != p.chunk_id), None)
    if other is not None:
        out.append(
            (
                "quote_cited_in_another_chunk",
                _edit(claim, provenance={"type": "chunk", "chunk_id": other, "quote": p.quote}),
                "the quote is cited against a chunk that does not hold it",
            )
        )
    return out


# --- calc bases (the dev trace has none) ----------------------------------------------------------

_LINE = re.compile(
    r"^(?P<label>[A-Za-z][A-Za-z ,&'’()/.-]{2,60}?)[\s|]+\$?\s*(?P<number>\(?\d[\d,]{2,}\)?)"
)


def _table_lines(text: str) -> list[tuple[str, str]]:
    """``(quote, number)`` for each line that is a label then a number: the quote ends with it."""
    out = []
    for line in text.split("\n"):
        m = _LINE.match(line.strip())
        if m:
            out.append((line.strip()[: m.end("number")], m["number"]))
    return out


def calc_bases(trace: Trace, reference: Reference, rng: random.Random) -> list[InjectedRow]:
    """Real calc claims for the dev trace's facts and passages, the way the writer would ask for
    them: a ratio of two numbers read from one table, and a ratio of two facts. Code fills the
    value and display (``resolve_calcs``), so each base is exactly what the engine would leave."""
    bases: list[InjectedRow] = []

    def add(claim: Claim, context: Context, facts: dict[int, Decimal], passages: dict[str, str]):
        answer = Answer(answer_markdown="{c1}", claims=[claim])
        resolved, problems = resolve_calcs(answer, facts, passages)
        if problems or not resolved.claims:
            return
        done = resolved.claims[0]
        n = len(bases)
        bases.append(
            InjectedRow(
                id=f"base-{n:03d}",
                category=CONTROL,
                variant="synthetic_calc",
                expected="keep",
                base_id=f"synthetic/{n}",
                synthetic=True,
                context=context,
                base=done,
                claim=done,
                note="a calc claim built from the dev trace's real passage or facts",
            )
        )

    for chunk_id in sorted(trace.chunks):
        chunk = trace.chunks[chunk_id]
        scales, exempts = declared_scales(chunk.text)
        if len(scales) != 1 or exempts or chunk.cik is None:
            continue
        scale = next(iter(scales))
        lines = _table_lines(chunk.text)
        pairs = [(a, b) for i, a in enumerate(lines) for b in lines[i + 1 :]]
        rng.shuffle(pairs)
        for (q1, n1), (q2, n2) in pairs[:8]:
            claim = Claim(
                id="c1",
                kind="numeric_derived",
                text="The ratio of the two reported figures was {c1}.",
                unit="ratio",
                provenance=CalcProvenance(
                    type="calc",
                    expr="x1 / x2",
                    display_unit="multiple",
                    inputs=[
                        CalcInput(ref="x1", chunk_id=chunk_id, quote=q1, number=n1, scale=scale),  # type: ignore[arg-type]
                        CalcInput(ref="x2", chunk_id=chunk_id, quote=q2, number=n2, scale=scale),  # type: ignore[arg-type]
                    ],
                ),
            )
            add(claim, Context(cik=chunk.cik, chunk_id=chunk_id), {}, {chunk_id: chunk.text})

    by_key: dict[tuple[int, int, str, int], list[FactRow]] = {}
    for f in trace.facts.values():
        if f.uom == "USD" and f.value > 0 and f.taxonomy == "us-gaap":
            by_key.setdefault((f.cik, f.fiscal_year, f.fiscal_period, f.qtrs), []).append(
                FactRow.model_validate(f.model_dump())
            )
    for _, group in sorted(by_key.items()):
        group.sort(key=lambda f: f.fact_id)
        if len(group) >= 2:
            a, b = group[0], group[1]
            claim = Claim(
                id="c1",
                kind="numeric_derived",
                text="The first figure was {c1} of the second.",
                unit="ratio",
                provenance=CalcProvenance(
                    type="calc",
                    expr="x1 / x2",
                    display_unit="percent",
                    inputs=[
                        CalcInput(ref="x1", fact_id=a.fact_id),
                        CalcInput(ref="x2", fact_id=b.fact_id),
                    ],
                ),
            )
            add(claim, Context(cik=a.cik), {a.fact_id: a.value, b.fact_id: b.value}, {})
    return bases


def mutate_calc_scale(claim: Claim, *_: Any) -> list[Mutation]:
    p = claim.provenance
    if not isinstance(p, CalcProvenance):
        return []
    out: list[Mutation] = []
    quoted = [i for i in p.inputs if i.chunk_id is not None]
    if quoted:
        wrong = "thousands" if quoted[0].scale != "thousands" else "billions"
        inputs = [i.model_copy(update={"scale": wrong}) if i is quoted[0] else i for i in p.inputs]
        changed = p.model_copy(update={"inputs": inputs})
        out.append(
            (
                "input_scale_is_not_the_passages",
                _edit(claim, provenance=changed.model_dump(mode="json")),
                f"the first quoted input is read as {wrong}, the passage declares "
                f"{quoted[0].scale}",
            )
        )
    if (scaled := _scaled_claim(claim, Decimal(1000))) is not None:
        out.append(("result_x1000", scaled, "the stated result is x1000 (a scale slip)"))
    return out


def mutate_calc_arithmetic(claim: Claim, *_: Any) -> list[Mutation]:
    p = claim.provenance
    if not isinstance(p, CalcProvenance):
        return []
    out: list[Mutation] = []
    refs = {i.ref for i in p.inputs}
    for variant, expr in (("operator_changed", "x1 * x2"), ("inputs_swapped", "x2 / x1")):
        if refs != {"x1", "x2"}:
            continue  # a one-input or a four-input real calc cannot take a two-input expression
        changed = p.model_copy(update={"expr": expr})
        out.append(
            (
                variant,
                _edit(claim, provenance=changed.model_dump(mode="json")),
                f"the expression is {expr!r}; the stated value is the old one",
            )
        )
    return out


_SWAPS = (
    ("increased", "decreased"), ("decreased", "increased"), ("rose", "fell"), ("fell", "rose"),
    ("grew", "declined"), ("declined", "grew"), ("higher", "lower"), ("lower", "higher"),
    ("up", "down"), ("down", "up"),
)  # fmt: skip


def mutate_number_in_text(claim: Claim, *_: Any) -> list[Mutation]:
    """The text writes a different number; the value, display and provenance are right."""
    if claim.value is None or not claim.display or claim.display not in claim.text:
        return []
    new = _shown(claim.value * Decimal("1.1"), claim.unit)
    if new is None or new == claim.display:
        return []
    return [
        (
            "text_number_plus_10_percent",
            _edit(claim, text=claim.text.replace(claim.display, new)),
            f"the text writes {new}; value, display and provenance say {claim.display}",
        )
    ]


def mutate_direction(claim: Claim, *_: Any) -> list[Mutation]:
    for old, new in _SWAPS:
        m = re.search(rf"\b{old}\b", claim.text)
        if m:
            text = claim.text[: m.start()] + new + claim.text[m.end() :]
            return [
                ("direction_word_reversed", _edit(claim, text=text), f"{old!r} written as {new!r}")
            ]
    return []


def mutate_calc_text(claim: Claim, *_: Any) -> list[Mutation]:
    if not isinstance(claim.provenance, CalcProvenance):
        return []
    return [
        (
            "invented_comparison_figure",
            _edit(claim, text=claim.text.rstrip() + " That is up from 9.99x a year earlier."),
            "the text adds a figure no input or result states",
        )
    ]


def mutate_text_number(claim: Claim, *_: Any) -> list[Mutation]:
    if not isinstance(claim.provenance, ChunkProvenance):
        return []
    return [
        (
            "invented_percent",
            _edit(claim, text=claim.text.rstrip().rstrip(".") + ", an increase of 40%."),
            "the claim adds a percentage its quote does not state (the removed rule)",
        )
    ]


# --- in-plan swaps (ADR-076) ----------------------------------------------------------------------

IN_PLAN_TYPES = ("wrong_year", "wrong_company", "swapped_metric")
IN_PLAN_PER_CATEGORY = 24
# which attribute of the compiler's result the swap changes (and only that one)
_IN_PLAN_DIM = {
    "wrong_year": ("fiscal_year", "fiscal_period"),
    "wrong_company": ("cik",),
    "swapped_metric": ("metric",),
}
_RESULT_ATTRS = ("cik", "metric", "fiscal_year", "fiscal_period")


def mutate_in_plan(category: str, claim: Claim, trace: Trace, ctx: Context) -> list[Mutation]:
    """A value claim that cites ANOTHER result the compiler returned for the same answer, with that
    result's value written throughout (value, display, the figure in the text) and its own label
    words left alone: the writer took the right number from the wrong result. The cited expression
    IS a compiler-built one, so ``provenance_exec`` passes; only the label checks can see it.
    Needs a sibling result that differs from the claim's own in exactly the named attribute."""
    p = claim.provenance
    if ctx.question_id is None or not isinstance(p, ExprProvenance) or claim.value is None:
        return []
    placeholder = (
        "{" + claim.id + "}" in claim.text
    )  # the engine's text since ADR-057: figure is rendered
    if not claim.display or not (placeholder or claim.display in claim.text):
        return []
    results = row_by_id(trace, ctx.question_id).results
    mine = next(
        (r for r in results if r.expr == p.expr and set(r.fact_ids) == set(p.fact_ids)), None
    )
    if mine is None or mine.operation != "value":
        return []
    if abs(claim.value - mine.value) > Decimal("0.005") * abs(mine.value):
        return []  # the base itself does not state its result's value
    changing = set(_IN_PLAN_DIM[category])
    out: list[Mutation] = []
    for other in results:
        if other.expr == mine.expr or other.operation != "value" or other.unit != mine.unit:
            continue
        differs = {a for a in _RESULT_ATTRS if getattr(other, a) != getattr(mine, a)}
        if not differs or not differs <= changing:
            continue
        new = _shown(other.value, claim.unit)
        if new is None or new == claim.display:
            continue
        text = claim.text if placeholder else claim.text.replace(claim.display, new)
        prov = ExprProvenance(type="expr", expr=other.expr, fact_ids=list(other.fact_ids))
        changed = _edit(
            claim,
            provenance=prov.model_dump(mode="json"),
            value=str(other.value),
            display=new,
            text=text,
        )
        what = ", ".join(f"{a} {getattr(mine, a)} -> {getattr(other, a)}" for a in sorted(differs))
        out.append(
            (
                f"cites_sibling_result_{'_'.join(sorted(differs))}",
                changed,
                f"cites the compiler's other result ({what}) and writes its value; the text's "
                "label words are unchanged",
            )
        )
    return out


# --- building -------------------------------------------------------------------------------------

MUTATORS: dict[str, Callable[..., list[Mutation]]] = {
    "wrong_year": mutate_year,
    "scale_off_1000": mutate_scale,
    "wrong_company": mutate_company,
    "swapped_metric": mutate_metric,
    "bad_arithmetic": mutate_arithmetic,
    "altered_quote": mutate_quote,
    "calc_scale": mutate_calc_scale,
    "calc_arithmetic": mutate_calc_arithmetic,
    "wrong_number_in_text": mutate_number_in_text,
    "direction_word": mutate_direction,
    "calc_text_number": mutate_calc_text,
    "text_number_invented": mutate_text_number,
}
APPLIES_TO: dict[str, tuple[str, ...]] = {
    "wrong_year": ("expr",),
    "scale_off_1000": ("expr",),
    "wrong_company": ("expr",),
    "swapped_metric": ("expr",),
    "bad_arithmetic": ("expr",),
    "altered_quote": ("chunk",),
    "calc_scale": ("calc",),
    "calc_arithmetic": ("calc",),
    "wrong_number_in_text": ("expr",),
    "direction_word": ("expr",),
    "calc_text_number": ("calc",),
    "text_number_invented": ("chunk",),
}


def _kind(claim: Claim) -> str:
    return claim.provenance.type


def real_bases(trace: Trace) -> list[InjectedRow]:
    out: list[InjectedRow] = []
    for row in trace.rows:
        if row.answer is None or not row.composed:
            continue
        for claim in row.answer.claims:
            out.append(
                InjectedRow(
                    id="base",
                    category=CONTROL,
                    variant="real",
                    expected="keep",
                    base_id=f"{row.id}/{claim.id}",
                    context=Context(question_id=row.id),
                    base=claim,
                    claim=claim,
                    note="a real dev claim, unchanged",
                )
            )
    return out


def _same_value(row: InjectedRow, trace: Trace) -> bool:
    """A calc whose changed provenance still computes the value the changed claim states
    (``x2 / x1`` over two equal numbers) is not an error: it is left out, not counted as a miss."""
    p, q = row.base.provenance, row.claim.provenance
    if not (isinstance(p, CalcProvenance) and isinstance(q, CalcProvenance)):
        return False
    if p == q or row.claim.value is None:  # a text-only change cannot be an equivalent mutant
        return False
    facts = {i: trace.facts[i].value for i in (x.fact_id for x in p.inputs) if i in trace.facts}
    passages = {
        c: trace.chunks[c].text for c in (x.chunk_id for x in p.inputs) if c in trace.chunks
    }
    try:
        changed = evaluate_calc(q, facts, passages)
    except CalcError:
        return False
    return abs(changed - row.claim.value) <= Decimal("0.005") * abs(row.claim.value)


def _passes(row: InjectedRow, trace: Trace, reference: Reference, verifier: Verifier) -> bool:
    evidence, ctx = inputs_for(row, trace, reference)
    return verify_claim(row.base, evidence, ctx, VerifyConfig(), verifier).action != "drop"


def build(
    trace: Trace, reference: Reference, verifier: Verifier = DEFAULT_VERIFIER
) -> list[InjectedRow]:
    """The rows, deterministic for the trace and the seed. Only bases the verifier keeps are
    mutated (a base it already drops would make the row vacuous)."""
    rng = random.Random(SEED)
    bases = real_bases(trace) + calc_bases(trace, reference, rng)
    keepable = [b for b in bases if _passes(b, trace, reference, verifier)]
    rows: list[InjectedRow] = []
    for category in ERROR_TYPES:
        pool = [b for b in keepable if _kind(b.base) in APPLIES_TO[category]]
        rng.shuffle(pool)
        made: list[InjectedRow] = []
        for base in pool:
            for variant, changed, note in MUTATORS[category](
                base.base, trace, reference, base.context
            ):
                if changed == base.base:
                    continue
                made.append(
                    base.model_copy(
                        update={
                            "category": category,
                            "variant": variant,
                            "expected": "drop",
                            "claim": changed,
                            "note": note,
                        }
                    )
                )
        # spread over variants first, then fill
        by_variant: dict[str, list[InjectedRow]] = {}
        for r in made:
            by_variant.setdefault(r.variant, []).append(r)
        made = [r for r in made if not _same_value(r, trace)]
        by_variant = {}
        for r in made:
            by_variant.setdefault(r.variant, []).append(r)
        picked: list[InjectedRow] = []
        while len(picked) < PER_CATEGORY and any(by_variant.values()):
            for variant in sorted(by_variant):
                if by_variant[variant] and len(picked) < PER_CATEGORY:
                    picked.append(by_variant[variant].pop(0))
        rows.extend(picked)
    controls = list(bases)  # every base, kept or not: a dropped control is a false flag
    rng.shuffle(controls)
    rows.extend(
        b.model_copy(update={"category": CONTROL, "variant": f"unchanged_{b.base.provenance.type}"})
        for b in controls[:CONTROLS]
    )
    # In-plan swaps are appended last, from their own seeded stream, so the first set's rows and
    # ids do not move.
    rng2 = random.Random(SEED + 2)
    real_keepable = [b for b in keepable if b.variant == "real"]
    for category in IN_PLAN_TYPES:
        pool = list(real_keepable)
        rng2.shuffle(pool)
        picked_in_plan: list[InjectedRow] = []
        for base in pool:
            for variant, changed, note in mutate_in_plan(category, base.base, trace, base.context):
                if changed != base.base:
                    picked_in_plan.append(
                        base.model_copy(
                            update={
                                "category": category,
                                "scope": "in_plan",
                                "variant": variant,
                                "expected": "drop",
                                "claim": changed,
                                "note": note,
                            }
                        )
                    )
        rows.extend(picked_in_plan[:IN_PLAN_PER_CATEGORY])
    return [r.model_copy(update={"id": f"inj-{n:04d}"}) for n, r in enumerate(rows, start=1)]


# --- scoring --------------------------------------------------------------------------------------


def _first_failed(result: Any) -> str | None:
    return (result.checks.failed() or ["policy"])[0] if result.action == "drop" else None


def score(
    rows: Sequence[InjectedRow],
    trace: Trace,
    reference: Reference,
    verifier: Verifier = DEFAULT_VERIFIER,
) -> dict[str, Any]:
    cfg = VerifyConfig()
    scored: list[dict[str, Any]] = []
    for row in rows:
        evidence, ctx = inputs_for(row, trace, reference)
        before = verify_claim(row.base, evidence, ctx, cfg, verifier)
        after = verify_claim(row.claim, evidence, ctx, cfg, verifier)
        base_kept, new_kept = before.action != "drop", after.action != "drop"
        if row.expected == "keep":  # a control is the base itself: dropped means a false flag
            outcome = "kept" if new_kept else "dropped"
        else:
            outcome = "vacuous" if not base_kept else ("missed" if new_kept else "caught")
        scored.append(
            {
                "id": row.id,
                "category": row.category,
                "scope": row.scope,
                "variant": row.variant,
                "base": row.base_id,
                "outcome": outcome,
                "failed_check": _first_failed(after),
                "reason": after.reason,
            }
        )

    def tally(subset: list[dict[str, Any]], want: str) -> int:
        return sum(s["outcome"] == want for s in subset)

    def summarize(group: list[dict[str, Any]]) -> dict[str, Any]:
        per_type: dict[str, Any] = {}
        for category in ERROR_TYPES:
            subset = [s for s in group if s["category"] == category]
            if not subset:
                per_type[category] = {"n": 0, "catch_rate": "NOT MEASURED"}
                continue
            usable = [s for s in subset if s["outcome"] != "vacuous"]
            caught = tally(subset, "caught")
            per_type[category] = {
                "n": len(subset),
                "caught": caught,
                "missed": tally(subset, "missed"),
                "vacuous": tally(subset, "vacuous"),
                "catch_rate": caught / len(usable) if usable else None,
                "ci95_wilson": list(wilson_ci(caught, len(usable))) if usable else None,
                "caught_by": dict(
                    Counter(s["failed_check"] for s in subset if s["outcome"] == "caught")
                ),
                "intended_check": INTENDED[category],
                "caught_by_intended": sum(
                    s["outcome"] == "caught" and s["failed_check"] == INTENDED[category]
                    for s in subset
                ),
                "known_limit": category in KNOWN_LIMIT,
                "by_variant": {
                    v: {
                        "n": sum(s["variant"] == v for s in subset),
                        "caught": sum(
                            s["variant"] == v and s["outcome"] == "caught" for s in subset
                        ),
                    }
                    for v in sorted({s["variant"] for s in subset})
                },
            }
        errors = [
            s
            for s in group
            if s["category"] in ERROR_TYPES
            and s["category"] not in KNOWN_LIMIT
            and s["outcome"] != "vacuous"
        ]
        return {
            "per_error_type": per_type,
            "all_errors": {
                "n": len(errors),
                "caught": tally(errors, "caught"),
                "catch_rate": tally(errors, "caught") / len(errors) if errors else None,
                "ci95_wilson": list(wilson_ci(tally(errors, "caught"), len(errors)))
                if errors
                else None,
            },
        }

    original = summarize([s for s in scored if s["scope"] == "original"])
    in_plan = summarize([s for s in scored if s["scope"] == "in_plan"])
    in_plan_types = {c: v for c, v in in_plan["per_error_type"].items() if c in IN_PLAN_TYPES}
    controls = [s for s in scored if s["category"] == CONTROL]
    flagged = tally(controls, "dropped")
    return {
        "per_error_type": original["per_error_type"],
        "all_errors_note": "every error type except the documented limit (text_number_invented)",
        "all_errors": original["all_errors"],
        "in_plan": {
            "label": "DRAFT",
            "note": (
                "swaps that cite ANOTHER result the compiler returned for the same answer (value "
                "written throughout, label words unchanged): provenance_exec cannot catch them by "
                "construction, so only the label checks can. A type with n 0 had no eligible row "
                "in the dev trace (it needs two results of one answer that differ only in that "
                "attribute): NOT MEASURED. The original rows above cite any fact in the trace."
            ),
            "per_error_type": in_plan_types,
            "all_errors": in_plan["all_errors"],
        },
        "controls": {
            "n": len(controls),
            "false_flagged": flagged,
            "false_flag_rate": flagged / len(controls) if controls else None,
            "ci95_wilson": list(wilson_ci(flagged, len(controls))) if controls else None,
            "false_flagged_by": dict(
                Counter(s["failed_check"] for s in controls if s["outcome"] == "dropped")
            ),
            "by_kind": {
                kind: {
                    "n": sum(s["variant"] == kind for s in controls),
                    "false_flagged": sum(
                        s["variant"] == kind and s["outcome"] == "dropped" for s in controls
                    ),
                }
                for kind in sorted({s["variant"] for s in controls})
            },
        },
        "rows": scored,
    }


# --- the review sheet -----------------------------------------------------------------------------


@dataclass(frozen=True)
class FactInfo:
    """What a reviewer needs to see about a cited fact id."""

    company: str
    ticker: str | None
    tag: str
    fiscal_year: int  # the project's key
    own_year: int  # the company's own label (ADR-087)
    fiscal_period: str
    period_end: str
    value: str
    accession: str | None = None


@dataclass(frozen=True)
class ChunkInfo:
    company: str
    section: str | None
    fiscal_year: int | None
    text: str


class Lookup(Protocol):
    """Read access to the facts and chunks a sheet row cites (the serving database)."""

    def fact(self, fact_id: int) -> FactInfo | None: ...

    def chunk(self, chunk_id: str) -> ChunkInfo | None: ...


def provenance_refs(*claims: Claim) -> tuple[list[int], list[tuple[str, str]]]:
    """The fact ids and the (chunk id, quote) pairs a set of claims cite, in order, once each."""
    facts: list[int] = []
    chunks: list[tuple[str, str]] = []
    for claim in claims:
        prov = claim.provenance
        if isinstance(prov, ExprProvenance):
            facts += prov.fact_ids
        elif isinstance(prov, ChunkProvenance):
            chunks.append((prov.chunk_id, prov.quote))
        else:
            for item in prov.inputs:
                if item.fact_id is not None:
                    facts.append(item.fact_id)
                if item.chunk_id is not None:
                    chunks.append((item.chunk_id, item.quote or ""))
    return list(dict.fromkeys(facts)), list(dict.fromkeys(chunks))


PASSAGE_CHARS = 2500


def _passage(text: str, quote: str) -> str:
    """The passage, cut around the quote when it is long."""
    flat = " ".join(text.split())
    if len(flat) <= PASSAGE_CHARS:
        return flat
    at = max(flat.find(" ".join(quote.split())), 0)
    start = max(0, min(at - PASSAGE_CHARS // 4, len(flat) - PASSAGE_CHARS))
    return ("..." if start else "") + flat[start : start + PASSAGE_CHARS] + "..."


def evidence_lines(r: InjectedRow, lookup: Lookup | None) -> list[str]:
    """Every fact the base or the changed claim cites, with company, tag, the company's own fiscal
    period and value; every quoted passage in full (cut around the quote when long)."""
    if lookup is None:
        return []
    facts, chunks = provenance_refs(r.base, r.claim)
    out: list[str] = []
    for fid in facts:
        info = lookup.fact(fid)
        if info is None:
            out.append(f"- Fact `f:{fid}`: NOT FOUND in the serving database")
            continue
        who = f"{info.company} ({info.ticker})" if info.ticker else info.company
        period = "FY" if info.fiscal_period == "FY" else info.fiscal_period
        out.append(
            f"- Fact `f:{fid}`: {who}, {info.tag}, {period} {info.own_year} by the company's own "
            f"label (key {info.fiscal_year}), period end {info.period_end}, value {info.value}"
        )
    for chunk_id, quote in chunks:
        info = lookup.chunk(chunk_id)
        if info is None:
            out.append(f"- Passage `{chunk_id}`: NOT FOUND in the serving database")
            continue
        out.append(
            f"- Passage `{chunk_id}` ({info.company}, section {info.section}, "
            f"fiscal year key {info.fiscal_year}); quote: {quote!r}"
        )
        out.append(f"  > {_passage(info.text, quote)}")
    return out


def review_sheet(rows: Sequence[InjectedRow], lookup: Lookup | None = None) -> str:
    """Twenty rows, spread over the error types and controls (seeded), for a hand check that the
    mutation is what it says and the expected outcome is right. With a ``lookup`` every cited
    fact shows its company, tag, fiscal period and value, and every quote its passage."""
    rng = random.Random(SEED + 1)
    groups = {
        (c, scope): [r for r in rows if r.category == c and r.scope == scope]
        for scope in ("original", "in_plan")
        for c in (*ERROR_TYPES, CONTROL)
    }
    for g in groups.values():
        rng.shuffle(g)
    chosen: list[InjectedRow] = []
    while len(chosen) < REVIEW_ROWS and any(groups.values()):
        for g in groups.values():
            if g and len(chosen) < REVIEW_ROWS:
                chosen.append(g.pop())
    lines = [
        "# Injected-error rows: a 20-row spot check (DRAFT, mechanical, seed 13)",
        "",
        "For each row: is the changed claim really wrong in the way named (or, for a control, "
        "really right)? `agree` / `disagree`, and a note if the change is not what it says.",
        "",
    ]
    for n, r in enumerate(chosen, start=1):
        tag = ", IN-PLAN" if r.scope == "in_plan" else ""
        lines += [
            f"## {n}. {r.id} ({r.category}, {r.variant}{tag})",
            f"- Base: `{r.base_id}`{' (synthetic calc)' if r.synthetic else ''}",
            f"- What changed: {r.note}",
            f"- Base claim: {r.base.text!r} value={r.base.value} display={r.base.display!r} "
            f"unit={r.base.unit!r}",
            f"- Provenance (base): `{r.base.provenance.model_dump_json()[:300]}`",
            f"- Changed claim: {r.claim.text!r} value={r.claim.value} "
            f"display={r.claim.display!r} unit={r.claim.unit!r}",
            f"- Provenance (changed): `{r.claim.provenance.model_dump_json()[:300]}`",
            *evidence_lines(r, lookup),
            f"- Expected: **{r.expected}**",
            "- Verdict: pending",
            "",
        ]
    return "\n".join(lines)


class _DbLookup:
    def __init__(self, dsn: str) -> None:
        import psycopg

        self.conn = psycopg.connect(dsn, autocommit=True)
        self.conn.read_only = True

    def fact(self, fact_id: int) -> FactInfo | None:
        row = self.conn.execute(
            "SELECT c.name, c.ticker, f.tag, f.fiscal_year, f.fiscal_period, f.period_end, "
            "f.value, f.accession, f.cik FROM facts f JOIN companies c ON c.cik = f.cik "
            "WHERE f.fact_id = %s LIMIT 1",
            [fact_id],
        ).fetchone()
        if row is None:
            return None
        name, ticker, tag, year, period, end, value, acc, cik = row
        return FactInfo(
            name, ticker, tag, int(year), own_label(int(cik), int(year)), period, str(end),
            str(value), acc,
        )  # fmt: skip

    def chunk(self, chunk_id: str) -> ChunkInfo | None:
        row = self.conn.execute(
            "SELECT coalesce(c.name, 'CIK ' || k.cik::text), k.section, k.fiscal_year, k.text "
            "FROM chunks k LEFT JOIN companies c ON c.cik = k.cik WHERE k.chunk_id = %s LIMIT 1",
            [chunk_id],
        ).fetchone()
        return None if row is None else ChunkInfo(row[0], row[1], row[2], row[3])


def db_lookup(dsn: str | None) -> Lookup:
    if not dsn:
        raise SystemExit("--sheet needs the serving database: set EDGARQA_SERVING_DSN or --dsn")
    return _DbLookup(dsn)


def load_rows(path: Path) -> list[InjectedRow]:
    return [InjectedRow.model_validate_json(ln) for ln in path.read_text().splitlines() if ln]


def main(argv: list[str] | None = None) -> int:
    from eval.run import _git_sha

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--trace", type=Path, default=TRACE_PATH)
    ap.add_argument("--rows", type=Path, default=ROWS_PATH)
    ap.add_argument("--review", type=Path, default=REVIEW_PATH)
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument(
        "--sheet",
        action="store_true",
        help="rewrite only the review sheet from the rows file as it is (the rows are frozen "
        "while under review), with each cited fact and passage looked up in the serving database",
    )
    ap.add_argument("--dsn", default=os.environ.get("EDGARQA_SERVING_DSN"))
    args = ap.parse_args(argv)
    if args.sheet:
        rows = load_rows(args.rows)
        args.review.write_text(review_sheet(rows, db_lookup(args.dsn)) + "\n")
        print(f"wrote {args.review} from {len(rows)} frozen rows ({args.rows})")
        return 0
    do_build = args.build or not args.score
    do_score = args.score or not args.build
    trace, reference = load_trace(args.trace), load_reference()
    if do_build:
        rows = build(trace, reference)
        args.rows.parent.mkdir(parents=True, exist_ok=True)
        args.rows.write_text("".join(r.model_dump_json() + "\n" for r in rows))
        args.review.write_text(review_sheet(rows) + "\n")
        print(f"wrote {len(rows)} draft rows -> {args.rows} and {args.review}")
    if do_score:
        rows = load_rows(args.rows)
        report = {
            "kind": "verifier_injected_dev",
            "status": "DRAFT: mechanical rows, not hand-written, not gold; mutations of known "
            "shapes by the author of the checks, so an upper bound on unseen errors; controls are "
            "all dev bases, kept or not, and a dropped control is a false flag; the 20-row hand "
            "check is pending (adversarial_review.md)",
            "git_sha": _git_sha(),
            "rows_file": str(args.rows),
            "rows_sha256": hashlib.sha256(args.rows.read_bytes()).hexdigest(),
            "trace_file": str(args.trace),
            "trace_sha256": hashlib.sha256(args.trace.read_bytes()).hexdigest(),
            "seed": SEED,
            "llm_calls": 0,
            **score(rows, trace, reference),
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
        for title, table in (
            ("original rows", report["per_error_type"]),
            ("IN-PLAN rows (DRAFT)", report["in_plan"]["per_error_type"]),
        ):
            print(f"-- {title}")
            print(f"{'error type':18} {'n':>3} {'caught':>7} {'rate':>6}  caught by")
            for name, s in table.items():
                rate = s["catch_rate"]
                shown = f"{rate:.2f}" if isinstance(rate, float) else str(rate)
                caught_by = s.get("caught_by", "")
                print(f"{name:18} {s['n']:>3} {s.get('caught', 0):>7} {shown:>6}  {caught_by}")
        c = report["controls"]
        print(f"false flags on {c['n']} controls: {c['false_flagged']} ({c['false_flag_rate']})")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
