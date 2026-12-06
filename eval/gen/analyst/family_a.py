"""Family A: lookup and period mechanics (A1 as filed, A2 restated, A3 quarters, A4 traps)."""

from __future__ import annotations

from app.engine.plan.fiscal_labels import own_label
from eval.gen.analyst.book import MAX_FY, MIN_FY, ValueBook, restated_pair
from eval.gen.analyst.core import Cand, choose, month_year
from eval.gen.analyst.ctx import Ctx, lower_label, value_facts, when
from eval.gen.analyst.metrics import METRICS
from eval.gen.make_numeric_set import Value
from eval.schemas import NumbersGold

# (pool, subtype, n). A3 splits 15 discrete quarters and 15 derived Q4s.
PLAN = [("A1", "A1", 30), ("A2", "A2", 25), ("A3d", "A3", 15), ("A3q4", "A3", 15), ("A4", "A4", 25)]

A1_TEMPLATES = [
    ("a1_t1", "What was {co}'s {label} {when}?"),
    ("a1_t2", "Can you give me {co}'s {label} {when}?"),
    ("a1_t3", "Tell me {co}'s {label} {when}, as originally reported."),
    ("a1_t4", "{co}: {label}, {when}?"),
]
A2_TEMPLATES = [
    (
        "a2_t1",
        "What was {co}'s {label} {when} as originally reported, and what is the latest "
        "restated figure?",
    ),
    (
        "a2_t2",
        "{co} restated its {label} {when}. What was the originally reported value and what "
        "is the most recent value?",
    ),
    (
        "a2_t3",
        "Give me both versions of {co}'s {label} {when}: as first filed and as later restated.",
    ),
]
A3_DISCRETE_TEMPLATES = [
    ("a3_t1", "What was {co}'s {label} {when}?"),
    ("a3_t2", "How much was {co}'s {label} {when}?"),
    ("a3_t3", "From its quarterly filing, what did {co} report as {label} {when}?"),
]
A3_Q4_TEMPLATES = [
    ("a3_q4_t1", "What was {co}'s {label} in the fourth quarter of fiscal year {fy}?"),
    ("a3_q4_t2", "What was {co}'s {label} in Q4 of fiscal year {fy}?"),
    ("a3_q4_t3", "How much {label} did {co} have in its fourth quarter, fiscal year {fy}?"),
]
A4_TEMPLATES = [
    ("a4_t1", "What was {co}'s {label} for the fiscal year that ended around {end}?"),
    ("a4_t2", "What was {co}'s {label} for fiscal year {fy}?"),
    ("a4_t3", "{co}'s {label} for fiscal {fy}: what was it?"),
    ("a4_t4", "In its 52- or 53-week fiscal year {fy}, what was {co}'s {label}?"),
]
# Companies known (from their 10-K descriptions) to close on a 52/53-week calendar. A hand
# list, assumed: a wrong entry only weakens an item as a "trap"; gold comes from the data.
WEEK_5253_TICKERS = frozenset(
    {"AAPL", "COST", "TGT", "KR", "SYY", "HD", "LOW", "DG", "ROST", "TJX", "BBY", "DLTR", "ULTA"}
)


def _cand(
    ctx: Ctx,
    subtype: str,
    templates: list[tuple[str, str]],
    v: Value,
    values: list[tuple[str, object]],
    *,
    assumption: str | None = None,
    template_filter: set[str] | None = None,
) -> Cand:
    m = METRICS[v.metric]
    opts = [t for t in templates if template_filter is None or t[0] in template_filter]
    tid, text = choose(opts, subtype, v.metric, v.cik, v.fiscal_year, v.fiscal_period, ctx.seed)
    q = text.format(
        co=ctx.name(v.cik),
        label=lower_label(m.label),
        when=when(v.metric, v.fiscal_year, v.fiscal_period, v.cik),
        fy=own_label(v.cik, v.fiscal_year),
        end=month_year(v.period_end),
    )
    nums = [ctx.number(lab, val, v.unit) for lab, val in values]  # type: ignore[arg-type]
    return Cand(
        family="A",
        subtype=subtype,
        uid=f"{subtype}|{v.metric}|{v.cik}|{v.fiscal_year}|{v.fiscal_period}",
        template_id=tid,
        question=q,
        ciks=(v.cik,),
        division=ctx.division(v.cik),
        primary_fy=v.fiscal_year,
        fiscal_years=(v.fiscal_year,),
        fiscal_period=v.fiscal_period,
        metrics=(v.metric,),
        gold=NumbersGold(values=nums, assumption=assumption),
        facts=value_facts(v),
        period_end=v.period_end,
        must_keep=(METRICS[v.metric].words,),
        label_years=(own_label(v.cik, v.fiscal_year),),
    )


def _in_range(v: Value) -> bool:
    return MIN_FY <= v.fiscal_year <= MAX_FY


def _trap(ctx: Ctx, v: Value) -> str | None:
    """Why a FY value is a fiscal-calendar trap: a January or February year end, a fiscal-year
    label that differs from the calendar year of the period end, or a 52/53-week filer."""
    co = ctx.book.companies.get(v.cik)
    fye = (co.fye_mmdd or "") if co else ""
    if fye[:2] in ("01", "02") or v.period_end.month in (1, 2):
        return "jan_feb"
    if v.period_end.year != v.fiscal_year:
        return "label_offset"
    if co and co.ticker in WEEK_5253_TICKERS:
        return "week_5253"
    return None


def build(ctx: Ctx) -> dict[str, list[Cand]]:
    book: ValueBook = ctx.book
    pools: dict[str, list[Cand]] = {k: [] for k, _, _ in PLAN}
    for v in book.values.values():
        if not _in_range(v) or v.unit not in ("USD", "USD/shares"):
            continue
        if v.fiscal_period == "FY":
            pair = restated_pair(book, v)
            if pair is not None:
                pools["A2"].append(
                    _cand(
                        ctx,
                        "A2",
                        A2_TEMPLATES,
                        v,
                        [("as_filed", pair[0]), ("latest_restated", pair[1])],
                    )
                )
            elif not v.is_restated:
                pools["A1"].append(_cand(ctx, "A1", A1_TEMPLATES, v, [("value", v.value)]))
            why = _trap(ctx, v)
            if why and not v.is_restated:
                tf = {"a4_t2", "a4_t3"}
                if why in ("jan_feb", "label_offset"):
                    tf.add("a4_t1")
                if why == "week_5253":
                    tf.add("a4_t4")
                pools["A4"].append(
                    _cand(ctx, "A4", A4_TEMPLATES, v, [("value", v.value)], template_filter=tf)
                )
        elif v.fiscal_period in ("Q1", "Q2", "Q3") and not v.is_restated:
            pools["A3d"].append(_cand(ctx, "A3", A3_DISCRETE_TEMPLATES, v, [("value", v.value)]))
        elif v.fiscal_period == "Q4":
            pools["A3q4"].append(
                _cand(
                    ctx,
                    "A3",
                    A3_Q4_TEMPLATES,
                    v,
                    [("value", v.value)],
                    assumption="Q4 is the fiscal-year value minus the nine-month value, both as "
                    "originally filed",
                )
            )
    return pools
