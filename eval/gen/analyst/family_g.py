"""Family G (stretch): multi-turn conversations of 2 or 3 turns, built from FRESH B3, D2 and D3
draws, i.e. draws whose first turn is not an item already picked for families B and D.

Turns after the first are elliptical ("And for operating income?"); each has its own gold. A
runner must send the earlier questions and answers as context.
"""

from __future__ import annotations

from collections.abc import Collection

from eval.gen.analyst import family_b, family_d
from eval.gen.analyst.book import MAX_FY, MIN_FY
from eval.gen.analyst.core import Cand, choose, stable_int
from eval.gen.analyst.ctx import Ctx, lower_label, value_facts, when
from eval.gen.analyst.metrics import METRICS
from eval.schemas import NumbersGold

PLAN = [("GB3", "G", 15), ("GD2", "G", 13), ("GD3", "G", 12)]
SECOND_METRICS = ("operating_income", "net_income", "cost_of_revenue", "revenue", "total_assets")

B3_FOLLOW = [
    ("g_b3_t2", "And for {label2} over the same period?"),
    ("g_b3_t2b", "What about {label2} across those same years?"),
]
B3_THIRD = [
    ("g_b3_t3", "And what was its {label1} {when1}?"),
    ("g_b3_t3b", "Going back to {label1}: what was the figure {when1}?"),
]
D2_FOLLOW = [
    ("g_d2_t2", "Now rank the same companies by {label2}, same direction."),
    ("g_d2_t2b", "Same companies, but ordered by {label2} this time."),
]
D2_THIRD = [
    ("g_d2_t3", "How much larger was the top company's {label1} than the bottom company's?"),
    ("g_d2_t3b", "What was the gap in {label1} between the first and last of them?"),
]
D3_FOLLOW = [
    ("g_d3_t2", "And what was that company's {label3} that year?"),
    ("g_d3_t2b", "What was its {label3} in the same year?"),
]
D3_THIRD = [
    ("g_d3_t3", "And the year before?"),
    ("g_d3_t3b", "What was it a year earlier?"),
]


def _turn(sub: str, tid: str, q: str, metrics: tuple[str, ...], gold: object, facts: tuple) -> dict:
    return {
        "question": q,
        "subtype": sub,
        "template_id": tid,
        "metrics": list(metrics),
        "gold": gold,
        "facts": facts,
    }


def _first(sub: str, c: Cand) -> dict:
    return _turn(sub, c.template_id, c.question, c.metrics, c.gold, c.facts)


def _follow(sub: str, tid: str, q: str, metrics: tuple[str, ...], c: Cand) -> dict:
    return _turn(sub, tid, q, metrics, c.gold, c.facts)


def _conv(ctx: Ctx, kind: str, first: Cand, turns: list[dict]) -> Cand:
    facts = tuple(dict.fromkeys(f for t in turns for f in t["facts"]))
    return Cand(
        "G",
        "G",
        f"G|{first.uid}",
        "g_" + kind.lower(),
        first.question,
        first.ciks,
        first.division,
        first.primary_fy,
        first.fiscal_years,
        first.fiscal_period,
        first.metrics,
        None,
        facts,
        first.period_end,
        (),
        extra={"turns": turns, "source_subtype": kind, "company_key": first.company_key},
        mixed_naming=first.mixed_naming,
    )


def _single(ctx: Ctx, metric: str, cik: int, fy: int) -> tuple[NumbersGold, tuple] | None:
    v = ctx.book.get(metric, cik, fy)
    if v is None:
        return None
    return NumbersGold(values=[ctx.number("value", v.value, v.unit)]), value_facts(v)


def build(ctx: Ctx, used: Collection[str] = ()) -> dict[str, list[Cand]]:
    pools: dict[str, list[Cand]] = {"GB3": [], "GD2": [], "GD3": []}
    book = ctx.book
    # B3 -> CAGR of a second metric -> optionally the level of the first at the end year
    for (metric, cik, y1, fp), v1 in sorted(book.values.items()):
        if fp != "FY" or v1.unit != "USD" or not MIN_FY <= y1 <= MAX_FY:
            continue
        n = 3 + stable_int("GB3", metric, cik, y1, ctx.seed) % 3
        years = set(book.years(metric, cik))
        first = family_b._cagr(ctx, metric, cik, y1, n, years)
        if first is None or first.uid in used:
            continue
        m2 = next(
            (
                m
                for m in SECOND_METRICS
                if m != metric
                and (second := family_b._cagr(ctx, m, cik, y1, n, set(book.years(m, cik))))
            ),
            None,
        )
        if m2 is None:
            continue
        second = family_b._cagr(ctx, m2, cik, y1, n, set(book.years(m2, cik)))
        assert second is not None
        l1, l2 = lower_label(METRICS[metric].label), lower_label(METRICS[m2].label)
        t2, tpl2 = choose(B3_FOLLOW, "GB3a", metric, cik, y1, ctx.seed)
        turns = [
            _first("B3", first),
            _follow("B3", t2, tpl2.format(label2=l2), second.metrics, second),
        ]
        level = _single(ctx, metric, cik, y1)
        if level is not None and stable_int("GB3c", metric, cik, y1, ctx.seed) % 2:
            t3, tpl3 = choose(B3_THIRD, "GB3b", metric, cik, y1, ctx.seed)
            turns.append(
                _turn(
                    "A1",
                    t3,
                    tpl3.format(label1=l1, when1=when(metric, y1, cik=cik)),
                    (metric,),
                    *level,
                )
            )
        pools["GB3"].append(_conv(ctx, "B3", first, turns))
    # D2 -> same peers on another metric -> gap between top and bottom
    for (metric, fy, div, _side), pool in sorted(family_d.groups(ctx).items()):
        if len(pool) < 3 or div == "unknown":
            continue
        for chunk in family_d.peer_sets(ctx, pool, (3, 4), "GD2"):
            order = (
                "descending" if stable_int("GD2o", metric, fy, chunk[0].cik) % 3 else "ascending"
            )
            first = family_d.rank_cand(ctx, chunk, order, salt="GD2", define=False)
            if first is None or first.uid in used:
                continue
            for m2 in SECOND_METRICS:
                vals2 = [book.get(m2, v.cik, fy) for v in chunk]
                if m2 == metric or any(v is None for v in vals2):
                    continue
                second = family_d.rank_cand(
                    ctx, [v for v in vals2 if v is not None], order, "GD2", define=False
                )
                if second is None:
                    continue
                t2, tpl2 = choose(D2_FOLLOW, "GD2a", metric, fy, chunk[0].cik, ctx.seed)
                top, bottom = (
                    max(chunk, key=lambda v: v.value),
                    min(chunk, key=lambda v: v.value),
                )
                gap = NumbersGold(
                    values=[ctx.number("difference", top.value - bottom.value, "USD")]
                )
                gfacts = value_facts(top, bottom)
                t3, tpl3 = choose(D2_THIRD, "GD2b", metric, fy, chunk[0].cik, ctx.seed)
                turns = [
                    _first("D2", first),
                    _follow(
                        "D2", t2, tpl2.format(label2=lower_label(METRICS[m2].label)), (m2,), second
                    ),
                    _turn(
                        "A1",
                        t3,
                        tpl3.format(label1=lower_label(METRICS[metric].label)),
                        (metric,),
                        gap,
                        gfacts,
                    ),
                ]
                pools["GD2"].append(_conv(ctx, "D2", first, turns))
                break
    # D3 -> the chosen company's third metric -> the same a year earlier
    for (metric, fy, div, _side), pool in sorted(family_d.groups(ctx).items()):
        if len(pool) < 3 or div == "unknown":
            continue
        for chunk in family_d.peer_sets(ctx, pool, (3, 4), "GD3"):
            extreme = "highest" if stable_int("GD3e", metric, fy, chunk[0].cik) % 3 else "lowest"
            chosen = sorted(chunk, key=lambda v: v.value, reverse=extreme == "highest")[0]
            ms = [m for m in SECOND_METRICS if m != metric]
            avail = [m for m in ms if book.get(m, chosen.cik, fy) is not None]
            if len(avail) < 2:
                continue
            ans, third = book.get(avail[0], chosen.cik, fy), avail[1]
            assert ans is not None
            first = family_d.choice_cand(ctx, chunk, ans, extreme, define=False)
            if first is None or first.uid in used:
                continue
            g3 = _single(ctx, third, chosen.cik, fy)
            if g3 is None:
                continue
            t2, tpl2 = choose(D3_FOLLOW, "GD3a", metric, fy, chosen.cik, ctx.seed)
            turns = [
                _first("D3", first),
                _turn(
                    "A1", t2, tpl2.format(label3=lower_label(METRICS[third].label)), (third,), *g3
                ),
            ]
            prev = _single(ctx, third, chosen.cik, fy - 1)
            if prev is not None:
                t3, tpl3 = choose(D3_THIRD, "GD3b", metric, fy, chosen.cik, ctx.seed)
                turns.append(_turn("A1", t3, tpl3, (third,), *prev))
            pools["GD3"].append(_conv(ctx, "D3", first, turns))
    return pools
