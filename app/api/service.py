"""``POST /v1/ask``: the order of the guards, the cache and the engine (M8, ADR-070).

    validate -> rate limit -> tenant daily cap -> cache / single-flight
        -> [leader only] reserve spend -> engine -> reconcile spend -> cache

A cache hit costs no model call, so it does not touch the spend guard. The admin stub path
(``X-Stub-LLM`` with ``X-Admin-Token``) skips the limits and the spend guard (it costs nothing) and
uses its own cache scope, so a load run never fills the real cache.
"""

from __future__ import annotations

import hmac
import time
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from app.api import limits
from app.api.assemble import build_response, with_cited
from app.api.auth import Principal
from app.api.cache import AnswerCache, cache_key, previous_digest
from app.api.config import Settings
from app.api.db import Database
from app.api.engines import MOCK_EVIDENCE, AnswerEngine, EngineRun, StubEngine
from app.api.errors import ApiError
from app.api.evidence import Evidence
from app.api.schemas import AskRequest, AskResponse
from app.api.telemetry import StageCollector, api_span, current_trace_id
from app.engine.previous import PreviousTurn

COMPOSER_ROLES = {"haiku": "planner", "sonnet": "composer"}
FULL_CITATIONS = 20


@dataclass
class UsageRecord:
    """What ``usage_log`` and ``api_stage_log`` get written after the response."""

    request_id: str
    tenant_id: int | None
    question: str
    trace_id: str
    response: dict[str, Any] | None
    cached: bool
    latency_ms: int
    error: str | None = None
    stages: list[Any] | None = None


class AskService:
    def __init__(
        self,
        settings: Settings,
        db: Database,
        engine: AnswerEngine,
        evidence: Evidence,
        collector: StageCollector,
        corpus_version: Any,
        stub_engine: AnswerEngine | None = None,
    ) -> None:
        self.s, self.db, self.engine, self.evidence = settings, db, engine, evidence
        self.cache = AnswerCache(db, settings.cache_ttl_days, max(2, settings.pool_max // 3))
        self.collector, self.corpus_version = collector, corpus_version
        self._stub: AnswerEngine = stub_engine or StubEngine(settings.stub_delay_ms)

    # --- helpers ----------------------------------------------------------------------------

    def is_admin(self, token: str | None) -> bool:
        return bool(self.s.admin_token) and hmac.compare_digest(
            (token or "").encode(), self.s.admin_token.encode()
        )

    def validate_question(self, question: str) -> str:
        q = question.strip()
        if not q:
            raise ApiError(400, "invalid_question", "The question is empty.")
        if len(q) > self.s.max_question_chars:
            raise ApiError(
                400,
                "invalid_question",
                f"The question is {len(q)} characters; the limit is {self.s.max_question_chars}.",
            )
        return q

    def _previous(self, body: AskRequest) -> PreviousTurn | None:
        p = body.previous
        if p is None:
            return None
        return PreviousTurn(question=p.question, plan=p.plan, answer=p.answer)

    # --- the request -----------------------------------------------------------------------

    def ask(
        self, principal: Principal, body: AskRequest, request_id: str, *, stub: bool
    ) -> tuple[AskResponse, UsageRecord]:
        t0 = time.perf_counter()
        question = self.validate_question(body.question)
        previous = self._previous(body)
        self.collector.watch(current_trace_id())
        trace_hex = f"{current_trace_id():032x}"
        record = UsageRecord(request_id, principal.tenant_id, question, trace_hex, None, False, 0)
        bucket = f"key:{principal.key_id}"
        took_token = took_day = False
        day = limits.utc_now().date()
        try:
            if not stub:
                with api_span("api.rate_limit"):
                    ok, retry = limits.take_token(
                        self.db,
                        bucket,
                        capacity=self.s.rate_capacity,
                        refill_per_hour=self.s.rate_refill_per_hour,
                    )
                    if not ok:
                        raise ApiError(
                            429, "rate_limited", "Too many questions; slow down.",
                            headers={"Retry-After": str(retry)}, extra={"retry_after": retry},
                        )  # fmt: skip
                    took_token = True
                    if not limits.take_daily_question(
                        self.db, principal.tenant_id, principal.daily_question_cap, day
                    ):
                        raise ApiError(
                            429, "daily_cap_reached",
                            f"You have used your {principal.daily_question_cap} questions for "
                            "today (UTC). Try again tomorrow.",
                            headers={"Retry-After": str(limits.seconds_until_utc_midnight())},
                        )  # fmt: skip
                    took_day = True
            engine = self._stub if stub else self.engine
            evidence = MOCK_EVIDENCE if stub and self.s.engine == "mock" else self.evidence
            corpus = None if stub else self.corpus_version()
            prev_key = (
                previous_digest(previous.question, previous.plan.model_dump_json())
                if previous and previous.plan
                else (previous_digest(previous.question, "") if previous else "")
            )
            key = cache_key(
                question,
                scope="stub" if stub else "public",
                corpus_version=corpus,
                engine_version=engine.version,
                previous=prev_key,
                composer=body.options.composer,
            )

            def compute() -> dict[str, Any]:
                return self._compute(
                    engine, evidence, question, previous, body, key, corpus, request_id, stub, t0
                )

            with api_span("api.cache") as span:
                full, role = self.cache.single_flight(
                    key, compute, wait_s=self.s.singleflight_wait_s
                )
                span.set_attribute("cache_hit", role != "leader")
                span.set_attribute("role", role)
        except ApiError as err:
            if err.code != "rate_limited":
                self._refund(principal, bucket, day, took_token, took_day)
            record.error = err.code
            record.latency_ms = round((time.perf_counter() - t0) * 1000)
            record.stages = self.collector.pop(current_trace_id())
            raise _WithRecord(err, record) from err
        except Exception as err:
            self._refund(principal, bucket, day, took_token, took_day)
            record.error = "internal"
            record.latency_ms = round((time.perf_counter() - t0) * 1000)
            record.stages = self.collector.pop(current_trace_id())
            raise _WithRecord(err, record) from err

        cached = role != "leader"
        total_ms = (time.perf_counter() - t0) * 1000
        resp = AskResponse.model_validate(full)
        resp.request_id, resp.trace_id, resp.cached = request_id, trace_hex, cached
        resp.citations = with_cited(
            resp.answer_markdown, resp.citations, body.options.max_citations
        )
        if not body.options.include_plan:
            resp.plan = None
        if cached:
            resp.usage = type(resp.usage)()
            resp.latency_ms = {"total": round(total_ms)}
        record.response, record.cached = resp.model_dump(mode="json"), cached
        record.latency_ms = round(total_ms)
        record.stages = self.collector.pop(current_trace_id())
        return resp, record

    def _refund(
        self, principal: Principal, bucket: str, day: date, took_token: bool, took_day: bool
    ) -> None:
        """A request that returned no answer (budget reached, busy, failed) does not use up the
        tester's quota. The daily-cap refusal itself never took the day's count."""
        if took_token:
            limits.refund_token(self.db, bucket, self.s.rate_capacity)
        if took_day:
            limits.refund_daily_question(self.db, principal.tenant_id, day)

    def _compute(
        self,
        engine: AnswerEngine,
        evidence: Evidence,
        question: str,
        previous: PreviousTurn | None,
        body: AskRequest,
        key: str,
        corpus: int | None,
        request_id: str,
        stub: bool,
        t0: float,
    ) -> dict[str, Any]:
        day = limits.utc_now().date()
        estimate = Decimal(0)
        if not stub:
            with api_span("api.spend") as span:
                estimate = limits.estimate_cost(self.db, self.s.default_cost_estimate_usd)
                if not limits.reserve(self.db, estimate, self.s.daily_spend_cap_usd, day):
                    raise ApiError(
                        503, "spend_cap_reached",
                        "The service has reached its daily budget for answers. "
                        "Please try again tomorrow.",
                    )  # fmt: skip
                span.set_attribute("estimate_usd", float(estimate))
        composer = COMPOSER_ROLES.get(body.options.composer, self.s.composer)
        try:
            with api_span("api.engine"):
                run: EngineRun = engine.run(question, previous, composer)
        except ApiError as err:
            if err.code == "busy":  # nothing ran: give the reservation back
                limits.reconcile(self.db, estimate, Decimal(0), day)
            raise
        # Any other failure keeps the reservation: the model calls that happened are unknown, so
        # the guard assumes the estimate was spent (fail safe).
        actual = sum((u.cost_usd for u in run.usage), start=Decimal(0))
        if not stub:
            limits.reconcile(self.db, estimate, actual, day)
        with api_span("api.build"):
            resp = build_response(
                run,
                evidence,
                request_id=request_id,
                trace_id="",
                corpus_version=corpus,
                engine_version=engine.version,
                max_citations=FULL_CITATIONS,
                include_plan=True,
                total_ms=(time.perf_counter() - t0) * 1000,
            )
        full = resp.model_dump(mode="json")
        self.cache.put(key, full, corpus)
        return full


class _WithRecord(Exception):
    """Carries the usage record out of a failed request so the route can log it, then re-raise."""

    def __init__(self, original: Exception, record: UsageRecord) -> None:
        super().__init__(str(original))
        self.original, self.record = original, record


def write_usage(db: Database, rec: UsageRecord) -> None:
    """usage_log (one row) and api_stage_log (one row per span); runs after the response."""
    r = rec.response or {}
    usage = r.get("usage") or {}
    verification = r.get("verification") or {}
    refusal = r.get("refusal")
    with db.conn() as c, c.transaction():
        c.execute(
            "INSERT INTO usage_log (request_id, tenant_id, question, route, route_source, "
            "route_conf, verification_status, n_claims, n_dropped, refused, cached, latency_ms, "
            "input_tokens, output_tokens, cost_usd, corpus_version, engine_version, trace_id, "
            "error) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT DO NOTHING",
            (
                rec.request_id, rec.tenant_id, rec.question, (r.get("route") or {}).get("label"),
                (r.get("route") or {}).get("source"), (r.get("route") or {}).get("confidence"),
                verification.get("status"), len(r.get("claims") or []) if r else None,
                verification.get("claims_dropped"), refusal is not None if r else None,
                rec.cached, rec.latency_ms, usage.get("input_tokens"), usage.get("output_tokens"),
                usage.get("cost_usd"), r.get("corpus_version"), r.get("engine_version"),
                rec.trace_id, rec.error,
            ),
        )  # fmt: skip
        for s in rec.stages or []:
            c.execute(
                "INSERT INTO api_stage_log (request_id, stage, duration_ms, model, input_tokens, "
                "output_tokens, cost_usd, attrs) VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb)",
                (
                    rec.request_id, s.stage, s.duration_ms, s.model, s.input_tokens,
                    s.output_tokens, s.cost_usd, _json(s.attrs),
                ),
            )  # fmt: skip


def _json(d: dict[str, Any]) -> str:
    import json

    return json.dumps(d, default=str)
