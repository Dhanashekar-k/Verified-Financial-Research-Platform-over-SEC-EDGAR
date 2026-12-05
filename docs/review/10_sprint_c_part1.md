# Sprint C, part 1: bug fixes on dev (2026-12-05)

Bug fixes only; the tuning round is part 2. Every number names its file. n = 45 FinanceBench dev rows,
72 numeric, 15 narrative, 15 unanswerable (legacy dev). The reruns are replay of the cassettes plus a
paid batch for the 13 new composer cassettes: engine $0.0029, engine with verifier $0.0080
(`eval/results/2026-12-05T23-20-19Z_engine-0.7.0_haiku.json`, `..._23-26-42Z_..._verifier.json`, key `cost.total_usd`),
far under the $2 limit. Box dollars: NOT MEASURED (`docs/review/box_sessions.json`).

## Before and after

| | before | after | file |
|---|---|---|---|
| engine, FinanceBench correct | 20 of 45 | 22 of 45 | `2026-12-05T21-24-42Z_engine-0.7.0_haiku.json` vs `2026-12-05T23-20-19Z_...` |
| engine, FinanceBench wrong / abstained | 13 / 12 | 11 / 12 | same |
| engine + verifier, FinanceBench correct | 15 of 45 | 21 of 45 | `2026-12-05T21-38-41Z_..._verifier.json` vs `2026-12-05T23-26-42Z_..._verifier.json` |
| engine + verifier, wrong / abstained | 14 / 16 | 12 / 12 | same |
| numeric (72), narrative, unanswerable | unchanged in every state count | | same files |

Paired bootstrap on the per-row difference in "correct" (10,000 resamples, seed 13, computed from the files above):
engine +0.044 (95% CI 0.000 to 0.111), engine with verifier +0.133 (95% CI 0.044 to 0.244). The engine gain
is two rows (fb-02608, fb-04784) and its interval touches zero: report it as two fixed defects, not as a
measured improvement. Both arms use the same 45 rows that the fixes were found on, so none of this
is held-out evidence.

State changes, engine: fb-02608 wrong to correct, fb-04784 wrong to correct. Engine with verifier: fb-00438
abstained to correct, fb-00711 wrong to correct, fb-02608 wrong to correct, fb-03282 abstained to correct,
fb-03718 abstained to correct, fb-04784 wrong to correct, **fb-01346 abstained to wrong**. Against the new engine
arm the verifier arm differs on three rows: fb-00499 correct to wrong, fb-01346 correct to wrong, fb-02419 wrong to correct.
fb-00499 and fb-01346 stay open and are not diagnosed: the verifier arm's answer is shorter than the engine arm's
and the judge calls it incomplete (`judge_reason` in the verifier file); whether a dropped claim caused that,
or only the composer's different draft, is NOT MEASURED (the caveat wording was not checked).

## The eight items

1. **Flaky rollback test.** The fake `docker` did not read stdin on `login --password-stdin`; the script's
   `printf | docker login` got SIGPIPE (141) under `pipefail` when the fake exited first. The fake now drains stdin.
   60 runs: 3 failures before, 0 after (ADR not needed; `tests/unit/api/test_deploy_scripts.py`).
2. **Scale errors (fb-02608, fb-04784, and fb-04417's billions).** Cause: the writer's calc expression carried its
   own `*100` or `/1000000` and `format_value` applied the display scale again. Fix: `compose/calc.strip_rescale`
   removes a top-level power-of-ten factor the display unit already applies; provenance stores the stripped
   expression. Matrix test: `tests/unit/engine/test_scale_matrix.py` (8 compiler operations/metrics, 14 `format_value`
   cases covering every unit/display pair in `FITS_UNIT`, the calc variants, 8 `strip_rescale` cases). ADR-085.
   Dev: fb-02608 now 2.8% (was 281.4%), fb-04784 now 0.2% (was 18.4%). **Not fixed, not a defect of that rule:**
   fb-04784's text says "0.2% percentage points" (writer wording); a change in a margin prints with `%`, not points
   (display policy); fb-04417 answers "$5.2 billion million" and the gold is $5409 million.
3. **Period/measure rows (describe only).** ADR-052's defaults are applied on the numeric route; none of the three is a missed default.
   fb-04417: Best Buy "FY2019" is XBRL fiscal_year 2018 for a January year end (a naming convention the planner
   does not know). fb-01858: no dividends-per-share metric in the catalog, so the answer is total dividends paid.
   fb-00685: the revenue-including-assessed-tax tag is excluded from `revenue`, and the question is about segment
   gross-profit rate, which has no metric. Each needs a new convention or metric: a policy choice, left.
4. **Verifier false drops.** fb-03718/c1: check 1 had no `**` (CAGR). fb-00711/c1: check 3 expected only the
   result's own year, but average-balance metrics cite the prior year end by design. fb-00517/c3: the trace capture
   saved no inputs of calc claims, so the replay reported the chunk as not provided (trace recaptured). Fixes in
   `verify/numeric.py` (Shekar-owned, approved) and `eval/verifier_trace.py`, each with tests
   (`tests/unit/engine/verify/test_numeric_periods.py`, `tests/unit/test_verifier_trace.py`).
   Injected set rescored (`eval/results/verifier/injected_dev.json`): 229 of 229 errors caught, in-plan 26 of 26,
   0 of 60 controls flagged (before: 3 of 60 flagged, the three false drops). No catch lost. The four numeric
   direction-word refusals (num-0139, 0140, 0143, 0187): numeric abstained is 0 of 72 in the verifier arm both
   before and after (`..._21-38-41Z_..._verifier.json`, `..._23-26-42Z_..._verifier.json`), so they did not
   occur in either rerun; nothing was changed for them, and I did not diagnose them separately.
5. **Retrieval, diagnosis.** Of the 32 FinanceBench dev rows that reached retrieval, 17 show a
   gold chunk and 15 do not. Of those 15, 1 had the EDGAR copy of the gold page in context (rule: numeric overlap >= 0.6
   or 6-word shingle overlap >= 0.5; 2 at >= 0.3, 0 at >= 0.8; a copy of the page exists anywhere in the corpus
   for 5 of 15). **Corrected in-context count 18 of 32 beside 17 of 32.** The match rule is a judgement. The
   audit does not support "most misses are the EDGAR copy": the pages are mostly not present in any form.
   `docs/review/edgar_copy_audit.py`, `docs/review/edgar_copy_audit_sprint_c.txt`.
6. **Router.** Latency including the question embedding, this laptop (not the box), one question at a time,
   n = 1000: p50 5.03 ms, p95 6.62 ms, p99 7.10 ms; classifier alone p50 0.02 ms
   (`eval/results/router/latency_2026-12-05.json`). Out-of-scope recall: the pool is balanced by row but not by
   template (23 OOS templates, 9 in train, 9 in val, 5 in test). `rebalance_train_val` keeps the test groups and
   balances train/val by class. SEED=13, same 615 test questions (`..._seed13_train.json` vs `..._seed13_train_stratified.json`):
   OOS recall 0.239 to 0.500, macro-F1 0.648 to 0.808, accuracy 0.782 to 0.870. **Worse: ECE after
   calibration 0.026 to 0.160** (val has 4 OOS templates). Still 20 of 46 OOS test rows routed numeric; the
   planner labels 24 of 300 OOS draws numeric. ADR-086. Part 2.
7. **Merge and schedule.** feat/ingest merged (fabc942). The daily schedule is `ENABLED` from the first apply at
   `cron(0 6 * * ? *)`, processing the previous day; the hourly probe stays `ENABLED` (5d913dd, ADR-084, a test pins it;
   `terraform fmt`, `validate` and the module's `terraform test` pass, 7 of 7). No apply. **The 06:00 hour is not
   measured:** the probe has not run, first-answer time is NOT MEASURED.
8. **Box.** Started 2026-12-05T22:33:24Z (start call), stop call 23:40:21Z, confirmed `stopped` 23:40:44Z, port-forward
   killed. `make test` 4476 passed, 2 skipped; `make lint` clean; `make check-gold` 6 files match.

## Remaining wrong FinanceBench rows (engine arm, 11)

Causes are read from `recall_in_context`, the answer text and the gold in `2026-12-05T23-20-19Z_engine-0.7.0_haiku.json`; they are my reading, not a labelled diagnosis.

| cause | rows |
|---|---|
| gold page not in context (`recall_in_context` 0.0) | fb-00283, fb-00603, fb-00669, fb-00685, fb-01328, fb-01936, fb-02419 |
| gold page in context, answer omits or reverses the gold conclusion | fb-00216, fb-00651 |
| no metric or convention for the question (item 3) | fb-01858, fb-04417 (fb-00685 also) |

## Other things found

- `tests/unit/eval/test_verifier_inject.py` broke when the trace was recaptured (the generator keeps only claims the verifier keeps, and the fixes keep more, so the seeded draw changes the ids Shekar is reviewing). The draft rows are a frozen artefact: the generator tests now read a pinned copy of the Sprint B trace (`tests/fixtures/verifier/gate0_dev_trace_rows_v1.json`), and the byte-equality test was replaced by one checking the committed rows are intact and are the file `injected_dev.json` was scored on. One generator guard tightened (`refs != {"x1","x2"}`). `eval/sets/drafts/analyst_v2/review_*.md` and the other hand-edited files were not touched.
- Open and describe-only: "points" wording for a change in a ratio; router ECE regression and the remaining OOS-to-numeric confusion; fb-00499 and fb-01346 in the verifier arm.
