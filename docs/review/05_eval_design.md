# 05. Eval set redesign: `analyst_v2`

**Status: design, proposed 2026-12-03. Nothing has been generated.** This file is the pre-registration: once you accept it, commit it unchanged, and the generator records that commit's sha in its summary. Task 5b (building the set) is blocked at three gates and was not started; see the last section.

## The five findings that matter

1. **[Likely] 150 questions is not what looks small.** FinanceBench's public set is 150 expert-written questions and nobody discounts it for size. What a careful reader will discount in the current eval is (a) intervals of about ±13 points on a 45-question dev split, (b) 240 numeric questions that come from 4 templates over 17 metrics, and (c) the absence of any question a naive system could not in principle answer from one page. Put the interval on the resume, not the count.
2. **[Certain] The number that matters is test items per reported family, and the target is about 80.** That gives ±11 points on a single rate and enough power to see a 20-point paired difference. The design below is 620 single-turn questions in six families, 434 of them test.
3. **[Certain] Your three hours of hand verification buy 60 text items and a 30-row spot check of the numeric gold.** That makes the text family the smallest and the least precise. The design says so in its own results table instead of hiding it.
4. **[Certain] The gold must not be computed by the engine's own compiler.** The current numeric gold shares the engine's tag rules, which is why 96.4% reads as "agrees with the source". The new generator has its own SQL, takes only facts that appear on the face of a primary statement, and checks every input against SEC companyfacts.
5. **[Likely] The most credible 25 items you can add are ones your sister writes.** Questions from a practising analyst, with gold computed by SQL, are the one part of this set no template can imitate. They also give the origin story a number.

## Sizing

| Quantity | Value | Basis |
|---|---|---|
| Half-width of a 95% interval on one rate, n = 80 | ±11.0 points at p = 0.5; ±8.8 at p = 0.8 | 1.96 × sqrt(p(1 − p)/n) |
| Same, n = 434 (all test items) | ±4.7 points at p = 0.5 | |
| Paired difference detectable with 80% power, n = 80 | about 20 points when 40% of pairs disagree | McNemar: n ≈ 7.85 × d / Δ² |
| Same, n = 434 | about 8 points when 30% of pairs disagree | |

So: **overall claims to within 5 points, family claims only when the gap is 20 points or more.** Anything finer needs more items than you have time to verify.

## Families and counts

Dev fraction 0.3, as now. "Test" is the count after the split.

| Family | Subtype | Items | Test | Gold |
|---|---|---:|---:|---|
| **A. Lookup and period mechanics** | A1 single fact, as originally reported | 30 | | SQL |
| | A2 single fact, restated: latest value and the as-filed value | 25 | | SQL, both versions |
| | A3 quarters: a discrete quarter, and Q4 as fiscal year minus nine months | 30 | | SQL |
| | A4 fiscal-calendar traps: January and February year ends, 52/53-week years | 25 | | SQL |
| | | **110** | **77** | |
| **B. Change over time** | B1 year-over-year change, amount and percent | 35 | | SQL |
| | B2 trend over 3 to 5 years: direction, peak year, number of increases | 35 | | SQL |
| | B3 CAGR over 3 or more years | 40 | | SQL |
| | | **110** | **77** | |
| **C. Derived ratios** | Liquidity: current ratio, quick ratio, working capital | 24 | | SQL, formula below |
| | Leverage: debt to equity, debt to assets, interest coverage | 24 | | |
| | Profitability: ROA, ROE, margins | 24 | | |
| | Efficiency: asset turnover, inventory turnover, days sales outstanding | 24 | | |
| | Cash flow: free cash flow, capex intensity, payout ratio | 24 | | |
| | | **120** | **84** | |
| **D. Cross-company** | D1 two-company comparison | 25 | | SQL |
| | D2 rank 3 to 5 peers in one SIC division | 45 | | SQL, full order |
| | D3 two steps: choose a company by one criterion, then answer something else about it | 40 | | SQL, both steps |
| | | **110** | **77** | |
| **E. Text and explanation** | E1 number to explanation: "why did X change, according to the 10-K?" | 35 | | SQL for the change; gold points verified by hand |
| | E2 narrative: risk factors, accounting policy, litigation, guidance | 25 | | gold points verified by hand |
| | | **60** | **42** | |
| **F. Robustness** | F1 missing fact: the company does not report the item | 25 | | absence in XBRL and in companyfacts |
| | F2 company outside the corpus | 15 | | company list |
| | F3 future period | 15 | | filing dates |
| | F4 false premise, e.g. "why did revenue fall" in a year it rose by more than 5% | 30 | | SQL; correct answer is the correction |
| | F5 ambiguous, where a standard default exists | 25 | | SQL under the stated default |
| | | **110** | **77** | |
| **Total, single turn** | | **620** | **434** | |
| **G. Multi-turn (stretch)** | 2 or 3 turns, built from fresh B3, D2 and D3 draws that are not in the set above | 40 conversations | 28 | SQL per turn |

Family E is reported twice: on its own 42 test items (±15 points) and pooled with the 35 legacy narrative test items, labelled as pooled.

**First to cut if time runs out:** G, then A4. Neither changes a headline.

### Ratio formulas (fixed here, before any data is drawn)

| Ratio | Formula |
|---|---|
| Current ratio | current assets / current liabilities |
| Quick ratio | (current assets − inventory) / current liabilities |
| Working capital | current assets − current liabilities |
| Debt to equity | (current debt + noncurrent long-term debt) / stockholders' equity |
| Debt to assets | (current debt + noncurrent long-term debt) / total assets |
| Interest coverage | operating income / interest expense |
| ROA | net income / average of total assets at this and the prior year end |
| ROE | net income / average stockholders' equity |
| Asset turnover | revenue / average total assets |
| Inventory turnover | cost of revenue / average inventory |
| Days sales outstanding | 365 × average receivables / revenue |
| Free cash flow | operating cash flow − capital expenditures |
| Capex intensity | capital expenditures / revenue |
| Payout ratio | common dividends paid / net income |

Half of the C questions state the formula in the question. The other half do not, and their gold lists the default above plus at most one accepted variant (for example ROA on year-end assets), each with its value. An answer is correct if it matches one and says which.

## Diversity quotas

The generator enforces these and writes the achieved figures to `summary.json`. The results table quotes them.

| Dimension | Quota |
|---|---|
| Companies | At least 200 distinct primary companies; none the primary subject of more than 5 items |
| Sectors | All 8 SIC divisions in the current set; each at least 8% of items |
| Fiscal years | 2020 to 2025; each at least 10%. No fiscal 2026 rows |
| Metrics and ratios | At least 30 distinct; none above 8% of numeric items (capex is 14% of the current set) |
| Surface templates | At least 3 per subtype, so at least 66 across the 22 subtypes |
| Phrasing | 70% paraphrased by an LLM with seeded style variants and the existing drift check (ADR-045); 20% template text; **10% written by a person** |
| Near duplicates | No two questions in a subtype with token Jaccard above 0.8 |

**The hand-written 10% (about 60 items).** 25 from your sister, tagged `author: analyst` and also reported as their own row. About 35 from you; a question takes about a minute to write because the gold still comes from SQL. That is roughly 40 minutes on top of the three hours. If you will not spend it, the honest figure is 4% analyst-written, and the design still stands.

## Rules that keep it credible

1. **Pre-registered.** This file is committed before the generator exists. The generator refuses to run unless the committed file's sha matches the one in its config.
2. **Numeric gold from SQL only, and not the engine's SQL.** `eval/gen/make_analyst_set.py` must not import `app.engine.plan.compiler`; a unit test asserts it. It reuses the policy layer that is already independent: `eval/gen/numeric_policy.py` (periods, units, versions), `value_basis`, the metric-aware tolerances, and `revenue_resolver` in agreement-only mode.
3. **Face-statement rule.** An input fact is admitted only if FSDS `pre` shows its tag on a primary statement (balance sheet, income statement, cash flow) of that filing. Gold then means "what the company printed on the statement", which a person can check against the filing.
4. **Second source on every input fact**, matched to SEC companyfacts by accession, period and unit (`make_numeric_set.second_source`). A mismatch drops the item and is logged.
5. **Text gold is verified by you.** Drafts come from `eval/gen/draft_narrative.py`; you check each gold point against its cited chunk. 60 items at about 2.5 minutes is 2.5 hours.
6. **Numeric spot check by you.** 30 rows, stratified across A to D, each checked against the filing's own statement. About 30 minutes. The result (n of 30 agree) goes in the summary.
7. **Paraphrase a share**, with the drift check that already rejected 15 of 240 paraphrases in the current set.
8. **Frozen split before any system runs.** Stratified by subtype and SIC division, seed 13, **company-disjoint**: all items with the same primary company fall in the same split. The M5 report records that company aliases were tuned on dev; a company-disjoint split is what stops that reaching test. New checksum file `eval/sets/analyst_v2/CHECKSUMS`; the existing gold files and their CHECKSUMS are not touched.
9. **No example from the set in the planner prompt.** A test compares the few-shot questions with the set after normalising case and punctuation.
10. **FinanceBench stays external and untouched**, on its existing split, in its own table, with any later test run labelled a second look.
11. **Every family is reported, including any a baseline wins.**

## Revenue ("Path B")

Keep the exclusion of **conflicting** revenue, drop the exclusion of **all** revenue. Under rules 3 and 4, revenue is admitted where exactly one candidate tag is on the face of the income statement, or where the two candidates agree within tolerance. That returns margins, turnover, capex intensity and days sales outstanding to the eval without re-auditing the resolver.

**Can the resolver be fixed cheaply? [Likely] yes, but verify first.** In all 20 conflicts shown at the top of `eval/sets/drafts/revenue_resolver_audit.md`, `Revenues` is the larger figure; contract revenue is a component of total revenue. A rule "when both tags are present and `Revenues` is larger, `Revenues` is the total" would settle most of the 434 abstentions. Before adopting it: check the direction on all 434, and read 20 filings by hand. It changes an owned module, so it comes to you as a diff, and it is not on the critical path.

## Scoring

- A, B, C, D, F1 to F3, F5: by code, with the existing tolerances; ratios and CAGR within 0.1 percentage point or 1% relative, whichever is larger. D2 needs the full order; D3 needs both the chosen company and the value.
- F4: correct when the answer rejects the premise and states the true direction. Judged, against a gold sentence generated from SQL. Judge agreement on this rubric is `NOT MEASURED` until you label 20.
- E: the narrative judge, still uncalibrated. Say so in the table, or spend 30 more minutes on 30 labels.
- The three-state scoring and the two definition changes of `04_reframe.md` apply.

## What is reused and what is new

| Reused as is | New |
|---|---|
| `eval/gen/numeric_policy.py`, `revenue_resolver.py`, `draft_narrative.py`, `promote_gold.py` | `eval/gen/make_analyst_set.py` and one module per family |
| `make_numeric_set.py`: `stratified_pick`, the paraphrase and drift code, `second_source`, `fsds_pre_presentation` | Row schemas in `eval/schemas.py` for multi-value answers (a contract change: 05, section 6) |
| `eval/splits.py`, `eval/check_gold.py`, the cassette layer | Scorers for rank, two-step, accepted variants and premise correction |

## Why 5b was not built in this session

1. **Pre-registration.** The design has to be accepted and committed by you first. Generating before that would break the rule the set depends on.
2. **AWS gate.** The generator reads the serving `facts` view. The box is stopped; starting it needs your yes. Expected: one session of 2 to 3 hours.
3. **Contract gate.** New row schemas change `docs/plan/05_data_contracts.md` section 6 (CLAUDE.md rule 7: stop and ask).

Also: companyfacts needs `sec.gov` through `sec_client`, and the paraphrase and drafting calls spend from the API pool. Estimate: under $1.50 with Haiku paraphrases and Sonnet drafts; `NOT MEASURED`, so the prompt in `06_plan.md` caps it at $2.

The Claude Code prompt that builds it is in `06_plan.md`, step 4.
