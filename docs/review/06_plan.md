# 06. Plan to the numbers

Ten working days from 2026-12-03 to a resume with four measured bullets, a deployed demo, a video and a torn-down account. Each step has a Claude Code prompt you can paste, what it does, and what to expect. Estimates of spend and box time are estimates; every one is capped inside its prompt.

## The five findings that matter

1. **[Certain] Two of the four bullets can be written today.** Bullet 3 (the data platform) is fully measured. A narrower version of bullet 1 (the numeric path) is measured. Send a first version of the resume now and update it; do not hold applications for ten days.
2. **[Certain] Bullet 4 is the schedule risk, not the eval.** There is no API and no UI. The manual budgets 24 hours for M8 and M9. This plan cuts that to one day by dropping everything a five-friend test does not need.
3. **[Likely] Bullet 1 will not read "beats every baseline".** Expect the engine to beat same-model naive RAG on the new benchmark and to lose to long context on FinanceBench. The bullet below is drafted so that both results can be reported without rewriting it.
4. **[Certain] One day of measurement comes before any engine change.** Step 1 reruns the baselines under equal rules. Without it you cannot tell how much of any later gain is the fix and how much is the fairer ruler.
5. **[Certain] Nothing in this plan touches the test split until day 8, and then once.**

## What each bullet needs

| Bullet | Results files and keys that fill it | Can it be written today? |
|---|---|---|
| **1. Baseline to engine** | `analyst_v2` test runs of the engine, B0 and B1: `sets.<family>.correct_rate`, `sets.<family>.wrong_rate`, `sets.<family>.abstain_rate`, each with `ci95`, and `sets.overall.*`. Paired differences from the "Engine vs baseline" AUTO block of `docs/results.md`. These key names are new; step 1 adds them | **Partly.** Today's measured version: `sets.numeric.accuracy` 0.9643 vs 0.0536 (n 168), +91.1 points, 95% CI [86.3, 95.2] (`docs/results.md`), and 0 wrong of 162 answered. It is agreement with XBRL, and the baseline could not find the company; word it that way |
| **2. Why it is better** | Ablation runs on `analyst_v2` dev: `arms.<name>.sets.<family>.correct_rate` for the arms in `04_reframe.md` | **One number today:** company and year filters lift hit@8 from 17.8% to 46.7% on FinanceBench dev and from 33.3% to 66.7% on narrative (`eval/results/ablation/...` `hybrid + rerank` against `eval/results/ablation_filtered/...` `hybrid + filters + rerank`, `sets.*.recall_at_8`; oracle filters, n 45 and 15) |
| **3. Cloud data platform** | `docs/decisions.md` ADR-007 (83,533,877 raw fact rows, 25 quarters, Glue 5.0); `M02-report.md` (13,239 filings, 2,856,686 chunks); `M03-export-metrics.json` `manifest.chunks_rows` 1,081,461; `M03-serving-bench.json` `hnsw_curve.800.recall_at_10` 0.9615 | **Yes** |
| **4. Real users** | A new `eval/results/users/<date>_usage.json` written from `usage_log` and `feedback`: `n_users`, `n_questions`, `helpful_rate`, `refusal_rate`, `p95_latency_ms` | **No.** Nothing is built |

**Bullets I would not let you write today:** anything saying the engine beats RAG on FinanceBench; anything about a verifier catching errors (its catch rate is `NOT MEASURED` and its dev ablation is negative); any latency figure (the only ones were timed from a laptop through a tunnel); any user figure.

## Draft bullets

No dollar figures. `{placeholders}` are not yet measured.

1. Built a grounded Q&A engine over SEC filings: an LLM planner emits a typed query plan that compiles to SQL over XBRL facts, with hybrid retrieval for filing text. On {n_test} held-out analyst questions it answers {engine_correct}% correctly against {b0_correct}% for same-model naive RAG, with {engine_wrong}% wrong answers against {b0_wrong}%.
2. Ran component ablations to show where the gain comes from: the SQL path adds {d_sql} points on ratio and cross-company questions, metadata filters lift evidence hit@8 from 17.8% to 46.7%, and a deterministic calculator cuts false refusals from 33% to {false_refusal}%.
3. Built the data platform on AWS: 83.5M XBRL fact rows and 13.2K 10-K/10-Q filings into an Iceberg lakehouse on S3 with PySpark on Glue, 2.86M parsed chunks, and a Postgres/pgvector store serving 1.08M embedded chunks at 0.96 recall@10, all in Terraform.
4. Deployed it to {n_users} testers who asked {n_questions} questions; {helpful}% of answers were rated helpful, and {n_new_cases} of their failures became new eval cases.

**Bullet 1 as it can be written today:** "...On 168 held-out numeric questions it matched the filed XBRL value 96% of the time with no wrong answers; a dense-retrieval RAG baseline answered 5%."

**If the engine does not beat B0 overall after the fixes,** bullet 1 becomes the risk statement, which is still the product's point: "...answers {x}% with {y}% wrong, against {z}% wrong for naive RAG at the same answer rate."

## The days

| Day | Date | Work | You | Box | API (estimate) |
|---|---|---|---|---|---|
| 0 | Thu Dec 3 | Step 0: commit the parked work, merge to `main`, fix stale docs. Read the six review docs; accept or amend `05_eval_design.md` | 2 h | no | 0 |
| 1 | Fri Dec 4 | Step 1: equal-rules scoring, B0 with the engine's writer, B1 long context, all on dev | 2 h | 1 h | up to $4 |
| 2 | Sat Dec 5 | Step 2: calculator, compiler operations, text fallback, stated defaults. Dev rerun | 3 h, diffs to review | 2 h | under $1 |
| 3 | Sun Dec 6 | Step 3: year boost, wide context, retrieval ablation. Dev rerun | 2 h | 3 h | under $1 |
| 4 | Mon Dec 7 | Step 4a: catalog line items and ratios (your tag-chain review). Step 4b: build `analyst_v2` drafts | 1.5 h review | 3 h | up to $2 |
| 5 | Tue Dec 8 | Your verification: 60 text items, 30 spot checks, 35 questions written; your sister's 25. Freeze the split. All arms on `analyst_v2` dev; one round of fixes | 4 h | 3 h | about $2 |
| 6 | Wed Dec 9 | Step 5: API, UI, deploy. Two friends smoke-test it | 3 h | on from here | under $1 |
| 7 to 8 | Thu to Fri | Friends use it for 48 hours. Meanwhile: the test split, once, for the engine, B0, B1 and three ablations; `make report`. Optional, time-boxed to a day: verifier reshape and the injected-error set | 3 h | on | about $6 |
| 9 | Sat Dec 12 | Triage feedback, write `users/..._usage.json`, record the demo video, fill the bullets, README. **Resume out** | 4 h | on | 0 |
| 10 | Sun Dec 13 | Teardown: destroy compute, keep the lake bucket and the repo; final push | 1 h | off | 0 |

API total: roughly $15 to $20 of the $100 pool **[Guessing]**; the long-context baseline is most of it. Box dollars: `NOT MEASURED`; check `make cost-today` on day 1 and day 6.

**Cut from the critical path, with one line each for the ADR:** embedding 10-Qs; PDF table re-parse; M7 router; M10 ingestion; S1 and S2; the scale run; Redis-backed multi-turn memory (I disagree with keeping it: no bullet depends on it, and a stateless follow-up, where the client sends back the previous plan, covers the demo); the GitHub Actions deploy pipeline; k6 load tests.

## Step 0. Housekeeping (no spend, no AWS)

**What it does.** Gets the staged verifier work out of the index and into a commit, brings `main` up to date so the repo can go on a resume, and fixes the stale status that Claude Code reads every session.
**Expect.** About 20 minutes. One question at the end before pushing. If the test suite is red with the verifier cores in, it stops and tells you, and `main` is moved only as far as the last green commit.

```text
Read docs/review/01_state.md and docs/review/06_plan.md first. Then do this as one batch. No LLM
spend, no AWS, no test-split run. Stop only where I say STOP.

1. git switch feat/m6-verifier (the staged files come with you). Show `git diff --cached --stat`.
   Commit the five staged files unchanged as
   "wip(verify): the four cores and the dev ablation (parked; verifier off by default)".
2. git merge review/fable-audit (docs only).
3. Run make test, make lint, make check-gold. Report every failure. Do not edit the four verifier
   cores, the compiler, the catalog or eval/metrics.py: they are mine. If a failure is in one of
   them, show me the failing test and the smallest diff you would propose.
4. Update CLAUDE.md "Current status" to 2026-12-03 using docs/review/01_state.md: M0-M5 closed,
   M6 parked with the ablation result, next work is docs/review/06_plan.md. Remove the claim that
   a SQL fallback exists behind ENGINE_SQL_FALLBACK from CLAUDE.md rule 6 and from the docstrings
   in app/engine/plan/schema.py and app/engine/engine.py; for app/engine/sql_guard/guard.py
   propose the docstring diff only. Append a devlog entry.
5. If step 3 was green: git switch main && git merge --ff-only feat/m6-verifier.
   If it was red: fast-forward main only to the last commit where the suite passes, and say which.
6. STOP. Show me `git log --oneline -5` on main and ask before any push. Also ask whether to
   delete the local branch restore-harness (one stale commit, not on GitHub).
```

## Step 1. Equal rules, then the two baselines (dev only)

**What it does.** Three things, in this order. (a) Re-scores the recorded dev answers of the engine and the baseline under the rule "an answer that has claims is judged on its content", with no new system run, so you see how much of the gap was the ruler. (b) Runs the naive baseline with the engine's writer. (c) Runs the long-context baseline on FinanceBench dev.
**Expect.** (a) costs cents and should move the engine up by about 3 questions on dev and the baseline by about 0. (b) needs the box for under an hour. (c) is the expensive call: the prompt prints a token and dollar estimate and stops if it is over $4. **Expect (c) to score far above both other systems.** That is the result `04_reframe.md` told you to plan for, not a reason to stop.

```text
Read docs/review/02_diagnosis.md and docs/review/04_reframe.md. Dev split only. Budget: $4 total,
key EDGARQA_ANTHROPIC_API_KEY. Batch the work; stop only at the gates below.

A. Contract change (CLAUDE.md rule 7; I approve it here): add `caveats: list[str] = []` to Answer
   (05_data_contracts.md 4.3, then the model, then an ADR). Define three outcome states in the
   results schema: correct / wrong / abstained, where abstained = the answer has no claim. Add
   per-set keys correct_rate, wrong_rate, abstain_rate with ci95, and keep every existing key.
   eval/metrics.py is mine: propose the diff, and wait for me to apply it or to relaunch you with
   EDGARQA_ALLOW_CORE_EDITS=1.
B. Write eval/rejudge.py: read a results file, and for every FinanceBench row whose answer has a
   refusal object AND at least one claim, send answer_markdown to the existing correctness judge
   (no short-circuit). Write a new results file beside the old one with both scorings. Run it on
   eval/results/2026-11-26T00-27-09Z_engine-0.6.1_haiku.json and
   eval/results/2026-11-25T05-47-32Z_baseline-0.2.0_sonnet.json. State the expected judge cost
   first (about 70 calls).
C. GATE (box): tell me the expected box time, then wait for my yes. Start the box, run
   make bench SYSTEM=baseline SPLIT=dev MODE=batch with the Haiku composer on all four sets,
   stop the box, record start and stop times in docs/review/box_sessions.json.
D. GATE (money): for system longctx on FinanceBench dev with the Haiku composer, first print per
   document the estimated input tokens (the module's chars/4 rule), how many exceed its 200,000
   cap, and the dollar estimate from app/llm/prices.py including the long-prompt tier, in batch
   mode. If the estimate is over $4, STOP and show me. Otherwise run it.
E. make report. Write docs/review/07_fair_baselines.md: one table, three systems, three outcome
   states per set, old scoring and new scoring side by side, every number with its file and key.
   Use NOT MEASURED where a number does not exist. Commit locally. Do not push.
```

## Step 2. Calculator, compiler operations, fallback, defaults

**What it does.** Implements rows 2, 3 and 7 of the table in `03_architecture.md`: a `calc` claim evaluated by code (with unit conversion), the compiler operations `ratio` over any two metrics, `average`, `cagr` and `change`, a labelled fall-back to filing text when the compiler abstains, and stated defaults in place of clarifying questions.
**Expect.** Planner and composer prompts change, so their cassettes are re-recorded on dev (cents on Haiku). `compiler.py` and possibly `periods.py` are yours: the prompt produces diffs and waits. Target on dev FinanceBench: numeric-route refusals from 12 to at most 4, composition misses from 6 to at most 1, and no rise in wrong answers. If wrong answers rise, that is the finding; do not tune it away on dev by tightening refusals again.

```text
Read docs/review/03_architecture.md (the gate table and recommendations 2, 3, 7) and
docs/review/dev_miss_categories.csv. Dev only. Budget $1. Tests first for each item.

1. calc claims. Extend Claim provenance with {"type": "calc", "expr": ..., "inputs": [...]} where
   an input is a fact id, or a quoted number with chunk_id, quote and the scale the passage
   declares ("in thousands"). Code parses the scale, evaluates the expression with Decimal, and
   formats the result; the writer never emits the computed value. Reuse the grammar in
   app/engine/answer.py. Composer rule 2 becomes: do not compute; request a calc. Contract first
   (05 section 4.3) and an ADR that amends ADR-048.
2. Compiler: ratio over any two catalog metrics, average over periods, cagr over 3+ annual
   periods, change (difference) for ratio metrics. Results are numeric_derived with expr and
   fact_ids. compiler.py is mine: write the tests, then show me the diff.
3. When compile_plan raises UnsupportedPlan or every requested metric is NotFound, run retrieval
   and compose from text with calc, and add the caveat "read from the filing text, not from
   XBRL". Never fall back silently.
4. Defaults: latest fiscal year when none is named; the years in the latest 10-K for
   "historically"; total debt including the current portion; diluted EPS. Each default is stated
   in the answer and listed in the ADR. Clarify only when no company resolves.
5. Planner: a "what if" over reported figures is numeric, not out_of_scope. Add no few-shot that
   resembles an eval question.
6. GATE (box): rerun the engine on dev (batch), all four sets. Then run
   python3 docs/review/dev_audit.py and report, per bucket of dev_miss_categories.csv, how many
   of the listed questions are now correct, wrong or abstained. Commit locally.
```

## Step 3. Retrieval

**What it does.** Makes the fiscal year a boost instead of a filter, replaces "top 8 chunks" with filing-scoped wide context when one company is resolved, and measures recall at real depth for the first time.
**Expect.** About 3 hours of box time. The number to watch is "gold page in the writer's context" on dev FinanceBench: 8 of 30 today, target at least 24 of 30. Cost per question rises from about $0.0005 to under $0.01 on Haiku; latency rises too, and both are recorded.

```text
Read docs/review/03_architecture.md recommendations 4 and 5. Dev only. Budget $1.

1. Retrieval filters: company stays a hard filter. Fiscal year becomes an RRF bonus over
   {year, year+1}, implemented like the section bonus. Keep the old behaviour behind a config flag
   for the ablation.
2. Wide context: when the plan resolves exactly one company and at most two fiscal years, build
   the writer's context from (a) the chunks of that filing's primary statements, found by section
   8 plus a heading match on balance sheet / statements of operations / cash flows, and for
   FinanceBench PDFs by the same heading match on page text, and (b) the top 24 reranked chunks.
   Cap the context near 60,000 tokens. Otherwise keep top_k, but raise the default to 24.
3. Record in results files what the writer was shown (all ids, not 8) so recall at depth exists.
4. GATE (box): run eval.retrieval_ablation on dev with the planner's own plans (not oracle) for:
   current, year-boost, wide context, dense-only, hybrid. Report gold-page-in-context for each.
   Then rerun the engine on dev and python3 docs/review/dev_audit.py as in step 2.
5. Decide lexical on or off per route from the ablation and record it in an ADR. Commit locally.
```

## Step 4. Catalog, then the new eval set (Task 5b)

**What it does.** 4a adds the line items and ratios the new benchmark's ratio family needs and prints the tag-chain review packet for you. 4b builds `analyst_v2` drafts exactly as `05_eval_design.md` specifies.
**Expect.** 4a: about 1.5 hours of your review. 4b: a generator, draft files, a frozen split, a new checksum file and two review files for you (text items; numeric spot check). It will not promote anything to gold; you do that with `make promote-gold`.

```text
Read docs/review/05_eval_design.md. It is the pre-registration: do not change it. If something in
it cannot be built as written, STOP and tell me.

4a. Propose metric_catalog.yaml entries (the file is mine: diff only) for current assets, current
    liabilities, inventory, receivables, payables, net PP&E, current debt, D&A, and the ratios in
    05's formula table. Run eval.gen.catalog_review for each and write the packet to
    docs/review/catalog_packet.md. STOP for my review.
4b. After I say go:
    - Record the commit sha of docs/review/05_eval_design.md; the generator refuses to run if the
      file differs.
    - Build eval/gen/make_analyst_set.py and one module per family. It must not import
      app.engine.plan.compiler (add the test). Reuse numeric_policy, revenue_resolver in
      agreement-only mode, stratified_pick, the paraphrase and drift code, second_source and
      fsds_pre_presentation.
    - New row schemas (contract 05 section 6 first, then eval/schemas.py, then an ADR).
    - GATE (box): state the expected hours; wait for my yes. GATE (money): cap paraphrase and
      drafting at $2 and print the estimate first. Companyfacts goes through sec_client.
    - Write drafts under eval/sets/drafts/analyst_v2/, the quotas actually achieved to
      summary.json, a company-disjoint stratified split (seed 13, dev 0.3), and
      eval/sets/analyst_v2/CHECKSUMS. Do not touch the existing gold files or their CHECKSUMS.
    - Write eval/sets/drafts/analyst_v2/review_text.md (60 items: question, cited passage, gold
      points, accept / edit / reject) and review_numeric.md (30 rows: the SQL value, the filing
      URL and the statement line to check).
    - Scorers for rank, two-step, accepted variants and premise correction, with tests.
    Run nothing on the set. Commit locally and STOP.
```

## Step 5. API, UI, deploy, friends

**What it does.** The smallest thing five to ten people can use and that produces the numbers for bullet 4.
**Expect.** One day. An `https://<id>.cloudfront.net` link, invite codes, a daily spend cap, a thumbs up or down on every answer, and a usage export.

```text
Build the smallest usable service around engine.answer(). No Redis, no load tests, no CI deploy.

- app/api: FastAPI with POST /v1/ask, POST /v1/feedback, GET /v1/health. Invite codes hashed in
  Postgres, one per tester. A daily LLM spend cap enforced in one SQL transaction. usage_log and
  feedback tables. Question length limit. No stack traces in errors.
- UI: one static page served by the API: question box with four examples, the answer with [n]
  citations that open the quote or the fact (tag, period, filing link), caveats and refusals shown
  as "what I found / what is missing", thumbs up or down with an optional comment. Phone width
  must work.
- Terraform: a cdn module (CloudFront in front of the box, default domain) and the security group
  change. I run terraform apply myself (CLAUDE.md rule 8); you prepare the plan and explain it.
- make usage-report writes eval/results/users/<date>_usage.json with n_users, n_questions,
  helpful_rate, refusal_rate and server-side p50/p95 latency from the spans.
- docs/runbook.md: deploy, roll back, rotate a code, tear down.
STOP before anything that mutates AWS.
```

## Teardown checklist (day 10)

Export `usage_log` and `feedback` to the repo first. Destroy compute (`make destroy-compute`: the box, its volume, CloudFront). Keep the lake bucket and the Terraform state unless you want the account empty; say which in the README. Confirm with `make status` and `make cost-today` the next day. The demo video and `docs/results.md` are what remain.
