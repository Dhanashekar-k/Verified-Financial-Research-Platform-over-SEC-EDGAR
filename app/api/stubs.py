"""The server-side stub LLM for load runs (M8 section 3.7; enabled only by the admin header).

``X-Stub-LLM: 1`` with ``X-Admin-Token`` runs the REAL engine pipeline (entity resolution, the plan
compiler's SQL over ``facts``, hybrid retrieval over ``chunks`` with the real embedder) with the two
model boundaries replaced:

- ``StubLLM`` stands in for the planner and the composer. The planner stub reads the question and
  builds a plan from fixed lists (a company, a metric, a year chosen by a hash of the question, so
  a load run spreads over the tables); the composer stub returns a refusal with no claim, so no
  tokens and no cost. What it measures is everything except the two model calls.
- ``StubReranker`` replaces the cross-encoder with a deterministic score, so T8c measures retrieval
  without the CPU reranker (the manual measures the reranker separately).

A load run therefore cannot say anything about model latency or answer quality; the live sample
(at most 50 uncached questions with the real models) does.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from app.engine.answer import Answer, Refusal
from app.engine.plan.schema import CompanyRef, PeriodRef, QueryPlan
from app.llm.types import Usage

COMPANIES = [
    "Apple",
    "Microsoft",
    "Amazon",
    "Alphabet",
    "Nvidia",
    "Walmart",
    "Exxon Mobil",
    "Pfizer",
]
NUMERIC_METRICS = ["revenue", "net_income", "operating_income", "gross_margin", "operating_margin"]
YEARS = [2020, 2021, 2022, 2023, 2024]
TEXT_WORDS = re.compile(r"\b(risk|risks|describe|discuss|why|drive|drove|driver|mention)\b", re.I)


def _pick(question: str, salt: str, options: Sequence[Any]) -> Any:
    h = int(hashlib.sha256(f"{salt}|{question}".encode()).hexdigest(), 16)
    return options[h % len(options)]


def stub_plan(question: str) -> QueryPlan:
    company = _pick(question, "company", COMPANIES)
    year = _pick(question, "year", YEARS)
    if TEXT_WORDS.search(question):
        return QueryPlan(
            intent="narrative",
            companies=[CompanyRef(mention=company)],
            periods=[PeriodRef(fiscal_year=year)],
            narrative_topics=["risk factors"],
            section_hints=["1A"],
        )
    return QueryPlan(
        intent="numeric",
        companies=[CompanyRef(mention=company)],
        periods=[PeriodRef(fiscal_year=year)],
        metrics=[_pick(question, "metric", NUMERIC_METRICS)],
        operation="value",
    )


_ZERO = Usage(
    model="stub", input_tokens=0, cache_write_tokens=0, cache_read_tokens=0,
    output_tokens=0, cost_usd=Decimal(0), latency_ms=0,
)  # fmt: skip


class StubLLM:
    """Quacks like ``LLMClient.structured``; never leaves the process."""

    mode = "stub"

    def structured(
        self,
        role_or_model: str,
        system: str,
        messages: list[dict[str, Any]],
        schema: type[BaseModel],
        *,
        max_tokens: int = 2048,
    ) -> tuple[Any, Usage]:
        if schema is QueryPlan:
            content = str(messages[-1]["content"])
            question = content.rsplit("QUESTION:", 1)[-1].strip()
            return stub_plan(question), _ZERO
        if schema is Answer:
            return (
                Answer(
                    answer_markdown="(stub composer)",
                    refusal=Refusal(reason="Stub composer: load run, no model was called."),
                ),
                _ZERO,
            )
        raise LookupError(f"no stub for {schema.__name__}")


class StubReranker:
    name = "stub"

    def score(self, query: str, passages: Sequence[str]) -> list[float]:
        return [1.0 / (1 + i) for i, _ in enumerate(passages)]
