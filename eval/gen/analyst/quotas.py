"""Diversity quotas of 05_eval_design.md, measured on the rows that were actually written.

A missed quota never blocks generation; ``achieved`` reports each target next to its measured
value, a ``met`` flag, and the numbers behind it.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from typing import Any

from eval.gen.analyst.core import jaccard
from eval.schemas import AnalystConversation, AnalystRow

TARGETS = {
    "companies_min": 200,
    "company_items_max": 5,
    "division_share_min": 0.08,
    "fiscal_year_share_min": 0.10,
    "distinct_metrics_min": 30,
    "metric_share_max": 0.08,
    "templates_per_subtype_min": 3,
    "templates_total_min": 66,
    "paraphrased_share": 0.70,
    "template_share": 0.20,
    "person_share": 0.10,
    "near_duplicate_jaccard_max": 0.8,
}
NUMERIC_FAMILIES = {"A", "B", "C", "D"}
YEARS = tuple(range(2020, 2026))


def achieved(items: Sequence[AnalystRow | AnalystConversation]) -> dict[str, Any]:
    rows = [i for i in items if isinstance(i, AnalystRow)]
    n = len(rows)
    t = TARGETS
    out: dict[str, Any] = {"targets": t, "n_single_turn": n, "n_conversations": len(items) - n}
    per_company = Counter(r.ciks[0] for r in rows if r.ciks)
    out["companies"] = {
        "distinct": len(per_company),
        "max_items_for_one_company": max(per_company.values(), default=0),
        "met": len(per_company) >= t["companies_min"]
        and max(per_company.values(), default=0) <= t["company_items_max"],
    }
    divs = Counter(r.sic_division for r in rows if r.sic_division != "outside_corpus")
    tot = sum(divs.values()) or 1
    out["sectors"] = {
        "share": {d: round(c / tot, 4) for d, c in sorted(divs.items())},
        "min_share": round(min(divs.values(), default=0) / tot, 4),
        "met": bool(divs) and min(divs.values()) / tot >= t["division_share_min"],
    }
    yrs = Counter(r.primary_fiscal_year for r in rows if r.primary_fiscal_year)
    ytot = sum(yrs.values()) or 1
    share = {y: round(yrs.get(y, 0) / ytot, 4) for y in YEARS}
    out["fiscal_years"] = {
        "share": share,
        "rows_outside_2020_2025": sum(c for y, c in yrs.items() if y not in YEARS),
        "met": all(s >= t["fiscal_year_share_min"] for s in share.values())
        and not any(y not in YEARS for y in yrs),
    }
    metric_rows = [
        r for r in rows if r.metrics and (r.family in NUMERIC_FAMILIES or r.subtype in ("F4", "F5"))
    ]
    mc = Counter(r.metrics[0] for r in metric_rows)
    mtot = sum(mc.values()) or 1
    out["metrics"] = {
        "distinct": len(mc),
        "max_share": round(max(mc.values(), default=0) / mtot, 4),
        "top": mc.most_common(3),
        "met": len(mc) >= t["distinct_metrics_min"]
        and max(mc.values(), default=0) / mtot <= t["metric_share_max"],
    }
    tpl: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        tpl[r.subtype].add(r.template_id)
    out["templates"] = {
        "per_subtype": {s: len(v) for s, v in sorted(tpl.items())},
        "total": sum(len(v) for v in tpl.values()),  # summed over subtypes, as the target is
        "met": bool(tpl)
        and min(len(v) for v in tpl.values()) >= t["templates_per_subtype_min"]
        and sum(len(v) for v in tpl.values()) >= t["templates_total_min"],
    }
    person = sum(r.author != "generator" for r in rows)
    para = sum(r.paraphrased for r in rows)
    out["phrasing"] = {
        "paraphrased": round(para / n, 4) if n else 0.0,
        "template": round((n - para - person) / n, 4) if n else 0.0,
        "person_written": round(person / n, 4) if n else 0.0,
        "by_author": dict(Counter(r.author for r in rows)),
    }
    worst = 0.0
    by_sub: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        by_sub[r.subtype].append(r.question)
    for qs in by_sub.values():
        for i, a in enumerate(qs):
            for b in qs[i + 1 :]:
                worst = max(worst, jaccard(a, b))
    out["near_duplicates"] = {"max_jaccard": round(worst, 4), "met": worst <= 0.8}
    return out
