"""The calculator: evaluate a ``calc`` claim from named inputs, in code (ADR-052).

The writer never states a computed number. It names the inputs (a reported fact, or a number it
read in a passage together with the scale the passage declares) and an arithmetic expression over
them, and writes ``{c1}`` where the result belongs. This module finds each input's value, applies
the declared scale, evaluates the expression with ``Decimal`` and formats the result. A calc that
cannot be checked is dropped, with a caveat, and never guessed.

Scale is the hazard. "1,577" in a table headed "(in millions)" is 1.577 billion, and a model that
reads it as 1,577 is off by 1,000,000. So a quoted input is accepted only when:
- its ``quote`` is in the cited passage and its ``number`` is in the quote;
- the scale it names is one the passage declares ("in millions", "$ in thousands", ...), or the
  number carries the scale itself ("1.5 billion", "12.5%"); a passage that declares two different
  scales is ambiguous and is refused unless the number carries its own.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Collection, Mapping
from decimal import Context, Decimal, InvalidOperation, localcontext
from typing import Any

from app.engine.answer import (
    MAX_EXPONENT,
    Answer,
    CalcInput,
    CalcProvenance,
    CalcScale,
    Claim,
    Refusal,
)
from app.engine.compose.format import format_value
from app.engine.compose.place import put
from app.engine.plan.catalog import DEFAULT_DISPLAY

SCALE_FACTORS: dict[str, Decimal] = {
    "units": Decimal(1),
    "thousands": Decimal(10) ** 3,
    "millions": Decimal(10) ** 6,
    "billions": Decimal(10) ** 9,
    "percent": Decimal("0.01"),
}
_WORD_SCALE = {"thousand": "thousands", "million": "millions", "billion": "billions"}
_UNITS = ("USD", "ratio", "shares", "USD/shares")
NOT_COMPUTED = "(not computed)"
PRECISION = 28


class CalcError(ValueError):
    """The calc cannot be checked or evaluated; the claim is dropped."""


def _squash(text: str) -> str:
    return " ".join(text.split())


# --- declared scale -------------------------------------------------------------------------------

# "(in millions)", "$ in thousands", "Dollars in millions", "(USD millions)", "($ millions)".
_DECLARATION = re.compile(
    r"(?:\bin|\$|\busd|\bdollars|\bamounts in)\s*(?:in\s+)?(?:\$\s*)?"
    r"(thousand|million|billion)s?\b",
    re.IGNORECASE,
)
_EXCEPT = re.compile(r"^[^.\n]{0,12}\bexcept\b", re.IGNORECASE)


def declared_scales(text: str) -> tuple[set[str], bool]:
    """``(scales, exempts)``: the scales ("thousands", "millions", "billions") a passage declares,
    and whether a declaration carries an "except ..." clause ("in millions, except per share
    data"), which leaves some cells in plain units."""
    found: set[str] = set()
    exempts = False
    for m in _DECLARATION.finditer(text):
        found.add(_WORD_SCALE[m.group(1).lower()])
        exempts = exempts or bool(_EXCEPT.match(text[m.end() :]))
    return found, exempts


def _whole(number: str) -> re.Pattern[str]:
    """``number`` as a whole printed number: not inside a longer one ("5" in "15" or "12.5"), and
    not with its sign cut off ("412" in "(412)" or "-412": the sign is part of the number)."""
    return re.compile(r"(?<![\d.,(\-\u2212])" + re.escape(number) + r"(?![\d]|[,.]\d)")


def _inline_scale(quote: str, number: str) -> str | None:
    """The scale a number carries itself: "1.5 billion", "$12 million" (a word right after it) or
    "12.5%" / "12.5 percent"."""
    for m in _whole(number).finditer(quote):
        after = quote[m.end() :].lstrip()
        word = re.match(r"(thousand|million|billion)s?\b", after, re.IGNORECASE)
        if word:
            return _WORD_SCALE[word.group(1).lower()]
        if after.startswith("%") or re.match(r"percent\b", after, re.IGNORECASE):
            return "percent"
    return None


def _parse_number(number: str) -> Decimal:
    """``1,577`` -> 1577; ``(412)`` and ``-412`` -> -412; a currency sign is ignored."""
    raw = number.strip().replace("−", "-").replace("$", "").replace(",", "").strip()
    negative = raw.startswith("(") and raw.endswith(")")
    raw = raw.strip("()").strip().lstrip("+")
    if raw.endswith("%"):
        raw = raw[:-1]
    try:
        value = Decimal(raw)
    except InvalidOperation as err:
        raise CalcError(f"{number!r} is not a number") from err
    if not value.is_finite():
        raise CalcError(f"{number!r} is not a finite number")
    return -value if negative else value


def _present(quote: str, number: str) -> bool:
    """``number`` appears in ``quote`` as a whole number (not inside a longer one)."""
    return _whole(number).search(quote) is not None


# Words that say a cell is a per-share amount, a count of shares or a ratio: plain units, even in a
# table whose header says "in millions, except per share data".
_PLAIN_UNITS = re.compile(r"per[\s-]share|\beps\b|earnings per|\bshares\b|\bratio\b", re.IGNORECASE)


NEAR = 40  # characters either side of the number: the same cell or row, not the whole quote


def _plain_near(quote: str, number: str) -> bool:
    """Per-share, share-count or ratio wording close to ``number`` (not merely in the quote: a
    row "Net sales 383,285 ... weighted-average shares 15,744" is two numbers in two units)."""
    return any(
        _PLAIN_UNITS.search(quote[max(0, m.start() - NEAR) : m.end() + NEAR])
        for m in _whole(number).finditer(quote)
    )


def check_scale(chunk: str, quote: str, number: str, scale: str) -> None:
    """Raises ``CalcError`` unless ``scale`` is what the passage declares for ``number``.

    A number that carries its own scale ("$1.5 billion", "12.5%") must be given that scale. Else
    the passage must declare it ("in millions"). "Units" is accepted only with evidence that the
    cell is in plain units: the passage declares nothing and the quote says per share, shares, EPS
    or a ratio (or it is a dollar figure in running prose, not a table cell); or the declaration
    has an "except per share" clause and the quote says per share. A bare number in a passage that
    declares nothing might be in thousands or millions (the header is often in another chunk), so
    it is refused."""
    inline = _inline_scale(quote, number)
    if inline is not None:
        if scale != inline:
            raise CalcError(f"{number!r} is written with its own scale ({inline}), not {scale}")
        return
    if scale == "percent":
        raise CalcError(f"{number!r} is not followed by % or 'percent' in the quote")
    scales, exempts = declared_scales(chunk)
    if len(scales) > 1:
        raise CalcError(f"the passage declares more than one scale ({sorted(scales)})")
    plain = _plain_near(quote, number)
    if scale == "units":
        if not scales:
            dollars = re.search(r"\$\s?" + _whole(number).pattern, quote) and "|" not in chunk
            if plain or dollars:
                return
            raise CalcError(
                f"the passage declares no scale, so {number!r} could be in thousands or millions"
            )
        if exempts and plain:
            return
        raise CalcError(f"the passage declares {sorted(scales)[0]}; {number!r} is not in units")
    if scale not in scales:
        shown = sorted(scales)[0] if scales else "no scale"
        raise CalcError(f"the passage declares {shown}, not {scale}")
    if exempts and plain:
        raise CalcError(f"{number!r} is a per-share amount, which the declared scale excepts")


# --- evaluation -----------------------------------------------------------------------------------


def input_value(
    item: CalcInput, fact_values: Mapping[int, Decimal], passages: Mapping[str, str]
) -> Decimal:
    """One input in base units."""
    if item.fact_id is not None:
        if item.fact_id not in fact_values:
            raise CalcError(f"{item.ref}: fact {item.fact_id} is not one of the facts provided")
        return fact_values[item.fact_id]
    assert item.chunk_id is not None and item.quote is not None and item.number is not None
    chunk = passages.get(item.chunk_id)
    if chunk is None:
        raise CalcError(f"{item.ref}: chunk {item.chunk_id} is not one of the passages provided")
    quote = _squash(item.quote)
    if not quote or quote not in _squash(chunk):
        raise CalcError(f"{item.ref}: the quote is not in chunk {item.chunk_id}")
    number = item.number.strip()
    if not _present(quote, number):
        raise CalcError(f"{item.ref}: {number!r} is not in the quote")
    check_scale(_squash(chunk), quote, number, item.scale)
    return _parse_number(number) * SCALE_FACTORS[item.scale]


def _walk(
    node: ast.expr, env: Mapping[str, Decimal], source: str, positive_divisors: bool
) -> Decimal:
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Constant):  # the printed digits, not a float's rounding of them
        return Decimal(ast.get_source_segment(source, node) or str(node.value))
    if isinstance(node, ast.UnaryOp):
        return -_walk(node.operand, env, source, positive_divisors)
    assert isinstance(node, ast.BinOp)
    a = _walk(node.left, env, source, positive_divisors)
    b = _walk(node.right, env, source, positive_divisors)
    if isinstance(node.op, ast.Add):
        return a + b
    if isinstance(node.op, ast.Sub):
        return a - b
    if isinstance(node.op, ast.Mult):
        return a * b
    if isinstance(node.op, ast.Div):
        if positive_divisors and b <= 0:  # the compiler's rule: no ratio over a non-positive base
            raise ArithmeticError("a divisor that is zero or negative")
        return a / b
    assert isinstance(node.op, ast.Pow)
    if abs(b) > MAX_EXPONENT:
        raise ArithmeticError("exponent out of range")
    if a < 0 and b != b.to_integral_value():
        raise ArithmeticError("a root of a negative number")
    return a**b


def evaluate_arithmetic(
    expr: str, env: Mapping[str, Decimal], *, positive_divisors: bool = False
) -> Decimal:
    """``expr`` in ``Decimal`` over named values; the grammar was checked by the model that holds
    it. Raises ``ArithmeticError`` (division by zero, a bad power) on a value that has no result;
    with ``positive_divisors`` also on a division by a negative number (a calc, as the compiler's
    ratios and growth rates do)."""
    source = expr.strip()
    tree = ast.parse(source, mode="eval")
    with localcontext(Context(prec=PRECISION)):
        return _walk(tree.body, env, source, positive_divisors)


# --- unit scale (ADR-076) -----------------------------------------------------------------------

# The unit fixes the scale of a calc's value: a ``ratio`` is a fraction (0.028) and a USD or share
# amount is in base units. Code writes the result for a reader (``format_value`` multiplies a
# fraction by 100 for a percentage and picks "million" or "billion" for an amount). A writer's
# expression that already carries that conversion, ``(x1/x2)*100`` or ``x1/1000000``, is scaled
# twice: dev fb-02608 read 2.8% as 281.4%, fb-04784 0.2 points as 18.4%, fb-04417 $5.2 billion
# as "$5,174".
_RESCALE: dict[str, frozenset[Decimal]] = {
    "percent": frozenset({Decimal(100)}),
    "usd": frozenset(Decimal(10) ** k for k in (3, 6, 9, 12)),
    "shares": frozenset(Decimal(10) ** k for k in (3, 6, 9, 12)),
}


def strip_rescale(expr: str, shown_as: str) -> str:
    """``expr`` without a top-level factor that only converts the scale ``shown_as`` already
    applies: ``* 100`` / ``100 *`` / ``/ 100`` for a percentage, a power of ten from a thousand to a
    trillion for an amount of dollars or shares. Only the outermost operation is looked at, and
    only a constant that is exactly such a power; an inner constant is the writer's own arithmetic
    and stays (it is not guessed at). Returns ``expr`` unchanged when there is nothing to strip."""
    factors = _RESCALE.get(shown_as)
    if factors is None:
        return expr
    source = expr.strip()
    while True:
        node = ast.parse(source, mode="eval").body
        if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult | ast.Div)):
            return source

        def factor(n: ast.expr) -> bool:
            return (
                isinstance(n, ast.Constant)
                and isinstance(n.value, int | float)
                and Decimal(str(n.value)) in factors
            )

        keep: ast.expr | None = None
        if factor(node.right):
            keep = node.left
        elif isinstance(node.op, ast.Mult) and factor(node.left):
            keep = node.right
        if keep is None:
            return source
        source = ast.get_source_segment(source, keep) or source


def shown_as_of(unit: str | None, display_unit: str | None) -> str:
    """The display unit a calc claim is written in: its own, else the default of its unit."""
    if display_unit is not None:
        return display_unit
    return DEFAULT_DISPLAY.get(unit or "", "")


def evaluate_calc(
    prov: CalcProvenance, fact_values: Mapping[int, Decimal], passages: Mapping[str, str]
) -> Decimal:
    env = {i.ref: input_value(i, fact_values, passages) for i in prov.inputs}
    try:
        result = evaluate_arithmetic(prov.expr, env, positive_divisors=True)
    except (ArithmeticError, InvalidOperation) as err:
        raise CalcError(f"the expression has no result ({err})") from err
    if not result.is_finite():
        raise CalcError("the expression has no finite result")
    return result


# --- resolving an Answer --------------------------------------------------------------------------

_PLACEHOLDER = "{%s}"
_MARKER = re.compile(r"\[(\d+)\]")


def _renumber(markdown: str, kept: list[int]) -> str:
    """Drop ``[n]`` markers of removed claims and renumber the rest (cited by position)."""
    new = {old: pos for pos, old in enumerate(kept, start=1)}
    return _MARKER.sub(lambda m: f"[{new[int(m[1])]}]" if int(m[1]) in new else "", markdown)


def calc_display(claim: Claim, value: Decimal) -> str:
    """The calc result written in the claim's unit and the writer's display unit (ADR-057)."""
    prov = claim.provenance
    assert isinstance(prov, CalcProvenance)
    try:
        return format_value(value, claim.unit or "", prov.display_unit)
    except ValueError as err:
        raise CalcError(f"{claim.id}: {err}") from err


def _calc_claim(
    claim: Claim, fact_values: Mapping[int, Decimal], passages: Mapping[str, str]
) -> tuple[Decimal, CalcProvenance]:
    """The value and the provenance it was computed from: the writer's, with a scale conversion
    the display unit already applies taken out of the expression (``strip_rescale``)."""
    prov = claim.provenance
    assert isinstance(prov, CalcProvenance)
    if claim.unit not in _UNITS:
        raise CalcError(f"{claim.id}: unit must be one of {', '.join(_UNITS)}")
    expr = strip_rescale(prov.expr, shown_as_of(claim.unit, prov.display_unit))
    if expr != prov.expr.strip():
        prov = prov.model_copy(update={"expr": expr})
    return evaluate_calc(prov, fact_values, passages), prov


def resolve_calcs(
    answer: Answer,
    fact_values: Mapping[int, Decimal],
    passages: Mapping[str, str],
    *,
    enabled: bool = True,
) -> tuple[Answer, list[str]]:
    """Fill every calc claim's ``value`` and ``display`` from code and put the display where the
    writer wrote ``{<claim id>}`` (claim text and ``answer_markdown``). A claim that cannot be
    computed is removed with its citation marker, and the answer gains a caveat. Whatever value or
    display the writer put on a calc claim is discarded. Returns ``(answer, problems)``;
    ``problems`` is empty when every calc was computed. With ``enabled`` False (the ablation) every
    calc claim is removed."""
    if not any(isinstance(c.provenance, CalcProvenance) for c in answer.claims):
        return answer, []
    problems: list[str] = []
    markdown = answer.answer_markdown
    claims: list[Claim] = []
    kept_positions: list[int] = []
    for position, claim in enumerate(answer.claims, start=1):
        if not isinstance(claim.provenance, CalcProvenance):
            claims.append(claim)
            kept_positions.append(position)
            continue
        try:
            if not enabled:
                raise CalcError(f"{claim.id}: calculator disabled")
            value, used = _calc_claim(claim, fact_values, passages)
            display = calc_display(claim, value)
        except CalcError as err:
            problems.append(str(err))
            markdown = markdown.replace(_PLACEHOLDER % claim.id, NOT_COMPUTED)
            continue
        fresh: dict[str, Any] = {
            "value": value,
            "provenance": used,
            "display": display,
            "text": put(claim.text, claim.id, display),
        }
        markdown = put(markdown, claim.id, display)
        claims.append(claim.model_copy(update=fresh))
        kept_positions.append(position)
    if problems:
        markdown = _renumber(markdown, kept_positions)
    caveats = list(answer.caveats)
    if problems:
        caveats.append("A calculation in the draft answer could not be checked and was removed.")
    refusal = answer.refusal
    if problems and not claims and refusal is None:
        refusal = Refusal(
            reason="The calculation needed for this answer could not be checked.",
            missing=["a checkable calculation"],
        )
    return answer.model_copy(
        update={
            "claims": claims,
            "answer_markdown": markdown,
            "caveats": caveats,
            "refusal": refusal,
        }
    ), problems


def provided_fact_values(results: Collection[Any]) -> dict[int, Decimal]:
    """Fact id -> value for every reported fact the writer was shown: a ``reported`` result is one
    fact, and a restated note shows the latest value of another (not for a ratio, as in
    ``composer.citable_fact_ids``)."""
    out: dict[int, Decimal] = {}
    for r in results:
        if r.kind == "reported" and len(r.fact_ids) == 1:
            out[r.fact_ids[0]] = r.value
        if r.unit != "ratio":
            for n in r.notes:
                if n.latest_fact_id is not None and n.latest_value is not None:
                    out[n.latest_fact_id] = n.latest_value
    return out


__all__ = [
    "SCALE_FACTORS",
    "CalcError",
    "CalcScale",
    "calc_display",
    "declared_scales",
    "evaluate_arithmetic",
    "evaluate_calc",
    "provided_fact_values",
    "resolve_calcs",
    "strip_rescale",
]
