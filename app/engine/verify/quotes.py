"""Deterministic check of a text claim (M06 3.3, ADR-049 D4). **Shekar-owned.**

There is no entailment stage (ADR-049, deterministic branch): a claim that passes here is kept.
So a real quote under a claim that adds a cause, widens a scope or draws an invalid inference
**passes**. That is the documented limit, not something to patch with heuristics.

``check_text`` is called for every claim of kind ``text``. It sets ``quote_substring`` and
``metadata_match`` to ``pass`` or ``fail`` (``n/a`` when an earlier failure makes one
undecidable) and leaves ``provenance_exec``, ``number_in_text`` and ``entailment`` at ``n/a``.

The number-in-quote rule (every number of the claim's text stated by the quote, with scale and
sign) is **removed** (ADR-057): on the dev ablation it dropped claims the judge found supported,
and the quote-in-chunk check already ties the words to the filing. A number the claim writes that
the quote does not state is no longer checked; that is the limit of check 2.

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
  - **H1:** a text claim carrying ``value`` or ``display`` fails: a figure on a text claim would
    reach the reader with no check 1 behind it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.engine.answer import ChunkProvenance, Claim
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


def check_text(
    claim: Claim, evidence: Evidence, ctx: VerifyContext, cfg: VerifyConfig
) -> CheckOutcome:
    """Check one text claim against its cited passage."""
    checks = Checks()
    problems: list[str] = []
    states_value = claim.value is not None or claim.display is not None
    if states_value:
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

    if states_value or (ctx.allowed_ciks and chunk.cik not in ctx.allowed_ciks):
        checks.metadata_match = "fail"
        if not states_value:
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
    return outcome()
