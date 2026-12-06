"""Family D: cross-company (D1 two companies, D2 rank 3 to 5 peers, D3 choose then answer)."""

from __future__ import annotations

import random
from collections import defaultdict
from decimal import Decimal

from eval.gen.analyst.book import MAX_FY, MIN_FY
from eval.gen.analyst.core import Cand, choose, lab, mixed_naming, stable_int
from eval.gen.analyst.ctx import Ctx, lower_label, value_facts, when
from eval.gen.analyst.metrics import METRICS
from eval.gen.make_numeric_set import Value
from eval.schemas import ChoiceGold, NumbersGold, RankEntry, RankGold  # noqa: F401

PLAN = [("D1", "D1", 25), ("D2", "D2", 45), ("D3", "D3", 40)]
MIN_GAP = Decimal("0.01")  # consecutive values must differ by at least 1% (no ties to argue about)
ROUNDS = 3  # independent seeded shuffles per (metric, year, division) group

D1_TEMPLATES = [
    ("d1_t1", "Which was higher {when}, {a}'s {label} or {b}'s, and by how much?"),
    (
        "d1_t2",
        "Compare {a} and {b} on {label} {when}. Which company had more, and what was the gap?",
    ),
    ("d1_t3", "{a} versus {b}: who reported the larger {label} {when}, and by what amount?"),
]
D2_TEMPLATES = [
    ("d2_t1", "Rank {names} by {label} {when}, from {dir_text}."),
    ("d2_t2", "Put these companies in order of {label} {when}, {dir_text}: {names}."),
    (
        "d2_t3",
        "Order {names} by {label} {when}. Give the full ranking, {dir_text}.",
    ),
]
D3_TEMPLATES = [
    (
        "d3_t1",
        "Among {names}, which had the {ext} {label1} {when1}, and what was that company's "
        "{label2} {when2}?",
    ),
    (
        "d3_t2",
        "Of {names}, find the one with the {ext} {label1} {when1}. What was its {label2} {when2}?",
    ),
    (
        "d3_t3",
        "First pick the company with the {ext} {label1} {when1} from {names}, then tell me its "
        "{label2} {when2}.",
    ),
]
DIR_TEXT = {"descending": "highest to lowest", "ascending": "lowest to highest"}
# A cross-company question names the concept the same way for every company (ADR-092). Current debt
# is the company's total on its balance sheet, so the question says what the total is made of.
LABELS = {"current_debt": "total current debt"}
DEFINITIONS = {
    "current_debt": (
        "Total current debt means the current portion of long-term debt plus short-term "
        "borrowings, commercial paper and notes or loans payable, as each company's balance "
        "sheet shows them."
    )
}
BASE_USD = [m for m, d in METRICS.items() if d.unit == "USD"]


def dlabel(metric: str, define: bool = True) -> str:
    """The noun phrase a cross-company question uses for ``metric``. ``define=False`` is the
    pre-ADR-092 wording, which family G (not audited) still builds its turns with."""
    return (LABELS.get(metric) if define else None) or lower_label(METRICS[metric].label)


def with_definitions(question: str, *metrics: str, define: bool = True) -> str:
    """``question`` followed by the definition of each defined concept it asks about."""
    extra = [DEFINITIONS[m] for m in dict.fromkeys(metrics) if m in DEFINITIONS and define]
    return " ".join([question, *extra])


def names_phrase(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" and {names[-1]}"


def _ids(values: list[Value]) -> str:
    return "-".join(str(v.cik) for v in sorted(values, key=lambda v: v.cik))


def separated(values: list[Value]) -> bool:
    """True when sorted values are at least MIN_GAP apart (relative to the larger magnitude)."""
    vs = sorted(abs(v.value) for v in values)
    return all(b - a >= MIN_GAP * b for a, b in zip(vs, vs[1:], strict=False))


def _presented(ctx: Ctx, values: list[Value], salt: object) -> list[Value]:
    """The peers in a seeded order unrelated to their ranking."""
    out = sorted(values, key=lambda v: stable_int(salt, v.cik, ctx.seed))
    return out


def pair_cand(ctx: Ctx, a: Value, b: Value) -> Cand | None:
    hi, lo = (a, b) if a.value >= b.value else (b, a)
    if not separated([a, b]) or a.metric != b.metric or a.fiscal_year != b.fiscal_year:
        return None
    first, second = _presented(ctx, [a, b], "D1")
    m = METRICS[a.metric]
    tid, tpl = choose(D1_TEMPLATES, "D1", a.metric, a.cik, b.cik, a.fiscal_year, ctx.seed)
    q = tpl.format(
        a=ctx.name(first.cik),
        b=ctx.name(second.cik),
        label=dlabel(a.metric),
        when=when(a.metric, a.fiscal_year, cik=a.cik),
    )
    q = with_definitions(q, a.metric)
    return Cand(
        "D",
        "D1",
        f"D1|{a.metric}|{first.cik}|{second.cik}|{a.fiscal_year}",
        tid,
        q,
        (first.cik, second.cik),
        ctx.division(first.cik),
        a.fiscal_year,
        (a.fiscal_year,),
        "FY",
        (a.metric,),
        ChoiceGold(
            criterion_metric=a.metric,
            extreme="highest",
            chosen=ctx.entity(hi.cik),
            candidates=[
                RankEntry(entity=ctx.entity(v.cik), value=v.value, unit="USD") for v in (hi, lo)
            ],
            answer_metric=a.metric,
            answer=ctx.number("difference", hi.value - lo.value, "USD"),
        ),
        value_facts(hi, lo),
        a.period_end,
        (m.words, ("higher", "larger", "more", "greater", "bigger")),
        label_years=(lab(a.cik, a.fiscal_year),),
        mixed_naming=mixed_naming([a.cik, b.cik]),
    )


def rank_cand(
    ctx: Ctx, values: list[Value], order: str, salt: object = "D2", define: bool = True
) -> Cand | None:
    if not 3 <= len(values) <= 5 or not separated(values):
        return None
    v0 = values[0]
    m = METRICS[v0.metric]
    ranked = sorted(values, key=lambda v: v.value, reverse=order == "descending")
    shown = _presented(ctx, values, salt)
    tid, tpl = choose(D2_TEMPLATES, "D2", v0.metric, v0.fiscal_year, v0.cik, order, ctx.seed)
    q = tpl.format(
        names=names_phrase([ctx.name(v.cik) for v in shown]),
        label=dlabel(v0.metric, define),
        when=when(v0.metric, v0.fiscal_year, cik=v0.cik),
        dir_text=DIR_TEXT[order],
    )
    q = with_definitions(q, v0.metric, define=define)
    return Cand(
        "D",
        "D2",
        f"D2|{v0.metric}|{_ids(values)}|{v0.fiscal_year}|{order}",
        tid,
        q,
        tuple(v.cik for v in shown),
        ctx.division(shown[0].cik),
        v0.fiscal_year,
        (v0.fiscal_year,),
        "FY",
        (v0.metric,),
        RankGold(
            metric=v0.metric,
            order=order,  # type: ignore[arg-type]
            ranking=[
                RankEntry(entity=ctx.entity(v.cik), value=v.value, unit="USD") for v in ranked
            ],
        ),
        value_facts(*values),
        v0.period_end,
        (m.words,),
        label_years=(lab(v0.cik, v0.fiscal_year),),
        mixed_naming=mixed_naming([v.cik for v in values]),
    )


def choice_cand(
    ctx: Ctx, values: list[Value], answer: Value, extreme: str, define: bool = True
) -> Cand | None:
    """``values``: the peers' criterion metric; ``answer``: the chosen peer's second metric."""
    if not 3 <= len(values) <= 4 or not separated(values):
        return None
    v0 = values[0]
    ranked = sorted(values, key=lambda v: v.value, reverse=extreme == "highest")
    chosen = ranked[0]
    if (
        answer.cik != chosen.cik
        or answer.fiscal_year != v0.fiscal_year
        or answer.metric == v0.metric
    ):
        return None
    m1, m2 = METRICS[v0.metric], METRICS[answer.metric]
    shown = _presented(ctx, values, "D3")
    tid, tpl = choose(
        D3_TEMPLATES, "D3", v0.metric, answer.metric, v0.cik, v0.fiscal_year, ctx.seed
    )
    q = tpl.format(
        names=names_phrase([ctx.name(v.cik) for v in shown]),
        ext=extreme,
        label1=dlabel(v0.metric, define),
        label2=dlabel(answer.metric, define),
        when1=when(v0.metric, v0.fiscal_year, cik=v0.cik),
        when2=when(answer.metric, v0.fiscal_year, cik=v0.cik),
    )
    q = with_definitions(q, v0.metric, answer.metric, define=define)
    return Cand(
        "D",
        "D3",
        f"D3|{v0.metric}|{answer.metric}|{_ids(values)}|{v0.fiscal_year}|{extreme}",
        tid,
        q,
        tuple(v.cik for v in shown),
        ctx.division(shown[0].cik),
        v0.fiscal_year,
        (v0.fiscal_year,),
        "FY",
        (v0.metric, answer.metric),
        ChoiceGold(
            criterion_metric=v0.metric,
            extreme=extreme,  # type: ignore[arg-type]
            chosen=ctx.entity(chosen.cik),
            candidates=[
                RankEntry(entity=ctx.entity(v.cik), value=v.value, unit="USD") for v in ranked
            ],
            answer_metric=answer.metric,
            answer=ctx.number("value", answer.value, answer.unit),
        ),
        value_facts(*values, answer),
        v0.period_end,
        (m1.words, m2.words, ("highest", "lowest", "largest", "smallest", "most", "least")),
        label_years=(lab(v0.cik, v0.fiscal_year),),
        mixed_naming=mixed_naming([v.cik for v in values]),
    )


def groups(ctx: Ctx) -> dict[tuple[str, int, str, str], list[Value]]:
    """FY base-USD values by (metric, fiscal year, SIC division, split side): the peer pools.
    A peer set is drawn inside one pool, so every company of an item is on the same side. Pools
    do not split by fiscal-year naming (that would move every draw); a peer set that mixes
    conventions is marked ``mixed_naming`` and is not picked (ADR-087)."""
    out: dict[tuple[str, int, str, str], list[Value]] = defaultdict(list)
    for (m, c, y, p), v in ctx.book.values.items():
        if p == "FY" and v.unit == "USD" and MIN_FY <= y <= MAX_FY:
            out[(m, y, ctx.division(c), ctx.side(c))].append(v)
    return out


def peer_sets(
    ctx: Ctx, pool: list[Value], k_options: tuple[int, ...], salt: str
) -> list[list[Value]]:
    """Several seeded, mostly disjoint draws of k peers from one (metric, year, division) pool."""
    out: list[list[Value]] = []
    ordered = sorted(pool, key=lambda v: v.cik)
    for r in range(ROUNDS):
        rng = random.Random(f"{ctx.seed}|{salt}|{r}|{ordered[0].metric}|{ordered[0].fiscal_year}")
        shuffled = ordered[:]
        rng.shuffle(shuffled)
        i = 0
        while i < len(shuffled):
            k = k_options[stable_int(salt, r, i, ordered[0].metric, ctx.seed) % len(k_options)]
            chunk = shuffled[i : i + k]
            if len(chunk) == k:
                out.append(chunk)
            i += k
    return out


def build(ctx: Ctx) -> dict[str, list[Cand]]:
    pools: dict[str, list[Cand]] = {"D1": [], "D2": [], "D3": []}
    for (metric, fy, div, _side), pool in sorted(groups(ctx).items()):
        if len(pool) < 2 or div == "unknown":
            continue
        for chunk in peer_sets(ctx, pool, (2,), "D1"):
            c = pair_cand(ctx, chunk[0], chunk[1])
            if c:
                pools["D1"].append(c)
        if len(pool) >= 3:
            for chunk in peer_sets(ctx, pool, (3, 4, 5), "D2"):
                order = (
                    "descending"
                    if stable_int("D2o", metric, fy, chunk[0].cik, ctx.seed) % 3
                    else "ascending"
                )
                c = rank_cand(ctx, chunk, order)
                if c:
                    pools["D2"].append(c)
            for chunk in peer_sets(ctx, pool, (3, 4), "D3"):
                extreme = (
                    "highest"
                    if stable_int("D3e", metric, fy, chunk[0].cik, ctx.seed) % 3
                    else "lowest"
                )
                chosen = sorted(chunk, key=lambda v: v.value, reverse=extreme == "highest")[0]
                others = [m for m in BASE_USD if m != metric]
                start = stable_int("D3m", metric, fy, chosen.cik, ctx.seed) % len(others)
                ans = next(
                    (
                        a
                        for i in range(len(others))
                        if (a := ctx.book.get(others[(start + i) % len(others)], chosen.cik, fy))
                    ),
                    None,
                )
                if ans is None:
                    continue
                c = choice_cand(ctx, chunk, ans, extreme)
                if c:
                    pools["D3"].append(c)
    return pools
