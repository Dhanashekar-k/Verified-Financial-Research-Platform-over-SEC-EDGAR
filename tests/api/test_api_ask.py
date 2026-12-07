"""The API's features against a real Postgres, with the engine faked at the LLM boundary (M8 3.3
to 3.6): response contract, cache, single-flight, follow-ups, edge hardening, feedback, the admin
stub path, citations, telemetry rows and the OpenAPI snapshot."""

from __future__ import annotations

import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.api.db import Database
from tests.api_helpers import FakeEngine, bearer, wait_for

Q = "What was Example Corp's operating margin in fiscal 2023?"
SNAPSHOT = Path(__file__).with_name("openapi.snapshot.json")


def ask(client: TestClient, key: str, question: str = Q, **extra: Any):  # type: ignore[no-untyped-def]
    return client.post("/v1/ask", json={"question": question, **extra}, headers=bearer(key))


def test_ask_response_follows_the_contract(client: TestClient, api_key: str) -> None:
    r = ask(client, api_key)
    assert r.status_code == 200
    body = r.json()
    assert body["request_id"].startswith("req_") and len(body["trace_id"]) == 32
    assert body["route"]["source"] == "planner" and body["plan"]["intent"] == "hybrid"
    assert [c["id"] for c in body["claims"]] == ["c1", "c2"]
    fact, chunk = body["citations"]
    assert (fact["n"], fact["kind"], fact["fact_ids"]) == (1, "fact", [9001, 9002])
    assert fact["source_url"].endswith("/9000001/900000123000001/9000001-23-000001-index.htm")
    assert (chunk["n"], chunk["kind"], chunk["section"]) == (2, "chunk", "7")
    assert "#:~:text=" in chunk["source_url"] and chunk["quote"].startswith("Operating income")
    assert body["usage"] == {
        "llm_calls": 1, "input_tokens": 1000, "output_tokens": 100, "cost_usd": 0.01,
    }  # fmt: skip
    assert body["cached"] is False and body["engine_version"] == "fake-1"
    assert body["caveats"] and body["verification"] is None and body["refusal"] is None
    assert r.headers["x-request-id"] == body["request_id"]


def test_a_refusal_keeps_what_was_found(client: TestClient, api_key: str) -> None:
    body = ask(client, api_key, "What is the forecast stock price?").json()
    assert body["claims"] == [] and body["refusal"]["found"] and body["refusal"]["missing"]


def test_cache_hit_skips_the_engine_and_ignores_trailing_punctuation(
    client: TestClient, api_key: str, engine: FakeEngine, db: Database
) -> None:
    first = ask(client, api_key, "Operating margin FY2023?").json()
    second = ask(client, api_key, "  operating   margin fy2023 ").json()
    assert len(engine.calls) == 1
    assert (first["cached"], second["cached"]) == (False, True)
    assert second["request_id"] != first["request_id"] and second["usage"]["cost_usd"] == 0
    assert second["answer_markdown"] == first["answer_markdown"]
    assert wait_for(lambda: _count(db, "usage_log WHERE cached") == 1)
    other = ask(client, api_key, "Operating margin FY2022?").json()  # a different question
    assert other["cached"] is False and len(engine.calls) == 2


def test_concurrent_identical_questions_share_one_engine_call(
    make_client: Any, api_key: str, engine: FakeEngine
) -> None:
    client = make_client(rate_capacity=100.0)
    engine.gate = threading.Event()
    with ThreadPoolExecutor(8) as pool:
        futures = [
            pool.submit(ask, client, api_key, "Shared question about margins") for _ in range(8)
        ]
        assert wait_for(lambda: len(engine.calls) >= 1)
        time.sleep(0.5)  # the followers are now waiting on the leader's lock
        engine.gate.set()
        results = [f.result().json() for f in futures]
    assert len(engine.calls) == 1
    assert sorted(r["cached"] for r in results) == [False] + [True] * 7


def test_a_follow_up_sends_the_previous_turn_to_the_engine(
    client: TestClient, api_key: str, engine: FakeEngine
) -> None:
    first = ask(client, api_key).json()
    follow = ask(
        client,
        api_key,
        "And for operating income?",
        previous={"question": Q, "plan": first["plan"], "answer": first["answer_markdown"]},
    )
    assert follow.status_code == 200
    question, previous = engine.calls[-1]
    assert question == "And for operating income?"
    assert previous is not None and previous.question == Q
    assert previous.plan is not None and previous.plan.metrics == ["operating_margin"]
    alone = ask(client, api_key, "And for operating income?").json()  # same words, no previous
    assert alone["cached"] is False  # the previous turn is part of the cache key
    bad = ask(client, api_key, "x", previous={"question": Q, "plan": {"intent": "nonsense"}})
    assert bad.status_code == 400 and bad.json()["code"] == "invalid_question"


def test_question_and_body_limits_and_error_shapes(client: TestClient, api_key: str) -> None:
    assert ask(client, api_key, "x" * 501).json()["code"] == "invalid_question"
    assert ask(client, api_key, "   ").status_code == 400
    big = client.post("/v1/ask", content=b"{" + b" " * 9000 + b"}", headers=bearer(api_key))
    assert big.status_code == 413
    assert client.post("/v1/ask", json={"nope": 1}, headers=bearer(api_key)).status_code == 400
    assert client.get("/v1/nothing").status_code == 404
    assert client.get("/v1/nothing").headers["content-type"].startswith("application/problem+json")


def test_origin_verify_and_cors(make_client: Any, api_key: str) -> None:
    client = make_client(origin_verify="s3cret", cors_origin="https://d1.cloudfront.net")
    assert ask(client, api_key).status_code == 403  # no X-Origin-Verify
    ok = client.post(
        "/v1/ask",
        json={"question": Q},
        headers={
            **bearer(api_key),
            "X-Origin-Verify": "s3cret",
            "Origin": "https://d1.cloudfront.net",
        },
    )
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == "https://d1.cloudfront.net"
    evil = client.options(
        "/v1/ask",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST",
                 "X-Origin-Verify": "s3cret"},
    )  # fmt: skip
    assert "access-control-allow-origin" not in evil.headers


def test_health_reports_postgres_and_engine(client: TestClient) -> None:
    body = client.get("/v1/health").json()
    assert body["status"] == "ok" and body["postgres"] is True and body["engine"] == "mock"
    assert body["router"] == "not_deployed"


def test_feedback_is_stored_for_the_owner_only(
    client: TestClient, api_key: str, db: Database
) -> None:
    from app.api import auth
    from tests.api_helpers import PEPPER

    rid = ask(client, api_key).json()["request_id"]
    assert wait_for(lambda: _count(db, "usage_log") == 1)
    r = client.post(
        "/v1/feedback", json={"request_id": rid, "rating": -1, "comment": "wrong year"},
        headers=bearer(api_key),
    )  # fmt: skip
    assert r.status_code == 204
    with db.conn() as c:
        assert c.execute("SELECT rating, comment FROM feedback").fetchone() == (-1, "wrong year")
    (code,) = auth.create_invites(db, PEPPER, "other tester")
    other = auth.redeem(db, PEPPER, code)
    assert other is not None
    stolen = client.post(
        "/v1/feedback", json={"request_id": rid, "rating": 1}, headers=bearer(other)
    )
    assert stolen.status_code == 404
    unknown = client.post(
        "/v1/feedback", json={"request_id": "req_none", "rating": 1}, headers=bearer(api_key)
    )
    assert unknown.status_code == 404
    bad_rating = client.post(
        "/v1/feedback", json={"request_id": rid, "rating": 5}, headers=bearer(api_key)
    )
    assert bad_rating.status_code == 400


def test_a_request_keeps_one_feedback_row_that_a_comment_updates(
    client: TestClient, api_key: str, db: Database
) -> None:
    """The thumbs click saves the rating at once; the comment, sent later, updates that row."""
    rid = ask(client, api_key).json()["request_id"]
    assert wait_for(lambda: _count(db, "usage_log") == 1)

    def post(**body: Any) -> int:
        payload = {"request_id": rid, **body}
        return client.post("/v1/feedback", json=payload, headers=bearer(api_key)).status_code

    def rows() -> list[tuple[Any, ...]]:
        with db.conn() as c:
            return c.execute("SELECT rating, comment FROM feedback").fetchall()

    assert post(rating=1) == 204 and rows() == [(1, None)]
    assert post(rating=1, comment="clear") == 204 and rows() == [(1, "clear")]
    assert post(rating=-1) == 204 and rows() == [(-1, "clear")]  # a changed mind keeps the words
    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(lambda _: post(rating=1), range(8))) == {204}
    assert rows() == [(1, "clear")]


def test_admin_stub_path_needs_the_token_and_costs_nothing(
    client: TestClient, api_key: str, engine: FakeEngine, db: Database
) -> None:
    denied = client.post(
        "/v1/ask", json={"question": Q}, headers={**bearer(api_key), "X-Stub-LLM": "1"}
    )
    assert denied.status_code == 403
    admin = {**bearer(api_key), "X-Stub-LLM": "1", "X-Admin-Token": "admin-secret"}
    codes = [
        client.post("/v1/ask", json={"question": f"stub {i}"}, headers=admin).status_code
        for i in range(8)  # past the real burst of 5: the stub path is not rate limited
    ]
    assert codes == [200] * 8 and engine.calls == []
    assert _count(db, "api_spend") == 0
    real = ask(client, api_key)  # the stub cache scope never serves a real request
    assert real.json()["cached"] is False and len(engine.calls) == 1


def test_citation_drawer_endpoints(client: TestClient, api_key: str) -> None:
    chunk = client.get("/v1/chunks/9000001-23-000001%237%230001", headers=bearer(api_key))
    assert chunk.status_code == 200 and "Fiscal 2023 results" in chunk.json()["text"]
    fact = client.get("/v1/facts/9001", headers=bearer(api_key)).json()
    assert (fact["tag"], fact["value"], fact["fiscal_year"]) == (
        "OperatingIncomeLoss",
        "1000000000",
        2023,
    )
    assert client.get("/v1/facts/1", headers=bearer(api_key)).status_code == 404
    assert client.get("/v1/facts/9001").status_code == 401


def test_every_request_writes_usage_and_stage_rows(
    client: TestClient, api_key: str, db: Database
) -> None:
    rid = ask(client, api_key).json()["request_id"]
    assert wait_for(lambda: _count(db, "usage_log") == 1)
    with db.conn() as c:
        row = c.execute(
            "SELECT route, cached, n_claims, cost_usd, engine_version, error, trace_id "
            "FROM usage_log WHERE request_id = %s", (rid,),
        ).fetchone()  # fmt: skip
        stages = {
            r[0] for r in c.execute("SELECT stage FROM api_stage_log WHERE request_id = %s", (rid,))
        }
    assert row[:6] == ("hybrid", False, 2, Decimal("0.01"), "fake-1", None) and len(row[6]) == 32
    assert {"api.rate_limit", "api.cache", "api.spend", "api.engine", "api.build"} <= stages


def test_openapi_matches_the_committed_snapshot(client: TestClient) -> None:
    """Contract drift fails here: update the snapshot only after 05_data_contracts.md changed."""
    current = json.dumps(client.get("/openapi.json").json(), indent=1, sort_keys=True) + "\n"
    if os.environ.get("UPDATE_OPENAPI_SNAPSHOT") == "1":
        SNAPSHOT.write_text(current)
    assert current == SNAPSHOT.read_text(), "the API schema changed; update the contract first"


def _count(db: Database, table_where: str) -> int:
    with db.conn() as c:
        return int(c.execute(f"SELECT count(*) FROM {table_where}").fetchone()[0])


def test_the_ui_is_served_by_the_api(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200 and "Filings Q&amp;A" in page.text
    assert page.headers["cache-control"] == "no-cache"
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/lib.js").status_code == 200
