"""Every ``{cN}`` placeholder is gone before an ``Answer`` leaves the engine.

Since Track L the same holds for any ``{letters digits}`` token (``STRAY``). The writer is asked
for a claim's id, but sometimes writes the id of a NUMERIC RESULTS entry (``{r1}``): such a token is
filled from the claim that copies that result (``result_aliases``), and a token nothing can fill
costs its sentence (and the claims and caveats that carry it) plus a caveat, so it is never shown.

The composer writes ``{<claim id>}`` where a figure belongs (``composer.py`` rule 2). Code filled
a calc claim's own (``calc.resolve_calcs``); this module does the same for every other claim
kind, with the claim's ``display``, in ``answer_markdown``, in every claim text and in the
caveats. A placeholder that cannot be filled (the claim has no display, the display is one the
grounding check found different from the compiler's result, or no claim has that id) is not
shown: the claims that cite it are removed with their ``[n]`` markers, the sentence it stood in is
dropped, and a caveat says a statement was removed. A removed claim's own figure is never shown
either. The same holds for the "(not computed)" mark the calculator leaves where it removed a
claim: its sentence is dropped and the caveat stays.

It is idempotent and runs twice: after the calcs (so the verifier sees the figure in the text) and
as the last step of the engine (so nothing the verifier's renderer wrote can leak one). The API's
response assembly calls it too.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping, Sequence

from app.engine.answer import Answer, Claim, ExprProvenance, Refusal
from app.engine.compose.calc import NOT_COMPUTED, _renumber
from app.engine.compose.format import format_result
from app.engine.compose.place import FOLLOW, adjusted
from app.engine.plan.schema import NumericResult

PLACEHOLDER = re.compile(r"\{(c\d+)\}")  # the writer's own ids; others are added per answer
REMOVED_CAVEAT = "A statement in the draft answer could not be completed and was removed."
# Any token of the shape the composer uses for an id: a letter run, digits, in braces. No such
# token may be in a rendered answer (a scorer that reads claim values must treat one as wrong).
STRAY = re.compile(r"\{[A-Za-z]+\d+\}")
# What the reader never sees: such a token, or the calculator's "(not computed)" mark. The scorers'
# rule (``has_stray``) is about tokens only and is not widened here.
_UNFINISHED = re.compile(STRAY.pattern + "|" + re.escape(NOT_COMPUTED))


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
    return any(pattern.search(t) or STRAY.search(t) for t in _texts(answer))


def has_stray(answer: Answer) -> bool:
    """Whether any ``{letters digits}`` token is in a text a reader or a scorer could see."""
    return any(STRAY.search(t) for t in _texts(answer))


def result_aliases(answer: Answer, results: Sequence[NumericResult]) -> dict[str, str]:
    """``{"r1": "c3", ...}``: the id the writer sees for NUMERIC RESULTS entry N (``rN``, in the
    order ``build_messages`` numbers them) and the claim that copies that result (same ``expr``
    and fact ids, the match the grounding check makes). A result no claim copies has no alias."""
    by_prov = {(r.expr, tuple(sorted(r.fact_ids))): i for i, r in enumerate(results, start=1)}
    out: dict[str, str] = {}
    for claim in answer.claims:
        prov = claim.provenance
        if isinstance(prov, ExprProvenance):
            i = by_prov.get((prov.expr, tuple(sorted(prov.fact_ids))))
            if i is not None:
                out.setdefault(f"r{i}", claim.id)
    return out


def copy_figures(answer: Answer, results: Sequence[NumericResult]) -> Answer:
    """A claim that cites a numeric result but left its figure empty gets the compiler's ``value``,
    ``display`` and unit. Only what is empty is filled: a figure the writer gave stays as it is for
    the grounding check to judge, and no display is put beside a value that is not the result's."""
    by_prov = {(r.expr, tuple(sorted(r.fact_ids))): r for r in results}
    claims: list[Claim] = []
    for claim in answer.claims:
        prov = claim.provenance
        r = (
            by_prov.get((prov.expr, tuple(sorted(prov.fact_ids))))
            if isinstance(prov, ExprProvenance)
            else None
        )
        update: dict[str, object] = {}
        if r is not None and claim.value in (None, r.value):
            if claim.value is None:
                update["value"] = r.value
            if not claim.display:
                update["display"] = format_result(r)
            if not claim.unit:
                update["unit"] = r.unit
        claims.append(claim.model_copy(update=update) if update else claim)
    return answer.model_copy(update={"claims": claims})


_BOUNDARY = re.compile(r"(?<=[.!?;])(\s+)")
_ABBREVIATION = re.compile(  # a lone capital is an initial: "A. O. Smith", "J. M. Smucker"
    r"\b(?:Inc|Corp|Co|Ltd|Plc|LLC|L\.P|N\.V|S\.A|U\.S|No|vs|St|Mr|Ms|Dr|(?<![-&])[A-Z])\.$"
)
_CITE = re.compile(r"\[(\d+)\]")


def sentences(line: str) -> list[tuple[str, str]]:
    """``(sentence, the whitespace after it)`` pairs of one line. A full stop after a company
    suffix, an initial or ``U.S.`` does not end a sentence; a semicolon does (rankings are one long
    line)."""
    pieces = _BOUNDARY.split(line)
    out: list[tuple[str, str]] = []
    i = 0
    while i < len(pieces):
        sentence = pieces[i]
        sep = pieces[i + 1] if i + 1 < len(pieces) else ""
        while sep and _ABBREVIATION.search(sentence) and i + 2 < len(pieces):
            sentence += sep + pieces[i + 2]
            sep = pieces[i + 3] if i + 3 < len(pieces) else ""
            i += 2
        out.append((sentence, sep))
        i += 2
    return out


def _drop_sentences(text: str, removed: Collection[int] = ()) -> str:
    """``text`` without the sentences that hold an unfinished mark or cite a removed claim. The
    unit is a sentence, and a line (a bullet, a table row) is its own unit; line breaks stay."""
    lines: list[str] = []
    for line in text.split("\n"):
        kept = "".join(
            s + sep
            for s, sep in sentences(line)
            if not _UNFINISHED.search(s) and not any(int(m) in removed for m in _CITE.findall(s))
        ).rstrip()
        if kept or not line.strip():
            lines.append(kept)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _unfinished(answer: Answer) -> bool:
    """Whether a text holds a mark no reader may see: a stray token, or "(not computed)"."""
    return any(_UNFINISHED.search(t) for t in _texts(answer))


def _drop_stray(answer: Answer) -> tuple[Answer, list[str]]:
    """The last guard: nothing with a stray token or "(not computed)" is shown. A claim whose text
    holds one is removed with its ``[n]`` marker, a sentence, caveat or refusal line that holds one
    is dropped, and a caveat says a statement was removed."""
    if not _unfinished(answer):
        return answer, []
    problems = sorted(
        {
            f"{m} has no claim to fill it" if m != NOT_COMPUTED else f"{m} was left in the text"
            for t in _texts(answer)
            for m in _UNFINISHED.findall(t)
        }
    )
    claims: list[Claim] = []
    positions: list[int] = []
    removed: set[int] = set()
    for position, claim in enumerate(answer.claims, start=1):
        if _UNFINISHED.search(claim.text):
            removed.add(position)
        else:
            claims.append(claim)
            positions.append(position)
    markdown = _drop_sentences(answer.answer_markdown, removed)
    if len(claims) != len(answer.claims):
        markdown = _renumber(markdown, positions)
    caveats = [c for c in answer.caveats if not _UNFINISHED.search(c)]
    if REMOVED_CAVEAT not in caveats:
        caveats.append(REMOVED_CAVEAT)
    refusal = answer.refusal
    if refusal is not None:
        refusal = refusal.model_copy(
            update={
                "reason": _drop_sentences(refusal.reason)
                or "The answer could not be completed from the material found.",
                "found": [t for t in refusal.found if not _UNFINISHED.search(t)],
                "missing": [t for t in refusal.missing if not _UNFINISHED.search(t)],
            }
        )
    elif not claims and (answer.claims or not markdown):
        refusal = Refusal(
            reason="The answer could not be completed from the material found.",
            missing=["a statement that can be shown with its figure"],
        )
    if not markdown:
        # nothing of the prose survived: show what is left, a refusal's reason or the claims
        markdown = (
            refusal.reason
            if refusal is not None
            else " ".join(f"{c.text} [{i}]" for i, c in enumerate(claims, start=1))
        )
    return (
        answer.model_copy(
            update={
                "answer_markdown": markdown,
                "claims": claims,
                "caveats": caveats,
                "refusal": refusal,
            }
        ),
        problems,
    )


def fill_placeholders(
    answer: Answer,
    unsafe: Collection[str] = (),
    aliases: Mapping[str, str] | None = None,
) -> tuple[Answer, list[str]]:
    """The answer with every placeholder filled from the claim's display, or removed with its
    claim. ``unsafe`` names claims whose display must not be shown (the grounding check found it
    different from the compiler's own result): they are treated as having none. Returns
    ``(answer, problems)``; ``problems`` names each placeholder that could not be filled (empty
    when every one was). ``aliases`` maps a result id the writer used (``r1``) to the claim that
    copies that result (``result_aliases``); it is filled with that claim's display. What is still
    a ``{letters digits}`` token at the end, and any "(not computed)" the calculator or this
    function left, is dropped with its sentence (``_drop_stray``)."""
    if not has_placeholder(answer):
        return _drop_stray(answer)
    displays = {c.id: c.display for c in answer.claims if c.display and c.id not in unsafe}
    alias_of = {a: t for a, t in (aliases or {}).items() if t in displays}
    displays.update({a: displays[t] for a, t in alias_of.items()})
    pattern = _pattern([*(c.id for c in answer.claims), *alias_of])
    follow_pattern = re.compile(pattern.pattern + FOLLOW)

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
            for alias, target in alias_of.items():
                if target == i:
                    displays.pop(alias, None)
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
    filled, stray = _drop_stray(filled)
    if not any(NOT_COMPUTED in t for t in _texts(answer)):
        stray = [s for s in stray if NOT_COMPUTED not in s]  # the mark this function wrote itself
    return filled, sorted({*problems, *stray})
