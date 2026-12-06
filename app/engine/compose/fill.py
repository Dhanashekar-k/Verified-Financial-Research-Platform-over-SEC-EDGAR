"""Every ``{cN}`` placeholder is gone before an ``Answer`` leaves the engine.

The composer writes ``{<claim id>}`` where a figure belongs (``composer.py`` rule 2). Code filled
a calc claim's own (``calc.resolve_calcs``); this module does the same for every other claim
kind, with the claim's ``display``, in ``answer_markdown``, in every claim text and in the
caveats. A placeholder that cannot be filled (the claim has no display, the display is one the
grounding check found different from the compiler's result, or no claim has that id) is not
shown: the claims that cite it are removed with their ``[n]`` markers, the markdown says
"(not computed)" in its place, and a caveat says a statement was removed, exactly as for a calc.
A removed claim's own figure is never shown either.

It is idempotent and runs twice: after the calcs (so the verifier sees the figure in the text) and
as the last step of the engine (so nothing the verifier's renderer wrote can leak one). The API's
response assembly calls it too.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable

from app.engine.answer import Answer, Claim, Refusal
from app.engine.compose.calc import NOT_COMPUTED, _renumber
from app.engine.compose.place import FOLLOW, adjusted

PLACEHOLDER = re.compile(r"\{(c\d+)\}")  # the writer's own ids; others are added per answer
REMOVED_CAVEAT = "A statement in the draft answer could not be completed and was removed."


def _pattern(ids: Iterable[str]) -> re.Pattern[str]:
    names = sorted({"c\\d+", *(re.escape(i) for i in ids)}, key=len, reverse=True)
    return re.compile(r"\{(" + "|".join(names) + r")\}")


def _texts(answer: Answer) -> list[str]:
    texts = [answer.answer_markdown, *answer.caveats, *(c.text for c in answer.claims)]
    if answer.refusal is not None:
        texts += [answer.refusal.reason, *answer.refusal.found, *answer.refusal.missing]
    return texts


def has_placeholder(answer: Answer) -> bool:
    """Whether a ``{cN}`` (or ``{<a claim's own id>}``) is anywhere a reader or scorer could see
    it."""
    pattern = _pattern(c.id for c in answer.claims)
    return any(pattern.search(t) for t in _texts(answer))


def fill_placeholders(answer: Answer, unsafe: Collection[str] = ()) -> tuple[Answer, list[str]]:
    """The answer with every placeholder filled from the claim's display, or removed with its
    claim. ``unsafe`` names claims whose display must not be shown (the grounding check found it
    different from the compiler's own result): they are treated as having none. Returns
    ``(answer, problems)``; ``problems`` names each placeholder that could not be filled (empty
    when every one was)."""
    if not has_placeholder(answer):
        return answer, []
    pattern = _pattern(c.id for c in answer.claims)
    follow_pattern = re.compile(pattern.pattern + FOLLOW)
    displays = {c.id: c.display for c in answer.claims if c.display and c.id not in unsafe}

    def unfillable(text: str) -> set[str]:
        return {m[1] for m in pattern.finditer(text) if m[1] not in displays}

    def fill(text: str) -> str:
        return follow_pattern.sub(
            lambda m: (
                adjusted(displays[m[1]], m["follow"], m["word"]) if m[1] in displays else m[0]
            ),
            text,
        )

    bad: set[str] = set()
    for text in _texts(answer):
        bad |= unfillable(text)
    problems = sorted(f"{{{i}}} has no display to show" for i in bad)

    # A claim that cannot be shown is removed, and so is its figure everywhere else; removing it
    # can leave another claim citing it, so repeat until nothing changes.
    removed: set[str] = set()
    while True:
        gone = {c.id for c in answer.claims if c.id in bad or c.id in removed or unfillable(c.text)}
        if gone == removed:
            break
        removed = gone
        for i in removed:
            displays.pop(i, None)
        for text in _texts(answer):
            bad |= unfillable(text)

    claims: list[Claim] = []
    kept_positions: list[int] = []
    for position, claim in enumerate(answer.claims, start=1):
        if claim.id in removed:
            continue
        claims.append(claim.model_copy(update={"text": fill(claim.text)}))
        kept_positions.append(position)

    markdown = fill(answer.answer_markdown)
    markdown = pattern.sub(NOT_COMPUTED, markdown)  # a placeholder no claim can fill
    if removed:
        markdown = _renumber(markdown, kept_positions)
    caveats = [fill(c) for c in answer.caveats if not unfillable(c)]
    if (removed or bad) and REMOVED_CAVEAT not in caveats:
        caveats.append(REMOVED_CAVEAT)

    refusal = answer.refusal
    if refusal is not None:
        refusal = refusal.model_copy(
            update={
                "reason": pattern.sub("", fill(refusal.reason)).strip(),
                "found": [pattern.sub("", fill(t)).strip() for t in refusal.found],
                "missing": [pattern.sub("", fill(t)).strip() for t in refusal.missing],
            }
        )
    elif not claims and answer.claims:  # every claim was removed: say so as a refusal
        refusal = Refusal(
            reason="The answer could not be completed from the material found.",
            missing=["a statement that can be shown with its figure"],
        )
    filled = answer.model_copy(
        update={
            "answer_markdown": markdown,
            "claims": claims,
            "caveats": caveats,
            "refusal": refusal,
        }
    )
    return filled, problems
