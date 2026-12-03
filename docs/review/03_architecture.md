# 03. Architecture review

Based on the code at `0104606` plus the staged verifier files, and on the dev audit in `02_diagnosis.md`. "Dev gain" is the number of dev FinanceBench misses a change could recover according to that hand audit. It is an **upper bound**: a recovered question still has to be answered correctly. Nothing here has been run.

## The five findings that matter

1. **[Certain] The design is a chain of gates. It should be a ladder.** Planner, period resolver, compiler, retrieval and writer each have the power to end the question, and each uses it. There is one path to an answer and five ways to a refusal. The fix is not a smarter gate; it is a next rung: SQL, then filing text with a calculator, then a labelled partial answer, and only then a refusal.
2. **[Certain] "The LLM never does arithmetic" is the right rule with half an implementation.** The rule removed the writer's arithmetic and put nothing in its place on the text path, so a division by 1,000 is a refusal. The expression grammar and evaluator needed to fix this already exist (`app/engine/answer.py` `_check_expr`, `app/engine/plan/catalog.py` `formula_refs`).
3. **[Likely] Top-8 chunk retrieval is the wrong tool once the planner knows the company and the year.** With both handed over as oracle filters, the gold page is in the top 8 for 46.7% of dev FinanceBench questions (`eval/results/ablation_filtered/2026-11-25T12-43-19Z_...`, `rows[].sets.financebench.recall_at_8`). At Haiku's price of $0.10 per million input tokens (`app/llm/prices.py`), showing the writer 8 chunks of 400 tokens is a constraint the budget does not require.
4. **[Likely] A long-context baseline will beat this engine on FinanceBench by a wide margin, and you should know that before you run it.** The FinanceBench paper reports GPT-4-Turbo at 19% correct with a shared vector store, 50% with a per-document store, 79% with the document in context and 85% with the oracle page ([Islam et al., 2023](https://arxiv.org/abs/2311.11944)). Your engine (17.1% test) and your baseline (23.8%) both sit at the shared-store number. That is the setting, not a defect peculiar to your system. `04_reframe.md` says what to do about it.
5. **[Certain] The verifier should be kept as two cheap invariants and measured on injected errors, and its refusal policy should go.** On real dev answers it found nothing to fix and broke three correct ones.

## Where the routing is too rigid, and the rung to add

| Gate today | What it does | Evidence on dev | What it should do instead |
|---|---|---|---|
| Compiler raises `UnsupportedPlan`, or every metric is `NotFound`, on a numeric plan | Templated refusal; the text is never searched (ADR-048: "text must not route around an abstention") | 9 of 39 misses | Fall back to the filing text with the calculator, and label the answer "read from the filing, not from XBRL". ADR-048's worry was a silent substitute; a labelled one is the honest behaviour. For `conflicting_candidates` the filing's own income statement is the tie-breaker the resolver lacks |
| `ratio` only for catalog ratios; no average, CAGR or change in a ratio | `UnsupportedPlan` | 5 of those 9, and `fb-03718` | Compile `ratio` over any two catalog metrics, `average` over periods, `cagr`, and `change` for ratios. Same provenance grammar; the result is `numeric_derived` |
| Writer may not compute and has no tool | Refusal, or a correct figure wrapped in a refusal | 5 composition misses | A `calc` claim: the writer names the inputs (fact ids, or quoted numbers with their declared scale) and an expression; code evaluates and formats it. The writer still never produces a number of its own |
| Any `refusal` object means refused | Partial answers score zero and are never judged | 3 misses state the gold figure | Split the field: `refusal` for "no answer", `caveats` for "answered, with this limit". Contract change (05, section 4.3) and an ADR |
| The question's fiscal year is a hard filter on the filing's fiscal year | A question about FY2023 guidance cannot see the FY2022 filing | 2 misses, both with 0 of 8 chunks from the right document | Company stays a hard filter. Year becomes a boost over {year, year + 1}, the same way `section_hints` already work |
| Top 8 chunks to the writer | 22 of 30 retrievals miss the gold page | 15 misses | Filing-scoped wide context: see recommendation 5 |
| Planner asks when a convention exists | Scored as refusal | 2 misses; and all 6 numeric test misses are company clarifications (`M05-report.md`, note 2) | Answer with the stated default and say so. Ask only when no company can be resolved |
| `out_of_scope` ends the question with no retrieval | A hypothetical about book value per share was refused | 1 miss | Treat `out_of_scope` as a refusal only for advice, prices and forecasts; a "what if" over reported figures is numeric |

## Is a typed plan the right building block for questions outside the catalog?

**Yes for what it does, no as the only door.** Keep it: the plan is the reason the numeric path has 0 wrong answers in 162 on test, and it is the one part of the system a naive RAG cannot copy.

I disagree with growing the catalog one named ratio at a time as the long-term answer, because analyst ratios are open-ended and each new name needs a new enum value, a new prompt and a new recording of every planner call. Here is what I would do instead: keep the catalog for **line items** (the things that need a tag-chain review) and let the plan carry a small **expression over line items and periods**, for example `net_income[FY] / avg(total_assets[FY], total_assets[FY-1])`. The compiler already walks an AST over catalog keys. The risk in the one-ratio-at-a-time approach is that the eval's derived-ratio family will always be a list of the ratios you happened to add.

**But not this week.** For the resume deadline, add about a dozen named ratios (below) and record the expression plan as an ADR. The named ratios cover the standard analyst set and each is one YAML line once its inputs exist.

## The verifier: keep, cut or reshape?

**Reshape.** What the measurements say (`eval/results/verifier/ablation_dev.json`, `docs/milestones/M06-gate0.md`):
- Before any verifier, 0 of 220 dev claims were unsupported. There is nothing for it to remove on organic output.
- With it on, 3 correct numeric answers were lost (72 to 69 of 72) and 4 answerable questions became refusals. The drops came from `number_in_text` (4) and `metadata_match` (1).
- Whether it catches a wrong claim is `NOT MEASURED`. The judge behind the zero has never been shown a wrong one either.

So today the verifier is a cost with an unproven benefit, and "claim-level verification" on a resume would rest on nothing.

**Keep** two checks, as assertions rather than as a policy:
1. Re-execute every numeric and `calc` claim's expression from its cited facts or quoted inputs and compare with the stated value. This is what makes the new calculator safe.
2. Check that every quote is a substring of its cited chunk.

**Cut** the sufficiency policy in `policy.py` that turns dropped claims into refusals, and the number-in-quote rule that is dropping correct claims. A failed check should drop the one claim and add a caveat.

**Measure** it the only way it can earn a line: the injected-error set (wrong year, scale off by 1,000, wrong company, swapped metric, bad arithmetic, altered quote), built from real dev claims the way `eval/verifier_adversarial.py` already expects. Report catch rate and false-flag rate. Time-box it to one day. If it does not fit, the verifier stays off and out of the bullets.

One process note. The four core files are yours by the repo's rules and I have not edited them. They are staged, not committed. Commit them as work in progress on `feat/m6-verifier` so they stop living only in the index.

## Recommended changes, ranked by dev gain over effort

Effort is working days for you driving Claude Code. "Owned" means the file is on the protected list and the change comes to you as a diff.

| # | Change | Dev gain (upper bound, of 39) | Effort | Owned files | Measurement that confirms it |
|---|---|---:|---:|---|---|
| 1 | Split `refusal` from `caveats`; send every answer that has claims to the judge. Apply to all systems | 3 | 0.5 | `eval/metrics.py` | Re-judge the recorded dev answers (38 engine rows, 31 baseline rows) under both rules; publish both columns. No engine run needed |
| 2 | `calc` claims with unit conversion on both paths, re-executed by check 1 | 5 (includes the 3 above) | 1.5 | none | Composition bucket on dev goes from 6 to at most 1; wrong-when-answered does not rise; a unit test per injected arithmetic error |
| 3 | Compiler operations `ratio` (any two metrics), `average`, `cagr`, `change`; text fallback when the compiler abstains | 9 | 1.5 | `compiler.py` | Numeric-route refusals on dev go from 12 to at most 4, with the answers correct |
| 4 | Year as a boost, not a filter | 2 | 0.25 | none | Share of retrievals with at least one chunk from the gold document goes from 25 of 30 to 30 of 30 |
| 5 | Filing-scoped wide context on the text path: when one company and at most two years are resolved, give the writer the primary statements of that filing (located by section and heading) plus the top 24 reranked chunks, capped near 60,000 tokens to stay under Haiku's long-prompt tier | up to 15 | 1.0 | none | Gold page in the writer's context on dev: from 8 of 30 to at least 24 of 30. Then FinanceBench dev accuracy, cost per question and p95 latency |
| 6 | Catalog: about 10 line items (current assets, current liabilities, inventory, receivables, payables, net PP&E, current debt, D&A, total debt) and about 12 ratios (current, quick, working capital, debt to equity, ROA, ROE, asset turnover, inventory turnover, free cash flow, capex intensity, payout, interest coverage, effective tax rate) | 4 on dev; it is what the new benchmark's ratio family needs | 1.0, plus about 1.5 hours of your tag-chain review | `metric_catalog.yaml`, `numeric_metrics_verified.txt` | `eval.coverage_report` for the new keys; accuracy on the derived-ratio family |
| 7 | Stated defaults instead of clarifications (latest fiscal year; total debt including the current portion; diluted EPS; the years in the latest 10-K for "historically") | 2 | 0.5 | `periods.py` if the period default changes | Clarifications on dev go from 3 to at most 1; no rise in wrong answers |
| 8 | Verifier reshape and the injected-error set | 0 (it is a guardrail) | 1.0 | the four cores | Catch rate and false-flag rate on the injected set; dev numeric back to 72 of 72 with it on |

Rows 2 to 5 do not overlap: the buckets in `02_diagnosis.md` are disjoint, so their bounds add to 31 of the 39. Of the other 8, 3 are gold, 2 fall to row 7 and 3 have causes of their own (`fb-00438`, `fb-00723`, `fb-02119`). Row 1's 3 are inside row 2's 5, and row 6's 4 are inside row 5's 15.

**[Guessing]** on the realised number: if half of the recoverable questions come back correct, dev FinanceBench moves from 6 of 45 to roughly 20 of 45. Treat that as a hope to be tested, not a plan input.

## What I would not do

- **Embed the 10-Qs.** 1,759,310 chunks through Glue, a reload and an index rebuild, for zero dev misses attributable to their absence (`02_diagnosis.md`, H2). Quarterly numbers already come from XBRL. Record it as an ADR and move on. This was item 1 in your Dec 1 order; I disagree with it because the evidence that motivated it does not exist.
- **Re-parse the PDFs for table structure.** The statement pages are already indexed. Ranking them is the problem, and recommendation 5 sidesteps ranking.
- **Swap the reranker, train a router, add a graph.** None of the 39 dev misses is a reranker-quality or routing-cost failure.
- **Wire the SQL fallback.** Delete the switch and the docstrings that describe it; keep the guard's tests as a security artefact.
