"""API pieces that need no database: cache keys, citations, the error shapes, the edge middleware
(origin check and body limit), the JSON log formatter."""

from __future__ import annotations

import json
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.assemble import citation_for
from app.api.cache import cache_key, normalize, previous_digest
from app.api.config import Settings
from app.api.engines import MOCK_EVIDENCE, canned_answer
from app.api.errors import install_error_handlers
from app.api.evidence import ChunkInfo, chunk_url, filing_url
from app.api.main import EdgeMiddleware
from app.api.telemetry import JsonFormatter


@pytest.mark.parametrize(
    "a,b",
    [
        ("What was Apple's revenue?", "what was apple's   revenue"),
        ("Revenue FY2023 ?!", "revenue fy2023"),
    ],
)
def test_normalize_makes_cosmetic_variants_equal(a: str, b: str) -> None:
    assert normalize(a) == normalize(b)


@pytest.mark.parametrize(
    "a,b",
    [
        ("Apple 2023 revenue", "Apple, 2023 revenue"),  # internal punctuation is kept
        ("Apple revenue 2023", "Apple revenue 2022"),
        ("revenue of A.B.", "revenue of AB"),
    ],
)
def test_normalize_never_merges_different_questions(a: str, b: str) -> None:
    assert normalize(a) != normalize(b)


def test_cache_key_changes_with_corpus_engine_scope_and_previous() -> None:
    base = {"corpus_version": 7, "engine_version": "0.7.0"}
    k = cache_key("q", **base)
    assert k == cache_key("Q?", **base)
    assert k != cache_key("q", corpus_version=8, engine_version="0.7.0")  # a reload invalidates
    assert k != cache_key("q", corpus_version=7, engine_version="0.7.1")
    assert k != cache_key("q", scope="stub", **base)
    assert k != cache_key("q", previous=previous_digest("p", "{}"), **base)
    assert k != cache_key("q", composer="haiku", **base)


def test_citations_for_a_fact_a_chunk_and_a_missing_row() -> None:
    answer, _ = canned_answer("margin?", None)
    facts = MOCK_EVIDENCE.facts([9001, 9002])
    chunks = MOCK_EVIDENCE.chunks(["9000001-23-000001#7#0001"])
    fact = citation_for(1, answer.claims[0], facts, chunks)
    assert fact.kind == "fact" and "OperatingIncomeLoss, FY2023 (10-K)" in fact.label
    assert fact.source_url == filing_url(9_000_001, "9000001-23-000001")
    text = citation_for(2, answer.claims[1], facts, chunks)
    assert text.kind == "chunk" and text.section == "7" and text.quote
    gone = citation_for(2, answer.claims[1], {}, {})  # the row was removed after the answer
    assert gone.kind == "chunk" and gone.source_url is None and gone.quote == text.quote


def test_chunk_url_prefers_the_anchor_then_a_text_fragment() -> None:
    info = ChunkInfo("c", 1, None, "10-K", 2023, "7", None, "t", "https://x/doc.htm", None)
    assert chunk_url(info) == "https://x/doc.htm"
    assert chunk_url(info, "net sales rose 5 percent").endswith(
        "#:~:text=net%20sales%20rose%205%20percent"
    )
    anchored = ChunkInfo("c", 1, None, "10-K", 2023, "7", None, "t", "https://x/doc.htm", "item7")
    assert chunk_url(anchored, "q") == "https://x/doc.htm#item7"


def _tiny_app(settings: Settings) -> TestClient:
    app = FastAPI()
    install_error_handlers(app)
    app.add_middleware(EdgeMiddleware, settings=settings)

    @app.post("/echo")
    async def echo(body: dict[str, str]) -> dict[str, str]:
        return body

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret detail /srv/app.py")

    @app.get("/v1/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return TestClient(app, raise_server_exceptions=False)


def test_unhandled_errors_are_problem_json_without_internals() -> None:
    r = _tiny_app(Settings(pepper="p")).get("/boom")
    assert r.status_code == 500 and r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["code"] == "internal" and r.json()["request_id"].startswith("req_")
    assert "secret" not in r.text and "app.py" not in r.text


def test_validation_errors_name_fields_not_values() -> None:
    r = _tiny_app(Settings(pepper="p")).post("/echo", json={"a": {"nested": "SECRET-VALUE"}})
    assert r.status_code == 400 and "SECRET-VALUE" not in r.text


def test_origin_secret_is_required_except_for_local_health() -> None:
    client = _tiny_app(Settings(pepper="p", origin_verify="s3"))
    assert client.get("/v1/health").status_code == 403  # the test client is not 127.0.0.1
    assert client.get("/v1/health", headers={"X-Origin-Verify": "bad"}).status_code == 403
    assert client.get("/v1/health", headers={"X-Origin-Verify": "s3"}).status_code == 200
    local = TestClient(client.app, client=("127.0.0.1", 5000))  # type: ignore[arg-type]
    assert local.get("/v1/health").status_code == 200
    assert local.get("/boom").status_code == 403


def test_body_limit_checks_the_declared_and_the_streamed_size() -> None:
    client = _tiny_app(Settings(pepper="p", max_body_bytes=100))
    assert client.post("/echo", json={"a": "x" * 50}).status_code == 200
    assert client.post("/echo", json={"a": "x" * 500}).status_code == 413

    def chunks():  # type: ignore[no-untyped-def]
        yield b'{"a": "' + b"x" * 80
        yield b"y" * 80 + b'"}'

    assert client.post("/echo", content=chunks()).status_code == 400  # no Content-Length


def test_json_logs_carry_the_request_id() -> None:
    rec = logging.LogRecord("edgarqa.api", logging.INFO, __file__, 1, "hello %s", ("x",), None)
    rec.request_id = "req_1"
    out = json.loads(JsonFormatter().format(rec))
    assert out["msg"] == "hello x" and out["request_id"] == "req_1" and "trace_id" in out


def test_the_stub_planner_builds_valid_plans_the_stub_composer_makes_no_claim() -> None:
    from app.api.stubs import StubLLM, stub_plan
    from app.engine.answer import Answer
    from app.engine.plan.schema import QueryPlan

    numeric = stub_plan("What was the revenue in fiscal 2023?")
    text = stub_plan("Describe the risks of export controls")
    assert numeric.intent == "numeric" and numeric.metrics and text.intent == "narrative"
    assert stub_plan("same question") == stub_plan("same question")  # deterministic
    seen = {stub_plan(f"revenue question {i}").companies[0].mention for i in range(40)}
    assert len(seen) > 3  # a load run spreads over several companies
    llm = StubLLM()
    msgs = [{"role": "user", "content": "q? revenue"}]
    plan, usage = llm.structured("planner", "s", msgs, QueryPlan)
    answer, _ = llm.structured("composer", "s", [], Answer)
    assert isinstance(plan, QueryPlan) and usage.cost_usd == 0
    assert answer.claims == [] and answer.refusal is not None
