"""The router pool: about 2,000 fresh template draws plus paraphrases, with no label.

A different seed from the eval set (``POOL_SEED`` 29, the eval set uses 13), the three route
styles (numeric, narrative, hybrid) and short messy forms a real user types. The planner labels
the questions later. No question may equal (case and punctuation normalised) a question of any
``analyst_v2`` split, a legacy set, FinanceBench or a planner few-shot: ``build_pool`` takes the
set of forbidden normalised questions and never emits one, nor the same question twice.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from eval.gen.analyst.core import normalize_question
from eval.gen.analyst.metrics import METRICS, RATIOS
from eval.gen.analyst.phrasing import DriftCheck
from eval.gen.analyst.source import CompanyInfo
from eval.gen.make_numeric_set import _words, distinctive_token

POOL_SEED = 29
POOL_N = 2000
SHARES = {"numeric": 0.4, "narrative": 0.3, "hybrid": 0.3}
YEARS = tuple(range(2020, 2026))

TOPICS = (
    "supply chain disruption", "cybersecurity incidents", "pending litigation",
    "climate and environmental regulation", "foreign currency exposure", "interest rate risk",
    "competition", "customer concentration", "labor costs and hiring", "share repurchases",
    "pension obligations", "goodwill impairment", "revenue recognition policy",
    "tariffs and trade restrictions", "acquisitions and integration", "inflation",
    "product recalls and safety", "data privacy regulation", "liquidity and capital resources",
    "debt covenants", "dividend policy", "artificial intelligence", "the outlook for next year",
    "segment performance", "restructuring charges",
)  # fmt: skip
NUMERIC = (
    "What was {co}'s {m} in fiscal year {fy}?",
    "{co} {m} {fy}",
    "how much {m} did {co} report for fy{fy}?",
    "By what percentage did {co}'s {m} change from fiscal year {py} to fiscal year {fy}?",
    "Compare {co} and {co2} on {m} for fiscal year {fy}.",
    "Which had the higher {m} in fiscal {fy}, {co} or {co2}?",
    "What is {co}'s {r} for {fy}?",
    "{tk} {r} fy{fy}",
    "Rank {co}, {co2} and {co3} by {m} in fiscal year {fy}.",
    "What was the compound annual growth rate of {co}'s {m} from {y3} to {fy}?",
    "Show me {co}'s {m} for each of the last three fiscal years ending {fy}.",
    "did {co}'s {m} go up or down in {fy}",
)
NARRATIVE = (
    "What did {co} say about {t} in its fiscal year {fy} 10-K?",
    "How does {co} describe {t} in the {fy} annual report?",
    "{co} {t} risk factor {fy}",
    "Summarise what management says about {t} at {co} for fiscal {fy}.",
    "what are the main points on {t} in {co}'s {fy} filing?",
    "According to {co}'s 10-K for {fy}, how is {t} affecting the business?",
    "Does {co} discuss {t} in fiscal year {fy}? What does it say?",
)
HYBRID = (
    "Why did {co}'s {m} change in fiscal year {fy}, and what did management say about it?",
    "What was {co}'s {m} in fiscal year {fy}, and how does the 10-K explain the movement?",
    "{co} {m} {fy} and the reasons given for the change",
    "How did {co}'s {m} compare with the prior year in {fy}, and what drove it according to the "
    "filing?",
    "Give me {co}'s {fy} {m} and what the company says about {t}.",
    "Did {co}'s {m} rise in {fy}? What does the annual report say caused it?",
)


@dataclass(frozen=True)
class PoolRow:
    id: str
    question: str
    source: str
    kind: str  # numeric | narrative | hybrid (the style it was drawn from; not a label)


def _fill(tpl: str, rng: random.Random, cos: Sequence[CompanyInfo], metrics: list[str]) -> str:
    co, co2, co3 = rng.sample(list(cos), 3)
    fy = rng.choice(YEARS)
    name = rng.choice(metrics)
    label = METRICS[name].label if name in METRICS else RATIOS[name].label
    ratio = RATIOS[rng.choice(sorted(RATIOS))].label
    return tpl.format(
        co=co.name, co2=co2.name, co3=co3.name, tk=co.ticker or co.name, m=label, r=ratio,
        fy=fy, py=fy - 1, y3=fy - 3, t=rng.choice(TOPICS),
    )  # fmt: skip


def build_pool(
    companies: Sequence[CompanyInfo],
    forbidden: set[str],
    *,
    n: int = POOL_N,
    seed: int = POOL_SEED,
) -> list[PoolRow]:
    """``n`` template draws (40% numeric, 30% narrative, 30% hybrid), deterministic in ``seed``."""
    if len(companies) < 3:
        raise ValueError("the router pool needs at least three companies")
    rng = random.Random(seed)
    metrics = sorted(METRICS)
    banks = {"numeric": NUMERIC, "narrative": NARRATIVE, "hybrid": HYBRID}
    quota = {k: round(n * s) for k, s in SHARES.items()}
    quota["numeric"] += n - sum(quota.values())
    seen = set(forbidden)
    rows: list[PoolRow] = []
    for kind, want in quota.items():
        made, tries = 0, 0
        while made < want and tries < want * 50:
            tries += 1
            q = _fill(rng.choice(banks[kind]), rng, companies, metrics)
            norm = normalize_question(q)
            if norm in seen:
                continue
            seen.add(norm)
            rows.append(PoolRow(f"rp-{len(rows) + 1:05d}", q, f"template_{kind}", kind))
            made += 1
    return rows


def pool_drift_check(question: str, companies: Sequence[CompanyInfo]) -> DriftCheck:
    """A paraphrase must keep each named company's distinctive word and every year."""
    low = question.lower()
    needed = []
    for c in companies:
        if c.name.lower() in low:
            needed.append((distinctive_token(c.name), _words(c.ticker or "")))
    years = [y for y in (str(y) for y in range(2015, 2030)) if y in question]

    def check(text: str) -> str | None:
        words = set(_words(text))
        for token, ticker in needed:
            if not ((token and token in words) or (ticker and set(ticker) <= words)):
                return "company_lost"
        for y in years:
            if y not in text and f"fy{y[2:]}" not in text.lower():
                return f"year_lost:{y}"
        return None

    return check


def add_paraphrases(
    rows: list[PoolRow], paraphrases: dict[str, str], forbidden: set[str]
) -> list[PoolRow]:
    """Append accepted paraphrases (by source row id) that stay out of every forbidden set."""
    seen = {normalize_question(r.question) for r in rows} | forbidden
    out = list(rows)
    for r in rows:
        text = paraphrases.get(r.id)
        if text is None:
            continue
        norm = normalize_question(text)
        if norm in seen:
            continue
        seen.add(norm)
        out.append(PoolRow(f"rp-{len(out) + 1:05d}", text, "paraphrase", r.kind))
    return out


def pool_jsonl(rows: Sequence[PoolRow]) -> str:
    import json

    def d(r: PoolRow) -> dict[str, Any]:
        return {"id": r.id, "question": r.question, "source": _public_source(r)}

    return "".join(json.dumps(d(r), ensure_ascii=False) + "\n" for r in rows)


def _public_source(r: PoolRow) -> str:
    return "paraphrase" if r.source == "paraphrase" else r.source
