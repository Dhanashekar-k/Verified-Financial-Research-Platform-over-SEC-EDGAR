"""Operator commands over ``usage_log`` and ``api_stage_log`` (M8, M9, M11).

    python -m app.api.ops invites --name "Alice" [--n 1] [--max-uses 1] [--days 14] [--cap 50]
    python -m app.api.ops llm-spend            (make llm-spend)
    python -m app.api.ops latency-report       (make latency-report)
    python -m app.api.ops usage-report [--date YYYY-MM-DD]   (make usage-report)

The database comes from ``EDGARQA_API_DSN`` or ``EDGARQA_PG_DSN`` (on the box, through SSM
port-forwarding or ``docker exec``; see docs/runbook.md). Stub-path requests (``engine_version =
'stub'``, the load runs) are left out of every figure. A figure with nothing behind it is the string
``NOT MEASURED``, never a zero.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from app.api import auth
from app.api.config import Settings, dsn_from_env
from app.api.db import Database

NOT_MEASURED = "NOT MEASURED"
_REAL = "COALESCE(engine_version, '') <> 'stub' AND error IS NULL"


def llm_spend(db: Database) -> dict[str, Any]:
    """Per UTC day: requests, cache hits, the cost of the LLM calls, and the cost per model."""
    with db.conn() as c:
        days = c.execute(
            "SELECT created_at::date, count(*), count(*) FILTER (WHERE cached), "
            "COALESCE(sum(cost_usd), 0)::text FROM usage_log WHERE " + _REAL + " "
            "GROUP BY 1 ORDER BY 1"
        ).fetchall()
        models = c.execute(
            "SELECT s.created_at::date, s.model, count(*), sum(s.input_tokens), "
            "sum(s.output_tokens), sum(s.cost_usd)::text FROM api_stage_log s "
            "JOIN usage_log u USING (request_id) WHERE s.model IS NOT NULL AND " + _REAL + " "
            "GROUP BY 1, 2 ORDER BY 1, 2"
        ).fetchall()
        reserved = c.execute("SELECT day, usd::text FROM api_spend ORDER BY day").fetchall()
    return {
        "per_day": [
            {"day": str(d), "requests": n, "cache_hits": h, "cost_usd": cost}
            for d, n, h, cost in days
        ],
        "per_model": [
            {
                "day": str(d),
                "model": m,
                "calls": n,
                "input_tokens": i,
                "output_tokens": o,
                "cost_usd": cost,
            }
            for d, m, n, i, o, cost in models
        ],  # fmt: skip
        "spend_guard_total": [{"day": str(d), "usd": usd} for d, usd in reserved],
    }


def latency_report(db: Database) -> dict[str, Any]:
    """p50 and p95 of the total latency per route (uncached and cached apart) and per stage."""
    pct = "percentile_cont(%s) WITHIN GROUP (ORDER BY {col})"
    with db.conn() as c:
        routes = c.execute(
            "SELECT COALESCE(route, 'unrouted'), COALESCE(cached, false), count(*), "
            + pct.format(col="latency_ms") % "0.5"
            + ", "
            + pct.format(col="latency_ms") % "0.95"
            + " FROM usage_log WHERE "
            + _REAL
            + " GROUP BY 1, 2 ORDER BY 1, 2"
        ).fetchall()
        stages = c.execute(
            "SELECT s.stage, count(*), "
            + pct.format(col="s.duration_ms") % "0.5"
            + ", "
            + pct.format(col="s.duration_ms") % "0.95"
            + " FROM api_stage_log s JOIN usage_log u USING (request_id) WHERE "
            + _REAL
            + " AND NOT COALESCE(u.cached, false) GROUP BY 1 ORDER BY 1"
        ).fetchall()
    return {
        "per_route": [
            {"route": r, "cached": ca, "n": n, "p50_ms": round(p50), "p95_ms": round(p95)}
            for r, ca, n, p50, p95 in routes
        ],
        "per_stage_uncached": [
            {"stage": s, "n": n, "p50_ms": round(p50, 1), "p95_ms": round(p95, 1)}
            for s, n, p50, p95 in stages
        ],
    }


def usage_report(
    db: Database, through: date, exclude_tenants: Sequence[str] = ()
) -> dict[str, Any]:
    """The M11 alpha figures, cumulative through ``through`` (UTC). ``exclude_tenants`` names
    internal tenants (smoke, load-test, the owner's own phone): they count in no user metric, and
    the report says how many questions that left out."""
    end = datetime.combine(through + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
    out = list(exclude_tenants)
    # u.tenant_id NOT IN (internal) : tenants.name is not unique, so match on the id set
    ext = (
        " AND tenant_id NOT IN (SELECT tenant_id FROM tenants WHERE name = ANY(%s))" if out else ""
    )
    ext_u = ext.replace("tenant_id", "u.tenant_id")
    extra = (out,) if out else ()
    with db.conn() as c:
        n_users, n_q, refused, lat = c.execute(
            "SELECT count(DISTINCT tenant_id), count(*), count(*) FILTER (WHERE refused), "
            "ARRAY[percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms), "
            "percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms)] "
            "FROM usage_log WHERE " + _REAL + " AND created_at < %s" + ext,
            (end, *extra),
        ).fetchone()
        up, rated, cached = c.execute(
            "SELECT count(*) FILTER (WHERE f.rating = 1), count(*), "
            "(SELECT count(*) FROM usage_log WHERE "
            + _REAL
            + " AND cached AND created_at < %s"
            + ext
            + ") "
            "FROM feedback f JOIN usage_log u USING (request_id) WHERE f.created_at < %s" + ext_u,
            (end, *extra, end, *extra),
        ).fetchone()
        (n_all,) = c.execute(
            "SELECT count(*) FROM usage_log WHERE " + _REAL + " AND created_at < %s", (end,)
        ).fetchone()
    nm = NOT_MEASURED
    return {
        "through": str(through),
        "internal_tenants_excluded": out,
        "n_questions_excluded": n_all - n_q,
        "n_users": n_users,
        "n_questions": n_q,
        "helpful_rate": round(up / rated, 4) if rated else nm,
        "n_rated": rated,
        "refusal_rate": round(refused / n_q, 4) if n_q else nm,
        "cache_hit_rate": round(cached / n_q, 4) if n_q else nm,
        "p50_latency_ms": round(lat[0]) if n_q else nm,
        "p95_latency_ms": round(lat[1]) if n_q else nm,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="app.api.ops")
    sub = ap.add_subparsers(dest="cmd", required=True)
    inv = sub.add_parser("invites", help="create a tester and N invite codes (printed once)")
    inv.add_argument("--name", required=True)
    inv.add_argument("--n", type=int, default=1)
    inv.add_argument("--max-uses", type=int, default=1)
    inv.add_argument("--days", type=int, default=None, help="codes expire after this many days")
    inv.add_argument("--cap", type=int, default=None, help="daily question cap for the tenant")
    sub.add_parser("llm-spend")
    sub.add_parser("latency-report")
    use = sub.add_parser("usage-report")
    use.add_argument("--date", default=None)
    use.add_argument("--out-dir", default="eval/results/users")
    use.add_argument(
        "--exclude-tenant", action="append", default=[], metavar="NAME",
        help="an internal tenant, left out of every figure; repeatable",
    )  # fmt: skip
    args = ap.parse_args(argv)

    db = Database(dsn_from_env(Settings(), os.environ), max_size=2)
    db.migrate()
    if args.cmd == "invites":
        pepper = os.environ.get("EDGARQA_API_PEPPER", "")
        if not pepper:
            print("EDGARQA_API_PEPPER is not set", file=sys.stderr)
            return 2
        expires = datetime.now(UTC) + timedelta(days=args.days) if args.days else None
        codes = auth.create_invites(
            db, pepper, args.name, n=args.n, max_uses=args.max_uses, expires_at=expires,
            daily_question_cap=args.cap,
        )  # fmt: skip
        print(f"tester {args.name!r}: {len(codes)} code(s), shown once:")
        print("\n".join(codes))
    elif args.cmd == "llm-spend":
        print(json.dumps(llm_spend(db), indent=2))
    elif args.cmd == "latency-report":
        print(json.dumps(latency_report(db), indent=2))
    else:
        through = date.fromisoformat(args.date) if args.date else datetime.now(UTC).date()
        report = usage_report(db, through, args.exclude_tenant)
        out = Path(args.out_dir) / f"{through}_usage.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2) + "\n")
        print(f"wrote {out}\n{json.dumps(report, indent=2)}")
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
