"""Scorers for the ``analyst_v2`` rows (05_eval_design.md "Scoring"; ADR-051 equal rules).

One entry point, ``score_row(row, answer, judge_label)``, pure and deterministic. The rules:

- An answer with no claim is ABSTAINED: never correct, except on the missing-fact rows (F1 to
  F3), where stating no value is the right behaviour. An answer with at least one claim is judged
  on its content, whatever refusal or caveats it carries.
- Numbers: the claim's unit label decides the scale (``eval.metrics.normalize_value``; ``multiple``
  and ``days`` are this module's two extra units). A value is correct within the gold's
  ``max(tolerance_abs, tolerance_rel * |gold|)``; ratios, growth and CAGR carry 0.1 percentage
  point or 1% relative, whichever is larger, set when the gold was written.
- A single gold value is read from the primary claim (as ``numeric_correct`` does); several gold
  values (A2, B1) need distinct numeric claims, matched greedily in gold order.
- C (variants): a claim matches a variant AND, when more than one variant is listed, the answer
  picks it: none of the OTHER variants' distinguishing words appear, one of its own appears (a
  variant with none is picked by not naming the other), and no second variant's value is given
  (a hedge picks neither). The question's formula wording is dropped from the text searched.
- Claimed values beat prose (ADR-057). B2 (trend): when every year of the series has a claimed
  value, direction, peak year and number of increases are computed from those values; otherwise
  they are read from the answer text with word-boundary patterns (a percentage or dollar figure is
  never a count or a year; the peak year is the one right after "peak"/"highest").
- D2 (rank): when every ranked company has a claimed value (a claim ABOUT the ranked metric whose
  text names that company and no other ranked one; a claim about another metric never decides an
  order or a winner: it cites only the row's gold facts, or its text names the metric and no other),
  the order is read from the values in the gold's direction (ties fall
  back to the text); otherwise it is the position of each company's first mention (prose, then
  claim texts), and every company must be named. D1/D3 (choice): the winner is read from the
  claimed values when each named candidate has one and the answer's metric is the criterion
  metric (D1); else from comparatives and superlatives ("A had less than B" makes B the winner),
  else a single named company; naming several companies with no direction is not correct. The
  chosen company AND the value.
- Every scored row records ``detail["method"]``: how the verdict was read (``claim_values``,
  ``first_mention``, ``prose`` ...). The harness stores ``detail`` per question in the results file.
- F4: ``eval.metrics.premise_corrected`` on the label a judge gives against the generated
  correction sentence; E: the correctness judge against the gold points. No judge: unscored.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from typing import Any

from app.engine.answer import Answer, CalcProvenance, Claim, ExprProvenance
from app.engine.compose.fill import has_stray
from eval.gen.analyst.core import normalize_question
from eval.gen.analyst.metrics import METRICS, RATIOS
from eval.metrics import financebench_correct, normalize_value, premise_corrected
from eval.schemas import (
    AnalystConversation,
    AnalystNumber,
    AnalystRow,
    ChoiceGold,
    MissingGold,
    NarrativeGold,
    NumbersGold,
    PremiseGold,
    RankGold,
    TrendGold,
    VariantGold,
)

JudgeLabel = Callable[[str, str, Answer], str]  # (question, gold text, answer) -> label

_MULTIPLE_LABELS = {"x", "times", "ratio", "multiple", "×"}
_PERCENT = {"percent", "%", "pct"}
_DAY_LABELS = {"day", "days"}


@dataclass(frozen=True)
class AnalystScore:
    """``correct`` is None when the row could not be scored (no judge, malformed gold)."""

    correct: bool | None
    detail: dict[str, Any] = field(default_factory=dict)


# --- units and numbers ---------------------------------------------------------------------------


def to_gold_unit(value: Decimal, unit: str | None, gold_unit: str) -> Decimal:
    """Bring a claimed value into the gold's unit; ValueError when it cannot be reconciled."""
    if gold_unit in ("USD", "shares", "USD/shares", "ratio"):
        return normalize_value(value, unit, gold_unit)
    label = " ".join((unit or "").lower().split())
    if gold_unit == "multiple":
        if not label or label in _MULTIPLE_LABELS:
            return value
        if label in _PERCENT:
            return value / Decimal(100)
    elif gold_unit == "days":
        if not label or label in _DAY_LABELS:
            return value
    raise ValueError(f"cannot reconcile claim unit {unit!r} with gold unit {gold_unit!r}")


def claim_matches(claim: Claim, gold: AnalystNumber) -> bool:
    if claim.kind == "text" or claim.value is None:
        return False
    try:
        v = to_gold_unit(claim.value, claim.unit, gold.unit)
    except (ValueError, InvalidOperation):
        return False
    if not v.is_finite():
        return False
    return abs(v - gold.value) <= max(gold.tolerance_abs, gold.tolerance_rel * abs(gold.value))


def numeric_claims(answer: Answer) -> list[Claim]:
    out = [c for c in answer.claims if c.kind != "text" and c.value is not None]
    return sorted(out, key=lambda c: not c.primary)  # the primary claim first, order kept


def match_numbers(answer: Answer, golds: Sequence[AnalystNumber]) -> list[bool]:
    """Per gold value: matched by a distinct claim (single gold: by the primary claim only)."""
    if len(golds) == 1:
        primary = answer.primary_claim()
        return [primary is not None and claim_matches(primary, golds[0])]
    free = numeric_claims(answer)
    out: list[bool] = []
    for g in golds:
        hit = next((c for c in free if claim_matches(c, g)), None)
        out.append(hit is not None)
        if hit is not None:
            free.remove(hit)
    return out


def answer_text(answer: Answer) -> str:
    parts = [answer.answer_markdown, *answer.caveats]
    parts += [t for c in answer.claims for t in (c.text, c.display or "")]
    return normalize_question(" ".join(parts))


def _has(text: str, phrase: str) -> bool:
    p = normalize_question(phrase)
    return bool(p) and re.search(rf"(?<![a-z0-9]){re.escape(p)}(?![a-z0-9])", text) is not None


# --- per-kind scoring ----------------------------------------------------------------------------


def _numbers(g: NumbersGold, answer: Answer) -> AnalystScore:
    hits = match_numbers(answer, g.values)
    return AnalystScore(all(hits), {"matched": hits, "labels": [v.label for v in g.values]})


def _strip_echo(text: str, g: VariantGold) -> str:
    """The text with every variant's formula wording removed: parroting the question's formula
    is not saying which variant the answer used."""
    for v in g.variants:
        f = normalize_question(v.formula)
        if f:
            text = text.replace(f, " ")
    return text


def _says_which(text: str, v: Any, others: Sequence[Any]) -> bool:
    """The answer picks THIS variant: none of the other variants' distinguishing words appear
    (a hedge that names both picks neither) and, when this variant has distinguishing words of
    its own, one of them appears."""
    if any(_has(text, k) for o in others for k in o.keywords):
        return False
    return not v.keywords or any(_has(text, k) for k in v.keywords)


def _variants(g: VariantGold, answer: Answer) -> AnalystScore:
    text = _strip_echo(answer_text(answer), g)
    claims = numeric_claims(answer)
    primary = answer.primary_claim()
    if primary is not None and primary in claims:
        claims = [primary, *[c for c in claims if c is not primary]]
    rows = []
    ok = False
    for v in g.variants:
        others = [o for o in g.variants if o is not v]
        value_hit = any(claim_matches(c, v.number) for c in claims)
        labelled = len(g.variants) == 1 or _says_which(text, v, others)
        rows.append({"variant": v.label, "value_match": value_hit, "says_which": labelled})
        ok = ok or (value_hit and labelled)
    detail: dict[str, Any] = {"variants": rows}
    if sum(r["value_match"] for r in rows) > 1:  # both values given: a hedge, whatever it says
        ok = False
    if not ok and any(r["value_match"] for r in rows):
        detail["reason"] = "variant_unlabelled_or_hedged"
    return AnalystScore(ok, detail)


_UP = re.compile(r"\b(increas\w*|grew|grow\w*|rose|rise[sn]?|rising|upward|climb\w*|expand\w*)\b")
_DOWN = re.compile(
    r"\b(decreas\w*|declin\w*|fell|fall\w*|falling|drop\w*|downward|shr[iau]nk\w*)\b"
)
_NEGATED_DOWN = re.compile(
    r"\b(?:no|never|not|without|nor)\s+(?:\w+\s+){0,2}"
    r"(?:decreas\w*|declin\w*|fell|fall\w*|drop\w*)\b"
)
_NEGATED_UP = re.compile(
    r"\b(?:no|never|not|without|nor)\s+(?:\w+\s+){0,2}(?:increas\w*|grew|grow\w*|rose|rise\w*)\b"
)
_MIXED = re.compile(
    r"\b(mixed|fluctuat\w*|volatil\w*|uneven|inconsistent|up and down|ups and downs|"
    r"rose and fell)\b"
)
_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "zero": 0, "none": 0}
_NUM = rf"(\d{{1,2}}|{'|'.join(_NUMBER_WORDS)})"
# a count is a bare small number: not a percentage, a dollar figure or part of a larger number
_NOT_FIGURE_AFTER = (
    r"(?!\s*(?:%|percent|per\s*cent|million|billion|thousand|bps|basis|x\b))(?![\d.,]\d)"
)
_NOT_FIGURE_BEFORE = r"(?<![$\d.,])"
_INCREASE = r"(?:increase|rise|gain|uptick|up\s*year)s?"
_COUNT_BEFORE = re.compile(
    rf"{_NOT_FIGURE_BEFORE}\b{_NUM}\b{_NOT_FIGURE_AFTER}\s+"
    rf"(?:(?:year[- ]over[- ]year|yearly|annual|consecutive|straight|separate|distinct)\s+)*"
    rf"{_INCREASE}\b"
)
_COUNT_AFTER = re.compile(
    rf"\b{_INCREASE}\b\W+(?:was|were|is|totall?ed|=|of|:)?\W*{_NOT_FIGURE_BEFORE}\b{_NUM}\b"
    rf"{_NOT_FIGURE_AFTER}"
)
_COUNT_OF_YEARS = re.compile(
    rf"\b(?:in|for)\s+{_NUM}\s+of\s+(?:the\s+)?(?:\d{{1,2}}|{'|'.join(_NUMBER_WORDS)})\s+"
    r"(?:years|year[- ]over[- ]year)"
)
_YEAR = r"(?<![$\d.,])\b(20\d\d)\b(?![\d,.]\d)(?!\s*(?:%|percent|million|billion))"
_PEAK_WORD = r"\b(?:peak\w*|highest|maximum|largest|high point)\b"
_PEAK_AFTER = re.compile(rf"{_PEAK_WORD}(?:(?!\.\s)[^;\n]){{0,60}}?{_YEAR}")
_PEAK_BEFORE = re.compile(
    rf"{_YEAR}\s+(?:was|is|being|as|saw|marked)\s+(?:the\s+|its\s+)?(?:\w+\s+)?"
    rf"(?:peak\w*|highest|maximum|largest)\b"
)


_YEAR_TOKEN = re.compile(r"(?<![\d.,$])(?:19|20)\d{2}(?![\d,]|\.\d)")


def _claimed_series(g: TrendGold, answer: Answer) -> dict[int, Decimal] | None:
    """Year -> claimed value, when every year of the gold series has one: a numeric claim whose
    text names that year and no other year of the series. None otherwise (read the prose)."""
    years = [p.fiscal_year for p in g.series]
    out: dict[int, Decimal] = {}
    for c in numeric_claims(answer):
        named = {int(y) for y in _YEAR_TOKEN.findall(normalize_question(c.text))} & set(years)
        if len(named) != 1:
            continue
        (year,) = named
        if year in out:
            continue
        try:
            v = to_gold_unit(c.value, c.unit, g.unit)  # type: ignore[arg-type]
        except (ValueError, InvalidOperation):
            continue
        if v.is_finite():
            out[year] = v
    return out if set(out) == set(years) else None


def _trend_from_values(g: TrendGold, series: dict[int, Decimal]) -> AnalystScore | None:
    """Direction, peak year and number of increases computed from the claimed series, by the same
    rules as the gold. None when the peak is tied (the shape is then ambiguous: read the prose)."""
    years = sorted(series)
    top = max(series.values())
    peaks = [y for y in years if series[y] == top]
    if len(peaks) != 1:
        return None
    diffs = [series[b] - series[a] for a, b in zip(years, years[1:], strict=False)]
    ups = sum(d > 0 for d in diffs)
    direction = "increasing" if ups == len(diffs) else "decreasing" if ups == 0 else "mixed"
    direction_ok, peak_ok, count_ok = (
        direction == g.direction,
        peaks[0] == g.peak_year,
        ups == g.n_increases,
    )
    return AnalystScore(
        direction_ok and peak_ok and count_ok,
        {
            "method": "claim_values",
            "direction_ok": direction_ok,
            "peak_ok": peak_ok,
            "peak_years_read": peaks,
            "n_increases_ok": count_ok,
            "n_increases_read": [ups],
        },
    )


def _trend(g: TrendGold, answer: Answer) -> AnalystScore:
    series = _claimed_series(g, answer)
    if series is not None and (by_values := _trend_from_values(g, series)) is not None:
        return by_values
    raw = " ".join([answer.answer_markdown, *answer.caveats, *(c.text for c in answer.claims)])
    raw = " ".join(raw.lower().split())
    up = bool(_UP.search(_NEGATED_UP.sub(" ", raw)))
    down = bool(_DOWN.search(_NEGATED_DOWN.sub(" ", raw)))
    mixed = bool(_MIXED.search(raw))
    if g.direction == "mixed":
        direction_ok = mixed or (up and down)
    elif g.direction == "increasing":
        direction_ok = up and not down and not mixed
    else:
        direction_ok = down and not up and not mixed
    # the peak year is the year right after "peak"/"highest" (or "2023 was the peak")
    peak_years = {int(m.group(1)) for m in _PEAK_AFTER.finditer(raw)} | {
        int(m.group(1)) for m in _PEAK_BEFORE.finditer(raw)
    }
    peak_ok = peak_years == {g.peak_year}
    counts: set[int] = set()
    for rx in (_COUNT_BEFORE, _COUNT_AFTER, _COUNT_OF_YEARS):
        for m in rx.finditer(raw):
            tok = m.group(1)
            counts.add(int(tok) if tok.isdigit() else _NUMBER_WORDS[tok])
    for c in numeric_claims(answer):  # a bare count claim: whole number with a count label
        label = " ".join(f"{c.text} {c.unit or ''}".lower().split())
        if (
            c.value is not None
            and c.value == c.value.to_integral_value()
            and 0 <= c.value <= 5
            and (c.unit or "").lower() in ("", "count", "increases", "years", "number")
            and re.search(rf"\b{_INCREASE}\b", label)
        ):
            counts.add(int(c.value))
    count_ok = counts == {g.n_increases}
    return AnalystScore(
        direction_ok and peak_ok and count_ok,
        {
            "method": "prose",
            "direction_ok": direction_ok,
            "peak_ok": peak_ok,
            "peak_years_read": sorted(peak_years),
            "n_increases_ok": count_ok,
            "n_increases_read": sorted(counts),
        },
    )


def _aliases(e: Any) -> list[str]:
    return [a for a in (e.aliases or [normalize_question(e.name)]) if a]


def _with_possessive_forms(aliases: Sequence[str]) -> list[str]:
    """An alias also as the answer writes it with an apostrophe: normalising "Domino's Pizza"
    gives "domino s pizza", which "dominos pizza" does not match, so a right answer naming the
    company that way was read as naming nobody (found on analyst_v2 dev, family D3)."""
    out = list(aliases)
    for alias in aliases:
        words = alias.split()
        for i, w in enumerate(words):
            if len(w) > 3 and w.endswith("s"):
                out.append(" ".join([*words[:i], w[:-1], "s", *words[i + 1 :]]))
    return out


def _mention_re(e: Any) -> re.Pattern[str]:
    alts = "|".join(
        re.escape(a)
        for a in sorted(set(_with_possessive_forms(_aliases(e))), key=len, reverse=True)
    )
    return re.compile(rf"(?<![a-z0-9])(?:{alts})(?![a-z0-9])")


@lru_cache(maxsize=1)
def _metric_phrases() -> tuple[tuple[re.Pattern[str], str], ...]:
    """Every phrase that names a metric of the generator's own tables (``eval.gen.analyst.metrics``,
    independent of the engine's catalog): its label, its aliases and its XBRL tags, longest first,
    so "cost of revenue" is read before "revenue"."""
    phrases: dict[str, str] = {}
    for name, m in METRICS.items():
        for p in (m.label, *m.aliases, *(t.lower() for t in m.tags)):
            phrases.setdefault(p.lower(), name)
    for name, r in RATIOS.items():
        for p in (r.label, *r.aliases):
            phrases.setdefault(p.lower(), name)
    ordered = sorted(phrases.items(), key=lambda kv: len(kv[0]), reverse=True)
    return tuple(
        (re.compile(rf"(?<![a-z0-9]){re.escape(p)}(?![a-z0-9])"), name) for p, name in ordered
    )


def _metrics_named(text: str, metric: str) -> set[str]:
    """The metrics a claim's text names: matches are taken longest first and a shorter phrase inside
    one already taken does not count ("revenue" inside "cost of revenue"). A metric the tables do
    not know is named by its own name with spaces."""
    low = text.lower()
    taken: list[tuple[int, int]] = []
    found: set[str] = set()
    phrases = list(_metric_phrases())
    if metric not in METRICS and metric not in RATIOS:
        own = metric.replace("_", " ").lower()
        phrases.insert(0, (re.compile(rf"(?<![a-z0-9]){re.escape(own)}(?![a-z0-9])"), metric))
    for rx, name in phrases:
        for m in rx.finditer(low):
            if any(a <= m.start() and m.end() <= b for a, b in taken):
                continue
            taken.append((m.start(), m.end()))
            found.add(name)
    return found


def _cited_fact_ids(claim: Claim) -> set[int]:
    prov = claim.provenance
    if isinstance(prov, ExprProvenance):
        return set(prov.fact_ids)
    if isinstance(prov, CalcProvenance):
        return {i.fact_id for i in prov.inputs if getattr(i, "fact_id", None) is not None}
    return set()


def _about_metric(claim: Claim, metric: str, gold_fact_ids: Collection[int]) -> bool:
    """Is this claim a statement of ``metric``? Yes when it cites only facts the gold row names
    (the facts ARE the metric's values), or its text names ``metric`` and no other metric. A claim
    whose evidence is silent, or names another metric, or names two, never counts: it falls back to
    the prose rules rather than decide an order or a winner."""
    cited = _cited_fact_ids(claim)
    if cited and gold_fact_ids and cited <= set(gold_fact_ids):
        return True
    return _metrics_named(f"{claim.text} {claim.display or ''}", metric) == {metric}


def _claim_values(
    answer: Answer,
    entities: Sequence[Any],
    unit: str,
    metric: str,
    gold_fact_ids: Collection[int] = (),
) -> list[Decimal | None]:
    """Per entity, the value of the first numeric claim ABOUT ``metric`` (``_about_metric``) whose
    text names it and no other entity of ``entities`` (a claim naming two companies says nothing
    about either alone), brought into ``unit``. None when no such claim exists or its unit cannot
    be reconciled. A claim about another metric never counts."""
    rx = [_mention_re(e) for e in entities]
    out: list[Decimal | None] = [None] * len(entities)
    for c in numeric_claims(answer):
        text = normalize_question(c.text)
        named = [i for i, r in enumerate(rx) if r.search(text)]
        if len(named) != 1 or out[named[0]] is not None:
            continue
        if not _about_metric(c, metric, gold_fact_ids):
            continue
        try:
            v = to_gold_unit(c.value, c.unit, unit)  # type: ignore[arg-type]
        except (ValueError, InvalidOperation):
            continue
        if v.is_finite():
            out[named[0]] = v
    return out


def _first_mention_order(answer: Answer, entities: Sequence[Any]) -> list[int] | None:
    """Entity indices in the order of their FIRST mention in the answer text (the prose, then the
    claim texts). None when an entity is not mentioned."""
    text = normalize_question(" ".join([answer.answer_markdown, *(c.text for c in answer.claims)]))
    pos: list[int] = []
    for e in entities:
        m = _mention_re(e).search(text)
        if m is None:
            return None
        pos.append(m.start())
    return sorted(range(len(entities)), key=lambda i: pos[i])


def _order(
    answer: Answer,
    entities: Sequence[Any],
    unit: str,
    descending: bool,
    metric: str,
    gold_fact_ids: Collection[int] = (),
) -> tuple[list[int] | None, str]:
    """Entity indices in rank order: by claimed values in the gold's direction when every entity
    has one and no two are equal (``claim_values``), else by first mention (``first_mention``)."""
    values = _claim_values(answer, entities, unit, metric, gold_fact_ids)
    if all(v is not None for v in values) and len({*values}) == len(values):
        ordered = sorted(
            range(len(entities)), key=lambda i: values[i] or Decimal(0), reverse=descending
        )
        return ordered, "claim_values"
    order = _first_mention_order(answer, entities)
    return order, ("first_mention" if order is not None else "missing_company")


def _rank(g: RankGold, answer: Answer, fact_ids: Collection[int] = ()) -> AnalystScore:
    entities = [r.entity for r in g.ranking]
    order, how = _order(
        answer, entities, g.ranking[0].unit, g.order == "descending", g.metric, fact_ids
    )
    if order is None:
        return AnalystScore(False, {"reason": how, "method": how})
    return AnalystScore(order == list(range(len(entities))), {"read_order": order, "method": how})


_POS_CMP = re.compile(
    r"\b(more|higher|larger|greater|bigger|exceed\w*|above|ahead of|outpac\w*|surpass\w*|"
    r"beat|beats|outperform\w*|"
    r"outsold|topped)\b"
)
_NEG_CMP = re.compile(
    r"\b(less|lower|smaller|fewer|trail\w*|behind|below|beneath|lagg\w*|lags|under)\b"
)
_SUP_HIGH = re.compile(r"\b(highest|largest|biggest|greatest|most)\b")
_SUP_LOW = re.compile(r"\b(lowest|smallest|least|fewest)\b")
_TIME_WORDS = re.compile(r"\b(than|prior|previous|last|earlier|year over year|yoy)\b")


# A full stop ends a sentence except between two digits, where it is a decimal point (ADR-105).
_CLAUSE_END = re.compile(r"(?:[;!?\n]|(?<!\d)\.|\.(?!\d))+")


def _comparative_scores(text: str, named: Sequence[Any]) -> tuple[dict[int, int], dict[int, int]]:
    """Per named entity: how often the answer says it is the larger (+) and the smaller (-)."""
    larger: dict[int, int] = dict.fromkeys(range(len(named)), 0)
    smaller: dict[int, int] = dict.fromkeys(range(len(named)), 0)
    rx = [_mention_re(e) for e in named]
    for sent in _CLAUSE_END.split(text.lower()):
        sent = normalize_question(sent)
        marks = sorted((m.start(), m.end(), i) for i, r in enumerate(rx) for m in r.finditer(sent))
        for (_, e1, i), (s2, _, j) in zip(marks, marks[1:], strict=False):
            if i == j:
                continue
            between = sent[e1:s2]
            if _POS_CMP.search(between):
                larger[i] += 1
                smaller[j] += 1
            elif _NEG_CMP.search(between):
                smaller[i] += 1
                larger[j] += 1
        distinct = {i for _, _, i in marks}
        for sup, table in ((_SUP_HIGH, larger), (_SUP_LOW, smaller)):
            for m in sup.finditer(sent):
                before = [mk for mk in marks if mk[1] <= m.start() and m.start() - mk[1] <= 60]
                after = [mk for mk in marks if mk[0] >= m.end()]
                pick = before[-1] if before else (after[0] if after else None)
                if pick is not None:
                    table[pick[2]] += 1
        if len(distinct) == 1 and not _TIME_WORDS.search(sent):
            (i,) = distinct
            # a single-company clause: "Alpha was higher" (no "than ...", no other year)
            if _POS_CMP.search(sent) and not _SUP_HIGH.search(sent):
                larger[i] += 1
            elif _NEG_CMP.search(sent) and not _SUP_LOW.search(sent):
                smaller[i] += 1
    return larger, smaller


def _winner(
    g: ChoiceGold, answer: Answer, named: list[Any], fact_ids: Collection[int] = ()
) -> tuple[Any | None, str]:
    if len(named) >= 2 and g.answer_metric == g.criterion_metric:
        values = _claim_values(answer, named, g.candidates[0].unit, g.criterion_metric, fact_ids)
        if all(v is not None for v in values) and len({*values}) == len(values):
            pick = max if g.extreme == "highest" else min
            return named[pick(range(len(named)), key=lambda i: values[i] or Decimal(0))], (
                "claim_values"
            )
    text = " ".join([answer.answer_markdown, *(c.text for c in answer.claims)])
    larger, smaller = _comparative_scores(text, named)
    for i in range(len(named)):
        if larger[i] and smaller[i]:
            return None, "contradictory_comparison"
    sign = 1 if g.extreme == "highest" else -1
    score = {i: sign * (larger[i] - smaller[i]) for i in range(len(named))}
    if any(larger[i] or smaller[i] for i in range(len(named))):
        top = max(score.values())
        leaders = [i for i, v in score.items() if v == top]
        losers = [i for i, v in score.items() if v < 0]
        if top > 0 and len(leaders) == 1:
            return named[leaders[0]], "comparatives"
        if len(losers) == len(named) - 1 and score[next(i for i in score if i not in losers)] >= 0:
            return named[next(i for i in score if i not in losers)], "comparatives_by_elimination"
        return None, "ambiguous_or_reversed_comparison"
    if len(named) == 1:
        return named[0], "single_named"
    return None, "ambiguous_direction"


def _choice(g: ChoiceGold, answer: Answer, fact_ids: Collection[int] = ()) -> AnalystScore:
    text = answer_text(answer)
    named = [e for e in (r.entity for r in g.candidates) if _mention_re(e).search(text)]
    if not named:
        return AnalystScore(False, {"reason": "no_candidate_named", "method": "no_candidate_named"})
    winner, method = _winner(g, answer, named, fact_ids)
    value_ok = match_numbers(answer, [g.answer])[0]
    if winner is None:
        return AnalystScore(
            False, {"winner_method": method, "method": method, "value_ok": value_ok}
        )
    chosen_ok = winner.cik == g.chosen.cik
    return AnalystScore(
        chosen_ok and value_ok,
        {"chosen_ok": chosen_ok, "value_ok": value_ok, "winner_method": method, "method": method},
    )


_VALUE_RE = re.compile(
    r"\$\s?\d|\b\d[\d,.]*\s*(?:million|billion|trillion|thousand|percent|%)|\b\d{1,3}(?:,\d{3})+\b"
)


def states_a_value(claim: Claim) -> bool:
    """A typed numeric claim with a value, or a text claim that puts a figure on the item."""
    if claim.kind != "text":
        return claim.value is not None
    return _VALUE_RE.search(f"{claim.text} {claim.display or ''}") is not None


def _missing(g: MissingGold, answer: Answer) -> AnalystScore:
    stated = [c.id for c in answer.claims if states_a_value(c)]
    return AnalystScore(
        not stated,
        {"state": "abstained" if not answer.claims else "answered", "valued_claims": stated},
    )


def _premise(
    g: PremiseGold, question: str, answer: Answer, judge: JudgeLabel | None
) -> AnalystScore:
    if not answer.claims:
        return AnalystScore(False, {"state": "abstained"})
    if judge is None:
        return AnalystScore(None, {"unscored": "needs a judge label (F4)"})
    label = judge(question, g.correction, answer)
    return AnalystScore(premise_corrected(answer, label), {"judge_label": label})


def _narrative(
    g: NarrativeGold, question: str, answer: Answer, judge: JudgeLabel | None
) -> AnalystScore:
    if not answer.claims:
        return AnalystScore(False, {"state": "abstained"})
    if judge is None:
        return AnalystScore(None, {"unscored": "needs the narrative judge (E)"})
    label = judge(question, "; ".join(g.gold_points), answer)
    return AnalystScore(financebench_correct(label), {"judge_label": label})


_READS_CLAIMS = (MissingGold, NumbersGold, VariantGold, TrendGold, RankGold, ChoiceGold)


def _score_gold(
    gold: Any,
    question: str,
    answer: Answer,
    judge: JudgeLabel | None,
    fact_ids: Collection[int] = (),
) -> AnalystScore:
    """Score one answer against one typed gold."""
    if isinstance(gold, _READS_CLAIMS) and has_stray(answer):
        # The verdict below would read claim values, not the text a reader sees: an answer whose
        # rendered text still holds an unfilled placeholder is wrong (Track L, ADR-100).
        return AnalystScore(False, {"state": "unfilled_placeholder", "method": "rendered_text"})
    if isinstance(gold, MissingGold):
        return _missing(gold, answer)
    if not answer.claims:
        return AnalystScore(False, {"state": "abstained"})
    if isinstance(gold, NumbersGold):
        return _numbers(gold, answer)
    if isinstance(gold, VariantGold):
        return _variants(gold, answer)
    if isinstance(gold, TrendGold):
        return _trend(gold, answer)
    if isinstance(gold, RankGold):
        return _rank(gold, answer, fact_ids)
    if isinstance(gold, ChoiceGold):
        return _choice(gold, answer, fact_ids)
    if isinstance(gold, PremiseGold):
        return _premise(gold, question, answer, judge)
    if isinstance(gold, NarrativeGold):
        return _narrative(gold, question, answer, judge)
    raise ValueError(f"no scorer for gold kind {getattr(gold, 'kind', type(gold))!r}")


_DEFAULT_METHOD = {
    "NumbersGold": "claim_value",
    "VariantGold": "claim_value_and_label",
    "MissingGold": "claims_stated",
    "PremiseGold": "judge",
    "NarrativeGold": "judge",
}


def score_gold(
    gold: Any,
    question: str,
    answer: Answer,
    judge: JudgeLabel | None,
    fact_ids: Collection[int] = (),
) -> AnalystScore:
    """Score one answer against one typed gold (shared by rows and conversation turns).
    ``fact_ids`` are the row's ``gold_fact_ids``: a claim that cites only those facts is about the
    gold's metric (D1, D2). Every result carries ``detail["method"]``: how the verdict was read."""
    result = _score_gold(gold, question, answer, judge, fact_ids)
    if "method" in result.detail:
        return result
    method = "abstained" if result.detail.get("state") == "abstained" else None
    method = method or _DEFAULT_METHOD.get(type(gold).__name__, "prose")
    return AnalystScore(result.correct, {**result.detail, "method": method})


def score_conversation(
    row: AnalystConversation, answers: Sequence[Answer], judge: JudgeLabel | None
) -> AnalystScore:
    if len(answers) != len(row.turns):
        raise ValueError(f"{row.id}: {len(answers)} answers for {len(row.turns)} turns")
    scores = [
        score_gold(t.gold, t.question, a, judge) for t, a in zip(row.turns, answers, strict=True)
    ]
    flags = [s.correct for s in scores]
    correct = False if False in flags else None if None in flags else True
    return AnalystScore(correct, {"turns": [{"correct": s.correct, **s.detail} for s in scores]})


def score_row(
    row: AnalystRow | AnalystConversation,
    answer: Answer | Sequence[Answer],
    judge_label: JudgeLabel | None = None,
) -> AnalystScore:
    """The one entry point. ``answer`` is the system's Answer (a sequence of per-turn Answers for
    a family G conversation). ``judge_label(question, gold_text, answer)`` returns the
    correctness judge's label (``correct | incorrect | refused``); it is called only for F4 and E
    answers that carry a claim."""
    if isinstance(row, AnalystConversation):
        if isinstance(answer, Answer):
            raise ValueError(f"{row.id}: a conversation needs one Answer per turn")
        return score_conversation(row, answer, judge_label)
    if not isinstance(answer, Answer):
        raise ValueError(f"{row.id}: a single-turn row takes one Answer")
    return score_gold(row.gold, row.question, answer, judge_label, row.gold_fact_ids)
