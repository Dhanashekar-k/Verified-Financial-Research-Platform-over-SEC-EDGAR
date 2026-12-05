"""Rate limit, per-tenant daily cap and the global spend guard (M8 section 3.2, ADR-070).

All three are one atomic SQL statement (or one short transaction) on a row Postgres locks, which
is what Redis plus a Lua script gave in the manual's design: there is no read-then-write in
Python for two concurrent requests to interleave.

Token bucket, ``take_token``: ``tokens' = min(capacity, tokens + elapsed * rate) - 1``, allowed
only if the refilled value is at least 1. A denial changes nothing (so the partial refill is not
lost). The clock is a parameter so tests control time.

Spend guard: ``reserve`` adds the estimated cost of the request to the day's total only if the
total stays within the cap, in one ``UPDATE ... WHERE usd + est <= cap``. Two requests that both
"checked" and then both "acted" is the race a check-then-act in Python has: the single UPDATE
serialises them on the row lock, so the second sees the first's reservation. ``reconcile`` swaps
the reservation for the actual cost afterwards. The remaining slack is the estimate's error: a run
that costs more than its reservation can take the day's total past the cap by that difference, and
the next request is refused.
"""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.api.db import Database


def utc_now() -> datetime:
    return datetime.now(UTC)


_TAKE = """
INSERT INTO api_bucket (bucket, tokens, updated_at) VALUES (%(b)s, %(cap)s - 1, %(now)s)
ON CONFLICT (bucket) DO UPDATE SET
  tokens = LEAST(%(cap)s, api_bucket.tokens
                 + GREATEST(0, EXTRACT(EPOCH FROM (%(now)s - api_bucket.updated_at)))
                   * %(rate)s) - 1,
  updated_at = %(now)s
WHERE LEAST(%(cap)s, api_bucket.tokens
            + GREATEST(0, EXTRACT(EPOCH FROM (%(now)s - api_bucket.updated_at))) * %(rate)s) >= 1
RETURNING tokens
"""
_PEEK = """
SELECT LEAST(%(cap)s, tokens + GREATEST(0, EXTRACT(EPOCH FROM (%(now)s - updated_at))) * %(rate)s)
FROM api_bucket WHERE bucket = %(b)s
"""


def take_token(
    db: Database,
    bucket: str,
    *,
    capacity: float,
    refill_per_hour: float,
    now: datetime | None = None,
) -> tuple[bool, int]:
    """(allowed, retry_after_seconds). ``capacity`` is the burst; ``refill_per_hour`` the rate."""
    args = {"b": bucket, "cap": capacity, "rate": refill_per_hour / 3600.0, "now": now or utc_now()}
    with db.conn() as c:
        if c.execute(_TAKE, args).fetchone() is not None:
            return True, 0
        row = c.execute(_PEEK, args).fetchone()
    have = float(row[0]) if row else 0.0
    return False, max(1, math.ceil((1.0 - have) / args["rate"]))


def take_daily_question(db: Database, tenant_id: int, cap: int, day: date) -> bool:
    """Count one question against the tenant's UTC-day cap; False when it is already spent."""
    with db.conn() as c, c.transaction():
        c.execute(
            "INSERT INTO api_tenant_day (tenant_id, day, n) VALUES (%s, %s, 0) "
            "ON CONFLICT DO NOTHING",
            (tenant_id, day),
        )
        row = c.execute(
            "UPDATE api_tenant_day SET n = n + 1 WHERE tenant_id = %s AND day = %s AND n < %s "
            "RETURNING n",
            (tenant_id, day, cap),
        ).fetchone()
    return row is not None


def reserve(db: Database, estimate: Decimal, cap: Decimal, day: date) -> bool:
    """Add ``estimate`` to the day's spend if the total stays within ``cap``."""
    with db.conn() as c, c.transaction():
        c.execute("INSERT INTO api_spend (day, usd) VALUES (%s, 0) ON CONFLICT DO NOTHING", (day,))
        row = c.execute(
            "UPDATE api_spend SET usd = usd + %s WHERE day = %s AND usd + %s <= %s RETURNING usd",
            (estimate, day, estimate, cap),
        ).fetchone()
    return row is not None


def reconcile(db: Database, estimate: Decimal, actual: Decimal, day: date) -> None:
    """Replace a reservation by what the request really cost (0 when it never ran)."""
    with db.conn() as c:
        c.execute(
            "UPDATE api_spend SET usd = GREATEST(0, usd - %s + %s) WHERE day = %s",
            (estimate, actual, day),
        )


def spent_today(db: Database, day: date) -> Decimal:
    with db.conn() as c:
        row = c.execute("SELECT usd FROM api_spend WHERE day = %s", (day,)).fetchone()
    return Decimal(row[0]) if row else Decimal(0)


def estimate_cost(db: Database, default: Decimal) -> Decimal:
    """The p95 cost of an uncached request over the last 7 days of ``usage_log``; ``default`` until
    there are 20 such requests (a p95 of fewer is noise)."""
    with db.conn() as c:
        row = c.execute(
            "SELECT count(*), percentile_cont(0.95) WITHIN GROUP (ORDER BY cost_usd) "
            "FROM usage_log WHERE cached IS NOT TRUE AND cost_usd > 0 "
            "AND created_at > now() - interval '7 days'"
        ).fetchone()
    if row is None or row[0] < 20 or row[1] is None:
        return default
    return max(default, Decimal(str(row[1])).quantize(Decimal("0.000001")))


def refund_token(db: Database, bucket: str, capacity: float) -> None:
    """Give back the token of a request that was refused or failed before it returned anything."""
    with db.conn() as c:
        c.execute(
            "UPDATE api_bucket SET tokens = LEAST(%s, tokens + 1) WHERE bucket = %s",
            (capacity, bucket),
        )


def refund_daily_question(db: Database, tenant_id: int, day: date) -> None:
    with db.conn() as c:
        c.execute(
            "UPDATE api_tenant_day SET n = GREATEST(0, n - 1) WHERE tenant_id = %s AND day = %s",
            (tenant_id, day),
        )


def seconds_until_utc_midnight(now: datetime | None = None) -> int:
    now = now or utc_now()
    tomorrow = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
    return max(1, int((tomorrow - now).total_seconds()))
