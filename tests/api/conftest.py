"""Fixtures for the API integration tests: a real Postgres 17 (Testcontainers) and the real app.

Only the engine is replaced (``FakeEngine``): it is the LLM boundary. Auth, the rate limit, the
spend guard, the cache and single-flight all run against Postgres. Needs Docker; the container
is memory-capped because the Docker VM is shared with other projects.
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest

pytest.importorskip("testcontainers")
from fastapi.testclient import TestClient  # noqa: E402

from app.api import auth  # noqa: E402
from app.api.config import Settings  # noqa: E402
from app.api.db import Database  # noqa: E402
from app.api.engines import MOCK_EVIDENCE  # noqa: E402
from app.api.main import create_app  # noqa: E402
from tests.api_helpers import PEPPER, FakeEngine  # noqa: E402

TABLES = (
    "feedback, usage_log, api_stage_log, api_cache, api_spend, api_tenant_day, api_bucket, "
    "api_keys, invite_codes, tenants"
)


@pytest.fixture(scope="session")
def pg_dsn() -> Iterator[str]:
    try:
        from testcontainers.community.postgres import PostgresContainer
    except ImportError:  # older testcontainers
        from testcontainers.postgres import PostgresContainer  # type: ignore[no-redef]
    box = PostgresContainer("pgvector/pgvector:pg17", driver=None).with_kwargs(mem_limit="768m")
    with box as pg:
        yield pg.get_connection_url()


@pytest.fixture
def db(pg_dsn: str) -> Iterator[Database]:
    database = Database(pg_dsn, max_size=24)
    database.migrate()
    with database.conn() as c:
        c.execute(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE")
    yield database
    database.close()


@pytest.fixture
def engine() -> FakeEngine:
    return FakeEngine()


def make_settings(**over: Any) -> Settings:
    base: dict[str, Any] = {
        "pepper": PEPPER, "admin_token": "admin-secret", "engine": "mock",
        "default_cost_estimate_usd": Decimal("0.05"), "singleflight_wait_s": 5.0,
    }  # fmt: skip
    return Settings(**{**base, **over})


@pytest.fixture
def make_client(db: Database, engine: FakeEngine) -> Iterator[Any]:
    clients: list[TestClient] = []

    def build(**over: Any) -> TestClient:
        app = create_app(make_settings(**over), db=db, engine=engine, evidence=MOCK_EVIDENCE)
        client = TestClient(app, raise_server_exceptions=False)
        clients.append(client)
        return client

    yield build


@pytest.fixture
def client(make_client: Any) -> TestClient:
    return make_client()  # type: ignore[no-any-return]


@pytest.fixture
def api_key(db: Database) -> str:
    """A key for a fresh tenant (the redeem path itself is tested in test_api_auth)."""
    (code,) = auth.create_invites(db, PEPPER, "tester-1")
    key = auth.redeem(db, PEPPER, code)
    assert key is not None
    return key
