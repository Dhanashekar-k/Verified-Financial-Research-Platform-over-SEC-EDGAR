# 09. Sprint B dev results (partial: steps 1 to 4 of the prompt)

**Date:** 2026-12-05. **Split:** dev only (`eval/sets/splits.json`: numeric 72, FinanceBench 45, narrative 15, unanswerable 15). **Corpus:** version 1 (1,081,461 chunks, 1,909,504 facts; read from `corpus_state` on the box; every run's `corpus_version` is 1 except B1, which reads no corpus and records `null`). **Git:** the runs are at `367c158`.

**What this file is not.** Steps 5 to 8 of the Sprint B prompt were **not run**: `eval/sets/drafts/analyst_v2/author_written.txt` does not exist and Shekar chose "run 1 to 4, then stop". So the `analyst_v2` generator, `review_text.md`, `review_numeric.md`, `router_pool.jsonl` and the router labels and training are all **NOT RUN**; every router number below is `NOT MEASURED`. The 20-row injected-error sheet *was* rebuilt (step 4) and is ready for review.

Every number below names its file and key. `R/` = `eval/results/`. "State" is the harness's own outcome state (`per_question[].state`; rates are `sets.<set>.correct_rate | wrong_rate | abstain_rate`). Narrative has no correct/wrong (its states are `answered` or `abstained`); it is scored by `coverage` and `contradiction` from the **uncalibrated** narrative judge.

## 1. Spend and box

| Job | Estimate printed first | Actual (`cost.total_usd`, harness accounting) | Share |
|---|---|---|---|
| rejudge, old engine file | about 13k input tokens | $0.0179 (`R/rejudge/2026-11-26T00-27-09Z_engine-0.6.1_haiku.json` `cost_usd`) | $0.50 |
| rejudge, old baseline file | about 17k input tokens | $0.0185 (`R/rejudge/2026-11-25T05-47-32Z_baseline-0.2.0_sonnet.json` `cost_usd`) | (same) |
| judge rubric v3 calibration | about 26k input tokens | $0.0322 (`eval/judges/drafts/calibration_v3_kappa.json` `cost_usd`) | $0.25 |
| B0 dev, four sets | about $0.15 | $0.1443 (`R/2026-12-05T18-28-09Z_b0-0.2.0_haiku.json`) | $0.50 |
| B1 (`longctx`) FinanceBench dev | about $0.63 | **$1.4858** (`R/2026-12-05T18-43-46Z_longctx-0.1.0_haiku.json`) | $3.75 |
| engine dev, four sets | about $0.30 for the three engine jobs together | $0.1723 (`R/2026-12-05T18-47-46Z_engine-0.7.0_haiku.json`) | $1.50 together |
| engine + verifier dev | about $0 (same requests) | $0.0392 (`..._haiku_verifier.json`; 44 requests were new) | |
| `engine_nowide` FinanceBench dev | about $0.05 | $0.0428 (`R/2026-12-05T19-00-57Z_engine_nowide-0.7.0_haiku.json`) | |
| **Total** | | **$1.9530** of $10 | |

The B1 estimate was low by 2.4x: it counted the 38 PDFs that fit at Haiku's long-prompt tier and nothing for retries. `config.failed_usage_usd` is **$0.3996** (four requests stopped at `max_tokens` twice and were billed both times), and the judge is on top. The cap was not near. Cost rows come from the harness's accounting, not from the Anthropic invoice.

**Box:** start call 2026-12-05T17:59:49Z, stop call 19:55:58Z, confirmed `stopped` 19:56:50Z (about 1 h 57 min). Dollars `NOT MEASURED` (`docs/review/box_sessions.json`). The shell's `AWS_REGION=us-east-1` is blocked by the SCP for EC2; every AWS call used `us-east-2`.

## 2. Legacy sets by system and outcome state

Counts are from `per_question[].state` in each file; rates are the `sets.<set>` keys named above. `err` is `sets.<set>.errors` (questions whose system call failed; they count as abstained or wrong in the state counts, so they count against the system).

### numeric (n = 72)

| System | correct | wrong | abstained | err |
|---|---|---|---|---|
| B0 | 2 (0.028) | 5 (0.069) | 65 (0.903) | 0 |
| engine | **71 (0.986)** | 1 (0.014) | 0 | 0 |
| engine + verifier | 67 (0.931) | 1 (0.014) | **4 (0.056)** | 0 |
| B1, `engine_nowide` | not run on this set | | | |

Old engine 0.6.1 on this set: `accuracy` 1.000 (`R/2026-11-26T00-27-09Z_engine-0.6.1_haiku.json`); old baseline: 0.028 (`R/2026-11-25T05-47-32Z_baseline-0.2.0_sonnet.json`). The numeric score is agreement with XBRL values, and the compiler path cannot make a wrong figure without a wrong plan.

### FinanceBench (n = 45)

| System | correct | wrong | abstained | err | key facts |
|---|---|---|---|---|---|
| B0 | 11 (0.244) | 5 (0.111) | 29 (0.644) | 3 (`BatchGaveUp`) | |
| B1 (`longctx`, Haiku) | **29 (0.644)** | 3 (0.067) | 13 (0.289) | **11** (7 `DocumentTooLarge`, 4 `BatchGaveUp`) | told which document to read; 7 of 45 PDFs are over the 200k-token cap and are counted as failures, not as not-applicable |
| engine | 12 (0.267) | **21 (0.467)** | 12 (0.267) | 0 | |
| engine + verifier | 15 (0.333) | 14 (0.311) | 16 (0.356) | 0 | |
| `engine_nowide` | 10 (0.222) | 25 (0.556) | 10 (0.222) | 0 | wide context off |

Reference, old files under the same equal rules (`R/rejudge/*.json`, `sets.financebench`): old engine `accuracy_old` 0.133 -> `accuracy_new` 0.222 (`correct_rate` 0.222, `wrong_rate` 0.244, `abstain_rate` 0.533); old baseline 0.244 -> 0.244 (`wrong_rate` 0.067, `abstain_rate` 0.689).

What this says, in plain words: against the old engine under the same rules, the new engine's correct rate went from 0.222 to 0.267 (12 vs 10 of 45), but its **wrong rate roughly doubled, 0.244 to 0.467**, while abstentions halved, 0.533 to 0.267. The wide context and top-k 24 turned abstentions into answers, and most of the new answers are wrong. I have not diagnosed why (no engine change was approved; Sprint C). B1 is the strongest FinanceBench system here and is told the document, which flatters it.

### narrative (n = 15) and unanswerable (n = 15)

| System | narrative `coverage` | `contradiction` | abstained | unanswerable refused | unanswerable wrong |
|---|---|---|---|---|---|
| B0 | 0.317 | 0.000 | 9 (0.600); 3 errors | 15 (1.000) | 0 |
| engine | 0.733 | 0.000 | 0 | 14 (0.933) | 1 (0.067) |
| engine + verifier | 0.783 | **0.067** | 0 | 14 (0.933) | 1 (0.067) |
| old engine 0.6.1 | 0.500 | 0.000 | not stored | 1.000 (`refusal_rate`) | not stored |

Keys: `sets.narrative.coverage`, `.contradiction`, `.abstain_rate`; `sets.unanswerable.refusal_rate`, `.wrong_rate`. The narrative judge is `uncalibrated` (`sets.narrative.judge`); these are not headline numbers.

### Old and new scoring side by side

| Where | Old scoring | New scoring | Source |
|---|---|---|---|
| Old engine file, FinanceBench | 0.133 | 0.222 | `R/rejudge/2026-11-26T00-27-09Z_engine-0.6.1_haiku.json` `sets.financebench.accuracy_old` / `accuracy_new` (25 rows re-judged) |
| Old baseline file, FinanceBench | 0.244 | 0.244 | `R/rejudge/2026-11-25T05-47-32Z_baseline-0.2.0_sonnet.json` (30 rows re-judged, no label changed) |
| Every new run, every set | `accuracy_legacy` | `correct_rate` | identical in all five new files: **0 rows** have `correct != correct_legacy` (counted from `per_question`) |

Numeric rows in old files cannot be re-scored (the file stores no claims): `numeric_rescore` in the rejudge files says so.

## 3. The context number (gold page in the writer's context, FinanceBench dev)

| Run | Gold page among the chunks the writer saw | Source |
|---|---|---|
| Old engine, top 8 | **8 of 30** retrievals | `python3 docs/review/dev_audit.py` (old files) over `retrieved_top20[:8]` |
| engine, wide context, top 24 | **17 of 32** (0.531) | `docs/review/dev_audit_sprint_b.txt`; `sets.financebench.recall_in_context` in the engine file |
| `engine_nowide` | 12 of 32 (0.375) | `sets.financebench.recall_in_context` in the `engine_nowide` file |
| B0, top 24 | 0.167 | `sets.financebench.recall_in_context` in the B0 file |

ADR-053's own revisit trigger was "about 24 of 30". **It was not reached (17 of 32).** The wide context helps (17 vs 12 of 32, same retrievals), but 15 of 32 retrievals still do not show the gold page. This is a documented shortfall for Sprint C. (The denominators differ, 30 vs 32, because the number of questions that reach text retrieval differs between the runs; the old run's 30 is the one in `03_architecture.md`.)

## 4. Miss buckets: where each old miss stands now

`docs/review/dev_miss_categories.csv` has the 50 hand-assigned misses of the old engine run (FinanceBench 39, narrative 11; a hand audit by Claude, 2026-12-03, not a measured result). Each row's id is looked up in the new engine file (`python3 docs/review/dev_audit.py --new R/2026-12-05T18-47-46Z_engine-0.7.0_haiku.json`, output in `docs/review/dev_audit_sprint_b.txt`):

| Set | Old category | n | correct now | wrong now | abstained now | answered now |
|---|---|---|---|---|---|---|
| financebench | retrieval | 17 | 4 | 9 | 4 | |
| financebench | front_end | 13 | 2 | 5 | 6 | |
| financebench | composition | 6 | 2 | 3 | 1 | |
| financebench | gold | 3 | 0 | 2 | 1 | |
| narrative | retrieval | 5 | | | 0 | 5 |
| narrative | unattributed | 5 | | | 0 | 5 |
| narrative | composition | 1 | | | 0 | 1 |

Of the 39 old FinanceBench misses, 8 are now correct, 19 wrong and 12 abstained. `engine_nowide` buckets are in the same text file.

## 5. Judge kappa (rubric v3, a draft)

| | kappa | n | Source |
|---|---|---|---|
| Recorded, rubric v2 | 0.646 | 46 | `eval/judges/kappa.json` `kappa` |
| Rubric v3 on the same labels | **0.685** | 46 (42 agree) | `eval/judges/drafts/calibration_v3_kappa.json` `kappa_v3_on_existing_labels`, `agreement` |

Still below the 0.70 bar. 12 items carry a refusal and claims and could change under v3; the judge and your labels agree on 9 of 12 (`agreement_on_relabel_candidates`). 3 of 46 judge labels changed from v2 to v3 (`calibration_v3_changes.md`: fb-01009 `refused` -> `correct`, fb-01028 `incorrect` -> `refused`, fb-01254 `incorrect` -> `correct`; the first and third match your label). The relabel list is `eval/judges/drafts/calibration_v3_relabel.md`. Nothing in `eval/judges/calibration.jsonl` was touched.

## 6. Verifier: dev arm and injected-error rates

**Verifier on vs off, dev** (same questions, `R/..._haiku_verifier.json` vs `R/..._haiku.json`):

| Set | correct off -> on | wrong off -> on | abstained off -> on |
|---|---|---|---|
| numeric | 71 -> **67** | 1 -> 1 | 0 -> **4** |
| FinanceBench | 12 -> 15 | 21 -> 14 | 12 -> 16 |
| unanswerable | | 1 -> 1 | 14 -> 14 |
| narrative `contradiction` | 0.000 -> 0.067 | | |

**Finding for Sprint C (not fixed).** The four numeric questions the verifier now refuses (num-0139, num-0140, num-0143, num-0187) were correct without it. All four are growth claims dropped by `metadata_match` with the reason "a direction word contradicts the sign of the figure" (`per_question[].verification.results[]`). The same check false-flags num-0139/c1 in the injected set's controls. This contradicts "numeric 72 of 72 with no new refusals" in `R/verifier/ablation_dev_v2.json`, which was measured on the older trace. On FinanceBench, 8 rows changed state: 4 `wrong -> correct` (fb-02419, fb-03838, fb-04171, fb-04672), 3 `wrong -> abstained` (fb-00438, fb-01346, fb-03718) and 1 `correct -> abstained` (fb-03282, dropped by `number_in_text`: "no number in the text states the figure"). Net effect on the two-set legacy numbers is for Sprint C to weigh.

**Injected-error set, rebuilt from the new trace** (`R/verifier/injected_dev.json`; `R/verifier/gate0_dev_trace.json` refreshed from the engine file, accepted: it reproduces the recorded run; 147 rows, 237 claims; 293 draft rows in `eval/sets/drafts/adversarial_claims.jsonl`). All rows are mechanical drafts by the author of the checks; the 20-row hand check is pending.

| | n | caught | rate (Wilson 95%) | Key |
|---|---|---|---|---|
| **Original rows**, every type except the documented limit | 207 | 207 | 1.00 [0.982, 1.00] | `all_errors` |
| `text_number_invented` (documented limit) | 24 | 0 | 0.00 | `per_error_type.text_number_invented` |
| **In-plan rows** (ADR-076), all types | 26 | 26 | 1.00 [0.871, 1.00] | `in_plan.all_errors` |
| in-plan `wrong_year` | **6** | 6 | 1.00 [0.610, 1.00] | `in_plan.per_error_type.wrong_year` |
| in-plan `wrong_company` | **20** | 20 | 1.00 [0.839, 1.00] | `in_plan.per_error_type.wrong_company` |
| in-plan `swapped_metric` | 0 | | **NOT MEASURED** (no dev answer carries two results that differ only in metric) | `in_plan.per_error_type.swapped_metric` |
| **False flags on controls** | 60 | 2 | 0.033 [0.009, 0.114] | `controls` |

Before the refresh (old trace, same file in git at `6083e84`): original 238 of 238, in-plan 20 of 20 (`wrong_company` only; `wrong_year` and `swapped_metric` NOT MEASURED), 0 of 60 false flags. The 2 false flags now are num-0139/c1 (`metadata_match`, direction word) and fb-00669/c1 (`metadata_match`, "the cited facts are not of the periods the result is for"). Both in-plan types are caught by `metadata_match`, not by `provenance_exec`, as ADR-076 expects.

## 7. Router (M7)

`NOT MEASURED`. No label job, no training run: they need `router_pool.jsonl`, which the `analyst_v2` generator (step 5, not run) writes. Macro-F1 per model, the majority floor, per-class P/R/F1, the confusion matrix, ECE before and after, ONNX equivalence and p99 routing latency are all `NOT MEASURED`.

## 8. Other `NOT MEASURED`

- Latency p50 and p95 for every new run: `latency_ms` is `null` in all five files (batch mode records no latency).
- `claims.unsupported_rate_pre` / `_post`: `null` in every file.
- B1's corpus version: `null` (it reads no corpus).
- Box dollars; Anthropic-invoice dollars.
- The wide-context cost per question is in `cost.per_question_usd` (engine $0.00117 vs old engine $0.00049, `R/2026-11-26T00-27-09Z_engine-0.6.1_haiku.json`), batch prices.

## 9. Harness and tooling fixes made (none changes engine behaviour)

1. `docs/review/dev_audit.py`: new `--engine`, `--baseline` and `--new` flags and two functions (per-bucket new outcomes; gold page in context). Without flags its output is unchanged.
2. `eval/verifier_inject.py` `mutate_calc_arithmetic`: skips the two-input expressions when a real `calc` claim has one input (the new trace has such claims; the build crashed with a pydantic error).
3. `eval/verifier_inject.py` `mutate_in_plan`: accepts a claim whose text holds the `{cN}` placeholder (ADR-057) and so does not contain its display string. Without this only 2 in-plan rows were built where 26 are valid.
4. Tests: the frozen trace fixture (see section 10), and in `tests/unit/eval/test_verifier_inject.py` three assertions pinned the old trace's contents (all calc bases synthetic; no in-plan `wrong_year` rows; the first one-result row usable). They now describe what the mutators need, not what the old trace held.

## 10. Held, and why

- Step 5 (generator, `review_text.md`, `review_numeric.md`, `unmapped.txt`, `router_pool.jsonl` and its overlap check) and step 6 (router) are held until `author_written.txt` exists or Shekar says to run without it. The generator's budget share ($2.50) and the router's ($1.00) are unspent.
- B1's 4 `BatchGaveUp` rows are `max_tokens` stops on long prompts. Raising the cap would change B1's definition and cost more; not done. 7 more rows are over the 200k-token cap.
- `make lint` passes and `make check-gold` reports 6 files match. `make test`: 4,322 passed, 2 skipped, 1 failed: `tests/unit/api/test_deploy_scripts.py::test_manual_rollback_returns_to_the_previous_release`, which is flaky (the same file gave 1 failed, 2 failed and 9 passed on three consecutive runs) and belongs to lane 2; not touched.
- Refreshing the live dev trace broke 37 tests that pin rows of the old trace (`tests/unit/engine/verify/*`, `tests/unit/test_verifier_runners.py`, tests of Shekar's four verify modules). I froze the old trace as `tests/fixtures/verifier/gate0_dev_trace_frozen.json` and pointed those two test sites at it (`verify_cases.py` `dev_trace`, `test_verifier_runners.py` `trace`); no assertion was changed.
