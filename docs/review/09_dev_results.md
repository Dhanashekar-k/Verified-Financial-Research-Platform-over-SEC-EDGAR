# 09. Sprint B dev results (parts 1 and 2)

**Date:** 2026-12-05. **Split:** dev only (`eval/sets/splits.json`: numeric 72, FinanceBench 45, narrative 15, unanswerable 15). **Corpus:** version 1 (every run's `corpus_version` is 1 except B1, which reads no corpus and records `null`). The test split was not touched.

## 0. What changed since the first version of this file

**The first version's engine numbers were invalid.** The composer writes `{cN}` where a claim's figure belongs, and only calc claims were filled by code. For every other claim kind the engine returned `answer_markdown` with the literal placeholder, and the correctness judge reads `answer_markdown`. In the first engine run (`R/2026-12-05T18-47-46Z_engine-0.7.0_haiku.json`) 11 of the 21 FinanceBench rows with `state == wrong` contain a `{cN}` and none of the 12 `correct` rows does (counted from `per_question[].answer_markdown` and `.state`). `engine_nowide` (`19-00-57Z`) shows 11 of 25 wrong with a placeholder and 0 of 10 correct. In the first verifier run the verifier's renderer had filled most of them (3 wrong and 3 correct rows still held one). B0 and B1 write no placeholders and were not affected. Every engine FinanceBench and narrative number from the first version, including the wrong rate 0.467, is **invalid** and is kept in section 8 only so the difference stays visible.

**The fix** (commit `bcbde0a`, `app/engine/compose/fill.py`): every `{cN}` in `answer_markdown`, claim texts, caveats and refusal strings is replaced by that claim's `display`, for every claim kind, before the verifier and again as the engine's last step, verifier on or off. A placeholder that cannot be filled (no display, no such claim, or a display the grounding check found different from the compiler's result) is removed with its claim, its `[n]` marker and a caveat, as calc already did. The API's `build_response` runs the same guard. Tests: `tests/unit/engine/test_fill_placeholders.py`.

**Reruns** replayed the same planner and writer requests from cassettes; only judge calls on changed text were new. B0 and B1 rows that ended in `BatchGaveUp` were rerun with the output cap raised from 2,048 to 8,192 (`eval.run --retry-failed`); every other row replayed unchanged.

Every number below names its file and key. `R/` = `eval/results/`. "State" is `per_question[].state`; rates are `sets.<set>.correct_rate | wrong_rate | abstain_rate`. Narrative has no correct/wrong; it is scored by `coverage` and `contradiction` from the **uncalibrated** narrative judge.

## 1. Spend and box

Part 1 (first version of this file): **$1.9530** of the $10 allowance, the sum of the rows in the history of this file at `7d61464` (rejudge $0.0179 + $0.0185, judge v3 $0.0322, B0 $0.1443, B1 $1.4858, engine $0.1723, engine+verifier $0.0392, nowide $0.0428). B1's estimate was low by 2.4x; `config.failed_usage_usd` was $0.3996 (four rows stopped at `max_tokens` twice and were billed both times).

Part 2, per job (file key `cost.total_usd`, harness accounting at batch prices, only the requests that were not already cached):

| Job | Printed estimate | Actual | Source |
|---|---|---|---|
| engine rerun | not preserved | $0.0110 | `R/2026-12-05T21-24-42Z_engine-0.7.0_haiku.json` |
| engine + verifier rerun | not preserved | $0.0059 | `R/2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier.json` |
| `engine_nowide` rerun | not preserved | $0.0030 | `R/2026-12-05T21-36-54Z_engine_nowide-0.7.0_haiku.json` |
| B0 retry | not preserved | $0.0161 | `R/2026-12-05T21-24-31Z_b0-0.2.0_haiku.json` |
| B1 retry (4 rows, 8,192 cap) | not preserved | $0.1749 | `R/2026-12-05T21-22-12Z_longctx-0.1.0_haiku.json` |
| `analyst_v2` text drafts (60) | $0.1976 typical, $0.3998 worst | $0.1327 | `summary.json` `text.cost_usd` |
| `analyst_v2` and router-pool paraphrases | worst case $0.0367 + $0.0697 | $0.0156 and $0.0282 | `summary.json` `phrasing`, `router_pool.paraphrase_cost_usd` |
| router labels (3,088 planner calls) | **$3.31 as first printed, wrong**: it priced the whole job as one request, which put Haiku in its long-prompt tier; corrected to **$0.66** | included in the cassette sum below; not separated | `ml.router.label_job` |

**Cassettes written in part 2 sum to $0.6423** (`usage.cost_usd` over the 4,409 new files: `claude-haiku-5-5` at the cassette root $0.4340 over 3,098 files, which holds the router labels and rerun judge and engine calls; `claude-sonnet-5-5` at the root $0.0318 over 32; text drafts $0.1327 over 60; paraphrases $0.0437 over 1,219). Part 1 plus part 2: about **$2.60**. Both are the harness's accounting, not the Anthropic invoice.

**Box** (`docs/review/box_sessions.json`; every AWS call used `us-east-2`, since the shell's `AWS_REGION=us-east-1` is blocked by the SCP for EC2): part 1, start call 17:59:49Z, stop call 19:55:58Z, confirmed stopped 19:56:50Z. Part 2: start call 21:15:30Z, stop call 22:01:30Z, confirmed 22:01:52Z; a second short start 22:02:38Z (to refresh the dev trace), stop call 22:06:49Z, confirmed 22:07:12Z. Box dollars `NOT MEASURED`. The box is stopped.

## 2. Legacy sets by system and outcome state (valid, after the fix)

Counts from `per_question[].state`. In every file below no row has `correct != correct_legacy`, so the old and the equal scoring rules agree on these runs; the old-vs-new difference is in the re-judged old files (section 6).

### numeric (n = 72)

| System | correct | wrong | abstained | file |
|---|---|---|---|---|
| B0 | 2 (0.028) | 5 (0.069) | 65 (0.903) | `R/2026-12-05T21-24-31Z_b0-0.2.0_haiku.json` |
| engine | **71 (0.986)** | 1 (0.014) | 0 | `R/2026-12-05T21-24-42Z_engine-0.7.0_haiku.json` |
| engine + verifier | 71 (0.986) | 1 (0.014) | 0 | `R/2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier.json` |

Numeric is scored from claim values (ADR-057), so the placeholder bug did not change the engine's 71 of 72. B1 and `engine_nowide` were not run on this set.

### FinanceBench (n = 45)

| System | correct | wrong | abstained | errors | notes |
|---|---|---|---|---|---|
| B0 | 13 (0.289) | 6 (0.133) | 26 (0.578) | 0 | |
| B1 (`longctx`, Haiku) | **30 (0.667)** | 6 (0.133) | 9 (0.200) | 7 | all 7 are `DocumentTooLarge` (over the 200k-token cap; part of B1's definition). B1 is told which document to read, which flatters it |
| engine | **20 (0.444)** | **13 (0.289)** | 12 (0.267) | 0 | |
| engine + verifier | 15 (0.333) | 14 (0.311) | 16 (0.356) | 0 | |
| `engine_nowide` | 18 (0.400) | 17 (0.378) | 10 (0.222) | 0 | wide context off |

Verifier effect, row by row against the engine without it: 4 `correct -> abstained`, 2 `correct -> wrong`, 1 `wrong -> correct`; net -5 correct.

### narrative (n = 15) and unanswerable (n = 15)

| System | narrative `coverage` | `contradiction` | unanswerable refused | unanswerable wrong |
|---|---|---|---|---|
| B0 | 0.433 | 0.000 | 15 (1.000) | 0 |
| engine | 0.733 | 0.000 | 14 (0.933) | 1 (0.067) |
| engine + verifier | 0.783 | **0.067** | 14 (0.933) | 1 (0.067) |

Keys: `sets.narrative.coverage`, `.contradiction`; `sets.unanswerable.refusal_rate`, `.wrong_rate`.

### Before and after, per system (first run INVALID for the engine arms; counts correct / wrong / abstained)

| System, set | First run | Rerun |
|---|---|---|
| engine, FinanceBench | 12 / 21 / 12 (**invalid**) | 20 / 13 / 12 |
| engine + verifier, FinanceBench | 15 / 14 / 16 | 15 / 14 / 16 |
| `engine_nowide`, FinanceBench | 10 / 25 / 10 (**invalid**) | 18 / 17 / 10 |
| engine + verifier, numeric | 67 / 1 / 4 (**invalid**) | 71 / 1 / 0 |
| engine, numeric; narrative; unanswerable | same as rerun | same |
| B0, FinanceBench (retry) | 11 / 5 / 29, 3 `BatchGaveUp` | 13 / 6 / 26 |
| B0, narrative (retry) | coverage 0.317, 9 abstained | coverage 0.433 |
| B1, FinanceBench (retry) | 29 / 3 / 13, 11 errors | 30 / 6 / 9, 7 errors |

The verifier arm on FinanceBench has identical counts before and after. On numeric, the 4 first-run refusals were `metadata_match` direction-word drops (num-0139, 0140, 0143, 0187); in the rerun none is dropped. **I have not traced why**; the likely cause is that the fix runs before the verifier, so it now sees the figure in the claim text. Either way, any statement that cites `R/verifier/ablation_dev_v2.json` ("72 of 72") was measured on placeholder text and is not a measurement of today's code.

## 3. The context number (gold page in the writer's context, FinanceBench dev)

| Run | Gold page among the chunks the writer saw | Source |
|---|---|---|
| Old engine, top 8 | **8 of 30** retrievals | `dev_audit.py` over the old file |
| engine, wide context, top 24 | **17 of 32** | `docs/review/dev_audit_sprint_b_rerun.txt`; `recall_in_context` mean 0.531 |
| `engine_nowide` | 12 of 32 | same file; mean 0.375 |
| B0, top 24 | mean 0.200 | `sets.financebench.recall_in_context` (B0 rerun) |

ADR-053's revisit trigger was "about 24 of 30". **Not reached (17 of 32).** The wide context helps (17 vs 12 of 32), but 15 of 32 retrievals still do not show the gold page.

## 4. The engine's 13 remaining wrong FinanceBench rows, grouped by cause

From `R/2026-12-05T21-24-42Z_engine-0.7.0_haiku.json`, `state == wrong` (none holds a placeholder). "Gold page in context" is measured (`recall_in_context`, `shown_chunk_ids`); the cause wording is a **hand reading by Claude** of each answer against its `gold_answer`, not a measurement.

| Group | n | Rows and what happened |
|---|---|---|
| Gold page not in the writer's context (`recall_in_context` 0.0) | 7 | fb-00283 answers $700 million, gold 77.78; fb-00603 lists four drivers, gold is 47 new stores; fb-00669 says the material does not explain the margin change, gold lists drivers; fb-00685 answers for "fiscal 2026" and says earlier years are not given, gold says consistent with a 1.1% decline; fb-01328 answers 0, gold $411 million; fb-01936 gives charge categories, gold is 87% employee liabilities; fb-02419 says no spin-off is pending, gold says Upjohn (the passages shown mention only the 2020 spin-off, so the gold may rest on a page not shown) |
| Gold page in context, derived number wrong (`recall_in_context` 1.0) | 2 | fb-02608 reports 281.4%, gold 2.8% (about 100 times too large); fb-04784 reports 18.4 percentage points, gold 0.2. The cause inside the compiler path was not traced |
| Gold page in context, definition or judgement differs (`recall_in_context` 1.0) | 2 | fb-00216 quick ratio 0.71x, gold about 0.54; fb-00651 reads guidance midpoints as growth that accelerates, gold says it decelerates from 3.6% to 3.5% |
| Numeric route, no passages shown, value differs | 2 | fb-04417 gives $5,174 million, gold $5,409; fb-01858 answers from dividends paid in FY2023 to FY2025 and says they fell, gold says the per-share dividend rose 65 years running |

For Sprint C: the retrieval shortfall (7), derived-number scale (2), and the period or measure the numeric route picks when the question does not name it (2 to 3).

## 5. Miss buckets: where each old miss stands now

`docs/review/dev_miss_categories.csv` holds 50 hand-assigned misses of the old engine run (a hand audit by Claude, 2026-12-03). Looked up in the rerun with `dev_audit.py --new` (output `docs/review/dev_audit_sprint_b_rerun.txt`):

| Set | Old category | n | correct now | wrong now | abstained now | answered now |
|---|---|---|---|---|---|---|
| financebench | retrieval | 17 | 6 | 7 | 4 | |
| financebench | front_end | 13 | 3 | 4 | 6 | |
| financebench | composition | 6 | 5 | 0 | 1 | |
| financebench | gold | 3 | 0 | 2 | 1 | |
| narrative | all three | 11 | | | 0 | 11 |

Of the 39 old FinanceBench misses, 14 are now correct, 13 wrong, 12 abstained. The first version (8 correct, 19 wrong) is invalid; `docs/review/dev_audit_sprint_b.txt` is kept with an INVALID header.

## 6. Old and new scoring, and judge kappa

| Where | Old scoring | New scoring | Source |
|---|---|---|---|
| Old engine file, FinanceBench | 0.133 | 0.222 | `R/rejudge/2026-11-26T00-27-09Z_engine-0.6.1_haiku.json` `accuracy_old` / `accuracy_new` |
| Old baseline file, FinanceBench | 0.244 | 0.244 | `R/rejudge/2026-11-25T05-47-32Z_baseline-0.2.0_sonnet.json` |

Under the same rules the old engine had correct 0.222, wrong 0.244, abstained 0.533; the corrected new engine has 0.444, 0.289, 0.267. Judge kappa: recorded rubric v2 **0.646** (`eval/judges/kappa.json`, n 46); rubric v3 on the same labels **0.685** (42 of 46 agree, `eval/judges/drafts/calibration_v3_kappa.json`); still under 0.70. The 12-item relabel list is `eval/judges/drafts/calibration_v3_relabel.md`; `eval/judges/calibration.jsonl` was not touched.

## 7. Verifier: injected-error rates (rebuilt from the corrected engine run)

Trace refreshed from the corrected engine file (`R/verifier/gate0_dev_trace.json`: 147 rows, 236 claims, accepted: it reproduces the recorded run); 339 draft rows in `eval/sets/drafts/adversarial_claims.jsonl`; rates in `R/verifier/injected_dev.json`. All rows are mechanical drafts by the author of the checks; the 20-row hand check is pending.

| | n | caught | rate (Wilson 95%) | Key |
|---|---|---|---|---|
| **Original rows**, all types except the documented limit | 229 | 229 | 1.00 [0.984, 1.00] | `all_errors` |
| `text_number_invented` (documented limit) | 24 | 0 | 0.00 | `per_error_type.text_number_invented` |
| **In-plan rows**, all types | 26 | 26 | 1.00 [0.871, 1.00] | `in_plan.all_errors` |
| in-plan `wrong_year` | **6** | 6 | [0.610, 1.00] | `in_plan.per_error_type.wrong_year` |
| in-plan `wrong_company` | **20** | 20 | [0.839, 1.00] | `in_plan.per_error_type.wrong_company` |
| in-plan `swapped_metric` | 0 | | **NOT MEASURED** | |
| **False flags on controls** | 60 | **3** | 0.050 [0.017, 0.137] | `controls` |

The 3 false flags are real claims the verifier drops: fb-03718/c1 (`provenance_exec`, the expression cannot be evaluated over the cited facts), fb-00711/c1 (`metadata_match`, cited facts not of the periods the result is for), fb-00517/c3 (`provenance_exec`, a calc whose cited chunk is not among the passages provided). Before the refresh, on the old trace (which held placeholder text): 238 of 238, in-plan 20 of 20, 2 of 60 false flags in the part-1 rebuild and 0 of 60 at `6083e84`.

## 8. INVALID: the engine rows of the first version

Not to be quoted. Reason: unfilled `{cN}` scored by the judge (section 0). Files: `R/2026-12-05T18-47-46Z_engine-0.7.0_haiku.json` and its verifier and nowide siblings (`18-55-48Z`, `19-00-57Z`).

| Row | Invalid value | Valid replacement |
|---|---|---|
| engine, FinanceBench correct / wrong / abstained | 12 / 21 / 12 (wrong rate 0.467) | 20 / 13 / 12 |
| `engine_nowide`, FinanceBench | 10 / 25 / 10 | 18 / 17 / 10 |
| engine + verifier, numeric | 67 correct, 4 abstained | 71 correct, 0 abstained |
| "the engine's wrong rate doubled against the old engine (0.244 to 0.467)" | | not supported: 0.244 to 0.289, with correct 0.222 to 0.444 |
| old-bucket table: 8 of 39 old misses now correct | 8 | 14 |

## 9. `analyst_v2` generator (drafts only)

Run with no hand-written inputs: neither `analyst_written.txt` nor `author_written.txt` exists, so `summary.json` records `written.mapped` analyst 0, shekar 0, `unmapped` 0 (no `unmapped.txt`). Outputs in `eval/sets/drafts/analyst_v2/`: `family_a..g.jsonl`, `splits.json`, `summary.json`, `review_numeric.md` (30 A to D rows plus 5 F1 rows), `review_text.md` (60 items), `CHECKSUMS`. Router pool: `eval/sets/drafts/router_pool.jsonl` (2,788 rows).

| Item | Target | Achieved (`summary.json` `counts`) |
|---|---|---|
| single-turn questions | 620 | **598** |
| every subtype except B3 and G | as pre-registered | at target |
| **B3** | 40 | **18** |
| **G** (conversations) | 40 | **30** |
| second source | | 544 match, 4 unchecked, 80 n/a, 0 mismatches |
| split | company-disjoint, dev 0.3, seed 13 | overall dev share 0.304 |

Quotas (`quotas`): **met** for companies (275 distinct, max 5 items per company), distinct metrics (38, max share 0.079) and near-duplicates (max Jaccard 0.8). **Not met**: sectors (smallest share, construction 0.057 vs 0.08), fiscal years (2024 at 0.014 and 2025 at 0.009 vs 0.10), templates (88 in total, but B2 has 2 and B3 has 1 against 3 per subtype), phrasing (paraphrased 0.574 and template 0.426 vs 0.7 and 0.2; person-written 0 vs 0.1, as no hand-written inputs exist). Drops: 1,626 `b1_restated_input`, 497 `f4_restated_input`, 239 `f1_filing_statements_unknown`, 32 `f1_face_statement_label_matches`, 188 near-duplicate, 137 company-cap. I have not analysed why B3 and G fall short beyond these drop counts. Text drafts: 60 of 60 succeeded, $0.1327.

## 10. Router pool overlap check

Done independently of the label job's own guard: the 2,788 pool questions (all distinct after `normalize_question`) against the distinct normalised questions of every `eval/sets/*.jsonl` and `eval/sets/drafts/*.jsonl` legacy set (financebench 150, narrative 50, numeric_auto 240, unanswerable 50, narrative_drafts 120, narrative_selected 50, one template row), every `analyst_v2` draft family (110, 88, 120, 110, 60, 110, 59; conversation turns included) and the 8 planner few-shots.

- **Exact overlap: none.**
- Near-duplicates (word-set Jaccard at least 0.8): 1 of 2,788, rp-00730 at 0.83: the same template as a legacy numeric question with a different company ("By what percentage did LiveOne, Inc.'s interest expense change from fiscal year 2023 to fiscal year 2024?" against the same sentence for DOMINOS PIZZA INC). Reported, not removed; the enforced rule is exact equality.

## 11. Router (M7), trained on the pool

Labels: 3,088 (2,788 pool + 300 out-of-scope draws; the planner's `intent` is the label; 0 failed): numeric 1,147, narrative 847, hybrid 818, out_of_scope 276 (24 of the out-of-scope template draws were labelled `numeric` by the planner). `data/router/labels.jsonl` is gitignored; the planner responses are in the cassettes. Report `R/router/2026-12-05_seed13_train.json`; artifacts `artifacts/router/v1/` (gitignored). Split by template group: train 1,919 before dropping 287 near-duplicates at cosine 0.92, val 554, test 615. **Held-out rows are synthetic and planner-labelled, so these scores are inflated by construction and measure agreement with the planner, not routing quality** (the file's own `status` says so). `eval/sets/router_test.jsonl` does not exist: `real_test` is `NOT MEASURED`.

| Model | val macro-F1 | test macro-F1 | test accuracy | test ECE |
|---|---|---|---|---|
| majority floor | 0.106 | 0.094 | 0.231 | 0.232 |
| logistic regression (C 0.1, balanced) | **0.667** | **0.648** | 0.782 | 0.397 before, **0.026 after** calibration |
| gradient boosting | 0.347 | 0.405 | 0.514 | 0.237 before, 0.077 after |

Chosen: logistic regression (best val macro-F1 among logreg and gboost). Temperature scaling on val: T = 0.2005; ECE val 0.308 to 0.064, test 0.397 to 0.026.

Per class, chosen model, test (rows true, columns predicted; order numeric, narrative, hybrid, out_of_scope):

| Class | precision | recall | F1 | support |
|---|---|---|---|---|
| numeric | 0.667 | 0.535 | 0.594 | 142 |
| narrative | 0.993 | 0.904 | 0.946 | 332 |
| hybrid | 0.500 | 0.989 | 0.664 | 95 |
| out_of_scope | 1.000 | **0.239** | 0.386 | 46 |

| true \ predicted | numeric | narrative | hybrid | out_of_scope |
|---|---|---|---|---|
| numeric | 76 | 0 | 66 | 0 |
| narrative | 5 | 300 | 27 | 0 |
| hybrid | 0 | 1 | 94 | 0 |
| out_of_scope | 33 | 1 | 1 | 11 |

Main confusions: numeric sent to hybrid (66 of 142) and out-of-scope sent to numeric (33 of 46). **ONNX equivalence** (1,000 vectors, tolerance 1e-5): logistic regression max abs diff 5.96e-08, argmax agrees; gradient boosting 2.22e-07, argmax agrees. **Routing latency, this laptop, not the serving box:** p50 0.0100 ms, p99 **0.0123 ms**, 1,000 calls, ONNX classifier only, one CPU thread, one vector at a time. The embedding step is not included and its latency here is `NOT MEASURED`.

## 12. Tooling fixes in parts 1 and 2 (only item 1 changes engine behaviour, and it is the approved fix)

1. Placeholder fix: `app/engine/compose/fill.py`, `engine.py` (`aanswer` wrapper and the call after `resolve_calcs`), `app/api/assemble.py`. It changes what the verifier and grounding check see (section 2).
2. `eval/gen/promote_gold.py`: an `adversarial_claims` path, run only by Shekar; tests; `Makefile` help.
3. `eval.run --retry-failed`, `baseline.answer_token_cap`, `longctx.py`: a per-question higher output cap for B0 and B1 rows that ended in `BatchGaveUp`; default cap and all other requests unchanged.
4. `ml/router/label_job.py` `estimate`: priced per request (printed $3.31 for a $0.66 job).
5. Part 1: `dev_audit.py` flags; `eval/verifier_inject.py` (one-input calc claims, `{cN}` text); tests that pinned the old trace now read `tests/fixtures/verifier/gate0_dev_trace_frozen.json`.

## 13. Problems found and not fixed (for Sprint C)

- Engine FinanceBench: 13 wrong rows (section 4).
- The verifier lowers FinanceBench correct from 20 to 15, drops 3 of 60 real controls, and raises narrative `contradiction` from 0 to 0.067.
- Router: out-of-scope recall 0.239; numeric/hybrid confusion; the planner's own out-of-scope labels are noisy.
- Generator quotas missed (section 9).
- ADR-053's context target (24 of 30) is not met (17 of 32).
- `tests/unit/api/test_deploy_scripts.py::test_manual_rollback_returns_to_the_previous_release` is flaky; left for Sprint C as asked.

## 14. `NOT MEASURED`

Latency p50 and p95 (`latency_ms` is `null` in batch mode); `claims.unsupported_rate_pre/_post`; B1's corpus version; box dollars; Anthropic-invoice dollars; the router on real user questions; the embedding step's latency on this laptop; the verifier on `analyst_v2` (not promoted, test not touched); in-plan `swapped_metric`.
