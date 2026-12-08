# Sprint D: the test split, run once (2026-12-07/08)

Full tables with paired-bootstrap 95% intervals: `eval/results/test/tables.md` (data: `tables.json`; also in `docs/results.md`), built by `make report` from `eval/results/test/*.json`. What was fixed before the first result: `eval/results/test/PRERUN.md` (commit 4321188).

**The result in one paragraph.** On the pre-registered rule ("more correct and no more wrong than B0") the engine as shipped **fails on `analyst_v2` as a whole and on FinanceBench**, and **passes on legacy numeric**. It answers far more questions correctly than B0 on all three, and on `analyst_v2` and FinanceBench it also states more wrong answers, because B0 mostly abstains. B1, which is told which filing to read, beats the engine on FinanceBench.

## 1. What was run

- Gates before the first run: `make check-gold` clean; the `05_eval_design.md` sha256 matched its pin.
- Each arm ran once, in batch mode, with the writer pinned to Haiku. No code, prompt, scorer, gold or config changed after the first result, and no arm was rerun.
- Required: B0, B1 (FinanceBench long context and the applicable `analyst_v2` items), engine as shipped (scope on, verifier off, router off), engine+verifier, `engine_nosql`, `engine_nocalc`.
- Optional: `engine_noscope`, `engine_nowide` and the engine with the router at tau 0.7. The Sonnet-writer arm was left out: its estimate (about $11) did not fit the budget.
- No run was interrupted or resumed. `engine_noscope` exited 2 with the console message `FAIL: nar-030 breaks the provenance contract: ['c1: a numeric claim without fact-id provenance']` (the result file does not store it). The file is complete and is reported as it is.
- Corpus: version 1; facts and chunks counts at the start and end of each arm are in `eval/results/test/corpus_counts.jsonl`. The counts did not change across the sprint, and the last arm ended at 04:45 UTC, before the 06:00 ingestion.
- Spend: $10.68 of a $15 budget (`eval/results/test/spend.json`). A call replayed from an earlier arm's cassette costs nothing, so a later arm's file shows less than the arm would cost alone.

**Read these before the numbers.**
- `analyst_v2` test is a first look. numeric, FinanceBench, narrative and unanswerable are a **second look**: M5 scored them on 2026-11-26, and later engine work drew on M5's test notes.
- **Gold (ADR-094).** Family E is LLM-drafted and Claude-reviewed, not human-verified. Of 35 sampled numeric rows of `analyst_v2` 31 were checked by the owner and 4 by Claude. 14 legacy fiscal-year labels (10 in test) and 12 judge relabels were checked by Claude.
- **Judge.** FinanceBench, E and F4 are judged by a model: kappa **0.685** on the owner's labels only, **0.776** with the labels at HEAD (`eval/results/sprint_c_part2b/judge_kappa_v3_two_label_sets.json`). Not measured on test answers. The narrative judge is uncalibrated.

## 2. The pre-registered rule, per set

Counts are correct / wrong / abstained. Differences are engine minus B0 in percentage points, paired bootstrap, 95% CI.

| set | n | B0 | engine | correct diff | wrong diff | rule |
|---|---:|---|---|---|---|---|
| `analyst_v2` A-F (single turn) | 387 | 38 / 19 / 330 | 294 / 48 / 45 | +66.1 [+61.2, +70.8] | +7.5 [+3.6, +11.4] | **fails** |
| `analyst_v2` G (turns) | 60 | 1 / 3 / 56 | 36 / 24 / 0 | +58.3 [+45.0, +71.7] | +35.0 [+21.7, +48.3] | **fails** |
| FinanceBench (second look) | 105 | 30 / 8 / 67 | 68 / 25 / 12 | +36.2 [+25.7, +46.7] | +16.2 [+6.7, +25.7] | **fails** |
| numeric (second look) | 168 | 12 / 6 / 150 | 160 / 5 / 3 | +88.1 [+83.3, +92.9] | -0.6 [-4.2, +3.0] | passes |
| unanswerable (second look; right / wrong) | 35 | 34 / 1 | 31 / 4 | -8.6 [-20.0, +2.9] | +8.6 [-2.9, +20.0] | **fails** |
| narrative (second look) | 35 | - | - | - | - | cannot be applied |

The rule is on counts. For numeric the wrong-answer difference is one question and its interval spans zero.

Narrative has no correct/wrong flag. Gold-point coverage: engine 54.8% [44.0, 65.2], B0 47.1% [32.9, 61.4], difference +7.6 [-7.1, +22.4].

## 3. Every family

| family (test n) | B0 | B1 | engine | engine+verifier | `engine_nosql` | `engine_nocalc` | engine vs B0 |
|---|---|---|---|---|---|---|---|
| A lookup and periods (76) | 10 / 0 / 66 | 29 / 12 / 31, 4 err | 73 / 0 / 3 | 73 / 0 / 3 | 1 / 52 / 23 | 73 / 0 / 3 | passes |
| B change over time (64) | 2 / 7 / 55 | n/a | 62 / 1 / 1 | 62 / 1 / 1 | 10 / 25 / 29 | 63 / 0 / 1 | passes |
| C ratios (80) | 12 / 3 / 65 | 46 / 14 / 18, 2 err | 68 / 12 / 0 | 67 / 12 / 1 | 15 / 20 / 45 | 66 / 14 / 0 | fails |
| D cross-company (73) | 0 / 1 / 72 | n/a | 48 / 24 / 1 | 39 / 33 / 1 | 3 / 40 / 30 | 50 / 22 / 1 | fails |
| E text (17) | 9 / 4 / 4 | 8 / 5 / 4 | 12 / 5 / 0 | 15 / 2 / 0 | 12 / 5 / 0 | 15 / 2 / 0 | fails |
| F robustness (77) | 5 / 4 / 68 | 29 / 4 / 18, 4 err, 22 n/a | 31 / 6 / 40 | 32 / 5 / 40 | 13 / 14 / 50 | 32 / 6 / 39 | fails |
| G conversations (60 turns) | 1 / 3 / 56 | n/a | 36 / 24 / 0 | 33 / 27 / 0 | 1 / 29 / 30 | 40 / 20 / 0 | fails |
| FinanceBench (105) | 30 / 8 / 67 | 74 / 10 / 2, 19 err | 68 / 25 / 12 | 62 / 30 / 13 | 64 / 30 / 11 | 54 / 39 / 12 | fails |
| numeric (168) | 12 / 6 / 150 | n/a | 160 / 5 / 3 | 156 / 8 / 4 | 8 / 63 / 97 | 163 / 3 / 2 | passes |

In family F an abstention is often the right answer. F1 to F3 (39 questions where it is): B0 abstains on all 39, the engine on 38, so the engine fails the rule there too.

### The optional arms

| set | engine | `engine_noscope` | `engine_nowide` | router @0.7 |
|---|---|---|---|---|
| `analyst_v2` A-F | 294 / 48 / 45 | 293 / 49 / 45 | 297 / 43 / 47 | 294 / 48 / 45 |
| `analyst_v2` G | 36 / 24 / 0 | 36 / 24 / 0 | 36 / 24 / 0 | 36 / 24 / 0 |
| E text (17) | 12 / 5 / 0 | 11 / 6 / 0 | 15 / 2 / 0 | 12 / 5 / 0 |
| FinanceBench | 68 / 25 / 12 | 61 / 25 / 19 | 64 / 23 / 18 | 68 / 25 / 12 |
| numeric | 160 / 5 / 3 | 160 / 5 / 3 | 160 / 5 / 3 | 160 / 5 / 3 |
| F1-F3 (right / stated a value) | 38 / 1 | 37 / 2 | 39 / 0 | 38 / 1 |
| unanswerable (right / stated a value) | 31 / 4 | 31 / 4 | 32 / 3 | 31 / 4 |
| narrative coverage | 54.8% | 64.3% | 59.5% | 56.2% |

- **Scope off:** FinanceBench -6.7 correct [-13.3, +0.0]. Narrative coverage is higher with it off, on an uncalibrated judge.
- **Wide search off:** no measurable difference on any pooled set. It passes the rule on family F (31 correct / 4 wrong against B0's 5 / 4) where the shipped engine does not.
- **Router:** the same correct and wrong counts as the engine on `analyst_v2`, numeric and FinanceBench. The classifier decided the route for 528 of 790 items and the planner for 223 (`route_source`; 39 have none). Live latency and live calls saved are NOT MEASURED.

### Where a baseline wins

- **FinanceBench, B1:** 74 correct / 10 wrong against the engine's 68 / 25. Wrong difference B1 minus engine -14.3 [-23.8, -5.7]; correct difference +5.7 [-4.8, +16.2]. B1's 19 errors are documents over its size cap.
- **Family F, B1** passes the rule against B0 on the 55 questions it applies to; the engine does not (6 wrong against 4).
- **Rightful abstention, B0:** 39 of 39 on F1 to F3 and 34 of 35 on unanswerable, against the engine's 38 and 31.
- **Fewer wrong answers, B0:** on C, D, E, F, G and FinanceBench B0 states fewer wrong answers than the engine, mostly by abstaining.

### What the arms show

- **SQL path (`engine_nosql`):** removing it takes `analyst_v2` A-F from 294 to 54 correct and from 48 to 156 wrong, and numeric from 160 to 8 correct. On FinanceBench the difference is small and its interval spans zero (-3.8 correct [-10.5, +2.9]).
- **Calculator (`engine_nocalc`):** it matters on FinanceBench (68 to 54 correct, 25 to 39 wrong). On `analyst_v2` and numeric, removing it did no measurable harm (A-F +1.3 correct [-1.0, +3.6]).
- **Verifier:** worse on FinanceBench (-5.7 correct [-10.5, -1.9]), on numeric (-2.4 [-4.8, -0.6]) and on family D (-12.3 [-20.5, -5.5]); higher on E (+17.6 [+0.0, +35.3], n 17, the interval touching zero). It stays off.

### Answered precision (secondary, **post hoc**: not in the pre-registration)

Correct / (correct + wrong), with the number answered.

| set | B0 | B1 | engine |
|---|---|---|---|
| `analyst_v2` A-F | 66.7% (57) | 76.2% (147) | 86.0% (342) |
| `analyst_v2` G | 25.0% (4) | - | 60.0% (60) |
| FinanceBench | 78.9% (38) | 88.1% (84) | 73.1% (93) |
| numeric | 66.7% (18) | - | 97.0% (165) |

The engine refused 3.6% of answerable questions, the verifier arm 4.0% and B0 79.8% (`sets.answerable_false_refusal` in each result file).

## 4. What the engine's wrong answers were

**Claude's reading of the rows after the run. It is not a score and changes no number above.** Only the engine's rows were read, and not against the filings, so it cannot be used to compare arms. FinanceBench (25 wrong) and E (5) were not read.

| set | wrong | what the rows show |
|---|---:|---|
| D | 24 | **23 state the gold's winner or order and the figure asked for.** The scorer missed them: 8 rankings and 3 other rows write a company's short name that the scorer does not match or give a direction it cannot read; 3 "which is higher, and by how much" rows and 9 "which is highest, and what was its X" rows have the right figure in a claim other than the primary one, which is all the scorer reads. 1 is a wrong figure ($1.2 million for a company's current debt; gold $2.1 billion). |
| G | 24 | 9 read as right and missed the same way (6 short names, 3 direction). **15 are engine errors:** 7 take "the first and last of them" as the order the companies were named, not the earlier ranking; 7 follow-ups saying "its" after a "which company" question answer for every company, because the engine does not know which company won; 1 ranks in the opposite direction. |
| C | 12 | 4 day-count ratios state the gold value but the claim carries the unit `ratio`, which the scorer cannot read as days. 6 state the default value without saying which definition, which the pre-registered rule counts as wrong. 2 give a different debt figure for one company. |
| F | 6 | 4 "no period named" rows: the engine answers fiscal 2025, the latest filed; gold was fixed at fiscal 2023. 1 states related figures where gold expects "not reported". 1 premise question judged incorrect. |
| numeric | 5 | 3 give the dollar change where the percent change was asked. 2 comparisons use a different figure for the second company than gold; the arithmetic points to a different fiscal year, not checked. |
| B | 1 | The answer states the trend, the peak and the number of increases; the scorer read neither of the last two. |
| unanswerable | 4 | Each says the premise is false or the figure is not reported, but as an answer with other facts, not a refusal. |

Rows behind the counts (`av2-` omitted):
- D, 23 read as right: short name or direction D2-017, 025, 030, 031, 032, 035, 039, 040, D1-025, D3-015, 025; primary claim D1-011, 019, 024, D3-013, 016, 026, 029, 030, 033, 034, 035, 040. Wrong figure: D2-023.
- G: missed names G-010 t1, t2, 012 t2, 015 t1, t2, 018 t1; direction wording 023 t1, 024 t1, 028 t1. Engine: "first and last" t3 of 010, 011, 012, 015, 016, 017, 018; "its" 023 t2, 026 t2, t3, 027 t2, t3, 028 t2, t3; opposite direction 018 t2.
- C: day unit C4-006, 012, 018, 023; definition not stated C3-021, C4-009, 020, 021, 022, 024; different figure C2-020, 022.
- F: F5-011, 013, 015, 018; F1-024; F4-012. B: B2-019. numeric: num-0123, 0133, 0173; num-0215, 0219. unanswerable: un-014, 031, 037, 040.

On D the verifier turned 9 correct answers into wrong ones. The 4 of them read had been re-rendered as one line per figure, dropping the words that say which company is highest or shortening names.

## 5. Bugs and gaps found, not fixed

1. **Scorer, company names:** a ranking that writes "Occidental Petroleum" for `OCCIDENTAL PETROLEUM CORP /DE/` can be read as not naming it.
2. **Scorer, two-part questions:** "which one, and what was X" is scored on the primary claim only.
3. **Day-count units:** the composer writes days-sales-outstanding claims with unit `ratio`; the scorer then cannot match them. This also touches the page's claim units.
4. **Follow-ups:** "first and last of them" and "its" are not resolved against the previous answer.
5. **Percent change:** three numeric questions asking for a percent got the dollar change.
6. **Company names in questions:** `J.B. Hunt Transport Services, Inc.` was not recognized and the engine asked "did you mean".
7. **B1:** 10 `analyst_v2` rows error because no Items 7, 7A or 8 chunks are on record for that company and year (av2-A1-020, A1-027, A3-007, A3-015, C1-021, C5-008, F1-014, F4-010, F4-022, F4-023).
8. **`analyst_v2` F5 gold** assumes the corpus ends at fiscal 2023; the live corpus does not.
9. **Provenance:** with scope off, `nar-030` returned a numeric claim without fact-id provenance.

## 6. Tester study (2026-12-07, counts only)

Sources: `eval/results/users/2026-12-07_usage.json`, `_triage.jsonl`, `_replay_counts.json`. The question files are not in the repository.

| | testers | questions | refused before part B | unnecessary refusals |
|---|---:|---:|---:|---:|
| external | 9 | 106 | 36 | 14 |
| the owner's own session (tester-11) | 1 | 12 | 2 | 0 |
| all | 10 | 118 | 38 | 14 |

- **Refusals, same 118 questions:** 38 before the part B fixes, 24 after. 13 of the 14 unnecessary refusals now answer (whether those new answers are correct was not checked). Of the 24 correct refusals, one now answers. 4 replayed answers dropped a figure the earlier answer had.
- **Labels (all 118):** ok 60, correct refusal 24, wording 15, unnecessary refusal 14, partial 3, no answer 1, citation 1.
- **Latency (all 10, live):** p50 4,409 ms, p95 12,993 ms. The live writer changed from Sonnet to Haiku that day and the counts do not split by writer.
- **Helpful rate:** NOT MEASURED (0 rated; the rating needed a second click, fixed in v0.4.0).
- 41 questions from internal smoke and load keys are excluded.
- **Caveats:** Claude labelled the triage, with numbers spot-checked from memory, not against the filings. The "after" counts are optimistic: the fixes were found on these same questions.

## 7. Other limits

- The pre-registered set was not built in full (`eval/sets/analyst_v2/summary.json`): 598 single-turn drafted against 620, B3 18 of 40, G 30 of 40 conversations, E1 0 kept, no question written by a person, and the sector, fiscal-year and template quotas unmet.
- The pre-registered pooling of family E with legacy narrative cannot be computed: narrative has no correct/wrong flag.
- B0 and B1 got an 8,192 output-token cap on every question, which favours them against their dev runs. B1 is told the filing; the engine is not.
- The company list the engine reads includes two companies added because gold sets name them (ADR-108). The corpus is the live one, including filings ingested since the dev runs.
- Latency in the eval files is batch mode and says nothing about live latency.
- `make report` also regenerated the older dev block of `docs/results.md`, which had not picked up the 2026-12-06 dev runs; the dev rows that changed there are not from this sprint. It also now reads `kappa NOT MEASURED` (and NOT MEASURED for n, rubric and judge model) where it showed the earlier judge's 0.646, because `eval/judges/kappa.json` has since been replaced; the hand-written text lower in that file still quotes 0.646.
