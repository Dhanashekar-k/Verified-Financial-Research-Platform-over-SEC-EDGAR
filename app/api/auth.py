"""Invite codes and API keys (M8 section 3.1).

Both are stored as ``HMAC-SHA256(pepper, value)``: a database dump alone cannot be turned back into
a working key, and the pepper lives in SSM Parameter Store (env locally). A key is
``eqa_<32 url-safe random bytes>`` and is returned once, at redemption. The lookup is one indexed
read per request, so a revoked key stops working at once (no key cache to expire; ADR-070).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime

from app.api.db import Database
from app.api.errors import ApiError

KEY_PREFIX = "eqa_"
_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no I, L, O, 0, 1


def digest(pepper: str, value: str) -> bytes:
    return hmac.new(pepper.encode(), value.encode(), hashlib.sha256).digest()


def normalize_code(code: str) -> str:
    return "".join(code.split()).upper()


def new_invite_code() -> str:
    body = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(8))
    return f"EQA-{body[:4]}-{body[4:]}"


@dataclass(frozen=True)
class Principal:
    key_id: int
    tenant_id: int
    tenant: str
    daily_question_cap: int


def create_invites(
    db: Database,
    pepper: str,
    tenant_name: str,
    *,
    n: int = 1,
    max_uses: int = 1,
    expires_at: datetime | None = None,
    daily_question_cap: int | None = None,
) -> list[str]:
    """One tenant (the tester, so feedback is attributable) and ``n`` codes for it. The plain
    codes are returned here and nowhere else."""
    codes = [new_invite_code() for _ in range(n)]
    with db.conn() as c, c.transaction():
        row = c.execute(
            "INSERT INTO tenants (name, daily_question_cap) VALUES (%s, COALESCE(%s, 50)) "
            "RETURNING tenant_id",
            (tenant_name, daily_question_cap),
        ).fetchone()
        assert row is not None
        for code in codes:
            c.execute(
                "INSERT INTO invite_codes (code_hash, tenant_id, max_uses, expires_at) "
                "VALUES (%s, %s, %s, %s)",
                (digest(pepper, normalize_code(code)), row[0], max_uses, expires_at),
            )
    return codes


def redeem(db: Database, pepper: str, invite_code: str) -> str | None:
    """Spend one use of the code and mint a key; ``None`` when the code is unknown, used up or
    expired. The UPDATE's row lock makes ``uses < max_uses`` race-free: two concurrent
    redemptions of a one-use code cannot both succeed."""
    key = KEY_PREFIX + secrets.token_urlsafe(32)
    with db.conn() as c, c.transaction():
        row = c.execute(
            "UPDATE invite_codes SET uses = uses + 1 WHERE code_hash = %s "
            "AND uses < max_uses AND (expires_at IS NULL OR expires_at > now()) "
            "RETURNING tenant_id",
            (digest(pepper, normalize_code(invite_code)),),
        ).fetchone()
        if row is None:
            return None
        c.execute(
            "INSERT INTO api_keys (tenant_id, key_hash, label) VALUES (%s, %s, %s)",
            (row[0], digest(pepper, key), "redeemed invite"),
        )
    return key


def authenticate(db: Database, pepper: str, authorization: str | None) -> Principal:
    unauthorized = ApiError(
        401,
        "invalid_key",
        "Send your key as 'Authorization: Bearer <key>'.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not authorization:
        raise unauthorized
    scheme, _, token = authorization.partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token.startswith(KEY_PREFIX) or len(token) > 200:
        raise unauthorized
    with db.conn() as c:
        row = c.execute(
            "SELECT k.key_id, k.tenant_id, t.name, COALESCE(t.daily_question_cap, 50) "
            "FROM api_keys k JOIN tenants t USING (tenant_id) "
            "WHERE k.key_hash = %s AND k.revoked_at IS NULL",
            (digest(pepper, token),),
        ).fetchone()
    if row is None:
        raise unauthorized
    return Principal(
        key_id=row[0], tenant_id=row[1], tenant=row[2] or "", daily_question_cap=row[3]
    )


def revoke_key(db: Database, key_id: int) -> None:
    with db.conn() as c:
        c.execute("UPDATE api_keys SET revoked_at = now() WHERE key_id = %s", (key_id,))
