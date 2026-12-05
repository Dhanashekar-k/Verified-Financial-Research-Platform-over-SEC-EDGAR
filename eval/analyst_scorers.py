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
  says which (one of the variant's keywords appears in the answer text).
- B2 (trend): direction, peak year and number of increases are read from the answer text.
- D2 (rank): the full order. D1/D3 (choice): the chosen company AND the value.
- F4: ``eval.metrics.premise_corrected`` on the label a judge gives against the generated
  correction sentence; E: the correctness judge against the gold points. No judge: unscored.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from app.engine.answer import Answer, Claim
from eval.gen.analyst.core import normalize_question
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


def _variants(g: VariantGold, answer: Answer) -> AnalystScore:
    text = answer_text(answer)
    claims = numeric_claims(answer)
    primary = answer.primary_claim()
    if primary is not None and primary in claims:
        claims = [primary, *[c for c in claims if c is not primary]]
    rows = []
    ok = False
    for v in g.variants:
        value_hit = any(claim_matches(c, v.number) for c in claims)
        labelled = len(g.variants) == 1 or any(_has(text, k) for k in v.keywords)
        rows.append({"variant": v.label, "value_match": value_hit, "says_which": labelled})
        ok = ok or (value_hit and labelled)
    detail: dict[str, Any] = {"variants": rows}
    if not ok and any(r["value_match"] for r in rows):
        detail["reason"] = "variant_unlabelled"
    return AnalystScore(ok, detail)


_UP = ("increas", "grew", "grow", "rose", "rise", "upward", "climb", "higher", "expand")
_DOWN = ("decreas", "declin", "fell", "fall", "drop", "downward", "shrank", "shrink", "lower")
_MIXED = ("mixed", "fluctuat", "volatile", "uneven", "inconsistent", "up and down", "rose and fell")
_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "zero": 0, "no": 0}
_PEAK = r"(?:peak|highest|high point|maximum|largest|top)"
_COUNT = r"(?:year[- ]over[- ]year |yearly |annual )?(?:increase|rise|gain|growth)s?"


def _trend(g: TrendGold, answer: Answer) -> AnalystScore:
    text = answer_text(answer)
    up = any(w in text for w in _UP)
    down = any(w in text for w in _DOWN)
    mixed = any(w in text for w in _MIXED)
    if g.direction == "mixed":
        direction_ok = mixed or (up and down)
    elif g.direction == "increasing":
        direction_ok = up and not down and not mixed
    else:
        direction_ok = down and not up and not mixed
    peak_years = {
        int(y)
        for m in re.finditer(rf"{_PEAK}\W+(?:\w+\W+){{0,8}}?(20\d\d)", text)
        for y in [m.group(1)]
    } | {
        int(y)
        for m in re.finditer(rf"(20\d\d)\W+(?:\w+\W+){{0,6}}?{_PEAK}", text)
        for y in [m.group(1)]
    }
    peak_ok = peak_years == {g.peak_year}
    counts: set[int] = set()
    for m in re.finditer(
        rf"\b(\d{{1,2}}|{'|'.join(_NUMBER_WORDS)})\b\s+(?:\w+\s+){{0,2}}?{_COUNT}", text
    ):
        tok = m.group(1)
        counts.add(int(tok) if tok.isdigit() else _NUMBER_WORDS[tok])
    for c in numeric_claims(answer):  # a bare count claim: "increases" with a whole-number value
        if c.value is not None and c.value == c.value.to_integral_value() and c.value <= 5:
            label = normalize_question(f"{c.text} {c.unit or ''}")
            if re.search(rf"\b{_COUNT}", label) and "peak" not in label:
                counts.add(int(c.value))
    count_ok = counts == {g.n_increases}
    return AnalystScore(
        direction_ok and peak_ok and count_ok,
        {
            "direction_ok": direction_ok,
            "peak_ok": peak_ok,
            "peak_years_read": sorted(peak_years),
            "n_increases_ok": count_ok,
            "n_increases_read": sorted(counts),
        },
    )


def _order(answer: Answer, entities: Sequence[Any]) -> tuple[list[int] | None, str]:
    """Entity indices in the order the answer presents them (claims first, then the prose)."""

    def first_pos(text: str, e: Any) -> int | None:
        hits = [
            m.start()
            for a in e.aliases or [normalize_question(e.name)]
            for m in re.finditer(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", text)
        ]
        return min(hits) if hits else None

    by_claim: list[int] = []
    for c in answer.claims:
        t = normalize_question(c.text)
        for i, e in enumerate(entities):
            if i not in by_claim and first_pos(t, e) is not None:
                by_claim.append(i)
                break
    if len(by_claim) == len(entities):
        return by_claim, "claims"
    text = normalize_question(answer.answer_markdown) or answer_text(answer)
    pos = [first_pos(text, e) for e in entities]
    if any(p is None for p in pos):
        return None, "missing_company"
    return sorted(range(len(entities)), key=lambda i: pos[i] or 0), "prose"


def _rank(g: RankGold, answer: Answer) -> AnalystScore:
    entities = [r.entity for r in g.ranking]
    order, how = _order(answer, entities)
    if order is None:
        return AnalystScore(False, {"reason": how})
    return AnalystScore(order == list(range(len(entities))), {"read_order": order, "method": how})


def _claim_value_for(answer: Answer, entity: Any) -> Decimal | None:
    for c in numeric_claims(answer):
        t = normalize_question(c.text)
        if any(_has(t, a) for a in entity.aliases or [normalize_question(entity.name)]):
            return c.value
    return None


def _choice(g: ChoiceGold, answer: Answer) -> AnalystScore:
    text = answer_text(answer)
    ents = [r.entity for r in g.candidates]
    named = [
        e for e in ents if any(_has(text, a) for a in (e.aliases or [normalize_question(e.name)]))
    ]
    if not named:
        return AnalystScore(False, {"reason": "no_candidate_named"})
    attributed = {e.cik: _claim_value_for(answer, e) for e in named}
    method = "single_named"
    if len(named) == 1:
        winner = named[0]
    elif all(v is not None for v in attributed.values()) and len(set(attributed.values())) > 1:
        sign = 1 if g.extreme == "highest" else -1
        winner = max(named, key=lambda e: sign * (attributed[e.cik] or Decimal(0)))
        method = "claimed_values"
    else:
        pos = {e.cik: min(text.find(a) for a in e.aliases if a in text) for e in named}
        winner = min(named, key=lambda e: pos[e.cik])
        method = "first_named"
    value_ok = match_numbers(answer, [g.answer])[0]
    chosen_ok = winner.cik == g.chosen.cik
    return AnalystScore(
        chosen_ok and value_ok,
        {"chosen_ok": chosen_ok, "value_ok": value_ok, "winner_method": method},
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


def score_gold(gold: Any, question: str, answer: Answer, judge: JudgeLabel | None) -> AnalystScore:
    """Score one answer against one typed gold (shared by rows and conversation turns)."""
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
        return _rank(gold, answer)
    if isinstance(gold, ChoiceGold):
        return _choice(gold, answer)
    if isinstance(gold, PremiseGold):
        return _premise(gold, question, answer, judge)
    if isinstance(gold, NarrativeGold):
        return _narrative(gold, question, answer, judge)
    raise ValueError(f"no scorer for gold kind {getattr(gold, 'kind', type(gold))!r}")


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
    return score_gold(row.gold, row.question, answer, judge_label)
