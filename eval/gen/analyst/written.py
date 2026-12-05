"""Questions written by a person (the analyst, Shekar): one per line, gold by the same SQL.

A deterministic, alias-based matcher (no LLM) maps each line to a company, a metric or ratio, a
fiscal year and a supported shape. Anything it cannot map with certainty goes to ``unmapped.txt``
with the reason; it is never guessed. A mapped question keeps the author's exact words and is
held in the test split (``author`` is ``analyst`` or ``shekar``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from pathlib import Path

from eval.gen.analyst import family_a, family_b, family_c, family_d
from eval.gen.analyst.book import MAX_FY, MIN_FY, restated_pair
from eval.gen.analyst.core import Cand, normalize_question
from eval.gen.analyst.ctx import Ctx
from eval.gen.analyst.metrics import METRICS, RATIOS

AUTHORS = {"analyst_written.txt": "analyst", "author_written.txt": "shekar"}
CAGR_RE = re.compile(r"\b(cagr|compound annual|annuali[sz]ed growth)\b")
CHANGE_RE = re.compile(
    r"\b(change|changed|grow|grew|growth|increase|increased|decrease|decreased|"
    r"year over year|yoy)\b"
)
RANK_RE = re.compile(r"\b(rank|order|ranking)\b")
ASC_RE = re.compile(r"\b(lowest to highest|ascending|smallest first|least to most)\b")
COMPARE_RE = re.compile(r"\b(higher|larger|more|greater|bigger|compare|versus|vs)\b")
YEAR_RE = re.compile(r"\b(?:fy\s?)?(20[12]\d)\b|\bfy\s?(\d\d)\b", re.IGNORECASE)


@dataclass(frozen=True)
class WrittenQuestion:
    text: str
    author: str
    line: int


@dataclass
class MappedWritten:
    cand: Cand
    written: WrittenQuestion


def read_lines(path: Path, author: str) -> list[WrittenQuestion]:
    if not path.exists():
        return []
    out = []
    for i, line in enumerate(path.read_text().splitlines(), start=1):
        t = line.strip()
        if t and not t.startswith("#"):
            out.append(WrittenQuestion(t, author, i))
    return out


def _companies(ctx: Ctx, text: str) -> tuple[list[int], str | None]:
    """CIKs named in the text, in order of appearance, or the reason there is no clean answer."""
    index: dict[str, set[int]] = {}
    for cik in ctx.book.companies:
        for a in ctx.entity(cik).aliases:
            if len(a) >= 3:
                index.setdefault(a, set()).add(cik)
    found: list[tuple[int, int, str, set[int]]] = []
    for alias, ciks in index.items():
        for m in re.finditer(rf"(?<![A-Za-z0-9]){re.escape(alias)}(?![A-Za-z0-9])", text, re.I):
            if m.group(0)[0].isupper():  # a name is capitalised; "target" the verb is not
                found.append((m.start(), m.end(), alias, ciks))
    found.sort(key=lambda f: (f[0], -(f[1] - f[0])))
    kept: list[tuple[int, int, str, set[int]]] = []
    for f in found:
        if kept and f[0] < kept[-1][1]:
            continue  # inside a longer match
        kept.append(f)
    if any(len(f[3]) > 1 for f in kept):
        return [], "ambiguous_company"
    ciks: list[int] = []
    for f in kept:
        (cik,) = f[3]
        if cik not in ciks:
            ciks.append(cik)
    return ciks, None


def _years(text: str) -> list[int]:
    out: set[int] = set()
    for a, b in YEAR_RE.findall(text):
        out.add(int(a) if a else 2000 + int(b))
    return sorted(y for y in out if MIN_FY - 1 <= y <= MAX_FY)


def _metric(norm: str) -> tuple[str | None, str | None]:
    """(name, reason): the one metric or ratio the text names, using longest aliases."""
    spans: list[tuple[int, int, str]] = []
    table = [(a, n) for n, m in METRICS.items() for a in m.aliases]
    table += [(a, n) for n, r in RATIOS.items() for a in (r.label, *r.aliases)]
    for alias, name in table:
        for m in re.finditer(rf"\b{re.escape(normalize_question(alias))}\b", norm):
            spans.append((m.start(), m.end(), name))
    spans.sort(key=lambda s: (s[0], -(s[1] - s[0])))
    kept: list[tuple[int, int, str]] = []
    for s in spans:
        if kept and s[0] < kept[-1][1]:
            continue
        kept.append(s)
    names = {s[2] for s in kept}
    if not names:
        return None, "no_metric"
    if len(names) > 1:
        return None, "several_metrics"
    return names.pop(), None


def match(ctx: Ctx, w: WrittenQuestion) -> Cand | str:
    """The ``Cand`` for one written question, or the reason it is unmapped."""
    norm = normalize_question(w.text)
    ciks, why = _companies(ctx, w.text)
    if why:
        return why
    if not ciks:
        return "no_company"
    metric, why = _metric(norm)
    if metric is None:
        return why or "no_metric"
    years = _years(w.text)
    if not years:
        return "no_fiscal_year"
    base = METRICS.get(metric)
    cand: Cand | None = None
    if metric in RATIOS:
        if len(ciks) == 1 and len(years) == 1 and MIN_FY <= years[0] <= MAX_FY:
            cand = family_c._cand(ctx, RATIOS[metric], ciks[0], years[0], stated=False)
        shape = "ratio"
    elif base is None or base.unit != "USD":
        return "unsupported_metric_unit"
    elif CAGR_RE.search(norm):
        shape = "cagr"
        if len(ciks) == 1 and len(years) == 2 and 3 <= years[1] - years[0] <= 5:
            cand = family_b._cagr(
                ctx,
                metric,
                ciks[0],
                years[1],
                years[1] - years[0],
                set(ctx.book.years(metric, ciks[0])),
            )
    elif len(ciks) == 1 and CHANGE_RE.search(norm) and len(years) in (1, 2):
        shape = "change"
        if len(years) == 1 or years[1] - years[0] == 1:
            cand = family_b.b1_cand(ctx, metric, ciks[0], years[-1])
    elif len(ciks) >= 3 and RANK_RE.search(norm) and len(years) == 1:
        shape = "rank"
        vals = [ctx.book.get(metric, c, years[0]) for c in ciks]
        if all(v is not None for v in vals):
            order = "ascending" if ASC_RE.search(norm) else "descending"
            cand = family_d.rank_cand(ctx, [v for v in vals if v is not None], order)
    elif len(ciks) == 2 and COMPARE_RE.search(norm) and len(years) == 1:
        shape = "pair"
        a, b = ctx.book.get(metric, ciks[0], years[0]), ctx.book.get(metric, ciks[1], years[0])
        if a is not None and b is not None:
            cand = family_d.pair_cand(ctx, a, b)
    elif len(ciks) == 1 and len(years) == 1 and MIN_FY <= years[0] <= MAX_FY:
        shape = "lookup"
        v = ctx.book.get(metric, ciks[0], years[0])
        if v is not None and restated_pair(ctx.book, v) is None and not v.is_restated:
            cand = family_a._cand(ctx, "A1", family_a.A1_TEMPLATES, v, [("value", v.value)])
    else:
        return "no_supported_shape"
    if cand is None:
        return f"no_gold_for_{shape}"
    return replace(
        cand,
        question=w.text,
        template_id=f"written_{w.author}",
        author=w.author,
        must_keep=(),
        uid=f"W|{w.author}|{cand.uid}",
    )


def map_all(
    ctx: Ctx, lines: list[WrittenQuestion]
) -> tuple[list[MappedWritten], list[tuple[WrittenQuestion, str]]]:
    mapped: list[MappedWritten] = []
    unmapped: list[tuple[WrittenQuestion, str]] = []
    for w in lines:
        got = match(ctx, w)
        if isinstance(got, str):
            unmapped.append((w, got))
        else:
            mapped.append(MappedWritten(got, w))
    return mapped, unmapped


def unmapped_text(unmapped: list[tuple[WrittenQuestion, str]]) -> str:
    """The file for the user: where each unmapped question is and why, never a guess."""
    head = "# Questions the matcher could not map to a company, metric, year and shape.\n"
    head += (
        "# They are NOT in analyst_v2. Reword (name the company, the metric, the year) or drop.\n"
    )
    return head + "".join(f"{w.author}:{w.line}\t{why}\t{w.text}\n" for w, why in unmapped)
