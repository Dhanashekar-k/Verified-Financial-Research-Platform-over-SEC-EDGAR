# 08. Finish plan: full scope at about 80% polish

**Revised 2026-12-05. Replaces the 2026-12-04 version of this file, which cut scope, and the day-by-day schedule of `06_plan.md`.** `05b_eval_design_lite.md` is withdrawn; the pre-registration is `05_eval_design.md` as committed in `226deee`. The diagnosis (`02`), the architecture changes (`03`), the metrics (`04`), the eval design (`05`), the step details in `06` and the milestone runbooks in `docs/plan/` still hold.

## Rules for this release

1. **Full scope.** Every milestone M6 to M12 of the manual reaches its Definition of Done at the completeness bar in `CLAUDE.md` (about 80 to 90%; a documented shortfall counts as done). S1 and S2 stay stretch, as in the original plan, and come last.
2. **Speed comes from how we work, not from dropping features:** big batches; two parallel lanes in git worktrees; approvals given up front inside each sprint; coarser tests; one fix round per evaluation; and the simpler variants the manual itself names (Step Functions in place of MWAA; logistic regression and gradient boosting on frozen embeddings instead of a fine-tuned encoder; cost figures from the recorded Glue job runs instead of re-running the pipelines).
3. **Polish is what gives, not integrity.** Lower metric targets, fewer tuning passes and accepted shortfalls are fine. Never traded: Hard rule 1 (every number from a results file), Hard rule 2 (gold is human-promoted), independent SQL gold, the pre-registration, the test split run once (Sprint D only), spend caps.
4. **Tests.** One test per feature, written in the same pass as the code, not test-first per micro-step. Thorough tests only where a silent bug would corrupt a reported number or spend money: the calculator and scale parsing, eval scoring (`eval/metrics.py`, `eval/run.py`, `eval/rejudge.py`), the generator guards, the verifier's two checks, the API's auth and spend cap, the ingestion idempotency. No new property-test suites. `make test lint` at the end of each step, not after every edit.
5. **Owned modules.** Claude Code may edit them in sessions launched with `EDGARQA_ALLOW_CORE_EDITS=1` where the sprint approves it. Shekar runs `/interview-me` on each owned module in Sprint E.
6. **Dependencies.** Either lane may add them. When a merge conflicts on `pyproject.toml`, take the union; on `uv.lock`, take either side and run `uv lock`.

## Scope against the manual

| Milestone | Done at about 80% means | Where | Simpler variant used |
|---|---|---|---|
| Review fixes (03) | Equal-rules scoring; calculator; compiler ops; text fallback; defaults; year boost; wide context; catalog; ablation switches; fair B0; B1 | Sprint A | catalog entries not hand-reviewed (packet kept) |
| Eval set | `analyst_v2` exactly as `05_eval_design.md`: 620 single-turn in A to F, plus G multi-turn; 05's own cut order (G, then A4) only if time runs out | A (generator), B (drafts), Shekar's review | none |
| M6 verifier | Two checks kept (re-execute every numeric and calc expression; quote is a substring of its chunk); the sufficiency policy and number-in-quote rule removed; a failed check drops that claim and adds a caveat; catch rate and false-flag rate on an injected-error set; an engine+verifier arm in every benchmark | Sprint V, B, C | injected rows generated mechanically from real dev claims; Shekar spot-checks 20 |
| M7 router | LLM-distilled labels on a pool disjoint from every eval item; majority floor, logistic regression, gradient boosting on frozen bge-small embeddings; ECE before and after calibration; cascade threshold from a dev sweep (T12); ONNX equivalence; MLflow; `make router-train SEED=13` | Sprint R, B, C | no fine-tuned encoder (the manual's fast-track variant) |
| M8 API | Invite codes; rate limit; spend guard; edge hardening; cache and single-flight; OpenTelemetry spans; integration tests in CI; `make llm-spend`, `make latency-report`; k6 load tests T7, T8 | Track P, Track L | load generator is CloudShell in us-east-2; most load runs with a server-side stub LLM, plus a small live sample |
| M9 UI and deploy | Phone-width UI with citations, caveats, feedback and stateless follow-ups; serving box with IMDSv2, no SSH, security group admitting only CloudFront; CDN; tag-to-deploy pipeline over GitHub OIDC with an intentional bad deploy that rolls back; alpha checklist; `make destroy-compute` | Track P, Sprint C | none |
| M10 ingestion | Daily EventBridge Scheduler → Step Functions (discover → SQS process_filing Lambdas → merge → companyfacts) → incremental loader on the box; DLQ and alarm email; idempotency and catch-up tests; five consecutive days; T10 freshness report | Track I, clock Mon Dec 7 to Fri Dec 11 | Step Functions instead of MWAA (the manual's own fallback) |
| M11 real users | At least 5 testers and 100 questions; at least 3 fixes, each with a regression test and before/after numbers; `docs/user-research/summary.md`; router re-checked on user questions | Friends Mon to Thu; Sprint U | none |
| M12 packaging | T1, T2, T2b from the recorded Glue runs (billed DPU-hours × published rate), cross-checked with Cost Explorer; final benchmark on test, all configurations; README; video; fresh-clone test under 30 minutes; bullets | Track L, Sprint D, Sprint E | no re-run of the pipelines |
| S1, S2 | As in their runbooks | Sprint S | stretch, after the resume goes out |

**Not reopened:** embedding the 10-Qs. ADR-037 stands; `02_diagnosis.md` found no dev miss caused by their absence.

## Two lanes

- **Lane 1, the main checkout `edgar-verified-qa`:** engine, eval, verifier, router. Sprints A, V, R, B, C, U, D, E.
- **Lane 2, a worktree `edgar-api`:** API, UI, deploy, ingestion, load and cost. Track P (branch `feat/api-ui`), then Track I (branch `feat/ingest`, cut from `feat/api-ui`), then Track L.
- The lanes touch different directories. Lane 2 merges into `main` in Sprint C and again in Sprint U.

## Calendar

| Day | Lane 1 | Lane 2 | Shekar | Box | API cap |
|---|---|---|---|---|---:|
| Sat Dec 5 | Sprint A, then Sprint V | Track P (from MAIN PUSHED) | invites out; resume v1 out; write your 35 questions | off | $0 |
| Sun Dec 6 | Sprint R, then Sprint B | Track I | after B: `analyst_v2` review (about 3 h) and the 20-row injected-error check, then promote | on about 5 h | $10 |
| Mon Dec 7 | Sprint C | (Track I done) | Terraform applies; invite codes out | on from here | $3 |
| Mon Dec 7 to Thu Dec 10 | | ingestion clock runs to Fri | friends use it | on | $3 a day in the app |
| Tue Dec 8 | | Track L | run the k6 commands in CloudShell | on | $1 |
| Thu Dec 10 | Sprint U (M11) | | 1 h triage | on | $2 |
| Fri Dec 11 | Sprint D (test split, once) | | | on | $15 |
| Sat Dec 12 | Sprint E (wrap) | Sprint S1 (stretch) | video; `/interview-me`; resume v2 out | on | $1 |
| Sun Dec 13 | Sprint S2 (stretch) | | teardown when you say so | off at the end | $1 |

The floors are calendar, not code: M10 needs five consecutive days of runs and M11 needs at least 100 questions from at least 5 testers. Expect slippage of a day or two **[Guessing]**. API total at the caps is about $45 of the $100 pool; expected well under **[Guessing]**. AWS: the box is on about 7 days; check `make cost-today` on Mon and Thu.

---

## Sprint A: engine fixes and the eval generator (Sat, $0)

**Launch:** `cd edgar-verified-qa && EDGARQA_ALLOW_CORE_EDITS=1 claude`

**Approved:** contract changes A1, A2, A6 and A7 (for each: `docs/plan/05_data_contracts.md`, then the Pydantic models, then the code, then one ADR); edits to `app/engine/plan/compiler.py`, `periods.py`, `metric_catalog.yaml`, `eval/metrics.py`, and the docstring of `app/engine/sql_guard/guard.py`; commits on every green step; pushing `main`, `feat/m6-verifier`, `feat/fast-finish`.
**Not approved:** the box, any AWS call, any paid LLM call (stub and replay only), the test split, any write under `eval/sets/` outside `eval/sets/drafts/`, `eval/gen/numeric_metrics_verified.txt`, the four verifier cores (Sprint V owns them).

**Parallelism:** A0 and A1 by the main session. Then A2 to A4 in the main session while one subagent builds A7 (`eval/gen/`, `eval/schemas.py`, their tests, the contract section 6). A5 and A6 after A2 to A4. The `reviewer` subagent on the combined diff before the last commit.

**A0. Housekeeping.**
1. `git fetch origin --prune`; if a remote-tracking ref under `refs/remotes/origin/` is broken, delete it and fetch again.
2. `git switch feat/m6-verifier` (the five staged files come along); commit them unchanged: `wip(verify): four cores and the dev ablation (verifier off until Sprint V)`.
3. `git merge review/fable-audit` (docs only). Delete `docs/review/05b_eval_design_lite.md` (withdrawn; never commit it). Commit this file. Pin, in a small config file, the sha of the last commit that touched `docs/review/05_eval_design.md`.
4. `CLAUDE.md`: "Current status" to 2026-12-05 (M0 to M5 closed; M6 verifier off by default until its reshape in Sprint V; the work follows `docs/review/08_fast_finish.md`, full scope). Remove the SQL-fallback claim from rule 6 and from the docstrings of `app/engine/plan/schema.py`, `app/engine/engine.py` and `app/engine/sql_guard/guard.py`, and remove `ENGINE_SQL_FALLBACK`. One ADR: SQL fallback removed; verifier off until Sprint V.
5. `make test lint check-gold`. Fast-forward `main` to the last green commit; push `main` and `feat/m6-verifier`. **Print MAIN PUSHED.**
6. `git switch -c feat/fast-finish`.

**A1. Equal-rules scoring** (`04_reframe.md`; `06_plan.md` step 1 A and B).
- `Answer.caveats: list[str] = []`. Outcome states correct, wrong, abstained, where abstained means the answer has no claim. Per-set `correct_rate`, `wrong_rate`, `abstain_rate`, each with `ci95`, beside every existing key.
- `eval/metrics.py` and `eval/run.py`: **in every run from now on**, an answer with at least one claim goes to the judge and is scored on content, whatever refusal or caveats it carries. On false-premise items a cited correction counts as correct. The old scoring is still reported beside the new.
- `eval/rejudge.py` re-scores old results files only (runs in Sprint B).
- Engine composer rule 6: a partial answer becomes an answer with `caveats`, not a refusal.

**A2. Calculator, compiler operations, fallback, defaults:** items 1 to 5 of `06_plan.md` step 2. ADR amends ADR-048.

**A3. Retrieval:** items 1 to 3 of `06_plan.md` step 3; old behaviour behind config flags.

**A4. Catalog:** the line items and ratios `05` family C needs; `docs/review/catalog_packet.md` for the record; the ADR says the entries were not hand-reviewed.

**A5. Ablation switches:** `engine_nosql`, `engine_nocalc`, `engine_nowide`, `--year-filter`; one test per switch proving it changes the path.

**A6. Baselines.** B0: the engine's writer model, k = 24, no filter, no reranker. B1 for `analyst_v2`: the gold filing's Items 7, 7A and 8 up to the context cap, marked not applicable when a question needs more than one filing (`04_reframe.md`). Tests.

**A7. The `analyst_v2` generator, full design** (`05_eval_design.md`, all families A to F and G). Generator and one module per family; row schemas; scorers for rank, two-step, accepted variants, missing fact, premise correction and multi-turn; `promote_gold` support. It refuses to run unless the pinned 05 sha matches; it never imports `app.engine.plan.compiler` (test). It writes `review_text.md` (60 items: question, cited passage, gold points, accept/edit/reject) and `review_numeric.md` (30 rows: SQL value, filing URL, statement line, agree/disagree). Optional inputs, each one question per line, gold by the same SQL, held in test and tagged by author: `eval/sets/drafts/analyst_v2/analyst_written.txt` (the analyst) and `author_written.txt` (Shekar). It also writes a router pool: about 2,000 fresh template draws with a different seed plus paraphrases, with no question that appears in any eval split, to `eval/sets/drafts/router_pool.jsonl`. Built and unit-tested on stub data; **not run.**

**A8. Cassettes:** record nothing; list the stale ones for Sprint B.

**A9. Close:** reviewer subagent on the diff; fix; `make test lint check-gold`; devlog; commit; push `feat/fast-finish`. Print per-step changes with hashes, test results, assumptions, anything unfinished, the stale cassettes, and the Sprint V launch line.

---

## Sprint V: finish M6, the verifier (Sat, $0)

**Launch:** `cd edgar-verified-qa && EDGARQA_ALLOW_CORE_EDITS=1 claude` (on `feat/fast-finish`).
**Approved:** edits to the four verifier cores and `app/engine/verify/*`; the contract change for a dropped claim plus caveat; commits and push. **Not approved:** box, AWS, paid calls, gold writes.

1. Reshape per `03_architecture.md`, "The verifier": keep check 1 (re-execute every numeric and `calc` claim's expression from its cited facts or quoted inputs and compare with the stated value) and check 2 (every quote is a substring of its cited chunk). Remove the sufficiency policy that turns dropped claims into refusals and the number-in-quote rule. A failed check drops that one claim and adds a caveat. Still behind `--verifier`; Sprint C decides the default.
2. Injected-error set: from real dev claims (`eval/results/verifier/gate0_dev_trace.json` now; the new dev run in Sprint B refreshes it), mutate claims into six error types (wrong year, scale off by 1,000, wrong company, swapped metric, bad arithmetic, altered quote) plus unchanged controls, in the format `eval/verifier_adversarial.py` expects. Drafts to `eval/sets/drafts/adversarial_claims.jsonl`; a 20-row review sheet for Shekar. Catch rate per type and false-flag rate on controls, run offline on the existing trace, reported as draft numbers.
3. Tests for each check and each error type. Commit; push. Print the Sprint R launch line.

## Sprint R: M7 router code (Sat to Sun, $0)

**Launch:** `cd edgar-verified-qa && EDGARQA_ALLOW_CORE_EDITS=1 claude`
**Approved:** `ml/router/model_fns.py`, `app/engine/router/cascade.py` and everything else M7 needs; dependencies for it (scikit-learn, onnx, skl2onnx, onnxruntime, mlflow; only what is needed); commits and push. **Not approved:** box, AWS, paid calls.

Build `docs/plan/M07_ml_router.md` with the fast-track model set: the label job (the existing planner labels each pool question's route, batch mode, runs in Sprint B), features from frozen bge-small embeddings (local ONNX), models (majority floor, logistic regression, gradient boosting), calibration with ECE before and after, the cascade with threshold τ, ONNX export and an equivalence test, MLflow file store, `make router-train SEED=13`, and an end-to-end sweep script for τ on dev (runs in Sprint C). Unit tests on stub data. Commit; push. Print the Sprint B launch line.

---

## Track P: M8 API and M9 UI/deploy (lane 2, Sat, $0)

**Launch, after MAIN PUSHED,** from the folder that holds `edgar-verified-qa`:
```
git -C edgar-verified-qa worktree add ../edgar-api -b feat/api-ui main
cp edgar-verified-qa/.env edgar-api/.env
cd edgar-api && uv sync && aws login --profile edgarqa && claude
```
**Approved:** dependencies; a migration for `invite_codes`, `usage_log`, `feedback` and the cache; `terraform fmt`, `validate`, `plan`; read-only AWS calls; commits and push. **Not approved:** `terraform apply`, any mutating AWS call, paid calls (stub mode), the box.

Build `docs/plan/M08_api_quality.md` and `docs/plan/M09_ui_deploy.md` to their DoD:
- API: `POST /v1/ask`, `POST /v1/feedback`, `GET /v1/health`; hashed invite codes, one per tester; rate limit; a $3 daily LLM spend cap enforced in one SQL transaction; question length limit; no stack traces; CORS locked to the CloudFront domain; cache and single-flight (Redis on the box or a Postgres table with advisory locks: pick one, ADR); OpenTelemetry spans per stage, persisted for `make llm-spend` and `make latency-report`; integration tests in CI (Testcontainers).
- k6 scripts for T7 (per route, uncached and cached) and T8 as M8 defines them. A server-side stub-LLM mode for load runs, enabled only by an admin header, and a live sample of at most 50 uncached questions. Scripts only; Track L runs them.
- UI: one page served by the API; four example questions; `[n]` citations that open the quote or the fact (tag, period, filing link); caveats and refusals as "what I found / what is missing"; thumbs up or down with a comment; follow-up questions that send the previous plan back (stateless); phone width.
- Terraform: serving box hardening (IMDSv2, no SSH, SSM only, security group admitting only CloudFront); a `cdn` module (prefer a CloudFront VPC origin; else a public IP limited to the CloudFront origin-facing prefix list plus a secret origin header); the Anthropic key in SSM Parameter Store and the IAM to read it.
- Deploy pipeline: GitHub Actions on a tag → build → deploy over SSM using the `github_oidc` role → health check → automatic rollback to the previous release on failure. A documented intentional bad deploy for Sprint C.
- Makefile: `start-serving`, `stop-serving`, `deploy`, `destroy-compute`, `usage-report` (writes `eval/results/users/<date>_usage.json` with `n_users`, `n_questions`, `helpful_rate`, `refusal_rate`, `p50_latency_ms`, `p95_latency_ms`). `docs/runbook.md` and `docs/alpha_checklist.md`.

Close: `make test lint`; commit; push `feat/api-ui`; print the plan summary, the exact apply commands and every assumption; print the Track I launch line.

## Track I: M10 incremental ingestion (lane 2, Sun, $0)

In the same worktree: `git switch -c feat/ingest`, then `claude`. Same approvals as Track P.

Build `docs/plan/M10_incremental_ingestion.md` with Step Functions in place of MWAA (ADR): EventBridge Scheduler daily → state machine: discover (master index → tracked CIKs → manifest → SQS) → wait for drain → merge (PyIceberg upsert into curated tables, delta export, message to serving loads) → companyfacts; `process_filing` Lambda (container image in ECR with the embedding model baked in; reserved concurrency 2, at most 8 requests a second in total through `sec_client`; idempotent by accession and sha256; 3 attempts → DLQ → CloudWatch alarm → SNS email); the incremental loader on the box (systemd; upserts into the live tables; bumps the corpus minor version; records `searchable_at`); `make freshness-report` (T10). Tests: idempotency, catch-up after missed days, the loader's upsert. Close: commit; push `feat/ingest`; print the plan summary and apply commands.

---

## Sprint B: dev measurements, the drafts, router training (Sun, box on)

**Launch:** `cd edgar-verified-qa && claude`
**Approved:** start the box and stop it at the end (times to `docs/review/box_sessions.json`); paid calls in batch mode up to **$10**, each estimate printed first: re-judge $0.50; B0 on dev $0.50; B1 on FinanceBench dev $4 (over the cap: skip and continue); cassette re-record plus engine and engine+verifier on dev $1.50; `analyst_v2` paraphrases and text drafts $2.50; router labels $1. SEC companyfacts through `sec_client`. **Not approved:** the test split; promoting gold.

1. `eval/rejudge.py` on `eval/results/2026-11-26T00-27-09Z_engine-0.6.1_haiku.json` and `eval/results/2026-11-25T05-47-32Z_baseline-0.2.0_sonnet.json`.
2. B0 on dev, four legacy sets. B1 on FinanceBench dev.
3. Re-record stale cassettes. Engine and engine+verifier on dev, four sets; `engine_nowide` on FinanceBench dev; `python3 docs/review/dev_audit.py` per bucket; gold page in the writer's context on FinanceBench dev before (8 of 30) and after.
4. Run the `analyst_v2` generator (including `author_written.txt` and `analyst_written.txt` if present): drafts, `summary.json` with every quota, the frozen company-disjoint split, `review_text.md`, `review_numeric.md`.
5. Refresh the injected-error drafts from the new dev claims; draft catch and false-flag rates.
6. Router: label `router_pool.jsonl` with the planner; train every model; ECE; ONNX export; MLflow runs.
7. Stop the box. `make report`. `docs/review/09_dev_results.md`: legacy sets by system and outcome state, old and new scoring side by side, the context number, the miss buckets, router model scores; every number with file and key. Commit; push. **Stop** with Shekar's review instructions and the promote commands.

**Then Shekar:** `review_text.md` (60 items, about 2.5 h); `review_numeric.md` (30 rows, about 30 min; at least 28 of 30 must agree, else the disagreements go back for a generator fix); the 20-row injected-error sheet (about 20 min). Then promote all three.

## Sprint C: dev decisions, one fix round, merge, deploy (Mon)

**Launch:** `cd edgar-verified-qa && EDGARQA_ALLOW_CORE_EDITS=1 claude`
**Approved:** the box; paid calls up to $3; owned-module edits for the fix round; merging and pushing `main`; tagging releases; `make deploy` after Shekar's apply. **Not approved:** the test split; gold changes; planner few-shots resembling eval items; a second fix round.

1. Check the `analyst_v2` and adversarial checksums. On `analyst_v2` dev: B0, B1 (where applicable), engine, engine+verifier, `engine_nosql`, `engine_nocalc`.
2. Verifier: catch and false-flag rates on the promoted injected set; dev accuracy with and without it; choose the default; ADR.
3. Router: τ sweep end-to-end on dev (T12); choose the default; ADR.
4. One fix round on the engine's dev misses; rerun once; before and after recorded.
5. Merge `feat/fast-finish`, `feat/api-ui`, `feat/ingest` into `main`; `uv lock`; `make test lint check-gold`; push.
6. **Stop:** Shekar applies Terraform (serving, cdn, ingest).
7. Deploy by tag through the pipeline; run the intentional bad deploy and confirm the rollback; create 10 invite codes and print them; smoke-test the examples through the CloudFront URL; confirm the first scheduled ingestion run. Leave the box on.

## Track L: load and cost numbers (lane 2, Tue)

**Approved:** read-only AWS calls (Glue job runs, Cost Explorer); paid calls up to $1 for the live sample. Claude Code prints the k6 commands; **Shekar runs them in CloudShell in us-east-2** and drops the output files into `load/results/`.
- T7 and T8 from the k6 runs; `make latency-report`.
- T1, T2, T2b from the recorded Glue job runs of M1 to M3 (billed DPU-hours × the rate in `infra/pricing/glue.yaml`), cross-checked with Cost Explorer by tag. ADR: computed from recorded runs, not a re-run.

## Sprint U: M11, users (Thu)

**Approved:** box; paid calls up to $2; owned-module edits; deploys by tag. **Not approved:** the test split.
`make usage-report`; triage every thumbs-down and refusal into failure types; at least 3 fixes, each with a regression test (dev-only cases in `eval/sets/drafts/user_cases.jsonl`) and before/after numbers on dev; router re-checked on user questions (agreement with planner labels); `docs/user-research/summary.md`; deploy; merge; push.

## Sprint D: final benchmark, the test split once (Fri)

**Approved:** paid calls up to $15, estimate first, batch mode. **Not approved:** any rerun or code change after a test result has been seen.
Check checksums and the 05 sha. Once each on test: B0, B1 (FinanceBench and the applicable `analyst_v2` items), engine, engine+verifier, engine+verifier+router, `engine_nosql`, `engine_nocalc`, `engine_nowide`, on `analyst_v2` and the legacy sets; both writer tiers for the chosen configuration. `make report` with paired-bootstrap 95% intervals per family and overall; `/results-audit` clean. `docs/review/10_test_results.md`; fill `docs/resume_bullets.md`, `NOT MEASURED` where empty, every family reported including any a baseline wins. Commit; push.

## Sprint E: wrap (Sat)

`make freshness-report` (T10, five days) and the ingestion cost by tag; README (Claude drafts, Shekar edits the prose): what it is, a Mermaid architecture diagram, the results table, a Jaeger trace screenshot, how to reproduce, the ADR index; `docs/demo_script.md` (3 minutes: cross-company ratio, citation click, a trend, a labelled text fallback, a refusal with what was found, the cost and latency trace); the fresh-clone test in a clean directory following only the README, timed; Shekar runs `/interview-me` on each owned module; resume v2.

## Sprint S: stretch (Sat to Sun)

S1 (`docs/plan/S1_ml_anomaly_detection.md`, Spark MLlib on Glue, cap $3 of AWS) in lane 2; S2 (`docs/plan/S2_byod_tenant.md`) in lane 1. Each at the same 80% bar.

## Teardown (only when Shekar says "tear down" in that session)

Export `usage_log` and `feedback` into the repo; disable the ingestion schedule; `make destroy-compute`; keep the lake bucket and the Terraform state unless Shekar says otherwise; `make status`; `make cost-today` the next day; final push.

---

## Messages to send today

**Testers (5 to 10 friends):**
> I built a tool that answers questions about S&P 500 companies' financials straight from their SEC filings, with a source for every number. Could you spend 20 to 30 minutes on it between Monday Dec 7 and Thursday Dec 10, and ask it at least 15 questions? I'll send a link and a personal invite code on Monday. Thumbs-down anything that's wrong or unhelpful; the failures are the useful part.

**Analyst questions:**
> Could you write 10 to 25 questions you'd actually ask about S&P 500 companies' reported numbers for FY2020 to FY2025: ratios, comparisons across companies, changes over several years? Plain text, one per line, by Saturday night. I'll keep them as a held-out test set and report them as analyst-written questions.

## Resume v1 (send today; update after Sprint D)

- Built the data platform on AWS: 83.5M XBRL fact rows and 13.2K 10-K/10-Q filings into an Iceberg lakehouse on S3 with PySpark on Glue, 2.86M parsed chunks, and a Postgres/pgvector store serving 1.08M embedded chunks at 0.96 recall@10, all in Terraform.
- Built a grounded Q&A engine over SEC filings in which an LLM planner emits a typed query plan that compiles to SQL over XBRL facts. On 168 held-out numeric questions it matched the filed XBRL value 96% of the time with no wrong answers; a dense-retrieval RAG baseline answered 5%.

The second bullet's baseline could not find the company; if an interviewer pushes, say so. Sprint D replaces it with the fair comparison.
