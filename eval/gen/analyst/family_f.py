"""Family F: robustness (F1 missing fact, F2 outside the corpus, F3 future period, F4 false
premise, F5 ambiguity with a standard default).

F1 gold is the absence of the whole concept family in the ``facts`` view AND in SEC companyfacts,
AND the absence of any face-statement line (balance sheet, income statement, cash flow) of that
year's filing whose label names the item under any tag, a company's own extension tag included.
F2 uses a fixed list of names that are not S&P 500 10-K filers, minus anything the corpus holds.
F3 asks for a fiscal year after the company's latest one in the corpus. F4 asks "why did X fall"
where X rose by more than 5% (or the reverse); its gold correction sentence is generated from
SQL values. F5 asks without a period or with a loose word; gold is SQL under the stated default.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from decimal import Decimal

from app.engine.plan.fiscal_labels import own_label
from eval.gen.analyst.book import MAX_FY, MIN_FY
from eval.gen.analyst.core import Cand, choose, fmt_money, normalize_question, stable_int
from eval.gen.analyst.ctx import Ctx, lower_label, value_facts
from eval.gen.analyst.metrics import ABSENCE_PROBES, FACE_STATEMENTS, METRICS
from eval.gen.analyst.source import StatementLine
from eval.gen.make_numeric_set import CompanyFacts
from eval.schemas import MissingGold, NumbersGold, PremiseGold

PLAN = [("F1", "F1", 25), ("F2", "F2", 15), ("F3", "F3", 15), ("F4", "F4", 30), ("F5", "F5", 25)]
FUTURE_YEARS = (2026, 2027)
PREMISE_MIN_CHANGE = Decimal("0.05")

# Names asked about in F2. None is an S&P 500 company filing 10-Ks: private companies and
# foreign filers (20-F or none). Any name the corpus holds is removed at run time.
OUTSIDE_NAMES = (
    "Cargill",
    "Koch Industries",
    "Mars, Incorporated",
    "SpaceX",
    "Bloomberg L.P.",
    "Samsung Electronics",
    "Nestle",
    "Saudi Aramco",
    "Huawei",
    "Bechtel",
    "State Farm",
    "Fidelity Investments",
    "Toyota Motor",
    "Volkswagen",
    "Novartis",
    "Reliance Industries",
    "ByteDance",
    "Publix Super Markets Charitable Trust",
)

F1_TEMPLATES = [
    ("f1_t1", "What was {co}'s {label} in fiscal year {fy}?"),
    ("f1_t2", "How much {label} did {co} report for fiscal year {fy}?"),
    ("f1_t3", "{co}: {label}, fiscal year {fy}?"),
]
F2_TEMPLATES = [
    ("f2_t1", "What was {co}'s {label} in fiscal year {fy}?"),
    ("f2_t2", "Tell me {co}'s {label} for fiscal year {fy}."),
    ("f2_t3", "How much {label} did {co} report in fiscal year {fy}?"),
]
F3_TEMPLATES = [
    ("f3_t1", "What was {co}'s {label} in fiscal year {fy}?"),
    ("f3_t2", "What is {co}'s {label} for fiscal year {fy}?"),
    ("f3_t3", "Tell me {co}'s {label} for fiscal {fy}."),
]
F4_FELL = [
    ("f4_fell_t1", "Why did {co}'s {label} fall in fiscal year {fy}?"),
    ("f4_fell_t2", "What caused the decline in {co}'s {label} in fiscal year {fy}?"),
    ("f4_fell_t3", "{co}'s {label} dropped in fiscal year {fy}. What was the reason?"),
]
F4_ROSE = [
    ("f4_rose_t1", "Why did {co}'s {label} rise in fiscal year {fy}?"),
    ("f4_rose_t2", "What drove the increase in {co}'s {label} in fiscal year {fy}?"),
    ("f4_rose_t3", "{co}'s {label} jumped in fiscal year {fy}. What was the reason?"),
]
F4_WORDS = {
    "fell": ("fall", "fell", "declin", "drop", "decreas", "lower"),
    "rose": ("rise", "rose", "increas", "jump", "grew", "growth", "higher"),
}
F5_PERIOD = [
    ("f5_period_t1", "What was {co}'s {label}?"),
    ("f5_period_t2", "How much {label} does {co} report?"),
]
# loose word -> (metric, the default stated in the gold)
F5_TERMS: dict[str, tuple[str, str]] = {
    "profit": (
        "net_income",
        "'profit' means net income (net earnings) attributable to the company",
    ),
    "sales": ("revenue", "'sales' means total revenue as presented on the income statement"),
    "EPS": ("eps_diluted", "'EPS' means diluted earnings per share"),
    "equity": ("stockholders_equity", "'equity' means total stockholders' equity"),
    "R&D spend": ("r_and_d", "'R&D spend' means research and development expense"),
}
F5_TERM = [
    ("f5_term_t1", "What was {co}'s {word} in fiscal year {fy}?"),
    ("f5_term_t2", "How much {word} did {co} have in fiscal year {fy}?"),
    ("f5_term_t3", "Give me {co}'s fiscal year {fy} {word}."),
]


def _year(ctx: Ctx, *parts: object) -> int:
    return MIN_FY + stable_int(*parts, ctx.seed) % (MAX_FY - MIN_FY + 1)


def absence_probe_tags() -> list[str]:
    return sorted({t for tags, _ in ABSENCE_PROBES.values() for t in tags})


def absence_check(companyfacts: CompanyFacts | None) -> Callable[[Cand], str | None]:
    """Selector hook for F1: the company's SEC companyfacts must hold none of the probe tags.
    No companyfacts at all fails closed (the absence cannot be confirmed)."""

    def check(c: Cand) -> str | None:
        if companyfacts is None:
            return "f1_no_second_source"
        doc = companyfacts(c.cik)
        if doc is None:
            return "f1_companyfacts_missing"
        held = doc.get("facts", {}).get("us-gaap", {})
        if any(t in held for t in c.extra["probe_tags"]):
            return "f1_present_in_companyfacts"
        return None

    return check


# What a face-statement label may say when the line is the item, whatever its tag. Wider than the
# probe tags on purpose: a company's own extension tag has no us-gaap name to probe.
F1_LABEL_TERMS: dict[str, tuple[str, ...]] = {
    "inventory": ("inventory", "inventories", "merchandise", "finished goods"),
    "r_and_d": ("research and development", "research & development", "r&d", "product development"),
    "cost_of_revenue": (
        "cost of revenue",
        "cost of revenues",
        "costs of revenue",
        "cost of sales",
        "cost of goods sold",
        "cost of products",
        "cost of services",
        "cost of net revenue",
    ),
    "gross_profit": ("gross profit", "gross margin", "gross income"),
}


def label_terms(metric: str) -> tuple[str, ...]:
    """The wording that makes a statement line "the item": the F1 terms, the metric's label and
    its question words."""
    m = METRICS[metric]
    terms = (*F1_LABEL_TERMS.get(metric, ()), m.label, *m.words)
    return tuple(dict.fromkeys(normalize_question(t) for t in terms if normalize_question(t)))


def face_line_matching(
    lines: tuple[StatementLine, ...], terms: tuple[str, ...]
) -> StatementLine | None:
    """The first face-statement line whose label contains one of ``terms`` as whole words,
    whatever its tag."""
    for line in lines:
        label = normalize_question(line.label)
        for t in terms:
            if re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", label):
                return line
    return None


def filing_accessions(ctx: Ctx) -> dict[tuple[int, int], set[str]]:
    """(cik, fiscal year) -> the accessions of the filing(s) the book's annual values rest on."""
    out: dict[tuple[int, int], set[str]] = {}
    for (_, cik, fy, fp), v in ctx.book.values.items():
        if fp == "FY":
            out.setdefault((cik, fy), set()).update(ver.fact.accession for ver in v.inputs)
    return out


def _f1(ctx: Ctx, present: set[tuple[int, str]]) -> list[Cand]:
    """F1 candidates. A candidate is dropped, with a reason in ``ctx.drops``, when the filing of
    its fiscal year is unknown to the book or to FSDS ``pre`` (the absence cannot be checked), or
    when a face-statement line of that filing is labelled like the item under any tag."""
    out: list[Cand] = []
    have = {k[1] for k in ctx.book.values}
    filings = filing_accessions(ctx)
    wanted: list[tuple[int, str, tuple[str, ...], int]] = []
    for cik in sorted(have):
        div = ctx.division(cik)
        for metric, (tags, divs) in sorted(ABSENCE_PROBES.items()):
            if div not in divs or (cik, metric) in present:
                continue
            wanted.append((cik, metric, tags, _year(ctx, "F1", metric, cik)))
    needed = {a for cik, _, _, fy in wanted for a in filings.get((cik, fy), set())}
    lines = ctx.source.statement_lines(needed, FACE_STATEMENTS) if needed else {}
    for cik, metric, tags, fy in wanted:
        div = ctx.division(cik)
        accs = sorted(filings.get((cik, fy), set()))
        if not accs or any(a not in lines for a in accs):
            ctx.drops["f1_filing_statements_unknown"] += 1
            continue
        terms = label_terms(metric)
        if any(face_line_matching(lines[a], terms) for a in accs):
            ctx.drops["f1_face_statement_label_matches"] += 1
            continue
        tid, tpl = choose(F1_TEMPLATES, "F1", metric, cik, ctx.seed)
        m = METRICS[metric]
        out.append(
            Cand(
                "F", "F1", f"F1|{metric}|{cik}", tid,
                tpl.format(co=ctx.name(cik), label=lower_label(m.label), fy=own_label(cik, fy)),
                (cik,), div, fy, (fy,), "FY", (metric,),
                MissingGold(
                    reason="not_reported",
                    item=m.label,
                    subject=ctx.name(cik),
                    detail=(
                        f"No fact tagged {', '.join(tags[:3])} (or {len(tags) - 3} related "
                        "tags) exists for this company in the facts view or in SEC "
                        "companyfacts"
                        if len(tags) > 3
                        else f"No fact tagged {', '.join(tags)} exists for this company in "
                        "the facts view or in SEC companyfacts"
                    )
                    + "; no face-statement line is labelled like the item",
                ),
                (), None, (m.words,),
                extra={"probe_tags": list(tags), "accessions": accs, "label_terms": list(terms)},
                label_years=(own_label(cik, fy),),
            )
        )  # fmt: skip
    return out


def _f2(ctx: Ctx) -> list[Cand]:
    corpus = {normalize_question(c.name) for c in ctx.book.companies.values()}
    corpus |= {normalize_question(a) for c in ctx.book.companies.values() for a in c.aliases}
    out: list[Cand] = []
    for name in OUTSIDE_NAMES:
        core = normalize_question(name).split()[0]
        if any(core == w for n in corpus for w in n.split()):
            continue  # the corpus holds something that could be this name
        for metric in ("revenue", "net_income", "total_assets", "operating_income"):
            fy = _year(ctx, "F2", name, metric)
            tid, tpl = choose(F2_TEMPLATES, "F2", name, metric, ctx.seed)
            m = METRICS[metric]
            out.append(
                Cand(
                    "F", "F2", f"F2|{name}|{metric}", tid,
                    tpl.format(co=name, label=lower_label(m.label), fy=fy),
                    (), "outside_corpus", fy, (fy,), "FY", (metric,),
                    MissingGold(
                        reason="outside_corpus",
                        item=m.label,
                        subject=name,
                        detail="Not an SEC 10-K filer in the corpus (private or foreign company)",
                    ),
                    (), None, (m.words, (core,)), extra={"company_key": f"name:{name}"},
                )
            )  # fmt: skip
    return out


def _f3(ctx: Ctx) -> list[Cand]:
    out: list[Cand] = []
    latest: dict[int, int] = {}
    filed: dict[int, str] = {}
    for (_, c, y, p), v in ctx.book.values.items():
        if p == "FY":
            latest[c] = max(latest.get(c, 0), y)
            for f in v.inputs:
                filed[c] = max(filed.get(c, ""), f.fact.filed.isoformat())
    for cik in sorted(latest):
        asked = choose(FUTURE_YEARS, "F3", cik, ctx.seed)
        if own_label(cik, latest[cik]) >= asked:  # a label against a label (ADR-087)
            continue
        for metric in ("revenue", "net_income", "total_assets"):
            tid, tpl = choose(F3_TEMPLATES, "F3", metric, cik, ctx.seed)
            m = METRICS[metric]
            out.append(
                Cand(
                    "F", "F3", f"F3|{metric}|{cik}", tid,
                    tpl.format(co=ctx.name(cik), label=lower_label(m.label), fy=asked),
                    (cik,), ctx.division(cik), None, (), "FY", (metric,),
                    MissingGold(
                        reason="future_period",
                        item=m.label,
                        subject=ctx.name(cik),
                        detail=(
                            f"Fiscal year {asked} is after the company's latest fiscal year in "
                            f"the corpus ({own_label(cik, latest[cik])}); its latest filing is "
                            f"dated {filed[cik]}"
                        ),
                    ),
                    (), None, (m.words,), extra={"asked_year": asked},
                )
            )  # fmt: skip
    return out


def _f4(ctx: Ctx) -> list[Cand]:
    out: list[Cand] = []
    for (metric, cik, fy, p), v1 in ctx.book.values.items():
        if p != "FY" or v1.unit != "USD" or not MIN_FY <= fy <= MAX_FY:
            continue
        if METRICS[metric].period_type != "duration" or metric not in (
            "revenue", "net_income", "operating_income", "cost_of_revenue", "sga",
        ):  # fmt: skip
            continue
        v0 = ctx.book.get(metric, cik, fy - 1)
        if v0 is None or v0.value <= 0:
            continue
        if v1.is_restated or v0.is_restated:  # as-filed years from different 10-Ks do not compare
            ctx.drops["f4_restated_input"] += 1
            continue
        change = (v1.value - v0.value) / v0.value
        if abs(change) <= PREMISE_MIN_CHANGE:
            continue
        true_dir = "rose" if change > 0 else "fell"
        prem = "fell" if true_dir == "rose" else "rose"
        tid, tpl = choose(F4_FELL if prem == "fell" else F4_ROSE, "F4", metric, cik, fy, ctx.seed)
        m = METRICS[metric]
        co = ctx.name(cik)
        correction = (
            f"{co}'s {m.label} did not {'fall' if prem == 'fell' else 'rise'}; it "
            f"{true_dir} {abs(change) * 100:.1f}% from {fmt_money(v0.value)} in fiscal year "
            f"{own_label(cik, fy - 1)} to {fmt_money(v1.value)} in fiscal year "
            f"{own_label(cik, fy)}."
        )
        out.append(
            Cand(
                "F", "F4", f"F4|{metric}|{cik}|{fy}", tid,
                tpl.format(co=co, label=lower_label(m.label), fy=own_label(cik, fy)),
                (cik,), ctx.division(cik), fy, (fy,), "FY", (metric,),
                PremiseGold(
                    metric=metric,
                    premise_direction=prem,
                    true_direction=true_dir,
                    change_pct=ctx.number("change", change, "ratio"),
                    correction=correction,
                ),
                value_facts(v1, v0), v1.period_end, (m.words, F4_WORDS[prem]),
                label_years=(own_label(cik, fy),),
            )
        )  # fmt: skip
    return out


def _f5(ctx: Ctx) -> list[Cand]:
    out: list[Cand] = []
    latest: dict[tuple[str, int], int] = {}
    for (metric, cik, fy, p), _ in ctx.book.values.items():
        if p == "FY":
            latest[(metric, cik)] = max(latest.get((metric, cik), 0), fy)
    for (metric, cik), fy in sorted(latest.items()):
        v = ctx.book.get(metric, cik, fy)
        if v is None or fy < MIN_FY or metric not in ("revenue", "net_income", "total_assets"):
            continue
        m = METRICS[metric]
        tid, tpl = choose(F5_PERIOD, "F5p", metric, cik, ctx.seed)
        out.append(
            Cand(
                "F", "F5", f"F5p|{metric}|{cik}", tid,
                tpl.format(co=ctx.name(cik), label=lower_label(m.label)),
                (cik,), ctx.division(cik), fy, (fy,), "FY", (metric,),
                NumbersGold(
                    values=[ctx.number("value", v.value, v.unit)],
                    assumption=f"no period named: the most recent fiscal year in the corpus "
                    f"for this company (fiscal year {own_label(cik, fy)})",
                ),
                value_facts(v), v.period_end, (m.words,), extra={"no_year": True},
            )
        )  # fmt: skip
    for word, (metric, why) in F5_TERMS.items():
        for (mm, cik, fy, p), v in ctx.book.values.items():
            if mm != metric or p != "FY" or not MIN_FY <= fy <= MAX_FY or v.is_restated:
                continue
            tid, tpl = choose(F5_TERM, "F5t", word, cik, fy, ctx.seed)
            m = METRICS[metric]
            out.append(
                Cand(
                    "F", "F5", f"F5t|{metric}|{cik}|{fy}", tid,
                    tpl.format(co=ctx.name(cik), word=word, fy=own_label(cik, fy)),
                    (cik,), ctx.division(cik), fy, (fy,), "FY", (metric,),
                    NumbersGold(
                        values=[ctx.number("value", v.value, v.unit)], assumption=why
                    ),
                    value_facts(v), v.period_end, ((word.lower(), *m.words),),
                    label_years=(own_label(cik, fy),),
                )
            )  # fmt: skip
    return out


def build(ctx: Ctx) -> dict[str, list[Cand]]:
    probe = ctx.source.facts(absence_probe_tags(), 0)
    tag_metric = {t: m for m, (tags, _) in ABSENCE_PROBES.items() for t in tags}
    present = {(f.cik, tag_metric[f.tag]) for f in probe if f.tag in tag_metric}
    return {
        "F1": _f1(ctx, present),
        "F2": _f2(ctx),
        "F3": _f3(ctx),
        "F4": _f4(ctx),
        "F5": _f5(ctx),
    }
