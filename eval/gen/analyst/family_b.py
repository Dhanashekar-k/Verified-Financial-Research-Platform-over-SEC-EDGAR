"""Family B: change over time (B1 year over year, B2 multi-year trend, B3 CAGR)."""

from __future__ import annotations

from decimal import Decimal

from app.engine.plan.fiscal_labels import own_label
from eval.gen.analyst.book import MAX_FY, MIN_FY
from eval.gen.analyst.core import Cand, choose, stable_int
from eval.gen.analyst.ctx import Ctx, lower_label, value_facts
from eval.gen.analyst.metrics import METRICS
from eval.gen.make_numeric_set import Value
from eval.gen.numeric_policy import denominator_ok
from eval.schemas import NumbersGold, TrendGold, TrendPoint

PLAN = [("B1", "B1", 35), ("B2", "B2", 35), ("B3", "B3", 40)]
CAGR_ASSUMPTION = "CAGR = (end / start) ** (1 / years) - 1, years = end fiscal year - start year"
MIN_STEP = Decimal("0.01")  # a trend step under 1% is "flat": too close to call, so skipped

B1_TEMPLATES = [
    (
        "b1_t1",
        "By how much, in dollars and as a percentage, did {co}'s {label} change {span}?",
    ),
    (
        "b1_t2",
        "{span_cap}, what was the change in {co}'s {label}, both the amount and the percent?",
    ),
    (
        "b1_t3",
        "How much did {co}'s {label} go up or down {span}? Give the dollar change and the "
        "percentage change.",
    ),
]
B2_TEMPLATES = [
    (
        "b2_t1",
        "How did {co}'s {label} trend {span}? Say whether it was increasing, decreasing or "
        "mixed, which year was the peak, and how many year-over-year increases there were.",
    ),
    (
        "b2_t2",
        "Looking at {co}'s {label} {span}: what was the overall direction (increasing, "
        "decreasing or mixed), the peak year, and the number of years it increased?",
    ),
    (
        "b2_t3",
        "Describe the trend in {co}'s {label} {span}: direction, peak year, and how many "
        "year-over-year increases.",
    ),
]
B3_TEMPLATES = [
    (
        "b3_t1",
        "What was {co}'s compound annual growth rate in {label} {span}?",
    ),
    ("b3_t2", "{span_cap}, what was the CAGR of {co}'s {label}?"),
    (
        "b3_t3",
        "Compute the annualised growth rate of {co}'s {label} {span}.",
    ),
]


def span(metric: str, y0: int, y1: int) -> str:
    if METRICS[metric].period_type == "instant":
        return f"from the end of fiscal year {y0} to the end of fiscal year {y1}"
    return f"from fiscal year {y0} to fiscal year {y1}"


def _fmt(tpl: str, ctx: Ctx, cik: int, metric: str, y0: int, y1: int) -> str:
    sp = span(metric, own_label(cik, y0), own_label(cik, y1))
    return tpl.format(
        co=ctx.name(cik),
        label=lower_label(METRICS[metric].label),
        span=sp,
        span_cap=sp[0].upper() + sp[1:],
    )


def b1_cand(ctx: Ctx, metric: str, cik: int, y1: int) -> Cand | None:
    v1, v0 = ctx.book.get(metric, cik, y1), ctx.book.get(metric, cik, y1 - 1)
    if v1 is None or v0 is None or v1.unit != "USD":
        return None
    if v1.is_restated or v0.is_restated:
        # year t-1 as filed (older 10-K) and year t as filed (newer 10-K) are not comparable
        ctx.drops["b1_restated_input"] += 1
        return None
    if denominator_ok(v0.value) is not None or v1.value == v0.value:
        return None
    tid, tpl = choose(B1_TEMPLATES, "B1", metric, cik, y1, ctx.seed)
    return Cand(
        "B",
        "B1",
        f"B1|{metric}|{cik}|{y1}",
        tid,
        _fmt(tpl, ctx, cik, metric, y1 - 1, y1),
        (cik,),
        ctx.division(cik),
        y1,
        (y1 - 1, y1),
        "FY",
        (metric,),
        NumbersGold(
            values=[
                ctx.number("amount", v1.value - v0.value, "USD"),
                ctx.number("percent", (v1.value - v0.value) / v0.value, "ratio"),
            ]
        ),
        value_facts(v1, v0),
        v1.period_end,
        (METRICS[metric].words, ("percent", "%", "percentage"), ("$", "dollar", "amount")),
        label_years=(own_label(cik, y1 - 1), own_label(cik, y1)),
    )


def build(ctx: Ctx) -> dict[str, list[Cand]]:
    book = ctx.book
    pools: dict[str, list[Cand]] = {"B1": [], "B2": [], "B3": []}
    for (metric, cik, y1, fp), v1 in book.values.items():
        if fp != "FY" or v1.unit != "USD" or not MIN_FY <= y1 <= MAX_FY:
            continue
        years = set(book.years(metric, cik))
        b1 = b1_cand(ctx, metric, cik, y1)
        if b1 is not None:
            pools["B1"].append(b1)
        # B2 and B3 end at y1; the span length is fixed per (metric, company, end year)
        n_trend = 2 + stable_int("B2", metric, cik, y1, ctx.seed) % 3  # 2..4 steps = 3..5 years
        n_cagr = 3 + stable_int("B3", metric, cik, y1, ctx.seed) % 3  # 3..5 years of growth
        t = _trend(ctx, metric, cik, y1, n_trend, years)
        if t is not None:
            pools["B2"].append(t)
        c = _cagr(ctx, metric, cik, y1, n_cagr, years)
        if c is not None:
            pools["B3"].append(c)
    return pools


def _series(ctx: Ctx, metric: str, cik: int, y0: int, y1: int) -> list[Value] | None:
    out = [ctx.book.get(metric, cik, y) for y in range(y0, y1 + 1)]
    return None if any(v is None for v in out) else [v for v in out if v is not None]


def _trend(ctx: Ctx, metric: str, cik: int, y1: int, steps: int, years: set[int]) -> Cand | None:
    y0 = y1 - steps
    if y0 < MIN_FY or not all(y in years for y in range(y0, y1 + 1)):
        return None
    vals = _series(ctx, metric, cik, y0, y1)
    if vals is None or any(denominator_ok(v.value) for v in vals):
        return None
    diffs = [(b.value - a.value) / a.value for a, b in zip(vals, vals[1:], strict=False)]
    if any(abs(d) < MIN_STEP for d in diffs):
        return None
    top = max(v.value for v in vals)
    peaks = [v for v in vals if v.value == top]
    if len(peaks) != 1:
        return None
    ups = sum(d > 0 for d in diffs)
    direction = "increasing" if ups == len(diffs) else "decreasing" if ups == 0 else "mixed"  # type: ignore[assignment]
    tid, tpl = choose(B2_TEMPLATES, "B2", metric, cik, y1, ctx.seed)
    return Cand(
        "B",
        "B2",
        f"B2|{metric}|{cik}|{y1}",
        tid,
        _fmt(tpl, ctx, cik, metric, y0, y1),
        (cik,),
        ctx.division(cik),
        y1,
        tuple(range(y0, y1 + 1)),
        "FY",
        (metric,),
        TrendGold(
            metric=metric,
            unit="USD",
            # the company's own year labels: the answer's text is scored against them (ADR-087)
            series=[
                TrendPoint(fiscal_year=own_label(cik, v.fiscal_year), value=v.value) for v in vals
            ],
            direction=direction,  # type: ignore[arg-type]
            peak_year=own_label(cik, peaks[0].fiscal_year),
            n_increases=ups,
        ),
        value_facts(*vals),
        vals[-1].period_end,
        (METRICS[metric].words, ("peak", "highest", "high"), ("increase", "rise", "grew", "up")),
        label_years=tuple(own_label(cik, y) for y in range(y0, y1 + 1)),
    )


def _cagr(ctx: Ctx, metric: str, cik: int, y1: int, n: int, years: set[int]) -> Cand | None:
    y0 = y1 - n
    if y0 < MIN_FY or y0 not in years:
        return None
    a, b = ctx.book.get(metric, cik, y0), ctx.book.get(metric, cik, y1)
    if a is None or b is None or denominator_ok(a.value) or b.value <= 0:
        return None
    rate = (b.value / a.value) ** (Decimal(1) / Decimal(n)) - 1
    tid, tpl = choose(B3_TEMPLATES, "B3", metric, cik, y1, ctx.seed)
    return Cand(
        "B",
        "B3",
        f"B3|{metric}|{cik}|{y1}",
        tid,
        _fmt(tpl, ctx, cik, metric, y0, y1),
        (cik,),
        ctx.division(cik),
        y1,
        (y0, y1),
        "FY",
        (metric,),
        NumbersGold(values=[ctx.number("cagr", rate, "ratio")], assumption=CAGR_ASSUMPTION),
        value_facts(a, b),
        b.period_end,
        (METRICS[metric].words, ("cagr", "compound", "annual", "annualised", "annualized")),
        label_years=(own_label(cik, y0), own_label(cik, y1)),
    )
