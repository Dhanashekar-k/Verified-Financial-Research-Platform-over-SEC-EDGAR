# Sprint D: fixed before the first test result (2026-12-07/08)

Committed before any `--split test` run of this sprint. After the first result: no code, prompt, scorer, gold or config change, and no rerun of an arm.

## Gates checked
- `make check-gold`: 7 gold files match `eval/sets/CHECKSUMS`; `analyst_v2` matches its own CHECKSUMS.
- `docs/review/05_eval_design.md` sha256 `2fb884a4…3df` equals the pin in `eval/gen/analyst_v2_prereg.json`; last commit touching it is `226deee`.

## Estimate (budget $15)
Batch mode. Built from the tokens and dollars of the paid dev runs, scaled to the 790 test items; B1 on FinanceBench from the test PDFs' size (86 under the size cap, 19 over).

| arm | writer | estimate $ |
|---|---|---:|
| engine | Haiku | 0.75 |
| B0 | Haiku | 0.75 |
| B1, `analyst_v2` (228 applicable rows) | Haiku | 3.30 |
| B1, FinanceBench (long context) | Haiku | 3.30 |
| engine+verifier | Haiku | 0.25 |
| engine_nosql | Haiku | 1.40 |
| engine_nocalc | Haiku | 0.90 |
| **required** | | **10.65** |
| engine_noscope (optional 1) | Haiku | 0.40 |
| engine_nowide (optional 2) | Haiku | 0.50 |
| engine, Sonnet writer (optional 3): **left out**, does not fit | Sonnet | about 11 |
| engine+router, tau 0.7 (optional 4) | Haiku | 0.30 |
| **to be run** | | **11.85** |

Assumption: "added in this order only if the estimate fits" is read as a priority list, so the router arm (which fits) is run although the arm before it does not.

## Choices fixed now
1. **Commands:** `docs/review/run_sprint_d.sh <arm>`; one run per arm. Writer pinned on every arm; planner Haiku, judge Sonnet (registry defaults); `ef_search` 800, top-k 24, corpus version 1.
2. **B0 and B1 get an 8,192 output-token cap on every question**, the engine writer's cap (`inputs/answer_cap_8192.json` through the existing `--retry-failed`; the "BatchGaveUp" strings in it are not failures). On dev they ran at 2,048 and the truncated rows got a second pass; here there is no second pass. This favours the baselines.
3. **B1** is `longctx` on FinanceBench (told the document) and `b1` on `analyst_v2` (the gold filing's Items 7, 7A, 8; B, D and G not applicable). It is not defined for numeric, narrative or unanswerable.
4. **Tables:** `eval/final_report.py` (`make report`), committed here. It was checked on dev files only and reproduces the dev table of `docs/review/17_sprint_u_round2.md`.
5. **Pre-registered rule:** more correct and no more wrong than B0, on counts, per set; paired bootstrap 10,000 resamples, seed 13.
6. **Two streams at once:** the baselines run beside the engine arms with their own cassette and batch-state folder (`eval/cassettes/test_baselines`), so one run can never collect another's batch. The engine arms run one after another.
7. **Resume rule:** if infrastructure stops an arm, the same command is run again (answered rows replay from cassettes at $0, the rest are asked), the partial file moves to `interrupted/`, and the report says so.

8. **An `unpublishable/` file** (the harness's rule when any question errors with the verifier on; it also exits 2) is included in the tables, labelled as such, and **not rerun** unless the errors are infrastructure (rule 7). An exit 2 from the provenance or scoring-error gates is reported the same way, never rerun.
9. **Ingestion:** the 06:00 UTC run can add filings without changing the corpus version, so the harness cannot see it. Every arm records the facts and chunks counts at its start and end (`corpus_counts.jsonl`). The aim is to finish before 06:00; if the counts change, the report names the arms on each side. The schedule is not touched.
10. **Spend:** `spend.json` (`docs/review/sprint_d_records.py spend`) sums every new cassette plus failed usage, so an interrupted run's cost is not lost.

## What is not a first look, and other limits known now
- The legacy sets' test split (numeric 168, FinanceBench 105, narrative 35, unanswerable 35) was scored in M5 on 2026-11-26. This is a **second look**, and engine work after M5 drew on M5's test notes (`docs/milestones/M05-report.md`, "Test discipline").
- `analyst_v2` test has no earlier results file. The company list the engine reads includes two companies added because gold sets name them (ADR-108).
- The corpus is the live one: version 1, with the facts and chunks counts in `corpus_counts.jsonl`, including filings ingested daily since the dev runs and Exxon's history (ADR-108). The ingestion schedule runs at 06:00 UTC.
- The pre-registered pooling of family E with legacy narrative cannot be computed: narrative has no correct/wrong flag.
- The pre-registered set was not met in full (`eval/sets/analyst_v2/summary.json`): 598 single-turn drafted against 620, B3 18 of 40, G 30 of 40 conversations, E1 0 kept, no question written by a person (paraphrased 55.2%, template 44.8%, against 70 / 20 / 10), and the sector, fiscal-year and template quotas unmet.
