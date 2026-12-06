# Sprint C, part 1.5: fiscal-year naming, review tooling, display bugs, wrong answers, router, arms (2026-12-06)

Dev only; the test split was not run. Every number names its file. n = 45 FinanceBench dev rows, 72 numeric,
15 narrative, 15 unanswerable (legacy dev). Branch `feat/fast-finish`. Nothing was applied to AWS.

## Headline

**The pre-registered rule ("more correct and no more wrong than the baseline") is still not met, in either arm.**
The engine now has 16 correct and 8 wrong against B0's 13 and 6 (`eval/results/sprint_c_part1_5/finbench_dev_compare.json`).
Wrong fell from 11 to 8, but correct fell from 22 to 16 (paired difference -0.133, 95% CI -0.244 to -0.022): the
abstain rule bought fewer wrong answers at the price of more abstentions and some lost correct answers. The retrieval
gap was not closed (16 of 32 in context, was 17; no retrieval code was changed). Same 45 rows the fixes were found on,
so none of this is held-out evidence.

## Before and after (FinanceBench dev, n = 45)

| arm | correct | wrong | abstained | file |
|---|---|---|---|---|
| B0 naive RAG (not rerun, existing cassettes) | 13 | 6 | 26 | `2026-12-05T21-24-31Z_b0-0.2.0_haiku.json` |
| B1 long context (not rerun) | 30 | 6 | 9 | `2026-12-05T21-22-12Z_longctx-0.1.0_haiku.json` |
| engine, before (part 1) | 22 | 11 | 12 | `2026-12-05T23-20-19Z_engine-0.7.0_haiku.json` |
| **engine, after** | **16** | **8** | **21** | `2026-12-06T01-05-34Z_engine-0.7.0_haiku.json` |
| engine + verifier, before | 21 | 12 | 12 | `2026-12-05T23-26-42Z_engine-0.7.0_haiku_verifier.json` |
| **engine + verifier, after** | **16** | **8** | **21** | `2026-12-06T02-21-53Z_engine-0.7.0_haiku_verifier.json` |

Paired bootstrap (10,000 resamples, seed 13, per-row difference; `finbench_dev_compare.json`):

| comparison | correct | wrong |
|---|---|---|
| engine after minus before | -0.133 (-0.244 to -0.022) | -0.067 (-0.178 to 0.044) |
| engine+verifier after minus before | -0.111 (-0.244 to 0.000) | -0.089 (-0.200 to 0.022) |
| engine after minus B0 | +0.067 (-0.089 to 0.244) | +0.044 (-0.067 to 0.156) |
| engine+verifier after minus B0 | +0.067 (-0.089 to 0.222) | +0.044 (-0.089 to 0.156) |
| engine after minus B1 | -0.311 (-0.467 to -0.178) | +0.044 (-0.067 to 0.156) |

**Pre-registered rule: FAIL** for both arms (correct 16 > 13 passes, wrong 8 > 6 fails; neither difference to B0 is distinguishable from zero).

Other dev sets, engine arm (same files): numeric (72) 71 correct / 1 wrong before, 68 / 2 / 2 abstained after;
narrative 15 answered both; unanswerable 14 abstained + 1 wrong before, 15 abstained after (un-036 wrong to abstained).
The five numeric flips: num-0067 correct to wrong, num-0202 and num-0206 correct to abstained (all three are the legacy-gold
label disagreement of ADR-087, not engine errors: the gold uses the key as the year label); num-0227 correct to wrong and
num-0224 wrong to correct are the same writer defect in opposite directions ("(not computed)" left in a sentence; the
composer cassettes were re-recorded, so each row was a fresh sample).

## 1. Fiscal-year naming (ADR-087)

A year label is the company's own, read from its 10-Ks' `DocumentFiscalYearFocus` (majority over up to five filings), never
the calendar year of a period end. 22 of 496 companies end-year-name (shift 1); 3 are unverified (one 10-K) and keep shift 0
(`app/engine/plan/fiscal_label_shift.json`, evidence `eval/results/fiscal_labels/scan_2026-12-06.json`, 2,447 filings).
Engine: the user's label becomes a key per company (`label_shift`), composer, grounding and the verifier's year check show/accept
the own label; two conventions in one question with a year ask which period is meant. Tests (all pass): Salesforce
FYE 2022-01-31 = fiscal 2022 (key 2021), Best Buy fb-04417 FY2019 = key 2018, Home Depot (start-year) unchanged, Apple (December)
unchanged. **fb-04417 is now correct** (it needed the label mapping plus the "billion million" fix).

Generator and drafts: question text uses own labels; ids, `fiscal_years` and fact selection stay on keys; the draw runs on the old
key text so nothing moves by accident (`build_paired`), peer sets mixing conventions and rows that become near-duplicates are
replaced in their own slot. **42 of 568 numeric draft rows changed (A 20, B 6, C 2, D 11, F 2, G 1); ids and order are identical in every
family; every changed row names a shifted company** (computed from `eval/sets/drafts/analyst_v2/*.jsonl` before and after).
Changed ids, by file: `docs/review/11_changed_ids.txt`. `splits.json`: eight ids changed side (av2-A4-018, B2-025, D1-021, D2-009, D2-026, D3-023,
D3-024, G-019; all replaced slots, all in the changed list). `CHECKSUMS` lists the new hashes for family a, b, c, d, f, g and splits (family e: same 9f30c128...).
`family_e.jsonl`, `review_text.md` and `calibration_v3_relabel.md` are byte-identical to before (sha256 checked).

`review_numeric.md`: same 30 + 5 rows (ids equal to the old sheet), 3 rows differ in content: **av2-A4-014** (Salesforce, was
"fiscal year 2021", now 2022; the SQL value is unchanged, 6.0 billion is the year ended 2022-01-31), **av2-C3-022** (Walmart ROA,
fiscal 2023 now 2024), **av2-D2-045** (a replaced peer set). Four Jan/Feb year-end rows are still in the sample (rows 4, 10, 19, 24). All
35 verdicts are `pending`. Every row now has a line "Company's own year label: ...; 10-K cover: fiscal year ended <date>" (59 lines, all
with a cover date; `python -m eval.gen.review_fy_lines`). The hash binding still holds (checked with `compute_hashes`).

`fy_affected_text.md` (family E, **not edited**): 4 of 60 E questions name a key year for a shifted company: av2-E1-004 (Veeva),
av2-E2-016 (Microchip), av2-E2-017 (Best Buy), av2-E2-023 (McKesson, whose current text also says "fiscal 2021 ... (year ended March 31, 2022)").
Current and corrected questions are in `eval/sets/drafts/analyst_v2/fy_affected_text.md`.

Legacy gold that now disagrees with the rule (not edited): dev num-0067, num-0202, num-0206, nar-033; test (not run) num-0008, 0016, 0042, 0074,
0084, 0103, 0129, 0198, 0209, nar-030. FinanceBench itself mixes conventions (Ulta FY2023 = year ended Jan 2023), so fb-00603 stays wrong on principle.

## 2. Review tooling

(a) `adversarial_review.md` regenerated: same 20 rows in the same order, every verdict `pending`; every fact id of a base or changed
provenance now shows company, tag, the company's own period label (with the key) and value; every quote row shows the cited passage
(cut around the quote when over 2,500 characters). Step 1 changed no base claim of these 20 rows (the rows file `adversarial_claims.jsonl`
is byte-identical; `python -m eval.verifier_inject --sheet` rewrites only the sheet).
(b) `make calibration-relabel` (`eval/judges/relabel_apply.py`): reads the "New label:" lines, writes
`eval/judges/drafts/calibration_labeled.v3_relabel.jsonl`, never writes `calibration.jsonl`, exits 1 if a label is missing. Last run:
changed 0, kept 46, missing 0 (the user has not entered New labels yet, so it reflects no change). Commands it prints:

```
cp eval/judges/drafts/calibration_labeled.v3_relabel.jsonl eval/judges/calibration.jsonl
make kappa RESULTS=eval/results/2026-11-25T00-43-10Z_baseline-0.2.0_sonnet.json
uv run python -m eval.judges.calibrate kappa --judge eval/judges/drafts/calibration_v3_judge.jsonl --allow-n
```

## 3. Display text bugs (each with a test, `tests/unit/engine/test_display_text.py`)

"0.2% percentage points" (a `%` before "percentage points"/"points" is dropped), a margin change printed with `%` (now "0.2 percentage points"; new display
unit `points` for a change or difference of a percent-shown metric), and "$5.2 billion million" (a scale word after a display that already ends
in one is dropped). Not changed: `CalcDisplayUnit` in the answer contract.

## 4. Verifier

Diagnosed from saved traces first ($0). fb-00499 and fb-01346: `claims_dropped` 0 and every check passed; `verify_answer` re-renders the answer from the kept
claims' text, so composer prose that is not in a claim (fb-00499's "moderate rather than heavy") is not shown. That is by design, not a check bug, and no default
was chosen. In the rerun the engine arm itself is wrong on both (the writer's new wording), and the verifier arm differs from the engine arm on two rows:
fb-01346 wrong to correct and fb-01930 correct to wrong (the render drops "the 10-K describes this variation as 0%", the gold is "flat").
**One real verifier bug found and fixed (ADR-089):** fb-03718 (Lockheed 2-year CAGR) was dropped for `nothing supports: 2`: "2-year" read as a quantity.
`numbers.py` now classifies a hyphen-joined period length as a label (tests in `test_numbers.py`). Injected set rescored
(`eval/results/verifier/injected_dev_2026-12-06.json`): 229 of 229 errors caught, in-plan 26 of 26, 0 of 60 controls flagged, same as before.

## 5. The wrong answers (the headline problem)

Causes of the 11 (part 1) and what was done:

| cause | rows (before) | done |
|---|---|---|
| naming / display | fb-04417 | **fixed** (own label + display bug): now correct |
| writer states the material lacks the answer and still gives a related claim | fb-00216, 00283, 00651, 00669, 00685 (also 01936, 02419 with the gold page absent) | ADR-088 (written before the rerun), rule 6 of the composer |
| gold page not in context | fb-00283, 00603, 00669, 00685, 01328, 01936, 02419 | not fixable by ranking, see below |
| no metric / convention | fb-01858, fb-00685 | left (policy) |

**ADR-088 result (measured once, on the same 45 rows):** 4 wrong rows became abstained (fb-00669, 00685, 01936, 02419), 1 wrong became correct (fb-04417), and
**the rule also moved correct answers**: fb-00746 and fb-01319 (gold: "there are none" and "0") became refusals ("the material does not identify...", the rule
read an absence as a missing answer); fb-00499 and fb-01346 became wrong (hedged wording / 2.4 against the gold's 20%-to-23%); fb-00382 and fb-04980 became
abstained because the re-sampled writer left an unfillable `{c1}` or a calc input whose quote did not contain its number (a calculation could not be checked);
fb-04784 became abstained because with the right years (Walmart FY2019 = key 2018) the compiler refuses on conflicting revenue tags
(`RevenueFromContract...` 510,329 against `Revenues` 514,405 million), the known revenue-resolver defer. Because every composer cassette was re-recorded
with the new prompt, per-row flips on rows no fix touched are partly writer resampling (+/- 2 rows per set), so the split of -6 correct between the rule
and noise is **not separable from these data**. ADR-088's own trigger ("if correct falls by more than wrong falls, revert") is met on FinanceBench (-6 against -3); I did
not revert it or choose: reverting is `git revert` of commit 2d740cd (the old cassettes still exist). A narrower rule ("absence of the item is an answer: say none or zero")
is the obvious next candidate, but it is derived from these dev rows and was not measured.

**Retrieval gap:** the right page reaches the writer for 16 of 32 (was 17; target about 24). Nothing in retrieval changed. Part 1 showed that for 10 of the 15 misses
no copy of the gold page is in the corpus in any form (`docs/review/edgar_copy_audit_sprint_c.txt`), so the lever is ingesting those pages, not ranking; I did not tune
top-k or the context size (that is the part 2 tuning round and would be fitting to the 45 rows). **Target not reached; not attempted beyond the diagnosis.**

Remaining wrong (8, engine after): fb-00216 (quick-ratio definition, page in context), fb-00283, fb-00603, fb-01328 (page not in context), fb-00651 (page in context, reversed
conclusion), fb-00499, fb-01346 (writer wording), fb-01858 (no dividends-per-share metric).

## 6. Router (`docs/review/11_router_part.md`, `eval/results/router/2026-12-06_seed13_recalibrate.json`)

All router tables: **held-out rows are synthetic and planner-labelled.** Calibration refit on val only: temperature scaling chosen over Platt (val out-of-fold ECE
0.069 against 0.157); test ECE **0.160** (T = 1.804), i.e. no better than the 0.160 after class weights (0.026 before them); no calibration at all scores 0.044 on test, which I did not
adopt because that choice would use the held-out rows. Cause: val top-class accuracy 0.705 against test 0.870 (val has 4 out-of-scope templates). Router-only tau sweep on the held-out rows (no tau chosen): classifier-decided share 0.857 at tau 0.5,
0.501 at 0.7, 0.207 at 0.9, 0.083 at 0.95; macro-F1 on decided rows 0.850, 0.968, 1.000; out-of-scope recall 0.326 at 0.5 then 0.304 (14 of 46); out-of-scope sent to numeric 0.261 at 0.5,
0.043 at 0.7, 0 at 0.9. An out-of-scope class weight / probability multiplier did not clear the 0.01 CV margin and was not adopted.

## 7. Ablation arms

`engine_nosql`, `engine_nocalc` and `engine_nowide` were already wired (`app/engine/factory.py`, `eval/run.py`; not `eval/systems.py`). Smoke test, 3 FinanceBench dev rows each (live, $0.0133, $0.0101, $0.0081), 0 errors:
`eval/results/sprint_c_part1_5/*engine_no*.json`. Not scored as ablations (3 rows).

## 8. Money, box, AWS

API spend, from the results files: engine rerun $0.1487, engine + verifier $0.0374, verifier after the ADR-089 fix $0.0013, three smoke runs $0.0315 = **$0.2189**. The analyst_v2 paraphrase
batches of the regeneration ran twice (the first run on a perturbed draw): the harness reports $0.00008 for the final run; the first run's cost is **NOT MEASURED** (worst-case estimates printed: $0.037 set + $0.070 router pool).
Total at most about $0.33 of the $3 allowance. Box: see `docs/review/box_sessions.json` (dollars NOT MEASURED).
`make tf-plan` (dev root; includes serving, cdn, ingest, app registry/secrets, GitHub OIDC): **50 to add, 3 to change, 0 to destroy**, nothing applied. By module: ingest 34 add, app_secrets 7, cdn 3, github_oidc 3, app_registry 2, serving_db 1 add (Elastic IP) and 2 change (box security group gains port 80 from CloudFront; data IAM policy), lake 1 change (lifecycle).
Estimated always-on cost, from AWS list prices (not measured): an Elastic IP on a stopped box $0.005/hour = $0.12/day, 2 CloudWatch alarms $0.007/day, so **about $0.13/day**; everything else is pay-per-use (CloudFront, Lambda, SQS, SNS, Step Functions, the hourly probe and daily schedule, log storage).

## Limits and skipped

- The compiler's own error-note strings still print keys (`_period_label` in `compiler.py`, Shekar's); accepted.
- A question that names two conventions and a year asks which period is meant (per-company periods would be a contract change); the message names the question's companies.
- Found by the reviewer subagent and logged, not fixed (ADR-087 "Limits found in review"): a question naming no company and a year ("which company had the highest revenue in fiscal 2022") is resolved as keys but shown in labels; the key is accepted as well as the label by the year checks (pinned by a test); the generator's invariance holds on the real data, not by construction at a high shift share, and a replaced slot with no replacement would shift later ids (0 of 14 happened).
- The ADR-089 period-length rule can hide a wrong "5-year" for a 2-year CAGR; the injected set has no such error type, so that limit is NOT MEASURED. ADR-090 and the contract (`05_data_contracts.md` 4.2) now record the `points` display unit.
- Fixed after the review: the mixed-convention message and the review-sheet lines said every shift-0 company names years by the year it begins in (false for December, June, September year ends); ADR-087 said 498 companies, the scan covers 496; the ADR-088 measured result and revisit trigger are now written into the ADR.
- Not done: moving the retrieval gap; any tau choice; the router `real_test`; `eval/sets/drafts/analyst_v2_fy_staging/` and `eval/sets/drafts/zz_new/` (untracked scratch from the regeneration) could not be deleted (`rm` was blocked): delete them by hand.
- Not run: test split, anything under gold, `terraform apply`.
