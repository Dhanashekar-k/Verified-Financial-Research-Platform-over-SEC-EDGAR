"""Family C: derived ratios, 5 groups of 24, half of them stating the formula in the question.

The formulas are the fixed table of the pre-registration (``metrics.RATIOS``). A question that
does not state the formula lists the default plus at most one accepted variant in its gold (for
example ROA on year-end assets), each with its value; the scorer needs a match AND the answer
saying which. A question that states the formula has that one value only.
"""

from __future__ import annotations

from decimal import Decimal

from app.engine.plan.fiscal_labels import own_label
from eval.gen.analyst.book import MAX_FY, MIN_FY
from eval.gen.analyst.core import Cand, choose
from eval.gen.analyst.ctx import Ctx, lower_label, value_facts
from eval.gen.analyst.gold_numbers import accepts
from eval.gen.analyst.metrics import METRICS, RATIO_GROUPS, RATIOS, RatioDef, ratio_inputs
from eval.gen.make_numeric_set import Value, _evaluate
from eval.gen.numeric_policy import denominator_ok
from eval.schemas import Variant, VariantGold

GROUPS = tuple(RATIO_GROUPS)
PLAN = [(f"{g}{k}", g, 12) for g in GROUPS for k in ("s", "p")]  # s: formula stated, p: plain

STATED = [
    ("c_stated_t1", "{co}'s {label}, defined as {formula}, {when_fy}: what was it?"),
    ("c_stated_t2", "Using {label} = {formula}, what was {co}'s {label} {when_fy}?"),
    ("c_stated_t3", "Calculate {co}'s {label} for fiscal year {fy}, i.e. {formula}."),
]
PLAIN = [
    ("c_plain_t1", "What was {co}'s {label} {when_fy}?"),
    ("c_plain_t2", "Give me {co}'s {label} for fiscal year {fy}."),
    ("c_plain_t3", "How did {co}'s {label} come out in fiscal year {fy}? I need the number."),
]


def _env(
    ctx: Ctx, cik: int, fy: int, exprs: list[str]
) -> tuple[dict[str, Decimal], list[Value]] | None:
    env: dict[str, Decimal] = {}
    used: list[Value] = []
    for expr in exprs:
        for name, avg in ratio_inputs(expr):
            if avg:
                a, b = ctx.book.get(name, cik, fy), ctx.book.get(name, cik, fy - 1)
                if a is None or b is None:
                    return None
                env[f"avg_{name}"] = (a.value + b.value) / 2
                used += [a, b]
            else:
                v = ctx.book.get(name, cik, fy)
                if v is None:
                    return None
                env[name] = v.value
                used.append(v)
    return env, used


def _denominators_ok(r: RatioDef, env: dict[str, Decimal]) -> bool:
    return all(denominator_ok(env[d]) is None for d in r.denominators)


def compute(
    ctx: Ctx, r: RatioDef, cik: int, fy: int
) -> tuple[Decimal, Decimal | None, list[Value]] | None:
    """(default value, variant value or None, every input Value) or None when not computable."""
    exprs = [r.expr] + ([r.variant.expr] if r.variant else [])
    got = _env(ctx, cik, fy, exprs)
    if got is None:
        return None
    env, used = got
    if not _denominators_ok(r, env):
        return None
    value = _evaluate(r.expr, env)
    variant = None
    if r.variant is not None:
        year_end = [d.removeprefix("avg_") for d in r.denominators]
        var_den_ok = all(denominator_ok(env[d]) is None for d in year_end if d in env)
        if var_den_ok:
            variant = _evaluate(r.variant.expr, env)
    return value, variant, used


def _cand(ctx: Ctx, r: RatioDef, cik: int, fy: int, stated: bool) -> Cand | None:
    res = compute(ctx, r, cik, fy)
    if res is None:
        return None
    value, variant_value, used = res
    default = Variant(
        label=r.default_label,
        formula=r.formula_text,
        keywords=list(r.default_keywords),
        is_default=True,
        number=ctx.number("value", value, r.unit),
    )
    variants = [default]
    if not stated and r.variant is not None and variant_value is not None:
        var_num = ctx.number("value", variant_value, r.unit)
        if not accepts(var_num.value, default.number):  # an equal variant adds nothing
            variants.append(
                Variant(
                    label=r.variant.label,
                    formula=r.variant.formula_text,
                    keywords=list(r.variant.keywords),
                    is_default=False,
                    number=var_num,
                )
            )
    tid, tpl = choose(STATED if stated else PLAIN, r.name, cik, fy, stated, ctx.seed)
    q = tpl.format(
        co=ctx.name(cik),
        label=lower_label(r.label),
        formula=r.formula_text,
        fy=own_label(cik, fy),
        when_fy=f"in fiscal year {own_label(cik, fy)}",
    )
    return Cand(
        "C",
        r.group,
        f"{r.group}|{r.name}|{cik}|{fy}|{stated}",
        tid,
        q,
        (cik,),
        ctx.division(cik),
        fy,
        (fy,),
        "FY",
        (r.name,),
        VariantGold(ratio=r.name, formula_stated=stated, variants=variants),
        value_facts(*used),
        used[0].period_end,
        ((r.label, *r.aliases),),
        label_years=(own_label(cik, fy),),
    )


def build(ctx: Ctx) -> dict[str, list[Cand]]:
    pools: dict[str, list[Cand]] = {k: [] for k, _, _ in PLAN}
    pairs = sorted(
        {(c, y) for (_, c, y, p) in ctx.book.values if p == "FY" and MIN_FY <= y <= MAX_FY}
    )
    for cik, fy in pairs:
        for r in RATIOS.values():
            for stated, suffix in ((True, "s"), (False, "p")):
                c = _cand(ctx, r, cik, fy, stated)
                if c is not None:
                    pools[f"{r.group}{suffix}"].append(c)
    return pools


def input_metrics() -> set[str]:
    return {m for r in RATIOS.values() for m, _ in ratio_inputs(r.expr)} & set(METRICS)
