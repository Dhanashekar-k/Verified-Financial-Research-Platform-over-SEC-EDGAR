"""Numbers in claim text and display strings (M06 3.1). **Shekar-owned (ADR-049, option A):**
parsing, non-value classification, precision and matching. Its callers are ``numeric.py``,
``quotes.py`` and ``policy.py`` (D6: numbers in a composer's refusal).

Parsing
  ``parse_numbers`` returns **every** number in the text, in order, each with a ``kind``:

  - ``value``: a quantity the sentence asserts. Written forms: ``$383.3 billion``, ``383,285
    million``, ``$1.2B`` (K, M, B, T and thousand .. trillion), ``29.8%``, ``25 bps``, ``1.5x``,
    ``(1,234)`` (negative), ``-3.1%``, ``-$1.2 million``, ``$6.13 per share``, ``15.7 billion
    shares``, and a bare ``0``.
  - ``year``: a calendar or fiscal year. A bare four-digit integer from 1990 to 2099 with no
    currency sign, comma, decimal point, percent, scale word or unit word (``2018``), the year of
    ``FY2023`` / ``fiscal 2023`` (even before a unit word), and the two-digit year of ``FY23`` /
    ``'23`` (value 2023). ``$2,022``, ``2,000`` and ``2000 bps`` are values.
    (M06 3.1 says 2019-2030 near "FY"; the corpus has older filings, so that is too narrow.)
  - ``label``: digits that name something and assert no quantity: form names (``10-K``,
    ``8-K``), ``Item 7`` / ``Item 1A``, ``Section 12(b)``, ``401(k)``, a quarter (``Q2``), the
    day **and the year** inside a date (``December 31, 2018``), a hyphen-joined period length
    (``2-year CAGR``), a citation marker (``[1]``), a
    product, index or company name (``the 787 program``, ``S&P 500``, ``3M``), an ordinal and
    ``52-week``.

  A number the claim asserts as its answer is a ``value`` even when it looks small or odd:
  in "restructuring costs ... are 0", the ``0`` is a value, never a label.

  A year or a label is never checked against a quote, so each rule that grants one is narrow:
  a form no rule recognises stays a ``value`` and is checked.

  The sign is as written. "decreased 36.7%" parses as +0.367: reading the direction word is
  ``numeric.py``'s job. A minus sign must touch the number (or its currency sign) and must not
  follow a digit, letter, ``%`` or ``)``, so the hyphen of a range is not a sign. Parentheses
  that enclose just the number mean negative, in prose too.

  The span (``start``, ``end``) covers the sign, parentheses, currency, digits and the percent,
  bps, multiple or scale suffix, but not "shares" or "per share".

Units
  ``value`` is in base units: scale words applied, percent and bps turned into fractions
  (``29.8%`` -> 0.298, ``25 bps`` -> 0.0025). ``precision`` is half of the last place shown, in
  the same units: ``$383.3 billion`` -> 0.05e9; ``383,285 million`` -> 0.5e6; ``29.8%`` ->
  0.0005; ``0`` -> 0.5. Everything is ``Decimal``. ``(in thousands)`` right after a number is
  that number's scale. ``bn``, ``mn``, ``tn``, ``mm`` (with a currency sign) and ``cents`` are
  scales too: left unread, "$1.2bn" would match "$1.2mn".

Tolerance (D1)
  - the claim's ``value`` and ``display``: ``max(rel * |target|, precision of the display)``;
  - a number written in claim **text**: its own precision only (so ``$385.0 billion`` does not
    match 383,285,000,000, although 0.5% of it would be 1.9 billion).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

IMPLEMENTED = True

NumberKind = Literal["value", "year", "label"]
UnitHint = Literal["currency", "percent", "bps", "multiple", "per_share", "shares"]


@dataclass(frozen=True)
class ParsedNumber:
    raw: str  # text[start:end]
    start: int
    end: int
    kind: NumberKind
    value: Decimal  # base units, signed as written
    precision: Decimal  # half of the last place shown, in base units
    unit_hint: UnitHint | None = None
    scale: Decimal = Decimal(1)  # the scale word's multiplier (1e9 for "billion"); 1 when none


_ONE = Decimal(1)
_HALF = Decimal("0.5")
_PERCENT = Decimal("0.01")
_BASIS_POINT = Decimal("0.0001")
_CENT = Decimal("0.01")
_SCALE_WORDS: dict[str, Decimal] = {
    "thousand": Decimal(10) ** 3,
    "million": Decimal(10) ** 6,
    "billion": Decimal(10) ** 9,
    "trillion": Decimal(10) ** 12,
}
_ABBREVIATIONS: dict[str, Decimal] = {
    "k": Decimal(10) ** 3,
    "m": Decimal(10) ** 6,
    "mm": Decimal(10) ** 6,
    "mn": Decimal(10) ** 6,
    "b": Decimal(10) ** 9,
    "bn": Decimal(10) ** 9,
    "t": Decimal(10) ** 12,
    "tn": Decimal(10) ** 12,
}
_FIRST_YEAR, _LAST_YEAR = 1990, 2099

# --- digits that are not quantities --------------------------------------------------------------

_MONTH = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December"
    r"|(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)\b\.?)"
)
_DAY = r"(?:3[01]|[12]\d|0?[1-9])"
# What shows that digits are an amount after all ("May 5 million", "fiscal 2000 million").
_AMOUNT_AFTER = (
    r"(?!\s*(?:%|(?:percent|thousand|million|billion|trillion|bps|basis[\s-]point)s?\b))"
)
_END = r"(?![A-Za-z0-9_%]|[.,]\d)" + _AMOUNT_AFTER  # the digits stop here and are no amount
_START = r"(?<![\w$.,])"
_REFERENCE_NUMBER = (
    r"\d{1,3}(?:[A-Za-z]\d?)?(?:[.-]\d{1,3}[A-Za-z]?)*(?:\([A-Za-z0-9]{1,4}\))*" + _END
)
_REFERENCE_WORD = (
    r"\b(?:(?i:items?|sections?|exhibits?|pages?)"
    r"|Notes?|Rules?|ASC|Topic|Level|Tier|Phase|Chapter|Schedule|Form|Part|Table)"
)

# In priority order: the first pattern to claim some digits keeps them. A group named ``y`` (or
# ``yy``) is reported as a year, ``n``/``m`` as a label.
_NAMED: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern)
    for pattern in (
        # numeric dates
        r"(?<![\w-])(?P<n>(?:19|20)\d\d-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]))(?![\w-])",
        r"(?<![\w/])(?P<n>\d{1,2}/\d{1,2}/(?:\d{4}|\d{2}))(?![\w/])",
        # written dates: the day and the year are both labels (decision C)
        rf"\b{_MONTH}\s+(?P<n>{_DAY})(?:st|nd|rd|th)?{_END}"
        rf"(?:(?:\s*,\s*|\s+)(?P<m>(?:19|20)\d\d)(?![\w%]|[.,]\d))?",
        rf"{_START}(?P<n>{_DAY})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH},?\s+"
        rf"(?P<m>(?:19|20)\d\d){_END}",
        # form names
        r"(?<![\w$.,])(?P<n>(?i:10-KSB|10-QSB|10-K405|10-KT|10-K|10-Q|8-K|11-K|6-K|20-F|40-F))"
        r"(?:s\b|/A\b)?(?![A-Za-z0-9])",
        # accounting standards and numbered references
        r"\bASU\s+(?:No\.\s*)?(?P<n>\d{4}-\d{2})(?!\d)",
        r"(?<![\w$.,])(?P<n>10b5-1)(?!\w)",
        rf"{_REFERENCE_WORD}\s+(?:No\.\s*)?(?P<n>{_REFERENCE_NUMBER})",
        r"(?<![\w$.,])(?P<n>401(?:\(k\)|-?[kK](?![A-Za-z])))",
        r"(?<![\w$.,])(?P<n>\d{1,3}\([a-z]\)(?:\([a-z0-9]{1,4}\))*)",
        # quarters and halves, with a year written against them (Q2'23, 2Q2023)
        r"(?<![\w$.,])(?P<n>Q[1-4]|[1-4]Q|H[12]|[12]H)"
        r"(?:['\u2019]?(?:(?P<y>(?:19|20)\d\d)|(?P<yy>\d{2})))?(?![A-Za-z0-9])",
        # fiscal and calendar years, which stay years before a unit word (decision C before M)
        rf"\b(?:FY|CY)\s?['\u2019-]?(?:(?P<y>(?:19|20)\d\d)|(?P<yy>\d{{2}})){_END}",
        rf"\b(?i:fiscal|calendar)(?:\s+(?i:year))?\s+"
        rf"(?:(?P<y>(?:19|20)\d\d)|['\u2019](?P<yy>\d{{2}})){_END}",
        rf"(?<![\w])['\u2019](?P<yy>\d{{2}})(?!['\u2019]){_END}",
        # index and product names, ordinals, "52-week"
        r"\b(?:S&P|Russell|Fortune|FTSE|Nasdaq|NASDAQ|Dow Jones)(?:\s+[A-Z][A-Za-z]+)?[\s-]+"
        rf"(?P<n>100|200|400|500|600|1000|2000|3000){_END}",
        r"(?i:\b(?:the|its|our))\s+(?P<n>\d{3})(?=\s+(?:programs?|family)\b)",
        r"(?<![\w$.,])(?P<n>7[0-8]7)(?=[\s-]+(?:MAX|Dreamliner|programs?)\b)",
        r"(?<![\w$.,])(?P<n>\d+(?:st|nd|rd|th))\b",
        r"(?<![\w$.,])(?P<n>5[23])(?=-(?i:week))",
        # the length of a period, hyphen-joined: "2-year CAGR", "10-year Treasury"
        r"(?<![\w$.,])(?P<n>\d{1,2})(?=-(?i:year)s?\b)",
    )
)
_DIGITS = re.compile(r"\d+")
_CITATION = re.compile(r"\[\s*\d{1,3}(?:\s*[,;\u2013-]\s*\d{1,3})*\s*\]")
# "Items 7 and 7A", "Notes 2, 3 and 4": the rest of a list after a plural reference word.
_PLURAL_REFERENCE = re.compile(r"(?i:items|sections|exhibits|pages)\b|Notes\b|Rules\b")
_REFERENCE_NEXT = re.compile(
    rf"(?:\s*,\s*(?:and\s+)?|\s+(?:and|&)\s+)(?P<n>{_REFERENCE_NUMBER})"
    r"(?=\s*(?:[,.;:)]|and\b|&|$))"
)

# --- quantities ----------------------------------------------------------------------------------

_CORE = re.compile(r"\d{1,3}(?:,\d{3})+(?!\d)(?:\.\d+)?|\d+(?:\.\d+)?|(?<![\w.])\.\d+")
_MINUS = r"[-\u2212\u2013]"
_CURRENCY = (
    r"(?:US\$|[$\u20ac\u00a3\u00a5]"
    r"|(?<![A-Za-z])(?:USD|EUR|GBP|JPY|CNY|RMB|CHF|CAD|AUD|HKD|INR))"
)
# What may stand before the digits: "(", a sign, a currency, in the orders filings write them.
_PREFIX = re.compile(
    rf"(?:(?P<open>\()\s*)?(?P<sign>{_MINUS})?(?:(?P<currency>{_CURRENCY})\s*)?"
    rf"(?:(?P<inner_open>\()\s*)?(?P<inner_sign>{_MINUS})?$"
)
_PREFIX_WINDOW = 16

_PERCENT_SUFFIX = re.compile(r"(?i:\s*%|[\s-]*(?:percentage[\s-]+points?|per[\s-]?cent|pct)\b)")
_BPS_SUFFIX = re.compile(r"(?i:[\s-]*(?:bps|bp|basis[\s-]+points?)\b)")
_WORD_SUFFIX = re.compile(r"(?:\s+|-)?(?P<word>(?i:thousand|million|billion|trillion))\b")
_SHORT_SUFFIX = re.compile(r"\s?(?P<word>(?i:bn|mn|tn))\b")
_LETTER_SUFFIX = re.compile(r"(?P<word>[KMBT])(?![A-Za-z0-9])")
_MONEY_SUFFIX = re.compile(r"(?:(?P<word>[kmbt])|\s?(?P<double>(?i:mm)))(?![A-Za-z0-9])")
_CENTS_SUFFIX = re.compile(r"(?i:\s*cents?\b)")
_MULTIPLE_SUFFIX = re.compile(r"[x\u00d7](?![A-Za-z0-9])")
_CAPITAL_MULTIPLE_SUFFIX = re.compile(r"X(?![A-Za-z0-9])")  # "1.5X", but "777X" is a name
_CLOSE = re.compile(r"\s*\)")
_DECLARED_AFTER = re.compile(
    r"\s*\(\s*(?i:in)\s+(?P<word>(?i:thousand|million|billion|trillion))s?\s*\)"
)
_PER_SHARE_AFTER = re.compile(
    r"(?i:\s*(?:per\s+|an?\s+|/\s*)(?:(?:diluted|basic|common|ordinary)\s+)*share\b)"
)
_SHARES_AFTER = re.compile(
    r"(?i:[\s-]+(?:(?:common|ordinary|outstanding|diluted|basic|treasury|additional)\s+)*"
    r"shares\b)"
)
_DOLLARS_AFTER = re.compile(r"(?i:\s+dollars\b)")
_LETTERS_AFTER = re.compile(r"[A-Za-z][A-Za-z0-9]*")


@dataclass(frozen=True)
class _Suffix:
    end: int
    unit: Literal["percent", "bps", "multiple", "cents"] | None = None
    scale: Decimal = _ONE

    @property
    def found(self) -> bool:
        return self.unit is not None or self.scale != _ONE


def _suffix(text: str, at: int, *, money: bool, decimal_point: bool) -> _Suffix:
    """The unit or scale written right after position ``at``."""
    if m := _PERCENT_SUFFIX.match(text, at):
        return _Suffix(m.end(), "percent")
    if m := _BPS_SUFFIX.match(text, at):
        return _Suffix(m.end(), "bps")
    if m := _WORD_SUFFIX.match(text, at):
        return _Suffix(m.end(), scale=_SCALE_WORDS[m["word"].lower()])
    if m := _SHORT_SUFFIX.match(text, at) or _LETTER_SUFFIX.match(text, at):
        return _Suffix(m.end(), scale=_ABBREVIATIONS[m["word"].lower()])
    if money:
        if m := _MONEY_SUFFIX.match(text, at):
            return _Suffix(m.end(), scale=_ABBREVIATIONS[(m["word"] or m["double"]).lower()])
    if m := _CENTS_SUFFIX.match(text, at):
        return _Suffix(m.end(), "cents", _CENT)
    if m := _MULTIPLE_SUFFIX.match(text, at):
        return _Suffix(m.end(), "multiple")
    if decimal_point and (m := _CAPITAL_MULTIPLE_SUFFIX.match(text, at)):
        return _Suffix(m.end(), "multiple")
    return _Suffix(at)


def _is_sign(text: str, at: int) -> bool:
    """A dash is a minus sign unless it follows something it would join or separate."""
    return at == 0 or not (text[at - 1].isalnum() or text[at - 1] in "%)")


def _quantity(text: str, core: re.Match[str]) -> ParsedNumber:
    """Classify and read the digits ``core`` that no naming pattern claimed."""
    digits = core.group().replace(",", "")
    decimal_point = "." in digits
    plain = "." not in core.group() and "," not in core.group()

    prefix = _PREFIX.search(text, max(0, core.start() - _PREFIX_WINDOW), core.start())
    assert prefix is not None  # every part is optional
    signs = [
        prefix.start(g)
        for g in ("sign", "inner_sign")
        if prefix[g] and _is_sign(text, prefix.start(g))
    ]
    currency = prefix["currency"] is not None
    opens = [prefix.start(g) for g in ("open", "inner_open") if prefix[g]]

    suffix = _suffix(text, core.end(), money=currency, decimal_point=decimal_point)
    end = suffix.end
    closed = False
    if opens and (close := _CLOSE.match(text, end)):
        closed, end = True, close.end()
        if not suffix.found:  # "(6)%", "(1.2) million"
            suffix = _suffix(text, end, money=currency, decimal_point=decimal_point)
            end = max(end, suffix.end)

    starts = [core.start(), *signs]
    if currency:
        starts.append(prefix.start("currency"))
    if closed:
        starts.append(opens[-1])  # one ")" closes the innermost "("
    start = min(starts)

    unit_word = any(p.match(text, end) for p in (_SHARES_AFTER, _PER_SHARE_AFTER, _DOLLARS_AFTER))
    bare = plain and not (currency or signs or suffix.found)
    number = Decimal(digits)

    if bare and not unit_word and len(digits) == 4 and _FIRST_YEAR <= number <= _LAST_YEAR:
        return _unquantified(text, core.start(), core.end(), "year", number)

    # Digits glued to letters name something: "PC1", "A320", "COVID-19", "5G", "777X", "3M".
    before = text[max(0, core.start() - 2) : core.start()]
    glued_before = before[-1:].isalpha() or (before[-1:] == "-" and before[:1].isalpha())
    if bare and not unit_word and glued_before:
        return _unquantified(text, core.start(), core.end(), "label", number)
    letters = _LETTERS_AFTER.match(text, core.end())
    if plain and not (currency or signs) and letters:
        company_3m = core.group() == "3" and letters.group() == "M"
        unknown_suffix = not suffix.found
        if unknown_suffix or (company_3m and not _SHARES_AFTER.match(text, letters.end())):
            return _unquantified(text, core.start(), letters.end(), "label", number)

    scale = suffix.scale
    if not suffix.found and (declared := _DECLARED_AFTER.match(text, end)):
        scale = _SCALE_WORDS[declared["word"].lower()]
    multiplier = scale
    if suffix.unit == "percent":
        multiplier = _PERCENT
    elif suffix.unit == "bps":
        multiplier = _BASIS_POINT

    hint: UnitHint | None = None
    if suffix.unit in ("percent", "bps", "multiple"):
        hint = suffix.unit
    elif _PER_SHARE_AFTER.match(text, end):
        hint = "per_share"
    elif currency or suffix.unit == "cents":
        hint = "currency"
    elif _SHARES_AFTER.match(text, end):
        hint = "shares"

    places = len(digits.partition(".")[2])
    value = number * multiplier
    return ParsedNumber(
        raw=text[start:end],
        start=start,
        end=end,
        kind="value",
        value=-value if signs or closed else value,
        precision=_HALF.scaleb(-places) * multiplier,
        unit_hint=hint,
        scale=scale,
    )


def _unquantified(
    text: str, start: int, end: int, kind: NumberKind, value: Decimal
) -> ParsedNumber:
    """A year or a label: it asserts no quantity, so it has no precision."""
    return ParsedNumber(
        raw=text[start:end], start=start, end=end, kind=kind, value=value, precision=Decimal(0)
    )


def _leading_number(token: str) -> Decimal:
    m = _DIGITS.search(token)
    return Decimal(m.group()) if m else Decimal(0)


def _named_spans(text: str) -> Iterator[tuple[int, int, NumberKind, Decimal]]:
    """Every span a naming pattern recognises, highest priority first (overlaps included)."""
    for citation in _CITATION.finditer(text):
        for m in _DIGITS.finditer(text, citation.start(), citation.end()):
            yield m.start(), m.end(), "label", Decimal(m.group())
    for pattern in _NAMED:
        for match in pattern.finditer(text):
            for group, token in match.groupdict().items():
                if token is None:
                    continue
                start, end = match.span(group)
                if group == "y":
                    yield start, end, "year", Decimal(token)
                elif group == "yy":
                    two = int(token)
                    century = 1900 if two >= _FIRST_YEAR % 100 else 2000
                    yield start, end, "year", Decimal(century + two)
                else:
                    yield start, end, "label", _leading_number(token)
            if _PLURAL_REFERENCE.match(match.group()):
                at = match.end()
                while more := _REFERENCE_NEXT.match(text, at):
                    yield (*more.span("n"), "label", _leading_number(more["n"]))
                    at = more.end()


def parse_numbers(text: str) -> list[ParsedNumber]:
    """Every number in ``text``, left to right, classified (see the module docstring)."""
    found: list[ParsedNumber] = []

    def taken(start: int, end: int) -> bool:
        return any(start < n.end and n.start < end for n in found)

    for start, end, kind, value in _named_spans(text):
        if not taken(start, end):
            found.append(_unquantified(text, start, end, kind, value))
    for core in _CORE.finditer(text):
        if not taken(core.start(), core.end()):
            found.append(_quantity(text, core))
    return sorted(found, key=lambda n: n.start)


def matches(number: ParsedNumber, target: Decimal) -> bool:
    """The text rule of D1: ``|number.value - target| <= number.precision``. Sign counts."""
    return abs(number.value - target) <= number.precision


def value_tolerance(target: Decimal, display: str | None, *, rel: Decimal) -> Decimal:
    """D1 for ``claim.value`` and ``claim.display``: ``max(rel * |target|, precision of the
    value written in display)``; ``rel * |target|`` when ``display`` is None or has no value.
    A display that writes several values gives the tightest of their precisions."""
    relative = rel * abs(target)
    shown = [n.precision for n in parse_numbers(display or "") if n.kind == "value"]
    return max(relative, min(shown)) if shown else relative
