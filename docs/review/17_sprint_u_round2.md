# Sprint U, fix round 2 (2026-12-07)

Part A fixed six known items (ADR-105 to ADR-108). Part B fixed what a day of tester traffic showed (ADR-109). Both ship together as v0.4.0.

**Dev is optimistic.** Round 1's fixes were found on dev, and part B's were found on the tester questions it is measured on below. Neither is an estimate for unseen questions. The test split was not run.

Gold caveat (ADR-094): family E text, 14 legacy year labels, 4 numeric rows and 12 judge relabels were checked by Claude, not Shekar. None of those is "human-verified". The tester triage labels were written by Claude (in Cowork), with numbers spot-checked from memory, not against the filings.

## 1. Dev: engine before and after

- **before:** `eval/results/sprint_u_round2/rescored/2026-12-07T14-38-46Z_engine-0.7.0_haiku.json` (the v0.3.0 answers under today's scorer)
- **after:** `eval/results/sprint_u_round2b/2026-12-07T21-38-30Z_engine-0.7.0_haiku.json` (Haiku writer, corpus 1, verifier off)
- **B0, B1 (not rerun):** `eval/results/sprint_u_round2/rescored/` (`...14-34-14Z_b0...`, `...14-34-57Z_b1...`); FinanceBench B0 `eval/results/2026-12-05T21-24-31Z_b0-0.2.0_haiku.json`
- Tables: `uv run python docs/review/report_tables_sprint_u2.py`

The difference covers parts A and B together. Correct / wrong / abstained (+ errors; "None" is a family the system does not run).

| family (dev n) | engine before | engine after | B0 | B1 |
|---|---|---|---|---|
| A single value (34) | 29 / 1 / 4 | 30 / 1 / 3 | 5 / 1 / 28 | 17 / 2 / 13 +err 2 |
| B change over time (24) | 22 / 0 / 2 | 24 / 0 / 0 | 5 / 2 / 14 +err 3 | None 24 |
| C ratio (40) | 35 / 3 / 2 | 37 / 3 / 0 | 4 / 0 / 36 | 23 / 10 / 6 +err 1 |
| D compare, rank (37) | 21 / 14 / 2 | 25 / 12 / 0 | 0 / 0 / 37 | None 37 |
| E text (8) | 8 / 0 / 0 | 8 / 0 / 0 | 1 / 1 / 4 +err 2 | 5 / 0 / 1 +err 2 |
| F edge cases (33) | 14 / 5 / 14 | 14 / 5 / 14 | 1 / 2 / 30 | 11 / 1 / 9 +err 4, None 8 |
| G conversations (23 turns) | 16 / 7 / 0 | 14 / 9 / 0 | 0 / 2 / 21 | None 23 |
| FinanceBench dev (45) | 24 / 13 / 8 | 25 / 12 / 8 | 13 / 6 / 26 | - |
| **all (244)** | **169 / 43 / 32** | **177 / 42 / 25** | | |

**Pre-registered rule ("more correct and no more wrong than B0", FinanceBench dev): still fails.** 25 correct against 13, but 12 wrong against 6.

Thirteen questions changed state. Ten improved: six abstained to correct, and three D1 questions and `fb-01346` wrong to correct. Three got a worse state, none from a wrong figure. No scorer or gold was changed.

| id | change | what happened |
|---|---|---|
| `av2-D3-012` | abstained to wrong | A short company name now resolves. The company and both figures match gold; the scorer reads the primary claim, which is the ranking figure, not the revenue asked for. |
| `av2-G-022#t1` | correct to wrong | Same answer text. The new end-date caveat names the other two companies, so the scorer cannot tell which was picked. |
| `av2-G-008#t2` | correct to wrong | The writer used short company names the scorer does not match. Both the old and new answer list highest first although "same direction" means lowest first, so the old "correct" overstated it. |

Run cost: $0.0209 (`cost.total_usd`; unchanged requests replayed from cassettes). One wording pattern was widened after this run; it matches none of the 244 dev questions.

## 2. The tester questions

All tester questions of 2026-12-07 through the new build, follow-ups chained as the page sends them. Counts: `eval/results/users/2026-12-07_replay_counts.json` (`uv run python docs/review/tester_replay_counts.py`; the question files are git-ignored). Both sides are live model calls, so some differences are the writer's run-to-run variation.

| triage label | rows | refused before | refused after |
|---|---|---|---|
| wrong refusal: company name | 9 | 9 | 1 |
| wrong refusal: different fiscal calendars | 2 | 2 | 0 |
| wrong refusal: follow-up or growth, shifted fiscal year | 2 | 2 | 0 |
| wrong refusal: end date read as a year | 1 | 1 | 0 |
| correct refusal | 24 | 24 | 23 |
| ok | 60 | 0 | 0 |
| all others (wording, partial, citation, caveat only) | 20 | 0 | 0 |
| **total** | **118** | **38** | **24** |

- **Wrong refusals:** 13 of 14 now answer. The one left names a company that now resolves and asks for a margin the filings do not give.
- **Correct refusals:** one row answered, from the year-earlier filing and saying so. Its request did not change; of three reruns, one answered and two refused.
- **ok rows:** none changed between answering and refusing. Three dropped a figure the earlier answer had: two are the same narrative question, and one lost a sentence the writer left unfinished (a rerun gave the earlier answer).
- **Worse, outside the ok rows:** one comparison now states the change and percent but not the two amounts.
- One row was rerun after a fix found while reading these (asking to "cite" a ratio's inputs).
- Answers naming "XBRL": 5 before, 0 after. Answers mentioning a restatement: 8 before, 2 after.

Cost of the replay: $0.1025.

## 3. What changed

See ADR-109. Company short names and lower-case tickers; each company's own fiscal-year label in comparisons, with end dates stated; follow-ups and "quarter ending" wording; code-written figures when the writer states none; a ratio's inputs when asked; restatement notes only at a visible difference; reader wording; a thumbs click saves at once.

A review before the commit found eleven problems in the first version, among them mixed-calendar searches reading year labels as year keys and a wording rule that could cut a true sentence. All were fixed and tested before the measurements.

## 4. Not fixed

- **General Mills dividends** fell to text because the catalog's `dividends_paid` lists one tag and the company files another (`PaymentsOfDividends`). Not a period bug. Changing the catalog would change the verified-metrics hashes.
- **Walmart gross margin** is the known conflict between two revenue tags (ADR-042/043).
- A filing's period ends are rounded to the month end in the source data, so they are written "about the end of <month>".
- Some phrasings still keep a minus sign beside a word like "change", and the replaced wording can read stiffly ("the structured financial data result").
- A follow-up after a relative question about two differently-labelled companies carries no year, so the system may ask again.

## 5. Release

- `make test lint check-gold` on the reviewed code: 4894 passed, 2 skipped; ruff and mypy clean; 7 gold files match `CHECKSUMS`. Two small commits followed; CI (`lint-and-test`) passed on the pull request with them.
- Pull request #1 merged to `main`. The branch rule also asks for a code-owner review that the author cannot give, so it was merged with the admin right, as Shekar chose when asked.
- Tag `v0.4.0` (`bdc601f`); deploy run 47941348765 succeeded; `/v1/health` through CloudFront reports `0.4.0`.
- Answer cache: 116 live entries expired. Daily spend cap 5.00 and writer Haiku (`planner`), checked in the box file and the running container.
- Smoke in a headless browser on the live page (`eval/results/sprint_u_round2b/smoke_2026-12-07_v0.4.0.json`): a lower-case ticker question and a comparison across fiscal calendars both answered; the thumbs click saved at once and the comment updated the same row (`database_after.feedback_rows`: one). Two asks, $0.0022; the smoke key (tenant `smoke-v040`) is revoked. The box is left running.

**Spend:** dev rerun $0.0209, tester replay $0.1025, smoke $0.0022. A few development checks also called the model and were not all metered; they were a few cents at most. The cap given was $5.

