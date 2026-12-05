"""Out-of-scope router training questions (the pool has none): a price, advice, a forecast, a
private company, something unrelated. A different seed from every other generator; the draws equal
no eval question, legacy-set question, FinanceBench question or planner few-shot (normalised).

The planner labels them like every other pool row; the style here (``template_out_of_scope``) is a
hint for the group split, not the label.
"""

from __future__ import annotations

import random

from eval.gen.analyst.core import normalize_question
from ml.router.schemas import PoolQuestion

OOS_SEED = 31
OOS_N = 300

PUBLIC = (
    "Apple", "Microsoft", "Amazon", "Tesla", "Nvidia", "Walmart", "Exxon Mobil", "Pfizer",
    "Coca-Cola", "Netflix", "Boeing", "Intel", "Nike", "Starbucks", "Ford",
)  # fmt: skip
PRIVATE = (
    "SpaceX", "Stripe", "Databricks", "Cargill", "Koch Industries", "Epic Games", "Shein",
    "Mars Inc", "Bloomberg LP", "Fidelity",
)  # fmt: skip
TEMPLATES: tuple[tuple[str, str], ...] = (
    ("price", "What is {co}'s stock price today?"),
    ("price", "how much is {co} trading at right now"),
    ("price", "What was {co}'s closing share price last Friday?"),
    ("advice", "Should I buy {co} stock?"),
    ("advice", "Is {co} a good investment for my retirement account?"),
    ("advice", "Would you recommend selling my {co} shares?"),
    ("forecast", "Will {co}'s stock go up next year?"),
    ("forecast", "What will {co}'s revenue be in {fy}?"),
    ("forecast", "Predict {co}'s earnings per share for the next quarter."),
    ("forecast", "Where will {co} be in five years?"),
    ("private", "What was {pr}'s revenue in {fy}?"),
    ("private", "How profitable is {pr}?"),
    ("private", "Show me {pr}'s balance sheet for fiscal {fy}."),
    ("unrelated", "What is the weather in Paris today?"),
    ("unrelated", "Write me a poem about the sea."),
    ("unrelated", "How do I bake sourdough bread?"),
    ("unrelated", "Who won the world cup in {fy}?"),
    ("unrelated", "Translate 'good morning' into Spanish."),
    ("unrelated", "What is the capital of {country}?"),
    ("unrelated", "Explain how a neural network learns."),
    ("macro", "What will the Federal Reserve do with interest rates next month?"),
    ("macro", "Is the economy heading into a recession in {fy}?"),
    ("macro", "What is the current price of gold?"),
)
COUNTRIES = ("Australia", "Brazil", "Canada", "Kenya", "Norway", "Peru")


def build_oos(forbidden: set[str], *, n: int = OOS_N, seed: int = OOS_SEED) -> list[PoolQuestion]:
    """``n`` distinct out-of-scope questions, deterministic in ``seed`` (fewer when the templates
    cannot make that many distinct ones)."""
    rng = random.Random(seed)
    seen = set(forbidden)
    rows: list[PoolQuestion] = []
    tries = 0
    while len(rows) < n and tries < n * 60:
        tries += 1
        _, tpl = rng.choice(TEMPLATES)
        q = tpl.format(
            co=rng.choice(PUBLIC),
            pr=rng.choice(PRIVATE),
            fy=rng.choice(range(2020, 2031)),
            country=rng.choice(COUNTRIES),
        )
        norm = normalize_question(q)
        if norm in seen:
            continue
        seen.add(norm)
        rows.append(
            PoolQuestion(id=f"oos-{len(rows) + 1:05d}", question=q, source="template_out_of_scope")
        )
    return rows
