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
