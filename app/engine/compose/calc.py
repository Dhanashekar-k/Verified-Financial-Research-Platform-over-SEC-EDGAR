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


def _inline_scale(quote: str, number: str) -> str | None:
    """The scale a number carries itself: "1.5 billion", "$12 million" (a word right after it) or
    "12.5%" / "12.5 percent"."""
    for m in re.finditer(re.escape(number), quote):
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
    pattern = r"(?<![\d.,])" + re.escape(number) + r"(?![\d]|[,.]\d)"
    return re.search(pattern, quote) is not None


def check_scale(chunk: str, quote: str, number: str, scale: str) -> None:
    """Raises ``CalcError`` unless ``scale`` is what the passage declares for ``number``."""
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
    if scale == "units":
        if scales and not exempts:
            raise CalcError(f"the passage declares {sorted(scales)[0]}; {number!r} is not in units")
        return
    if scale not in scales:
        shown = sorted(scales)[0] if scales else "no scale"
        raise CalcError(f"the passage declares {shown}, not {scale}")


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


def _walk(node: ast.expr, env: Mapping[str, Decimal]) -> Decimal:
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Constant):
        return Decimal(str(node.value))
    if isinstance(node, ast.UnaryOp):
        return -_walk(node.operand, env)
    assert isinstance(node, ast.BinOp)
    a, b = _walk(node.left, env), _walk(node.right, env)
    if isinstance(node.op, ast.Add):
        return a + b
    if isinstance(node.op, ast.Sub):
        return a - b
    if isinstance(node.op, ast.Mult):
        return a * b
    if isinstance(node.op, ast.Div):
        return a / b
    assert isinstance(node.op, ast.Pow)
    if abs(b) > MAX_EXPONENT:
        raise ArithmeticError("exponent out of range")
    if a < 0 and b != b.to_integral_value():
        raise ArithmeticError("a root of a negative number")
    return a**b


def evaluate_arithmetic(expr: str, env: Mapping[str, Decimal]) -> Decimal:
    """``expr`` in ``Decimal`` over named values; the grammar was checked by the model that holds
    it. Raises ``ArithmeticError`` (division by zero, a bad power) on a value that has no result."""
    tree = ast.parse(expr.strip(), mode="eval")
    with localcontext(Context(prec=PRECISION)):
        return _walk(tree.body, env)


def evaluate_calc(
    prov: CalcProvenance, fact_values: Mapping[int, Decimal], passages: Mapping[str, str]
) -> Decimal:
    env = {i.ref: input_value(i, fact_values, passages) for i in prov.inputs}
    try:
        result = evaluate_arithmetic(prov.expr, env)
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


def _calc_claim(
    claim: Claim, fact_values: Mapping[int, Decimal], passages: Mapping[str, str]
) -> Decimal:
    prov = claim.provenance
    assert isinstance(prov, CalcProvenance)
    if claim.unit not in _UNITS:
        raise CalcError(f"{claim.id}: unit must be one of {', '.join(_UNITS)}")
    return evaluate_calc(prov, fact_values, passages)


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
            value = _calc_claim(claim, fact_values, passages)
            display = format_value(value, claim.unit or "")
        except CalcError as err:
            problems.append(str(err))
            markdown = markdown.replace(_PLACEHOLDER % claim.id, NOT_COMPUTED)
            continue
        fresh: dict[str, Any] = {
            "value": value,
            "display": display,
            "text": claim.text.replace(_PLACEHOLDER % claim.id, display),
        }
        markdown = markdown.replace(_PLACEHOLDER % claim.id, display)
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
    "declared_scales",
    "evaluate_arithmetic",
    "evaluate_calc",
    "provided_fact_values",
    "resolve_calcs",
]
