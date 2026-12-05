"""Request and response models of the API (05_data_contracts.md section 5).

The two additions to the contract (recorded as requests in docs/plan/M08_api_quality.md section 9):
``AskRequest.previous`` (the stateless follow-up: the caller sends the previous turn back) and
``AskResponse.caveats`` (``Answer.caveats`` of 05 section 4.3, which the UI shows). Money in a
response is a float for display only; ``usage_log`` stores numeric.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.engine.answer import Claim, Refusal
from app.engine.plan.schema import QueryPlan
from app.engine.verify.models import Checks


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid")

    composer: Literal["auto", "haiku", "sonnet"] = "auto"
    max_citations: int = Field(default=8, ge=1, le=20)
    include_plan: bool = True


class PreviousIn(BaseModel):
    """The turn before, sent back by the caller (the API and the engine keep no conversation)."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(max_length=500)
    plan: QueryPlan | None = None
    answer: str | None = Field(default=None, max_length=4000)


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str
    options: Options = Options()
    previous: PreviousIn | None = None


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(max_length=64)
    rating: Literal[-1, 1]
    comment: str | None = Field(default=None, max_length=2000)


class RedeemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invite_code: str = Field(max_length=64)


class RedeemResponse(BaseModel):
    api_key: str  # shown once


class Route(BaseModel):
    label: str
    source: str  # "planner": the learned router (M7) is not in the serving path yet
    confidence: float | None = None


class ClaimVerification(BaseModel):
    status: str
    action: str
    checks: Checks


class ClaimOut(Claim):
    verification: ClaimVerification | None = None


class Citation(BaseModel):
    n: int
    kind: Literal["fact", "chunk"]
    fact_ids: list[int] = []
    chunk_id: str | None = None
    label: str
    section: str | None = None
    quote: str | None = None
    source_url: str | None = None


class VerificationOut(BaseModel):
    status: str
    claims_total: int
    claims_verified: int
    claims_dropped: int


class UsageOut(BaseModel):
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class AskResponse(BaseModel):
    request_id: str
    trace_id: str
    route: Route
    plan: QueryPlan | None = None
    answer_markdown: str
    claims: list[ClaimOut] = []
    citations: list[Citation] = []
    caveats: list[str] = []
    verification: VerificationOut | None = None
    refusal: Refusal | None = None
    usage: UsageOut = UsageOut()
    latency_ms: dict[str, int] = {}
    corpus_version: int | None = None
    engine_version: str = ""
    cached: bool = False


class FactOut(BaseModel):
    fact_id: int
    company: str | None = None
    cik: int
    tag: str
    uom: str
    value: str  # a Decimal, as text
    fiscal_year: int
    fiscal_period: str
    period_start: str | None = None
    period_end: str
    form: str
    filed: str
    accession: str
    source_url: str


class ChunkOut(BaseModel):
    chunk_id: str
    company: str | None = None
    cik: int | None = None
    form: str | None = None
    fiscal_year: int | None = None
    section: str | None = None
    section_title: str | None = None
    text: str
    source_url: str | None = None


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    postgres: bool
    corpus_version: int | None = None
    engine: str
    router: str = "not_deployed"
    version: str = ""


def dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")
