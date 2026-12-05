"""Postgres access for the API: one connection pool, autocommit, the migration."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
from psycopg_pool import ConnectionPool

MIGRATION = Path(__file__).resolve().parents[2] / "serving" / "sql" / "api" / "001_api_schema.sql"
_MIGRATION_LOCK = 7_000_001  # pg_advisory_xact_lock id: two workers never migrate at once


class Database:
    """A pool of autocommit connections. A multi-statement transaction opens
    ``with conn.transaction():`` explicitly, so every single statement is atomic on its own and
    nothing is left open by accident."""

    def __init__(self, dsn: str, *, max_size: int = 48, min_size: int = 1) -> None:
        if not dsn:
            raise RuntimeError("the API needs a Postgres DSN (EDGARQA_API_DSN or EDGARQA_PG_DSN)")
        self.pool: ConnectionPool[psycopg.Connection[Any]] = ConnectionPool(
            dsn,
            min_size=min_size,
            max_size=max_size,
            kwargs={"autocommit": True},
            open=True,
            timeout=10,
        )

    @contextmanager
    def conn(self) -> Iterator[psycopg.Connection[Any]]:
        with self.pool.connection() as c:
            yield c

    def migrate(self) -> None:
        sql = MIGRATION.read_text()
        with self.conn() as c, c.transaction():
            c.execute("SELECT pg_advisory_xact_lock(%s)", (_MIGRATION_LOCK,))
            c.execute(sql.encode())  # no parameters: the whole file runs as one simple query

    def ping(self) -> bool:
        try:
            with self.conn() as c:
                return c.execute("SELECT 1").fetchone() == (1,)
        except psycopg.Error:
            return False

    def close(self) -> None:
        self.pool.close()
