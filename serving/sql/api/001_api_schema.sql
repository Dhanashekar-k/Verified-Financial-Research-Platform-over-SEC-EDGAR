-- The API's tables (M8, ADR-070). Idempotent: every statement is IF NOT EXISTS, so the API applies
-- this file at start and a rerun changes nothing.
--
-- tenants .. feedback are exactly 05_data_contracts.md section 3. The api_* tables are NOT in 05
-- yet (a contract request is recorded in docs/plan/M08_api_quality.md section 9); they hold the
-- state Redis would have held (rate buckets, spend counter, answer cache), so the box needs no
-- Redis (ADR-070).

CREATE TABLE IF NOT EXISTS tenants (
  tenant_id serial PRIMARY KEY, name text, created_at timestamptz DEFAULT now(),
  daily_question_cap int DEFAULT 50
);

CREATE TABLE IF NOT EXISTS api_keys (
  key_id serial PRIMARY KEY, tenant_id int REFERENCES tenants,
  key_hash bytea UNIQUE NOT NULL, label text, created_at timestamptz DEFAULT now(),
  revoked_at timestamptz
);

CREATE TABLE IF NOT EXISTS invite_codes (
  code_hash bytea PRIMARY KEY, tenant_id int REFERENCES tenants,
  max_uses int DEFAULT 1, uses int DEFAULT 0, expires_at timestamptz
);

CREATE TABLE IF NOT EXISTS usage_log (
  request_id text PRIMARY KEY, tenant_id int, created_at timestamptz DEFAULT now(),
  question text, route text, route_source text, route_conf real,
  verification_status text, n_claims int, n_dropped int, refused boolean,
  cached boolean, latency_ms int, input_tokens int, output_tokens int, cost_usd numeric(10,6),
  corpus_version int, engine_version text, trace_id text, error text
);
CREATE INDEX IF NOT EXISTS usage_log_created ON usage_log (created_at);

CREATE TABLE IF NOT EXISTS feedback (
  feedback_id serial PRIMARY KEY, request_id text REFERENCES usage_log,
  rating smallint CHECK (rating IN (-1, 1)), comment text, created_at timestamptz DEFAULT now(),
  triage_label text, triaged_at timestamptz
);

-- Token buckets: one row per bucket name ("key:<key_id>", "redeem:<ip>"). One atomic upsert per
-- request (app/api/ratelimit.py); the row lock is the whole concurrency story.
CREATE TABLE IF NOT EXISTS api_bucket (
  bucket text PRIMARY KEY, tokens double precision NOT NULL, updated_at timestamptz NOT NULL
);

-- Per-tenant questions per UTC day (tenants.daily_question_cap).
CREATE TABLE IF NOT EXISTS api_tenant_day (
  tenant_id int NOT NULL, day date NOT NULL, n int NOT NULL DEFAULT 0, PRIMARY KEY (tenant_id, day)
);

-- Global LLM spend per UTC day: reservations plus reconciled actuals (app/api/spend.py).
CREATE TABLE IF NOT EXISTS api_spend (
  day date PRIMARY KEY, usd numeric(12,6) NOT NULL DEFAULT 0
);

-- Answer cache (key includes corpus_version, so a reload invalidates implicitly).
CREATE TABLE IF NOT EXISTS api_cache (
  cache_key text PRIMARY KEY, response jsonb NOT NULL, corpus_version int,
  created_at timestamptz NOT NULL DEFAULT now(), expires_at timestamptz NOT NULL,
  hits int NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS api_cache_expires ON api_cache (expires_at);

-- One row per span of a request (the engine stages and the API stages), for latency-report and
-- llm-spend (app/api/telemetry.py).
CREATE TABLE IF NOT EXISTS api_stage_log (
  id bigserial PRIMARY KEY, request_id text NOT NULL, stage text NOT NULL,
  duration_ms double precision NOT NULL, model text, input_tokens int, output_tokens int,
  cost_usd numeric(10,6), attrs jsonb, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS api_stage_log_request ON api_stage_log (request_id);
CREATE INDEX IF NOT EXISTS api_stage_log_created ON api_stage_log (created_at);
