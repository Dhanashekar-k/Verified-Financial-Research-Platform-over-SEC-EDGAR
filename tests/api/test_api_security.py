"""The API's auth, rate limit, daily cap and spend guard against a real Postgres (M8 3.1 to 3.3).

These are the tests whose silent failure would cost money or open the service, so they are
thorough: concurrency (threads against the same row), time control and the error shapes.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.api import auth, limits
from app.api.db import Database
from tests.api_helpers import PEPPER, FakeEngine, bearer

Q = {"question": "What was Example Corp's operating margin in fiscal 2023?"}


def ask(client: TestClient, key: str, question: str = Q["question"], **extra: object):  # type: ignore[no-untyped-def]
    return client.post("/v1/ask", json={"question": question, **extra}, headers=bearer(key))


# --- invite codes and keys ------------------------------------------------------------------


def test_redeem_returns_a_working_key_and_stores_only_hashes(
    client: TestClient, db: Database
) -> None:
    (code,) = auth.create_invites(db, PEPPER, "alice")
    r = client.post("/v1/keys/redeem", json={"invite_code": code.lower()})  # case-insensitive
    assert r.status_code == 200
    key = r.json()["api_key"]
    assert key.startswith("eqa_") and len(key) >= 40
    assert ask(client, key).status_code == 200
    with db.conn() as c:
        stored = [bytes(r[0]) for r in c.execute("SELECT key_hash FROM api_keys")]
        codes = [bytes(r[0]) for r in c.execute("SELECT code_hash FROM invite_codes")]
    assert stored == [auth.digest(PEPPER, key)] and key.encode() not in stored[0]
    assert codes == [auth.digest(PEPPER, auth.normalize_code(code))]


def test_an_invite_code_is_single_use_even_under_concurrency(
    client: TestClient, db: Database
) -> None:
    (code,) = auth.create_invites(db, PEPPER, "bob")
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda _: auth.redeem(db, PEPPER, code), range(8)))
    assert sum(k is not None for k in got) == 1
    r = client.post("/v1/keys/redeem", json={"invite_code": code})
    assert r.status_code == 400 and r.json()["code"] == "invalid_invite"


def test_expired_unknown_and_used_codes_give_the_same_answer(
    client: TestClient, db: Database
) -> None:
    (expired,) = auth.create_invites(
        db, PEPPER, "carol", expires_at=datetime.now(UTC) - timedelta(days=1)
    )
    bodies = [
        client.post("/v1/keys/redeem", json={"invite_code": c}).json()["detail"]
        for c in (expired, "EQA-NOPE-NOPE")
    ]
    assert len(set(bodies)) == 1  # no oracle for which part of a guess was right


def test_redeem_attempts_are_rate_limited_per_ip(client: TestClient) -> None:
    codes = [client.post("/v1/keys/redeem", json={"invite_code": f"X{i}"}) for i in range(6)]
    assert [r.status_code for r in codes[:5]] == [400] * 5
    assert codes[5].status_code == 429 and int(codes[5].headers["Retry-After"]) > 0


def test_missing_malformed_wrong_and_revoked_keys_are_401(
    client: TestClient, db: Database, api_key: str
) -> None:
    for headers in (
        {},
        {"Authorization": "Basic abc"},
        {"Authorization": "Bearer nope"},
        {"Authorization": "Bearer eqa_" + "x" * 43},
    ):
        r = client.post("/v1/ask", json=Q, headers=headers)
        assert r.status_code == 401
        body = r.json()
        assert body["code"] == "invalid_key" and body["request_id"].startswith("req_")
        assert r.headers["content-type"].startswith("application/problem+json")
    assert ask(client, api_key).status_code == 200
    with db.conn() as c:
        key_id = c.execute("SELECT key_id FROM api_keys").fetchone()[0]
    auth.revoke_key(db, key_id)
    assert ask(client, api_key).status_code == 401  # at once: there is no key cache


# --- the token bucket -------------------------------------------------------------------------


def test_token_bucket_refills_with_time_and_a_denial_changes_nothing(db: Database) -> None:
    t0 = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
    kw = {"capacity": 2.0, "refill_per_hour": 3600.0}  # one token a second
    assert limits.take_token(db, "b", now=t0, **kw) == (True, 0)
    assert limits.take_token(db, "b", now=t0, **kw) == (True, 0)
    assert limits.take_token(db, "b", now=t0, **kw) == (False, 1)
    # 0.5 s later half a token is back: still denied, and the wait is the other half
    assert limits.take_token(db, "b", now=t0 + timedelta(seconds=0.5), **kw) == (False, 1)
    assert limits.take_token(db, "b", now=t0 + timedelta(seconds=1.2), **kw)[0] is True
    assert limits.take_token(db, "b", now=t0 + timedelta(seconds=1.2), **kw)[0] is False
    # a long idle period refills to the capacity, not beyond it
    later = t0 + timedelta(hours=5)
    assert [limits.take_token(db, "b", now=later, **kw)[0] for _ in range(3)] == [True, True, False]


def test_token_bucket_is_atomic_under_concurrency(db: Database) -> None:
    t0 = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
    with ThreadPoolExecutor(20) as pool:
        got = list(
            pool.map(
                lambda _: limits.take_token(
                    db, "race", capacity=5.0, refill_per_hour=0.001, now=t0
                )[0],
                range(40),
            )
        )
    assert sum(got) == 5  # a GET-then-SET limiter would let more than 5 through


def test_ask_is_429_with_retry_after_when_the_bucket_is_empty(
    client: TestClient, api_key: str
) -> None:
    codes = [ask(client, api_key, f"Question number {i}?").status_code for i in range(6)]
    assert codes == [200] * 5 + [429]
    r = ask(client, api_key, "one more?")
    assert r.status_code == 429 and r.json()["code"] == "rate_limited"
    assert int(r.headers["Retry-After"]) >= 1


def test_tenant_daily_question_cap(make_client, db: Database) -> None:  # type: ignore[no-untyped-def]
    client = make_client(rate_capacity=100.0)
    (code,) = auth.create_invites(db, PEPPER, "dave", daily_question_cap=2)
    key = auth.redeem(db, PEPPER, code)
    assert key is not None
    codes = [ask(client, key, f"q{i}").status_code for i in range(3)]
    assert codes == [200, 200, 429]
    assert ask(client, key, "q9").json()["code"] == "daily_cap_reached"


# --- the spend guard --------------------------------------------------------------------------


def test_spend_reservations_never_pass_the_cap_under_concurrency(db: Database) -> None:
    day = datetime.now(UTC).date()
    est, cap = Decimal("0.30"), Decimal("1.00")
    with ThreadPoolExecutor(20) as pool:
        got = list(pool.map(lambda _: limits.reserve(db, est, cap, day), range(20)))
    assert sum(got) == 3  # 0.90 reserved; a fourth would be 1.20
    assert limits.spent_today(db, day) == Decimal("0.90")
    limits.reconcile(db, est, Decimal("0.10"), day)  # one run cost less than its reservation
    assert limits.spent_today(db, day) == Decimal("0.70")
    assert limits.reserve(db, est, cap, day) is True  # the freed room is usable again


def test_ask_reconciles_the_reservation_to_the_real_cost(
    client: TestClient, db: Database, api_key: str
) -> None:
    assert ask(client, api_key).status_code == 200  # estimate 0.05, actual 0.01
    assert limits.spent_today(db, datetime.now(UTC).date()) == Decimal("0.01")


def test_ask_is_503_when_the_cap_is_reached_but_cached_answers_still_work(
    make_client,
    db: Database,
    api_key: str,  # type: ignore[no-untyped-def]
) -> None:
    client = make_client(daily_spend_cap_usd=Decimal("0.06"), rate_capacity=100.0)
    assert ask(client, api_key, "first question").status_code == 200  # spent 0.01
    assert ask(client, api_key, "second question").status_code == 200  # 0.01 + 0.05 <= 0.06
    r = ask(client, api_key, "third question")  # 0.02 + 0.05 > 0.06
    assert r.status_code == 503 and r.json()["code"] == "spend_cap_reached"
    again = ask(client, api_key, "first question")  # a cache hit costs nothing
    assert again.status_code == 200 and again.json()["cached"] is True


def test_a_failing_engine_is_a_500_without_internals_and_keeps_the_reservation(
    client: TestClient, db: Database, api_key: str, engine: FakeEngine
) -> None:
    engine.fail = True
    r = ask(client, api_key)
    assert r.status_code == 500
    body = r.json()
    assert body["code"] == "internal" and body["request_id"].startswith("req_")
    assert "boom" not in r.text and "engine.py" not in r.text and "Traceback" not in r.text
    assert limits.spent_today(db, datetime.now(UTC).date()) == Decimal("0.05")  # fail safe
    with db.conn() as c:
        assert c.execute("SELECT error FROM usage_log").fetchone() == ("internal",)


# --- a refused request does not use up the tester's quota -----------------------------------------


def test_a_refused_or_failed_request_gives_its_quota_back(
    make_client,
    db: Database,
    api_key: str,
    engine: FakeEngine,  # type: ignore[no-untyped-def]
) -> None:
    client = make_client(daily_spend_cap_usd=Decimal("0.01"), rate_capacity=2.0)
    # The budget cannot cover the 0.05 estimate: every question is a 503, none uses a token.
    codes = [ask(client, api_key, f"over budget {i}").status_code for i in range(5)]
    assert codes == [503] * 5
    with db.conn() as c:
        assert c.execute("SELECT n FROM api_tenant_day").fetchone() == (0,)
    client2 = make_client(rate_capacity=2.0)
    engine.fail = True
    assert [ask(client2, api_key, f"fails {i}").status_code for i in range(4)] == [500] * 4
    engine.fail = False
    assert ask(client2, api_key, "now it works").status_code == 200  # the bucket was refunded


def test_the_daily_cap_answer_says_when_to_retry(make_client, db: Database) -> None:  # type: ignore[no-untyped-def]
    client = make_client(rate_capacity=100.0)
    (code,) = auth.create_invites(db, PEPPER, "erin", daily_question_cap=1)
    key = auth.redeem(db, PEPPER, code)
    assert key is not None
    assert ask(client, key, "first").status_code == 200
    r = ask(client, key, "second")
    assert r.status_code == 429 and 1 <= int(r.headers["Retry-After"]) <= 86400


def test_citation_lookups_are_rate_limited_too(client: TestClient, api_key: str) -> None:
    codes = [client.get("/v1/facts/9001", headers=bearer(api_key)).status_code for _ in range(62)]
    assert codes[:60] == [200] * 60 and codes[60] == 429


def test_a_real_engine_refuses_to_start_without_the_origin_secret(db: Database) -> None:
    import pytest

    from app.api.main import create_app
    from tests.api_helpers import make_settings

    with pytest.raises(RuntimeError, match="ORIGIN_VERIFY"):
        create_app(make_settings(engine="real", origin_verify=""), db=db, engine=FakeEngine())
    create_app(make_settings(engine="real", origin_verify="s"), db=db, engine=FakeEngine())
