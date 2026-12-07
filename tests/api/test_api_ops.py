"""make llm-spend, latency-report and usage-report read usage_log and api_stage_log (M8, M11)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.api import ops
from app.api.db import Database
from tests.api_helpers import bearer, wait_for


def test_reports_over_real_requests_and_not_measured_when_empty(
    client: TestClient, api_key: str, db: Database
) -> None:
    empty = ops.usage_report(db, datetime.now(UTC).date())
    assert empty["n_questions"] == 0 and empty["helpful_rate"] == ops.NOT_MEASURED
    assert empty["p95_latency_ms"] == ops.NOT_MEASURED

    ids = []
    for q in ("margin FY2023", "margin FY2023", "forecast stock price"):
        r = client.post("/v1/ask", json={"question": q}, headers=bearer(api_key))
        ids.append(r.json()["request_id"])
    assert wait_for(lambda: _n(db, "usage_log") == 3)
    client.post("/v1/feedback", json={"request_id": ids[0], "rating": 1}, headers=bearer(api_key))
    client.post("/v1/feedback", json={"request_id": ids[2], "rating": -1}, headers=bearer(api_key))

    report = ops.usage_report(db, datetime.now(UTC).date())
    assert report["n_users"] == 1 and report["n_questions"] == 3
    assert report["helpful_rate"] == 0.5 and report["n_rated"] == 2
    assert round(report["refusal_rate"], 4) == 0.3333  # the forecast question is refused
    assert round(report["cache_hit_rate"], 4) == 0.3333  # the repeated question
    assert isinstance(report["p50_latency_ms"], int)

    spend = ops.llm_spend(db)
    assert spend["per_day"][0]["requests"] == 3 and spend["per_day"][0]["cache_hits"] == 1
    assert spend["per_day"][0]["cost_usd"] == "0.020000"  # two uncached runs at 0.01
    lat = ops.latency_report(db)
    assert {r["route"] for r in lat["per_route"]} == {"hybrid", "unrouted"}
    assert any(s["stage"] == "api.engine" for s in lat["per_stage_uncached"])


def _n(db: Database, table: str) -> int:
    with db.conn() as c:
        return int(c.execute(f"SELECT count(*) FROM {table}").fetchone()[0])


def test_usage_report_leaves_internal_tenants_out_of_every_figure(
    client: TestClient, api_key: str, db: Database
) -> None:
    for q in ("margin FY2023", "forecast stock price"):
        client.post("/v1/ask", json={"question": q}, headers=bearer(api_key))
    assert wait_for(lambda: _n(db, "usage_log") == 2)
    with db.conn() as c:
        (name,) = c.execute(
            "SELECT t.name FROM usage_log u JOIN tenants t USING (tenant_id) LIMIT 1"
        ).fetchone()
    today = datetime.now(UTC).date()
    inside = ops.usage_report(db, today)
    assert inside["n_users"] == 1 and inside["n_questions"] == 2
    assert inside["internal_tenants_excluded"] == [] and inside["n_questions_excluded"] == 0
    outside = ops.usage_report(db, today, [name])
    assert outside["internal_tenants_excluded"] == [name]
    assert outside["n_users"] == 0 and outside["n_questions"] == 0
    assert outside["n_questions_excluded"] == 2
    assert outside["refusal_rate"] == outside["helpful_rate"] == ops.NOT_MEASURED
