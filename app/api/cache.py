"""Answer cache and single-flight (M8 section 3.4, ADR-070: Postgres, not Redis).

Key = sha256 of the normalized question, the scope, the corpus version, the engine version, the
router version and (for a follow-up) the previous turn. ``normalize`` lowercases, collapses
whitespace and strips trailing punctuation and nothing else: "Apple 2023" and "Apple, 2023" stay
two questions. A new corpus version changes the key, so a reload invalidates every entry without a
purge.

Single-flight: concurrent identical uncached requests contend on a session advisory lock derived
from the key (``pg_try_advisory_lock``). The one that gets it computes and writes the cache before
it unlocks; the others poll the cache with a backoff (up to ``wait_s``) instead of paying for a
duplicate model call. The lock belongs to the leader's connection, so a crashed leader releases it
when its connection dies. A follower whose wait expires computes the answer itself (the spend
guard still bounds the cost).
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import threading
import time
from collections.abc import Callable
from typing import Any, Literal

from app.api.db import Database
from app.api.errors import ApiError

Role = Literal["hit", "follower", "leader"]
_TRAILING = re.compile(r"[\s.?!,;:]+$")


def normalize(question: str) -> str:
    return _TRAILING.sub("", " ".join(question.lower().split()))


def cache_key(
    question: str,
    *,
    scope: str = "public",
    corpus_version: int | None,
    engine_version: str,
    router_version: str = "none",
    previous: str = "",
    composer: str = "auto",
) -> str:
    canonical = json.dumps(
        [
            normalize(question),
            scope,
            corpus_version,
            engine_version,
            router_version,
            previous,
            composer,
        ],
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def previous_digest(question: str, plan_json: str) -> str:
    return hashlib.sha256(f"{normalize(question)}|{plan_json}".encode()).hexdigest()[:16]


def _lock_id(key: str) -> int:
    return struct.unpack(">q", bytes.fromhex(key[:16]))[0]


class AnswerCache:
    def __init__(self, db: Database, ttl_days: int = 7, max_leaders: int = 16) -> None:
        self._db, self._ttl_days = db, ttl_days
        # A leader holds one pooled connection (its advisory lock) for the whole engine call, so
        # the number of concurrent leaders is capped well below the pool: the rest of the pool
        # stays free for the guards and the cache reads, and a burst of distinct questions queues
        # here instead of exhausting the pool.
        self._leaders = threading.BoundedSemaphore(max_leaders)

    def get(self, key: str) -> dict[str, Any] | None:
        with self._db.conn() as c:
            row = c.execute(
                "UPDATE api_cache SET hits = hits + 1 WHERE cache_key = %s AND expires_at > now() "
                "RETURNING response",
                (key,),
            ).fetchone()
        return row[0] if row else None

    def put(self, key: str, response: dict[str, Any], corpus_version: int | None) -> None:
        with self._db.conn() as c:
            c.execute(
                "INSERT INTO api_cache (cache_key, response, corpus_version, expires_at) "
                "VALUES (%s, %s::jsonb, %s, now() + make_interval(days => %s)) "
                "ON CONFLICT (cache_key) DO UPDATE SET response = EXCLUDED.response, "
                "created_at = now(), expires_at = EXCLUDED.expires_at, hits = 0",
                (key, json.dumps(response), corpus_version, self._ttl_days),
            )

    def purge_expired(self) -> int:
        with self._db.conn() as c:
            return c.execute("DELETE FROM api_cache WHERE expires_at <= now()").rowcount

    def single_flight(
        self,
        key: str,
        compute: Callable[[], dict[str, Any]],
        *,
        wait_s: float = 20.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> tuple[dict[str, Any], Role]:
        """The cached response, or ``compute()`` run by exactly one of the concurrent callers.
        ``compute`` must write the cache (``put``) before it returns."""
        deadline, delay, waited = clock() + wait_s, 0.05, False
        lock = _lock_id(key)
        while True:
            hit = self.get(key)
            if hit is not None:
                return hit, ("follower" if waited else "hit")
            if not self._leaders.acquire(timeout=max(0.0, deadline - clock())):
                raise ApiError(503, "busy", "The service is busy; please retry.")
            try:
                with self._db.conn() as c:
                    got = c.execute("SELECT pg_try_advisory_lock(%s)", (lock,)).fetchone()
                    if got is not None and got[0]:
                        try:
                            hit = self.get(key)  # a leader may have finished between the looks
                            if hit is not None:
                                return hit, ("follower" if waited else "hit")
                            return compute(), "leader"
                        finally:
                            c.execute("SELECT pg_advisory_unlock(%s)", (lock,))
            finally:
                self._leaders.release()
            if clock() >= deadline:
                return compute(), "leader"
            waited = True
            sleep(delay)
            delay = min(delay * 1.5, 0.5)
