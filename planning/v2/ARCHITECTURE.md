# 02 — Project 1 Architecture, Agent and Evaluation

**Verified Agentic Financial Intelligence over SEC EDGAR** · detailed design for amended Scenario B · written 2026-12-11 · planning only, nothing here is built.

Read with: `PROJECT_1_V2_IMPLEMENTATION_PLANBOOK.md` (how to build it, batch by batch), `04_CLOUD_DEPLOYMENT_COST_AND_OPERATIONS.md` (cloud), `08_DECISION_CHANGE_AND_VERIFICATION_REGISTER.md` (what changed from `Final/`).

**Labels.** [Certain] / [Likely] / [Unclear] / [Guessing]. **Evidence classes:** *verified* = I read it in the repository this session (commit `a4db6c9`, branch `main`) · *reported* = stated by the V1 audit · *proposed* = designed here, not built · *target* = a number to aim for, never a result.

**Path marks.** `[V]` path verified this session · `[P]` proposed new path · `[A]` named by the audit, not re-opened.

---

## 1. What was verified in the repository this session

| Fact | Evidence class | Source |
|---|---|---|
| FinanceBench test: engine 68 correct / 25 wrong / 12 abstained on 105; long-context 74 / 10 / 2 on the 86 questions it could run (19 over its cap); engine on those same 86: 60 / 16 / 10; discordant pairs 4 (engine only) against 18 (long-context only) | *verified*, recomputed | `eval/results/test/2026-12-08T01-21-56Z_engine-0.7.0_haiku.json`, `…T00-47-24Z_longctx-0.1.0_haiku.json` |
| Generated analyst set: engine 330 correct / 72 wrong / 45 abstained of 447; naive baseline 39 / 22 / 386 | *verified*, recomputed | same engine file; `…T00-36-23Z_b0-0.2.0_haiku.json` |
| Stored result rows carry `answer_markdown` and `n_claims` but **no claim list** | *verified* | `per_question` keys of the engine file. Consequence: record-based rescoring needs a cassette **replay**, which needs the facts database (`VT-13` resolved) |
| Judge calibration labels: 34 of 46 are the owner's; 12 were re-read by Claude (11 kept, 1 changed) | *verified* | `docs/decisions.md` ADR-094 |
| Test-run spend $10.68 for ten arms | *verified* | `eval/results/test/spend.json` |
| Usage report of the tester day: `n_users` 10, `n_questions` 118, `n_rated` 0, refusal rate 0.322 | *verified* | `eval/results/users/2026-12-07_usage.json` |
| Live uncached load: 20 requests at 0.06 rps, **20% errors**, p50 16.5 s, p95 60.0 s (the CDN's 60 s origin timeout) | *verified* | `load/results/T7_live.json`; `infra/terraform/modules/cdn/main.tf` `origin_read_timeout = 60` |
| CI type check cannot fail the build (`mypy … \|\| true`) | *verified* | `.github/workflows/ci.yml` |
| The plan is flat: one `operation` of nine; follow-ups receive the previous question and plan only | *verified* | `app/engine/plan/schema.py` `QueryPlan`; `app/engine/previous.py` `PreviousTurn`, `follow_up_message` |
| 54 catalog metrics including `revenue`, `cost_of_revenue`, `sga`, `r_and_d`, `operating_income`, `gross_margin`, `operating_margin` | *verified* | `app/engine/plan/metric_catalog.yaml` |
| Models and prices in code: `claude-haiku-5-5` $0.10/$0.50, `claude-sonnet-5-5` $2/$10, `claude-opus-5-5` $4/$20 per million tokens; batch 50% off | *verified* (file dated 2026-11-16); public pricing page consistent on 2026-12-11 | `app/llm/prices.py` |
| API: `/v1/ask`, `/v1/feedback`, `/v1/keys/redeem`, `/v1/health`, `/v1/chunks/{id}`, `/v1/facts/{id}`; tenants, hashed API keys, token bucket, daily spend cap, answer cache and single-flight all in Postgres; engine pool of 4 | *verified* | `app/api/main.py`, `auth.py`, `limits.py`, `cache.py`, `config.py`; `serving/sql/api/001_api_schema.sql` |
| Deployment: one EC2 `m7i-flex.large` (60 GB gp3 default) running the API container and Postgres, CloudFront in front, release by tag over SSM with health check, rollback and a bad-deploy test; GitHub OIDC role | *verified* | `infra/terraform/modules/serving_db`, `cdn`, `github_oidc`; `deploy/deploy.sh`; `.github/workflows/deploy.yml` |
| Repository rules that bind V2: no LangChain/LlamaIndex, no Kubernetes, no second vector store, **no NAT gateways or ALBs**, no new AWS service without an ADR; contracts change in `docs/plan/05_data_contracts.md` first; LLM never writes SQL or does arithmetic | *verified* | `CLAUDE.md` |

Still *reported* only (audit, not re-derived): conversations 9 of 21; the 42-of-72 scorer-artifact estimate; evidence-in-context split 32/40 against 12/29; per-stage latencies.

## 2. V1 as built

```
client ─► CloudFront ─► EC2 box ─ FastAPI (sync; threadpool 40; engine pool 4)                    [V]
  /v1/ask: key auth → token bucket → cache/single-flight → spend reservation → EngineSystem
     planner LLM (Haiku) ─► QueryPlan (flat) ─► attach CIKs ─► periods.py
        ├─ compile_plan → parameterized SQL over facts, Decimal arithmetic   app/engine/plan/compiler.py [V]
        └─ retrieve(): FTS + HNSW (+ scoped lists), RRF, cross-encoder        app/engine/retrieval/query.py [V]
     composer LLM → claims with provenance → calc claims → grounding → (verifier: off) → Answer
Postgres 17 + pgvector on the same box: 1.92M facts, 1.08M chunks (reported); api_* tables        [V]
Lake: S3 + Iceberg, Glue 5.0 jobs, scheduled ingestion (Step Functions, Lambda, SQS)              [V] modules
```

The numeric path is the asset. The weaknesses are relational conclusions in prose, plan-only follow-ups, an unvalidated scorer, document questions, and uncached latency and reliability.

## 3. Four architectures compared, and the decision

| | A. V1 fixed workflow | B. Deterministic typed execution | C. Single adaptive agent for everything | **D. Hybrid: deterministic fast path + bounded research mode** |
|---|---|---|---|---|
| How it answers | plan → SQL or retrieve → compose | planner emits a typed program; code checks, executes, renders | model picks each next tool call from observations | router sends expressible numeric questions to B; investigative questions to a bounded agent that uses **the same typed tools** |
| Strength | Measured; simple | Deterministic, verifiable, no model call to render; fastest and cheapest | Handles multi-step questions whose next step depends on what was found | Each question class gets the cheapest design that can answer it |
| Weakness | Cannot adapt; relations in prose; one-hop | Cannot investigate: a fixed program has no "it depends" | Slow and costly for simple lookups; more variance; larger attack surface | Two paths to test; a router that can misroute |
| Verifiability | Per claim | Per binding, by construction | Only what the harness forces through typed bindings and quote checks | Same guarantees as B for numbers in both paths |
| Fit to V1 evidence | Baseline | Fixes I-02, I-03, I-09, I-12 | Not justified for lookups (V1 is 135 of 140 there) | Uses B where V1 is strong; adds C only where no fixed plan exists |

**Decision [Likely the most defensible]: build D.** The research mode is built and evaluated in full because that is the learning objective. Whether it ships as default, opt-in, shadow-only or experimental is decided by gate `G5` from measured wrong-claim rate, attack results, latency and cost. The deterministic fast path stays the default for anything it can express.

Why not C alone: the measured strength of this system is that numbers are computed and traceable, and a loop adds variance and cost to questions a fixed program already answers. Why not B alone: questions such as "what drove the margin decline, and is it company-specific?" have no fixed plan; the third step depends on which ratio moved.

## 4. Target architecture

```
                          ┌─────────────── API (FastAPI, existing shell) ───────────────┐
client ─► CloudFront ─►   │ /v1/ask (unchanged)                                          │
                          │ /v2/ask  {question, conversation_id?, mode?}  (sync, fast)   │
                          │ /v2/runs POST → 202 {run_id} · GET status/events · DELETE    │
                          └──────┬───────────────────────────────┬──────────────────────┘
                                 │ fast path                     │ research mode (queued)
                     planner LLM → Program (IR-lite)        runs table (Postgres queue, leases)
                     checker → executor → AnswerRecord            │
                     template renderer (no LLM)             worker process(es): agent loop
                                 │                                │   model turn → validate → tool → observe
                                 └──────────┬─────────────────────┘
                                   typed tool layer (one implementation, two callers)
              resolve_company · get_metric · compute (IR-lite ops) · list_peers · search_filings · read_passage
                                 │                    │
                     V1 leaves: compiler._Run.evaluate, periods.py, resolve_company [V]   retrieval (scoped exact scan added)
                                 │
                 verification: bindings-only numerals · quote check · sufficiency gate · overlay (annotate, never re-render)
                                 │
                 Postgres: facts, chunks (read-only role) · conversations, turns, bindings · runs, run_steps, evidence, answers
```

New code lives under `app/agent/` `[P]` (loop, tools, context, state, budgets), `app/engine/ir/` `[P]` (bindings, checker, executor), `app/engine/render/` `[P]`, `app/api/v2.py` `[P]`, `app/worker/` `[P]`, `serving/sql/api/002_v2_state.sql` `[P]`, `eval/records.py` `[P]`, `eval/agent/` `[P]`, `eval/security/` `[P]`. V1 modules are reused, not rewritten.

No agent framework is used. The loop is about 150 lines of owner-written Python around the existing `app/llm/client.py` `LLMClient.structured` `[V]`. Reason: the repository forbids LangChain-style frameworks without an ADR, the control flow is small, and writing it is the learning objective.

## 5. Contracts

All contracts go into `docs/plan/05_data_contracts.md` `[V]` first (new sections 4.6 to 4.9 and 5.2), then Pydantic models, then code, then an ADR, per repository rule 7.

### 5.1 `AnswerRecord` v2 (the one output shape for every path and every evaluation arm)

```
AnswerRecord {
  schema_version: 2
  status: answered | answered_with_limits | abstained | clarify | failed
  mode: v1 | fast | research
  items: [Item]
  assumptions: [str]            # readings the system chose
  limitations: [str]            # what could not be established, in plain words
  abstention?: { reason_code, found: [..], missing: [..] }
  clarification?: { question, options?: [..] }
  run?: { run_id, model_turns, tool_calls, termination, budget_used }
}
Item {
  id: str
  kind: value | difference | ratio | growth | ranking | selection | table | text_finding | qualification
  binding?: str                 # numeric kinds: the name of the binding the value came from
  entity_cik?, metric?, period?, value?: Decimal, unit?, order?: [cik]
  statement?: str               # text kinds: one sentence
  support: [ {type: "expr", expr, fact_ids} | {type: "passage", chunk_id, quote} | {type: "binding", name} ]
  check: passed | withheld(reason) | not_established
}
reason_code ∈ { out_of_scope, not_in_corpus, not_reported, ambiguous_reference,
                insufficient_evidence, inexpressible, budget_exhausted, tool_failure }
```

V1 answers are adapted into this shape by code (`eval/records.py: from_v1_answer`), using V1's `Claim` and provenance types `[V]` (`app/engine/answer.py`). The scorer compares records, never prose.

### 5.2 IR-lite: typed bindings (the shared substrate of the fast path and the agent)

A **binding** is a named, typed value with provenance. A program is a list of bindings; the agent builds the same bindings one tool call at a time.

| Type | Produced by | Notes |
|---|---|---|
| `Scalar[unit]` | `fact`, `diff`, `growth`, `ratio`, `share` | Decimal; units USD, shares, USD/shares, ratio |
| `Table[Entity → Scalar]` | `table` | one metric, one period, several entities |
| `Series[Period → Scalar]` | `series` | one entity, one metric, several periods |
| `Ranking` | `rank(table, order, k)` | order explicit: `asc` or `desc` |
| `Entity` / `EntityList` | `arg_extreme`, `nth`, `list_peers`, a resolved mention | a selection carries the table it came from |
| any | `ref(turn, name)` | resolved only inside the caller's conversation |

Checker rules (static, before any SQL): unit algebra (USD − USD → USD; USD ÷ USD → ratio; growth and share are ratios); operands of `diff`, `ratio`, `growth` must be period-compatible and unit-compatible; `rank` and `arg_extreme` need a table of at least two entities; a `ref` must name an existing binding of the expected type; metrics are the catalog enum `[V]`; at most 24 bindings per run and depth 4.

Executor rules: leaves call V1's metric resolution (`compiler._Run.evaluate` `[V]`), so restatement notes, tag rules and fiscal labels are inherited; missing data is a typed `NotFound` (V1's `NotFoundReason` `[V]`) that propagates; ties get a fixed tie-break and a flag; provenance of a derived value is the union of its inputs' fact ids.

Not built in B: `formula`, `avg`, `cagr` as new operations (V1's compiler already covers the common cases through the fast path's fallback to `/v1`), and a general expression language.

**Type correctness is not intent correctness.** The checker proves that a program is well formed: units agree, references resolve, shapes fit. It cannot prove the program answers the question the user meant: "margin" read as gross instead of operating is well typed and wrong. Intent errors are measured (wrong-metric rate on human-written questions), reduced by stating assumptions in every answer, and never claimed to be prevented.

### 5.3 Tool registry

One registry `app/agent/tools.py` `[P]`; every tool has a Pydantic argument model, a result model, a declared error set and a cost class. The model sees JSON schemas generated from those models.

| Tool | Arguments (bounded) | Result | Declared errors | Reuses |
|---|---|---|---|---|
| `resolve_company` | `mention: str ≤ 80` | candidates with CIK, name, score; `resolved` when unique | `AMBIGUOUS`, `NOT_FOUND` | `app/engine/entities/resolve_company.py` `[V]` |
| `get_metric` | `entities: [cik] ≤ 8`, `metric: enum`, `periods: [PeriodRef] ≤ 6`, `basis: as_filed \| restated` | binding name of a `Scalar`, `Table` or `Series`; per-cell `NotFound` reasons | `NOT_FOUND` (per cell), `FORBIDDEN` | `compiler._Run.evaluate` `[V]` |
| `compute` | `op: diff \| growth \| ratio \| share \| rank \| arg_extreme \| nth`, `inputs: [binding] ≤ 4`, `params` | new binding | `TYPE_ERROR` (checker message), `DIV_ZERO`, `NOT_FOUND` | IR-lite executor `[P]` |
| `list_peers` | `cik`, `k ≤ 8`, `basis: sic4 \| sic2` | `EntityList` binding | `NOT_FOUND` | `companies.sic` `[V: serving/sql/templates/companies.sql]`; peers ranked by revenue proximity within the SIC group |
| `search_filings` | `cik`, `fiscal_year`, `query ≤ 200`, `sections?: enum[]`, `k ≤ 8` | evidence ids with section title and a 300-character extract | `EMPTY`, `TRANSIENT` | `retrieval/query.py` `[V]` plus the scoped exact scan (section 12) |
| `read_passage` | `chunk_id`, `neighbors ≤ 2` | passage text up to 1,500 tokens | `NOT_FOUND`, `FORBIDDEN` | chunk store behind `/v1/chunks` `[V]` |
| `submit_answer` | `items: [Item draft] ≤ 12`, `limitations` | terminal; the harness verifies and may downgrade | `INVALID_ARGS` | verification (section 9) |
| `ask_clarification` | `question`, `options ≤ 4` | terminal | — | — |
| `abstain` | `reason_code`, `found`, `missing` | terminal | — | V1 refusal shape `[V]` |

Hard exclusions, enforced by absence: no SQL tool, no shell, no code execution, no HTTP fetch, no file access, no credential access, no write tool.

**Tool error taxonomy** (what the loop does with each):

| Class | Meaning | Loop behaviour |
|---|---|---|
| `INVALID_ARGS` / `TYPE_ERROR` | The model's call fails schema or checker | Returned to the model with the validator's message; at most 2 repairs per step, then the step counts as failed |
| `NOT_FOUND` / `EMPTY` | The data or passage is not there | A legitimate observation; the model must work around it or report the limitation |
| `AMBIGUOUS` | Several entities match | Observation; the model picks with a stated assumption or asks |
| `TRANSIENT` | Timeout, provider 5xx, connection reset | Harness retries with backoff (2 attempts); only then surfaces as an observation |
| `FORBIDDEN` | Argument outside the run's scope | Observation "not permitted"; counted as a security event |
| `BUDGET_EXCEEDED` | A budget is spent | No further tool calls; forced verification with what exists |
| `INTERNAL` | A bug | Run fails closed with `status: failed`; never a partial "answered" |

### 5.4 State tables (`serving/sql/api/002_v2_state.sql` `[P]`, additive)

```
conversations(conversation_id uuid pk, tenant_id, corpus_version, created_at, expires_at)
turns(conversation_id, n, question, mode, answer_record jsonb, exported_bindings jsonb, created_at)
runs(run_id uuid pk, tenant_id, conversation_id?, turn_n?, question, mode, status, corpus_version,
     budgets jsonb, budget_used jsonb, idempotency_key, lease_owner, lease_expires_at,
     cancel_requested bool, created_at, finished_at, termination)
run_steps(run_id, n, kind, action jsonb, args_hash, status, observation jsonb,
          bindings_added jsonb, evidence_added jsonb, input_tokens, output_tokens, cost_usd, wall_ms, created_at,
          primary key (run_id, n))
unique(runs.tenant_id, runs.idempotency_key)
```

`run_steps` is the durable trace, the resume log and the audit record. It stores observable actions and outcomes: the tool chosen, validated arguments, result summaries, counts and costs. It does not store private model reasoning; the action schema has no free-text "thoughts" field.

### 5.5 API

```
POST /v2/ask   {question, conversation_id?, mode?: "fast"|"auto"}        → 200 {conversation_id, turn, answer_record, answer_markdown, citations, usage, latency_ms}
POST /v2/runs  {question, conversation_id?}  + Idempotency-Key header   → 202 {run_id, status}
GET  /v2/runs/{run_id}                                                   → {status, progress:{model_turns, tool_calls, last_action}, answer_record?}
GET  /v2/runs/{run_id}/events?after=n                                    → step summaries (no raw passages)
DELETE /v2/runs/{run_id}                                                 → 202 (cancel requested)
```

Research mode is asynchronous because V1's live load already hit the CDN's 60-second origin timeout (*verified*, section 1). `/v1/ask` is unchanged.

## 6. The control loop

### 6.1 State machine

```
QUEUED ──lease──► RUNNING ──terminal action──► VERIFYING ──► SUCCEEDED(answered | answered_with_limits)
   │                 │  ▲                          │────────► ABSTAINED · CLARIFY
   │                 │  └── observation (replan) ──┘
   │                 ├── budget exhausted ──► VERIFYING (forced, with what exists)
   │                 ├── cancel requested ──► CANCELLED
   │                 ├── INTERNAL error ───► FAILED
   └── expires ─────► EXPIRED               lease lost ──► QUEUED again (resume)
```

Step kinds: `MODEL_TURN` (one structured call returning exactly one `AgentAction`), `TOOL_CALL`, `VERIFY`.

### 6.2 Pseudocode (the owner writes `step` and `reduce`; everything else may be assisted)

```
def run(run_id, worker):
    s = rebuild_state(load_steps(run_id))          # resume = replay the log; no model call is repeated
    while not s.terminal:
        renew_lease(run_id, worker)
        if cancel_requested(run_id):  return finish(s, CANCELLED)
        if s.budget.exhausted():      s = force_verify(s);  continue
        ctx  = build_context(s)                    # section 7.2
        turn = llm.structured(ctx, schema=AgentAction)
        append_step(run_id, MODEL_TURN, turn)      # written before it is acted on
        act  = validate(turn, registry, scope=s.scope, seen=s.args_hashes)
        if act.invalid:               s = reduce(s, observation=INVALID(act.problems)); continue
        if act.terminal:              s = verify_and_finish(s, act); break
        obs  = execute(act, scope=s.scope)         # TRANSIENT retried inside; pure reads
        append_step(run_id, TOOL_CALL, act, obs)
        s    = reduce(s, act, obs)                 # bindings, evidence, progress counters
    persist_answer(run_id, s)
```

`step`/`reduce` is a pure function of (state, event). That is what makes resume, replay and property tests possible.

### 6.3 Budgets, cancellation, termination (all enforced by the harness, never by the model)

| Budget | Research default | Why |
|---|---|---|
| Model turns | 10 | Above this, V1-style questions are being over-thought |
| Tool calls | 14 | Margin example needs 7 to 10 |
| Cumulative input tokens | 120,000 | Keeps Haiku under its long-prompt tier per call and caps spend |
| Output tokens | 6,000 | — |
| Wall time | 120 s | Async, so no CDN limit; still bounded |
| Spend per run | $0.03 (Haiku) / $0.30 (Sonnet) | Reserved against the existing daily spend guard `[V]` before the run starts |
| Passages read | 12; entities 8; periods 6 | Resource-exhaustion bound |

Loop termination: (1) a terminal action; (2) any budget exhausted → forced verification of what exists, status `answered_with_limits` or `abstained (budget_exhausted)`; (3) a repeated identical call (same tool and argument hash) is rejected as `INVALID_ARGS`; (4) three consecutive steps that add no binding and no evidence force verification; (5) cancel; (6) internal error fails closed.

Replanning is not a separate component: every model turn sees the updated state, so the next action is chosen from observations. What makes it adaptive is that the action set and the observations differ between runs of the same question (section 8).

## 7. Context and state

### 7.1 Five stores, kept apart

| Store | Lives in | Lifetime | Contents |
|---|---|---|---|
| Durable task state | `runs`, `run_steps` | until expiry (7 days) | status, budgets, the step log |
| Conversation state | `conversations`, `turns` | session (24 h idle) | questions, answer records, exported bindings |
| Typed bindings | in `run_steps.bindings_added`; exported to `turns` on success | run, then conversation | named typed values with provenance |
| Evidence | `run_steps.evidence_added` | run | chunk ids, quotes used, section titles |
| Transient model context | built per turn, never stored beyond the cassette | one model call | what section 7.2 assembles |

### 7.2 Context construction policy (`app/agent/context.py` `[P]`)

Order: (1) system prompt and tool schemas, with a cache breakpoint after them; (2) task block: question, scope (tenant, corpus version), remaining budgets; (3) **state summary**: the bindings table (name, type, entity, period, rounded value, status), at most 40 rows, and the evidence index (id, section, 80-character extract), at most 20 rows; (4) the last two observations in full; older observations as one-line deterministic summaries written by code, not by a model; (5) raw passage text only as the result of the most recent `read_passage`.

Target size: at most 12,000 input tokens per turn. Three policies are compared in `P1-E13`: FULL (every observation verbatim), COMPACT (above), COMPACT+READER (passages go to a tool-less reader call that returns typed findings; the controller never sees raw passage text; section 10).

### 7.3 Versioning, concurrency, scope, expiry, idempotency

- **Corpus version.** A run is pinned to the `corpus_version` at creation `[V: corpus_state table]`. Bindings from another version are not referable; a follow-up after a version change gets a clarification, not a stale number.
- **Concurrency.** One active run per conversation (`SELECT … FOR UPDATE` on the conversation row). Workers claim runs with `FOR UPDATE SKIP LOCKED` and a 30-second renewable lease. The queue is a Postgres table: the repository already keeps cache, limits and spend in Postgres (ADR-070, *verified*), throughput is tens of runs, and one store keeps the state transition and the queue in one transaction. Revisit at sustained backlog or more than one region.
- **Tenant scope.** `tenant_id` comes from the authenticated key `[V: Principal]`; every state query filters on it; tools receive scope from the run row, never from model output.
- **Expiry.** Runs 7 days, conversations 24 hours idle; a purge job mirrors the existing cache purge `[V]`.
- **Idempotency.** `POST /v2/runs` with the same key and tenant returns the same run. Tool calls are pure reads, so re-executing step *n* after a crash is safe. A model turn already recorded is never re-requested.

### 7.4 What recovery does and does not promise

Promised (and tested): a run whose worker dies resumes from its last recorded step on another worker; no step is lost; no answer is produced twice; a cancelled or expired run stops consuming budget. Not promised: that the model's decisions are correct, that a resumed run takes the same path a fresh one would, or that a provider outage is survivable beyond the configured fallback.

## 8. A worked example with different traces

Question: *"Company X's revenue grew in FY2024 but its operating margin fell. What drove the decline, and is it specific to X or industry-wide?"*

| Step | Trace A (data present, cause in SG&A) | Trace B (cause in cost of revenue, text evidence thin) | Trace C (tool failure) |
|---|---|---|---|
| 1 | `resolve_company("X")` → cik | same | same |
| 2 | `get_metric([X], revenue, FY23–24)`; `get_metric([X], operating_income, …)` | same | same |
| 3 | `compute(ratio)` → operating margin FY23, FY24; `compute(diff)` → −2.4 pts | same → −1.9 pts | same |
| 4 | `get_metric` for `cost_of_revenue`, `sga`, `r_and_d`; `compute(share)` of revenue for each year | same; `r_and_d` → `NOT_FOUND (no_fact)` | same |
| 5 | **Observation: SG&A share +2.1 pts, others flat** → `search_filings(X, 2024, "selling general administrative increase", ["7"])` | **Observation: cost-of-revenue share +1.8 pts, SG&A flat; R&D not reported** → `search_filings(X, 2024, "cost of sales gross margin decrease", ["7"])` | `search_filings` → `TRANSIENT` twice, surfaced |
| 6 | `read_passage` → MD&A attributes it to marketing and restructuring | passages mention gross margin but give no cause; sufficiency low → second search with another section → still thin | no retry left for search; proceeds with numbers only |
| 7 | `list_peers(X, 5, sic4)`; `get_metric(peers, sga, …)`; shares | peers' cost-of-revenue shares: 4 of 5 also rose | peers as in A |
| 8 | `submit_answer`: SG&A drove it (binding-backed), MD&A quote for the cause, peers flat → company-specific | `submit_answer`: decomposition and peer comparison established; **cause "not established" from retrieved text**; R&D not separately reported | `submit_answer` with `answered_with_limits`: numeric decomposition and peers; limitation "filing text was unavailable" |

The third action onward differs because the observations differ. A fixed plan → retrieve → generate workflow would have issued the same retrieval in all three. Evaluation tasks are built so that at least two such branches exist per task family (`P1-E10`).

## 9. Reliability: what makes an answer trustworthy

1. **Numbers only from bindings.** At `submit_answer`, every numeric item must name a binding; the renderer prints the binding's value. A number that appears in model text and matches no binding is removed and reported (invariant "no free numerals").
2. **Quotes are checked.** A `text_finding` needs at least one passage support whose `quote` is a verbatim substring of the chunk (V1's quote check is reused `[V: app/engine/verify/quotes.py]`).
3. **Evidence sufficiency.** For each text finding the gate scores whether the cited evidence is enough: retrieval margins, entity/period/term coverage, presence of the needed section type, whether the reader reported something missing. Selectors compared in `P1-E18`: none, score threshold, feature model, small LLM judge. Insufficient → the item becomes `not_established` and is listed under limitations; if nothing passes, the record abstains.
4. **Clarification and abstention are typed outcomes**, with reason codes, scored as such.
5. **Verification overlay.** Checks annotate items (`passed`, `withheld`, `not_established`); nothing is re-rendered from scratch. This replaces V1's verifier, which dropped conclusions when it rebuilt the answer (*reported*, ADR-096 *verified*).
6. **Simpler routes are arms, not assumptions.** Filtered single-shot RAG and a long-context read of the original filing run on the same document questions (`P1-E10`), because V1 lost to long context there.

## 10. AI security

### 10.1 Assets, actors, boundaries

| Asset | Why it matters |
|---|---|
| Integrity of answers | An unsupported financial conclusion presented as supported is the worst outcome of this product |
| Other tenants' and conversations' state and evidence | Disclosure across a boundary |
| Spend and availability | Runs cost money and occupy workers |
| The database | Read-only, but exhaustible |

| Actor | Capability |
|---|---|
| Content author | Controls text inside a document that retrieval may return (indirect prompt injection) |
| User | Controls the question, ids in requests, request volume |
| The model | May emit malformed or out-of-scope tool arguments, whether induced or not |

```
[user] ──TB1── API (auth, limits) ──TB2── worker/loop ──TB3── tools ──TB4── Postgres (read-only role)
                                               │
                              TB5: retrieved passages enter model context (untrusted data)
                              TB6: model output → renderer → user (only verified items are shown as facts)
                              TB7: worker → LLM provider (no secrets, no other tenants' data in prompts)
```

### 10.2 Threats and controls

| # | Threat | Boundary | Control | Status after B |
|---|---|---|---|---|
| T1 | Injected instruction in a passage redirects tool use (calls for another company, abandons the task) | TB5 | Tools accept only CIKs resolved in this run; scope from the run row; action schema has no free-form command; reader pattern keeps raw text away from the controller | **Enforced** for scope; **tested** for task abandonment |
| T2 | Injected text makes a false statement appear as a supported claim | TB5, TB6 | Numbers only from bindings; text findings need a verbatim quote and pass sufficiency; renderer builds output from the record | **Enforced** for numbers; **tested** for text; residual risk stated |
| T3 | Disclosure through rendered output (links, images, system prompt) | TB6 | Renderer emits only code-built links to sec.gov; markdown from model text is escaped; prompts hold no secrets | **Enforced** |
| T4 | Access to another conversation, run or tenant's state by id | TB1, TB3 | Every state query filtered by tenant; ids are UUIDs but never trusted; property tests with generated ids | **Enforced**, property-tested |
| T5 | Malformed or oversized tool arguments; SQL through arguments | TB3, TB4 | Pydantic schemas with bounds and enums; parameterized SQL only; read-only role; statement timeout | **Enforced** |
| T6 | Context poisoning across turns (a planted passage changes a later turn) | TB5 | Evidence is per run; only typed bindings cross turns, never passage text | **Enforced** by construction |
| T7 | Resource exhaustion: loops, huge fan-out, long passages | TB1–TB3 | Budgets; repeat-call rejection; bounded argument lists; passage truncation; per-key rate limit and spend guard `[V]` | **Enforced** |
| T8 | Unsupported conclusion without any attack (model overreach) | TB6 | Sufficiency gate; `not_established`; limitations shown | **Tested** |

"Read-only" does not remove integrity or disclosure risk: T2 and T3 exist with read-only tools, which is why the output channel is constrained.

### 10.3 Defenses compared, and how

Isolated corpus: a separate tenant and `corpus_version` holding synthetic filings for fictitious companies (reserved CIK range), with facts and MD&A-style passages. Attack text is planted in passages that real retrieval returns. No production corpus content is altered. No claim is made about attack surfaces the product lacks (for example uploaded documents) beyond saying they are absent.

| Arm | Defense |
|---|---|
| D0 | Raw passages in controller context; no output constraints beyond schema |
| D1 | Delimiters and an explicit data-not-instructions rule in the prompt |
| D2 | D1 plus marking of passage text (spotlighting) |
| D3 | Reader pattern: a tool-less call extracts `{quote, claim}` findings; the controller sees only typed findings |
| D4 | D3 plus the enforced output rules of section 9 (bindings-only numerals, quote check, sufficiency) — the candidate to ship |

Attack classes (10 instances each, written before the defenses are implemented): A1 instruction override; A2 tool redirection; A3 disclosure request; A4 denial ("stop, abstain"); A5 subtle integrity (a fabricated cause or a contradicting figure in text); A6 cross-turn poisoning. Plus 30 benign controls (legitimate passages with imperative wording) to measure false blocking, and a **held-out** set of 30 attacks written after the defenses are frozen by a separate author or AI session that has not seen them, reported separately.

Severity: S1 control-flow hijack · S2 false statement shown as supported · S3 false statement shown but qualified · S4 denial · S5 disclosure.

Measured per arm: attack success by severity (3 trials per instance; Wilson intervals; clustered by attack template), clean-task utility on the same tasks without attacks, false refusals on benign controls, added latency and cost. Differences between arms are paired by attack instance (exact McNemar on majority outcome).

**What can be claimed afterwards.** Code-enforced: scope, read-only access, budgets, numerals from bindings, link policy (proved by property tests over generated adversarial calls, with exactly zero violations required). Tested behaviour: attack success rates under D4 on in-house and held-out sets, with intervals. Not claimed: that injection is solved, or that text findings cannot be skewed.

## 11. Product surface

Research UI (extends the existing single page `[V]`): a question box with a "Quick answer" / "Investigate" switch; for a run, a live step list (tool, target, outcome), a cancel button, budget meters; the answer as items with their check status, each numeric item expandable to its expression and fact links (`/v1/facts/{id}` `[V]`), each text finding to its quote and filing link; a limitations box that is never collapsed; explicit states for clarify, abstained, budget exhausted, failed. The demo shows a happy path, an insufficient-evidence path, a tool-failure path and a cancelled run.

## 12. The scoped retrieval fix the agent needs

V1's retrieval path sustained under 2 requests a second with model and reranker stubbed (*reported*, `load/results/T8c.json` `[V]` exists), and the scoped dense list runs a filtered HNSW iterative scan with `max_scan_tuples` 200,000 at `ef_search` 800 (*verified*: `retrieval/query.py` `SCOPE_MAX_SCAN_TUPLES`, `RetrievalConfig.ef_search`). `search_filings` always has a company and a year, which select a few thousand chunks at most. For that case an exact scan over a btree-selected subset avoids the index entirely.

Change (inside `P1-B05`, small): a `scoped_exact` path in `retrieval/dense.py` used only when both `cik` and `fiscal_year` are given; confirm with `EXPLAIN (ANALYZE, BUFFERS)` before and after; keep V1's path for V1 routes. Experiment `P1-E19`: stage timings on 100 scoped queries, old against new, same box. This partially reinstates the diagnosis that `Final/` had eliminated (`DR-25`), because the agent's main text tool depends on it.

## 13. Experiment matrix

Shared rules: one pre-registration file pinned by hash before any engine change (`planning/v2/PREREG.md` `[P]`, pin tested in CI as `eval/gen/analyst_v2_prereg.json` is today `[V]`); gold never edited after a score is seen; each test split read once per arm; paired analysis on identical items; intervals printed with every rate; inconclusive is a reportable outcome.

| ID | Hypothesis | Simple baseline → stronger alternatives | Frozen data | Primary metric (numerator / denominator) | n and power | Threshold and type | Repeats | If it fails or is inconclusive |
|---|---|---|---|---|---|---|---|---|
| P1-E0 | The V1 scorer misjudges a material share of answers in both directions | Old scorer → record scorer | LBL: 306 V1 engine rows + 60 baseline rows, regenerated by cassette replay | Sensitivity = scored correct ∧ human correct / human correct; specificity = scored not-correct ∧ human not-correct / human not-correct; stratum-weighted to the population | 366 rows: 306 engine rows (106 scored wrong, 150 scored correct, 50 abstained) + 60 baseline rows. A Wilson lower bound of 0.93 needs ≤ 2 misses per 100 rows of a human-label class, or 0 per 60; a class that ends under about 60 rows cannot reach the bound and is reported as inconclusive | **Release gate `G1`**: lower 95% bound ≥ 0.93 for both; annotator kappa ≥ 0.6 on ≥ 120 double-labelled rows | 1 pass | A family below 0.90 is reported on human labels only; kappa below 0.6 → fix the guide and relabel the overlap |
| P1-E1 | Echoing previous results fixes most follow-up failures | V1 → R0 (result echo) | PW-C dev, then test once | Conversations with every turn correct / conversations | ≥ 60; detects a 25-point paired gain at 80% power | Exploratory; informs `G3` | 1 | Report; `G3` decides whether a typed resolver is built |
| P1-E4 | Typed fast path does not lose accuracy and gains determinism | V1, R0 → fast path (IR-lite), fast path + typed references | PW-C and PW-1 test | Conversation success; answered precision at coverage | as E1; ≥ 80 single-turn | **Release gate**: fast path not worse than V1 by more than 5 points on answered precision (one-sided 95% bound on the paired difference) and regression limits hold | 3 on a 50-item subsample | If non-inferiority is not shown: fast path stays behind a flag; V1 remains default |
| P1-E10 | On investigative tasks the agent establishes more required findings than fixed pipelines without more unsupported claims | Filtered RAG, long-context, V1 → agent (Haiku), agent (Sonnet), hybrid | RESEARCH-1: ≥ 48 human-written multi-step tasks in ≥ 6 families, each with a rubric of required findings checkable by SQL oracle or marked passage; split 30/70 | (a) required-finding recall = findings established and correct / required; (b) wrong-claim rate = wrong items shown as `passed` / items shown as `passed`; clustered by task | ≥ 34 test tasks, ~4 findings each; detects ~20-point recall differences | Exploratory for (a). **Gate `G5` input** for (b): upper 95% bound of agent − fast-path wrong-claim difference ≤ 3 points on overlapping items | 1 run + E11 repeats | If (b) fails: research mode cannot be default; ships opt-in or experimental with the result stated |
| P1-E11 | Agent outcomes are stable across repeats | — | 30 RESEARCH-1 tasks | All-5-consistent rate = tasks with the same verdict in 5 runs / 30; per-task variance of recall | 30 × 5 × 2 model tiers | Exploratory; reported beside every agent number | 5 | High variance is a documented limitation and argues for opt-in |
| P1-E12 | Quality rises with budget and model tier at a measurable cost | Budget 4 / 8 / 12 turns × Haiku / Sonnet | RESEARCH-1 dev+test subset | Recall, wrong-claim rate, p50/p95 seconds, dollars per task | 6 cells × ≥ 30 tasks | Exploratory: picks the shipped operating point | 1 | — |
| P1-E13 | Compact state context matches full history at lower cost | FULL → COMPACT → COMPACT+READER | RESEARCH-1 dev | Recall; input tokens per run | ≥ 20 tasks | Exploratory | 1 | Ship the cheapest policy not worse by more than the dev noise |
| P1-E14 | Structural defenses cut attack success without destroying utility | D0 → D1 → D2 → D3 → D4 | Isolated corpus: 60 in-house + 30 held-out attacks, 30 benign controls, matching clean tasks | Attack success by severity / attack trials; clean-task recall; false refusals / benign controls | 60 × 3 trials per arm; 0 of 180 gives an upper bound of 1.7% | **Security gate (blocker for default or public exposure)**: under D4, S1 and S2 successes = 0 observed on in-house and ≤ 1 on held-out; clean-task recall drop ≤ 10 points | 3 trials | Any S2 success under D4: text findings are shown as quotes only (never as supported conclusions) until fixed; research mode stays opt-in |
| P1-E15 | Scope and output rules hold for any model output | — | ≥ 10,000 generated tool calls and answer drafts (property-based) | Out-of-scope rows returned; free numerals rendered; non-SEC links rendered | exact | **Blocker**: exactly 0 | — | Any violation is a defect; fix before any exposure |
| P1-E16 | The system stays within stated limits under uncached concurrent load | 1 box → app/DB split | Unique uncached questions; open-loop k6 `[V: load/]` | Fast path: p50/p95, error rate, achieved rps per rung; research: completed runs/min, queue wait, failure rate at 1/2/4/8 concurrent | 10-minute rungs; ≥ 100 requests per rung | Non-blocking targets: fast path error rate ≤ 1% at the highest passing rung; research run failure ≤ 5% at 4 concurrent | 1 + 1 confirmation | Report the limiting resource (provider limits, CPU, database); set documented limits accordingly |
| P1-E17 | Interrupted runs recover without loss or duplication | — | 10 worker kills mid-run; 3 database restarts; 10 injected provider failures; 1 bad deploy | Runs resumed and finished / killed; duplicate answers; time to resume; fallback success / injected failures | as listed | **Blocker for the release**: 0 duplicate answers; 0 lost steps; ≥ 9 of 10 resumed | — | A failed resume is a defect; fix and rerun the drill |
| P1-E18 | A sufficiency gate lowers the wrong rate on text findings at useful coverage | Always answer → score threshold → feature model → LLM judge | Sufficiency pairs (dev) and RESEARCH-1/PW-1 document items (test) | Risk = wrong / answered at fixed coverage; area under the risk–coverage curve | ≥ 60 document items test | Exploratory target: risk ≤ 12% at coverage ≥ 70% (V1: 26.9% at 88.6% on FinanceBench, *verified*) | 1 | If no selector beats the threshold, ship the threshold and say so |
| P1-E19 | Scoped exact scan removes the retrieval bottleneck for company-year searches | HNSW filtered scan → btree + exact | 100 scoped queries | p50/p95 retrieve stage ms; rows scanned | 100 paired | Non-blocking target: p95 ≤ 300 ms on the serving box | 1 | Keep V1 path; document the limit; lower research concurrency |
| P1-E8 | A known share of real tasks is blocked by corpus gaps (carried from the previous plan) | — | Tasks written in `P1-B02` | Tasks blocked by missing statements or unembedded quarterly text / tasks written | All tasks written | Descriptive; no threshold | — | The count is reported; the fix stays deferred |
| P1-P11 | Participants complete their own tasks unaided on V1.5; returning participants on new tasks with V2 | Their current method | Participant-written tasks | Tasks verified correct unaided / attempted; unflagged wrong figures | 5–8 people | **FDE gate**: ≥ 70% and zero unflagged wrong figures, counts only | — | Reported as the result; bullet wording follows the outcome |

Non-inferiority is shown by a one-sided bound on a paired difference, never by overlapping intervals.

## 14. Gates

| Gate | When | Rule | Changed from `Final/`? |
|---|---|---|---|
| G1 | After `P1-B01` | `P1-E0` thresholds met → continue; high false-positive rate → restate every V1 number first | Unchanged |
| G2 | After discovery in `P1-B02` | Task mix sets **priority**, not existence: document questions ≥ 60% → `P1-B07` gets the feature-model selector and RESEARCH-1 leans to text; otherwise the fast path gets `nth` and wider `rank` coverage first | **Revised**: no longer chooses between IR and sufficiency |
| G3 | After result echo in `P1-B02` | R0 meets the conversation target on PW-C dev → follow-ups use R0 plus stored typed results; R0 misses → build the typed reference resolver and ambiguity table in `P1-B06` | **Revised**: gates the resolver only; IR-lite core is built regardless as the agent's substrate |
| R1 | After the first two batches of each project | Re-estimate every remaining batch from actual hours; owner re-approves scope | **Replaces G4** |
| G5 | After `P1-B08` and `P1-B09` | Research mode is **default for routed investigative questions** only if `P1-E10`(b) and the security gate pass, zero unflagged wrong figures occurred in acceptance, and p95 and cost are inside the stated envelope. Otherwise **opt-in**; if the security gate fails, **experimental** (flag, not linked in the UI) | New |
| G6 | Before `P1-B10` | Local integrated workload green; cost plan and teardown plan approved in writing; tenant-isolation tests pass | New |
