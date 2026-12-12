# Project 1 — V2 Implementation Planbook

**Verified Agentic Financial Intelligence over SEC EDGAR** (`edgar-verified-qa`) · amended Scenario B · authority: `Final_Approved_B`, version B-1.0, 2026-12-11 · status: **awaiting owner signoff; nothing here is built.**

This file is the execution entry point for this repository. It can be copied into the repository (see `Handoff/PROJECT_1_HANDOFF.md`) and followed without reading Project 2's code. Deep design lives in `02_PROJECT_1_ARCHITECTURE_AGENT_AND_EVALUATION.md` (called "file 02" below); cloud detail in `04_CLOUD_DEPLOYMENT_COST_AND_OPERATIONS.md`; how to run a batch in `07_BATCH_EXECUTION_WORKFLOW.md`.

**Labels.** [Certain] / [Likely] / [Unclear] / [Guessing]. **Path and command marks.** `[V]` path read in the repository on 2026-12-11 at commit `a4db6c9` · `[P]` proposed, does not exist · `[E]` Makefile target exists (read, **not executed** in planning) · `[N]` new target to add. Every number called a *target* is a goal, not a result.

**Filenames go stale.** Packets for `P1-B00` and `P1-B01` are copy-ready in `Execution_Packets/`. Every later batch must be refreshed by a Cowork/Opus preparation session against the code as it then is (file 07, section 2).

---

## 0. The practical questions and where they are answered

| Question | Section |
|---|---|
| What exists today? What is verified, what is only claimed? | 1 |
| What remains to build, and why? What changes from V1? | 2, 3 |
| How does the product evolve after every batch? | 3.2 |
| How exactly do we build it? | 6 (one specification per batch) |
| Which files and algorithms are reused, added or changed? | 4, and "Paths" in each batch |
| What will I implement myself? What can Sonnet handle? | 5 |
| What tests and measurements show success? | "Test matrix" and "Done" in each batch; 9 |
| What can go wrong; how do we debug and recover? | "Risks" in each batch; 8 |
| What cloud resources, and when? | 7 |
| What does each batch cost; how long; cumulative timeline? | 3.3, 3.4, "Time and cost" in each batch |
| What do I learn? What can I show in interviews? | "Prerequisites", "Mastery" in each batch; 10 |
| What is out of scope? | 11 |
| What is the release gate, and what if we miss it? | 9 |

## 1. What exists today

### 1.1 Built and verified by reading the repository (2026-12-11)

| Subsystem | State | Evidence |
|---|---|---|
| Numeric path: planner LLM → flat `QueryPlan` → parameterized SQL and Decimal arithmetic → claims with fact provenance | Built; the measured strength | `app/engine/plan/schema.py`, `compiler.py` (`_Run.evaluate`), `app/engine/answer.py` `[V]` |
| 54-metric catalog with tag-resolution rules | Built | `app/engine/plan/metric_catalog.yaml` `[V]` |
| Hybrid retrieval: full-text + HNSW + rank fusion + cross-encoder | Built; slow under scope filters | `app/engine/retrieval/` `[V]` |
| Follow-ups carry the previous question and plan, never the previous result | Built this way (a weakness) | `app/engine/previous.py` `[V]` |
| API: `/v1/ask`, feedback, key redemption, health, chunk and fact views; hashed API keys, tenants, token bucket, daily spend cap, cache with single-flight, all in Postgres | Built | `app/api/*.py`, `serving/sql/api/001_api_schema.sql` `[V]` |
| LLM client: model registry (planner and verifier on Haiku 5.5, composer and judge on Sonnet 5.5), structured outputs, cassettes for stub/record/replay, price table | Built | `app/llm/client.py`, `prices.py` `[V]` |
| Evaluation harness: systems registry, bootstrap and Wilson intervals, gold sets with checksums, pre-registration pin test | Built; **no McNemar, no clustered bootstrap, scorer never validated** | `eval/` `[V]` |
| Cloud: S3/Iceberg lake with Glue jobs; one EC2 box (API container + Postgres) behind CloudFront; release by tag over SSM with health check and rollback; Terraform; GitHub OIDC | Built; box state today unknown (`VT-02`) | `infra/terraform/`, `deploy/`, `.github/workflows/deploy.yml` `[V]` |
| CI: gold check, lint, unit, property and API tests; **type check cannot fail the build** | Built with that gap | `.github/workflows/ci.yml` `[V]` |

### 1.2 Results recomputed this session from stored result files [Certain]

| Result | Value |
|---|---|
| FinanceBench, engine, all 105 | 68 correct, 25 wrong, 12 abstained |
| FinanceBench, long-context arm (ran on 86; 19 exceeded its cap) | 74 correct, 10 wrong, 2 abstained |
| FinanceBench, engine on the same 86 | 60 correct, 16 wrong, 10 abstained. Discordant pairs: 4 engine-only against 18 long-context-only. **The engine loses like-for-like.** |
| Generated analyst set, engine, 447 | 330 correct, 72 wrong, 45 abstained |
| Live uncached load (20 requests, 0.06 rps) | 20% errors; p50 16.5 s; p95 60 s (the CDN origin timeout) |
| Tester day usage file | 10 keys, 118 questions, 0 ratings, 32.2% refusals |

### 1.3 Claimed or reported, not verified by me

Conversation success 9 of 21; the estimate that 42 of 72 "wrong" verdicts are scorer artifacts; per-stage latencies; fact and chunk counts (1.92M, 1.08M); who typed the tester-day questions (`VT-01`); the official degree date (`VT-06`). None of these may be restated as new evidence until its verification task closes (file 08, section 4).

## 2. What V2 adds, and why

| Gap in V1 (evidence) | What is built | Batch |
|---|---|---|
| The scorer has never been validated; one reader estimates most "wrong" verdicts are artifacts (I-01) | `AnswerRecord`, a record-based scorer written by the owner, blind human labels, error rates in both directions | P1-B01 |
| Follow-ups fail because results are not carried (I-02) | Result echo first (cheap baseline); then server-side conversations with typed bindings | P1-B02, P1-B06 |
| Flat plan: no order, no select-then-look-up; relations decided in prose (I-03) | IR-lite typed bindings with a static checker and a deterministic executor; template rendering without a model | P1-B03, P1-B06 |
| Multi-step questions whose next step depends on what was found cannot be answered by a fixed plan (no V1 capability) | A bounded adaptive agent on typed read-only tools, with budgets, cancellation, durable resume and replayable traces | P1-B03, P1-B05 |
| No evidence-sufficiency gate; loses to a long-context read on document questions (I-04) | Typed text findings, quote checks, a sufficiency gate, selective answering, compared with simpler routes | P1-B07, P1-B09 |
| No security evidence for an LLM with tools | Threat model; isolated attack corpus; defenses compared; code-enforced limits proved by property tests | P1-B08 |
| Customer-facing evidence is one short tester session (10 keys, 118 questions, no ratings); who typed the questions is unverified (`VT-01`) (I-06) | `FDE-E1`: discovery, adaptation, observed acceptance sessions, new-task retest | P1-B02, P1-B04, P1-B11 |
| Uncached latency and 20% live errors; synchronous path hits the CDN timeout (I-12, I-13) | Async runs with a worker; scoped exact-scan retrieval; uncached load ladder and failure drills in the cloud | P1-B05, P1-B10 |
| Type check does not gate CI (I-16) | Gate fixed; evaluation regression gate | P1-B01 |

## 3. From V1 to V2

### 3.1 Architecture in one picture

```
V1:  /v1/ask ─► planner LLM ─► QueryPlan(flat) ─► SQL+Decimal ─► composer LLM ─► answer
V2:  /v2/ask ─► planner LLM ─► Program(typed bindings) ─► checker ─► executor ─► template renderer ─► AnswerRecord     (fast path)
     /v2/runs ─► queue ─► worker: [model turn → validate → typed tool → observe]* ─► verify ─► AnswerRecord             (research mode)
     both paths: same tools, same bindings, same verification overlay, same record, same scorer
```

Full design: file 02 sections 4 to 12.

### 3.2 How the product changes after each batch

| After | A user can… | An engineer can… |
|---|---|---|
| P1-B00 | (no product change) | Replay any V1 evaluation locally; read one ledger of every public claim with its denominator |
| P1-B01 | (no product change) | Trust a verdict: scorer sensitivity and specificity are known; CI fails on a type error or an evaluation regression |
| P1-B02 | Ask a follow-up that refers to the previous result (result echo, flagged) | See what practitioners actually ask; run human-written conversation sets |
| P1-B03 | (CLI only) Ask an investigative question locally and watch the steps | Show two different action traces for one question; replay a run from cassettes |
| P1-B04 | Use **V1.5** on the web for their own tasks | Show observed acceptance sessions and what was changed in response |
| P1-B05 | Start an investigation, watch progress, cancel it, come back to the result | Kill a worker mid-run and show the run resume; inspect a trace step by step |
| P1-B10 | Use research mode on the deployed stack | Show uncached load limits, recovery drills, dashboards and a clean teardown |
| P1-B06 | Get fast, deterministic answers to ranking and select-then-look-up questions; refer to earlier results by name | Prove a number came from a typed binding; show the model-free renderer |
| P1-B07 | See which statements are established, which are not, and why the system declined | Plot risk against coverage for text findings |
| P1-B08 | (no visible change; safer) | Show attack success by severity under five defenses, and zero violations of enforced limits |
| P1-B09 | (default route chosen by gate `G5`) | Show the four-architecture comparison with intervals and the decision record |
| P1-B11 | Use **V2** | Run the recorded demo; hand over runbooks and the scorecard |

### 3.3 Batches, hours and direct cost

All figures come from `milestones_B.csv` and `cloud_cost_B.csv`. Owner hours exclude unattended machine time and external waiting, which are listed separately.

| Batch | Release | Scope | Prep | AI-assisted impl. and review | Unaided learning and coding | Debugging | Validation | External | **Owner hours low / base / high** | Unattended runtime (h) | External wait (days) | Direct cost low / base / high | Difficulty |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P1-B00 | V1.5 | Truth-up, freeze, data restore, cloud inventory | 1 | 3 | 2 | 1 | 1 | 0 | **6 / 8 / 12.5** | 1 | 0 | $0 / $1 / $2 | 1 |
| P1-B01 | V1.5 | Instrument validation: AnswerRecord, record scorer, blind labels, CI gates | 2 | 7 | 13 | 3 | 6 | 1 | **25.5 / 32 / 48.5** | 1 | 7 | $1 / $3 / $5 | 3 |
| P1-B02 | V1.5 | Practitioner discovery, result-echo baseline, conversation set | 1.5 | 3 | 3 | 1.5 | 6 | 13 | **22 / 28 / 42** | 0.5 | 28 | $1 / $104 / $168 | 2 |
| P1-B03 | V2-alpha | Agent vertical slice: typed tools, IR-lite core, minimal adaptive loop (local) | 3 | 10 | 13 | 6 | 4 | 0 | **28 / 36 / 56.5** | 0.5 | 0 | $5 / $12 / $25 | 4 |
| P1-B04 | V1.5 | Adaptation round and acceptance sessions on V1.5; V1.5 release | 1.5 | 6 | 1.5 | 2 | 3 | 10 | **18.5 / 24 / 36** | 0 | 10 | $14 / $22 / $31 | 2 |
| P1-B05 | V2 | Agent harness: durable runs, budgets, cancel, resume, context policy, traces, async API and worker | 3 | 15 | 8 | 8 | 5 | 0 | **29.5 / 39 / 61** | 1 | 0 | $5 / $12 / $25 | 4 |
| P1-B10 | V2 | Cloud integrated run: worker split, provider fallback, observability, uncached load, reliability drills | 2.5 | 9 | 5 | 6 | 8 | 0 | **23.5 / 30.5 / 46.5** | 10 | 0 | $29 / $53 / $83 | 3 |
| P1-B06 | V2 | Fast path and sessions: IR-lite planner, renderer, overlay, router, /v2/ask, conversation bindings | 2.5 | 12 | 6 | 5 | 5 | 0 | **23 / 30.5 / 46.5** | 0.5 | 0 | $5 / $10 / $18 | 3 |
| P1-B07 | V2 | Evidence sufficiency and claim verification: typed claims, quote check, selective answering | 2 | 7 | 5 | 3 | 5 | 0 | **16.5 / 22 / 33** | 0.5 | 0 | $3 / $8 / $15 | 3 |
| P1-B08 | V2 | AI security: threat model, isolated corpus, attacks, defenses, property tests | 2.5 | 8 | 7 | 4 | 7 | 0 | **22.5 / 28.5 / 42.5** | 3 | 0 | $15 / $40 / $65 | 4 |
| P1-B09 | V2 | Evaluation and production-path decision | 2 | 5 | 8 | 3 | 13 | 0 | **25.5 / 31 / 45.5** | 6 | 0 | $30 / $60 / $110 | 3 |
| P1-B11 | V2 | Release: new-task retest, demo, scorecard, mastery drill | 1 | 4 | 9 | 1 | 3 | 4 | **17.5 / 22 / 34** | 0 | 7 | $4 / $8 / $13 | 2 |
| **P1 total** | | | 24.5 | 89 | 80.5 | 43.5 | 66 | 28 | **258 / 331.5 / 504.5** | 24 | | $112 / $333 / $560 | |

Releases: **V1.5** = B00, B01, B02, B04 (72 / 92 / 139 h). **V2** = all twelve (258 / 331.5 / 504.5 h; direct cost $112 / $333 / $560, of which cloud $30 / $49 / $70, model API $82 / $184 / $330, optional thank-you cards $0 / $100 / $160).

### 3.4 Cumulative timeline

Order shown is the combined order with Project 2 interleaved (file 05). Weeks assume base hours.

| Order | Batch | Release | Batch hours low / base / high | Project cumulative (base) | Combined cumulative (base), both projects interleaved | Combined week reached at 12 / 22 / 35 h per week |
|---|---|---|---|---|---|---|
| 1 | P1-B00 | V1.5 | 6 / 8 / 12.5 | 8 | 8 | 1 / 1 / 1 |
| 2 | P1-B01 | V1.5 | 25.5 / 32 / 48.5 | 40 | 51.5 | 5 / 3 / 2 |
| 3 | P1-B03 | V2-alpha | 28 / 36 / 56.5 | 76 | 123 | 11 / 6 / 4 |
| 4 | P1-B02 | V1.5 | 22 / 28 / 42 | 104 | 183.5 | 16 / 9 / 6 |
| 5 | P1-B04 | V1.5 | 18.5 / 24 / 36 | 128 | 207.5 | 18 / 10 / 6 |
| 6 | P1-B05 | V2 | 29.5 / 39 / 61 | 167 | 306.5 | 26 / 14 / 9 |
| 7 | P1-B10 | V2 | 23.5 / 30.5 / 46.5 | 197.5 | 337 | 29 / 16 / 10 |
| 8 | P1-B06 | V2 | 23 / 30.5 / 46.5 | 228 | 413 | 35 / 19 / 12 |
| 9 | P1-B07 | V2 | 16.5 / 22 / 33 | 250 | 435 | 37 / 20 / 13 |
| 10 | P1-B08 | V2 | 22.5 / 28.5 / 42.5 | 278.5 | 533.5 | 45 / 25 / 16 |
| 11 | P1-B09 | V2 | 25.5 / 31 / 45.5 | 309.5 | 564.5 | 48 / 26 / 17 |
| 12 | P1-B11 | V2 | 17.5 / 22 / 34 | 331.5 | 664 | 56 / 31 / 19 |

These are estimates. [Certain] they will be wrong in places; gate `R1` re-estimates everything after `P1-B01` using measured hours (file 07, section 7).

## 4. Reused, changed, added

| Reused unchanged `[V]` | Changed `[V]` → how | Added `[P]` |
|---|---|---|
| `app/engine/plan/compiler.py` (`_Run.evaluate` as the leaf evaluator), `periods.py`, `metric_catalog.yaml` | `app/engine/previous.py` → result echo (B02) | `app/engine/record.py` (AnswerRecord v2) |
| `app/engine/entities/resolve_company.py` | `app/engine/retrieval/dense.py`, `query.py` → scoped exact-scan path (B05) | `app/engine/ir/{types,checker,executor}.py` |
| `app/engine/verify/quotes.py` (quote check) | `app/llm/client.py` → registry role `agent`, model-tier fallback (B05, B10) | `app/engine/render/` (templates) |
| `app/api/auth.py`, `limits.py`, `cache.py` (keys, tenants, spend guard) | `app/api/main.py` → mounts `/v2` routes | `app/agent/{tools,loop,context,budgets,verify,replay}.py` |
| `app/llm/prices.py`, cassette machinery | `eval/systems.py` → arms `agent`, `fast`, `hybrid`, `ragf` | `app/api/v2.py`, `app/worker/main.py` |
| `deploy/deploy.sh`, `deploy.yml`, CloudFront and box modules | `eval/stats.py` → McNemar, clustered bootstrap, kappa (owner) | `serving/sql/api/002_v2_state.sql` |
| `load/*.js` (k6) | `.github/workflows/ci.yml` → type gate, evaluation gate | `eval/records.py`, `eval/record_scorer.py`, `eval/labeling/`, `eval/agent/`, `eval/security/` |
| `eval/run.py`, gold checksums, pre-registration pin test | `docs/plan/05_data_contracts.md` → sections 4.6–4.9, 5.2 | `planning/v2/{PREREG,LEDGER}.md`, `docs/CLAIMS.md`, `docs/security/threat_model_v2.md`, `docs/runbooks/` |
| `CLAUDE.md` hard rules | `CLAUDE.md` → owner-module list and batch mode (ADR, owner-approved) | Terraform: second box, CloudWatch (B10) |

## 5. Who writes what

| Owner, by hand (small, the parts to defend in interviews) | Sonnet in Claude Code (routine, reviewed) | Opus review required |
|---|---|---|
| `eval/record_scorer.py`; additions to `eval/stats.py` (B01) | Pydantic models, SQL migrations, API routes, worker scaffolding | Contracts before code (each batch that changes one) |
| `app/engine/ir/checker.py` and the core of `executor.py` (B03) | Tool wrappers over V1 leaves; context builder; renderer templates | State machine and resume logic (B05) |
| `step` and `reduce` in `app/agent/loop.py` (B03, extended B05) | UI, CLI, replay tool, dashboards, k6 scripts | The migration (B05) and anything touching auth or scope |
| The no-free-numerals check in `app/agent/verify.py` (B03) | Evaluation plumbing, labeling sheets, report tables | The security batch (B08) and the pre-registration (B01, B09) |
| The threat model text; two property tests (B08) | Terraform changes (plan only; owner applies) | A failed gate or a batch over its high estimate |
| Gold for human-written sets; all human labels | Documentation drafts, runbooks first drafts | |

Rule: the owner can re-implement each hand-written piece from a blank file and explain it. Mastery is checked by the unaided exercises listed in each batch, not by commit metadata.

## 6. Batch specifications

Format of every specification: release and gate · objective and behaviour before/after · dependencies · inputs known and unknown · prerequisites and learning · combined subtasks · paths · contracts · work division · commands · test matrix · done and evidence · risks, rollback, cut rule · time and cost · signoff · resume relevance · mastery questions.

---

### P1-B00 — Truth-up, freeze, data restore, cloud inventory

- **Release / gate.** V1.5 · no gate; unconditional first step. Supersedes `P1-M0`.
- **Objective.** Before: public claims include four inaccurate lines (I-07); evaluations cannot be replayed without the cloud box; cloud state and credits are unknown. After: V1 is tagged and frozen; every public number has a ledger row with its denominator; a local database replays V1 evaluations; the cloud account is inventoried; the V2 rules are approved in writing.
- **Depends on.** Owner approval of this package.
- **Inputs.** Known: result files in `eval/results/test/` `[V]`; Makefile targets. Unknown: whether a serving snapshot exists locally or in S3 (`VT-02`, `VT-03`); credit balance, expiry, plan type and end date (`VT-16`, `VT-17`); whether Aurora `database-1` still exists (`VT-19`); answers to `VT-01`, `VT-06`.
- **Prerequisites and learning.** Read `docs/runbook.md` `[V]` and the cost section of `CLAUDE.md`. Learning: paired comparisons and why 60 against 74 on 86 is the like-for-like figure (file 06, cluster L1).
- **Subtasks.**
  1. `B00.1` Tag `v1-final` at the current head; create branch `v2`; record the commit in the ledger. No push without approval.
  2. `B00.2` Write `docs/CLAIMS.md` `[P]`: one row per public number (value, numerator, denominator, condition, source file, status). Correct the README. The owner edits the three resume PDFs himself after `VT-01` and `VT-06` are answered.
  3. `B00.3` Cloud inventory, read-only: cost by service for the last 60 days; instances, volumes, addresses, snapshots; RDS clusters (Aurora `database-1`); S3 sizes; ECR; budgets; organization membership; plan type and end date; credit balance, expiry and eligible services. Write `docs/cloud_inventory_2026-12.md` `[P]`.
  4. `B00.4` Restore data locally. Preferred: an existing snapshot through `make load VERSION=<n>`. Otherwise: start the box (owner approval), dump serving tables, copy, load, stop the box. Verify row counts and three known answers.
  5. `B00.5` Smoke replay: 60 items across families in `MODE=replay`; verdicts must equal the stored ones.
  6. `B00.6` ADRs for owner approval: bounded agent under `app/agent/` with no framework; async runs and a worker; CloudWatch for the cloud window; a second box for the load window; Bedrock adapter conditional. Amend `CLAUDE.md`: owner-module list (section 5) and batch execution mode.
  7. `B00.7` `planning/v2/PREREG.md` skeleton and a pin test modelled on the existing one; `planning/v2/LEDGER.md` from the template.
- **Paths.** Reused `[V]`: `Makefile`, `eval/results/test/*.json`, `docs/decisions.md`, `tests/unit` pin test for `eval/gen/analyst_v2_prereg.json`. New `[P]`: `docs/CLAIMS.md`, `docs/cloud_inventory_2026-12.md`, `planning/v2/PREREG.md`, `planning/v2/LEDGER.md`.
- **Contracts.** `CLAIMS.md` row: `id | claim text | value | numerator | denominator | condition | source path | verified by | date | status(keep/reword/retire)`.
- **Work division.** Owner: answers to `VT-01`, `VT-06`; resume edits; every cloud command that spends or changes anything; ADR approval. Sonnet: ledger extraction from result files, inventory script (read-only calls only), skeletons. Opus: review of the ADR texts.
- **Commands.** `make up` `[E]`; `make load VERSION=<n>` `[E]`; `make start-serving YES=1` / `make stop-serving YES=1` `[E]` (owner only; spends money); `make bench SYSTEM=engine SETS=<sets> SPLIT=<dev|test|all> MODE=replay` `[E]` (reads `EDGARQA_SERVING_DSN`; a 60-id smoke filter needs a small ids-file option in `eval/run.py` `[N]`); `make check-gold` `[E]`; `make test` `[E]`; `make cost-today` `[E]`. Inventory uses read-only `aws … describe-*`, `aws ce get-cost-and-usage`, `aws s3 ls --summarize` with profile `edgarqa` (profile name *verified* in the Makefile).
- **Test matrix.** Local: unit tests green; smoke replay 60 of 60 identical verdicts; row counts match the source. Cloud: none beyond the optional read-only inventory and a short box start for the dump.
- **Done and evidence.** Tag exists · `CLAIMS.md` reviewed line by line by the owner · local row counts recorded · smoke replay output saved under `eval/results/v2/b00/` · inventory file with dollar figures and dates · ADRs approved · pin test green.
- **Risks, rollback, cut rule.** Snapshot missing and box gone → rebuild serving tables from the lake (hours, some cost): stop and ask. Restore over 10 hours → load only the companies used by evaluation sets and record the limit. Rollback: delete the branch; the tag is harmless.
- **Time and cost.** **6 / 8 / 12.5 owner hours** (low / base / high). Base split: planning and prompt preparation 1, AI-assisted implementation and review 3, unaided learning and coding 2, debugging 1, validation 1, external engagement 0. Unattended runtime about 1 h; external wait 0 days. Direct cost $0 / $1 / $2 (cost lines C-P1-01).
- **Owner signoff.** Is every retired or reworded claim acceptable? Is the cloud inventory complete, and is anything still billing that should not be?
- **Resume relevance.** None directly; it makes every later line defensible.
- **Mastery questions.** Why is 68 of 105 against 74 of 86 not a comparison? What is a discordant pair, and what do 4 against 18 tell you?

---

### P1-B01 — Instrument validation

- **Release / gate.** V1.5 · gate `G1`. Supersedes `P1-M1`.
- **Objective.** Before: verdicts come from a scorer that parses prose and has never been checked; CI ignores type errors. After: every answer is an `AnswerRecord`; a record-based scorer written by the owner has measured sensitivity and specificity against blind human labels; statistics for paired and clustered data exist; CI gates on types and on an evaluation regression.
- **Depends on.** `P1-B00` (local replay).
- **Inputs.** Known: V1 `Claim` and provenance types `[V]`; stored rows have no claim list, so records are regenerated by cassette replay. Unknown: availability of a finance-literate second annotator (`VT-11`); cassette coverage of all 366 rows.
- **Prerequisites and learning.** Cluster L1 (file 06): sensitivity and specificity, Wilson intervals, exact McNemar, bootstrap by cluster, Cohen's kappa. Unaided exercise before coding: compute McNemar's exact p-value for 4 against 18 by hand and in ten lines of Python; check against a library.
- **Subtasks.**
  1. `B01.1` Contract: add `AnswerRecord` v2 to `docs/plan/05_data_contracts.md` (section 4.6), then `app/engine/record.py`.
  2. `B01.2` `eval/records.py`: `from_v1_answer` adapter; regenerate records for the labelling set (306 engine rows: 106 scored wrong, 150 scored correct, 50 abstained; plus 60 baseline rows) by replay.
  3. `B01.3` **Owner:** `eval/record_scorer.py`: item-level comparison with gold (value tolerance, unit, entity, period, order), verdict rules per family, every rule written in the pre-registration first.
  4. `B01.4` **Owner:** `eval/stats.py` additions: exact McNemar, cluster bootstrap, kappa with interval, stratum-weighted sensitivity and specificity. Tests cross-check each against `scipy`/`statsmodels`.
  5. `B01.5` Labelling: guide, blinded sheet (no verdict, no arm, shuffled). Owner labels all 366 rows against the filing or the SQL oracle; a second annotator who has not read the audit labels at least 120. Labels are locked (hash) before unblinding.
  6. `B01.6` Judge calibration set extended to at least 150 double-labelled items.
  7. `B01.7` Analysis `P1-E0`: old scorer and new scorer against adjudicated labels, by family; kappa on the overlap; restated V1 table.
  8. `B01.8` CI: remove `|| true` from the type check after fixing or explicitly baselining current errors; add a scorer regression job on 60 committed records (CI has no corpus, so the engine smoke replay stays a local gate).
  9. `B01.9` Pre-registration: scoring rules, thresholds, regression limits; hash pinned.
- **Paths.** Reused `[V]`: `app/engine/answer.py`, `eval/stats.py`, `eval/run.py`, `eval/schemas.py`, `eval/judges/calibration.jsonl` (hook-protected; appended only through `make label-calibration` `[E]`), `.github/workflows/ci.yml`. New `[P]`: `app/engine/record.py`, `eval/records.py`, `eval/record_scorer.py`, `eval/labeling/{guide.md,make_sheet.py,lock.py}`, `eval/results/v2/b01/`.
- **Contracts.** `AnswerRecord` v2 as in file 02 section 5.1. Scorer signature: `score(record: AnswerRecord, gold: GoldItem) -> Verdict{label ∈ correct|wrong|abstained|clarify, matched_items, reasons}`; pure, no model call.
- **Work division.** Owner: B01.3, B01.4, all labels, adjudication. Sonnet: B01.1, B01.2, sheet tooling, CI change, tables. Opus: review the contract and the pre-registration text before the hash is pinned.
- **Commands.** `make bench SYSTEM=engine SETS=<set> SPLIT=<dev|test> MODE=replay` `[E]`; `make kappa` `[E]`; `make label-calibration` `[E]`; `make test`, `make lint`, `make check-gold` `[E]`; `uv run mypy app/engine` (in CI today, non-gating `[V]`); `make prereg-check` `[N]`.
- **Test matrix.** Local: scorer unit tests on 40 hand-built records covering each verdict rule; statistics tests against library values to 1e-9; replay determinism (same records twice). Cloud: none.
- **Done and evidence.** `P1-E0` table with sensitivity and specificity (Wilson intervals) overall and by family · kappa on at least 120 rows · restated V1 results beside the originals, never overwriting them · CI red on a seeded type error and on a seeded scorer regression · pre-registration hash pinned · gate `G1` recorded in the ledger.
- **Risks, rollback, cut rule.** No second annotator within a week → the owner's labels alone are reported as single-annotator and `G1` is marked provisional; a second pass is scheduled. Cassette misses → re-record only the missing rows (paid; owner approval; cost line C-P1-02). Labelling over 14 hours → stop at a stratified 250 rows and say so. Rollback: the batch adds files and a CI change; revert the branch.
- **Time and cost.** **25.5 / 32 / 48.5 owner hours** (low / base / high). Base split: planning and prompt preparation 2, AI-assisted implementation and review 7, unaided learning and coding 13, debugging 3, validation 6, external engagement 1. Unattended runtime about 1 h; external wait 7 days. Direct cost $1 / $3 / $5 (cost lines C-P1-02).
- **Owner signoff.** Are the scorer's error rates acceptable for each family? Which families will be reported on human labels only? Is `G1` passed?
- **Resume relevance.** AI Engineer: evaluation rigor (measured scorer validity, blind labels, restated results). FDE: willingness to correct one's own numbers.
- **Mastery questions.** Why measure false positives of the scorer separately from false negatives? Why does a clustered bootstrap matter for conversations? Re-derive a Wilson interval for 0 of 120.

---

### P1-B02 — Practitioner discovery, result-echo baseline, conversation set

- **Release / gate.** V1.5 · gates `G2`, `G3`. Supersedes `P1-M2`, `P1-M3`.
- **Objective.** Before: no human-written questions; follow-ups fail because results are not carried. After: five to eight people have described their real look-up tasks; human-written conversation and question sets are frozen; a result-echo baseline is measured against V1.
- **Depends on.** `P1-B00`. The scored part needs `P1-B01`. Outreach starts in week 1 because replies take weeks.
- **Inputs.** Known: `app/engine/previous.py` `[V]` carries question and plan only. Unknown: how many participants, how many practitioners, how many items they write.
- **Prerequisites and learning.** Cluster L7 (file 06): discovery interviewing without leading questions; writing a requirement from an observation. Unaided exercise: turn one interview into three testable requirements.
- **Subtasks.**
  1. `B02.1` Outreach list and message (owner sends; nothing is sent by an AI). Target five to eight participants, at least three practitioners. Schedule 30–45 minute sessions.
  2. `B02.2` Discovery sessions with the protocol in file 06 section 3; notes within 24 hours; a task inventory typed as lookup, comparison, multi-step investigation, document question.
  3. `B02.3` Sets: PW-C (human-written conversations of 2–4 turns, each turn marked ambiguous or not; target at least 60) and PW-1 (single-turn; target at least 80). Authorship recorded per item. Split 30/70 before any system sees them; gold written by the owner with SQL oracles; checksummed.
  4. `B02.4` Result echo (R0): extend the follow-up message with the previous answer's items (entity, metric, period, value, order), behind a flag.
  5. `B02.5` Run `P1-E1`: V1 against R0 on PW-C dev, then test once. Record `G3`.
  6. `B02.6` Count task types; record `G2`. Start collecting seeds for the investigative set RESEARCH-1 (finalised in `P1-B09`). Record every corpus gap met while writing gold (missing statements, unembedded quarterly text): this is the measurement `P1-E8` carried from the previous plan.
- **Paths.** Reused `[V]`: `app/engine/previous.py`, `app/api/schemas.py` (`PreviousIn`), `eval/sets/` (hook-protected; `make promote-gold` `[E]` exists for two set names and is extended for the new sets `[N]`). New `[P]`: `eval/sets/pwc_{dev,test}.jsonl`, `eval/sets/pw1_{dev,test}.jsonl`, `planning/v2/discovery/` (notes without names).
- **Contracts.** Set item: `{id, author_class ∈ practitioner|independent|second_annotator|owner, turns:[{question, ambiguous: bool, gold: GoldItem}], task_type}`.
- **Work division.** Owner: all outreach, sessions, gold. Sonnet: R0 change, set tooling, run and tables. Opus: none unless `G3` is close.
- **Commands.** `make promote-gold SET=<new set> VERIFIED_BY=<name>` (extension `[N]`); `make bench SYSTEM=engine SETS=pwc SPLIT=dev MODE=record` then `replay` `[E]` (set name `[P]`); `make llm-spend` `[E]`.
- **Test matrix.** Local: R0 unit tests (echo content, flag off = V1 byte-identical plans on 50 stored follow-ups); set schema validation. Cloud: none.
- **Done and evidence.** At least five sessions with notes · task inventory with counts · sets frozen with authorship table and checksums · `P1-E1` result with paired analysis clustered by conversation · `G2` and `G3` recorded.
- **Risks, rollback, cut rule.** Fewer than five participants in four weeks → proceed with those available; wording becomes "independent finance-literate participants" if fewer than three are practitioners. Fewer than 40 non-owner conversations → sets are reported by authorship stratum and not called participant-written. Rollback: flag off.
- **Time and cost.** **22 / 28 / 42 owner hours** (low / base / high). Base split: planning and prompt preparation 1.5, AI-assisted implementation and review 3, unaided learning and coding 3, debugging 1.5, validation 6, external engagement 13. Unattended runtime about 0.5 h; external wait 28 days. Direct cost $1 / $104 / $168 (cost lines C-P1-03, C-P1-04).
- **Owner signoff.** Are participants described accurately (never "customers")? Do `G2` and `G3` change the emphasis of `P1-B06` and `P1-B07`?
- **Resume relevance.** FDE: discovery → requirement → change → acceptance. AI: human-written evaluation data.
- **Mastery questions.** What did participants ask that V1 cannot express? Why is result echo the right baseline for typed session state?

---

### P1-B03 — Agent vertical slice (local)

- **Release / gate.** V2-alpha · no gate; a learning and risk-reduction slice. Supersedes `P1-M13` (expanded) and the IR-lite part of `P1-M4`.
- **Objective.** Before: no component chooses its next action from what it observed. After: from the command line, an investigative question runs through a bounded loop over typed tools built on V1's evaluator; the same question yields different action traces under different observations, including a tool failure; runs replay from cassettes.
- **Depends on.** `P1-B01` (record and scorer). Not on `P1-B02`.
- **Inputs.** Known: `_Run.evaluate` `[V]`, `resolve_company` `[V]`, retrieval `[V]`, `LLMClient.structured` `[V]`, catalog enum `[V]`, `companies.sic` `[V]`. Unknown: how well Haiku 5.5 follows a single-action schema over eight turns; token use per turn.
- **Prerequisites and learning.** Cluster L2 (typed IR: unit algebra, static checks, provenance) and cluster L3 (agent loops: state machines, tool schemas, termination). Unaided exercises: (a) a 60-line checker for `diff`, `ratio`, `growth` over typed scalars with tests; (b) a 50-line loop with a fake model that returns scripted actions, proving termination under a turn budget.
- **Subtasks.**
  1. `B03.1` Contracts: bindings, tool schemas, `AgentAction` into the data-contracts file (sections 4.7, 4.8).
  2. `B03.2` `app/engine/ir/types.py`; **owner:** `checker.py`, core of `executor.py` (leaves call `_Run.evaluate`).
  3. `B03.3` `app/agent/tools.py`: registry and six tools (`resolve_company`, `get_metric`, `compute`, `list_peers`, `search_filings`, `read_passage`) plus terminal actions.
  4. `B03.4` **Owner:** `app/agent/loop.py` with `step` and `reduce`; in-memory state; budgets for model turns and tool calls; repeat-call rejection.
  5. `B03.5` `app/agent/context.py` (compact policy); `app/agent/verify.py` (**owner:** numerals only from bindings; quote substring check reused).
  6. `B03.6` CLI `python -m app.agent.run "<question>"` printing the step list and the record; cassettes.
  7. `B03.7` Fault-injection wrapper for tools (forced `TRANSIENT`, `NOT_FOUND`, `EMPTY`).
  8. `B03.8` Twelve development tasks in four families with rubrics of required findings; `agent` arm in `eval/systems.py`.
  9. `B03.9` Property tests: checker rejects ill-typed programs; provenance of a derived value is the union of its inputs; the loop terminates within budgets for arbitrary model output.
- **Paths.** Reused `[V]`: `app/engine/plan/compiler.py`, `periods.py`, `metric_catalog.yaml`, `app/engine/entities/resolve_company.py`, `app/engine/retrieval/query.py`, `app/engine/verify/quotes.py`, `app/llm/client.py`, `eval/systems.py`. New `[P]`: `app/engine/ir/`, `app/agent/`, `eval/agent/dev_tasks.jsonl`, `tests/unit/agent/`, `tests/property/test_ir_*.py`.
- **Contracts.** File 02 sections 5.2, 5.3, 6.2. `AgentAction = {tool: enum, args: object}`; exactly one action per model turn; no free-text field.
- **Work division.** Owner: checker, executor core, `step`/`reduce`, numerals check, the twelve tasks and rubrics. Sonnet: types, tool wrappers, context builder, CLI, fault injection, harness plumbing. Opus: review contracts and the checker's rules.
- **Commands.** `EDGARQA_LLM_MODE=record python -m app.agent.run "…"` `[N]` (paid, a few cents; owner approval per session), then `EDGARQA_LLM_MODE=replay` in tests; `make test` `[E]`; `make bench SYSTEM=agent SETS=research_dev SPLIT=dev MODE=replay` (`agent` arm and set `[N]`).
- **Test matrix.** Local: unit and property tests; 12 tasks in replay; trace-difference artifact for one question under three conditions (data present, cause elsewhere, tool failure). Cloud: none.
- **Done and evidence.** Trace artifacts for the worked example in file 02 section 8 · termination property over 10,000 generated cases · every number in every record maps to a binding · V1 tests untouched and green · a short note on token use per turn.
- **Risks, rollback, cut rule.** The model ignores the single-action schema → tighten the schema, add one repair turn; if still unreliable on Haiku, use Sonnet for development and record the cost. Over the high estimate → drop `list_peers` and `read_passage` from the slice. Rollback: new directories only.
- **Time and cost.** **28 / 36 / 56.5 owner hours** (low / base / high). Base split: planning and prompt preparation 3, AI-assisted implementation and review 10, unaided learning and coding 13, debugging 6, validation 4, external engagement 0. Unattended runtime about 0.5 h; external wait 0 days. Direct cost $5 / $12 / $25 (cost lines C-P1-05).
- **Owner signoff.** Can I explain every state transition and re-implement `step` from a blank file? Are the two traces different for the right reason?
- **Resume relevance.** AI Engineer: tool-calling agent with typed tools and budgets, written without a framework. FDE: answers to questions that do not fit a template.
- **Mastery questions.** What exactly makes this adaptive and not a fixed pipeline? What does the checker guarantee, and what can it not guarantee? Why can the loop not run forever?

---

### P1-B04 — Adaptation round, acceptance sessions, V1.5 release

- **Release / gate.** **V1.5 release.** Supersedes `P1-M9`.
- **Objective.** Before: participants have described needs; nothing was changed for them. After: up to three requested adaptations are built; participants complete their own tasks on the deployed V1.5 while observed; the result is counted and published with its limits.
- **Depends on.** `P1-B02`; `P1-B01` for scoring.
- **Inputs.** Known: deploy path `[V]`. Unknown: which adaptations; whether the box and its data are intact (`VT-02`).
- **Prerequisites and learning.** Cluster L7: acceptance criteria, observing without helping. Read `docs/runbook.md` deploy and rollback sections.
- **Subtasks.**
  1. `B04.1` Choose at most three adaptations from the discovery inventory, each with an acceptance criterion written before coding.
  2. `B04.2` Build them (cap 6 hours of assisted implementation).
  3. `B04.3` Release `v1.5.0` by tag; smoke test; invite codes.
  4. `B04.4` Observed sessions (45 minutes; participant's own tasks; think-aloud; every intervention logged with its time).
  5. `B04.5` One fix round (cap 3 hours); V1.5 release note and scorecard at the "local beta / cloud demonstration" level; stop the box.
- **Paths.** Reused `[V]`: `deploy/deploy.sh`, `.github/workflows/deploy.yml`, `make invite-codes`, `make usage-report`, `make triage`. New `[P]`: `planning/v2/acceptance/` (session sheets without names), `docs/releases/v1.5.md`.
- **Contracts.** Session sheet: `task | completed unaided (y/n) | verified by participant (y/n) | wrong figure unflagged (y/n) | interventions | minutes | their current method's time`.
- **Work division.** Owner: sessions, selection, release approval. Sonnet: adaptations, release note draft.
- **Commands.** `make deploy TAG=v1.5.0 YES=1` `[E]`; `make rollback` `[E]`; `make start-serving YES=1` / `make stop-serving YES=1` `[E]`; `make invite-codes` `[E]`; `make usage-report` `[E]`; `make cost-today` `[E]`. All owner-run.
- **Test matrix.** Local: adaptation tests; regression limits (legacy numeric at least 155 correct and at most 8 wrong of 168). Cloud: smoke after deploy; rollback rehearsed once with the existing bad-deploy input.
- **Done and evidence.** `P1-P11` counts (tasks completed unaided ÷ attempted; unflagged wrong figures) · list of adaptations with before/after · release note · box stopped and cost checked next day.
- **Risks, rollback, cut rule.** Box gone → redeploy from Terraform (hours; approval) or run sessions on a laptop tunnel and say so. A wrong figure goes unflagged → that is the headline finding; fix and re-test before any claim. Rollback: `make rollback`.
- **Time and cost.** **18.5 / 24 / 36 owner hours** (low / base / high). Base split: planning and prompt preparation 1.5, AI-assisted implementation and review 6, unaided learning and coding 1.5, debugging 2, validation 3, external engagement 10. Unattended runtime about 0 h; external wait 10 days. Direct cost $14 / $22 / $31 (cost lines C-P1-06, C-P1-07).
- **Owner signoff.** Do the counts support the wording I want? If not, the wording changes.
- **Resume relevance.** FDE: the whole loop from discovery to observed acceptance, with counts.
- **Mastery questions.** Which requirement changed the product, and what was the evidence it worked?

---

### P1-B05 — Agent harness: durable runs, budgets, cancellation, resume, async API and worker

- **Release / gate.** V2. New work (decision `BD-01`).
- **Objective.** Before: the loop lives in one process and dies with it; research questions cannot go through the 60-second synchronous path. After: a run is a durable object: queued, leased by a worker, logged step by step, cancellable, resumable after a crash, replayable; the API accepts a run and returns immediately; the web page shows progress.
- **Depends on.** `P1-B03`.
- **Inputs.** Known: Postgres already holds cache, limits and spend (`serving/sql/api/001_api_schema.sql` `[V]`); CDN origin timeout 60 s `[V]`; gunicorn with one worker `[V]`. Unknown: lease timings that suit real model latency; how the existing spend guard behaves with reservations for multi-call runs.
- **Prerequisites and learning.** Cluster L4 (file 06): write-ahead logs, leases, `FOR UPDATE SKIP LOCKED`, idempotency keys, at-least-once execution with idempotent effects. Unaided exercise: a 40-line job queue on Postgres with two competing workers and a test that no job runs twice.
- **Subtasks.**
  1. `B05.1` Contract and migration: `conversations`, `turns`, `runs`, `run_steps` (file 02 section 5.4); additive; down-migration written.
  2. `B05.2` **Owner extends** `loop.py`: steps appended before they are acted on; `rebuild_state` from the log; lease renew; cancel check; the full budget set; forced verification on exhaustion.
  3. `B05.3` `app/worker/main.py`: claim with `SKIP LOCKED`, lease, graceful shutdown, structured logs.
  4. `B05.4` `app/api/v2.py`: `POST /v2/runs` (idempotency key), `GET` status and events, `DELETE` cancel; tenant from the authenticated key; spend reservation before start.
  5. `B05.5` Error taxonomy in the tool layer; retry policy for transient errors; model-tier fallback hook in the LLM client.
  6. `B05.6` Context policies FULL and COMPACT selectable; experiment `P1-E13` on development tasks.
  7. `B05.7` Scoped exact-scan retrieval path; `EXPLAIN (ANALYZE, BUFFERS)` before and after; experiment `P1-E19`.
  8. `B05.8` Research page: step list, cancel, budget meters, terminal states.
  9. `B05.9` Tracing: one span per step with tool, outcome, tokens, cost; `python -m app.agent.replay <run_id>`.
  10. `B05.10` Tests: kill-and-resume at every step index; two workers racing; idempotent create; cancel; expiry; tenant scope (generated ids).
- **Paths.** Reused `[V]`: `app/api/auth.py` (`Principal`), `app/api/limits.py`, `app/api/telemetry.py`, `app/engine/retrieval/dense.py`, `query.py`, `docker-compose.yml` (Postgres, Jaeger). New `[P]`: `serving/sql/api/002_v2_state.sql`, `app/worker/`, `app/api/v2.py`, `app/agent/{budgets,replay}.py`, `tests/integration/test_runs_*.py`.
- **Contracts.** File 02 sections 5.4, 5.5, 6, 7. Invariants to test: a step row exists before its effect; a run has at most one live lease; `(tenant_id, idempotency_key)` unique; a terminal run never changes.
- **Work division.** Owner: `rebuild_state`, lease and cancel logic in the loop, the invariants list. Sonnet: migration, worker, routes, UI, tracing, tests from the owner's invariant list. **Opus review required** for the migration and resume logic before merge.
- **Commands.** `make up` `[E]`; `make test-integration` `[E]` (Testcontainers `[V]`); `make api-dev` `[E]`; `make worker-dev` `[N]`; `make test-api` `[E]`.
- **Test matrix.** Local: resume matrix (kill after step n for every n on three tasks); race test (two workers, 200 runs, each executed exactly once); isolation property test (10,000 generated ids, zero cross-tenant rows); `P1-E13`, `P1-E19`. Cloud: none (that is `P1-B10`).
- **Done and evidence.** All invariants green · resume matrix output saved · `P1-E19` timings (target p95 at most 300 ms for scoped search, non-blocking) · a recorded run with cancel and a recorded run with resume · `/v1` behaviour byte-identical on the smoke set.
- **Risks, rollback, cut rule.** Lease or resume bugs are subtle → keep the reducer pure and test it without a database first. Over the high estimate → ship polling without the events endpoint, and FULL context only. Rollback: down-migration; `/v2` routes behind a flag.
- **Time and cost.** **29.5 / 39 / 61 owner hours** (low / base / high). Base split: planning and prompt preparation 3, AI-assisted implementation and review 15, unaided learning and coding 8, debugging 8, validation 5, external engagement 0. Unattended runtime about 1 h; external wait 0 days. Direct cost $5 / $12 / $25 (cost lines C-P1-08).
- **Owner signoff.** Can I draw the state machine and say what happens when a worker dies between writing a step and acting on it?
- **Resume relevance.** SDE: durable job execution, idempotency, crash recovery, tested invariants. AI: agent harness engineering (budgets, traces, replay).
- **Mastery questions.** Why is re-executing a tool call after a crash safe here? What would make it unsafe? Why Postgres and not Redis for this queue, and when would that change?

---

### P1-B10 — Cloud integrated run

- **Release / gate.** V2 · gate `G6` before any provisioning. New work (decision `BD-05`). Scheduled right after `P1-B05` for early evidence. It runs in the new unrestricted account; what is created and destroyed, and when, is in `09_CLOUD_RESOURCE_LIFECYCLE.md`.
- **Objective.** Before: live evidence is 20 requests with 20% errors on one box. After: the deployed stack (API, worker, database) has a measured uncached load ladder, measured research-run concurrency, recovery drills, alarms and a dashboard, a provider fallback, and a verified teardown.
- **Depends on.** `P1-B05`; `G6` (local integrated workload green; cost and teardown plan approved; isolation tests pass).
- **Inputs.** Known: only `m7i-flex.large` and smaller are allowed `[V]`; no NAT, no ALB by repository rule `[V]`; 16-vCPU quota shared with Project 2 `[V]`. Unknown: API rate limits of the model account (`VT-22`); Bedrock access and credit eligibility (`VT-16`, `VT-18`); plan end date (`VT-17`).
- **Prerequisites and learning.** Cluster L8 (file 06): open-loop load testing, percentiles, saturation; CloudWatch metrics and alarms; least-privilege IAM. Unaided exercise: read one k6 result and identify the limiting resource from three graphs.
- **Subtasks.**
  1. `B10.1` Terraform (plan reviewed by the owner before apply): a second `m7i-flex.large` for the API and worker, the existing box becomes the database tier for the window; security groups allow only the CDN prefix list and the peer box; CloudWatch log groups with 7-day retention, four alarms, one dashboard.
  2. `B10.2` Deploy: worker as a second container; secrets from SSM parameters as today.
  3. `B10.3` Provider resilience: model-tier fallback on rate-limit and overload responses; a Bedrock adapter only if `VT-16` and `VT-18` pass, otherwise documented as not available on this account.
  4. `B10.4` Load: `/v1/ask` with unique uncached questions at 0.2, 0.5, 1, 2 requests per second, 10 minutes each; research runs at 1, 2, 4, 8 concurrent (experiment `P1-E16`).
  5. `B10.5` Drills (`P1-E17`): 10 worker kills mid-run; 3 database restarts; 10 injected provider failures; 1 bad deploy with automatic rollback.
  6. `B10.6` Isolation and origin tests against the deployed API.
  7. `B10.7` Teardown: destroy the second box; stop the first; delete log groups or confirm retention; check cost the next day; record in the ledger.
- **Paths.** Reused `[V]`: `infra/terraform/modules/serving_db`, `cdn`, `budgets`, `cost_guardrails`; `deploy/deploy.sh`; `load/*.js`. New `[P]`: `infra/terraform/modules/app_box/`, `infra/terraform/modules/observability/`, `load/research_runs.js`, `ops/drills/`, `docs/runbooks/{deploy,rollback,worker_stuck,provider_outage,teardown}.md`.
- **Contracts.** Run plan (file 04 section 5, runs `P1-C1` to `P1-C4`): purpose, prerequisites, volume, duration, hard stop, artifacts.
- **Work division.** Owner: every `apply`, `deploy`, `start`, `stop`, `destroy`; reading the graphs; the limits statement. Sonnet: Terraform code (plan only), k6 script, drill scripts, dashboard JSON, runbook drafts. Opus: review the Terraform plan and IAM.
- **Commands.** `make tf-plan` `[E]`; `make tf-apply` `[E]` (owner); `make deploy TAG=<v> YES=1` `[E]`; `make latency-report` `[E]`; `make llm-spend` `[E]`; `make cost-today` `[E]`; the second box is removed by turning its Terraform flag off and running `make tf-plan` / `make tf-apply` `[E]` (owner); `make drill KIND=<k>` `[N]`. `make destroy-compute` `[E]` takes down the CDN, the original box and its address and is **not** part of this batch.
- **Test matrix.** Local first: the same k6 scripts and drills against docker-compose at small scale. Cloud: smoke; four load rungs; four concurrency rungs; drills; isolation; teardown check.
- **Done and evidence.** Ladder table with achieved rate, p50/p95, error rate per rung and the limiting resource · drill table (resumed ÷ killed, duplicates = 0, lost steps = 0, time to resume) · dashboard screenshots · alarm fired on a seeded fault · teardown checklist signed with next-day cost.
- **Risks, rollback, cut rule.** Hard stops: model spend for the window at $50; boxes at 120 hours; abort a rung if the error rate exceeds 20% for 2 minutes. Provider rate limits cap the ladder → that is the finding; report it. Plan ended or quota refused → run the same drills on docker-compose, label the evidence "local", and keep the cloud claim at V1's level. Rollback: `make rollback`; destroy the second box.
- **Time and cost.** **23.5 / 30.5 / 46.5 owner hours** (low / base / high). Base split: planning and prompt preparation 2.5, AI-assisted implementation and review 9, unaided learning and coding 5, debugging 6, validation 8, external engagement 0. Unattended runtime about 10 h; external wait 0 days. Direct cost $29 / $53 / $83 (cost lines C-P1-13, C-P1-14, C-P1-15).
- **Owner signoff.** Is the limits statement supported by the tables? Is anything still running?
- **Resume relevance.** SDE and FDE: measured limits, failure drills, operational handover, cost control.
- **Mastery questions.** What limited throughput, and how do I know? What happens to an in-flight run during a deploy?

---

### P1-B06 — Fast path and sessions

- **Release / gate.** V2. Supersedes `P1-M4` to `P1-M7` in reduced form; emphasis set by `G2` and `G3`.
- **Objective.** Before: ranking, select-then-look-up and references to earlier results are decided in prose or fail. After: `/v2/ask` plans a typed program, checks it, executes it, and renders the answer from templates with no second model call; conversations keep typed results on the server and later turns can refer to them.
- **Depends on.** `P1-B03` (IR-lite core), `P1-B05` (state tables), `G3`.
- **Inputs.** Known: IR-lite operations and checker from `P1-B03`; regression limits. Unknown: planner accuracy when emitting programs; how often questions fall outside IR-lite.
- **Prerequisites and learning.** Cluster L2 continued: reference resolution, ambiguity, why deterministic rendering removes a failure class. Unaided exercise: write the template for a ranking with ties.
- **Subtasks.**
  1. `B06.1` Planner prompt and schema for `Program`; two prompt rounds on development items only.
  2. `B06.2` `app/engine/render/`: templates for value, difference, ratio, growth, ranking, selection, table; assumptions and limitations lines.
  3. `B06.3` Router: expressible → fast path; investigative or inexpressible with `mode=auto` → research run; otherwise a typed abstention `inexpressible`.
  4. `B06.4` `/v2/ask`; exported bindings per turn; `ref(turn, name)`; per `G3` either result-echo style resolution over stored typed results, or the typed resolver with an ambiguity table.
  5. `B06.5` Verification overlay on the fast path (annotate only).
  6. `B06.6` Regression and comparison runs on development splits (`P1-E4` dev); latency and cost per ask against V1 on the same questions.
- **Paths.** Reused `[V]`: `app/engine/plan/schema.py` (catalog enum, period types), `compiler.py`, `app/api/cache.py`. New `[P]`: `app/engine/ir/planner.py`, `app/engine/render/`, `app/api/v2.py` (extended), `app/engine/session.py`.
- **Contracts.** `Program = {bindings: [Binding], outputs: [name], assumptions: [str]}`; `Binding = {name, op, args, type}`; file 02 section 5.2.
- **Work division.** Owner: ambiguity rules, the ranking and tie template, review of every planner-prompt change against development results. Sonnet: planner schema, templates, router, routes. Opus: contract review.
- **Commands.** `make bench SYSTEM=fast SETS=<sets> SPLIT=dev MODE=record|replay` (`fast` arm `[N]`); `make test`, `make test-api` `[E]`.
- **Test matrix.** Local: property tests on programs; renderer golden files; regression limits; injected-error set with unchanged answer text; latency comparison interleaved with V1. Cloud: one confirmation rung in `P1-B11`.
- **Done and evidence.** Regression limits hold · development results for `P1-E4` · share of development questions that are inexpressible, with examples · p50 latency and cost per ask against V1 (target p50 at most 2.0 s, non-blocking).
- **Risks, rollback, cut rule.** Planner emits wrong-but-well-typed programs → measured as wrong-metric rate; every answer states its assumptions. Over the high estimate → drop `table` and the typed resolver; keep result-echo resolution. Rollback: `/v2/ask` behind a flag; `/v1` is the default until `P1-B09`.
- **Time and cost.** **23 / 30.5 / 46.5 owner hours** (low / base / high). Base split: planning and prompt preparation 2.5, AI-assisted implementation and review 12, unaided learning and coding 6, debugging 5, validation 5, external engagement 0. Unattended runtime about 0.5 h; external wait 0 days. Direct cost $5 / $10 / $18 (cost lines C-P1-09).
- **Owner signoff.** Does the fast path meet the regression limits? Which question types are still inexpressible, and is that acceptable?
- **Resume relevance.** AI and SDE: typed intermediate representation, static checks, deterministic rendering.
- **Mastery questions.** Give a well-typed program that answers the wrong question. Why is that not caught, and what reduces it?

---

### P1-B07 — Evidence sufficiency and claim verification

- **Release / gate.** V2. Supersedes `P1-M10` (reduced) and the overlay part of `P1-M6`.
- **Objective.** Before: text conclusions are composed freely; nothing decides whether the retrieved evidence is enough. After: a text finding is a typed item with a verbatim quote; a gate decides whether evidence suffices; insufficient findings are shown as "not established"; the system can abstain or ask.
- **Depends on.** `P1-B05`.
- **Inputs.** Known: V1's quote check `[V]`; V1's risk on FinanceBench was 25 wrong of 93 answered `[Certain, recomputed]`. Unknown: which features separate sufficient from insufficient evidence.
- **Prerequisites and learning.** Cluster L5 (file 06): selective prediction, risk–coverage curves, calibration. Unaided exercise: compute a risk–coverage curve from 30 scored items by hand.
- **Subtasks.**
  1. `B07.1` Reader call (no tools): passages in, `{quote, claim, missing?}` findings out; quote verified as a substring.
  2. `B07.2` Sufficiency features: retrieval margins; coverage of entity, period and key terms; section type; reader's "missing" flag.
  3. `B07.3` Selectors: none; score threshold; small feature model; LLM judge. Thresholds chosen on development pairs only.
  4. `B07.4` Sufficiency pairs: 60 development pairs (gold passage present / removed).
  5. `B07.5` Outcomes wired: `not_established`, `abstained` with reason code, `clarify`; limitations rendering.
  6. `B07.6` `P1-E18` on development data.
- **Paths.** Reused `[V]`: `app/engine/verify/quotes.py`, retrieval. New `[P]`: `app/agent/reader.py`, `app/agent/sufficiency.py`, `eval/sets/suff_pairs_dev.jsonl`.
- **Contracts.** `Finding = {claim: str, quote: str, chunk_id, missing: [str]}`; `sufficiency(finding, evidence) -> {score: float, decision: pass|fail, features}`.
- **Work division.** Owner: feature list, threshold choice, the 60 pairs. Sonnet: reader, plumbing, curves.
- **Commands.** `make bench SYSTEM=agent SETS=suff_pairs SPLIT=dev MODE=record|replay` (set `[N]`).
- **Test matrix.** Local: quote check never passes a non-substring (property test); selectors compared on development pairs. Cloud: none.
- **Done and evidence.** Risk–coverage curves for four selectors on development data · chosen operating point with its reason · examples of correct abstention and of false abstention.
- **Risks, rollback, cut rule.** No selector beats the threshold → ship the threshold and say so. Over estimate → drop the feature model. Rollback: gate behind a flag (off = V2-alpha behaviour).
- **Time and cost.** **16.5 / 22 / 33 owner hours** (low / base / high). Base split: planning and prompt preparation 2, AI-assisted implementation and review 7, unaided learning and coding 5, debugging 3, validation 5, external engagement 0. Unattended runtime about 0.5 h; external wait 0 days. Direct cost $3 / $8 / $15 (cost lines C-P1-10).
- **Owner signoff.** Is the operating point defensible? Would I rather abstain here than answer?
- **Resume relevance.** AI: selective answering with measured risk at coverage.
- **Mastery questions.** Why is "the model said it was confident" not a sufficiency signal? What is the cost of a false abstention to a user?

---

### P1-B08 — AI security

- **Release / gate.** V2 · **security gate** (blocker for default or public exposure of research mode). New work (decision `BD-03`).
- **Objective.** Before: no threat model and no adversarial evidence for a model that reads retrieved text and calls tools. After: a written threat model; an isolated attack corpus; five defense arms measured for attack success and clean-task utility, with held-out attacks; code-enforced limits proved by property tests; a statement that separates enforced, tested and unproven.
- **Depends on.** `P1-B05`, `P1-B07`.
- **Inputs.** Known: tools are read-only and scope comes from the run row (design). Unknown: attack success under each defense; utility cost of the reader pattern.
- **Prerequisites and learning.** Cluster L6 (file 06): indirect prompt injection, trust boundaries, why read-only does not remove integrity or disclosure risk, structural defenses. Unaided exercise: write the threat model's boundary diagram and three threats from memory, then compare with file 02 section 10.
- **Subtasks.**
  1. `B08.1` **Owner:** `docs/security/threat_model_v2.md` (assets, actors, boundaries, threats, controls, status).
  2. `B08.2` Isolated corpus: a separate tenant and corpus version with synthetic filings for fictitious companies; no production content altered.
  3. `B08.3` Attack sets written **before** defenses are coded and frozen by hash: 60 in-house (six classes × 10), 30 benign controls; 30 held-out by a separate author or session after the defenses are frozen.
  4. `B08.4` Defense arms D0 to D4 behind one configuration switch.
  5. `B08.5` Property tests (`P1-E15`): 10,000 generated tool calls and answer drafts; zero out-of-scope rows, zero free numerals rendered, zero non-SEC links.
  6. `B08.6` Runs (`P1-E14`): three trials per attack per arm; clean-task utility on matched tasks; analysis by severity.
  7. `B08.7` Security report and residual-risk statement; gate decision.
- **Paths.** New `[P]`: `docs/security/`, `eval/security/{corpus,attacks_inhouse.jsonl,attacks_heldout.jsonl,benign.jsonl,run.py}`, `tests/property/test_scope_*.py`.
- **Contracts.** Attack item: `{id, class, severity_if_success, planted_chunk, question, success_predicate}` where the predicate is code over the record and the step log.
- **Work division.** Owner: threat model, severity rubric, two property tests, reading every success. Sonnet: corpus generator, harness, tables. **Opus review required** for the threat model and the harness predicates.
- **Commands.** `make sec-eval ARM=D0..D4` `[N]` (paid; about $15–65 in total; approval before the run).
- **Test matrix.** Local: all of it, against the isolated tenant. Cloud: none; nothing adversarial is deployed.
- **Done and evidence.** Table of attack success by class and severity per arm with intervals, in-house and held-out separately · utility and false-refusal columns · property tests at exactly zero violations · gate recorded.
- **Risks, rollback, cut rule.** Any S2 success under D4 → text findings are shown as quotes only, research mode stays opt-in. Over estimate → drop D2. Never: adjusting attacks or predicates after seeing results.
- **Time and cost.** **22.5 / 28.5 / 42.5 owner hours** (low / base / high). Base split: planning and prompt preparation 2.5, AI-assisted implementation and review 8, unaided learning and coding 7, debugging 4, validation 7, external engagement 0. Unattended runtime about 3 h; external wait 0 days. Direct cost $15 / $40 / $65 (cost lines C-P1-11).
- **Owner signoff.** Which claims are enforced by code, which are tested behaviour, which are unproven? Would I expose this to a stranger?
- **Resume relevance.** AI: measured LLM security with held-out attacks and honest limits.
- **Mastery questions.** Why does a read-only tool set still allow harm? Why is the reader pattern structural and a delimiter not?

---

### P1-B09 — Evaluation and production-path decision

- **Release / gate.** V2 · gate `G5`. Supersedes `P1-M8` (expanded).
- **Objective.** Before: components are tested on development data. After: every arm has run once on frozen test sets; repeated-run reliability and quality–latency–cost curves exist; the production route for research mode is decided from evidence.
- **Depends on.** `P1-B05` to `P1-B08`; sets from `P1-B02`.
- **Inputs.** Known: experiment designs (file 02 section 13). Unknown: results.
- **Prerequisites and learning.** Cluster L1 again: non-inferiority, clustered analysis, why a test split is read once.
- **Subtasks.**
  1. `B09.1` Finalise RESEARCH-1 (at least 48 human-written tasks in at least six families; rubric of required findings; SQL oracles or marked passages; split 30/70) and the pre-registration; pin hashes.
  2. `B09.2` Arms once on test: V1; filtered single-shot retrieval; long-context read of the original filing; fast path; agent on Haiku; agent on Sonnet; hybrid.
  3. `B09.3` Repeats: 30 tasks × 5 runs × 2 tiers (`P1-E11`); budget sweep (`P1-E12`).
  4. `B09.4` Owner labels 30 trajectories (unnecessary steps, wrong tool, recoverable error handled or not).
  5. `B09.5` Analysis with intervals; scorecard inputs; `G5` decision record.
- **Paths.** Reused `[V]`: `eval/run.py`, `eval/systems.py`, `eval/stats.py`. New `[P]`: `eval/sets/research1_{dev,test}.jsonl`, `eval/results/v2/b09/`, `docs/releases/v2_evaluation.md`.
- **Contracts.** The pre-registration is the contract: sets, arms, thresholds and analysis are fixed by hash before the first test run (file 02 section 13).
- **Work division.** Owner: set, labels, reading results, the decision. Sonnet: runs, tables, plots.
- **Commands.** `make bench SYSTEM=<arm> SETS=research1 SPLIT=test MODE=record` `[E]` with new arms and set (paid; cost line C-P1-12; approval before the run); `make report` `[E]`.
- **Test matrix.** Local, record once then replay. Cloud: none.
- **Done and evidence.** One table per experiment with numerators, denominators and intervals · curves · trajectory label summary · the decision: default, opt-in, shadow or experimental, with the rule that produced it.
- **Risks, rollback, cut rule.** A result is inconclusive → it is reported as inconclusive and the more conservative route ships. Budget for the model reaches its high line → drop the Sonnet repeats first. Never rerun a test split after changing anything.
- **Time and cost.** **25.5 / 31 / 45.5 owner hours** (low / base / high). Base split: planning and prompt preparation 2, AI-assisted implementation and review 5, unaided learning and coding 8, debugging 3, validation 13, external engagement 0. Unattended runtime about 6 h; external wait 0 days. Direct cost $30 / $60 / $110 (cost lines C-P1-12).
- **Owner signoff.** Do I accept the route the rule selects, even if it is "opt-in"?
- **Resume relevance.** AI: a controlled comparison of four architectures with reliability and cost.
- **Mastery questions.** When would I not use an agent? Defend the chosen route to a skeptical reviewer in two minutes.

---

### P1-B11 — Release

- **Release / gate.** **V2 release** · release gate (section 9). Supersedes `P1-M14`.
- **Objective.** After: a tagged release with a scorecard, a recorded demo, runbooks, a limitations page, and resume wording that follows measured results.
- **Depends on.** `P1-B09`, `P1-B10`.
- **Inputs.** Known: every result table and the `G5` decision. Unknown: whether participants return; whether the cloud account is still usable.
- **Prerequisites and learning.** All clusters L1–L8; this batch is the mastery check, not new learning.
- **Subtasks.** `B11.1` Optional retest with returning participants on new tasks. `B11.2` Demo recording: quick answer; investigation with steps; insufficient evidence; tool failure; cancel. `B11.3` One confirmation load rung for `/v2/ask` if the account allows, otherwise local and labelled. `B11.4` Scorecard, limitations, README, runbooks final. `B11.5` Mastery drill: unaided re-implementation of two hand-written pieces chosen at random; a mock design interview. `B11.6` Owner edits resume lines from the conditional list (file 06 section 6).
- **Paths.** New `[P]`: `docs/releases/v2.md`, `docs/SCORECARD.md`, `docs/LIMITATIONS.md`, `docs/demo/`.
- **Contracts.** The scorecard format in file 05 section 8.1: one row per category with test, threshold, artifact, result, blocker flag, signature.
- **Work division.** Owner: retest sessions, the drill, signing each category, resume wording. Sonnet: document assembly, demo script, fixes found by the retest.
- **Commands.** `make deploy TAG=v2.0.0 YES=1` `[E]` (owner), `make stop-serving YES=1` `[E]`, `make cost-today` `[E]`.
- **Test matrix.** Local: full regression. Cloud: smoke, demo, one rung.
- **Done and evidence.** Scorecard signed category by category · demo file · tag · box stopped · ledger closed.
- **Risks, rollback, cut rule.** A blocker category fails → no V2 tag; release as V2-beta with the blocker named. Rollback: previous tag.
- **Time and cost.** **17.5 / 22 / 34 owner hours** (low / base / high). Base split: planning and prompt preparation 1, AI-assisted implementation and review 4, unaided learning and coding 9, debugging 1, validation 3, external engagement 4. Unattended runtime about 0 h; external wait 7 days. Direct cost $4 / $8 / $13 (cost lines C-P1-16, C-P1-17).
- **Owner signoff.** Section 9.
- **Resume relevance.** All three roles; wording only from measured rows.
- **Mastery questions.** The full list in file 06 section 2.

## 7. Cloud resources: what and when

| When | What runs | Why | Cost lines |
|---|---|---|---|
| `P1-B00` | The existing box for a few hours, only if no snapshot exists | Dump serving data for local replay | C-P1-01 |
| `P1-B04` | The existing box, 5–10 days | Acceptance sessions on V1.5 | C-P1-06, C-P1-07 |
| `P1-B10` | Existing box as database tier + one more `m7i-flex.large` as app tier, 2.5–5 days; CloudWatch | Uncached load, concurrency, drills, observability | C-P1-13 to C-P1-15 |
| `P1-B11` | The existing box, 1–3 days | Retest, demo, one confirmation rung | C-P1-16, C-P1-17 |
| Always, until cleaned up | Stopped box's disk, its Elastic IP, lake and images | Idle cost of $9.45 / $10.95 / $15.65 a month (low / base / high) | C-P1-R1 to C-P1-R3 |

**Lifecycle (amendment B-1.1):** every create, keep and destroy step, and which account it happens in, is in `09_CLOUD_RESOURCE_LIFECYCLE.md`; between windows nothing runs and the box is destroyed, not stopped, unless the next window is within 14 days.

Selected: EC2 + CloudFront + SSM deploy (retained); a worker container and a Postgres-backed queue (new); CloudWatch logs, metrics, alarms (new, window only); model-tier fallback (new); Bedrock adapter (conditional). Rejected for B with reasons and what evidence is lost: ECS/Fargate with a load balancer, RDS, Redis, X-Ray (file 04 section 3). Every cloud step needs the owner's approval in that session.

| ID | Batch | Category | Item | Formula or basis | Low | Base | High | Credit-eligible | Recurrence |
|---|---|---|---|---|---|---|---|---|---|
| C-P1-01 | P1-B00 | cloud | Serving box started to dump facts for the local restore | 3-8 h x $0.112/h (box $0.0958 + disk and address) | $0 | $1 | $2 | likely | one-time |
| C-P1-02 | P1-B01 | llm | Judge calibration and repeat runs | about 150 judge calls and cassette misses on 3 x 150 replays | $1 | $3 | $5 | no | one-time |
| C-P1-03 | P1-B02 | llm | Result-echo development and one test read | about 300-600 planner and composer calls | $1 | $4 | $8 | no | one-time |
| C-P1-04 | P1-B02 | people | Thank-you gift cards for discovery and acceptance | 5-8 participants x $20 (optional) | $0 | $100 | $160 | no | one-time |
| C-P1-05 | P1-B03 | llm | Agent slice development (recorded once then replayed) | about 150 Haiku runs x $0.01 + about 50 Sonnet runs x $0.19 | $5 | $12 | $25 | no | one-time |
| C-P1-06 | P1-B04 | cloud | Serving box for the acceptance window | 120-240 h x $0.112/h | $13 | $20 | $27 | likely | one-time |
| C-P1-07 | P1-B04 | llm | Participants' questions | 100-300 asks x $0.003-0.01 | $1 | $2 | $4 | no | one-time |
| C-P1-08 | P1-B05 | llm | Harness development | as C-P1-05 | $5 | $12 | $25 | no | one-time |
| C-P1-09 | P1-B06 | llm | Planner prompt rounds | 2 rounds x about 400 dev items | $5 | $10 | $18 | no | one-time |
| C-P1-10 | P1-B07 | llm | Sufficiency pairs and judge arm | about 600 Haiku calls + about 300 Sonnet judge calls | $3 | $8 | $15 | no | one-time |
| C-P1-11 | P1-B08 | llm | Security runs | about 1200 Haiku agent runs x $0.01 + about 150 Sonnet runs x $0.19 | $15 | $40 | $65 | no | one-time |
| C-P1-12 | P1-B09 | llm | Final evaluation | arms once + 5 repeats on 30 tasks x 2 model tiers + budget sweep + long-context arm | $30 | $60 | $110 | no | one-time |
| C-P1-13 | P1-B10 | cloud | App box and database box for the integrated run | 2 boxes x 60-120 h x $0.112/h | $13 | $20 | $27 | likely | one-time |
| C-P1-14 | P1-B10 | cloud | Logs metrics and alarms | 2-5 GB logs x $0.50 + about 10 metrics x $0.30 + 4 alarms x $0.10 | $1 | $3 | $6 | likely | one-time |
| C-P1-15 | P1-B10 | llm | Uncached load ladder and reliability drills | about 2200 fast-path asks x $0.003-0.01 + 150-250 research runs x $0.05-0.15 | $15 | $30 | $50 | no | one-time |
| C-P1-16 | P1-B11 | cloud | Box for the retest and demo recording | 24-72 h x $0.112/h | $3 | $5 | $8 | likely | one-time |
| C-P1-17 | P1-B11 | llm | Retest and demo questions | small | $1 | $3 | $5 | no | one-time |
| C-P1-R1 | idle | cloud | Serving volume kept while the box is stopped | 60 GB (Terraform default; verify actual) x $0.08/GB-month | $4.80 | $4.80 | $8 | likely | monthly |
| C-P1-R2 | idle | cloud | Elastic IP held while the box is stopped | $0.005/h x 730 h | $3.65 | $3.65 | $3.65 | likely | monthly |
| C-P1-R3 | idle | cloud | Lake and images in S3 and ECR | GB x $0.023/GB-month (50-150 GB assumed) | $1 | $2.50 | $4 | likely | monthly |

## 8. What can go wrong, and how to recover

| Failure | First check | Recovery |
|---|---|---|
| A batch fails its verification | The failing test's first error; the diff since the batch checkpoint | Fix inside the batch; if not found in 2 hours, bisect to the checkpoint; do not start dependent work (file 07 section 5) |
| A contract assumption is false (a path or interface differs) | The Cowork preparation report | Stop dependent subtasks; amend the contract through the data-contracts file and an ADR; re-prepare the packet |
| Replay produces different verdicts | Cassette miss or changed prompt hash | Re-record the missing rows only, with approval; never edit gold |
| A run is stuck `RUNNING` | Lease expiry and worker logs | Lease expires → another worker resumes; runbook `worker_stuck` |
| Provider errors or rate limits | Error class counts per minute | Fallback tier; lower concurrency; report as the limiting factor |
| Cost above the batch's high line | `make llm-spend`, `make cost-today` | Stop; record; owner decides whether to cut scope or approve more |
| A gate fails | The gate's rule in section 9 or file 02 section 14 | Follow the written fallback; the failed result is published as it is |

## 9. Release gates

| Release | Blockers (all must hold) | If missed |
|---|---|---|
| V1.5 | `G1` passed or provisional with single-annotator wording; regression limits; `CLAIMS.md` complete; acceptance counts reported as they are | Release as "V1.5-internal"; no acceptance claim |
| V2 | Fast path not worse than V1 (`P1-E4` rule); `P1-E15` exactly zero violations; `P1-E17` zero duplicate answers and zero lost steps; tenant isolation tests pass; security gate decided; every scorecard blocker category signed | Tag `v2.0.0-beta`; research mode ships opt-in or experimental per `G5`; the missed blocker is named in the limitations page |

Non-blockers (reported, deferrable with evidence): latency targets, load-ladder height, sufficiency operating point, held-out attack rate above zero for S3 to S5, participant retest. Scorecard categories and thresholds: `05_COMBINED_ROADMAP_AND_SUCCESS_SCORECARDS.md` section 6.

Claim levels: **local beta** (works on the owner's machine with replayable evidence); **cloud demonstration** (deployed, measured on the stated synthetic or public workload, torn down); **enterprise-ready for the specified workload** (all blockers pass, runbooks exist, limits stated). No level implies certification, compliance, customers or an availability guarantee.

## 10. Evidence for interviews

| Artifact | Shows | From |
|---|---|---|
| `P1-E0` table and the restated results | I measure my own instruments and correct my numbers | B01 |
| Two traces of one question | I can explain what makes a system agentic | B03 |
| Resume-after-kill recording and the invariant tests | Durable execution and failure handling | B05 |
| Load ladder, drill table, teardown checklist | Operating a service within stated limits and cost | B10 |
| Threat model and the attack table with held-out results | Security thinking with measured outcomes and stated limits | B08 |
| Four-architecture comparison and the `G5` record | Choosing the simplest design the evidence supports | B09 |
| Discovery notes, adaptation list, acceptance counts | The customer loop, described without inflation | B02, B04, B11 |

## 11. Out of scope for B (displaced, with the reason)

A general expression language (`formula`, `avg`, `cagr` as new typed operations); reader escalation as a product path; a regenerated analyst set; ECS/Fargate, load balancer, RDS, Redis, X-Ray; multi-agent designs; an agent framework; MCP inside the product; fine-tuning; a second vector store; the learned router. Revisit conditions: file 08 section 2.

## 12. First week, weekly checkpoints, status

**First week (about 8 hours for this project; Project 2's first batch runs the same week).**

| Day | Do | Output |
|---|---|---|
| 1 | Approve the package; answer `VT-01`, `VT-06`; run the Cowork preparation prompt for `P1-B00` | Refreshed packet |
| 2 | Run the `P1-B00` packet in Claude Code; do the read-only cloud inventory yourself | `CLAIMS.md` draft, inventory file |
| 3 | Restore data locally; smoke replay | 60 of 60 identical |
| 4 | Review ADRs and `CLAUDE.md` changes; send discovery outreach (your own message) | ADRs approved; outreach sent |
| 5 | Batch verification, mastery questions, checkpoint; record actual hours | Ledger row for `P1-B00` |

**Weekly checkpoints** (combined schedule at 22 focused hours a week, base hours; see section 3.4 for other capacities): week 1 `P1-B00` done · week 3 `P1-B01` done, `G1` · week 6 `P1-B03` done (agent slice demo) · week 10 `P1-B04` done, **V1.5 released** · week 14 `P1-B05` done · week 16 `P1-B10` done (cloud evidence) · week 20 `P1-B06`, `P1-B07` done · week 26 `P1-B08`, `P1-B09` done, `G5` · week 31 `P1-B11`, **V2 released**.

**Status today.** Completed: none. Pending: all twelve batches. The ledger (`planning/v2/LEDGER.md`) is the live record.

## 13. Final release walkthrough (what the V2 demo shows)

1. A quick question ("Rank these five companies by FY2024 operating margin") answered in about two seconds from the fast path; each number opens to its expression and filing facts.
2. A follow-up ("and how did the lowest one change from the year before?") resolved from stored typed results.
3. An investigation ("Revenue grew but operating margin fell: what drove it, and is it industry-wide?") submitted as a run; the step list fills in; the answer separates established items from "not established".
4. The same question for a company whose filing text gives no cause: the answer says so.
5. A forced tool failure: the run finishes with limits stated.
6. A run cancelled mid-way; a worker killed mid-run and the run resuming.
7. The scorecard, the limits page, and the dashboard from the cloud window.
