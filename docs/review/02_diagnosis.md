# 02. Failure diagnosis on dev

Dev split only, from recorded files; no LLM call and no database. Sources: engine `eval/results/2026-11-26T00-27-09Z_engine-0.6.1_haiku.json`, baseline `eval/results/2026-11-25T05-47-32Z_baseline-0.2.0_sonnet.json`, the plan and compiler trace `eval/results/verifier/gate0_dev_trace.json`. Every count below is printed by `python3 docs/review/dev_audit.py`. The category of each miss is my hand reading of its trace, recorded per question in `docs/review/dev_miss_categories.csv`: **a hand audit, not a measured result.**

## The five findings that matter

1. **[Certain] Dev FinanceBench misses split three ways, and none of the three is "the planner".** Of 39 misses: 17 retrieval, 13 front end, 6 composition, 3 disputable gold. Nine of the 13 front-end misses are one thing: the numeric compiler stops and nothing falls back.
2. **[Certain] The engine loses to the baseline on arithmetic it is forbidden to do.** The baseline is right and the engine is not on 8 dev questions. Six of the 8 need a calculation or a unit change (`fb-00517`, `fb-01346`, `fb-03282`, `fb-03718`, `fb-04171`, `fb-06272`). The reverse happens on 3.
3. **[Certain] Three "refusals" state the gold answer.** `fb-03282` answers "5,466,312 in thousands" (gold $5,466 million), `fb-04171` "$302,578 thousand" (gold $303 million), `fb-01346` "20.5% ... 22.9%" (gold 20% to 23%). Each carries a refusal object, so each scored zero without being judged.
4. **[Certain] Retrieval is the largest single bucket and it is weak even with the right company and year handed to it.** With oracle filters the best setup finds the gold page in the top 8 for 46.7% of the 45 questions (`ablation_filtered/2026-11-25T12-43-19Z_...` `rows[].sets.financebench.recall_at_8`). In the real run it is 8 of 45.
5. **[Certain] H7 is settled: both notes are right about different questions, and the M5 report's evidence for its side does not hold on dev.** Details under H7.

## Rule for assigning one category

A miss goes to the **first stage, in pipeline order, where the run left the path a correct answer needed, given the route the system is designed to take.** A question about a ratio the catalog lacks is designed to go to the text path, so if the balance sheet was then not retrieved, the miss is retrieval, and I mark it `catalog_addressable` in the CSV. Gold and judging are assigned when the system's output is defensible and the scoring is not.

## FinanceBench dev: 45 questions, 6 correct, 38 refused, 1 wrong

| Category | Count | Share of 39 | What it is |
|---|---:|---:|---|
| Retrieval | 17 | 44% | 15: gold page not in the 8 chunks shown. 2: the year filter pointed at the wrong filing |
| Front end | 13 | 33% | 5: compiler rejects a ratio of two catalog metrics. 4: compiler abstained (2 on facts older than the loaded quarters, 1 revenue conflict, 1 tag miss). 2: unnecessary clarification. 1: wrong intent. 1: plan asked for one year where the question needs two |
| Composition | 6 | 15% | 3: calculation needed. 2: unit conversion needed. 1: refused where the question invites "state that and explain" |
| Gold | 3 | 8% | 1: question names no company. 2: gold answer disputable |
| Judging | 0 | 0% | No answered row was misjudged. But see finding 3: three composition rows were never shown to the judge |

Cross-cutting, from the same CSV: **10 of the 39 are catalog-addressable** (a derived ratio or a line item that XBRL holds), and **9 of the 13 front-end misses never searched the text** even though the FinanceBench PDF holding the answer is in the index.

### Example traces

**Retrieval**
- `fb-00216` (Verizon quick ratio, FY2022). Plan: narrative, FY2022, no metric (quick ratio is not in the catalog). Retrieved 8 chunks: 3 from the gold PDF, 5 from the EDGAR copy of the same 10-K, none from the balance-sheet page. Refusal: "contains no balance sheet line items (current assets, inventories, current liabilities)".
- `fb-00494` (Boeing, "What production rate changes is Boeing forecasting for FY2023?"). The planner put FY2023 in `periods`; retrieval filters `fiscal_year = 2023`; the answer is in the FY2022 10-K. 0 of 8 chunks came from the gold document. The baseline, with no filter, retrieved the gold page and was marked correct.
- `fb-00724` (Pfizer Q2 2023, region with the largest revenue drop). 3 of 8 chunks from the right 10-Q PDF, not the geographic table.

**Front end**
- `fb-06272` (Coca-Cola FY2022 dividend payout ratio). Plan: numeric, metrics `[dividends_paid, net_income]`, operation `ratio`. The planner did its job. Compiler: `UnsupportedPlan("'ratio' applies only to a ratio metric in the catalog")`. No text search. Templated refusal. The baseline answered 0.80 from passages and was marked correct.
- `fb-02608` (Best Buy FY2015 to FY2017 average net margin). Compiler: `missing_input` for every year (`net_income: no_fact; revenue: no_fact`). The loaded FSDS quarters start at 2020q1. The Best Buy 2017 10-K PDF is in the index and was never searched (ADR-048).
- `fb-01858` (3M, "Does 3M maintain a stable trend of dividend distribution?"). Planner: `needs_clarification` "Which fiscal years should I check ... ?". A default (the years in the latest filing) exists.

**Composition**
- `fb-03282` (Netflix FY2017 total current liabilities, "in USD millions"). Gold page retrieved. Answer: "5,466,312 in thousands of USD ... no computed USD millions figure was provided, so the figure is not restated in millions here." Scored refused.
- `fb-03718` (Lockheed Martin 2-year revenue CAGR). Numeric route; the compiler returned cumulative growth of 0.9%. Refusal: "computing a CAGR would require arithmetic not permitted here." Gold is 0.4%.
- `fb-00517` (Boeing, categories above 20% of revenue). Gold page retrieved; products, services and total revenue quoted. Refusal: "no computed share of total revenue".

**Gold**
- `fb-02419` (Pfizer, "As of Q2'2023, is Pfizer spinning off any large business segments?"). Gold: "Yes, it's spinning off Upjohn." The gold evidence passage itself says about 90% of the separation cost "has been incurred"; the engine cited the passage saying the spin-off was completed in November 2020. **[Likely]** the gold is wrong.
- `fb-01328` (PepsiCo restructuring costs "directly outlined in" the income statement, else 0). Gold: $411 million, taken from Note 3, where the charge is spread across cost of sales and SG&A. The engine answered 0 and cited the 411. The paired question for AES (`fb-01319`) has gold 0. **[Likely]** disputable.
- `fb-00288` ("Was there any drop in Cash & Cash equivalents between FY 2023 and Q2 of FY2024?"). No company in the question. Both systems declined.

## Narrative dev: 15 questions, 4 at full coverage

| Category | Count | Items |
|---|---:|---|
| Retrieval | 5 | `nar-002`, `nar-019`, `nar-033`, `nar-046` (gold chunk not in the top 8), `nar-021` (not in the top 5; also needs a share calculation) |
| Composition | 1 | `nar-036`: gold chunk retrieved, refused because the passage lacked segment figures |
| Not attributable | 5 | `nar-026`, `nar-029`, `nar-032`, `nar-040` (coverage 0.75), `nar-043` (0.5). Per-point verdicts are not stored and the judge is uncalibrated: `NOT MEASURED` |

The engine refused 6 of 15, the baseline 10 of 15.

## Numeric dev: 72 of 72 correct. No misses to assign.

## Unanswerable dev: 15 of 15 refused

No misses by the current metric. Three are false-premise questions (`un-032`, `un-036`, `un-039`) where a refusal is the weaker answer and a correction is the better one. The metric cannot tell them apart (`01_state.md`).

## The hypotheses

**H1, "precise but timid". Confirmed for numeric; not shown for FinanceBench.** Numeric, test: 0 wrong of 162 answered against 4 of 13 **[Certain]**. FinanceBench, test: 4 wrong of 22 (18%) against 7 of 32 (22%). With those counts the two rates cannot be told apart. On dev it is 1 of 7 against 3 of 14. The honest sentence is "on numeric it never answered wrong; on FinanceBench it answers less often and about as accurately when it does."

**H2, "hard edges and nothing to fall back on". Confirmed, with one correction.** Closed vocabulary: 10 of 39 dev misses are catalog-addressable. Abstain means refuse: 9. No calculation tool: 5 composition misses, `fb-03718`'s CAGR among them. Clarification scored as refusal: 3. **Correction:** "evidence is missing" is wrong for the PDFs (see `01_state.md`); the pages are indexed and poorly ranked. And no dev miss is caused by 10-Qs being left out of the embeddings: all 8 dev 10-Q questions point at FinanceBench PDFs, which are embedded.

**H3, the keyword grouping. Partly refuted on dev.** The heuristic's dev row was calculation about 20, not retrieved about 6, clarification 3, compiler abstained 9. The last two match my hand counts exactly. The first two are the wrong way round: a refusal that says "cannot compute X" usually means the inputs were never retrieved. By hand it is retrieval 17, composition 6.

**H4, "6 of 9 losses were calculation or unit conversion". Confirmed** on the Haiku run as 6 of 8.

**H5, "single-step and templated". Confirmed** (`01_state.md`, numeric gold). One addition: the compiler already implements `rank`, and no gold question exercises it.

**H6, "the baseline looks like a strawman". Confirmed, and the reason is specific.** The baseline refused 67 of 72 dev numeric questions and 155 of 168 on test. It is not failing at arithmetic; it is failing to find the company. Dense top-8 over 1.08 million chunks with no company filter returns a chunk from the right document for 19 of 45 dev FinanceBench questions. A reader who knows RAG will say a metadata filter is table stakes. The comparison that answers them is in `04_reframe.md`: the same engine with the SQL path switched off.

**H7, retrieval-bound or answering-bound. Both, in sequence, and the larger share is retrieval.**
- The M5 report's claim rests on the test recall figures (34.3% vs 17.1%). **On dev the engine does not retrieve more than the baseline:** 8 of 45 against 7 of 45 at 5, and 8 against 9 at 10 (`sets.financebench.recall_at_5`, `recall_at_10` in the two dev files). With n=45 and n=105 the two splits are not in conflict; the dev figure simply does not support "twice".
- **Given the gold page, the engine converts worse:** 3 correct of 8 against the baseline's 7 of 9. All 4 engine refusals in that group are arithmetic, units or a missing second year. That is the answering-bound part, and it is real.
- **Most misses never get that far:** 17 retrieval misses and 9 numeric dead ends that never searched. That is the retrieval-and-routing-bound part.
- **Ceilings, from the hand audit:** fixing composition alone recovers at most 6 questions (6 to 12 of 45, level with the baseline's 11). Getting past the baseline requires the dead ends and retrieval. **[Likely]**: these are upper bounds, not forecasts; a recovered question still has to be answered correctly.

## What this audit cannot say

- Whether the engine retrieved the EDGAR copy of a gold page and was scored a miss: `NOT MEASURED` (database needed).
- Recall at a depth beyond 8: `NOT MEASURED`. `retrieved_top20` never holds more than 8 ids.
- Anything about the test split's causes. Its refusal reasons were grouped once by keyword (H3) and that grouping is unreliable; I did not repeat it by hand, by design.
