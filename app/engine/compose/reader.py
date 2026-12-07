"""What a reader is never shown (ADR-109): the source format's name, and doubts code can settle.

The writer's material calls the figures XBRL facts, so it writes "per XBRL data". A follow-up
writer, shown one period and a question like "and the year before?", says it cannot tell whether
that is the period meant; and one shown no dates says the filing states no year end. Code chose the
period and holds its end date, so those sentences are wrong rather than cautious. Only whole
sentences of exactly those kinds are dropped. Quotations from filings are never edited.
"""

from __future__ import annotations

import re

from app.engine.answer import Answer
from app.engine.compose.fill import sentences

_NOUN = r"(?:\s+(?:financial\s+)?(?:statements?|data|facts?|figures?|filings?|records?))?"
_NAMED = rf"XBRL(?:[- ]derived)?{_NOUN}"
_WORDING: tuple[tuple[re.Pattern[str], str], ...] = (
    # ", per XBRL data" closing a clause says nothing a citation marker does not
    (
        re.compile(
            rf"(?i),\s*(?:as\s+)?(?:per|according to|based on)\s+(?:the\s+)?{_NAMED}"
            r"(?=\s*(?:\[\d+\]|[.;)]|$))"
        ),
        "",
    ),
    (
        re.compile(
            r"(?i)\bnot\s+(?:a\s+figure\s+|one\s+)?(?:(?:computed|derived|read|taken)\s+)?from\s+"
            rf"(?:the\s+)?{_NAMED}"
        ),
        "not from the structured financial data",
    ),
    (
        re.compile(
            r"(?i)\bXBRL(?:[- ]derived)?"
            r"(?=\s+(?:financial\s+)?(?:statements?|data|facts?|figures?))"
        ),
        "structured",
    ),
    (re.compile(r"(?i)\bXBRL(?:[- ]derived)?\b"), "structured financial data"),
)
# "This is the only fiscal year in the material, so I cannot confirm ...": a doubt about the period
# code chose. "... so no change can be computed" is a real limit and stays.
PERIOD_DOUBT = re.compile(
    r"(?i)(?:\b(?:this|that|it)\s+is\s+the\s+only\s+(?:fiscal\s+)?(?:year|period|quarter)\s+"
    r"(?:shown\s+|provided\s+|given\s+)?in\s+the\s+(?:material|results|data)"
    r"(?=\s*(?:[.!]?\s*$|,\s*(?:so\s+)?(?:i\s+|it\s+)?cannot\s+(?:confirm|verify|tell|determine)))"
    r"|\bcannot\s+(?:confirm|verify|tell|determine)\b[^.]*\b(?:you\s+(?:have\s+in\s+mind|mean|meant)"
    r"|the\s+year\s+before\s+the\s+one))"
)
# "The material does not state the fiscal year-end date, so it cannot confirm ...". The thing not
# known has to be the end date itself: "does not say whether the inquiry has ended" is untouched.
_NOT = (
    r"(?:(?:does|do)(?:\s+not|n't)\s+(?:state|say|show|give|include|specify|provide|indicate|"
    r"confirm|establish)|cannot\s+(?:confirm|verify))"
)
_END_NAME = r"(?:year[- ]end|end(?:ing)?\s+date|period[- ]end)"
_THE = r"(?:(?:the|its|a|an|[\w.&-]+['’]s?)\s+){0,3}(?:exact\s+)?(?:fiscal[- ])?"
_MONTH = (
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
)
END_DOUBT = re.compile(
    rf"(?i)(?:\b{_NOT}\s+{_THE}{_END_NAME}"
    rf"|\b{_NOT}\s+(?:that|whether|if)\s+(?:(?:this|that|the|its)\s+)?(?:fiscal\s+)?"
    r"(?:year|quarter|period|(?:FY\s?)?(?:19|20)\d{2})(?:\s+\d{4})?\s+(?:ends|ended)\b"
    r"|\bno\s+(?:filing\s+)?(?:passage|source|material|text)\b[^.]*?\b(?:states?|gives?|shows?)\s+"
    rf"{_THE}{_END_NAME}"
    rf"|\b{_END_NAME}(?:\s+date)?\s+(?:is\s+not|isn't)\s+"
    r"(?:stated|given|shown|known|available|specified|confirmed)"
    rf"|\b{_MONTH}(?:\s+\d{{4}})?(?:\s+date)?\s+is\s+not\s+confirmed)"
)
# a sentence that carries a figure or cites one is never dropped
_CARRIES = re.compile(r"\[\d+\]|\$\s?\d|\d(?:\.\d+)?\s?(?:%|percent\b|million\b|billion\b)")
_QUOTED = re.compile(r'("[^"]*"|“[^”]*”)')


def plain_wording(text: str) -> str:
    """``text`` without the source format's name, quotations left as filed."""
    pieces = _QUOTED.split(text)
    for i in range(0, len(pieces), 2):  # the odd pieces are quotations
        for pattern, instead in _WORDING:
            pieces[i] = pattern.sub(instead, pieces[i])
    out = "".join(pieces)
    if out != text and out[:1].islower() and text[:1].isupper():
        out = out[:1].upper() + out[1:]
    return out


def _drops(sentence: str, pattern: re.Pattern[str]) -> bool:
    return bool(pattern.search(sentence)) and not _CARRIES.search(sentence)


def without_sentences(text: str, pattern: re.Pattern[str]) -> str:
    """``text`` without the sentences ``pattern`` finds that carry no figure; line breaks stay."""
    if not pattern.search(text):
        return text
    lines: list[str] = []
    for line in text.split("\n"):
        kept = "".join(s + sep for s, sep in sentences(line) if not _drops(s, pattern)).rstrip()
        if kept or not line.strip():
            lines.append(kept)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def drop_doubts(answer: Answer, pattern: re.Pattern[str]) -> Answer:
    """``answer`` without the writer's sentences and caveats that ``pattern`` finds."""
    if answer.refusal is not None:
        return answer
    return answer.model_copy(
        update={
            "answer_markdown": without_sentences(answer.answer_markdown, pattern),
            "caveats": [c for c in answer.caveats if not _drops(c, pattern)],
        }
    )


def reader_text(answer: Answer) -> Answer:
    """The last step: plain wording everywhere a reader looks, and no caveat said twice."""
    claims = [
        c if c.kind == "text" else c.model_copy(update={"text": plain_wording(c.text)})
        for c in answer.claims
    ]
    caveats: dict[str, str] = {}
    for caveat in map(plain_wording, answer.caveats):
        caveats.setdefault(caveat.strip().rstrip(".").lower(), caveat)
    refusal = answer.refusal
    if refusal is not None:
        refusal = refusal.model_copy(
            update={
                "reason": plain_wording(refusal.reason),
                "found": [plain_wording(t) for t in refusal.found],
                "missing": [plain_wording(t) for t in refusal.missing],
            }
        )
    return answer.model_copy(
        update={
            "answer_markdown": plain_wording(answer.answer_markdown),
            "claims": claims,
            "caveats": list(caveats.values()),
            "refusal": refusal,
        }
    )
