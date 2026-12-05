# M8: API and engineering quality

**Time:** about 12 h. · **Roles:** SDE (main), FDE (operability) · **Depends on:** M5–M7 · **Status (Track P, 2026-12-05):** code, tests and scripts done at the 80% bar; the measured numbers (T7, T8) are Track L's and are **NOT MEASURED** here. `08_fast_finish.md` ("Track P") is the schedule; this file is the runbook of what was built and why it differs from the manual.

## 1. Goal

A service a team could run: authenticated, rate-limited, spend-capped, cached, traced, tested and load-testable, with throughput and latency numbers you can defend per route.

## 2. Inputs → outputs

| Inputs | Outputs |
|---|---|
| `engine.answer()` (`EngineSystem`) | `app/api/{main,service,auth,limits,cache,engines,stubs,assemble,evidence,schemas,errors,telemetry,ops,config,db}.py` |
| Contracts (`05_data_contracts.md` §5, §4.3) | OpenAPI snapshot test (`tests/api/openapi.snapshot.json`); RFC 9457 errors |
| — | `serving/sql/api/001_api_schema.sql` (the contract's five tables plus `api_bucket`, `api_tenant_day`, `api_spend`, `api_cache`, `api_stage_log`) |
| — | `usage_log` and `api_stage_log` written after every request; `make llm-spend`, `make latency-report`, `make usage-report`, `make invite-codes` |
| — | k6 scripts `load/{numeric_path,cached_path,retrieval_stubbed,uncached_sample}.js`, `load/parse_k6.py` → `load/results/<test>.json` |
| — | T7 and T8a/b/c: **NOT MEASURED** (Track L runs the scripts from CloudShell) |

## 3. What was built (and where it differs from the manual)

### 3.1 Auth with invite codes
`POST /v1/keys/redeem {invite_code}` mints `eqa_<32 url-safe random bytes>`, returned once. Keys and invite codes are stored as `HMAC-SHA256(pepper, value)`; the pepper is in SSM Parameter Store (`/edgarqa/api_pepper`). One tester = one tenant with its own codes, so feedback is attributable (`make invite-codes NAME=Alice`). Redemption is one `UPDATE ... WHERE uses < max_uses ... RETURNING`, so two concurrent redemptions of a one-use code cannot both win (tested with 8 threads). Unknown, used and expired codes return the same message. Redeem attempts: 5 per hour per IP (the viewer address is the rightmost `X-Forwarded-For`, the one CloudFront appends).
**Difference:** no 60-second key cache. The lookup is one indexed read, and with no cache a revoked key stops working at once (tested). The manual's Redis cache bought a millisecond and cost a revocation delay.

### 3.2 Rate limiting and the spend guard (ADR-070)
- **Token bucket** (`app/api/limits.py::take_token`): one atomic `INSERT ... ON CONFLICT DO UPDATE ... WHERE refilled >= 1 RETURNING`: capacity 5, refill 20 an hour per key (`EDGARQA_API_RATE_*`). A denial changes nothing; `429` carries `Retry-After`. The clock is a parameter (tests control time); 40 calls from 20 threads at capacity 5 allow exactly 5.
- **Global daily LLM cap, $3** (`EDGARQA_API_DAILY_SPEND_CAP_USD`): before the engine runs, `reserve` adds the estimated cost (p95 of the last 7 days of uncached `usage_log` cost once there are 20 requests, else $0.05, a stated default, not a measurement) to `api_spend` only if the total stays within the cap, in one `UPDATE ... WHERE usd + est <= cap`. After the run `reconcile` swaps the reservation for the real cost. **The race it removes:** two requests both read "$2.97 spent", both pass a check, both spend $0.05; the single `UPDATE` serialises them on the row lock, so the second sees the first's reservation (tested: 20 threads, cap $1, estimate $0.30 → exactly 3 reservations). **The slack that remains:** a run that costs more than its reservation can take the day's total past the cap by the difference, and the next request is refused. A run that fails after calling a model keeps its reservation (the cost is unknown, so the guard assumes it was spent).
- **Quota is not burned by a refusal:** a request that ends in `spend_cap_reached`, `busy` or a 500 gives its rate token and its daily question back.
- **Per-tenant daily question cap** (`tenants.daily_question_cap`, default 50), counted per UTC day; its `429` has `Retry-After` to the next UTC midnight.
- Question ≤ 500 characters; body ≤ 8 KB (the manual says 4 KB; a follow-up carries the previous plan, about 1 KB). Errors are `application/problem+json` and never carry a stack trace (tested: the engine's exception text does not reach the response).
- The citation drawer's `GET /v1/chunks/{id}` and `GET /v1/facts/{id}` are rate limited too (burst 60, 600 an hour per key).

### 3.3 Edge hardening
- `X-Origin-Verify` (the secret CloudFront adds; `/edgarqa/origin_verify` in SSM) is required on every request except `/v1/health` from `127.0.0.1` (deploy.sh's health check). **The real engine refuses to start without the secret** (fail closed).
- CORS allows only the CloudFront URL (`/edgarqa/cors_origin`); the UI is same-origin so this only locks other sites out.
- Response headers: `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `X-Request-Id`.
- `GET /v1/health`: Postgres, `corpus_version` (from `corpus_state`), the engine mode, `router: "not_deployed"` (the learned router, M7, is not in the serving path). `503` when Postgres is down.
- `Idempotency-Key` (05 §5) is **accepted in CORS but not honored**: a retried POST spends another rate token. Deferred (Track P, M8 §3.2).

### 3.4 Cache and single-flight: **Postgres, not Redis** (ADR-070)
Key = `sha256(normalize(question) | scope | corpus_version | engine_version | router_version | previous-turn digest | composer option)`. `normalize` lowercases, collapses whitespace and strips trailing punctuation only ("Apple 2023" and "Apple, 2023" stay different; tested). Stored in `api_cache` (jsonb, 7-day TTL). A new `corpus_version` changes the key, so a reload invalidates everything without a purge. **Single-flight** uses a session advisory lock derived from the key: the request that gets `pg_try_advisory_lock` computes and writes the cache before unlocking; the others poll the cache with a backoff for up to 20 s instead of paying for a duplicate model call (tested: 8 concurrent identical requests, one engine call, 7 cached). A follower whose wait expires computes the answer itself (tested); a crashed leader releases the lock when its connection dies. At most `pool_max / 3` leaders run at once (each holds a connection); more queue and, after the wait, get `503 busy`.
**Why not Redis:** the box would run a fourth service for three features that fit one row each; the spend guard has to be in Postgres anyway if it is to be transactional with `usage_log`; and a tester-scale alpha does not need the sub-millisecond path. **What it costs:** every request does 2 to 4 small Postgres round trips; the cached path is therefore slower than a Redis hit (T8b measures it; **NOT MEASURED** here). **When to revisit:** if T8b misses its p95 target because of the cache read, not the network.

### 3.5 Observability
The engine already opens `engine.plan`, `engine.compile`, `engine.retrieve`, `engine.compose`, `engine.verify` spans with `model`, `input_tokens`, `output_tokens`, `cost_usd`. The API adds `api.ask`, `api.auth`, `api.rate_limit`, `api.cache` (`cache_hit`, `role`), `api.spend`, `api.engine`, `api.build`, FastAPI's server span, and the OTLP/HTTP exporter to Jaeger (`EDGARQA_API_OTLP_ENDPOINT`). A `StageCollector` keeps the finished `engine.*` and `api.*` spans of each request and the route writes one `api_stage_log` row per span plus the `usage_log` row **after** the response (a background task; a failed request is logged before the error is returned). JSON logs carry `trace_id` and `request_id`. The manual's `route`, `rerank`, `verify.text` and `verify.entail` spans do not exist: there is no router stage, the reranker runs inside `engine.retrieve`, and the verifier is the two deterministic checks (ADR-057).
`make latency-report` = p50/p95 per route (uncached and cached apart) and per stage; `make llm-spend` = requests, cache hits and cost per UTC day and per model; both read Postgres through `EDGARQA_API_DSN` or `EDGARQA_PG_DSN`, leave out the admin stub path, and print `NOT MEASURED` rather than a zero (`app/api/ops.py`).

### 3.6 Tests
- `tests/api/` (Testcontainers Postgres 17, only the LLM boundary faked; **thorough** where a silent bug costs money or opens the service): redeem, single use under concurrency, revoked keys, 401 shapes, bucket math with a controlled clock, bucket atomicity (20 threads), tenant cap, spend reserve under concurrency, reconcile, 503 with cached answers still served, quota refunds, failing engine → 500 without internals, citation-lookup limit, origin secret required. One test per feature elsewhere: response contract, cache, single-flight, follow-up reaches the engine as `PreviousTurn`, limits and shapes, CORS and origin, health, feedback ownership, admin stub path, drawer endpoints, usage and stage rows, the UI served, OpenAPI snapshot, reports.
- `tests/unit/api/`: cache keys, citations, error shapes, the edge middleware, the stub planner, UI helpers under node, the k6 scripts parse, the results parser, `deploy.sh` and `ssm_run.sh` against fake binaries.
- CI (`.github/workflows/ci.yml`) runs `tests/api` after the unit tests (GitHub's runners have Docker). `make test-api` locally. **The first CI run of the new step has not happened yet.**
- `make test lint` as of this commit: the unit and property run has 2 failures in `tests/unit/eval/` and 33 errors in `tests/unit/test_embedding*.py` that are **not from this work**: the eval ones are in code from `feat/fast-finish` (Lane 1); the embedding ones need `make fetch-model` (the ONNX model is not downloaded in this worktree).

### 3.7 Load tests (scripts only; Track L runs them)
**Run k6 from CloudShell in us-east-2** (08 "Track L"), not from a laptop. One run per target rate; each writes a small JSON through `handleSummary`; `python -m load.parse_k6 --test T8a --p99-ms 150 --generator "CloudShell us-east-2"` copies them into `load/results/T8a.json` with the **highest rate that met every threshold and kept up** (no dropped iterations, achieved rate within 5%), else `NOT MEASURED`.
- **The server-side stub LLM** (`X-Stub-LLM: 1` + `X-Admin-Token`, enabled only when `EDGARQA_API_ADMIN_TOKEN` is set): the **real** pipeline (entity resolution, the compiler's SQL, hybrid retrieval with the real embedder) with the planner, composer and reranker stubbed (`app/api/stubs.py`). It skips the rate limit, the daily cap and the spend guard (it costs nothing) and has its own cache scope (`engine_version = stub`), so a run never fills or reads the real cache. The planner stub picks a company, metric and year by hash of the question, so a run spreads over the tables. It says nothing about model latency or answer quality.
- `numeric_path.js` **T8a**: unique numeric questions; thresholds p99 < 150 ms, errors < 1% (the manual's). `cached_path.js` **T8b / T7-cached**: `setup()` asks 20 fixed questions once, then the run asks them again; p95 ≤ 100 ms target. It uses the stub because a live key would hit the per-key rate limit; the hit path is the same code. `retrieval_stubbed.js` **T8c**: narrative questions; the manual wants the reranker measured separately (pairs per second on the box's CPU), which this does not do. `uncached_sample.js` **T7 live**: at most 50 questions, one virtual user, real models (`STUB=0`; **spends money**: the cap for the sample is $1, 08 Track L; the tester needs a raised rate limit through `/opt/edgarqa/api.override.env`). Its questions are generic templates, not dev questions.
- Tuning knobs the manual lists (workers, pool size, `hnsw.ef_search`): gunicorn runs **1 worker** by default (`WEB_CONCURRENCY`), pool 20, 3 engine instances, because the box's Postgres has `max_connections = 50` (`serving/postgres.conf`); worker count and pool sizes are in `deploy/deploy.sh` and `api.override.env`. **No tuning has been measured.**

## 4. Claude Code session plan (as run)
Security subset first (auth, limits, spend, edge) with Testcontainers; then cache and single-flight, telemetry, reports; then the k6 scripts and the parser. The `reviewer` subagent read the API core before the first push; its findings (fail-closed origin secret, quota refunds, drawer rate limit, engine-pool race) are fixed and tested.

## 5. You write
The concurrency argument for the spend guard (ADR-019 in the manual's numbering; the argument is in §3.2 above and in the `app/api/limits.py` docstring), the interpretation of the load results, and the scaling discussion ("what breaks at 100×") in `docs/results.md` prose, around the auto tables.

## 6. Definition of done (honest status)

- [x] Redeem / auth / rate limit / spend cap / cache covered by integration tests (`tests/api`, Testcontainers) and wired into CI. *The CI run itself is pending.*
- [ ] T7 (per route uncached, cached) and T8a/b/c measured from a same-region load generator: **NOT MEASURED**. Scripts, parser and thresholds are ready (§3.7).
- [ ] A Jaeger screenshot of one full trace for the README: **NOT DONE** (needs the box; Jaeger runs on it bound to localhost, read it with an SSM port-forward, `docs/runbook.md`).
- [x] `make llm-spend` and `make latency-report` work against `usage_log` (tested on real requests through the app; **not yet run on production data**).

## 7. Pitfalls
- Throughput measured with the reranker on CPU and called T8 (the stub reranker exists for this).
- A limiter implemented as GET + SET (not atomic). Cache keys without `corpus_version`. Logging full questions with API keys: keys are never logged, `key_id` is what identifies a caller.
- A load key on the **stub path** must never be shared: the admin token turns off every limit.

## 8. Interview prep
- Token bucket vs sliding window; why one SQL statement; what happens when Postgres is down (the API is down: fail closed, and there is nothing else to fail open to).
- The spend guard race, the fix, and the slack that remains.
- Why Postgres instead of Redis here, and what number would make you reverse that.
- Your latency breakdown and the top optimization by measured impact (**NOT MEASURED** until Track L).

## 9. Contract requests (applied to 05 on 2026-12-05, ADR-073; Hard rule 7)
The text below is what Track P asked for; `05_data_contracts.md` now holds all eight (sections 3, 4.3 and 5). Each needed `docs/plan/05_data_contracts.md` updated, then an ADR if it changes a shape, before the models are treated as settled:
1. **`POST /v1/ask` request: optional top-level `previous: {question, plan, answer?}`** (the stateless follow-up of 08/M09; the server keeps no conversation). `AskRequest.previous` in `app/api/schemas.py`.
2. **`AskResponse.caveats: list[str]`** (05 §4.3's `Answer.caveats`; the UI shows them).
3. **`verification` is `null` when the verifier did not run** (it is off by default until Sprint C decides); `route.source` is `"planner"` and `route.confidence` null until the router (M7) is in the serving path.
4. **Citation shape for a calc claim:** a calc over facts is `kind: "fact"` with `fact_ids` of its fact inputs and a label naming the expression; a calc that reads a number from a passage is `kind: "chunk"` with the quotes joined by " ... ". No new field.
5. **Error codes beyond 05 §5:** `403 forbidden`, `404 not_found`, `413` (as `invalid_question`), `400 invalid_invite`, `429 daily_cap_reached`, `503 busy`.
6. **Tables beyond 05 §3** (`serving/sql/api/001_api_schema.sql`): `api_bucket`, `api_tenant_day`, `api_spend`, `api_cache`, `api_stage_log`. `usage_log` is unchanged; per-stage timings are in `api_stage_log`, not in `usage_log`.
7. `03_architecture_and_stack.md` and the CLAUDE.md "Commands" still say Redis holds the cache, rate limit and spend guard (ADR-070 replaces that); `redis` is dropped from the `api` dependency group.
8. `usage_log.cost_usd` and the response's `usage.cost_usd`: Decimal in storage, float in the response (display only).
