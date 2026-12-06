"""Display strings for NumericResults (the only place a value is formatted, M05 section 3.4).

Values stay in base units (USD, shares) everywhere else. The composer receives the display string
ready-made and copies it, so the model never scales, rounds or converts a number. Decimal only.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal
from functools import cache

from app.engine.plan.catalog import DEFAULT_DISPLAY, FITS_UNIT, MetricDef, load_catalog
from app.engine.plan.schema import NumericResult

_SCALES: tuple[tuple[Decimal, str], ...] = (
    (Decimal(10) ** 6, "million"),
    (Decimal(10) ** 9, "billion"),
    (Decimal(10) ** 12, "trillion"),
)
_TENTH = Decimal("0.1")


def _scaled(value: Decimal, noun: str, prefix: str) -> str:
    magnitude = abs(value)
    sign = "-" if value < 0 else ""
    fitting = [i for i, (factor, _) in enumerate(_SCALES) if magnitude >= factor]
    if not fitting:
        whole = magnitude.quantize(Decimal(1), rounding=ROUND_HALF_UP)
        return f"{sign if whole else ''}{prefix}{whole:,}{noun}"
    i = fitting[-1]
    scaled = (magnitude / _SCALES[i][0]).quantize(_TENTH, rounding=ROUND_HALF_UP)
    if scaled >= 1000 and i + 1 < len(_SCALES):  # 999.96 million is 1.0 billion once rounded
        i += 1
        scaled = (magnitude / _SCALES[i][0]).quantize(_TENTH, rounding=ROUND_HALF_UP)
    return f"{sign}{prefix}{scaled:,} {_SCALES[i][1]}{noun}"


def format_value(value: Decimal, unit: str, display_unit: str | None = None) -> str:
    """``$383.3 billion``, ``-$1.2 million``, ``29.8%``, ``1.97x``, ``45.3 days``,
    ``$6.13 per share``, ``15.7 billion shares``

    ``display_unit`` is how the value is written (ADR-057): ``usd``, ``percent``, ``multiple``,
    ``days``, ``shares`` or ``usd_per_share``. When missing it follows ``unit`` (a ratio or
    growth rate, a fraction, is then a percentage with one decimal). It must fit the unit: a
    ratio is written as a percent, a multiple or a number of days, an amount only as itself.
    The value and its unit are never changed.
    """
    if unit not in DEFAULT_DISPLAY:
        raise ValueError(f"unknown unit {unit!r}")
    shown = display_unit or DEFAULT_DISPLAY[unit]
    if shown not in FITS_UNIT[unit]:
        raise ValueError(f"display unit {shown!r} does not fit unit {unit!r}")
    if shown == "usd":
        return _scaled(value, "", "$")
    if shown == "shares":
        return _scaled(value, " shares", "")
    if shown == "usd_per_share":
        cents = abs(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return f"{'-' if value < 0 and cents else ''}${cents:,} per share"
    if shown == "multiple":
        times = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return f"{abs(times) if not times else times:,}x"  # never "-0.00x"
    if shown == "days":
        days = value.quantize(_TENTH, rounding=ROUND_HALF_UP)
        return f"{abs(days) if not days else days:,} days"
    pct = (value * 100).quantize(_TENTH, rounding=ROUND_HALF_UP)
    if shown == "points":  # a difference of two percentages is in points, not percent
        return f"{abs(pct) if not pct else pct} percentage points"
    return f"{abs(pct) if not pct else pct}%"  # never "-0.0%"


def display_unit_of(r: NumericResult, catalog: Mapping[str, MetricDef] | None = None) -> str:
    """How a compiled result is written. A growth rate, a CAGR and a ratio of two metrics are
    percentages; any other ratio follows its catalog metric (a current ratio is a multiple)."""
    if r.unit != "ratio" or r.operation in ("growth", "cagr", "ratio"):
        return DEFAULT_DISPLAY[r.unit]
    metric = (catalog if catalog is not None else _catalog()).get(r.metric)
    shown = metric.shown_as if metric is not None else DEFAULT_DISPLAY[r.unit]
    if shown == "percent" and r.operation in ("change", "difference"):
        return "points"  # the change in a margin is 0.2 percentage points, not 0.2%
    return shown


def format_result(r: NumericResult, value: Decimal | None = None) -> str:
    """``value`` (default the result's own) written in the result's display unit."""
    return format_value(r.value if value is None else value, r.unit, display_unit_of(r))


@cache
def _catalog() -> Mapping[str, MetricDef]:
    return load_catalog()
