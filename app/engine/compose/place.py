"""Where a figure goes in the writer's sentence (display text bugs of Sprint C, part 1.5).

The writer writes ``{c1}`` where a figure belongs and sometimes adds a unit word of its own after
it ("by {c1} percentage points", "USD {c1} million"). Code supplies the figure with its own
display ("0.2%", "$5.2 billion"), so the two can say the unit twice: "0.2% percentage points",
"$5.2 billion million". The display is never changed (it is what the checks compare); the
duplicate word is:

- a percent sign right before "percentage points", "points", "pp" or "percent" is dropped
  ("0.2 percentage points");
- a scale word ("million", "billion", ...) right after a display that already ends in one is
  dropped ("$5.2 billion").
"""

from __future__ import annotations

import re

_POINTS = {"percentage point", "percentage points", "point", "points", "pp", "percent"}
_SCALES = {"thousand", "million", "billion", "trillion"}
_WORDS = "percentage points?|points?|pp|percent|thousand|million|billion|trillion"
FOLLOW = r"(?P<follow>\s+(?P<word>(?i:" + _WORDS + r"))\b)?"


def adjusted(display: str, follow: str | None, word: str | None) -> str:
    """``display`` followed by what the writer put after the placeholder, without the unit twice."""
    if not follow or not word:
        return display
    w = word.lower()
    last = display.rsplit(" ", 1)[-1].lower()
    if w in _POINTS and display.endswith("%"):
        return display[:-1] + follow
    if w in _SCALES and last in _SCALES:
        return display
    return display + follow


def put(text: str, claim_id: str, display: str) -> str:
    """``text`` with every ``{claim_id}`` replaced by ``display``."""
    pattern = re.compile(re.escape("{" + claim_id + "}") + FOLLOW)
    return pattern.sub(lambda m: adjusted(display, m["follow"], m["word"]), text)
