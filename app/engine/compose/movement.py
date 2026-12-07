"""A fall is written as a fall: never "changed by -$2.8 billion".

A ``growth`` or ``change`` result is signed, and the writer puts the signed figure after a movement
word: "changed by -$2.8 billion", "fell by -7.4%", "a change of -2.8%". Code rewords the phrase and
drops the sign beside it. Only a figure that is said as a movement is touched: a loss ("net income
was -$2.8 billion") and a labelled figure ("Dollar change: -$2.8 billion") keep their sign. The
claim's ``value``, ``display`` and provenance are not changed, and a text claim (a quote from a
filing) is not edited.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from app.engine.answer import Answer

# a negative figure, without its sign: "$2.8 billion", "7.4%", "0.2 percentage points"
_SIZE = r"[-−](?P<size>\$?\d[\d,]*(?:\.\d+)?)"
_FALLS = "fell|falls|decreased|decreases|declined|declines|dropped|drops|shrank|went down"
_OTHERS = "changed|rose|rises|increased|increases|grew|grows|climbed|moved|went up"
_FALL_NOUNS = "decrease|decline|drop|fall|reduction"
_OTHER_NOUNS = "change|increase|rise"
_PLURAL = {"rises", "increases", "grows"}

_VERB = re.compile(rf"(?i)\b(?P<verb>{_FALLS}|{_OTHERS})(?P<by>\s+by)?\s+{_SIZE}")
_UP_DOWN = re.compile(rf"(?i)\b(?P<be>was|were|is|are)\s+(?:up|down)(?P<by>\s+by)?\s+{_SIZE}")
_NOUN_OF = re.compile(
    rf"(?i)\b(?P<article>an?|the)\s+(?P<noun>{_FALL_NOUNS}|{_OTHER_NOUNS})\s+of\s+{_SIZE}"
)
_SIZE_NOUN = re.compile(
    rf"(?i)\b(?P<article>an?|the)\s+{_SIZE}(?P<unit>%|\s+(?:thousand|million|billion|trillion))?"
    rf"\s+(?P<noun>{_FALL_NOUNS}|{_OTHER_NOUNS})\b"
)
_CHANGE_WAS = re.compile(
    rf"(?i)\b(?P<head>(?:the|a|its|dollar|percentage|percent)\s+change\s+(?:was|is))\s+{_SIZE}(?P<rest>[^.;]*)"
)
# "or -2.8%" only straight after a fall and its size
_OR = re.compile(
    rf"(?i)(?P<head>\b(?:{_FALLS}|down|(?:{_FALL_NOUNS}) of)(?:\s+by)?\s+\$?\d[\d,.]*"
    rf"(?:%|\s+(?:thousand|million|billion|trillion))?(?:\s*\[\d+\])*,?\s+or\s+){_SIZE}"
)
# "... fell by $2.8 billion (-2.8%)": the same movement in brackets, straight after a fall
_BRACKET = re.compile(
    rf"(?i)(?P<head>\b(?:{_FALLS}|down|(?:{_FALL_NOUNS}) of)(?:\s+by)?\s+\$?\d[\d,]*(?:\.\d+)?"
    rf"(?:%|\s+(?:thousand|million|billion|trillion|percentage points))?"
    rf"(?:\s*\[\d+\])*\s*\(){_SIZE}"
)
_QUOTED = re.compile(r'("[^"]*"|\u201c[^\u201d]*\u201d)')
_LOSS = re.compile(r"(?i)\bloss(?:es)?\b")
_SENTENCE = re.compile(r"((?<=[.!?;])\s+|\n)")


def _article(article: str, following: str) -> str:
    if article.lower() == "the":
        return article
    an = following.startswith("8") or re.match(r"1[18](?!\d)", following)
    word = "an" if an else "a"
    return word.capitalize() if article[0].isupper() else word


def _verb(m: re.Match[str]) -> str:
    verb = m["verb"]
    if not re.fullmatch(rf"(?i){_FALLS}", verb):
        verb = "falls" if verb.lower() in _PLURAL else "fell"
    return f"{verb}{m['by'] or ''} {m['size']}"


def _noun_of(m: re.Match[str]) -> str:
    noun = m["noun"] if re.fullmatch(rf"(?i){_FALL_NOUNS}", m["noun"]) else "fall"
    return f"{_article(m['article'], noun)} {noun} of {m['size']}"


def _size_noun(m: re.Match[str]) -> str:
    noun = m["noun"] if re.fullmatch(rf"(?i){_FALL_NOUNS}", m["noun"]) else "fall"
    return f"{_article(m['article'], noun)} {noun} of {m['size']}{m['unit'] or ''}"


def movement_sizes(answer: Answer) -> frozenset[str]:
    """The unsigned figures of the answer's own negative movements (a claim computed by a
    subtraction): the only figures that may be reworded."""
    sizes = set()
    for c in answer.claims:
        expr = getattr(c.provenance, "expr", "")
        if c.value is not None and c.value < 0 and " - " in expr and c.display:
            found = re.search(_SIZE, c.display)
            if found:
                sizes.add(found["size"])
    return frozenset(sizes)


def fall_wording(text: str, sizes: frozenset[str]) -> str:
    """``text`` with every signed movement among ``sizes`` said as a fall. A quotation and a
    sentence about a loss (where "fell" would mean the opposite) are left as written."""

    def only(rewrite: Callable[[re.Match[str]], str]) -> Callable[[re.Match[str]], str]:
        return lambda m: rewrite(m) if m["size"] in sizes else m[0]

    def one(part: str) -> str:
        part = _VERB.sub(only(_verb), part)
        part = _UP_DOWN.sub(only(lambda m: f"{m['be']} down{m['by'] or ''} {m['size']}"), part)
        part = _NOUN_OF.sub(only(_noun_of), part)
        part = _SIZE_NOUN.sub(only(_size_noun), part)
        part = _CHANGE_WAS.sub(
            only(lambda m: f"{m['head']} a fall of {m['size']}{m['rest']}"), part
        )
        part = _OR.sub(only(lambda m: f"{m['head']}{m['size']}"), part)
        return _BRACKET.sub(only(lambda m: f"{m['head']}{m['size']}"), part)

    if not sizes:
        return text
    pieces = _QUOTED.split(text)
    for i in range(0, len(pieces), 2):  # the odd pieces are quotations
        pieces[i] = "".join(p if _LOSS.search(p) else one(p) for p in _SENTENCE.split(pieces[i]))
    return "".join(pieces)


def word_movements(answer: Answer) -> Answer:
    sizes = movement_sizes(answer)
    claims = [
        c if c.kind == "text" else c.model_copy(update={"text": fall_wording(c.text, sizes)})
        for c in answer.claims
    ]
    return answer.model_copy(
        update={
            "answer_markdown": fall_wording(answer.answer_markdown, sizes),
            "claims": claims,
            "caveats": [fall_wording(c, sizes) for c in answer.caveats],
        }
    )
