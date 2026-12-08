# Dev log

Running narrative, newest entry last. Heavy decisions live in `docs/decisions.md` (ADRs); this file holds
the day-to-day calls and progress. Append one dated entry at the end of each working session.

## 2026-11-21 — M2 complete
- **Done:** the full S&P 500 corpus (13,239 filings) is fetched and parsed on AWS Glue into the real `curated` tables (2.86M chunks, equal to `curated.filings.n_chunks`, 0 orphans). `curated.companies.in_financebench` now populates (32 companies).
- **Fixed:** the 10-Q part-state and implied-`P1-1` section bugs (ADR-031), and the O(n²) merge delete in `merge_curated` (anti-join instead of `NOT IN`), which had timed the first re-parse out.
- **Result:** parse success 88.5% strict / 99.06% lenient, closed on the DoD "or documented" branch (residual in ADR-028/031); section accuracy 49/50 = 98% (n=50, in-sample).
- **Decisions:** stopped chasing the parse-success residual and documented it instead; relaxed the coverage gate to "no filing loses body text" (heading lines moved into `section_title`), recorded in ADR-031.
- **Next:** M3 (embeddings + serving store), on Glue or local fastembed, since EMR is Org-blocked.

## 2026-11-21/22 — M3 stage A: embedding job built, smoke-tested on Glue
- **Done:** contract-first commit (corpus_versions, manifest fields, previous_version/retention rules, cloud pgvector >= 0.8.0), ADR-032..036; pinned quantized-bge embedder + sha-verified S3 model staging; `embed_chunks` Glue job (30 integration tests on the real model); Glue rate sourced ($0.44/DPU-hour, `infra/pricing/glue.yaml`); model staged in S3, bundle deployed, `edgarqa-embed-chunks` created (terraform plan 1 add / 0 change / 0 destroy).
- **Found:** `terraform.tfvars` had no `smoke_databases`, so the first plan would have destroyed `corpus_smoke`; added it. A 2,000-chunk smoke on 4 G.1X: SUCCEEDED, 1,861 DPU-s = $0.2275, pip install fine on Python 3.11, cross-arch min cosine 0.9999994.
- **Decision pending:** the embedding stage is real inference (353 s for 4 tasks of 500 chunks, about 1.4 chunks/s/core on Glue vs 11.4 on the Mac), so embedding is far dearer than the $10 gate for the unserved 10-Q chunks (estimate $26-51). Sorting by length with batch 32 is 1.56x faster locally with the same vectors. Full run NOT started.
- **Next:** decide the 10-Q gate, then (optionally) a second small smoke with the batching fix, then the served-subset run; stages B-D after.

## 2026-11-22 — M3 stage A: scope decision, batching fix measured on Glue
- **Decided (Shekar):** 10-Q / 10-Q/A are not embedded (ADR-037); "complete" is judged over 10-K, 10-K/A and FinanceBench (1,097,376 chunks); the manifest records the exclusion (1,759,310 chunks).
- **Done:** length-sorted batches of 32 in the embedder and job; `--scope served` is the Glue default; per-partition worker diagnostics. Three more 2,000-chunk smokes in `corpus_smoke` (A, B, C; total smoke spend with the first one $0.61).
- **Measured on Glue (12 cores busy):** sorted batch 32 = 2.40 chunks/s/core, unsorted batch 32 = 2.02 (sorting alone 1.19x), the first smoke's unsorted batch 256 = 1.42 (but only 4 cores busy). The sorted-32 vectors match the batch-256 ones to cosine 0.99999994. Estimated served run at 19 executors: about $1.34 per 100k chunks, about $14.7, about 1.7 h of compute.
- **Failure (control only):** smoke A (unsorted batch 256 with 12 tasks) lost all executors ("containers exceeding thresholds"; the replacements were refused by the run's own 4-worker cap). Batch 256 does not fit 4 concurrent workers per executor; batch 32 ran clean at the same load. Not the served configuration.
- **Left as a hardware characteristic (not rabbit-holed):** a Glue core is about 7.4x slower than an M-series core at the same settings (2.40 vs 17.8 chunks/s). The Glue executors are Xeon Platinum 8259CL at 2.5 GHz with 4 vCPUs each, no VNNI flag visible; hyperthreading and the int8 path are both plausible, not separated.
- **Next:** wait for the go-ahead on the served run (4 waves of 300,000 at 20 workers), then B-D.

## 2026-11-22 — M3 stage A complete: served embeddings in lake.curated.chunk_embeddings
- **Done:** 4 waves (300k, 300k, 300k, 197,376) on 20 x G.1X into the real `lake.curated.chunk_embeddings`: all 20 workers allocated, every wave SUCCEEDED (about 32 min, 32 min, 33 min, 23 min).
- **DoD (Athena, same day):** 1,097,376 rows = 1,097,376 distinct ids = in-scope chunks, missing 0, dim 384 and array length 384 on every row, one model name, no NaN/inf, norms 0.99999996 to 1.00000004 (0 rows off by more than 1e-3), 15,915 embedded chunks with n_tokens <= 5 (ADR-035 predicted 15,915), 0 orphans, 0 out-of-scope vectors, 1,759,310 EDGAR 10-Q/10-Q/A chunks deliberately without a vector. A rerun on 2 workers selected and embedded 0 rows; the table kept 1,097,376 rows.
- **Measured T2b:** 39.99 DPU-hours = $17.59, $1.60 per 100k chunks, 9,150 chunks/min (whole runs, including startup). Estimate was about $15.7. Total embedding spend including smokes and the rerun: $18.23 (about 9% of the roughly $195 credits).
- **Open:** reconcile Cost Explorer `USE2-ETL-DPU-Hour` quantity for 2026-11-22 against the job-metrics sum (credits zero the dollar field). The `aws login` session kept expiring: exported credentials live 15 minutes (observed), so long unattended polling needs a fresh login.
- **Stopped before:** Stage B (export) and Stage C (EC2). Both need Shekar's approval.

## 2026-11-22/23 — M3 stages B, C, D: export, serving box, swap, retrieval bench
- **Done:** export corpus_version=1 (1,909,504 facts, 1,081,461 chunks, 12,321 companies; $0.50); EC2 box (Free plan refused `m7i.large`, so `m7i-flex.large`, Shekar's call); load 946 s, swap/rollback on real tables (41,103 reader queries, 0 errors); HNSW rebuilt at m=32/ef_construction=128; bench and report. Box stopped 2026-11-23 00:41 UTC.
- **Recall:** m=16/64 plateaued at 0.93 (ef 1000). m=32/128 reaches 0.9615 [0.942, 0.978] at ef_search 800 and 0.892 at 200. Truth was already on halfvec; a float32 check shows half precision costs about 0.5-1%, so the gap is HNSW approximation. Stopped raising m as instructed; default ef_search 800 (ADR-040). Decision on `vector(384)` and on quantized-vs-fp32 goes to M4.
- **Hybrid target missed:** p95 about 1 s at ef 800, dominated by the full-text leg; dense inside hybrid is also slower than standalone (my guess: page-cache eviction on 8 GiB, not isolated). Known cost, not fixed in M3. Numeric lookup p95 1.7 ms.
- **Mistakes caught on the way:** a non-deterministic bench sample gave one lucky 0.955; a 1.7 GB process beside Postgres slowed exact scans 16x (the halfvec check now frees its matrix first); report reconciliation figures were re-read from Cost Explorer instead of trusted from memory (November before credits $31.18, credits left $168.82).
- **Spend:** M3 total $19.36 ($18.73 Glue from job metrics, about $0.63 EC2/EBS/IPv4 estimated from list prices; EC2 not in Cost Explorer yet).
- **Next:** Shekar reviews ADR-040 and ADR-038, writes ADR-018. Serving box is stopped but `serving_db_enabled = true` remains in tfvars and the EBS volume bills about $4.80/month. M4.

## 2026-11-23 — M4 safe scope: LLM client, harness, catalog, judges, FinanceBench draft
- **Done ($0, no EC2):** `app/llm` client (structured outputs via `transform_schema`, caching, retries, accounting, stub/record/replay, batch rounds with saved batch ids); eval harness (`eval/run.py`, `report.py`, `stats.py`, `splits.py`, `schemas.py`, `systems.py`), `eval/metrics.py` stub for Shekar; three judges + kappa calibration; initial `metric_catalog.yaml` (23 metrics, concept-pure chains) + `catalog_review.py`; FinanceBench draft (150 rows, 189 evidence items, 469 gold chunk ids from the local warehouse's current Iceberg snapshot); pool A/B code (not run).
- **Decisions:** incumbent query path is quantized + BGE instruction (our wrapper adds it; ADR-033 still proposed); the re-embed trigger fires only on matched fp32-vs-quantized contrasts; errored questions count against the system; latency only from live/record; `Refusal` shape (reason/found/missing) fills a 4.3 gap, pending Shekar.
- **Not done:** the one-call schema probe (EDGARQA_ANTHROPIC_API_KEY not in the agent's shell; no call made).
- **Next (Shekar):** schema probe; confirm `Refusal`; tag-chain catalog review (needs the box) → EC2 start → numeric gen / narrative drafts / baseline / pool A/B / calibration labels.

## 2026-11-23 — M4 box session: FinanceBench chunk check, catalog packet, narrative drafts
- **Done:** schema probe green ($0.0000805); `Refusal` = reason/found/missing (ADR-041); baseline code (derive-and-cite default). Box started, read-only role `edgarqa_eval_ro` created by Shekar's script (password stays in `/opt/edgarqa/ro_pgpass` and `.env`), then: FinanceBench gold chunk ids vs served `chunks`: 423/423 unique ids (469 per-row) served at corpus_version 1, 0 missing, 0 rows lost an evidence page (`docs/m4/fb_chunk_check.json`); catalog tag-chain packet for 23 metrics with us-gaap labels/definitions from FSDS `raw.fsds_tag` (`docs/m4/catalog_review_packet.md`, labels in `docs/m4/fsds_tag_labels.json`; 2 deprecated tags filled by one Athena SELECT); 120 narrative drafts over 24 strata (8 SIC divisions x Items 1A/7/7A, 5 each), Sonnet 5.5 batch, 120/120 succeeded, cost $0.3233 vs $0.3967 estimate (`eval/sets/drafts/narrative_drafts.summary.json`); 50-slot unanswerable template. Box stopped afterwards.
- **Reviewer fixes:** drafts/template no longer overwritten on rerun (curated drafts never), `--out` confined to `drafts/`, no stub mode, cap checked against the worst case (every draft at max_tokens), batch errors keyed by chunk id, session-level read-only connections, FB page check counts sibling chunks, Athena results paginated.
- **Not done (blocked on Shekar):** numeric generation (needs `numeric_metrics_verified.txt`), draft promotion, baseline, pool A/B, calibration labels. Drop `edgarqa_eval_ro` when no longer needed.

## 2026-11-23 — M4 catalog review implemented (code only, $0, no box)
- **Done:**
  - Contracts first: 05 §4.2 gains the catalog fields `presentation_basis`, `only_if` and `fallback_result`. 05 §6 gains the numeric-row fields for tolerance, versions and provenance, all defaulted.
  - ADR-042 to ADR-045 written (status proposed): the six calls, the resolver, data-quality policies, paraphrase styles.
  - The catalog change is a patch for Shekar (`docs/m4/metric_catalog_proposed.patch`). The owned file is untouched.
  - New modules: `eval/gen/revenue_resolver.py`, `eval/gen/numeric_policy.py` and `eval/gen/make_numeric_set.py`. The generator includes a second-source check, seeded paraphrase and `--resolver-audit`. Tests use DuckDB fixtures, Hypothesis properties and one Testcontainers Postgres test.
- **Decisions:**
  - Every multi-tag metric is resolved or abstains, never first-wins. The resolver uses presentation, then the gross-profit identity.
  - The tolerance is 4 significant figures, plus 0.5 for amounts, half a cent per share and 0.05 percentage points for ratios. Reporting-scale inference was dropped: the review showed it loosened zero and round golds to ±500k.
  - Companyfacts must match exactly.
  - Presentation evidence is used only when every candidate's filing is in `fsds_pre`.
- **Reviewer catches fixed:**
  - empty `only_if` passing validation;
  - EPS second-source matches within 50 cents;
  - companyfacts JSON held in memory for every company;
  - a paraphrase guard fooled by "The …" and by possessives;
  - Decimal written through float;
  - unlogged growth abstentions;
  - "consolidated total" overclaims in the docs.
- **Waiting on Shekar:**
  - apply the catalog patch;
  - run `--resolver-audit` on the box and review it;
  - write `numeric_metrics_verified.txt`, holding revenue and its dependents until the audit;
  - implement `eval/metrics.py` with `max(tolerance_abs, tolerance_rel*|gold|)`;
  - edit M05 §3.4 and M04 §3.3/§3.7, which these ADRs supersede;
  - review ADR-042 to ADR-045.

## 2026-11-23 — M4 resolver audit (box start/stop, $0 API)
- **Run:** `make_numeric_set --resolver-audit 40`, read-only role on the serving box (corpus version not recorded by this run). Output: `eval/sets/drafts/revenue_resolver_audit.md`. No gold was generated and the allowlist is unchanged. Audit mode now reads only revenue, cost of revenue and gross-profit evidence.
- **Result** (per the file): 482 materially conflicting (cik, period) cases. The gross-profit identity resolved 48; 434 abstained (`conflicting_candidates`); presentation resolved 0. 40 cases were sampled.
- **Why presentation never decided** (in-session read-only diagnostic, 2026-11-23; not recorded in the audit file): the local `fsds_pre` covers only 2022Q1-2024Q1. 129 same-filing conflicts plus 7 cross-filing ones had full coverage, and in all 136 both revenue tags are presented on the income statement (component line vs total line). Presence cannot tell them apart.
- **Next (Shekar):** decide the revenue rule (e.g. `Revenues` as the total when both are presented, the pre line order, or the full lake `fsds_pre`) before revenue is allowlisted. Box stopped.

## 2026-11-24 — M4 gold promoted, metrics landed, baseline record pass (box 21:25Z–00:43Z)
- **Gold:** Shekar promoted `financebench.jsonl` (150) and `numeric_auto.jsonl` (240); `make check-gold` = 3 files match. Numeric is Path B (17 verified metrics, no revenue family, ratio bucket empty). Second-source check (`numeric_auto.summary.json`): 238 match / 2 unchecked / 0 mismatch; hand checks (30 paraphrase, 10 manual 10-K) are still Shekar's.
- **Code:** `eval/metrics.py` landed (Shekar's implementation, same as my draft) with 55 tests; 2166 tests pass, mypy strict clean on `app/engine app/llm eval/metrics.py`. Reviewer found a `decimal.Overflow` that would have aborted a paid run: `eval/run.py` now records `ArithmeticError` as a scoring error. Open for Shekar (his file): `numeric_correct` scores an unknown *gold* unit as wrong instead of raising; one E501 at `metrics.py:59`.
- **Baseline record pass** (`eval/results/2026-11-25T00-43-10Z_baseline-0.2.0_sonnet.json`, git 9c38017): batch mode, Sonnet 5.5 composer and judge, ef_search 800, top_k 8, `--split all`, 390 questions, 0 errors, 0 scoring errors, 0 failed batch requests. Cost from accounting: $2.2862 (composer $2.2513, judge $0.0349). Raw responses banked in `eval/cassettes/` (466 files incl. earlier longctx and paraphrase cassettes).
- **Results are not a headline:** splits don't exist, so these are all-rows numbers over gold the baseline was never tuned on, but the judge is uncalibrated (`judge_kappa` null) and there is no CI-backed comparison yet. Per the file: numeric accuracy 0.0458 (CI 0.0208–0.075; 222 of 240 refused, 11 of 18 answered correct); FinanceBench 0.24 (CI 0.173–0.307; refusal rate 0.693; 36 of 46 answered judged correct); recall@5 0.167, recall@10 and @20 both 0.207 (top_k is 8, so @10 and @20 cannot exceed @8).
- **Known gaps:** `corpus_version` is null in the results file (I did not pass `--corpus-version`; the version for that run is NOT MEASURED). TODO: make the harness read it from `corpus_state`. Replay reproduction of this run was not checked (it needs the DB for retrieval, and the box is stopped).
- **Long-context (30 sampled FinanceBench, no judge):** $6.8074 + $0.3806 probe, 27 answered, 3 over the cap. Cassettes are banked; judge pass not run.
- **Money:** API about $9.48 across the session (longctx $7.19 + baseline $2.29 + paraphrase $0.008). Box time 21:25:45Z to 00:43:32Z (about 3.3 h); dollars NOT MEASURED (flex rate unknown).
- **Box:** stop issued 00:43:32Z, tunnel closed.
- **Next:** Shekar's hand checks, narrative (50) and unanswerable (50), judge calibration labels, splits; then M5 engine against this baseline.

## 2026-11-25 — M4 follow-ups: corpus_version, calibration worksheet, metrics patch ($0, no box)
- **corpus_version:** `eval/run.py` now reads `corpus_state.live_version` from the DB before the run and writes it to the results JSON (`resolve_corpus_version`); an explicit `--corpus-version` that is not live is refused. Systems opt in with `reads_corpus` (baseline: true; longctx and stub record None). Tests monkeypatch only the one-line DB read. ADR-044 bullet added. The first baseline results file keeps `null` (not edited); its corpus version is NOT MEASURED for that run. After the run the live version is re-read and a change fails the run (exit 2, file still written).
- **Calibration worksheet:** `python -m eval.judges.calibrate template --all` (`make calibration-worksheet RESULTS=...`) wrote 46 blind rows, every answered FinanceBench row of the baseline run, to `eval/judges/drafts/calibration_worksheet.jsonl` (question, gold answer, baseline answer; no judge output). `eval/judges/calibration.jsonl` is untouched: Shekar labels and promotes. `make kappa RESULTS=<same run>` then computes Cohen's kappa against the judge's labels in that results file (`--allow-n`: n is 46, not the default 30), writing `eval/judges/kappa.json` and a disagreement report to `eval/judges/drafts/`. A smoke run on throwaway labels checked the plumbing only; that kappa is not a measurement.
- **metrics.py patch (Shekar's file, not applied):** `docs/m4/metrics_gold_unit.patch` makes `numeric_correct` raise ValueError on a gold unit outside USD/shares/USD-per-share/ratio (a scoring error, not "everyone wrong"), plus the E501 wrap. With the patch its tests pass (56) and the new test fails without it. Apply with `git apply docs/m4/metrics_gold_unit.patch`.

## 2026-11-25 — M4 close: gold promoted, splits, final box session
- **Gold:** narrative (50), unanswerable (50) and calibration labels (46) promoted by Shekar; `make check-gold` reports 6 files match (`a035a33`). ADR-042 to 045 accepted (`de5d14c`). `eval/sets/splits.json` (seed 13, 30% dev) promoted by Shekar; it is `.json`, so `check_gold` does not checksum it (open question to Shekar whether it should).
- **Box session** (start call 04:58:19Z, stop call 05:50:11Z, 51 min 52 s; box dollars NOT MEASURED). The SSM tunnel idles out after about 20 minutes, which dropped the DB connection during a batch and cost one row (`nar-001`); rerunning from the cassettes fixed it. Lesson: reopen the tunnel before any long batch round, or run retrieval for all rows before the wait.
- **Narrative + unanswerable baseline** (`eval/results/2026-11-25T05-46-32Z_baseline-0.2.0_sonnet.json`): narrative coverage 40.5% [28.0, 53.5] and contradiction 0.0%, both from the uncalibrated narrative judge; narrative recall@5/10/20 36/40/40%; unanswerable refusal 94.0% [86, 100]. API cost $0.8093 ($0.8084 for the first attempt, kept in `eval/results/superseded/`, plus $0.0009), inside the $0.7-0.9 estimate.
- **Replay reproduction:** numeric + FinanceBench dev (117) and test (273) replayed from the banked cassettes against the live DB: all 390 ids identical to the `00-43` run on `correct`, `refused`, `retrieved_top20` and `answer_markdown`. Closes the "replay not verified" gap. Cost $0.
- **report.py:** a harness-stamped kappa now carries the label provenance (n, rubric, judge, sha) and the run the labels came from, so replay rows no longer show NOT MEASURED cells. Test added. `mypy eval/report.py` has one older error (`k` typed int then float, line 195 before my change); not touched.
- **Still open (Shekar):** 30 paraphrase checks and 10 manual 10-K checks; 2 unchecked numeric rows (`num-0044`, `num-0181`); catalog patch and M05/M04 doc edits review; whether `splits.json` joins `CHECKSUMS`. Judge kappa 0.646 stays below 0.70 and the labels began from an AI draft: CLAUDE.md's "human-authored calibration labels" is the call to make.

## 2026-11-25 — M5 $0 build: contracts, owned-module tests, resolver, planner, retrieval, composer, engine
- **M4 closed** (`963a99b`): `check-gold` runs in CI; `splits.json` is not in `CHECKSUMS` (hook-protected, jsonl-only) but `tests/unit/eval/test_splits_pinned.py` regenerates it from seed 13 and fails on drift. The 30+10 hand checks and `num-0044`/`num-0181` are accepted open items (Shekar), to be done before M5 numbers freeze. Two pre-existing ruff import-order errors fixed so CI lint can pass.
- **Contract bug found and fixed (ADR-046):** `fact_id` is a signed xxhash64 and 179 of 360 `gold_fact_ids` are negative, but the `f:<digits>` grammar rejected a minus sign, so about half of all facts could not be cited. Grammar widened (signed ASCII, int64 range, no stray names); 05 §4.3 and §4.5 updated first. A `sql` provenance variant was deferred on purpose: it changes `Answer`'s JSON schema and so every cassette key (re-recording the baseline would cost real money); `tests/unit/engine/test_answer_expr.py` pins the schema sha.
- **Built (all $0, all tested on doubles of the LLM boundary only):** `app/engine/plan/{catalog,schema,planner}.py` (catalog model moved out of `eval/`), `entities/resolve_company.py`, `retrieval/{query,rerank}.py` + boosted RRF + multi-value filters, `compose/{composer,format,grounding}.py`, `engine.py` (async: compile and retrieve in parallel threads, separate connections, spans, batch re-entrant), `eval/{intent_accuracy,retrieval_ablation}.py`, report sections (paired engine-vs-baseline, composer Pareto, ablation: all print NOT MEASURED until a run exists), harness provenance gate, `make fetch-reranker`.
- **Shekar-owned, stubs + failing tests only:** `compile_plan` (95 integration tests on 156 real facts, 5 companies), `resolve_period` (191), `sql_guard.validate` (131, 30 malicious strings), catalog tag test (24, passing). 414 fail with `NotImplementedError` by design, 31 pass. The unit step of CI is red on this branch until he implements them.
- **Review caught (and fixed) real bugs:** the resolver's fuzzy stage resolved "Apple Hospitality REIT" to Apple and "Cooper Technologies" to Roper (a wrong CIK is worse than a miss: it is now typo-or-prefix only, with regression tests); a CIK written by the model was kept (now always discarded); three planner few-shots copied eval test questions into the prompt (replaced; a test now checks every shot against all four gold sets).
- **Second review caught (fixed):** the ablation crashed on 15 of 45 dev FinanceBench rows (quarterly and earnings doc names), its section-boost row could not differ from the row before it (no hint in the oracle plan), the engine never passed the tracked CIKs to a `rank`, an unsupported numeric half of a hybrid question was hidden from the composer, and the grounding check missed a growth rate tucked into a numeric claim's wording (it now checks the display string and every number in the claim text and in the prose). The provenance gate is engine-only and strict (prose with no claim and no refusal fails).
- **Decisions:** catalog stays at 25 metrics (Shekar); engine tag rule = ADR-043 minus presentation (not in serving) and minus `Revenues`-as-top-line (not re-audited): agree, then gross-profit identity, else abstain; no-period questions use the latest FY every named company has filed and say so.
- **Data findings to act on (not fixed here):** (1) the lake derives Q4 per-share amounts as FY − 9M (e.g. TI Q4 2022 diluted EPS) because FSDS records per-share facts as uom `USD` and the exclusion looks for a `/`; the compiler refuses them, the pipeline needs the fix (`fiscal_ref.py`, Shekar's). (2) Apple has no Q2 duration facts in `curated.facts`, only instants: possible pipeline gap. (3) Dollar Tree FY2021 shares has `is_restated = true` on a single collapsed row, which 05 §2.2 says cannot happen.
- **Open contract question:** `QueryPlan` has no field for a relative period ("last year", "most recent quarter"), so the planner leaves `periods` empty and the engine defaults to the latest FY. Adding `period_text` is a contract change (05 §4.1 first); `periods.py` tests exist for when it lands.
- **Deferred polish:** single-word brand mentions that are not typos or aliases ("Ford", "Cisco", "Schwab") miss and trigger a clarification; add aliases from the dev run's misses, not from test.
- **Not run, gated on spend:** box start, reranker download (`make fetch-reranker`), the intent-accuracy dev run, the retrieval ablation, every engine bench. No LLM call was made this session.
- **Next:** Shekar implements `compiler.py`, `periods.py`, `guard.py`, edits the few-shots, labels `router_test.jsonl`; then the gated runs (planner dev run first, cost to be stated before it starts).

## 2026-11-25 (later): owned cores and the flexible front door (M5 A–D)
- Shekar authorized Claude, under `EDGARQA_ALLOW_CORE_EDITS=1`, to implement `compiler.py`, `periods.py` and `sql_guard/guard.py` (ADR-047). The tests they were built against were also Claude's; Shekar's `/interview-me` review is pending.
- Added `QueryPlan.period_text`, a new planner prompt and 8 messy few-shots (awaiting sign-off), clarifying questions as refusals, and a text-only fallback for unmapped measures (ADR-048).
- Two reviewer-agent passes found real defects that every test passed, among them a 10-Q trailing-twelve-month figure served as a fiscal year, a missing revenue pair guard, a SQL guard bypass through Postgres attribute notation, and a period check one company could switch off. Fixed with regression tests; the second-pass fixes were not re-reviewed. One original spec test was changed (Insulet Q4 2021 now abstains).
- Open for Shekar: `Note` has no metric/unit; `NumericResult` has no base period; negative or tiny ratio denominators are computed (gold abstains); `inputs_verified` ignores the gold allow-list; the gold generator does not filter 10-Q twelve-month rows (198 of 341 gold fact ids not checked, `docs/m5/fy_form_check.json`); the harness provenance gate only checks for non-empty fields and grounding violations are not written to results.
- No spend, no box, no reranker download. Planner quality is NOT MEASURED. Next: few-shot sign-off, then the planner dev run.

## 2026-11-25 (pre-benchmark): three correctness fixes and a third review pass
- Harness: the engine-only gate now rejects a claim citing a fact id the compiler did not return, and a numeric claim with no fact ids. It checks ids, not expressions; the results format is unchanged.
- `gross_profit` fallback honors `inputs_verified`; with today's list it never fires. Margins over reported facts still divide by the (unlisted) resolved revenue. Coverage cost NOT MEASURED.
- Margins and growth abstain on negative denominators and sub-$1M dollar bases, as gold does; `NotFound.reason` gained `nonpositive_denominator` and `near_zero_denominator` (05 §4.5).
- A new reviewer pass found nothing in those three, and found two more guard routes to unbounded output plus gaps in the dropped-year check. Fixed with tests; those last fixes were not re-reviewed. Treat the guard's output size as unbounded.
- Incident: a reviewer's SQL stress probe in an uncapped throwaway Postgres probably got another project's container (`stream-aml-flink-taskmanager-1`) killed at 09:49 UTC (inferred from timing). Docker restarted it and it reports healthy; its Flink job was not checked. Throwaway containers need memory limits.
- No spend, no box, no reranker download.

## 2026-11-25 to 26: M5 measured runs
- On the serving box: gold 10-Q check (341/341 found, none affected), retrieval ablations, the engine on dev with both writers, a latency sample, the test split once, and metric coverage. Box stopped, confirmed 2026-11-26T02:25:57Z.
- Test: numeric 96.4% vs baseline 5.4%; FinanceBench 17.1% vs 23.8% (paired −6.7 pp, CI [−15.2, 1.9]). The FinanceBench half of the core DoD **fails**. On dev (Sonnet on both sides), 6 of 9 lost questions needed a calculation or unit conversion the writer may not do; test refusals were not analysed.
- At a 2048-token reply limit the Haiku writer was cut off (12 questions failed). Raised to 8192 (engine 0.6.1) and reran; the old file is in `superseded/`.
- Haiku is the engine's default writer (ADR-012, proposed): no accuracy gain shown for Sonnet at many times the cost.
- Found while checking the DoD: the SQL fallback was never connected; `ENGINE_SQL_FALLBACK` does nothing.
- API spend $1.5870 by the harness's accounting ($1.3882 dev, $0.1988 test); box dollars NOT MEASURED. Details: `docs/milestones/M05-report.md`.
- Next: Shekar decides whether to close M5 with the shortfall or open a FinanceBench dev round; reviews ADR-012; runs `/interview-me`. Follow-ups: retrieval setup with filters on (dev), a Haiku baseline for a like-for-like comparison, wire or drop the SQL fallback.
- **2026-11-26, M5 closed** under the completeness bar (Shekar): numeric passes (agreement with source, not independent accuracy), FinanceBench fails (17.1% vs 23.8%, over-refusal); this test result is the first and only look (`docs/milestones/M05-report.md`).

## 2026-11-26: M6 Gate 0, measured before building
- **Re-scoped before any build (Shekar):** measure first; then a thin verifier. Cut the sweep, adversarial set, 50-claim audit and extra ablation arms. Shekar writes `numeric.py`, `quotes.py` and `policy.py` (ADR-049).
- **Gate 0 result:** text claims 0/118 unsupported (Wilson [0.0, 3.2]%), 4/118 partial; numeric 0/102 unsupported. The pre-registered rule picks the **deterministic** verifier (no `entail.py`). Report: `docs/milestones/M06-gate0.md`.
- M5's grounding check on the same claims: every quote is in its passage; 25 text claims have a "number not in quote", 18 of them years only. A naive number rule in `quotes.py` would drop claims the (uncalibrated) judge supports.
- **Review before spending** found two ways to pay past the cap (a retried batch create; resume after a crash) and an acceptance check that could pass different claims. All fixed first.
- Cost: judge $0.2277 (cap $2), harness accounting. Box about four minutes, confirmed stopped 06:09:48Z; dollars NOT MEASURED.
- Open: the judge never said "unsupported" and had no known-wrong control. Post-M6 retrieval/routing item filed in `docs/backlog/`.
- **Next (Shekar):** review Gate 0; choose `numbers.py` ownership (A all, or B split precision/tolerance) at the Build gate; ADR-049 consequences.

## 2026-11-26: M6 build, deterministic verifier around Shekar's four modules
- **Build-gate decisions (Shekar):** Shekar owns all of `numbers.py`; no `entail.py`; a small hand-written adversarial set returns (ADR-049 amendment, with the semantic over-claiming limitation).
- **Built:** `verify/{models,evidence,render,pipeline}.py`, the `verify` stage (`--verifier`, default off; engine 0.7.0), the adversarial harness and the one dev ablation, both offline from the Gate 0 trace. `numbers`, `numeric`, `quotes`, `policy` are stubs with the spec in their docstrings and strict-xfail tests.
- **Adversarial rows reference a real dev claim** and state only the change, so no evidence is hand-written. A catch counts only if the unchanged claim passes, so dropping everything scores nothing.
- **Pipeline holds the policy to its contract:** a failed check cannot be kept, kept claims cannot be rewritten, a composer refusal stays one.
- **Review caught, fixed before commit:** a check returning all `n/a` counted as a pass (now a kept claim needs `pass` on all three checks of its kind); an adversarial row citing a passage the trace had not saved would have scored as a catch (now rejected); a dropped boundary row could read as catching a semantic error.
- **Open:** `docs/m6/spec-questions.md` (A-G, H0, H1 first; H0: a composer's refusal reason can still reach the user under D6). D4's scale rule would drop six judge-supported dev claims. `numbers.py` is not yet in the hook's protected list (needs approval).
- **Next (Shekar):** implement `numbers.py` first, then the other three; write `eval/sets/adversarial_claims.jsonl`, `make gold-checksums`; then `make verify-adversarial` and `make verify-ablation` ($0).

## 2026-11-26: M6 spec decisions pinned (no core edits)
- Added `numbers.py` to the hook's protected list and the owned lists.
- Shekar decided the open spec questions; the core suites now pin them (ADR-049, "Spec decisions"). Several earlier tests changed with them: relational direction wording is kept, text numbers match by digit sequence plus a declared scale, and a composer's refusal text is never shown.
- Five readings where decisions collided are recorded in ADR-049 (ratio units, swapped compare names, an exchange name in a must-keep claim, J against H0, G against two older tests).
- ADR-010 marked not needed. `docs/m6/adversarial-plan.md` suggests bases; the gold file is Shekar's to write.
- Review (by reading and dev-data checks, no tests run) found no two pinned tests that one implementation could not both satisfy, and added pins: "3M" is not three million, possessive company names, K's missing direction rule, G binding inside a quote, C before M.
- Not executed: the code in the new tests that runs after the first stub call. A dry run with dummy returns was denied and not retried.
- **Next (Shekar):** the open items in `docs/m6/spec-questions.md`, the adversarial rows, then `numbers.py` first.

## 2026-11-26: M6 test validation, second decision round, CI repaired
- **Tests validated against wrong implementations** (scratch copy only; core files untouched): accept-all and reject-all. Seven core tests passed a wrong stub and were fixed; after the new pins no core test passes both, and each test passing accept-all expects a claim to be kept.
- **Second decision round** (ADR-049): values not digits (rounding supported again), scale only from the same passage, signed tokens, missing unit fails closed, comparisons follow the first-named company, company names checked on numeric claims only.
- **H0 in the pipeline:** the policy is given neither the composer's `answer_markdown` nor its refusal wording. (Review caught that the markdown, where the composer also words refusals, was still passed.)
- **A conflict in the new pins** (caught in review): `fb-01328 c2` could not both pass and obey the declared-scale rule. Resolved toward the newer rule, for Shekar to confirm.
- **CI had been failing** on every push of this branch and of `feat/m5-query-engine`: a stale local ruff cache hid six import-order errors, the dev-trace helpers read the gitignored tracked-CIK file, and CI installed only the `dev` dependency group. All fixed; `make lint` now runs without the cache and CI syncs all groups. `sqlalchemy` is still declared nowhere (it arrives with `ml`). Earlier "all checks pass" reports were local only.

## 2026-12-05: Sprint A (engine fixes and the eval generator), no box, $0
- **Plan changed under me:** `08_fast_finish.md` was rewritten mid-session to full scope; `05b` (the lite set) was withdrawn and never committed. The pre-registration is `05_eval_design.md` as of 226deee, pinned (sha and content hash) in `eval/gen/analyst_v2_prereg.json`.
- **A0:** verifier cores committed as WIP on `feat/m6-verifier`; `main` fast-forwarded and pushed (GitHub warned that the required check "lint-and-test" had not run on the push; the push was accepted). The SQL-fallback claim is gone from rule 6 and three docstrings; ADR-050 says the verifier is off until Sprint V and comes back in this release.
- **A1 (ADR-051):** `Answer.caveats`; correct/wrong/abstained; any answer with a claim is judged on content in every run (judge rubric v3, so judge kappa is `NOT MEASURED` until Shekar relabels); old scoring kept as `accuracy_legacy`; `eval/rejudge.py` for old files only (numeric rows cannot be re-scored: files store no claims).
- **A2 (ADR-052):** calc claims (scale parsing is the hazard, tested hard), `**` in the expression grammar for CAGR, compiler `ratio`/`average`/`cagr`/`change`, labelled text fallback (amends ADR-048), stated defaults as caveats added by code. Reversed the earlier DECISION in `test_periods.py` that "last N years" asks (flagged in the ADR).
- **A3 (ADR-053):** year as a bonus, filing-scoped wide context (60k-token cap), top-k 24, shown ids recorded, `recall_in_context`.
- **A4 (ADR-054):** 29 unreviewed catalog metrics and `average_of`; the tag evidence regenerated locally (all 35 tags exist); Shekar's catalog meta-tests adapted (a sum may not mix an instant and a duration, a division may).
- **A5/A6 (ADR-053, ADR-056):** `engine_nosql|nocalc|nowide`, `--year-filter`, `b0`, `b1` and `NotApplicable`.
- **Decisions taken on my own reading, flagged:** system errors count as abstained in the state rates (no claim was made) but still not correct; on `unanswerable`, abstained is the desired state; narrative has no correct flag so only its abstain rate exists; the engine's period note stays in the prompt and a plain-sentence caveat is added by code; no planner few-shot was added for the new operations (instruction text only) to keep the pre-registration clean.
- **TODO (not polish-blocking):** `ratio` metrics display as percentages (a current ratio of 1.97125 reads 197.1%; days sales outstanding reads as a percentage); the year-bonus offsets {0, 1} do not cover "FY2023 guidance in the FY2022 filing"; the verifier does not know `calc` claims or `**` (Sprint V); `catalog_review` for the 29 new metrics needs the box.
- **Review fixes (reviewer subagent on A0 to A6):** the calc scale check no longer accepts "units" for a table cell (only per-share evidence, or a dollar figure in prose with no table); inline-scale and sign matching use whole-number boundaries; a calc refuses a zero or negative divisor; the text fallback is not offered after a principled compiler abstention; caveats are screened for unsupported numbers; restated prior-year ends in an average are noted; narrative abstain rate fixed (it was always 1.0); `rejudge` maps a judge "refused" to abstained; the legacy flag on `unanswerable` is the refusal object only; `--top-k` defaults to 8 for the recorded `baseline` only; wide context is annual-only.
- **A7 (ADR-055):** the `analyst_v2` generator (families A to G, router pool, scorers, promote support), built by a subagent and unit-tested on stub data only; **not run**. Two review rounds changed: promotion is bound to the drafts by hash, needs at least 30 sampled rows and 28 agrees, and refuses a run with the second-source check off; B1 and F4 skip restated bases; the company-disjoint split is connected over every company an item names; prose scorers (D2 order, D1/D3 winner, C variants, B2) were tightened against false positives; `make check-gold` and `eval.run` verify a promoted set's own CHECKSUMS; results record `analyst_set` (promoted or drafts). Family G is not runnable by the harness. The edit-blocking hook does not cover `eval/sets/analyst_v2/` or the pre-registration pin (Shekar's call).
- **Open for Shekar:** the "last N years" reversal (ADR-052); the 29 unreviewed catalog metrics (ADR-054); rubric v3 means judge kappa is NOT MEASURED; B1 is told which filing to read.

## 2026-12-05 (later): Sprint V follow-ups and the verifier reshape (ADR-057), no box, $0
- **V0:** display units (current ratio `1.97x`, DSO `45.3 days`, calc `display_unit`); family G runs turn by turn through `engine.answer(question, cfg, previous=PreviousTurn(...))`, B0 gets the naive multi-turn treatment, B1 not applicable; D2/B2/D1/D3 scored from claim values before prose with `detail.method` per row; F1 candidates dropped when a face-statement line labels the item (5 F1 rows added to `review_numeric.md`); year bonus offset -1 for forward-looking questions; hook protects `eval/sets/analyst_v2/*` and the pre-registration pin; judge rubric v3 recalibration step written, **not run**.
- **Verifier:** two checks (re-execute numeric and calc claims; quote in chunk), no sufficiency policy, no number-in-quote rule, a failed check drops that claim and adds a caveat. Calc claims are re-run over live facts and shown passages.
- **Acceptance (offline ablation, `ablation_dev_v2.json`):** numeric 72 of 72 (was 69), no answerable question newly refused (was four). Getting there needed two fixes to check 1 (text with no number but a recomputed display; a missing unit label when the display names it), both found on the dev claims; the second reverses a pinned decision of Shekar's (D), flagged in ADR-057.
- **Injected-error set:** mechanical, seed 13, draft; rates in `injected_dev.json`. Treat as an upper bound (self-built mutations); 20-row review sheet for Shekar.
- **Decisions on my own reading:** `number_in_text` stays for numeric and calc claims, removed for text; `metadata_match` stays in both checks (needed to catch wrong year, company and metric); all claims dropped gives a template refusal; calc claims synthesized from the dev trace's real facts and passages because the trace has none.
- **Track P** (API, UI, deploy) runs in a worktree on `feat/api-ui`; reported separately.
- **Next:** Sprint R (router) and Track I; Sprint B records the first real calc claims and refreshes the injected set from the new dev run; stale cassettes: every composer and planner-with-follow-up call (schema pin and prompt moved).
- **Review (subagent, read-only) on 13b86ca..HEAD, acted on:** a calc text could carry any extra number, year, company or a unit label contradicting its inputs (fixed in check 1); a number-less text plus display skipped the direction check (fixed); the family G runner took the previous plan from the engine's text-keyed diagnostics (now captured on the outcome), `--sample` could draw a follow-up without its first turn (now samples conversations), a turn after a not-applicable turn hung in pending (now not applicable); composer caveats that repeat a dropped claim are removed; the injected set's controls were drawn only from kept claims and nothing injected text-level errors (redrawn; `text_number_invented` is the known limit and is missed). Not changed: `analyst_scorers._claim_values` does not check that a claim is about the ranked metric (known limit; the scorers were edited against stub data only, no analyst_v2 dev result had been seen, so no score was adjusted after looking).

## 2026-12-05 — Track P: M8 API and M9 UI/deploy (branch feat/api-ui, lane 2)
- **Done:** the API under `app/api/` (invite codes and keys as HMAC hashes, token bucket, tenant daily cap, $3 spend guard, answer cache and single-flight, RFC 9457 errors, edge middleware, `/v1/ask`, feedback, health, citation lookups, stateless follow-ups through `PreviousTurn`); one-page UI served by the API; `make llm-spend latency-report usage-report invite-codes`; k6 scripts and a results parser; Terraform (hardened box, CloudFront, API repository, secrets, OIDC deploy role); the tag-to-deploy workflow with rollback and the intentional bad deploy; `docs/runbook.md`, `docs/alpha_checklist.md`, M08 and M09 rewritten to what was built. `terraform plan` against the real state: 16 to add, 3 in place, 0 destroyed. Nothing applied, deployed or load-tested.
- **Decided:** Postgres instead of Redis (ADR-070); one static page instead of Next.js (ADR-071); CloudFront with a prefix-list security group and a secret header, x86 image, deploy over SSM (ADR-072). A server-side stub LLM that runs the real pipeline with the model calls and the reranker stubbed, behind an admin header, for the load runs.
- **Found:** the real plan wanted to replace the stopped box (`associate_public_ip_address` reads false while stopped); fixed with `ignore_changes`. The reviewer subagent found a fail-open origin check, quotas burned by refused requests, an unthrottled citation lookup and a pool race; fixed with tests. 2 tests in `tests/unit/eval/` fail and 33 embedding tests error in this worktree for reasons outside this work (see the M08 doc).
- **Next:** Shekar applies Terraform and sets the Anthropic key (runbook section 1); Sprint C deploys and runs the bad deploy; Track L runs k6 from CloudShell; 05 needs the contract requests of M08 section 9.

## 2026-12-05 (Sprint R): the learned router, built and tested on stub data, nothing measured (ADR-074)
- **Done:** `ml/router/` (pool and out-of-scope draws with an overlap stop, group split and near-duplicate drop, majority / logistic regression / gradient boosting, temperature scaling and ECE, ONNX export with an equivalence test, MLflow file store, planner-label job in batch mode behind a cost gate, tau sweep with a pre-written knee rule) and `app/engine/router/` (ONNX classifier, cascade, narrative rules). The engine takes `onnx+llm@<tau>` (off by default, byte-identical): `out_of_scope` refuses with no LLM call, `narrative` is rule-planned when company and years are placeable, `numeric` skips retrieval and uses the Haiku composer; a `route` span records source and confidence. `eval.run --router` and the per-question `route_source` / `route_conf` keys follow 05.
- **Decided:** the label is the planner's own `intent` (distillation) so no hand labels block the build; the held-out split is pool groups with planner labels and is labelled inflated; follow-up turns are not routed; HistGradientBoosting is out (skl2onnx cannot export it). `cascade.py` and `model_fns.py` (Shekar-owned) were implemented because the Sprint R prompt approved it explicitly; Shekar should review them as his.
- **Not measured:** macro-F1, ECE, p99 routing latency, local share, T12. The stub run proves plumbing only (ONNX vs scikit-learn max abs difference is in the stub report, not a result).
- **Next:** Sprint B (box, `analyst_v2` generator writes `router_pool.jsonl`, `make router-label CONFIRM=1`, `make router-train SEED=13`), then Sprint C (tau sweep on dev, choose tau, ADR).

## 2026-12-05 (Sprint B, steps 1 to 4 only): dev re-record, box on 17:59 to 19:56 UTC, $1.95 of API
- **Done:** box up and checked (corpus version 1, same counts as the export); rejudge of the two old files and rubric v3 calibration (draft; kappa 0.685 vs the recorded 0.646); B0, B1 (`longctx`, Haiku), engine, engine+verifier and `engine_nowide` on dev; stale cassettes re-recorded by those runs; `dev_audit.py` per bucket; dev trace refreshed and the injected-error set rebuilt. Report: `docs/review/09_dev_results.md`. Box stopped and confirmed.
- **Held on purpose:** steps 5 to 8 (the `analyst_v2` generator, router labels and training, review files) because `author_written.txt` does not exist; Shekar chose "run 1 to 4, then stop". Unspent: $2.50 generator, $1 router.
- **Found (INVALID, see the part 2 entry below: unfilled `{cN}` placeholders were scored):** FinanceBench dev wrong rate went 0.244 to 0.467 (old engine re-scored vs new) while abstentions halved; gold page in the writer's context is 17 of 32, not the 24 of 30 ADR-053 hoped for; the verifier refuses 4 correct numeric answers (`metadata_match`, "a direction word contradicts the sign of the figure"), against the 72 of 72 in `ablation_dev_v2.json`, which was measured on the older trace; B1 lost 4 rows to `max_tokens` and 7 to the 200k cap.
- **Tooling fixes (no engine change):** `dev_audit.py` flags; injected-set mutators for one-input calc claims and `{cN}` placeholder text; tests pinned to the old trace now read a frozen copy. Gotcha: the shell has `AWS_REGION=us-east-1`, which the SCP denies for EC2; use us-east-2.
- **Next:** write `author_written.txt` (or say go without it), then steps 5 to 8; Sprint C after Shekar's reviews.

## 2026-12-05 (Sprint B part 2): placeholder bug fixed, dev reruns, generator and router run, box stopped
- **Found and fixed:** the composer's `{cN}` placeholders were only filled for calc claims, so the judge scored `answer_markdown` with literal placeholders (11 of 21 wrong FinanceBench rows, 0 of 12 correct). `app/engine/compose/fill.py` fills every claim kind, verifier on or off, and the API's response assembly has the same guard; an unfillable placeholder is removed with its claim and a caveat. The first version's engine numbers in 09 are marked INVALID, not deleted.
- **Corrected dev numbers:** engine FinanceBench 20 correct / 13 wrong / 12 abstained of 45 (was 12 / 21 / 12); with verifier 15 / 14 / 16; `engine_nowide` 18 / 17 / 10; B0 13 / 6 / 26; B1 30 / 6 / 9 with 7 `DocumentTooLarge`. The "wrong rate doubled" claim is withdrawn. The verifier still lowers FinanceBench correct (20 to 15).
- **Done:** B0 and B1 `BatchGaveUp` rows rerun with an 8,192 cap (`--retry-failed`); `analyst_v2` generator run with 0 hand-written items (598 of 620 questions; B3 18 of 40, G 30 of 40; several quotas missed, listed in 09 section 9); router pool overlap check (no exact overlap, 1 near-duplicate at 0.83); 3,088 labels; router trained (logreg, test macro-F1 0.648 against a majority floor of 0.094; out-of-scope recall 0.239; inflated by construction); promote path for the injected-error set added to `promote_gold.py`; injected set rebuilt (229 of 229, in-plan 26 of 26, 3 of 60 false flags).
- **Decided:** the label estimate had priced the job as one request (printed $3.31, real $0.66); fixed in `label_job.py`. The fill runs before the verifier, so the verifier now sees figures in text: `ablation_dev_v2.json`'s "72 of 72" was measured on placeholder text and must not be quoted as today's behaviour.
- **Cost:** about $0.64 of cassettes written in part 2 (harness accounting); box stopped at 22:01 and 22:06 UTC.
- **Next:** Shekar's reviews (`review_text.md`, `review_numeric.md`, `adversarial_review.md`, judge relabel list), then Sprint C: the problems listed in 09 section 13, the flaky rollback test, tau sweep.

## 2026-12-05 — Track I: M10 incremental ingestion (branch feat/ingest, lane 2)
- **Done:** `pipelines/ingest/` (discover, process_filing, drain, merge, companyfacts, handlers, freshness, lake, storage, staging, Spark-compatible hashes), the loader `serving/load/incremental.py` with a systemd unit, `ingest_log`, the Terraform module `infra/terraform/modules/ingest` wired into `envs/dev`, the arm64 Lambda image (`infra/ingest`, `scripts/ingest_image.sh`; built and smoke-tested locally, not pushed), contract section 3.1 in 05, M10 rewritten to what was built, ADR-080 to ADR-083. `make test` 4296 passed, 30 skipped (with `EDGARQA_EMBED_MODEL_DIR` pointing at the model in the main checkout); `make lint` and `make check-gold` green; ingest tests: 61 unit, 11 against Postgres 17 + pgvector, 1 Spark hash differential. `terraform validate` and `terraform test` (7 runs) pass; `terraform plan` against the real state: 50 to add (34 are this module), 3 in place, 0 destroyed. Nothing applied, pushed to ECR or run against the live SEC.
- **Decided:** Step Functions and Scheduler instead of MWAA (ADR-080); one writer, delete-then-append per table (ADR-081); per-company companyfacts recomputation with the M1 reference and a Python port of Spark's `xxhash64` (ADR-082); the loader purges `api_cache` rather than changing `app/api` (ADR-083). Workers run at 2 req/s each (not 4) because the phase functions and the probe overlap them: 4.0 + 3.0 + 0.5 = 7.5 of the 8 req/s budget.
- **Found:** the idempotency test caught a real bug (a rerun re-appended facts it had not deleted); `pyiceberg` needs the `pyiceberg-core` extra for partitioned writes (pyproject and lock changed); the lake's delete warns when nothing matches (silenced, it is the normal first run); S3 keys cannot end in `/` for the Store (delta prefixes strip it).
- **NOT MEASURED:** T10 freshness (no deployed run), when `master.D.idx` first returns 200 (the probe has not run), cost of the path, behaviour of HNSW inserts under read load, how often `facts_missing` happens.
- **Review (reviewer subagent on the branch):** found the rate sum was wrong (11.5 req/s possible), a rerun counting an old failure as done, T10 crediting empty facts deltas, a missing S3 list permission on the box role, delete filters that could leave duplicates across fiscal-year partitions, a DLQ peek that could miss messages, and `first_seen` written by catch-up runs; all fixed or documented (ADR-080, 081, 082), with tests.
- **Open:** deploy and the five-day window; weekly compaction and snapshot expiry; a lifecycle rule for `ingest/staging/`; a revisit pass for `facts_missing`; Shekar's review of the `app/api` follow-up in ADR-083.

## 2026-12-05 (Sprint C, part 1): bug fixes on dev, box 22:33 to 23:40 UTC
- Fixed: the flaky rollback test (the fake docker did not drain stdin, SIGPIPE under pipefail; 3/60 to 0/60 failures); the calc double scale behind fb-02608 and fb-04784 (ADR-085, matrix test over operations and display units); three verifier false drops (`**`, prior-year balance in average metrics, calc inputs missing from the saved trace). Injected set rescored: 229/229, 0/60 controls flagged.
- Left as policy (described in `docs/review/10_sprint_c_part1.md`): fb-04417, fb-01858, fb-00685 need a convention or a metric, not a default; "percentage points" wording; fb-00499 and fb-01346 in the verifier arm are not diagnosed.
- Retrieval audit: 18 of 32 in context once EDGAR copies count (17 before); the match rule is a judgement.
- Router: balanced train/val by class (ADR-086). OOS recall 0.239 to 0.500, but ECE 0.026 to 0.160: a regression for part 2. Latency with the embedding 5.0 ms p50 on this laptop.
- feat/ingest merged; daily schedule ENABLED from the first apply at 06:00 UTC (ADR-084), hour not measured, no apply.
- The injected-error generator tests now read a pinned copy of the Sprint B trace, because the recaptured trace changes which rows the generator draws and the committed rows are under hand review.
- Next: part 2 tuning after analyst_v2 dev; Shekar's reviews. Box stopped and confirmed (`docs/review/box_sessions.json`), dollars NOT MEASURED.

## 2026-12-06 (Sprint C, part 1.5): own year labels, review tooling, display bugs, one rerun; the rule is still not met
- **Done:** a year label is the company's own (ADR-087): 22 of 496 companies name years by the year they end in, read from 10-K DEI (2,447 filings), engine, composer, verifier year check and the analyst_v2 generator all use it; 42 of 568 numeric drafts changed, ids and order identical; `review_numeric.md` regenerated (same 30+5 rows, 3 differ, every verdict pending, own label and 10-K cover date on each row); 4 family E questions listed in `fy_affected_text.md` (E not edited). Display bugs ("0.2% percentage points", margin change as points, "billion million") fixed with tests. `adversarial_review.md` now shows each cited fact and passage; `make calibration-relabel` writes a draft labeled file and prints the promote and kappa commands.
- **Decided:** composer rule 6 refuses when the material lacks what was asked (ADR-088, written before measuring); a hyphen-joined period length is a label to the number check (ADR-089, fb-03718); the generator draws on the old key text and swaps only affected slots, so unaffected rows do not move.
- **Result:** FinanceBench dev engine 16 correct / 8 wrong / 21 abstained (was 22 / 11 / 12); B0 is 13 / 6 / 26. **The pre-registered rule still fails** (wrong 8 > 6) and correct fell by 6 (paired -0.133, CI -0.244 to -0.022): ADR-088's revisit trigger is met on FinanceBench; I did not revert it (git revert 2d740cd restores the old prompt and cassettes). Retrieval in context 16 of 32 (target about 24): nothing changed in retrieval; for 10 of the 15 misses the page is not in the corpus.
- **Cost:** API $0.2189 from results files plus an unmeasured paraphrase batch (at most about $0.11 by the printed worst cases); box 00:21 to 02:47 UTC (about 2.43 hours), dollars NOT MEASURED. `make tf-plan`: 50 add / 3 change / 0 destroy, about $0.13/day always-on by list prices, nothing applied.
- **Next:** Shekar's reviews (numeric sheet, text sheet and `fy_affected_text.md`, adversarial sheet, relabel); decide ADR-088 (keep, revert, or try "absence of the item is an answer"); ingest the missing FinanceBench pages; per-company periods in the plan (contract change) for mixed-convention questions; delete the two untracked scratch dirs under `eval/sets/drafts/` (`analyst_v2_fy_staging`, `zz_new`).

## 2026-12-06 (Sprint C, part 1.5b): retrieval diagnosis corrected, scoped lists, ADR-088 reverted, legacy relabel sheet
- **Done:** ADR-088 composer rule reverted (only composer + its test; ADR marked reverted). The part 1.5 retrieval diagnosis ("not in the corpus in any form, so ingestion") was wrong: all 16 missed gold pages are in `chunks`, embedded, with the right cik; they rank 52 or lower inside the company's chunks (12 rows), or sit past the head of 30 (3), or the plan had no period (1). Cause table in `docs/review/11_sprint_c_part1_5.md`, data in `eval/results/sprint_c_part1_5/retrieval_gold_audit.json`.
- **Decided:** ADR-091, written before the rerun: when the plan has a company and a fiscal period, also retrieve lexical + dense lists scoped to that company, the plan's years (+ the year bonus's offsets) and each source, fused in the same RRF. `engine_noscope` is the ablation; the hard year filter gets no scoped lists.
- **Result (one rerun, no iteration):** FinanceBench dev engine 24 / 13 / 8 (part 1.5: 16 / 8 / 21; part 1: 22 / 11 / 12; B0 13 / 6 / 26; B1 30 / 6 / 9); gold page in context 19 of 32 (target about 24, not reached). Pre-registered rule fails in both arms (wrong 13 and 14 against B0's 6). Numeric dev 68 / 2 / 2. `eval/results/sprint_c_part1_5b/compare.json`.
- **Legacy gold labels:** `eval/sets/drafts/legacy_fy_relabel_review.md` (14 items, all pending) and a promote path (`make promote-legacy-relabel VERIFIED_BY=...`), which Shekar runs; nothing written to gold.
- **Review fixes:** promote refuses an edited or truncated sheet; `accept` needs the generated text; the log appends. Report statements that did not trace were corrected or sourced.
- **Cost:** API $0.1089 (engine $0.0866, verifier arm $0.0223); box 03:01 to 03:58 UTC (about 0.95 hours), dollars NOT MEASURED, confirmed stopped.
- **Next:** Shekar's reviews and the legacy decisions; part 2 decides between the engine and `engine_noscope` on held-out rows; the 13 rows that still miss need the in-scope rank (NOT MEASURED); tenant filter before uploads.

## 2026-12-06 (Sprint C part 2a: ship it)

- **Deploy:** `v0.1.0` (6b5b782) is live behind CloudFront (`d32m8s2vnowo3s.cloudfront.net`). First attempt failed at the OIDC assume: the repo uses GitHub's immutable subject claim. Fixed with an `oidc_subject_prefix` variable (only the prefix is trusted, not added to the by-name form), a mocked `terraform test`, apply 3 by Shekar, rerun passed.
- **Bad deploy:** the intentional bad image failed its health check and rolled back; workflow 118 s, about 62 s of 504s through CloudFront (2 s probe grid). `eval/results/sprint_c_part2a/`.
- **Smoke:** ratio, trend, reranker text ask, labelled text fallback, refusal and both click-through endpoints all worked; five asks cost $0.1227. Ten invite codes printed, none sent.
- **Ingestion first run (06:00:14Z) failed in 3 s:** `reference/tracked_ciks.csv` was never uploaded (runbook step skipped). Separately the probe Lambda gets 403 from SEC while the same client from the laptop gets 200; cause NOT MEASURED. Not fixed: upload is a mutating call, the 403 needs a decision (NAT is off the list).
- **Next:** upload the CSV, decide the SEC egress, confirm the SNS mail; part 2b decides scope, verifier, tau. Box left on.

## 2026-12-06 (generator fix from the numeric review, ADR-092)

- **Root cause:** cross-company comparisons took whichever line carried a tag (Coca-Cola's current maturities without its loans and notes payable; Gallagher's clean-coal cost line as "cost of revenue"). New rule: only a company's total counts (`eval/gen/analyst/totals.py`, `audit.py`, `rebuild.py`); current debt is defined in the family D questions.
- **Result:** 24 of 230 C and D rows change (C 8, D 16), the rest and every other family are byte-identical; sheet rows 14, 15, 28, 29 back to pending, 26 verdicts kept. Details in `docs/review/13_totals_audit.md`.
- **Judgment calls (logged, not proven):** the 5% cost screen, the second-cost-line rule and the label words. Widening them stopped when the replacements for row 28 were totals (Equinix).
- **Not done:** A, B, E, F, G are not audited (10 rows rest on a refused or corrected fact); the engine catalog has the same narrow definitions (report only).
- **Next:** Shekar re-reviews the four pending rows, decides on the unaudited families and on the catalog.

## 2026-12-06 (morning batch: ingestion 403 diagnosis, the 10 unaudited rows; ADR-093)

- **Ingestion:** `tracked_ciks.csv` uploaded (15,774 bytes). The SEC 403 was not an egress block: all logged probe requests (22 at the time of reading, every one 403) were for a Saturday or a Sunday, and SEC answers a missing daily index with an S3 `AccessDenied` 403, not a 404. The box got 200 for Friday and the same 403 for Saturday. One manual execution (days 12-01 to 12-04) SUCCEEDED: 13 filings merged, 0 failed (`eval/results/sprint_c_part2b/ingest_manual_execution.json`).
- **Fix:** `fetch_index` treats the S3 AccessDenied body as "no index" (ADR-093, tests first). The Lambdas run it only after Shekar applies the new image tag; I pushed the image and printed the plan, I did not apply.
- **Unaudited rows:** ADR-092 now applied to A, B, F and G through the exposure script: 8 rows changed (A4-003, B1-007, B1-017, F4-011, G-009, G-014, G-020, G-030); E1-011 and E1-034 are listed for the text review, not edited. `review_numeric.md` keeps every verdict; only its header hashes changed.
- **Judgment call:** A, B, F, G rows are touched only when they cite a stale fact (not by rebuilding all of them): a first attempt that looked every pick up by uid replaced G-015, G-024 and F3-002 for no reason (peer sets reshuffle; the corpus had grown), so it was dropped.
- **Next:** Shekar applies `ingest_image_tag`, confirms the Monday 06:00Z run; the serving-loads queue (15 messages) and the 0 embeddings on 12-01 and 12-02 are not diagnosed.

## 2026-12-06 (ingestion verified end to end)

- All six Lambdas run `5956030a4474`. The serving-loads queue held its 15 messages because the incremental loader was never installed on the box; installing it found two bugs (`ProtectHome=true` hid the venv's python; the bundle lacked `ingest_log.py`), both fixed with tests (f06a0db, 8d4e98a). Queue now 0, DLQ 0, 13 of 13 filings `searchable`.
- One ask through CloudFront about the Hormel 10-K filed 12-03 (ingested by the manual run): narrative route, every citation a chunk of the new accession, $0.0778, 20.3 s. Smoke key revoked.
- 0 embeddings on 12-01 and 12-02: those days had only 10-Qs; ADR-037 embeds 10-Ks only. Not a bug.
- Slip: my first invite parse picked the tenant name instead of the code, leaving one unused invite; it was expired. Next: nothing open on ingestion except the Monday 06:00Z scheduled run (not yet observed).

## 2026-12-07 (Sprint C part 2b: dev runs, three decisions, v0.2.0)

- **Gold and attribution:** `check-gold` clean; ADR-094 records who checked what (family E, the injected set, 14 legacy labels, 12 judge relabels, 4 numeric rows were Claude's, 31 numeric rows Shekar's). Judge kappa reported both ways: 0.685 (labels as of `453621c`) and 0.776 (HEAD; one label, fb-01328, changed by Claude).
- **Dev runs:** analyst_v2 dev and FinanceBench dev for B0, B1, engine, engine+verifier, noscope, nocalc, nosql. Engine 135 of 199 analyst_v2 items correct against B0's 16; largest losses are family B (one operation per plan, contract change) and D1 (signed gap). Pre-registered FinanceBench rule still fails (24 / 13 against B0's 13 / 6); no engine change was made in the fix round (ADR-098).
- **Decisions:** scope stays on (ADR-095), verifier stays off (ADR-096; the render, not the checks, costs correct answers), tau 0.7 recorded and the router stays off (ADR-097; not in the serving path, accuracy difference 0.000).
- **Harness fixes found on dev:** batch rounds 6 to 12 (G turns), scorer missed "Domino's"; all arms rescored in replay at $0.
- **Shipped:** `main` fast-forwarded, tag `v0.2.0`, deploy run 47739864635 green, smoke through CloudFront (numeric, text, refusal, Hormel chunk click-through all 200), smoke key revoked, tester-11 to tester-20 created.
- **Mistake:** a `longctx` run without `--composer haiku` cost $5.19; the results files total about $7.54 against the $5 allowance. Quarantined in `eval/results/superseded/`.
- **Next:** family B contract change (Shekar), the 06:00Z ingestion check, Sprint U.

## 2026-12-07 (Track L, `{rN}` hotfix, v0.2.1, load runs)

- **Done:** spend cap 5.00 and rate limit 15/60 on the box (ADR-101); T1/T2/T2b from recorded Glue runs (ADR-099); README and demo drafts, fresh-clone test; `{rN}` hotfix (ADR-100, found after seeing dev results, scorer rule included, 15 arms replayed at $0, no question changed state); v0.2.1 tagged and deployed (run 47759755910), smoke through CloudFront incl. av2-A1-002; T8 and T7 parsed, `make latency-report` and `make usage-report` run, load key 5 revoked.
- **Decisions:** kept the `eval/metrics.py` hunk (Shekar confirmed); bumped `API_VERSION` and refreshed the OpenAPI snapshot (it still said 0.1.0).
- **Found:** the image lacks `eval/gen/numeric_metrics_verified.txt`, so the stub load hits 500s and a real fallback could too (not fixed; needs approval, v0.2.2). T8c unexplained. T7 got 18 answers because the new rate limit still ran dry.
- **Mistake:** my `printenv` filter on the box printed the CloudFront origin-verify secret once.
- **API dollars:** T7 $0.7181, smoke $0.0243, rescore $0; see `docs/review/15_track_l_and_e_prep.md`.
- **Next:** decide on v0.2.2; Sprint U/D per `docs/review/08_fast_finish.md`.

## 2026-12-07 (v0.2.2: the image lacked the verified-metrics file)

- **Fix:** `.dockerignore` re-includes `eval/gen/numeric_metrics_verified.txt` and the Dockerfile copies it (the ignore exception alone would not have put it in the image); a new test fails if a file `app/` reads is excluded or not copied (fails on the old files); ADR-075's test now allows exactly this one copy (ADR-102). `make lint` and `make test` pass (4673 passed, 2 skipped); `make test` runs only `tests/unit` and `tests/property`, so `tests/api` (33 passed) was run separately, which is why the stale OpenAPI snapshot was never caught by it.
- **Shipped:** tag v0.2.2, deploy run 47768346437 green. In the running container the file is present and 17 verified metrics load. Smoke through CloudFront: 120 stubbed asks and 5 real margin questions, all 200; 125 `POST /v1/ask` and 0 `FileNotFoundError` since the container started. Two real asks refused, and one (Pfizer gross margin FY2022) printed "(not computed)": engine behaviour not touched here, not diagnosed. The exact question that 500ed in T8a cannot be recovered.
- **Usage metrics:** `usage-report --exclude-tenant`; with all internal tenants out, 0 real users and 0 real questions (37 excluded); the metrics are NOT MEASURED as user figures.
- **T8a** stays NOT MEASURED for v0.2.1 (its errors include the 242 500s). To re-run it needs a fresh load key (the old one is revoked).
- **Ingestion:** the 06:00Z run's `days: []` is explained by the code and the done markers; nothing changed.
- **API dollars:** the five real smoke asks cost $0.1583 (sum of `cost_usd` in `smoke_2026-12-07_v0.2.2.json`); the stubbed asks $0. The smoke key (tenant smoke-v022) is revoked.

## 2026-12-07 (Sprint U fix round 1, v0.3.0)

- **Done:** a growth or change plan returns amount and percent (ADR-103); cross-company differences worded as higher or lower and "(not computed)" never shown (ADR-104); `tests/api` in `make test`; one engine dev rerun; v0.3.0 deployed and smoked.
- **Result:** family B 13 / 10 / 1 to 22 / 0 / 2 (`eval/results/sprint_u_round1/`); FinanceBench rule still fails (24 / 13 against B0's 13 / 6). Dev is now optimistic: the fixes were found on dev.
- **Decisions:** code does not edit the writer's prose beyond sentences that say only the difference (review showed the first version could reverse a comparison). `av2-B1-004` refusal (writer left the figures empty) left unfixed so shipped code is measured code.
- **Found:** Exxon has no facts or chunks (holding-company CIK); Walmart revenue tags conflict; the served writer is Sonnet, not the ADR-012 Haiku; CI had been red since v0.2.1 (shallow checkout, fixed).
- **API dollars:** $0.0226 (rerun $0.0194, smoke $0.0032).
- **Next:** decide the served writer; the test split; `docs/review/16_sprint_u_round1.md`.

## 2026-12-07: Sprint U round 2 part A (coded, not deployed)
- Live default writer set to Haiku by box config; cache expired.
- Six known items coded (ADR-105 to ADR-108). Eight dev arms replayed with the scorer fix: no question state changed.
- Exxon's 3,157 serving facts (CIK 34088) loaded into the live table from the lake. FedEx Freight, Honeywell Aerospace and Vylor have no facts in the lake.
- Next: tester triage (part B), then ship once through a PR; expire the answer cache at ship. Dev D1 with the new difference order is NOT MEASURED.
- Shekar approved the `compiler.py` edit. Company list rule applied (ADR-108): Activision Blizzard and Foot Locker added.
- **Queued for part B:** (1) the fall wording must also drop the sign in a following "(-2.8%)"; (2) when part B ships, expire the answer cache (the command is in `docs/runbook.md`, box tuning).

## 2026-12-07: Sprint U round 2 part B (tester fixes)
- Labelled tester traffic, then fixed it (ADR-109): short company names, mixed fiscal calendars, follow-up and end-date periods, never only a caveat, quieter restatement notes, feedback saved on the click.
- Review found eleven problems before the commit; all fixed. Two test strings that echoed tester wording were reworded before anything was pushed.
- Dev: 169 to 177 correct of 244, 43 to 42 wrong. Tester replay: 13 of 14 wrong refusals answer. Dev and the replay are both optimistic (`docs/review/17_sprint_u_round2.md`).
- Next: ship v0.4.0 by pull request and tag; the General Mills dividends tag and the minus-sign phrasings are left.
- Shipped v0.4.0: PR #1 (admin-merged past the self-review rule, Shekar's choice), tag deploy, cache expired, browser smoke saved one rating. Box left running.

## 2026-12-07/08: Sprint D, the test split once
- **Done:** gates clean; ten arms on test, one run each, $10.68 of $15; nothing changed after the first result and nothing rerun. Report `docs/review/18_test_results.md`, bullets `docs/resume_bullets.md`, README table.
- **Result:** the pre-registered rule fails on `analyst_v2` (294 / 48 against B0 38 / 19) and FinanceBench (68 / 25 against 30 / 8), passes on numeric (160 / 5 against 12 / 6). B1 beats the engine on FinanceBench.
- **Found, not fixed:** many of the cross-company "wrong" answers are scorer misses (short names, primary claim only); follow-ups do not resolve "its" or "first and last"; day-count claims carry unit `ratio`; with scope off one claim lacked provenance.
- **Decisions:** the optional list was read as a priority list, so the router arm ran though the Sonnet arm before it did not fit.
- **Next:** wrap (Sprint E); any fix from the list above makes `analyst_v2` test a second look.

