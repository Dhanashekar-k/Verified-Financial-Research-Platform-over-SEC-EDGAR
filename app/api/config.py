"""API settings (M8). Every value comes from an ``EDGARQA_API_*`` environment variable.

On the box the container's env file is written by ``deploy/deploy.sh`` from SSM Parameter Store;
locally it is ``.env``. The Anthropic key is ``EDGARQA_ANTHROPIC_API_KEY`` and is read only by
``app.llm.client``, never here.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EDGARQA_API_", env_file=None, extra="ignore")

    # Postgres (the serving store holds the API tables too). EDGARQA_PG_DSN is what the box's
    # env.sh exports, so it is the fallback in ``dsn_from_env``.
    dsn: str = ""
    # >= the sync threadpool (40) plus the connections single-flight leaders hold for their lock.
    pool_max: int = 48

    # Secrets: HMAC pepper for keys and invite codes; the header CloudFront adds; the admin token.
    pepper: str = ""
    origin_verify: str = ""  # empty = the check is off (local development only)
    admin_token: str = ""  # empty = the admin stub header is disabled
    allow_open_origin: bool = False  # dev only: allow a real engine with no origin secret
    cors_origin: str = ""  # the CloudFront domain, e.g. https://d123.cloudfront.net

    # Limits.
    max_question_chars: int = 500
    max_body_bytes: int = 8192  # a follow-up carries the previous plan (about 1 KB)
    rate_capacity: float = 5.0  # burst
    rate_refill_per_hour: float = 20.0
    redeem_capacity: float = 5.0
    redeem_refill_per_hour: float = 5.0
    daily_spend_cap_usd: Decimal = Decimal("3.00")
    default_cost_estimate_usd: Decimal = Decimal("0.05")  # until usage_log has a p95
    cache_ttl_days: int = 7
    singleflight_wait_s: float = 20.0

    # Engine.
    engine: Literal["real", "mock"] = "real"
    engine_pool: int = 4  # EngineSystem is not thread-safe (one connection per slot)
    verifier: Literal["on", "off"] = "off"  # Sprint C decides the default (ADR-057)
    composer: str = "composer"
    stub_delay_ms: int = 0  # the admin stub path's fixed delay

    # Telemetry.
    otlp_endpoint: str = ""  # e.g. http://127.0.0.1:4318 (Jaeger on the box); empty = no export

    # The bad-deploy test (docs/runbook.md): the process refuses to start.
    bad_deploy: bool = False


def dsn_from_env(settings: Settings, environ: Mapping[str, str]) -> str:
    return settings.dsn or environ.get("EDGARQA_PG_DSN") or environ.get("EDGARQA_SERVING_DSN", "")
