"""Gold numbers and their tolerances (05_eval_design.md, Scoring).

Money keeps ADR-044's rule (``numeric_policy.tolerance_for``). Every derived ratio, growth and
CAGR is correct within 0.1 percentage point or 1% relative, whichever is larger; a day count
within half a day (or 1%).
"""

from __future__ import annotations

from decimal import Decimal

from eval.gen.numeric_policy import tolerance_for
from eval.schemas import AnalystNumber

PLACES = Decimal("1e-10")
DERIVED_REL = Decimal("0.01")
DERIVED_ABS = Decimal("0.001")  # 0.1 percentage point, on a fraction
DAYS_ABS = Decimal("0.5")
DERIVED_BASIS = "0.1 percentage point or 1% relative, whichever is larger"
DAYS_BASIS = "half a day or 1% relative, whichever is larger"


def tolerance(unit: str, value: Decimal) -> tuple[Decimal, Decimal, str]:
    """(rel, abs, basis) for a gold ``value`` of ``unit``."""
    if unit in ("ratio", "multiple"):
        return DERIVED_REL, DERIVED_ABS, DERIVED_BASIS
    if unit == "days":
        return DERIVED_REL, DAYS_ABS, DAYS_BASIS
    t = tolerance_for(unit, value)
    return t.rel, t.abs_, t.basis


def accepts(value: Decimal, gold: AnalystNumber) -> bool:
    """The one tolerance test, shared by the generator's self-checks and the scorers."""
    return abs(value - gold.value) <= max(gold.tolerance_abs, gold.tolerance_rel * abs(gold.value))


def make_number(label: str, value: Decimal, unit: str) -> AnalystNumber:
    if unit in ("ratio", "multiple", "days"):
        value = value.quantize(PLACES)
    rel, abs_, basis = tolerance(unit, value)
    return AnalystNumber(
        label=label,
        value=value,
        unit=unit,  # type: ignore[arg-type]
        tolerance_rel=rel,
        tolerance_abs=abs_,
        tolerance_basis=basis,
    )
