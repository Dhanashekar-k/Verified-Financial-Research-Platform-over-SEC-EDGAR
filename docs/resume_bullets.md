# Resume bullets

Templates: `docs/plan/02_role_coverage.md` section 4, reworded where the built system differs (Glue, not EMR; Postgres, not Redis). Only measured values; `NOT MEASURED` where a template slot has none. No dollar figures. Sources are listed under each variant. Use 3 or 4 bullets from one variant.

**Header:** *Verified Financial Research Platform: Python, Spark, Iceberg, AWS (S3, Glue, Step Functions, EC2, CloudFront), Postgres/pgvector, FastAPI, Claude API, Terraform.*

## AI engineer

- Built question answering over SEC filings where an LLM fills a typed query plan compiled to parameterized SQL over XBRL facts; on a pre-registered test split run once, **76%** correct and **12%** wrong on **387** generated single-turn analyst questions, against **10%** and **5%** for a naive-RAG baseline that mostly abstains.
- On FinanceBench (**105** questions, second look) answered **65%** correctly against the baseline's **29%** (+36 points, 95% CI 26 to 47), while also stating more wrong answers (**25** against **8**): the pre-registered "no more wrong" bar was not met.
- Measured what each part is worth by ablation: without the SQL path, correct answers on the analyst set fell from **294** to **54** of 387; without the code calculator, FinanceBench fell from **68** to **54** of 105.
- Built a claim-level verifier, measured it, and shipped it **off**: it caught **229 of 253** mechanically injected errors but lowered correct answers on FinanceBench.
- Refused only **3.6%** of answerable test questions (about **618**), where the naive-RAG baseline refused **80%**.
- Checked the LLM grading judge against **46** human-labelled FinanceBench answers (**κ = 0.685**, below the 0.70 target) and reported it beside the scores.
- Optional: trained an ONNX query router (macro-F1 **0.97** on the **308 of 615** held-out questions it decides, **0.81** on all of them; synthetic labels) that gave the same test counts as the LLM planner on the numeric and analyst sets; **not deployed**.

| value | source |
|---|---|
| 294 / 387, 38 / 387, FinanceBench 68 / 25 and 30 / 8, +36.2 [25.7, 46.7], ablation counts | `eval/results/test/tables.json`, `tables.md` |
| 229 of 253 | `eval/results/sprint_c_part2b/verifier_injected_promoted.json` (an upper bound, ADR-096; Claude, not the author, reviewed the injected set, 20 of 339 rows, ADR-094) |
| 3.6% and 80% | `eval/results/test/*.json`, `sets.answerable_false_refusal` (numeric, FinanceBench, narrative, analyst A to E) |
| κ 0.685 (0.776 at HEAD, one label changed by Claude; do not quote alone) | `eval/results/sprint_c_part2b/judge_kappa_v3_two_label_sets.json` |
| macro-F1 0.968 (308 decided), 0.808 (all 615); tau 0.7 | ADR-097, `eval/results/router/2026-12-06_seed13_recalibrate.json` |

**Say if asked:** the analyst questions are generated, none written by a person; the text family is LLM-drafted and Claude-reviewed, and the injected-error set was reviewed by Claude, not by me, so neither is human-verified (ADR-094); a baseline told which filing to read beat the system on FinanceBench (74 correct, 10 wrong).

**Not available:** unsupported-claim rate before and after the verifier: NOT MEASURED. Router share of live traffic and live latency: NOT MEASURED.

## SDE

- Built an Iceberg lakehouse on S3 holding **23.4M** curated XBRL facts (**83.5M** raw rows, 2020q1 to 2026q1) with Spark on AWS Glue, rebuilt in **1,527 s** of job run time.
- Benchmarked Spark against DuckDB on the same rules (**0** differing rows on 7 quarters) and documented that DuckDB is faster at this scale (**113 s** against **277 s** to normalize 7 quarters, on a laptop).
- Built a FastAPI query service with hashed API keys, rate limiting, a versioned answer cache and a daily spend cap in Postgres; with model calls stubbed, the cached path held **200 requests/s** with p95 under **100 ms** on one box through CloudFront.
- Shipped idempotent daily ingestion (EventBridge Scheduler, Step Functions, incremental loader) with Terraform and GitHub Actions deploys. Time from filing to searchable: **NOT MEASURED**.

| value | source |
|---|---|
| 23,437,869 and 83,533,877 rows; 1,527 s | `docs/milestones/track_l_glue_costs.json` |
| DuckDB and Spark timings, 0 differing rows | ADR-007, `docs/milestones/M01-benchmark.json`, `M01-differential-analysis.json` |
| 200 requests/s (model calls stubbed) | `load/results/T8b.json` |

**Not available:** number of filers in the 25-quarter lake, DuckDB cost ratio, numeric-path throughput: NOT MEASURED.

## FDE

- Put a research assistant over SEC filings in front of **9** external testers (**106** questions); found **14** unnecessary refusals and fixed them with tests, after which **13** of the 14 answered on replay.
- Integrated XBRL bulk data, the companyfacts API, 10-K and 10-Q HTML and FinanceBench PDFs, handling restatements, 52/53-week fiscal years and unit scaling; numbers from structured data carry the ids of the facts they came from.
- Live latency over the tester day: p50 **4.4 s**, p95 **13.0 s** (**118** questions, including my own 12).
- Wrote the runbook and a decision log of **83** records.

| value | source |
|---|---|
| testers, questions, refusals | `eval/results/users/2026-12-07_triage.jsonl` (labelled by Claude), `_replay_counts.json` |
| latency | `eval/results/users/2026-12-07_usage.json` |
| 83 records | `docs/decisions.md` headings |

**Say if asked:** the 13-of-14 is on the same questions the fixes were built from, so it is optimistic, and whether the 13 new answers are correct was not checked.

**Not available:** observed sessions, helpful rate, accuracy gain on affected question types for unseen questions: NOT MEASURED.
