"""Deterministic check of a numeric claim (M06 3.2, ADR-049 D1-D3 and its spec decisions).
**Shekar-owned.**

Check 1 of the reshaped verifier (ADR-057): **re-execute the claim's expression and compare it with
the value it states.** A ``calc`` claim (ADR-052) is re-run by ``compose.calc.evaluate_calc`` over
the live facts and the shown passages (inputs, declared scales, ``**``) and compared with
``value`` and ``display``; its ``metadata_match`` holds every input to the allowed companies and
its ``number_in_text`` the text to the recomputed figure. An ``expr`` claim is checked as below.

``check_numeric`` is called for every claim of kind ``numeric`` or ``numeric_derived``. No LLM
sees such a claim. It returns ``CheckOutcome(checks, reason)``: each of the three checks it
decides is ``pass`` or ``fail`` (``n/a`` when an earlier failure makes it undecidable);
``quote_substring`` and ``entailment`` stay ``n/a``; ``reason`` says what failed.

provenance_exec
  - The provenance is ``expr`` (a numeric claim citing a chunk fails here).
  - **D2:** ``(expr, set(fact_ids))`` equals that of a ``ctx.results`` entry (the *matched
    result*), or of a restated note on one: expr ``f:<note.latest_fact_id>``, only when the note
    has a ``latest_value`` and the result's unit is not ``ratio``. An expression the compiler did
    not build fails, even if its arithmetic is right.
  - Every cited fact is in ``evidence.facts``.
  - Re-evaluate ``expr`` in ``Decimal`` over the facts' values: ``v*``.
  - A cited fact with ``derived_from`` ([FY, 9M]) is recomputed: both parents are in the
    evidence and ``first.value - second.value`` equals the stored value. A missing parent fails
    (D7: fail closed).
  - **D1:** ``claim.value`` is present and ``|claim.value - v*| <=
    numbers.value_tolerance(v*, claim.display, rel=cfg.rel_tolerance)``. A ``display``, when
    present, writes at least one value, and every value in it is within that tolerance of ``v*``.

number_in_text
  - At least one number of kind ``value`` in ``claim.text`` states ``v*`` at its own precision.
    A text that writes **no** value number at all passes when the claim's display is present and
    was checked against ``v*`` (``render`` shows the display then; ADR-057).
  - Every other value number states ``v*``, a cited fact's value or a restated note's latest
    value (decision F; the latter only when that fact is live and agrees with the note).
  - Percent and ratio are the same thing in base units, but a bare whole number never states a
    ratio (its precision is 50 points), and the written unit must fit ("$", "shares", "%").
  - The sign is as written. Decline wording lets an unsigned magnitude state a negative; so
    does comparison wording in a company difference.

metadata_match (facts)
  - Each cited fact is ``us-gaap``; its ``cik`` is the matched result's ``cik`` (for a
    ``difference``, ``cik`` or ``compare_cik``) and is in ``ctx.allowed_ciks`` when that is not
    empty.
  - Its fiscal year and period are the matched result's. For ``growth`` the facts cover exactly
    the result's period and the base period (``compose.composer.growth_base``), which is not
    always t-1. A derived Q4 row is matched on its own period, not its parents'.
  - Its ``tag`` is one of the catalog tags of the result's metric, or of an operand of its
    formula or fallback formula; its ``uom`` fits the unit of a metric that has that tag.
    ``USD/shares`` metrics accept ``USD`` or ``USD/shares``.
  - **D:** ``claim.unit`` is the result's unit. It may be missing for a metric whose catalog
    unit is ``ratio``, and (ADR-057, reversing the first reading) when the claim's display
    names the unit ("$1.3 billion"): the figure is recomputed and the display checked, so a
    missing label hid nothing.

metadata_match (wording, D3; fails this same check)
  - **Years:** "fiscal YYYY" / "FYYYYY" is a cited fact's ``fiscal_year``. Any other year is
    that, the result's or growth base's year, or the calendar year of a cited ``period_end``.
    A year inside a date is a label and is not checked.
  - **Quarter:** every quarter named (``Q2``, "second quarter") is the matched result's. A
    full-year result's claim names no quarter.
  - **Company:** the companies named (name, alias or ALL-CAPS ticker) are the matched result's
    (either or both for a difference). A one-letter or ordinary-word ticker names nobody, and
    an exchange's name is not a company. A claim naming no company passes. A restated figure
    cited under a difference is held to its own fact's company (decision K).
  - **Direction:** for ``growth`` and ``difference``, a direction word bound to the number that
    states the result may not contradict its sign.
  - **Comparison:** in a difference, "higher / lower / more / less ... than" must agree with
    (the company named first minus the one after "than"). With no company before the relation,
    or none right after "than", it is not checked.
  - **Not checked (documented limit):** the metric's name in the text.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal

from app.engine.answer import MAX_EXPONENT, CalcProvenance, Claim, ExprProvenance
from app.engine.compose.calc import CalcError, evaluate_calc, input_value
from app.engine.compose.composer import growth_base
from app.engine.entities.resolve_company import name_variants, normalize_name, normalize_ticker
from app.engine.plan.catalog import dependencies
from app.engine.plan.fiscal_labels import label_years, own_label
from app.engine.plan.schema import Note, NumericResult
from app.engine.verify import numbers
from app.engine.verify.models import (
    CheckOutcome,
    Checks,
    CompanyName,
    Evidence,
    FactRow,
    VerifyConfig,
    VerifyContext,
)
from app.engine.verify.numbers import ParsedNumber, UnitHint, parse_numbers
from app.engine.verify.quotes import Wording, wording

IMPLEMENTED = True

_Hints = frozenset[UnitHint | None]
_HINTS: dict[str, _Hints] = {  # what may be written beside a number of each unit
    "USD": frozenset({None, "currency"}),
    "USD/shares": frozenset({None, "currency", "per_share"}),
    "shares": frozenset({None, "shares"}),
    "ratio": frozenset({None, "percent", "bps", "multiple"}),
}
_UOMS: dict[str, frozenset[str]] = {  # fact uoms that fit a metric's unit
    "USD": frozenset({"USD"}),
    "USD/shares": frozenset({"USD", "USD/shares"}),
    "shares": frozenset({"shares"}),
}


# --- provenance ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Match:
    result: NumericResult
    restated: Note | None = None  # set when the claim cites a note's latest restated value


def _compiled(provenance: ExprProvenance, results: Sequence[NumericResult]) -> _Match | None:
    """D2: the compiled result, or restated note, whose expression the claim cites."""
    ids = set(provenance.fact_ids)
    for r in results:
        if provenance.expr == r.expr and ids == set(r.fact_ids):
            return _Match(r)
    for r in results:
        if r.unit == "ratio":
            continue
        for note in r.notes:
            latest = note.latest_fact_id
            if (
                latest is not None
                and note.latest_value is not None
                and provenance.expr == f"f:{latest}"
                and ids == {latest}
            ):
                return _Match(r, restated=note)
    return None


_FACT_TOKEN = re.compile(r"f:(-?[0-9]+)")


def _evaluate(expr: str, facts: Mapping[int, FactRow]) -> Decimal:
    """``expr`` in ``Decimal`` over the live facts. Raises ``ArithmeticError`` (division by
    zero) or ``ValueError`` (anything outside the 4.3 grammar)."""
    names: dict[str, int] = {}

    def name(match: re.Match[str]) -> str:
        key = f"_f{len(names)}"
        names[key] = int(match[1])
        return f" {key} "

    source = _FACT_TOKEN.sub(name, expr).strip()

    def value(node: ast.expr) -> Decimal:
        if isinstance(node, ast.Name) and node.id in names:
            return facts[names[node.id]].value
        if isinstance(node, ast.Constant):
            return Decimal(ast.get_source_segment(source, node) or "")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -value(node.operand)
        if isinstance(node, ast.BinOp):
            left, right = value(node.left), value(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.Pow):  # a compiled CAGR: (end / start) ** (1 / years) - 1
                if abs(right) > MAX_EXPONENT:
                    raise ValueError(f"expr {expr!r}: exponent beyond +-{MAX_EXPONENT}")
                if left < 0 and right != right.to_integral_value():
                    raise ArithmeticError("a root of a negative number")
                return left**right
        raise ValueError(f"expr {expr!r} is not arithmetic over facts")

    return value(ast.parse(source, mode="eval").body)


def _derivation_problem(fact: FactRow, facts: Mapping[int, FactRow]) -> str | None:
    if fact.derived_from is None:
        return None
    parents = [facts.get(i) for i in fact.derived_from]
    if len(parents) != 2 or parents[0] is None or parents[1] is None:
        return "a derived figure's two source facts are not both on record"
    if parents[0].value - parents[1].value != fact.value:
        return "a derived figure does not equal its first source fact minus its second"
    return None


def _re_execute(
    provenance: ExprProvenance, evidence: Evidence
) -> tuple[Decimal | None, str | None]:
    """``(v*, None)``, or ``(None, why it cannot be computed)``."""
    for fact_id in provenance.fact_ids:
        fact = evidence.facts.get(fact_id)
        if fact is None:
            return None, "a cited fact is not on record"
        if problem := _derivation_problem(fact, evidence.facts):
            return None, problem
    try:
        return _evaluate(provenance.expr, evidence.facts), None
    except (ArithmeticError, ValueError):
        return None, "the expression cannot be evaluated over the cited facts"


def _value_problem(claim: Claim, v: Decimal, cfg: VerifyConfig) -> str | None:
    """D1 for ``claim.value`` and ``claim.display``."""
    tolerance = numbers.value_tolerance(v, claim.display, rel=cfg.rel_tolerance)
    if claim.value is None or not claim.value.is_finite():
        return "the claim has no value"
    if abs(claim.value - v) > tolerance:
        return "the claim's value is not what its facts give"
    if claim.display is not None:
        shown = [n for n in parse_numbers(claim.display) if n.kind == "value"]
        if not shown or any(abs(n.value - v) > tolerance for n in shown):
            return "the claim's display does not state what its facts give"
    return None


# --- the claim's facts ---------------------------------------------------------------------------


def _tag_units(metric: str, tag: str, ctx: VerifyContext) -> set[str]:
    """The units of the metrics, among ``metric`` and its operands, that ``tag`` belongs to."""
    if metric not in ctx.catalog:
        return set()
    related = {metric} | dependencies(metric, ctx.catalog)
    return {ctx.catalog[m].unit for m in related if tag in (ctx.catalog[m].tags or [])}


def _base_period(result: NumericResult, ctx: VerifyContext) -> tuple[int, str]:
    label = growth_base(result, ctx.plan, ctx.label_shifts)  # "FY2021" or "Q2 FY2021"
    period, _, year = label.rpartition("FY")
    return int(year), period.strip() or "FY"


def _result_companies(match: _Match) -> set[int]:
    r = match.result
    return {r.cik} if r.compare_cik is None else {r.cik, r.compare_cik}


def _uses_average_balance(result: NumericResult, ctx: VerifyContext) -> bool:
    """The metric (or the second metric of a ratio) is, or is computed from, a mean of a balance
    over this and the prior year end (``average_of``, ADR-054): inventory turnover, return on
    assets. Its expression cites the prior year's balance."""
    for name in (result.metric, result.metric_b):
        if name is None or name not in ctx.catalog:
            continue
        for related in {name} | dependencies(name, ctx.catalog):
            if ctx.catalog[related].average_of is not None:
                return True
    return False


def _wanted_periods(
    result: NumericResult, ctx: VerifyContext
) -> tuple[set[tuple[int, str]], set[tuple[int, str]]]:
    """``(own, prior)``: the fiscal periods the cited facts must cover, exactly. ``own`` is the
    result's period, a growth's base and every period an average, change or CAGR is over
    (``result.periods``). ``prior`` is, for a metric built on an average balance, the same period
    one fiscal year earlier for each of those; only a balance (``qtrs == 0``) may be of it."""
    own: set[tuple[int, str]] = {(result.fiscal_year, result.fiscal_period)}
    if result.operation == "growth":
        own.add(_base_period(result, ctx))
    own |= {(p.fiscal_year, p.fiscal_period) for p in result.periods}
    prior = {(year - 1, period) for year, period in own} - own
    return own, prior if _uses_average_balance(result, ctx) else set()


def _fact_problems(match: _Match, facts: Sequence[FactRow], ctx: VerifyContext) -> list[str]:
    result = match.result
    problems: list[str] = []
    for fact in facts:
        if fact.taxonomy != "us-gaap":
            problems.append("a cited fact is not a us-gaap fact")
        if fact.cik not in _result_companies(match) or (
            ctx.allowed_ciks and fact.cik not in ctx.allowed_ciks
        ):
            problems.append("a cited fact belongs to another company")
        units = _tag_units(result.metric, fact.tag, ctx)
        if not units:
            problems.append(f"a cited fact's tag is not one of {result.metric}'s")
        elif not any(fact.uom in _UOMS.get(u, frozenset()) for u in units):
            problems.append("a cited fact's unit does not fit the metric")
    periods = {(f.fiscal_year, f.fiscal_period) for f in facts}
    own, prior = _wanted_periods(result, ctx)
    flow_in_prior = any(
        (f.fiscal_year, f.fiscal_period) in prior and (f.fiscal_year, f.fiscal_period) not in own
        and f.qtrs != 0
        for f in facts
    )  # fmt: skip
    if periods != own | prior or flow_in_prior:
        problems.append("the cited facts are not of the periods the result is for")
    return problems


def _display_names_the_unit(claim: Claim, result: NumericResult) -> bool:
    """A claim with no ``unit`` field still says what its figure is when its (verified) display
    does: "$1.3 billion", "15.7 billion shares", "$6.13 per share" (ADR-057)."""
    if claim.display is None:
        return False
    named = _HINTS[result.unit] - {None}
    shown = [n for n in parse_numbers(claim.display) if n.kind == "value"]
    return bool(shown) and all(n.unit_hint in named for n in shown)


def _unit_problem(claim: Claim, result: NumericResult, ctx: VerifyContext) -> str | None:
    if claim.unit is None:
        metric = ctx.catalog.get(result.metric)
        if metric is not None and metric.unit == "ratio":
            return None
        if _display_names_the_unit(claim, result):
            return None
        return "the claim has no unit"
    return None if claim.unit == result.unit else "the claim's unit is not the figure's unit"


# --- wording: years and quarters -----------------------------------------------------------------

_WRITTEN_AS_FISCAL = re.compile(r"(?i)(?:\bFY|\bfiscal(?:\s+years?)?)\s*['’-]?\s*$")
_QUARTER_TOKEN = re.compile(r"(?<![A-Za-z0-9-])(?:Q([1-4])|([1-4])Q)(?![A-Za-z])")
_ORDINALS = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3}
_ORDINALS |= {"fourth": 4, "4th": 4}
_ORDINAL = "|".join(_ORDINALS)
_QUARTER_WORDS = re.compile(
    rf"(?i)\b(?P<list>(?:(?:{_ORDINAL})(?:\s*,\s*|\s*,?\s*and\s+|\s+(?:through|to)\s+))*"
    rf"(?:{_ORDINAL}))[\s-]+(?:fiscal[\s-]+)?quarters?\b"
)


def _year_problems(
    text: str, match: _Match, facts: Sequence[FactRow], ctx: VerifyContext
) -> list[str]:
    # "fiscal YYYY" is a cited fact's key or the company's own label for it (ADR-087)
    fiscal = {f.fiscal_year for f in facts} | {own_label(f.cik, f.fiscal_year) for f in facts}
    other = fiscal | {match.result.fiscal_year} | {f.period_end.year for f in facts}
    if match.result.operation == "growth":
        base_year = _base_period(match.result, ctx)[0]
        other |= {base_year, own_label(match.result.cik, base_year)}
    problems = []
    for n in parse_numbers(text):
        if n.kind != "year":
            continue
        allowed = fiscal if _WRITTEN_AS_FISCAL.search(text, 0, n.start) else other
        if int(n.value) not in allowed:
            problems.append(f"the text names the wrong year ({int(n.value)})")
    return problems


def _quarters_named(text: str) -> set[int]:
    named = {int(m[1] or m[2]) for m in _QUARTER_TOKEN.finditer(text)}
    for m in _QUARTER_WORDS.finditer(text):
        named |= {_ORDINALS[w.lower()] for w in re.findall(rf"(?i){_ORDINAL}", m["list"])}
    return named


def _quarter_problem(text: str, result: NumericResult) -> str | None:
    period = result.fiscal_period
    allowed = {int(period[1])} if period.startswith("Q") else set()
    return "the text names the wrong quarter" if _quarters_named(text) - allowed else None


# --- wording: companies --------------------------------------------------------------------------

# Tickers that read as an ordinary word or a filing abbreviation name nobody (decision A).
# One-letter tickers are excluded by length. A company written by its NAME is still found.
_WORD_TICKERS = frozenset(
    "ALL AMP ARE BALL BE BEN CAT CF COIN COO COP COR COST CPT DASH DD DE DECK DOC DOW ECHO ED "
    "EL FAST FIX FLEX FOX GEN HUM IP IR IT KEY LITE LOW MA MAR MAS MET META MS MTD NI NOW ON "
    "PEG PEP PM REG RF SO SW TECH WELL WAT".split()
)
_EXCHANGES = tuple(
    re.compile(pattern)
    for pattern in (
        r"\b(?:NASDAQ|Nasdaq)(?:\s+(?:Global|Select|Capital|Stock|Market|Exchange|National)\b)+",
        r"\b(?:NASDAQ|Nasdaq|NYSE|CBOE|Cboe)\s*:",
        r"\b(?:listed|traded|trades|lists)\s+on\s+(?:the\s+)?"
        r"(?:NASDAQ|Nasdaq|NYSE|New\s+York\s+Stock\s+Exchange|CBOE|Cboe)\b(?!,?\s+Inc)",
        r"\bDow\s+Jones\b",
    )
)
_WORD = re.compile(r"[A-Za-z0-9&](?:[A-Za-z0-9&.'’-]*[A-Za-z0-9&.'’])?")
_SUFFIX_AFTER_COMMA = re.compile(r"(?:Inc|Corp|Co|LLC|Ltd|L\.P|plc|PLC|N\.V)\b")
_MAX_NAME_WORDS = 7


@dataclass(frozen=True)
class _Mention:
    start: int
    end: int
    ciks: frozenset[int]


def _capitalized(word: str) -> bool:
    """A word that may be part of a proper name: it has a capital or starts with a digit."""
    if not normalize_name(word) or word.lower() == "of":
        return True
    return word[0].isdigit() or any(c.isupper() for c in word)


def _mentions(text: str, companies: Mapping[int, CompanyName]) -> list[_Mention]:
    """The companies ``text`` names, left to right: the longest name or alias at each word,
    otherwise an ALL-CAPS ticker."""
    by_name: dict[str, set[int]] = {}
    by_ticker: dict[str, set[int]] = {}
    for cik, company in companies.items():
        for name in [company.name, *company.aliases]:
            if key := normalize_name(name):
                by_name.setdefault(key, set()).add(cik)
        for ticker in [company.ticker, *company.tickers]:
            if ticker:
                by_ticker.setdefault(normalize_ticker(ticker), set()).add(cik)
    for exchange in _EXCHANGES:
        text = exchange.sub(lambda m: " " * len(m.group()), text)
    words = list(_WORD.finditer(text))

    def joined(a: re.Match[str], b: re.Match[str]) -> bool:
        gap = text[a.end() : b.start()]
        return gap.isspace() or (
            re.fullmatch(r",\s*", gap) is not None
            and _SUFFIX_AFTER_COMMA.match(b.group()) is not None
        )

    found: list[_Mention] = []
    i = 0
    while i < len(words):
        length = 1
        while (
            length < _MAX_NAME_WORDS
            and i + length < len(words)
            and joined(words[i + length - 1], words[i + length])
        ):
            length += 1
        named = False
        for n in range(length, 0, -1):
            span = words[i : i + n]
            first = span[0].group()
            if not normalize_name(first) or first.lower() == "of":
                break
            if not all(_capitalized(w.group()) for w in span):
                continue
            name = text[span[0].start() : span[-1].end()]
            ciks = {c for v in name_variants(name) for c in by_name.get(v, ())}
            if ciks:
                found.append(_Mention(span[0].start(), span[-1].end(), frozenset(ciks)))
                i += n
                named = True
                break
        if named:
            continue
        word = re.sub(r"['’]s$", "", words[i].group()).strip(".'’")
        if (
            len(word) > 1
            and word == word.upper()
            and any(c.isalpha() for c in word)
            and word not in _WORD_TICKERS
            and normalize_ticker(word) in by_ticker
        ):
            ciks = by_ticker[normalize_ticker(word)]
            found.append(_Mention(words[i].start(), words[i].end(), frozenset(ciks)))
        i += 1
    return found


# --- wording: comparisons ------------------------------------------------------------------------

_RELATION = re.compile(r"(?i)\b(?P<word>higher|lower|more|less)\b")
_RELATIONAL = re.compile(
    r"(?i)\b(?:higher|lower|more|less|greater|smaller|fewer|exceed(?:s|ed|ing)?|"
    r"trail(?:s|ed|ing)?|above|below|than)\b"
)
_THAN = re.compile(r"(?i)\bthan\b")
_AMOUNT_NEXT = re.compile(r"(?i)\s*(?:[$€£¥(]|-?\d|(?:about|approximately|nearly)\b)")
_BEFORE_COMPARATOR = re.compile(r"(?i)\s*(?:(?:that|those)\s+of\s+)?(?:the\s+)?")


def _comparison_problem(text: str, mentions: Sequence[_Mention], match: _Match) -> str | None:
    result = match.result
    if result.compare_cik is None:
        return None
    pair = {result.cik, result.compare_cik}
    for relation in _RELATION.finditer(text):
        than = _THAN.search(text, relation.end())
        if than is None or _AMOUNT_NEXT.match(text, than.end()):
            continue  # nothing compared, or "more than $5 billion"
        if not mentions or mentions[0].start >= relation.start():
            continue  # no subject
        after = _BEFORE_COMPARATOR.match(text, than.end())
        start = after.end() if after else than.end()
        comparator = next((m for m in mentions if m.start == start), None)
        if comparator is None:
            continue
        subject, other = mentions[0].ciks & pair, comparator.ciks & pair
        if len(subject) != 1 or len(other) != 1 or subject == other:
            continue
        difference = result.value if result.cik in subject else -result.value
        up = relation["word"].lower() in ("higher", "more")
        if not (difference > 0 if up else difference < 0):
            return "the text states the comparison the wrong way round"
    return None


# --- the numbers in the text ---------------------------------------------------------------------


@dataclass(frozen=True)
class _Target:
    value: Decimal
    hints: _Hints
    ratio: bool = False
    compared: bool = False  # a company difference written with comparison wording


def _states(number: ParsedNumber, written: Wording, target: _Target) -> bool:
    """Whether a number of the claim's text states ``target``, at its own precision."""
    if number.unit_hint not in target.hints:
        return False
    if target.ratio and number.unit_hint is None and number.precision >= Decimal("0.5"):
        return False
    magnitude = abs(number.value)
    signed = replace(number, value=-magnitude if written.negative else magnitude)
    if numbers.matches(signed, target.value):
        return True
    unsigned_negative = (
        target.value < 0
        and not written.negative
        and (written.direction == "down" or target.compared)
    )
    return unsigned_negative and numbers.matches(signed, -target.value)


def _targets(
    match: _Match, v: Decimal, facts: Sequence[FactRow], evidence: Evidence, ctx: VerifyContext,
    text: str,
) -> tuple[_Target, list[_Target]]:  # fmt: skip
    """``(v*, every supported figure)`` (decision F)."""
    result = match.result
    unit = result.unit
    compared = (
        match.restated is None
        and result.operation == "difference"
        and _RELATIONAL.search(text) is not None
    )
    main = _Target(v, _HINTS[unit], ratio=unit == "ratio", compared=compared)
    supported = [main]
    for fact in facts:
        units = _tag_units(result.metric, fact.tag, ctx)
        hints = frozenset[UnitHint | None]().union(*(_HINTS[u] for u in units))
        supported.append(_Target(fact.value, hints))
    if unit != "ratio":  # on a ratio, a restated value is an input the composer never sees
        for note in result.notes:
            live = evidence.facts.get(note.latest_fact_id or 0)
            if note.latest_value is not None and live and live.value == note.latest_value:
                supported.append(_Target(note.latest_value, _HINTS[unit]))
    return main, supported


_UP_WORDS = re.compile(
    r"(?i)\b(?:increas\w*|grew|grow\w*|rose|ris(?:e|es|ing)|climb\w*|jump\w*|gain\w*|up|"
    r"higher|expand\w*|surg\w*)\b"
)
_DOWN_WORDS = re.compile(
    r"(?i)\b(?:decreas\w*|fell|fall(?:s|ing)?|declin\w*|drop\w*|down|lower|shr[ua]nk|shrink\w*|"
    r"contract\w*|reduc\w*|slump\w*)\b"
)


def _bare_direction_problem(text: str, figure: Decimal) -> str | None:
    """A text with no number still says up or down: that must not contradict the figure's sign
    (a growth rate shown in the display). Mixed wording is not judged."""
    up, down = _UP_WORDS.search(text), _DOWN_WORDS.search(text)
    if up and not down and figure < 0:
        return "a direction word contradicts the sign of the figure"
    if down and not up and figure > 0:
        return "a direction word contradicts the sign of the figure"
    return None


def _text_check(
    text: str, main: _Target, supported: Sequence[_Target], match: _Match, *, display_states: bool
) -> tuple[list[str], str | None]:
    """``(number problems, direction problem)``. ``display_states``: the claim's display, already
    checked against the recomputed figure, carries it, so a text that writes no number at all has
    nothing wrong (``render`` then shows the display; ADR-057)."""
    found = parse_numbers(text)
    values = [(n, wording(text, found, i)) for i, n in enumerate(found) if n.kind == "value"]
    problems = []
    if not any(_states(n, w, main) for n, w in values) and not (display_states and not values):
        problems.append("no number in the text states the figure")
    unsupported = [n.raw for n, w in values if not any(_states(n, w, t) for t in supported)]
    if unsupported:
        problems.append(f"nothing supports: {', '.join(unsupported)}")

    direction = None
    operation = match.result.operation
    if (
        not values
        and display_states
        and match.restated is None
        and operation in ("growth", "difference")
    ):  # no number to bind a direction word to: the words in the text meet the sign of the figure
        direction = _bare_direction_problem(text, main.value)
    if match.restated is None and operation in ("growth", "difference"):
        for n, w in values:
            if w.direction is None or n.unit_hint not in main.hints:
                continue
            if operation == "difference" and w.word in ("higher", "lower"):
                continue  # a comparison: see _comparison_problem
            if abs(abs(n.value) - abs(main.value)) > n.precision:
                continue  # this word describes another figure
            contradicts = main.value < 0 if w.direction == "up" else main.value > 0
            if contradicts:
                direction = "a direction word contradicts the sign of the figure"
    return problems, direction


# --- calc claims (ADR-057) -----------------------------------------------------------------------

_CALC_UNITS = frozenset({"USD", "ratio", "shares", "USD/shares"})


def _check_calc(
    claim: Claim, provenance: CalcProvenance, evidence: Evidence, ctx: VerifyContext,
    cfg: VerifyConfig,
) -> CheckOutcome:  # fmt: skip
    """Check 1 for a calc claim: re-run the calculator over the **live** facts and the passages the
    composer was shown (each input, its declared scale, ``**``), then compare with the stated value
    and display. No compiled result exists for a calc, so ``metadata_match`` holds the inputs to
    the allowed companies; ``number_in_text`` holds the text to the recomputed figure."""

    def failed(reason: str) -> CheckOutcome:
        return CheckOutcome(checks=Checks(provenance_exec="fail"), reason=reason)

    if claim.unit not in _CALC_UNITS:
        return failed("a calc claim needs a unit of USD, ratio, shares or USD/shares")
    fact_ids = [i.fact_id for i in provenance.inputs if i.fact_id is not None]
    for fact_id in fact_ids:
        fact = evidence.facts.get(fact_id)
        if fact is None:
            return failed("a cited fact is not on record")
        if problem := _derivation_problem(fact, evidence.facts):
            return failed(problem)
    values = {i: evidence.facts[i].value for i in fact_ids}
    passages = {cid: chunk.text for cid, chunk in evidence.chunks.items()}
    try:
        v = evaluate_calc(provenance, values, passages)
    except CalcError as err:
        return failed(f"the calculation cannot be re-run: {err}")
    value_problem = _value_problem(claim, v, cfg)

    metadata: list[str] = []
    if ctx.allowed_ciks:
        owners: list[int | None] = [evidence.facts[i].cik for i in fact_ids]
        owners += [
            c.cik
            for i in provenance.inputs
            if i.chunk_id and (c := evidence.chunks.get(i.chunk_id))
        ]
        if any(cik not in ctx.allowed_ciks for cik in owners):
            metadata.append("a calculation input belongs to another company")

    owners_all = set(owners) if ctx.allowed_ciks else {evidence.facts[i].cik for i in fact_ids}
    found = parse_numbers(claim.text)
    target = _Target(v, _HINTS[claim.unit], ratio=claim.unit == "ratio")
    written = [(n, wording(claim.text, found, k)) for k, n in enumerate(found) if n.kind == "value"]
    stated = any(_states(n, w, target) for n, w in written) or (
        claim.display is not None and value_problem is None and not written
    )
    # Every other number the text writes must be the result or one of the calc's own inputs
    # (an invented figure beside a correct one is the same lie as a wrong one).
    inputs_seen = [target]
    for item in provenance.inputs:
        inputs_seen.append(
            _Target(input_value(item, values_by_fact(evidence, fact_ids), passages), _ANY)
        )
    unsupported = [n.raw for n, w in written if not any(_states(n, w, t) for t in inputs_seen)]
    number_problems = [] if stated else ["no number in the text states the figure"]
    if unsupported:
        number_problems.append(f"nothing supports: {', '.join(unsupported)}")

    allowed_years = _calc_years(provenance, evidence, ctx, passages)
    wrong_years = [
        int(n.value) for n in found if n.kind == "year" and int(n.value) not in allowed_years
    ]
    metadata += [f"the text names the wrong year ({y})" for y in wrong_years]
    named = {c.ciks for c in _mentions(claim.text, ctx.companies)}
    if any(not m & (owners_all | set(ctx.allowed_ciks)) for m in named):
        metadata.append("the text names another company")
    expected = _expected_unit(provenance, evidence)
    if expected is not None and claim.unit != expected:
        metadata.append(f"the claim's unit is not what its inputs give ({expected})")

    checks = Checks(
        provenance_exec="fail" if value_problem else "pass",
        metadata_match="fail" if metadata else "pass",
        number_in_text="fail" if number_problems else "pass",
    )
    reasons = [*([value_problem] if value_problem else []), *metadata, *number_problems]
    return CheckOutcome(checks=checks, reason="; ".join(dict.fromkeys(reasons)))


_ANY: _Hints = frozenset({None, "currency", "per_share", "shares", "percent", "bps", "multiple"})


def values_by_fact(evidence: Evidence, fact_ids: Sequence[int]) -> dict[int, Decimal]:
    return {i: evidence.facts[i].value for i in fact_ids}


def _calc_years(
    provenance: CalcProvenance, evidence: Evidence, ctx: VerifyContext, passages: Mapping[str, str]
) -> set[int]:
    """Years a calc's text may name: its fact inputs' fiscal years and period ends, the years of the
    passages it quotes and of the question's periods (and the year before each)."""
    years: set[int] = label_years(
        [c.cik for c in ctx.plan.companies if c.cik is not None],
        {p.fiscal_year for p in ctx.plan.periods},
    )
    for item in provenance.inputs:
        if item.fact_id is not None and item.fact_id in evidence.facts:
            fact = evidence.facts[item.fact_id]
            years |= {fact.fiscal_year, own_label(fact.cik, fact.fiscal_year), fact.period_end.year}
        elif item.chunk_id in evidence.chunks:
            chunk = evidence.chunks[item.chunk_id]
            if chunk.fiscal_year is not None:
                years.add(chunk.fiscal_year)
            years |= {
                int(n.value) for n in parse_numbers(passages[item.chunk_id]) if n.kind == "year"
            }
    return years | {y - 1 for y in years}


_Dim = dict[str, int]
_UOM_DIM: dict[str, _Dim] = {
    "USD": {"USD": 1},
    "shares": {"shares": 1},
    "USD/shares": {"USD": 1, "shares": -1},
}
_UNIT_OF_DIM: dict[tuple[tuple[str, int], ...], str] = {
    (): "ratio",
    (("USD", 1),): "USD",
    (("shares", 1),): "shares",
    (("USD", 1), ("shares", -1)): "USD/shares",
}


def _expected_unit(provenance: CalcProvenance, evidence: Evidence) -> str | None:
    """The unit the inputs' own units give the expression ("USD over USD is a ratio"), or None when
    an input's unit is unknown (a number read from a passage) or the expression mixes units."""
    dims: dict[str, _Dim | None] = {}
    for item in provenance.inputs:
        if item.fact_id is not None:
            fact = evidence.facts.get(item.fact_id)
            dims[item.ref] = _UOM_DIM.get(fact.uom) if fact else None
        else:
            dims[item.ref] = {} if item.scale == "percent" else None

    def walk(node: ast.expr) -> _Dim | None:
        if isinstance(node, ast.Name):
            return dims.get(node.id)
        if isinstance(node, ast.Constant):
            return {}
        if isinstance(node, ast.UnaryOp):
            return walk(node.operand)
        if not isinstance(node, ast.BinOp):
            return None
        a, b = walk(node.left), walk(node.right)
        if a is None or b is None:
            return None
        if isinstance(node.op, ast.Add | ast.Sub):
            return a if a == b else (a if not b else b if not a else None)
        if isinstance(node.op, ast.Mult | ast.Div):
            sign = 1 if isinstance(node.op, ast.Mult) else -1
            out = dict(a)
            for k, e in b.items():
                out[k] = out.get(k, 0) + sign * e
            return {k: e for k, e in out.items() if e}
        if isinstance(node.op, ast.Pow):
            if not a:
                return {}
            exp = node.right
            if isinstance(exp, ast.Constant) and isinstance(exp.value, int):
                return {k: e * exp.value for k, e in a.items()}
        return None

    dim = walk(ast.parse(provenance.expr.strip(), mode="eval").body)
    return None if dim is None else _UNIT_OF_DIM.get(tuple(sorted(dim.items())))


def check_numeric(
    claim: Claim, evidence: Evidence, ctx: VerifyContext, cfg: VerifyConfig
) -> CheckOutcome:
    """Check one numeric claim against the facts, the compiled results and its own wording."""

    def failed_provenance(reason: str) -> CheckOutcome:
        return CheckOutcome(checks=Checks(provenance_exec="fail"), reason=reason)

    provenance = claim.provenance
    if isinstance(provenance, CalcProvenance):
        return _check_calc(claim, provenance, evidence, ctx, cfg)
    if not isinstance(provenance, ExprProvenance):
        return failed_provenance("a numeric claim must cite facts")
    match = _compiled(provenance, ctx.results)
    if match is None:
        return failed_provenance("the expression is not one the compiler built")
    v, why = _re_execute(provenance, evidence)
    if v is None:
        return failed_provenance(why or "the figure cannot be recomputed")
    facts = [evidence.facts[i] for i in dict.fromkeys(provenance.fact_ids)]
    value_problem = _value_problem(claim, v, cfg)

    main, supported = _targets(match, v, facts, evidence, ctx, claim.text)
    number_problems, direction_problem = _text_check(
        claim.text, main, supported, match,
        display_states=claim.display is not None and value_problem is None,
    )  # fmt: skip

    metadata = _fact_problems(match, facts, ctx)
    mentions = _mentions(claim.text, ctx.companies)
    named_allowed = _result_companies(match)
    if match.restated is not None:  # decision K: the raw figure of one company
        named_allowed = {f.cik for f in facts}
    if any(not m.ciks & named_allowed for m in mentions):
        metadata.append("the text names another company")
    comparison = None
    if match.restated is None:
        comparison = _comparison_problem(claim.text, mentions, match)
    metadata += _year_problems(claim.text, match, facts, ctx)
    metadata += [
        problem
        for problem in (
            _unit_problem(claim, match.result, ctx),
            _quarter_problem(claim.text, match.result),
            comparison,
            direction_problem,
        )
        if problem
    ]

    checks = Checks(
        provenance_exec="fail" if value_problem else "pass",
        metadata_match="fail" if metadata else "pass",
        number_in_text="fail" if number_problems else "pass",
    )
    reasons = [*([value_problem] if value_problem else []), *metadata, *number_problems]
    return CheckOutcome(checks=checks, reason="; ".join(dict.fromkeys(reasons)))
