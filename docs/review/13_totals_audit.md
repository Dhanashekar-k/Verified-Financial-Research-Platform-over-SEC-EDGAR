# Totals audit: every cross-company comparison uses a company's total (ADR-092)

The figures Coca-Cola 2,373M, IFF 187M and Gallagher 7,223.6M are quoted from Shekar's review prompt, not re-derived here.

Prompt: Shekar's numeric-review fix (rows 28 and 29 of `review_numeric.md`). $0: no paid call, no engine change, no gold write. Numbers below come from `eval/sets/drafts/analyst_v2/summary.json` (`text.audit`), `family_c.jsonl`, `family_d.jsonl` and the generator run that wrote them.

## What changed and how many

All 120 family C rows and all 110 family D rows were rebuilt from the audited book. **24 rows change** (C 8, D 16); the other 206 are byte-identical.

| id | what happened | metric(s) |
|---|---|---|
| av2-C2-001 | gold corrected | debt_to_assets |
| av2-C2-009 | replaced | debt_to_equity |
| av2-C2-011 | gold corrected | debt_to_equity |
| av2-C2-017 | replaced | debt_to_assets |
| av2-C2-020 | gold corrected | debt_to_assets |
| av2-C2-022 | gold corrected | debt_to_equity |
| av2-C2-024 | replaced | debt_to_equity |
| av2-C4-009 | replaced | inventory_turnover |
| av2-D1-005 | replaced | cost_of_revenue |
| av2-D1-006 | gold corrected | current_debt |
| av2-D1-015 | replaced | cost_of_revenue |
| av2-D1-016 | wording only | current_debt |
| av2-D1-017 | wording only | current_debt |
| av2-D2-005 | replaced | cost_of_revenue |
| av2-D2-006 | replaced | current_debt |
| av2-D2-022 | replaced | cost_of_revenue |
| av2-D2-023 | gold corrected | current_debt |
| av2-D2-037 | replaced | current_debt |
| av2-D2-045 | replaced | current_debt |
| av2-D3-006 | replaced | cost_of_revenue, long_term_debt |
| av2-D3-007 | gold corrected | current_debt, dividends_paid |
| av2-D3-019 | replaced | cost_of_revenue, stockholders_equity |
| av2-D3-020 | gold corrected | current_debt, operating_cash_flow |
| av2-D3-038 | wording only | current_debt, cash |

- gold corrected: same companies, same year, same id; the number (or the definition in the question) changed. replaced: the old combination is no longer valid, so a new one took the same id and position (same split side). wording only: same gold, the question now defines "total current debt".
- All 24 changed rows have second-source status `match` against SEC companyfacts.
- Families A, B, E, F, G, `router_pool.jsonl`, `review_text.md` and `splits.json` are identical to the committed files.

Book-level counts (`summary.json`, `text.audit.book`): current debt 80 corrected to a sum of printed parts, 431 kept, 50 refused (3 subtotal, 41 unplaced line, 6 part not in the facts view); cost of revenue 716 kept, 42 refused (34 second cost line, 2 activity or segment label, 6 under 5% of revenue); long-term debt 594 kept, 8 refused; dividends paid 659 kept, 3 refused.

## Review sheet

`review_numeric.md` has the same 30 + 5 ids in the same order. Verdicts carried over on 26 of 30 rows. Back to **pending: sheet rows 14 (av2-D2-045), 15 (av2-D3-038), 28 (av2-D1-005), 29 (av2-D2-006)**. Rows 28 and 29 are replaced by combinations of companies whose lines are totals. Rows C2-004 and C2-005 keep your verdicts: the values and gold are unchanged; only the filer's own label text beside the tag is now shown.

## Not covered (limits)

Rows of A, B, E, F and G were not audited. Ten of them cite a fact that is under a refused or corrected value (matched by fact id with a one-off script that is not committed, so NOT reproducible from the repo; the per-family mention counts below come from counting `metrics` in the committed jsonl): av2-A4-003, av2-B1-007, av2-B1-017, av2-E1-011, av2-E1-034, av2-F4-011, av2-G-009, av2-G-014, av2-G-020, av2-G-030. Rows of those families that merely mention the metrics: A 12, B 25, F 11, G 15 (not all are wrong). Rows whose question changed have no paraphrase (no cassette for the new wording): 17 rows went from paraphrased to template (C2-009, C2-017, C2-024, D1-005, D1-015, D1-016, D1-017, D2-005, D2-006, D2-023, D2-037, D2-045, D3-006, D3-007, D3-019, D3-020, D3-038), so `summary.json` `phrasing.paraphrased` is 331 against the target of 419 (348 before; 0.5535 of rows against 0.5819). A paid paraphrase pass would fix it and is a money gate: not run. The "wording only" rows therefore differ by more than the definition sentence. The counter `drops.total_rule_replaced` (21) counts corrected-in-place and replaced rows together; `text.audit.slots` has the split. Capex and interest were label-scanned only.

## Report only: does the engine's catalog use the narrow definition?

`app/engine/plan/metric_catalog.yaml` (read only, no change):
- **current_debt**: tags `[DebtCurrent, LongTermDebtCurrent]`, abstain if both are reported and differ. Same narrow definition as the old generator: no commercial paper, no notes or loans payable. The label claims "short-term borrowings and current maturities", which the tags do not guarantee (Coca-Cola would give 399M, not 2,772M).
- **cost_of_revenue**: tags `[CostOfRevenue, CostOfGoodsAndServicesSold]`, consolidated total preferred (ADR-042/043). Same exposure as the generator: a company whose only line is a component (Gallagher, a claims-based insurer) returns the component.
- **Catalog metrics affected through formulas:** `total_debt` (= current_debt + long_term_debt), `debt_to_equity`, `debt_to_assets` (via total_debt), `gross_profit` (fallback = revenue - cost_of_revenue), `gross_margin` (via gross_profit), `inventory_turnover` (cost_of_revenue / average_inventory). `long_term_debt` and `dividends_paid` / `payout_ratio` are exposed to the second-debt-line and noncontrolling cases.
- **Eval items:** analyst_v2 rows that use these metrics (counts above; the C and D rows are already corrected in the drafts, A, B, E, F, G are not). `eval/sets/numeric_auto.jsonl` (gold, read only): current_debt 0, cost_of_revenue 0, total_debt 0, gross_profit 0, inventory_turnover 0; long_term_debt 7 and dividends_paid 13 items (whether any of these 20 is a component NOT MEASURED). `eval/sets/financebench.jsonl`: 17 of 150 questions name a cost of revenue, gross, current-debt, total-debt, inventory-turnover or net-debt concept by keyword (ids start fb-00206, fb-00540, fb-00669); which of them the narrow definition would change is NOT MEASURED.
- The decision to change the engine's catalog is Shekar's (the catalog is a Shekar-owned file and a contract change under hard rule 7).

## Update 2026-12-06 (morning batch): the 10 old-book rows

`eval/gen/analyst/exposure.py` (committed, tested, read-only) lists the draft rows that cite a fact under a refused value, or under a corrected value without citing all its parts. Run against the committed drafts it listed 10 rows: A 1, B 2, E 2, F 1, G 4 (`--dsn "$EDGARQA_SERVING_DSN"`; the earlier uncommitted script gave the same ids). ADR-092 is now applied to A, B, F and G:

| id | what happened |
|---|---|
| av2-A4-003 | corrected in place: Apple's current debt is the sum of its commercial paper and term debt (21,110M, was 11,128M) |
| av2-B1-007 | replaced (Gallagher's cost line is an activity line): now Extra Space Storage, cost of revenue 2021 to 2022 |
| av2-B1-017 | replaced (it cited Cboe's FY2021 cost of revenue, which the rule refuses because a second cost line is printed beside it; Cboe's FY2022 and FY2023 values are kept): now NASDAQ gross profit 2022 to 2023 |
| av2-F4-011 | replaced: now HealthPeak's cost of revenue, 2022; the new row has no paraphrase (cassette miss) |
| av2-G-009, 014, 020, 030 | conversations replaced from the audited pool, same split side |

All 8 keep id and position; second-source status of the new B and F rows is `match` (`family_b.jsonl`, `family_f.jsonl`); the G rows carry no second-source field. Every other row of A, B, C, D, E, F, G is byte-identical to before, `splits.json` and `review_text.md` too. The exposure script over the new drafts lists 0 rows in A, B, C, D, F, G. `phrasing.paraphrased` is 330 of a target of 419 (331 before). G conversations keep the old wording "current portion of debt" with no definition sentence.

**Family E, not edited, for your text review:** `av2-E1-011` (Elevance Health, "what explains the movement in cost of revenue since fiscal year 2021", change +19.6%) and `av2-E1-034` (CVS Health, same question for 2022 to 2023, +10.3%). Both ask about a figure taken from a `CostOfGoodsAndServicesSold` line, and both companies print a separate health-care-cost line beside it (the main cost of an insurer), so +19.6% and +10.3% are the change of a component, not of the company's cost of revenue. Both are already `_usable: false` (no gold point drafted, "(no point drafted)"; the drafter found passages on pension assumptions and on dividends, not on cost of revenue). The fix on your side is to drop them or reword the question to the line they measure; the question wording should not say "cost of revenue".
