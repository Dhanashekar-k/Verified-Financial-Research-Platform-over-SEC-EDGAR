"""Rebuild a picked C or D item from another book, with the same companies and year (ADR-092).

When the audited book drops a company from a metric's pool, the seeded peer-set draws of that whole
pool shuffle, so an item whose own inputs are untouched is no longer among the new pool's
candidates. Looking an old pick up in the new pools would then "change" rows the rule never
touched. Instead the pick is built again from the audited values of ITS OWN companies: the result
equals the old item exactly when none of its inputs or its wording changed, differs when one did,
and is ``None`` when an input no longer exists or the item is no longer admissible (peers no longer
separated, a ratio denominator now unusable).
"""

from __future__ import annotations

from dataclasses import replace

from eval.gen.analyst import family_c, family_d
from eval.gen.analyst.core import Cand, naming
from eval.gen.analyst.ctx import Ctx
from eval.gen.analyst.metrics import RATIOS
from eval.gen.make_numeric_set import Value


def _same(c: Cand | None, old: Cand) -> Cand | None:
    return c if c is not None and c.uid == old.uid and c.template_id == old.template_id else None


def _rotations(values: list[Value]) -> list[list[Value]]:
    """The draw order picks the template through its first company: try each as the first."""
    return [values[i:] + values[:i] for i in range(len(values))]


def _build(old: Cand, ctx: Ctx) -> Cand | None:
    fy = old.fiscal_year
    parts = old.uid.split("|")
    if old.family == "C":
        r = RATIOS[parts[1]]
        return _same(family_c._cand(ctx, r, int(parts[2]), int(parts[3]), parts[4] == "True"), old)
    if old.family != "D":
        return None
    metric = parts[1]
    peers = [ctx.book.get(metric, cik, fy) for cik in old.ciks]
    if any(v is None for v in peers):
        return None
    vals: list[Value] = [v for v in peers if v is not None]
    if old.subtype == "D1":
        a, b = vals
        return _same(family_d.pair_cand(ctx, a, b), old) or _same(
            family_d.pair_cand(ctx, b, a), old
        )
    if old.subtype == "D2":
        for rot in _rotations(vals):
            if c := _same(family_d.rank_cand(ctx, rot, parts[-1]), old):
                return c
        return None
    if old.subtype == "D3":
        extreme = parts[-1]
        chosen = sorted(vals, key=lambda v: v.value, reverse=extreme == "highest")[0]
        answer = ctx.book.get(parts[2], chosen.cik, fy)
        if answer is None:
            return None
        for rot in _rotations(vals):
            if c := _same(family_d.choice_cand(ctx, rot, answer, extreme), old):
                return c
    return None


def rebuild(old: Cand, ctx: Ctx) -> Cand | None:
    """``old`` as the book behind ``ctx`` gives it (its gate text built the way the draw did)."""
    with naming("key"):
        gate = _build(old, ctx)
    own = _build(old, ctx)
    if own is None or gate is None:
        return None
    return replace(own, gate_question=gate.question)
