# 01. State of the repo: what is built, what is claimed, where they disagree

Audit of 2026-12-03, read-only. Local checkout `edgar-verified-qa`, branch `feat/m6-verifier` at `0104606`. No LLM call, no AWS call, no test-split run. Test numbers below are the aggregates already stored in the results files; I did not read test-split refusal reasons.

Labels: **[Certain]** read directly from a file or the code. **[Likely]** strong inference. **[Unclear]** not enough information. **[Guessing]** filling a gap.

## The five findings that matter

1. **[Certain] Nothing has been built since the Dec 1 pivot.** The last commit on any branch is 2026-11-26 (`0104606`). The only local work not on GitHub is 1,791 staged, uncommitted lines: the four verifier cores (`app/engine/verify/{numbers,numeric,quotes,policy}.py`) and `eval/results/verifier/ablation_dev.json`. There is no retrieval, routing, 10-Q or catalog work anywhere. Section 3 of the review prompt describes a plan, not progress.
2. **[Certain] The engine and the baseline are not compared under the same rules, and the writer model is the smallest of the differences.** The baseline's prompt lets it calculate (`app/engine/baseline.py`, `COMPOSER_SYSTEM`: kind `numeric_derived` "for a number you derived"). The engine's prompt forbids every calculation, including a unit change (`app/engine/compose/composer.py`, rule 2), and gives it no tool to do one. The engine's prompt also tells the writer to set `refusal` when the material "answers only part of" the question (rule 6); the baseline's sets it only when the passages do not support an answer.
3. **[Certain] Any answer with a `refusal` object is scored as refused and never reaches the judge** (`eval/metrics.py` `refused`: `answer.refusal is not None`; `eval/judges/correctness.py` returns `refused` "without a model call"). Combined with finding 2, an engine answer that states the gold figure and adds "not converted to millions" scores zero. Three of the 38 dev FinanceBench refusals are exactly this (`docs/review/02_diagnosis.md`).
4. **[Certain] The verifier, as implemented in the staged files, makes the measured numbers worse.** `eval/results/verifier/ablation_dev.json`: numeric accuracy 72/72 without it, 69/72 with it (`arms.engine_plus_verifier.numeric_accuracy`); false refusal 44/132 to 48/132 (`false_refusal_difference.newly_refused` 4); unsupported claims 0 before and 0 after.
5. **[Certain] For the fourth resume bullet (real users) there is no code at all.** `app/` holds `engine/` and `llm/` only: no API, no UI, no session store, no feedback log. `app/engine/router/` and `ml/` do not exist.

## Git state

| Branch | Head | Commits | On GitHub | Note |
|---|---|---:|---|---|
| `main` | `b1f8a9c` (2026-11-17) | 3 | yes | M0 only, as the prompt says |
| `feat/m1-xbrl-lakehouse` | `b491a3a` (2026-11-25) | 174 | yes | M1 to M4 |
| `feat/m5-query-engine` | `b495777` (2026-11-25) | 215 | yes | adds M5 |
| `feat/m6-verifier` | `0104606` (2026-11-26) | 237 | yes | adds M6 scaffolding; checked out |
| `restore-harness` | `c53efea` (2026-11-22) | 120 | **no** | one revert-of-a-revert on an old M3 point; stale |

The three feature branches are one straight line (each contains the one before), so merging to `main` is a fast-forward. Working tree: 5 staged files (above), 1 untracked (`.claude/settings.local.json`), nothing unstaged.

## Built versus claimed

| Area | Claim in the prompt | What the files show | Verdict |
|---|---|---|---|
| Lake (M1) | "About 83.5M fact rows" | `raw.fsds_num` 83,533,877 rows over 25 quarters, 2020q1 to 2026q1; `curated.facts` 23,433,509 (`docs/decisions.md` ADR-007 cloud note). Served to Postgres: 1,909,504 fact rows (`docs/milestones/M03-export-metrics.json` `manifest.facts_rows`) | **True, but it is the raw count.** Facts start with filings from 2020q1, which is **[Likely]** why FY2015 to FY2017 questions return `no_fact` |
| Text (M2) | 13,239 filings, about 2.86M chunks, 88.5% / 99.06% | `M02-report.md` rows 2a, 3a: 13,239; 2,856,686; 0.8853; 99.06% | True |
| Text (M2) | "The 84 FinanceBench PDFs produced 0 table chunks" (listed under "evidence is missing") | 29,620 PDF chunks, every page with text has one, "0 table chunks (PDF tables are not detected)" (`M02-report.md` row 6b). All 423 gold chunk ids are served (`docs/m4/fb_chunk_check.json`) | **Misleading.** The statement pages are in the index as plain text. What is missing is table structure and a way to rank those pages, not the evidence |
| Serving (M3) | 1.1M chunks, 10-Qs not embedded, HNSW recall@10 0.96 | `M03-export-metrics.json`: `chunks_rows` 1,081,461; `embedding_scope.not_embedded.count` 1,759,310 | True |
| Engine (M5) | operations value / growth / ratio / compare / rank / trend | `app/engine/plan/compiler.py` `_check_plan`: `ratio` raises `UnsupportedPlan` unless the metric is itself a catalog ratio. There is no average, no CAGR, no ratio of two catalog metrics | **Overstated.** The planner can ask for a ratio the compiler will not compute |
| Engine (M5) | 25-metric catalog | 25 keys in `metric_catalog.yaml`; 17 on the verified list (`eval/gen/numeric_metrics_verified.txt`) | True |
| Engine (M5) | "Clarifying questions count as refusals" | True, and so does every partial answer (finding 3) | **Understated** |
| Engine (M5) | SQL guard | 30/30 in tests, never called by the engine; `ENGINE_SQL_FALLBACK` does nothing (`M05-report.md` DoD item 5) | Not mentioned in the prompt |
| Verifier (M6) | "On branch `feat/m6-verifier` ... known gaps" | Pipeline, models, render and harness are committed with the four cores as stubs. The implemented cores exist only in the index | **Not on the branch yet** |
| Baseline | Naive RAG, Sonnet writer | Dense top-8 over all 1.08M chunks, no company filter (`baseline.py`). On dev it retrieves any chunk of the right document for 19 of 45 FinanceBench questions (`docs/review/dev_audit.py`) | True; see `02_diagnosis.md` H6 |
| Long-context baseline | "exists, not run" | `app/engine/longctx.py`, registered as `longctx` in `eval/systems.py`. FinanceBench only (it needs `doc_name`); refuses documents over an estimated 200,000 tokens. No results file | True |
| M7 to M12 | remaining | No code for any of them | True |

## Numbers in section 4 of the prompt

All checked against the JSON. Engine test `2026-11-26T01-30-25Z_engine-0.6.1_haiku.json`, baseline test `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet.json`.

| Claim | Key | Value in file | Verdict |
|---|---|---|---|
| Numeric 96.4% vs 5.4% | `sets.numeric.accuracy` | 0.9643 / 0.0536 | matches |
| FinanceBench 17.1% vs 23.8% | `sets.financebench.accuracy` | 0.1714 / 0.2381 | matches |
| FinanceBench refusal 79.0% vs 69.5% | `sets.financebench.refusal_rate` | 0.7905 / 0.6952 | matches |
| Evidence recall@5 34.3% vs 17.1% | `sets.financebench.recall_at_5` | 0.3429 / 0.1714 | matches **on test only**; dev is 0.1778 vs 0.1556 (8 vs 7 of 45), and at 10 the baseline is ahead, 9 vs 8 |
| Narrative coverage 40.7% | `sets.narrative.coverage` | 0.4071 | matches |
| False refusal 33.4% | `sets.answerable_false_refusal` | 0.3344 | matches |
| Baseline narrative, unanswerable "see results file" | | Only a whole-set run exists (`2026-11-25T05-46-32Z_...`, `split: all`): coverage 0.405, unanswerable refusal 0.94 | **No test-split or dev-split baseline file for these two sets** |
| Wrong when answered, test | `per_question[].correct/refused` | engine numeric 0 of 162, FinanceBench 4 of 22; baseline numeric 4 of 13 (refused 155), FinanceBench 7 of 32 | matches |
| Kappa 0.646, n=46 | `eval/judges/kappa.json` | 0.6456, 46, measured on the baseline's answers | matches |
| Second source 238 of 240 | `eval/sets/drafts/numeric_auto.summary.json` `second_source` | match 238, unchecked 2 | matches |
| Dev and test sizes | `eval/sets/splits.json` | 72/45/15/15 and 168/105/35/35 | matches |
| "32 of 150 FinanceBench questions are about FY2015 to FY2019" | | I count 34 questions that name a pre-2020 year and 27 pre-2020 source documents | about right **[Likely]** |
| Planner cost $0.0115 for 147 questions | `intent/2026-11-25T11-00-52Z_...` `cost_usd` | 0.0114844 | matches |

## Where the docs and the code disagree

- **`CLAUDE.md` "Current status (2026-11-21)"** says M0 to M2 are complete and M3 is next. Four milestones stale. Claude Code reads this at the start of every session.
- **`CLAUDE.md` rule 6 and the docstrings in `schema.py` and `guard.py`** describe a guarded SQL fallback behind `ENGINE_SQL_FALLBACK`. It was never connected.
- **`docs/milestones/M05-report.md`** says the FinanceBench gap is "in answering, not in retrieval recall" on the strength of the test recall figures. On dev the two systems retrieve the same amount (above), and 17 of 39 dev misses never had the gold page (`02_diagnosis.md`).
- **`docs/backlog/post-m6-retrieval-and-routing.md`** says the opposite ("bound by retrieval and routing"), from a `recall_at_20` field that holds at most 8 ids. Its own caveat says so.
- **`docs/m6/spec-questions.md`** tells the reader to implement `numbers.py` first. All four cores are implemented (`IMPLEMENTED = True` in the staged `policy.py`), but only in the index.
- **Results audit:** `M05-report.md` records a FAIL for the repo as a whole (one mismatch in `M02-report.md`, untraced numbers in M0 to M2 reports). Still open.

## Things the prompt does not mention and should

- **[Certain] The numeric gold is narrower than "240 questions" suggests:** 17 metrics, 140 companies, 4 templates (`single_v1` 81, `single_v2` 39, `growth_v1` 80, `compare_v1` 40), 225 of 240 paraphrased, 110 quarterly, 12 rows in fiscal 2026. Capex and interest expense are 63 of the 240 (`numeric_auto.summary.json` `stratification.metric`).
- **[Certain] FinanceBench dev is one third non-10-K:** 30 10-K, 8 10-Q and 7 earnings-release documents. The 15 exist only as PDFs.
- **[Certain] Filings that are both a FinanceBench PDF and an EDGAR 10-K are indexed twice.** In the dev run the top 8 is routinely split between the two copies (for example `fb-00216`: 3 PDF chunks, 5 EDGAR chunks). Gold chunk ids are PDF ids only, so a hit on the EDGAR copy of the gold page scores as a miss. How often that happens is `NOT MEASURED` (it needs the database).
- **[Certain] The unanswerable metric punishes the best answer to a false premise.** On `un-039` ("Why did Costco stop charging membership fees in fiscal 2023?") the baseline answered that it did not, with the 2022 and 2023 fee figures. That is scored as a failure to refuse (`2026-11-25T05-46-32Z_...` `per_question`).
- **[Likely] `.env` holds the keys and is denied to Claude Code by `.claude/settings.json`.** I did not read it.
