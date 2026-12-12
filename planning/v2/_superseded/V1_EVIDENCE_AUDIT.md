# V1 Evidence Audit: Verified Financial Research Platform over SEC EDGAR

Planning artifact 1 of 5. Written 2026-12-11 against commit `a4db6c9` (branch `main`, tags to `v0.4.0`). Read-only investigation: no V1 code, gold, result file or cloud resource was changed, and no paid run was made. Every re-analysis below was computed from files already in the repo.

**Labels.** [Certain] = read directly from a file or recomputed from raw rows. [Likely] = strong inference. [Unclear] = evidence is missing or conflicting. [Guessing] = gap-filling. Each finding is also marked as an *observation* (what a file shows), a *claim* (what a document asserts), or a *hypothesis* (an explanation not yet tested).

---

## 1. The five findings that change the plan

1. **[Certain, observation] The largest source of measured error on the generated analyst set is the scoring instrument, not the engine.** I re-read all 67 non-text `analyst_v2` test answers scored "wrong" against their gold rows. 42 of the 72 wrong verdicts (58%) are scorer, gold or judge artifacts: the answer states the gold winner, order or figure. Family D ("cross-company"), reported as the weak spot at 48 of 73, is 71 of 73 on that reading. This is a single-reader post hoc reading, not checked against filings, so it is a hypothesis about V1's true accuracy and cannot be quoted as a result.
2. **[Certain, observation] Multi-turn is a real engine weakness, and its cause is architectural.** 12 of 21 test conversations fail for engine reasons. The engine carries the previous *plan* forward, never the previous *result*, so it cannot know which company won a comparison or how a ranking came out (`app/engine/previous.py`).
3. **[Certain, observation] On FinanceBench the engine does not abstain when the evidence is missing.** When the gold evidence chunk was in the writer's context the engine was right 32 of 40 times. When it was not, the engine still answered 26 of 29 times and was wrong 14 times. A long-context baseline that reads the whole document beat the engine 74 to 60 on the 86 questions whose documents fit its size cap.
4. **[Certain, observation] The "beta" is 28 minutes of logged activity.** Nine tester keys were used back to back, each for 1.5 to 8.5 minutes, with a median of 13.5 seconds between questions. That cadence fits prepared question lists, not exploratory use.
5. **[Certain, observation] Four resume claims do not survive the audit** (section 4.1): the long-context comparison, "2.9M passages" under retrieval, "gated every change in CI", and "9 users ... all 118 of their questions".

---

## 2. Sources covered and limits

| Source | Coverage |
|---|---|
| Three resumes (FDE, AI Engineer, SDE) | Read in full |
| Repo `edgar-verified-qa` at `a4db6c9`: 15,840 tracked files (14,772 are LLM cassettes) | README, CLAUDE.md, 18 review reports, milestone reports M00 to M06 (skimmed M01 to M03), ADR index and ADR-047/048/094 to 098 in full, engine, planner, compiler, retrieval, API service, eval harness and scorers, CI and deploy workflows |
| Raw results | All ten test-split result files, per-question rows re-tabulated; load results T7, T8a to T8c; router, ingestion, judge and user files |
| Project docs | Merged resume report of 2026-12-07, status and review docs (searched) |
| Not inspected | The other project's repository (by design); the live AWS account and serving database; `docs/decisions.md` beyond the ADRs named; most of `docs/results.md`; Terraform modules in detail; cassette contents |

Limits that matter: (a) I read answers against gold rows, not against the filings; (b) the 5 wrong family E answers and most "correct" rows were not re-read, so the instrument's false-positive rate is known only from two rows found by accident; (c) nothing was re-run, so latency and throughput causes are hypotheses; (d) who typed the beta questions cannot be established from the repo.

---

## 3. V1 as built

### 3.1 Architecture and control flow (actual execution path)

```mermaid
flowchart TD
  U[Client: one static page] -->|POST /v1/ask + optional previous question and plan| AUTH
  subgraph APIBOX[FastAPI service, one EC2 box]
    AUTH[HMAC key auth] --> RL[Token bucket + daily cap in Postgres]
    RL --> CACHE[Answer cache + single-flight in Postgres]
    CACHE --> SPEND[Global daily spend reservation]
    SPEND --> POOL[Engine pool: 4 instances, 30 s wait then 503]
  end
  POOL --> PLAN[Planner LLM: one structured call, flat QueryPlan]
  PLAN --> CIK[attach_ciks by code]
  CIK -->|out_of_scope or unclear| REF[Templated refusal]
  CIK --> PER[periods.py: resolve relative periods on filed data]
  PER --> COMP[compile_plan: parameterized SQL over facts, Decimal arithmetic]
  PER --> RET[Hybrid retrieval: FTS + HNSW, scoped lists, RRF, cross-encoder, wide context]
  COMP --> WR[Composer LLM: claims with provenance]
  RET --> WR
  WR --> CALC[calc claims evaluated by code]
  CALC --> GRD[Grounding checks: drop changed or unprovided figures]
  GRD --> VER[Verifier: built, OFF]
  VER --> OUT[Answer, citations, caveats]
  subgraph DATA[Data plane]
    LAKE[(S3 + Iceberg lake: 83.5M raw rows, 23.4M curated facts, 2.86M chunks)]
    GLUE[7 Spark jobs on AWS Glue 5.0]
    ING[Daily ingestion: Scheduler, Step Functions, Lambda, SQS]
    PG[(Postgres 17 + pgvector: 1.92M facts, 1.08M chunks served)]
    LAKE --> GLUE --> PG
    ING --> LAKE
  end
  COMP --- PG
  RET --- PG
```

The system is a fixed two-call workflow (plan, then write) with code in between. It is not an agent, and that is a strength worth keeping.

### 3.2 Capability status

| Capability | Status | Evidence |
|---|---|---|
| Typed plan compiled to parameterized SQL, Decimal arithmetic | Implemented, deployed, evaluated | `app/engine/plan/compiler.py`; `engine_nosql` arm |
| Lakehouse (S3, Iceberg, Glue), full FSDS 2020q1 to 2026q1 | Implemented, run | `docs/milestones/track_l_glue_costs.json` |
| Hybrid retrieval over 10-K and FinanceBench chunks | Implemented, deployed, evaluated | `app/engine/retrieval/query.py` |
| 10-Q text retrieval | **Not available**: 1,759,310 10-Q chunks are not embedded or served | ADR-037; serving count 1,082,151 chunks |
| Follow-up turns | Partial: one previous turn, plan only, sent back by the client | `app/engine/previous.py`, `app/api/schemas.py` |
| Verifier | Implemented, evaluated, **disabled** | ADR-096 |
| Learned router | Trained, evaluated offline, **not deployed** | ADR-097 |
| Text-to-SQL guard | Implemented, **called by nothing** | ADR-047 |
| Daily ingestion | Deployed and scheduled; one end-to-end run verified (13 filings); freshness **not measured** | `eval/results/sprint_c_part2b/ingest_*.json`, `eval/results/ingest/2026-12-05_freshness.json` |
| Tag deploy with rollback, bad-deploy test | Implemented, run | `.github/workflows/deploy.yml` |
| CI | Runs lint, tests, gold checksums; mypy step is non-gating | `.github/workflows/ci.yml` |
| Tester study protocol (M11: sessions, notes, ratings) | **Not executed** | no `docs/user-research/`, no `docs/onboarding.md`, 0 ratings |

### 3.3 Who built it

[Certain] 357 of 385 commits carry a Claude Sonnet co-author line and 19 a Claude Opus line. The core modules that `CLAUDE.md` reserves for the owner (`compiler.py`, `periods.py`, `sql_guard/guard.py`) were written by Claude Code against tests Claude Code also wrote, under a one-time override; ADR-047 records the owner's review as pending. The whole build ran from 2026-11-16 to 2026-12-08 across 15 commit days. This is not a defect in the system. It is the reason section 5 of the master plan puts hand-written ownership of the V2 core on the critical path.

---

## 4. Number audit

### 4.1 Resume claims

"Defensible" means a skeptical interviewer with the repo open would accept the sentence as written.

| # | Claim (resume) | Raw evidence | Verdict |
|---|---|---|---|
| R1 | "74% correct on 447 held-out analyst questions against 9% for a standard RAG baseline" | 330/447 = 73.8% (Wilson 95% 69.6 to 77.7); B0 39/447 = 8.7% | **True, weak comparison.** [Certain] B0 searches all 1.08M chunks with no company filter and abstains on 386 of 447. Every question is generated from the same metric catalog the engine is built on; none was written by a person. The baseline that matters is the long-context one (R3). |
| R2 | "89% of unanswerable questions declined" | 31/35 = 88.6% (Wilson 74.0 to 95.5) | **True, small n.** B0 declined 33 of 35. Second look at this split. |
| R3 | "the engine beat a long-context LLM given the source filing on paired questions" (AI resume) | `analyst_v2`: engine 176 correct, B1 112, on 218 paired rows. FinanceBench: long context 74 correct / 10 wrong, engine 68 / 25 | **Misleading.** [Certain] On FinanceBench, where the reader gets the actual document, it wins. On `analyst_v2` the "filing" is this project's parsed chunks of Items 7, 7A and 8: 57 of B1's 71 abstentions say the statement or item is not in the passages, and 37 of the 218 rows (A2 restated, A3 quarters) cannot be answered from one 10-K at all (B1 scores 3 of 37 there). |
| R4 | "removing the structured path cut accuracy from 85% to 13%" | A to E pooled: 263/310 = 84.8%; `engine_nosql` 41/310 = 13.2% | **True.** It is an ablation against text retrieval that lacks 10-Q text and often lacks the statements, so it measures "SQL versus this corpus's text", not "SQL versus any text path". |
| R5 | "Engineered hybrid retrieval over 2.9M filing passages" (AI resume) | 2,856,686 chunks parsed; 1,082,151 served | **Inaccurate.** [Certain] Retrieval runs over 1.08M passages. 2.86M is the parsed corpus. |
| R6 | "tuned the vector index to 0.96 recall@10 against exact search" | 0.9615 at `ef_search` 800 (0.892 at 200) | **True as worded.** It is index recall against exact search. Recall of the gold evidence on FinanceBench is 0.305 at 20. |
| R7 | "deployed the service on AWS with daily ingestion of new filings" | Scheduled 06:00 UTC; one verified run | **True as "scheduled".** Freshness NOT MEASURED; sustained daily operation [Unclear]. |
| R8 | "200 requests per second at 44 ms p95 on cached answers" | T8b: 199.6 rps, p95 43.8 ms, p99 216 ms, model calls stubbed | **True as worded.** Keep "cached". Uncached: numeric path about 40 rps with errors, retrieval path under 2 rps. |
| R9 | "gated every AI-assisted change in CI with automated tests and strict type checks" (SDE resume) | `ci.yml`: `uv run mypy app/engine \|\| true`. `16_sprint_u_round1.md`: CI failed on every push from at least v0.2.1 to 2026-12-07, and pushes to `main` bypassed the branch rule | **False as written.** |
| R10 | "Ran a 1-day beta with 9 users ... triaged all 118 of their questions" (FDE resume) | 106 questions under nine non-owner keys plus 12 under the owner's key; one project doc says `tester-20` was also the owner's phone test | **Inaccurate.** 118 includes the owner's 12. The tester count is 8 or 9 [Unclear]. See 5.9 for the cadence. |
| R11 | "shipped a same-day release that fixed 13 of 14 wrongly refused questions" | Replay of the same questions; correctness of the 13 new answers not checked | **True only with "on replay".** |
| R12 | "13.2K filings, 83.5M XBRL records, 2.9M text passages", "zero-downtime releases to the serving database" | 13,239 filings; 83,533,877 raw rows; swap test 41,103 reader queries, 0 errors | **True.** Served facts are 1.92M (tracked companies). |
| R13 | "an LLM judge checked against human labels" | kappa 0.685, n 46, one annotator, FinanceBench only | **True as worded.** Raw agreement 42/46. With n 46 the 95% interval on kappa is roughly plus or minus 0.3 (large-sample approximation), so "below the 0.70 target" and "meets it" are not distinguishable. |

One more item outside the project section: the resumes list the MS as "Aug 2024 - Aug 2026". If the degree is conferred in December 2026, new-grad postings that screen on a December 2026 graduation date will read the resume wrongly. Confirm and align.

### 4.2 Number bank: what is strong, ordinary, weak

| Class | Items |
|---|---|
| **Strong and defensible** | Numeric path on legacy numeric: 160/168 against 12 (paired difference +88.1 points, CI 83.3 to 92.9); families A and B: 135/140 correct, 1 wrong; SQL ablation; Spark against DuckDB differential (0 differing rows on 7 quarters); second-source check (424 of 428 match); atomic swap test; pre-registration discipline (hash-pinned design, checksummed gold, one run per arm, no edits after the first result); honest negative reporting throughout |
| **Ordinary** | FinanceBench 68/105; 0.96 index recall at an extreme `ef_search`; 200 rps on a cache hit; kappa 0.685 |
| **Weak** | Conversations 9 of 21; FinanceBench against long context; unanswerable n 35; narrative coverage 54.8% on an uncalibrated judge; hybrid latency (239 ms p50 bench, 3.8 to 4.1 s inside the engine); strict parse 88.5% |
| **Misleading if quoted alone** | "74% vs 9%"; "beat long context"; router "decided 63% of questions"; verifier "229 of 229"; "9 users, 118 questions" |
| **Not measured** | Ingestion freshness; helpfulness; router savings live; throughput after the packaging fix; planner accuracy on human-typed questions; instrument error rates |

### 4.3 Discrepancies recorded, not resolved

| ID | Discrepancy | Sources |
|---|---|---|
| X1 | Tester count: repo says `tester-11` is the owner and 12 to 20 are external (9, 106 questions); the status doc of 2026-12-06 says `tester-20` is the owner's phone test and 11 to 19 go to friends. If both hold, external is 8 keys and 96 questions. | `docs/review/18_test_results.md` s.6; project doc `Project1_Status_and_Next_Steps_2026-12-06_evening.md` |
| X2 | B0 on unanswerable: README "34 / 1", merged report "33 refused". Raw: 33 abstained, 1 scored correct, 1 wrong. Both are readings of the same rows. | `eval/results/test/2026-12-08T00-36-23Z_b0-0.2.0_haiku.json` |
| X3 | Headline accuracy: resumes "74% on 447", repo bullets "76% on 387". Both correct (with and without conversation turns). | `docs/resume_bullets.md` |
| X4 | Served writer was Sonnet for part of the tester day; every measured number is Haiku. | `16_sprint_u_round1.md` s.7 |
| X5 | Router "decided 63%" (dev) / 528 of 790 (test) against planner calls actually avoidable: at most 73 of 790. | 5.8 |
| X6 | Pre-registered set not built as designed: 598 of 620 items, E1 0 kept, 30 of 40 conversations, 0% written by a person against a 10% quota. | `eval/sets/analyst_v2/summary.json` |

---

## 5. Root causes

### 5.1 The scoring instrument [Certain for the listed rows; Likely for the rates]

Re-read of the engine's 72 wrong `analyst_v2` test rows (`eval/results/test/2026-12-08T01-21-56Z_engine-0.7.0_haiku.json` against `eval/sets/analyst_v2/family_*.jsonl`):

| Family | Scored wrong | Instrument artifact | Value right, rule not met | Engine or data error | Not read |
|---|---:|---:|---:|---:|---:|
| D cross-company | 24 | 23 | 0 | 1 (D2-023: $1.2 million against $2.1 billion) | 0 |
| G conversations | 24 | 9 | 0 | 15 | 0 |
| C ratios | 12 | 4 (days written with unit `ratio`) | 6 (default definition not named) | 2 (NextEra debt) | 0 |
| F robustness | 6 | 5 (4 stale F5 gold, 1 judge) | 0 | 1 debatable (F1-024) | 0 |
| B change | 1 | 1 | 0 | 0 | 0 |
| E text | 5 | 0 | 0 | 0 | 5 |
| **Total** | **72** | **42** | **6** | **19** | **5** |

Mechanisms, each confirmed on rows:
- **Primary-claim rule.** "Which one, and what was X" is scored on the primary claim only (`eval/analyst_scorers.py`, `match_numbers`). 12 D rows state the right company and the right figure in another claim.
- **Name matching.** "Occidental Petroleum" does not match the alias list for `OCCIDENTAL PETROLEUM CORP /DE/`; 11 D rows and 6 G turns.
- **Direction reading.** `ambiguous_direction` fires on answers that name the winner plainly (D3-025, G-023 t1, G-024 t1, G-028 t1).
- **Stale gold.** F5 gold fixes "latest fiscal year" at 2023; the live corpus has 2025 (4 rows).
- **Judge.** F4-012 rejects the false premise and states the gold change (118.0%); the judge marked it incorrect.
- **False positives exist too.** G-024 t2 and t3 answer for every company because the engine could not resolve "that company", yet score correct because one listed value matches.

Hypothesis [Likely]: with the 42 artifacts reversed and the 2 false positives removed, `analyst_v2` would read about 370 of 447 (82.8%). The same instrument scored every arm, so the engine-minus-B0 differences are less affected than the absolute levels, but B0 answers too rarely for that to be checked.

Root cause one level down: relational conclusions (who is highest, in what order) exist only in prose, so the scorer has to recover them with patterns. The engine emits no typed record of "winner" or "order".

### 5.2 Multi-turn state [Certain]

`PreviousTurn` holds the previous question and plan. The docstring says the engine does not read the previous answer. Consequences on the test conversations:

| Failure | Turns | Mechanism |
|---|---:|---|
| "its" / "that company" after "which of X, Y, Z ..." | 7 wrong, 2 scored correct by luck | The plan lists all candidates; the winner is decided later and is in no state |
| "the first and last of them" after a ranking | 7 | Resolved to the order companies were named, since no ranking is in state |
| "same direction" | 1 | The plan has no order field; `_rank` always sorts descending and the writer reverses in prose |

12 of 21 conversations contain at least one such failure. Conversation-level success is 9 of 21 with or without the scorer corrections, so that number is robust.

A caution on the gold [Likely]: for "first and last of them" after two rankings by different metrics, gold takes the first ranking. A reader could equally mean the most recent one. Seven turns rest on that reading, so a V2 set needs human-written conversations with ambiguity labelled.

### 5.3 The plan language is flat [Certain]

`QueryPlan` has one `operation` from nine. It cannot express ordering direction, "lowest of", a selection followed by a lookup on the selected company, or a formula over three or more metrics. `compile_plan` computes a typed difference only for exactly two companies. For three or more candidates, and for every "lowest" question, the composer LLM picks the winner from a list of values. The README's "the model never does arithmetic" therefore has an exception: comparison and ordering. On test the writer got these right, so this is a verifiability gap more than an accuracy gap, but it is the common cause of 5.1 (prose-only relations), 5.2 (no result to carry) and 5.5 (verifier cannot keep the conclusion). ADR-098 already records "a plan holds one operation" as a contract limit; FinanceBench fb-03620 (EBITDA less capex) fails on it.

### 5.4 FinanceBench [Certain for counts; Likely for causes]

| Slice of the 105 test questions | n | Engine correct / wrong / abstained |
|---|---:|---|
| Gold evidence chunk in the writer's context | 40 | 32 / 5 / 3 |
| Passages shown, gold evidence not among them | 29 | 12 / 14 / 3 |
| Numeric path, no passages shown | 36 | 24 / 6 / 6 |
| Questions whose document is under the long-context baseline's 200K cap | 86 | engine 60 / 16 / 10; long context 74 / 10 / 2 |
| Questions whose document is over the cap | 19 | engine 8 / 9 / 2; long context not run |

(Computed from `shown_chunk_ids` against `eval/sets/drafts/financebench_evidence_chunks.json`.)

My reading of the 25 wrong answers against gold: 13 evidence missing or incomplete, 4 catalog definition differs from gold's, 4 gold uses an unusual definition (long context is also wrong on all 4), 3 declined to conclude although the data was there, 1 wrong filing year because the question says "this 10-K" and the engine is not told which.

Root causes: (a) within-document retrieval is weak (gold page in top 20 for 30.5% of questions; even with oracle company and year filters the M5 report has hit@8 at 46.7%); (b) there is no evidence-sufficiency gate, so missing evidence becomes a wrong answer instead of an abstention; (c) the engine is not given the document, the baseline is. The 200K cap is an assumption in `app/engine/longctx.py`, not a measured model limit, so the baseline is handicapped and still wins.

### 5.5 Why a verifier that catches every planted error hurts real answers [Certain]

- With the verifier on, `answer_markdown` is rebuilt from the surviving claims, one sentence per claim. In 9 family D flips from correct to wrong, every claim passed every check and none was dropped, and the sentence saying which company was highest disappeared (for example D3-017, D3-022, D3-039). One flip (D3-014) looks like a false positive [Likely]: a claim the engine arm scored correct failed `metadata_match` and was dropped.
- The planted errors (wrong year, wrong company, scale) are a class the architecture almost never produces: figures are copied from compiler results and the grounding check already drops changed ones. 229 of 229 is a statement about an error class with a base rate near zero.
- The errors that do occur (missing evidence, definitions, unresolved references, relations stated only in prose) are invisible to a per-claim provenance check.

So the verifier is accurate, checks the wrong thing, and pays for it with a destructive re-render. ADR-096 reached the same mechanism on two FinanceBench rows; the D rows generalize it.

### 5.6 Baselines [Certain]

B0 is weak by construction (no filters). B1 on `analyst_v2` inherits corpus gaps: median input 52K tokens on abstained rows against 92K on correct rows, and answers such as "the passages cite Item 8 but do not include it". [Likely] Many filers place the statements under Item 15 or in an exhibit, so "Items 7, 7A, 8" omits them. That is also a corpus defect for the engine's own text path.

### 5.7 Latency and throughput [Observation certain; causes are hypotheses]

- Live uncached (n 18, Haiku): narrative p50 21.7 s; numeric p50 3.0 s. Per stage p50: compose 11.2 s, retrieve 3.8 s, plan 1.1 s, compile 21 ms.
- T8a (numeric, model stubbed): flat at about 40 rps from a target of 50 upward. The run included 242 HTTP 500s from a packaging defect fixed in v0.2.2, and was never repeated.
- T8c (retrieval, model and reranker stubbed): 1.6 to 1.8 rps achieved, p50 above 33 s.

Hypotheses, in order: H1 scoped dense lists run a filtered HNSW iterative scan with `max_scan_tuples` 200,000 at `ef_search` 800 for a filter matching well under 1% of rows, which is the worst case for post-filtered HNSW; an exact scan over a btree-selected subset would be milliseconds. H2 an engine pool of 4 on a 2-vCPU box that also runs Postgres. H3 query embedding with 2 ONNX threads per worker oversubscribes the CPU. H4 wide-context fetch. Discriminating experiment: `EXPLAIN (ANALYZE, BUFFERS)` on the scoped dense query against a btree-plus-exact variant, and per-stage `timings_ms` under load with `scoped` on and off.

### 5.8 Router [Certain]

The classifier labels the route. For a numeric or hybrid label the planner LLM is still called to produce companies, metrics and periods (`engine.py`, `_aanswer`). On the test router arm the classifier "decided" 528 of 790 questions, of which 455 were numeric or hybrid. A planner call could be skipped for at most 73 of 790 (9.2%). Out-of-scope recall is 0.30 and calibration error rose after temperature scaling (0.044 to 0.160). The router cannot deliver its stated benefit on the numeric majority by design.

### 5.9 The tester day [Certain for the log; Unclear for who typed]

From the git-ignored `eval/results/users/2026-12-07_questions.jsonl`:

| Key | Questions | Active window (s) | Median gap between questions (s) |
|---|---:|---:|---:|
| tester-11 (owner) | 12 | 493 | 22.3 |
| tester-15 | 20 | 507 | 18.7 |
| tester-12 | 9 | 266 | 29.4 |
| tester-16 | 13 | 208 | 13.8 |
| tester-17 | 9 | 116 | 13.0 |
| tester-18 | 13 | 135 | 10.7 |
| tester-19 | 9 | 90 | 10.2 |
| tester-20 | 10 | 113 | 12.4 |
| tester-13 | 11 | 109 | 11.7 |
| tester-14 | 12 | 154 | 12.2 |

- The nine non-owner keys total 1,698 seconds (28 minutes), used back to back from 19:03 to 19:40 UTC and 20:33 to 20:38 UTC.
- 63% of gaps are under 15 seconds, with median answer latency of 3.3 to 5.7 seconds. Reading an answer and typing a ten-word question in the remainder is not plausible; pasting from a list is.
- Each list has the same shape: one to five out-of-scope probes, about one follow-up, zero to two narrative questions.
- 0 ratings, 0 comments, no session notes, triage labels written by Claude with figures "spot-checked from memory".

Competing explanations: (H1) friends pasted prepared lists; (H2) one person ran prepared lists through nine keys; (H3) a script. The repo cannot separate them. Only the owner can, or CloudFront logs with client addresses if they were kept. Under any of the three, this is a scripted functional test through the live URL. It is useful as that, and it found real resolver bugs. It is not user research.

### 5.10 Evaluation validity beyond the scorer [Certain]

- No question written by a person; 55% LLM-paraphrased, 45% template text.
- The planned 25 questions from a practising analyst were never collected (`docs/review/05_eval_design.md`). The repo documents no request from any analyst.
- Family E gold was drafted by an LLM and reviewed by Claude.
- Numeric, FinanceBench, narrative and unanswerable test splits are second looks; engine work after M5 used M5's test notes. FinanceBench is now fully spent (dev iterated, test seen twice).
- The pre-registered rule compares wrong-answer counts with a baseline that abstains on 80 to 86% of questions. Almost any system that answers would fail it. It was an honest rule and a poorly posed one.
- Each arm ran once, so run-to-run variance of the LLM steps is unknown.

---

## 6. Evidence ledger

| Finding | Path | Symbol or key | How verified |
|---|---|---|---|
| Test counts per arm | `eval/results/test/2026-12-08T*.json` | `per_question[].state` | Re-tabulated; matches `tables.md` |
| D, G, C, F, B wrong rows | engine test file + `eval/sets/analyst_v2/family_*.jsonl` | `answer_markdown`, `detail`, `gold` | Read row by row |
| Plan-only state | `app/engine/previous.py` | `PreviousTurn` | Read |
| No argmax, no order, one operation | `app/engine/plan/schema.py`, `compiler.py` | `QueryPlan.operation`, `_rank`, `compile_plan` | Read |
| Evidence in context split | engine test file + `eval/sets/drafts/financebench_evidence_chunks.json` | `shown_chunk_ids`, `gold_chunk_ids` | Computed |
| Long-context cap and errors | `app/engine/longctx.py`; long-context test file | `MAX_EST_TOKENS`, `error` | Read, counted (19) |
| Verifier re-render | verifier test file | `verification`, `answer_markdown` | 27 state flips compared |
| Router planner calls | router test file | `route_source`, `route` | Counted |
| Engine pool | `app/api/config.py`, `engines.py` | `engine_pool = 4`, `_borrow` | Read |
| Filtered HNSW settings | `app/engine/retrieval/dense.py`, `query.py` | `SCOPE_MAX_SCAN_TUPLES` | Read |
| CI non-gating mypy, red CI, bypass | `.github/workflows/ci.yml`; `docs/review/16_sprint_u_round1.md` s.6 | | Read |
| Tester cadence | `eval/results/users/2026-12-07_questions.jsonl` (untracked) | `time`, `latency_ms` | Computed |
| Authorship | `git log`, ADR-047 | co-author trailers | Counted |
| Client-supplied previous plan in the planner prompt | `app/api/schemas.py`, `previous.py` | `PreviousIn.plan`, `follow_up_message` | Read |

---

## 7. What to preserve

1. The deterministic numeric core: catalog, tag resolution, restatement and fiscal-label handling, Decimal expressions with fact-id provenance. Families A and B are 135 of 140 with one wrong.
2. The workflow shape: one planning call, code execution, no agent loop.
3. The evaluation discipline: pre-registration with a hash pin, checksummed gold, cassette replay at $0, paired bootstrap, one run per arm, and reporting where baselines win.
4. The data plane and release engineering: lake, Glue jobs, versioned exports with atomic swap, tag deploy with rollback, OIDC.
5. The refusal shape (reason, found, missing) and the three-state scoring (correct, wrong, abstained).
6. The habit of writing down negative results. It is the most credible thing in the repo.

---

## 8. Unresolved issues and the experiment that would settle each

| Question | Competing hypotheses | Discriminating experiment | Cost |
|---|---|---|---|
| What is V1's true accuracy? | Scorer artifacts dominate (this audit) or a single reader was lenient | Two annotators label all engine "wrong" rows and a stratified sample of 150 "correct" rows, blind to arm; report sensitivity and specificity of the scorer | Labelling time, $0 |
| Does a 20-line fix solve multi-turn? | Passing the previous results to the planner is enough, or typed bindings are needed | Arm "V1 + result echo" against V1 on fresh human-written conversations | 4 to 6 h, under $2 |
| Why does FinanceBench lose to long context? | Finding the document, retrieval inside it, or reading | Engine told the document (oracle scope) on FinanceBench dev; accuracy conditional on evidence in context (done here: 80% against 41%) | Under $2 |
| What throttles the retrieval path? | Filtered HNSW, pool size, CPU oversubscription | EXPLAIN and stage timings with `scoped` on and off; pool 4 against 8 | Box time, about $5 |
| Who used the beta? | 5.9 H1, H2, H3 | Ask the owner; edge logs if retained | $0 |
| Are statements missing from the parsed corpus? | Item 15 or exhibit placement, or parser loss | Count filings with no balance-sheet heading in any chunk; sample 20 | 2 h, $0 |
| How noisy is one run? | LLM variance is negligible or several points | Three repeats of the engine arm on a 150-question subsample | About $1 |

---

## 9. Ranked V1 issues

| ID | Severity | Issue | Evidence | Proposed disposition |
|---|---|---|---|---|
| I-01 | Critical | Scoring instrument error (42 of 72 wrong verdicts are artifacts; false positives unmeasured) | 5.1 | Fix first: validated instrument, structured answer record |
| I-02 | Critical | Multi-turn state is plan-only; 12 of 21 conversations fail | 5.2 | Flagship: typed session state |
| I-03 | High | Flat plan: no order, no argmax, no dependent lookup, no n-ary formula; relations live in prose | 5.3 | Flagship: typed analytical IR |
| I-04 | High | No evidence-sufficiency gate; loses to long context on FinanceBench | 5.4 | Conditional flagship: sufficiency gate and reader path |
| I-05 | High | No practitioner-written questions; generated set shares the engine's catalog; second-look splits | 5.10 | Fresh practitioner-grounded sets |
| I-06 | High | Customer evidence is a 28-minute scripted run by friends or the owner | 5.9 | New practitioner engagement; reword claims now |
| I-07 | High | Four inaccurate or misleading resume claims | 4.1 R3, R5, R9, R10 | Correct now, before any V2 work |
| I-08 | High | Core modules AI-written with AI-written tests; owner review pending | 3.3 | Hand-written V2 core; mastery plan |
| I-09 | Medium | Verifier rebuilds the answer and checks a near-zero-base-rate error class | 5.5 | Replace with a non-destructive overlay |
| I-10 | Medium | Baselines: B0 weak, B1 handicapped by corpus gaps and inapplicable subtypes, 200K cap | 5.6 | Fair baselines in V2 evaluation |
| I-11 | Medium | Corpus gaps: statements missing from parsed Items for some filers; 10-Q text not embedded; strict parse 88.5% | 5.6, ADR-037 | Measure the statement gap; fix only if the reader path is built |
| I-12 | Medium | Uncached latency: narrative about 20 s, numeric about 3 s | 5.7 | Deterministic rendering on the numeric path; rest deferred |
| I-13 | Medium | Throughput root cause undiagnosed; T8a contaminated and not re-run | 5.7 | Optional diagnosis; correct the claim scope |
| I-14 | Medium | Client-supplied previous plan is placed in the planner prompt | ledger | Baseline fix: server-side state |
| I-15 | Low | Router cannot skip the planner for numeric questions | 5.8 | Drop from the roadmap |
| I-16 | Low | CI: mypy non-gating, no eval regression gate, branch rule bypassed | 4.1 R9 | Baseline fix |
| I-17 | Low | Freshness unmeasured, single box, teardown planned | 3.2 | Accept and state |
| I-18 | Low | Pre-registered decision rule poorly posed | 5.10 | New rule in the V2 pre-registration |
