"""The two review sheets Shekar fills in, and the parsers ``promote_gold`` reads them with.

``review_text.md``: every family E item (60): question, cited passage, gold points, and a
decision line (accept, edit or reject). ``review_numeric.md``: 30 rows stratified across A to D:
the SQL value, the filing URL, the statement line to check and a verdict line (agree or
disagree), then a separate section of 5 F1 rows (missing fact: the claim to check is that the
face statements carry no line for the item under any label). The F1 section uses ``F1-n``
headings, so ``parse_numeric_sheet`` (the A to D check promotion counts) does not read it;
``parse_f1_sheet`` does. The sheets are plain markdown so they can be edited in any editor.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from eval.gen.analyst.core import Cand, stable_int
from eval.gen.analyst.family_e import TextDraft
from eval.gen.analyst.metrics import METRICS, STATEMENT_NAME
from eval.gen.analyst.source import FactSource
from eval.gen.analyst.totals import CURRENT_DEBT_PARTS
from eval.schemas import AnalystRow

NUMERIC_ROWS = 30
F1_ROWS = 5
NUMERIC_SUBTYPES = ("A1", "A2", "A3", "A4", "B1", "B2", "B3", "C1", "C2", "C3", "C4", "C5")
NUMERIC_SUBTYPES += ("D1", "D2", "D3")
MIN_AGREE = 28
TAG_INFO = {t: (m.name, m.stmt, m.label) for m in METRICS.values() for t in m.tags}
VERDICTS = ("agree", "disagree", "pending")
DECISIONS = ("accept", "edit", "reject", "pending")


def describe_gold(gold: Any) -> str:
    k = gold.kind
    if k == "numbers":
        return "; ".join(f"{n.label} = {n.value} {n.unit}" for n in gold.values)
    if k == "variants":
        return "; ".join(
            f"{v.label}{' (default)' if v.is_default else ''} = {v.number.value} {v.number.unit}"
            for v in gold.variants
        )
    if k == "trend":
        s = ", ".join(f"FY{p.fiscal_year}: {p.value}" for p in gold.series)
        return f"{s}; {gold.direction}, peak {gold.peak_year}, {gold.n_increases} increases"
    if k == "rank":
        return f"{gold.order}: " + " > ".join(f"{r.entity.name} ({r.value})" for r in gold.ranking)
    if k == "choice":
        return (
            f"{gold.extreme} {gold.criterion_metric}: {gold.chosen.name}; "
            f"{gold.answer_metric} = {gold.answer.value} {gold.answer.unit}"
        )
    return k


def pick_numeric_rows(
    rows: list[tuple[AnalystRow, Cand]], seed: int
) -> list[tuple[AnalystRow, Cand]]:
    """30 rows, stratified across A to D: two per subtype in seeded order, then fill."""
    by_sub: dict[str, list[tuple[AnalystRow, Cand]]] = {s: [] for s in NUMERIC_SUBTYPES}
    for r, c in rows:
        if r.subtype in by_sub and r.author == "generator":
            by_sub[r.subtype].append((r, c))
    for s in by_sub:
        by_sub[s].sort(key=lambda rc: stable_int("rn", rc[0].id, seed))
    out: list[tuple[AnalystRow, Cand]] = []
    for rnd in range(NUMERIC_ROWS):  # round-robin until 30 or exhausted
        for s in NUMERIC_SUBTYPES:
            if len(out) < NUMERIC_ROWS and rnd < len(by_sub[s]):
                out.append(by_sub[s][rnd])
        if len(out) >= NUMERIC_ROWS:
            break
    return out


def pick_f1_rows(rows: list[tuple[AnalystRow, Cand]], seed: int) -> list[tuple[AnalystRow, Cand]]:
    """Five generator F1 rows in seeded order, spread over distinct items first (inventory, R&D,
    cost of revenue, gross profit) so the check does not look at one concept five times."""
    f1 = [(r, c) for r, c in rows if r.subtype == "F1" and r.author == "generator"]
    f1.sort(key=lambda rc: stable_int("f1n", rc[0].id, seed))
    out: list[tuple[AnalystRow, Cand]] = []
    for distinct in (True, False):
        for r, c in f1:
            item = c.metrics[0]
            if (r, c) in out or (distinct and any(o[1].metrics[0] == item for o in out)):
                continue
            if len(out) < F1_ROWS:
                out.append((r, c))
    return out


BOUND_RE = re.compile(r"^- sha256 (\S+) ([0-9a-f]{64})$", re.M)


def bound_files(directory: Path) -> list[str]:
    """The draft files a numeric sheet is bound to: every family file present, splits and the
    summary."""
    from eval.schemas import ANALYST_SET_FILES

    names = [*ANALYST_SET_FILES.values(), "splits.json", "summary.json"]
    return [n for n in names if (directory / n).is_file()]


def compute_hashes(directory: Path) -> dict[str, str]:
    return {
        n: hashlib.sha256((directory / n).read_bytes()).hexdigest() for n in bound_files(directory)
    }


def hashes_header(hashes: dict[str, str]) -> list[str]:
    return [
        "Bound to these drafts (promotion recomputes them; regenerate the sheet if they differ):",
        *[f"- sha256 {n} {h}" for n, h in sorted(hashes.items())],
        "",
    ]


def parse_hashes(text: str) -> dict[str, str]:
    return {m.group(1): m.group(2) for m in BOUND_RE.finditer(text)}


def numeric_sheet(
    rows: list[tuple[AnalystRow, Cand]],
    source: FactSource,
    hashes: dict[str, str],
    f1_rows: list[tuple[AnalystRow, Cand]] | None = None,
) -> str:
    lines = [
        "# analyst_v2 numeric spot check (30 rows)",
        "",
        *hashes_header(hashes),
        "For each row open the filing and look at the statement line named below. Set the "
        "`Verdict:` line to `agree` if the line shows the SQL value (or the inputs that give it), "
        "else `disagree`. At least 28 of 30 must agree before promotion; disagreements go back "
        "for a generator fix, they are not edited away.",
        "",
    ]
    # a current-debt total can be several balance-sheet lines: show each with the filer's own label
    debt_accs = {f.accession for _, c in rows for f in c.facts if f.tag in CURRENT_DEBT_PARTS}
    filer_lines = source.statement_lines(debt_accs, ("BS",)) if debt_accs else {}
    for i, (row, cand) in enumerate(rows, start=1):
        lines += [f"### {i}. {row.id} ({row.subtype})", f"- Question: {row.question}"]
        lines.append(f"- SQL value: {describe_gold(row.gold)}")
        for f in cand.facts:
            metric, stmt, label = TAG_INFO.get(f.tag, (f.tag, "?", f.tag))
            if f.tag in CURRENT_DEBT_PARTS:
                stmt = "BS"
                label = next(
                    (ln.label for ln in filer_lines.get(f.accession, ()) if ln.tag == f.tag), label
                )
            lines.append(
                f'- Statement line: {STATEMENT_NAME.get(stmt, stmt)}, "{label}" ({f.tag}), '
                f"period ending {f.period_end}, filed {f.filed}, value {f.value}, "
                f"{source.filing_url(f.cik, f.accession)}"
            )
        lines += ["- Verdict: pending", ""]
    if f1_rows:
        lines += f1_section(f1_rows, source)
    return "\n".join(lines) + "\n"


def f1_section(f1_rows: list[tuple[AnalystRow, Cand]], source: FactSource) -> list[str]:
    """The F1 rows of the numeric sheet: the gold says the item is not reported, so what is
    checked is that no face-statement line carries it, under any label or tag."""
    lines = [
        f"## F1 missing-fact check ({len(f1_rows)} rows)",
        "",
        "The gold for these rows is that the filing does not report the item. Open the filing and "
        "read the balance sheet, the income statement and the cash flow statement. Set the "
        "`Verdict:` line to `agree` if no line on any of them is the item (under any label, "
        "including a line that uses the company's own tag), else `disagree`. Every F1 row should "
        "agree; a disagreement means the generator's absence rule has a hole and goes back for a "
        "fix.",
        "",
    ]
    for i, (row, cand) in enumerate(f1_rows, start=1):
        item = METRICS[cand.metrics[0]].label
        urls = ", ".join(source.filing_url(cand.cik, a) for a in cand.extra.get("accessions", []))
        lines += [
            f"### F1-{i}. {row.id} (F1)",
            f"- Question: {row.question}",
            f"- Gold: not reported ({row.gold.detail})",
            f"- Filing: fiscal year {cand.primary_fy}, {urls or 'URL not on record'}",
            f'- Statement line to look for: "{item}" or a line worded like '
            f"{', '.join(repr(t) for t in cand.extra.get('label_terms', [])[:6])}",
            "- Verdict: pending",
            "",
        ]
    return lines


def parse_f1_sheet(text: str) -> list[NumericVerdict]:
    """The verdicts of the F1 section (``### F1-n. <id>`` headings)."""
    out: list[NumericVerdict] = []
    cur: str | None = None
    for line in text.splitlines():
        if m := re.match(r"^### F1-\d+\. (\S+)", line):
            cur = m.group(1)
        elif cur and (m := re.match(r"^- Verdict:\s*(\w+)", line)):
            v = m.group(1).lower()
            if v not in VERDICTS:
                raise ValueError(f"{cur}: verdict {v!r} is not one of {VERDICTS}")
            out.append(NumericVerdict(cur, v))
            cur = None
    return out


@dataclass(frozen=True)
class NumericVerdict:
    id: str
    verdict: str


def parse_numeric_sheet(text: str) -> list[NumericVerdict]:
    out: list[NumericVerdict] = []
    cur: str | None = None
    for line in text.splitlines():
        if m := re.match(r"^### \d+\. (\S+)", line):
            cur = m.group(1)
        elif cur and (m := re.match(r"^- Verdict:\s*(\w+)", line)):
            v = m.group(1).lower()
            if v not in VERDICTS:
                raise ValueError(f"{cur}: verdict {v!r} is not one of {VERDICTS}")
            out.append(NumericVerdict(cur, v))
            cur = None
    return out


def text_sheet(items: list[tuple[AnalystRow, TextDraft]]) -> str:
    lines = [
        "# analyst_v2 text review (family E)",
        "",
        "For each item check every gold point against the cited passage. Set `Decision:` to "
        "`accept`, `edit` (change the Question or the points below, then set edit) or `reject` "
        "(the item is dropped). Nothing is gold until you promote it.",
        "",
    ]
    for i, (row, d) in enumerate(items, start=1):
        lines += [f"### {i}. {row.id} ({row.subtype})", f"Question: {row.question}"]
        if d.gold.change is not None:
            lines.append(f"SQL change: {d.gold.change.value} (fraction, from the facts view)")
        lines.append("Passage:")
        for ch in d.source_chunks:
            lines.append(f"> [{ch['chunk_id']}]")
            lines += [f"> {p}" for p in ch["text"].splitlines() if p.strip()]
        lines.append("Gold points:")
        lines += [f"- {p}" for p in d.gold.gold_points]
        lines.append(f"Draft note: usable={d.usable}; {d.note}".rstrip("; "))
        lines += ["Decision: pending", ""]
    return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class TextDecision:
    id: str
    decision: str
    question: str
    points: list[str]


def parse_text_sheet(text: str) -> list[TextDecision]:
    out: list[TextDecision] = []
    cur: dict[str, Any] | None = None
    in_points = False
    for line in text.splitlines():
        if m := re.match(r"^### \d+\. (\S+)", line):
            cur = {"id": m.group(1), "question": "", "points": []}
            in_points = False
        elif cur is None:
            continue
        elif line.startswith("Question:"):
            cur["question"] = line.removeprefix("Question:").strip()
        elif line.startswith("Gold points:"):
            in_points = True
        elif in_points and line.startswith("- "):
            cur["points"].append(line[2:].strip())
        elif line.startswith("Draft note:") or line.startswith("Decision:"):
            in_points = False
            if line.startswith("Decision:"):
                d = line.removeprefix("Decision:").strip().lower().split()[0]
                if d not in DECISIONS:
                    raise ValueError(f"{cur['id']}: decision {d!r} is not one of {DECISIONS}")
                out.append(TextDecision(cur["id"], d, cur["question"], cur["points"]))
                cur = None
    return out
