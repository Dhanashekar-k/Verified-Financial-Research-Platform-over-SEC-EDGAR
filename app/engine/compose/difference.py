"""A cross-company difference is read as a direction and a size, written by code.

The compiler's ``difference`` is ``value(cik) - value(compare_cik)`` (05 4.5), so half of them are
negative, and a writer handed the signed figure writes "A minus B is -$90.7 million". Code writes
"A was $90.7 million lower than B on interest expense for FY2023." as the claim's text, and puts
that sentence in the answer. The claim's ``value``, ``display`` and provenance stay the signed
result, so they still re-execute.

Code does not edit the writer's prose. A sentence is replaced only when every word in it is plain
difference wording, a company's name or the metric's name (``_is_bare``). Any other sentence, and
any table row, stays as written; when it shows a negative figure or "minus", or says no direction,
the code's sentence is added after the answer. So nothing the writer said is lost or turned round.

The writer's prompt is not touched. This runs while the writer's ``{c3}`` placeholders are still
in the text, before ``fill_placeholders``.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from functools import cache

from app.engine.answer import Answer, Claim, ExprProvenance
from app.engine.compose.fill import result_aliases, sentences
from app.engine.compose.format import display_unit_of, format_value
from app.engine.plan.catalog import MetricDef, load_catalog
from app.engine.plan.fiscal_labels import own_label
from app.engine.plan.schema import NumericResult

_COMPARES = re.compile(
    r"(?i)\b(?:higher|lower|more|less|larger|smaller|greater|fewer|bigger|above|below|exceed\w*)\b"
)
_MINUS = re.compile(r"(?i)\bminus\b")
_MARKER = re.compile(r"\[\d+\]")
_LEAD = re.compile(r"\s*(?:(?:[-*+]|\d+[.)])\s+)?")  # a list marker stays in front of the line
_YEAR = re.compile(r"\b(?:Q[1-4]\s+)?(?:FY\s?)?(?:19|20)\d{2}\b")
# Every word a sentence may hold and still say nothing but the difference.
_PLAIN = frozenset(
    """a an the this that these their its difference gap between two both them companies company
    is was equals equal comes came to of in on for at as and minus fiscal year fy end ended amount
    figure usd million billion thousand percentage point points
    inc corp corporation co ltd limited plc nv llc holdings""".split()
)


@cache
def _catalog() -> Mapping[str, MetricDef]:
    return load_catalog()


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", re.sub(r"['’]s\b", "", text.lower()))


def _metric_label(metric: str) -> str:
    definition = _catalog().get(metric)
    label = (definition.label if definition else None) or metric.replace("_", " ")
    # "Interest expense" reads mid-sentence in lower case; "EPS" and "R&D" keep their capitals
    return label[0].lower() + label[1:] if label[1:2].islower() else label


def magnitude(r: NumericResult) -> str:
    """The size of a difference, in the result's own display unit and without its sign."""
    return format_value(abs(r.value), r.unit, display_unit_of(r))


def comparison_sentence(r: NumericResult, names: Mapping[int, str]) -> str:
    assert r.compare_cik is not None
    first = names.get(r.cik, f"CIK {r.cik}")
    second = names.get(r.compare_cik, f"CIK {r.compare_cik}")
    year = own_label(r.cik, r.fiscal_year)
    period = f"FY{year}" if r.fiscal_period == "FY" else f"{r.fiscal_period} FY{year}"
    subject = f"on {_metric_label(r.metric)} for {period}"
    if r.value == 0:
        return f"{first} and {second} were the same {subject}."
    word = "higher" if r.value > 0 else "lower"
    return f"{first} was {magnitude(r)} {word} than {second} {subject}."


def _mentions(claim: Claim, ids: Sequence[str], displays: Counter[str]) -> re.Pattern[str]:
    """Where the difference is stated: its placeholder, or its figure typed out. A typed figure
    counts only when no other claim shows the same one, and only where it stands alone ("$0" is
    not found inside "$0.45", nor "5.0%" inside "15.0%")."""
    found = [re.escape(f"{{{i}}}") for i in ids]
    if claim.display and displays[claim.display] == 1:
        found.append(r"(?<![\d.,\-])" + re.escape(claim.display) + r"(?!\d|[.,]\d)")
    return re.compile("|".join(found))


def _is_bare(text: str, mention: re.Pattern[str], r: NumericResult, names: Sequence[str]) -> bool:
    """Whether ``text`` says the difference and nothing else."""
    rest = _YEAR.sub(" ", _MARKER.sub(" ", mention.sub(" ", text)))
    if re.search(r"\d", rest):
        return False
    definition = _catalog().get(r.metric)
    synonyms = definition.synonyms if definition else []
    allowed = set(_PLAIN)
    for phrase in (_metric_label(r.metric), r.metric.replace("_", " "), *synonyms, *names):
        allowed.update(_words(phrase))
    return all(w in allowed for w in _words(rest))


def _cited(sentence: str, markers: Sequence[str]) -> str:
    return f"{sentence[:-1]} {''.join(dict.fromkeys(markers))}."


def _reworded(
    markdown: str,
    mention: re.Pattern[str],
    r: NumericResult,
    names: Sequence[str],
    sentence: str,
    marker: str,
) -> tuple[str, str | None]:
    """``(markdown, the sentence still to be added)`` for one difference. The first bare sentence
    becomes ``sentence`` and a later bare one, which only repeats it, goes."""
    replaced = False
    unclear = False
    lines: list[str] = []
    for line in markdown.split("\n"):
        if not mention.search(line):
            lines.append(line)
            continue
        if line.lstrip().startswith("|"):  # a table row is left whole
            unclear = unclear or r.value < 0 or not _COMPARES.search(line)
            lines.append(line)
            continue
        lead = _LEAD.match(line)
        prefix = lead[0] if lead else ""
        out = ""
        for text, sep in sentences(line[len(prefix) :]):
            if not mention.search(text):
                out += text + sep
            elif _is_bare(text, mention, r, names):
                if not replaced:
                    out += _cited(sentence, [*_MARKER.findall(text), marker]) + sep
                    replaced = True
            else:
                unclear = unclear or (
                    r.value < 0 or bool(_MINUS.search(text)) or not _COMPARES.search(text)
                )
                out += text + sep
        if out.strip():
            lines.append(prefix + out.rstrip())
    add = _cited(sentence, [marker]) if unclear and not replaced else None
    return "\n".join(lines), add


def word_differences(
    answer: Answer,
    results: Sequence[NumericResult],
    names: Mapping[int, str],
    unsafe: Collection[str] = (),
) -> Answer:
    """``answer`` with every claim of a ``difference`` result said as a comparison. ``unsafe``
    claims (``fill_placeholders`` removes them) are left alone."""
    by_prov = {
        (r.expr, tuple(sorted(r.fact_ids))): r for r in results if r.operation == "difference"
    }
    if not by_prov:
        return answer
    aliases = result_aliases(answer, results)
    displays = Counter(c.display for c in answer.claims if c.display)
    claims: list[Claim] = list(answer.claims)
    markdown = answer.answer_markdown
    added: list[str] = []
    for position, claim in enumerate(answer.claims, start=1):
        prov = claim.provenance
        if claim.id in unsafe or not isinstance(prov, ExprProvenance):
            continue
        r = by_prov.get((prov.expr, tuple(sorted(prov.fact_ids))))
        if r is None:
            continue
        sentence = comparison_sentence(r, names)
        ids = [claim.id, *(a for a, target in aliases.items() if target == claim.id)]
        said = [names.get(c, "") for c in (r.cik, r.compare_cik) if c is not None]
        markdown, add = _reworded(
            markdown, _mentions(claim, ids, displays), r, said, sentence, f"[{position}]"
        )
        if add:
            added.append(add)
        claims[position - 1] = claim.model_copy(update={"text": sentence})
    if added:
        last = markdown.rstrip().rsplit("\n", 1)[-1].lstrip()
        inline = last.endswith((".", "!", "?")) and not last.startswith(("|", "-", "*", "+"))
        gap = " " if inline else "\n\n"
        markdown = markdown.rstrip() + gap + " ".join(added)
    return answer.model_copy(update={"answer_markdown": markdown, "claims": claims})
