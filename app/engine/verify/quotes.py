"""Deterministic check of a text claim (M06 3.3, ADR-049 D4). **Shekar-owned.**

There is no entailment stage (ADR-049, deterministic branch): a claim that passes here is kept.
So a real quote under a claim that adds a cause, widens a scope or draws an invalid inference
**passes**. That is the documented limit, not something to patch with heuristics.

``check_text`` is called for every claim of kind ``text``. It sets ``quote_substring``,
``metadata_match`` and ``number_in_text`` to ``pass`` or ``fail`` (``n/a`` when an earlier
failure makes one undecidable) and leaves ``provenance_exec`` and ``entailment`` at ``n/a``.

quote_substring
  - The provenance is ``chunk`` (a text claim citing facts fails here).
  - The chunk is in ``evidence.chunks``. That holds only passages the composer was shown, so a
    real chunk it never saw fails too.
  - **D4:** after ``normalize``, the quote has at least ``cfg.min_quote_words`` words (tokens
    containing a letter or digit) and is a substring of the normalized chunk text. An empty
    quote fails.
  - **Decision B:** the quote may not begin or end inside a number of the passage. A number
    includes its sign, parentheses, percent and scale word. Leaving off only a currency sign is
    allowed.

normalize
  Applied identically to quote and chunk (M06 pitfall: asymmetry): case-folded; runs of
  whitespace, including non-breaking spaces, to one space; zero-width characters removed; curly
  quotes to straight ones; the dash variants (U+2010..U+2015, U+2212) to "-"; stripped. It uses
  an explicit character map, **not** NFKC (that would turn a footnote "²" into a "2").

metadata_match
  - When ``ctx.allowed_ciks`` is not empty, the chunk's ``cik`` is in it. A NULL ``cik`` fails
    then (D7: fail closed). When it is empty, there is no company restriction. Company names in
    a text claim are not checked (second round).

number_in_text: the number-in-quote rule
  Applies to **value-bearing numbers only**: those ``numbers.parse_numbers`` marks ``value`` in
  ``claim.text``; years and labels are exempt. Each must be stated by a number in the quote:
  - **Values, not digits:** the quote's number, in base units, lies within the claim number's
    own precision. A percentage matches only a percentage; shares do not match money.
  - **Scale:** a number's own scale word wins. A bare **table cell** (a number after a ``|`` on
    its line) takes the scale declared before it in the same passage ("(in millions)"); per-share
    rows stay unscaled, and so do share rows when the declaration excepts shares. A figure in
    prose is never scaled, and a scale in running prose declares nothing. With no declared
    scale, a bare number supports no scaled claim (fail closed).
  - **Direction (decision G):** see ``wording``. A written sign counts; only decline wording
    lets an unsigned number state a negative; a claimed increase over a negative figure (or the
    reverse) fails; anything unclear is kept.
  - **H1:** a text claim carrying ``value`` or ``display`` fails.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from app.engine.answer import ChunkProvenance, Claim
from app.engine.verify import numbers
from app.engine.verify.models import CheckOutcome, Checks, Evidence, VerifyConfig, VerifyContext
from app.engine.verify.numbers import ParsedNumber, parse_numbers

IMPLEMENTED = True

# --- normalization and quote location ------------------------------------------------------------

_ZERO_WIDTH = frozenset("​‌‍⁠﻿")
_CHARACTERS = {
    **dict.fromkeys("‘’‚‛", "'"),
    **dict.fromkeys("“”„‟", '"'),
    **dict.fromkeys("‐‑‒–—―−", "-"),
}
# Hyphen look-alikes that a filing may use as a minus sign. One character each, so positions
# in the translated passage are positions in the original.
_HYPHENS = str.maketrans(dict.fromkeys("‐‑‒", "-"))
_CURRENCY_ONLY = re.compile(r"(?:US\$|[$€£¥]|[A-Z]{3})?")


def _fold(text: str) -> tuple[str, list[int]]:
    """The normalized text, and for each of its characters the position it came from."""
    out: list[str] = []
    origin: list[int] = []
    for position, char in enumerate(text):
        if char in _ZERO_WIDTH:
            continue
        if char.isspace():
            if out and out[-1] != " ":
                out.append(" ")
                origin.append(position)
            continue
        for folded in _CHARACTERS.get(char, char).casefold():
            out.append(folded)
            origin.append(position)
    if out and out[-1] == " ":
        out.pop()
        origin.pop()
    return "".join(out), origin


def normalize(text: str) -> str:
    """The comparison form of a quote or a passage (see the module docstring)."""
    return _fold(text)[0]


def _passage_numbers(text: str) -> list[ParsedNumber]:
    return parse_numbers(text.translate(_HYPHENS))


def _cuts_a_number(text: str, found: Sequence[ParsedNumber], start: int, end: int) -> bool:
    for n in found:
        if n.start < start < n.end and not _CURRENCY_ONLY.fullmatch(text[n.start : start].strip()):
            return True
        if n.start < end < n.end:
            return True
    return False


def locate_quote(quote: str, text: str) -> tuple[int, int] | None:
    """``(start, end)`` in the **original** ``text`` of the first span whose normalized form is
    ``normalize(quote)`` and that cuts through no number; None when there is none or the
    normalized quote is empty."""
    wanted = normalize(quote)
    if not wanted:
        return None
    folded, origin = _fold(text)
    found = _passage_numbers(text)
    at = folded.find(wanted)
    while at != -1:
        last = at + len(wanted) - 1
        # Case folding can turn one character into two: a match must take both or neither.
        whole = (at == 0 or origin[at - 1] != origin[at]) and (
            last == len(folded) - 1 or origin[last + 1] != origin[last]
        )
        if whole:
            start, end = origin[at], origin[last] + 1
            if not _cuts_a_number(text, found, start, end):
                return start, end
        at = folded.find(wanted, at + 1)
    return None


# --- the direction a number's wording gives it (decision G) --------------------------------------

Direction = Literal["up", "down"]


@dataclass(frozen=True)
class Wording:
    """How the sentence signs one number. ``negative``: a minus sign or accounting parentheses
    are written. ``direction`` / ``word``: the direction word bound to the number, if any."""

    negative: bool
    direction: Direction | None = None
    word: str | None = None


_UP = r"increas(?:e|es|ed|ing)|grew|grows?|growing|rose|ris(?:e|es|en|ing)|higher|up|gained"
_DOWN = (
    r"decreas(?:e|es|ed|ing)|declin(?:e|es|ed|ing)|fell|falls?|fallen|falling"
    r"|drop(?:s|ped|ping)?|down|lower(?:ed|ing)?|reduc(?:e|es|ed|ing|tion|tions)"
    r"|shr(?:ank|ink|inks|unk|inking)|(?<!\()loss(?:es)?"
)
# "growth" is left out on purpose: it names the measure ("revenue growth was -5%").
_DIRECTION_WORD = re.compile(rf"(?i)(?<![\w-])(?:(?P<up>{_UP})|(?P<down>{_DOWN}))(?![\w-])")
_FOLLOWING = re.compile(
    r"(?i)[\s-]*(?:(?:per\s+(?:(?:diluted|basic|common)\s+)?share|shares)\s+)?"
    r"(?:(?:year-over-year|year-on-year|annual|net|organic|sequential)\s+)?"
    r"(?P<word>increase|decrease|decline|drop|reduction|rise|higher|lower|loss)(?![\w-])"
)
_NOUNS = frozenset("increase decrease decline drop reduction rise loss losses".split())
_FILLER = frozenset(
    "by a an the of approximately about nearly roughly almost around some over another further "
    "additional estimated just more than less at was were is only total".split()
)
_CLAUSE_BREAK = re.compile(r"[,;:!?|]|\.(?!\d)")
_COMPARED = re.compile(r"(?i)\b(?:compared|relative)\s+(?:to|with)\b")
_OR_LINK = re.compile(r"(?i)\s*,?\s*or(?:\s+(?:about|approximately|nearly|roughly))?\s*")


def _binds(word: str, gap: str) -> bool:
    """Whether a direction word reaches across ``gap`` to the number after it."""
    if _CLAUSE_BREAK.search(gap):
        return False
    words = [w.lower() for w in re.findall(r"[\w'%-]+", gap)]
    if all(w in _FILLER for w in words):
        return True
    # "to" or "from" make the next number a level, unless the gap ends in "by".
    level = re.search(r"(?i)\b(?:to|from)\b", _COMPARED.sub(" ", gap)) is not None
    last = words[-1]
    if last == "by":
        return len(words) <= 8
    if last == "of":
        return len(words) <= 6 and not level
    return word in _NOUNS and last in ("was", "were") and len(words) <= 6 and not level


def _preceding(text: str, found: Sequence[ParsedNumber], index: int) -> tuple[str, str] | None:
    """The ``(direction, word)`` bound from before the number ``found[index]``."""
    number = found[index]
    matches = list(_DIRECTION_WORD.finditer(text, 0, number.start))
    if not matches:
        return None
    match = matches[-1]
    word = match.group().lower()
    if any(p.kind == "value" and match.end() <= p.start < number.start for p in found[:index]):
        return None
    if not _binds(word, text[match.end() : number.start]):
        return None
    if word.startswith("loss") and len(matches) > 1:
        before = text[matches[-2].end() : match.start()]
        if not _CLAUSE_BREAK.search(before) and len(before.split()) <= 3:
            return None  # "an increase in net loss of": two words disagree, so it is unclear
    return ("up" if match["up"] else "down"), word


def wording(text: str, found: Sequence[ParsedNumber], index: int) -> Wording:
    """The sign and the bound direction word of ``found[index]`` in ``text``. A word before the
    number wins over one after it ("a 6% decrease"). "$5 million or 3%" shares one direction,
    and so does a parenthesis restating a change ("increased $5 million (8.1%)")."""
    number = found[index]
    negative = number.value < 0
    previous = next((i for i in range(index - 1, -1, -1) if found[i].kind == "value"), None)
    if previous is not None:
        link = text[found[previous].end : number.start]
        restates = negative and "(" in number.raw and not re.search(r"[-−–]", number.raw)
        if (restates and not link.strip()) or _OR_LINK.fullmatch(link):
            earlier = wording(text, found, previous)
            if earlier.direction and not earlier.negative:
                return Wording(negative and not restates, earlier.direction, earlier.word)
    bound = _preceding(text, found, index)
    if bound:
        return Wording(negative, "up" if bound[0] == "up" else "down", bound[1])
    after = _FOLLOWING.match(text, number.end)
    if after:
        word = after["word"].lower()
        return Wording(negative, "up" if word in ("increase", "rise", "higher") else "down", word)
    return Wording(negative)


def _signs_agree(claim: Wording, quote: Wording) -> bool:
    """Drop only on a clear contradiction; unclear wording is kept."""
    if claim.negative:
        return quote.negative or quote.direction == "down"
    if claim.direction == "down":
        return quote.negative or quote.direction != "up"
    if claim.direction == "up":
        return not quote.negative and quote.direction != "down"
    return not quote.negative


# --- the scale a passage declares for its table cells --------------------------------------------

_SCALES = {
    "thousands": Decimal(10) ** 3,
    "millions": Decimal(10) ** 6,
    "billions": Decimal(10) ** 9,
}
_SCALE_PHRASE = re.compile(r"(?i)\bin\s+(?P<scale>thousands|millions|billions)\b")
_HEADER_BEFORE = re.compile(r"(?i)(?:\$|\b(?:dollars|amounts|figures))\s*$")
_HEADER_AFTER = re.compile(r"(?i),?\s+(?:except\b|of\s+(?:U\.?S\.?\s+)?dollars\b)")
_PER_SHARE = re.compile(
    r"(?i)\bper[\s-]+(?:(?:common|diluted|basic|ordinary)[\s-]+)*share\b|\bEPS\b"
)
_SHARES = re.compile(r"(?i)\bshares\b")
_BASIC_DILUTED = re.compile(r"(?i)\W*(?:basic|diluted)\b")
_HEADER_END = re.compile(r"[\n|()]|\.(?:\s|$)")  # where a header without parentheses stops
_LABEL_END = re.compile(r"[\n|]")
_CELL_LEAD = re.compile(r"\s*[$€£¥]?\s*")
_HEADER_LINES = 4  # how far above a "Basic" / "Diluted" row its heading may be


@dataclass(frozen=True)
class _Declaration:
    start: int
    end: int
    scale: Decimal
    text: str

    def excepts_shares(self) -> bool:
        _, found, clause = self.text.lower().partition("except")
        without_per_share = re.sub(r"per[\s-]+(?:common\s+)?share", " ", clause)
        return bool(found) and re.search(r"\bshares?\b", without_per_share) is not None

    def names_two_scales(self) -> bool:
        return len(re.findall(r"(?i)\b(?:thousands|millions|billions)\b", self.text)) > 1


def _declarations(text: str) -> list[_Declaration]:
    """The scale headers of a passage, in order: "in millions" inside parentheses, or written as
    a header ("Dollars in millions", "in Millions Except Per Share")."""
    found: list[_Declaration] = []
    for match in _SCALE_PHRASE.finditer(text):
        if found and match.start() < found[-1].end:
            continue  # a second scale inside one header: the first one names the table's
        opened = text.rfind("(", max(0, match.start() - 150), match.start())
        closed = text.find(")", match.end(), match.end() + 200)
        if opened != -1 and closed != -1 and ")" not in text[opened : match.start()]:
            start, end = opened, closed + 1
        elif _HEADER_BEFORE.search(text, 0, match.start()) or _HEADER_AFTER.match(
            text, match.end()
        ):
            start = match.start()
            stop = _HEADER_END.search(text, match.end())
            end = stop.start() if stop else len(text)
        else:
            continue
        scale = _SCALES[match["scale"].lower()]
        found.append(_Declaration(start, end, scale, text[start:end]))
    return found


def _without_headers(text: str, declarations: Sequence[_Declaration]) -> str:
    """``text`` with the scale headers blanked, position for position, so that a header's own
    words ("except per share data") never label a row."""
    chars = list(text)
    for d in declarations:
        chars[d.start : d.end] = ["\n" if c == "\n" else " " for c in chars[d.start : d.end]]
    return "".join(chars)


def _label(rows: str, line_start: int) -> str:
    """The first cell of the row starting at ``line_start``."""
    stop = _LABEL_END.search(rows, line_start)
    return rows[line_start : stop.start() if stop else len(rows)]


def _row_kind(rows: str, line_start: int) -> Literal["per_share", "shares", "amount"]:
    def kind(label: str) -> Literal["per_share", "shares", "amount"]:
        if _SHARES.search(label):
            return "shares"
        return "per_share" if _PER_SHARE.search(label) else "amount"

    label = _label(rows, line_start)
    own = kind(label)
    if own != "amount" or not _BASIC_DILUTED.match(label):
        return own
    # "Basic" and "Diluted" rows are named by the heading above them.
    end = line_start - 1
    for _ in range(_HEADER_LINES):
        if end <= 0:
            break
        start = rows.rfind("\n", 0, end) + 1
        above = _label(rows, start)
        if not _BASIC_DILUTED.match(above):
            return kind(above)
        end = start - 1
    return "amount"


def _cell_scale(
    text: str, number: ParsedNumber, declarations: Sequence[_Declaration]
) -> Decimal | None:
    """The multiplier for a passage number: its table's declared scale for a bare cell, else 1.
    None when the cell's scale cannot be told, so it supports nothing."""
    one = Decimal(1)
    if number.scale != one or number.unit_hint in ("percent", "bps", "multiple", "per_share"):
        return one
    line_start = text.rfind("\n", 0, number.start) + 1
    pipe = text.rfind("|", line_start, number.start)
    if pipe == -1 or not _CELL_LEAD.fullmatch(text, pipe + 1, number.start):
        return one
    declared = next((d for d in reversed(declarations) if d.start < number.start), None)
    if declared is None:
        return one
    row = _row_kind(_without_headers(text, declarations), line_start)
    if row == "per_share":
        return one
    if row == "shares" and declared.excepts_shares():
        return None if declared.names_two_scales() else one
    return declared.scale


# --- the number-in-quote rule --------------------------------------------------------------------

_RATES = ("percent", "bps")
_MONEY = ("currency", "per_share")


def _units_agree(claim: ParsedNumber, quote: ParsedNumber) -> bool:
    a, b = claim.unit_hint, quote.unit_hint
    if (a in _RATES) != (b in _RATES):
        return False
    for one, other in ((a, b), (b, a)):
        if one == "shares" and other in (*_MONEY, "multiple"):
            return False
        if one == "multiple" and other in _MONEY:
            return False
    return True


def _unsupported_numbers(claim_text: str, passage: str, span: tuple[int, int]) -> list[str]:
    """The claim's value numbers, as written, that no number in the quoted span states."""
    start, end = span
    found = _passage_numbers(passage)
    declarations = _declarations(passage)
    quoted: list[tuple[ParsedNumber, Wording]] = []
    for index, n in enumerate(found):
        if n.kind != "value" or n.end <= start or n.start >= end:
            continue
        multiplier = _cell_scale(passage, n, declarations)
        if multiplier is None:
            continue
        scaled = ParsedNumber(
            raw=n.raw,
            start=n.start,
            end=n.end,
            kind=n.kind,
            value=n.value * multiplier,
            precision=n.precision * multiplier,
            unit_hint=n.unit_hint,
            scale=n.scale * multiplier,
        )
        # The wording is read from the passage, so words just outside the quote still count.
        quoted.append((scaled, wording(passage, found, index)))

    claimed = parse_numbers(claim_text)
    missing: list[str] = []
    for index, n in enumerate(claimed):
        if n.kind != "value":
            continue
        own = wording(claim_text, claimed, index)
        magnitude = ParsedNumber(
            raw=n.raw,
            start=n.start,
            end=n.end,
            kind=n.kind,
            value=abs(n.value),
            precision=n.precision,
        )
        if not any(
            _units_agree(n, q)
            and numbers.matches(magnitude, abs(q.value))
            and _signs_agree(own, quote_wording)
            for q, quote_wording in quoted
        ):
            missing.append(n.raw)
    return missing


def check_text(
    claim: Claim, evidence: Evidence, ctx: VerifyContext, cfg: VerifyConfig
) -> CheckOutcome:
    """Check one text claim against its cited passage."""
    checks = Checks()
    problems: list[str] = []
    states_value = claim.value is not None or claim.display is not None
    if states_value:
        checks.number_in_text = "fail"
        problems.append("a text claim may not carry a value or a display")

    def outcome() -> CheckOutcome:
        return CheckOutcome(checks=checks, reason="; ".join(problems))

    provenance = claim.provenance
    if not isinstance(provenance, ChunkProvenance):
        checks.quote_substring = "fail"
        problems.append("a text claim must cite a passage")
        return outcome()
    chunk = evidence.chunks.get(provenance.chunk_id)
    if chunk is None:
        checks.quote_substring = "fail"
        problems.append("the cited passage is not one the composer was shown")
        return outcome()

    if ctx.allowed_ciks and chunk.cik not in ctx.allowed_ciks:
        checks.metadata_match = "fail"
        problems.append("the cited passage belongs to another company or to none")
    else:
        checks.metadata_match = "pass"

    words = [w for w in normalize(provenance.quote).split() if any(c.isalnum() for c in w)]
    span = None
    if len(words) >= cfg.min_quote_words:
        span = locate_quote(provenance.quote, chunk.text)
    if span is None:
        checks.quote_substring = "fail"
        problems.append(
            f"the quote is shorter than {cfg.min_quote_words} words"
            if len(words) < cfg.min_quote_words
            else "the quote is not in the cited passage as written, with whole numbers"
        )
        return outcome()
    checks.quote_substring = "pass"

    if not states_value:
        missing = _unsupported_numbers(claim.text, chunk.text, span)
        checks.number_in_text = "fail" if missing else "pass"
        if missing:
            problems.append(f"the quote does not state: {', '.join(missing)}")
    return outcome()
