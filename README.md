# edgar-verified-qa

Question answering over SEC filings that **shows its sources and refuses when the filings do not support an answer.**

> **Status: draft for Shekar to edit (Sprint E).** Every number below names the file it came from. `NOT MEASURED` means no run has produced it yet.

## What it is

You ask a question about a listed company ("What was Apple's revenue in fiscal 2023?", "What does Microsoft say about competition in its cloud business?"). The system answers with citations or says what it found and what is missing.

- **Numbers come from XBRL facts, never from the model.** The planner turns the question into a typed query plan (company, period, metric, operation). A compiler turns the plan into parameterized SQL over the facts. Arithmetic (ratios, changes, averages) is done by code from cited inputs. The model never writes SQL and never does arithmetic (ADR-002, ADR-050; the text-to-SQL fallback was removed and `engine_nosql` measures what it was worth).
- **Text comes from hybrid retrieval** over 10-K chunks (Postgres full-text + pgvector HNSW, fused, then a cross-encoder rerank). A text answer carries the label "read from the filing text, not from XBRL".
- **Refusal is an answer.** Out-of-scope questions (forecasts, prices) and questions the material cannot answer get one refusal shape: reason, what was found, what is missing (ADR-041).
- **A verifier exists and is off by default.** On the injected-error set it caught 229 of 253 errors; the 24 it misses are numbers in prose that no claim carries. That set is mechanical (mutations of known shapes, written by the author of the checks), so 229 of 253 is an upper bound on unseen errors, not a detection rate on real ones (`eval/results/sprint_c_part2b/verifier_injected_promoted.json`, ADR-096). On dev it costs correct answers through its re-render, so v0.2.0 ships with it off (ADR-096).

Live alpha (invite code only): `https://d32m8s2vnowo3s.cloudfront.net`, version 0.4.0 (`eval/results/sprint_u_round2b/smoke_2026-12-07_v0.4.0.json`). It runs on one EC2 box and may be stopped; see "Cost and teardown".

## Architecture

```mermaid
flowchart LR
  subgraph SRC[Sources]
    FSDS[SEC financial statement datasets<br/>quarterly ZIPs, 2020q1 to 2026q1]
    HTML[10-K and 10-Q HTML<br/>fetched through one rate-limited SEC client]
    FB[FinanceBench<br/>questions and PDFs]
    IDX[SEC daily index<br/>and companyfacts]
  end

  subgraph LAKE[Lake: S3 + Iceberg + Glue Catalog]
    RAW[(raw.fsds_*<br/>raw.filings_html)]
    CUR[(curated.facts, filings,<br/>chunks, chunk_embeddings,<br/>companies)]
    EXP[(exports/serving<br/>Parquet, versioned)]
  end

  subgraph BATCH[Batch: Spark on AWS Glue 5.0]
    J1[fsds_to_iceberg<br/>normalize_facts]
    J2[parse_filings<br/>chunk]
    J3[embed_chunks<br/>bge-small ONNX]
    J4[export_serving]
  end

  subgraph INC[Daily ingestion]
    SCH[EventBridge Scheduler<br/>06:00 UTC] --> SF[Step Functions]
    SF --> DSC[Lambda: discover]
    DSC --> Q1[[SQS filings + DLQ]]
    Q1 --> PF[Lambda: process_filing<br/>parse, chunk, embed]
    SF --> MRG[Lambda: merge to Iceberg]
    MRG --> Q2[[SQS serving-loads + DLQ]]
  end

  subgraph BOX[Serving box: one EC2 instance, Docker]
    LDR[loader: Parquet to Postgres,<br/>atomic version swap]
    PG[(Postgres 17 + pgvector<br/>facts, chunks, tenants,<br/>usage, cache, limits)]
    API[FastAPI /v1/ask<br/>+ one-page UI]
    JG[Jaeger]
  end

  subgraph ENG[Engine inside the API]
    PL[Planner: Haiku 5.5,<br/>typed QueryPlan]
    CMP[Plan compiler<br/>parameterized SQL]
    CALC[calc claims<br/>code does the arithmetic]
    RET[Hybrid retrieval<br/>FTS + HNSW + RRF + rerank]
    CMPS[Composer: Haiku 5.5<br/>claims with provenance]
    VER[Verifier<br/>off by default]
    REF[Refusal:<br/>reason, found, missing]
  end

  FSDS --> J1 --> RAW --> CUR
  HTML --> J2 --> CUR
  FB --> J2
  CUR --> J3 --> CUR
  CUR --> J4 --> EXP --> LDR --> PG
  IDX --> DSC
  PF --> MRG --> CUR
  Q2 --> LDR
  CF[CloudFront] --> API
  API --> PL --> CMP --> PG
  CMP --> CALC --> CMPS
  PL --> RET --> PG
  RET --> CMPS --> VER --> API
  PL --> REF --> API
  API --- PG
  API --- JG
```

The router (a learned classifier in front of the planner, ADR-074) is trained and measured but **not deployed** (ADR-097). The diagram shows what is built; the original plan (`docs/plan/03_architecture_and_stack.md`) differs in places, each recorded as an ADR: Glue instead of EMR Serverless (ADR-027), Step Functions instead of MWAA (ADR-080), Postgres instead of Redis (ADR-070), a static page instead of Next.js (ADR-071).

## Results

**Test split, run once** (2026-12-08 UTC, writer Haiku, verifier and router off). Counts are correct / wrong / abstained. Source: `eval/results/test/tables.md`; discussion and disclosures: `docs/review/18_test_results.md`. The pre-registered rule is "more correct and no more wrong than B0".

| set (n) | B0 | B1 | engine | rule |
|---|---|---|---|---|
| `analyst_v2` single-turn, A-F (387) | 38 / 19 / 330 | 112 / 35 / 71 (on 228; 10 errors) | **294 / 48 / 45** | **fails** (more wrong) |
| `analyst_v2` conversations, by turn (60) | 1 / 3 / 56 | not applicable | **36 / 24 / 0** | **fails** |
| FinanceBench (105, second look) | 30 / 8 / 67 | **74 / 10 / 2** (19 over size cap) | 68 / 25 / 12 | **fails** |
| numeric (168, second look) | 12 / 6 / 150 | not applicable | **160 / 5 / 3** | passes |
| unanswerable (35, second look; refused / answered) | 34 / 1 | not applicable | 31 / 4 | **fails** |
| narrative (35, second look; gold-point coverage, judge uncalibrated) | 47.1% | not applicable | 54.8% | cannot be applied |

- **What it means:** the engine answers far more questions than naive RAG (B0). On `analyst_v2`, FinanceBench and the unanswerable set it also gets more wrong, because B0 mostly abstains. B1 is told which filing to read, and on FinanceBench it beats the engine.
- Engine minus B0, correct: `analyst_v2` A-F +66.1 points (95% CI +61.2 to +70.8), FinanceBench +36.2 (+25.7 to +46.7); wrong: +7.5 (+3.6 to +11.4) and +16.2 (+6.7 to +25.7).
- Answered precision, correct / answered (**post hoc**, not pre-registered): engine 86.0% on A-F, 73.1% on FinanceBench; B0 66.7% and 78.9%; B1 76.2% and 88.1%.
- Without the SQL path (`engine_nosql`) A-F falls to 54 / 156; with the verifier on, FinanceBench is 62 / 30.
- "Second look": these legacy sets were also scored in milestone M5. Family E (text) is LLM-drafted and Claude-reviewed, not human-verified (ADR-094). `analyst_v2` questions are generated; none was written by a person.

**Testers (2026-12-07, before the test run):** 9 external testers, 106 questions, plus 12 of the author's own. Latency p50 4.4 s, p95 13.0 s. Helpful rate NOT MEASURED (`docs/review/18_test_results.md` section 6).

**Judge agreement.** Cohen's kappa of the correctness judge against 46 labelled FinanceBench answers is **0.685** against the labels before one relabel and **0.776** against the labels at HEAD; the target is 0.70 and the higher number must not be quoted alone (`eval/results/sprint_c_part2b/judge_kappa_v3_two_label_sets.json`, ADR-094).

**Pipeline cost (AWS Glue, computed from the recorded runs, not re-run; ADR-099, `docs/milestones/track_l_glue_costs.json`).** Dollars are DPU-hours times the list rate of $0.44; Cost Explorer's DPU-hours agree to 0.04%. What was charged to a card is NOT MEASURED.

| item | value |
|---|---|
| T1: `raw.fsds_num` rows, 25 quarters 2020q1 to 2026q1 | 83,533,877 rows, 1,615,286,668 bytes in the current snapshot |
| T1: `curated.facts` rows | 23,437,869 rows, 844,555,086 bytes in the current snapshot |
| T2: full rebuild (`fsds_to_iceberg` + `normalize_facts`) | 4.244 DPU-hours, $1.868, 1,527 s of job run time; $0.0797 per million facts |
| T2b: embedding 1,097,376 chunks (4 waves, 20 x G.1X) | 39.986 DPU-hours, $17.594, $1.603 per 100k chunks, 9,150 chunks per minute (whole runs) |

**Serving (PRELIMINARY, the M3 box; `docs/milestones/M03-serving-bench.json`).** Numeric lookup p50 1.3 ms, p95 1.7 ms. HNSW recall@10 0.9615 (95% CI 0.9415 to 0.9775) at `ef_search` 800 (it is 0.892 at 200; ADR-040).

**Per question, one smoke each through the live URL** (`eval/results/sprint_c_part2b/smoke_2026-12-07.json`, n 1 each, so these are examples, not distributions): a numeric ask cost $0.0139 and took 3,843 ms; a text ask $0.0540 and 19,406 ms; a refusal $0.00007 and 1,238 ms.

| measurement | value |
|---|---|
| Load, stubbed model calls, one box, through CloudFront (T8; `load/results/T8a.json`, `T8b.json`, `T8c.json`) | cached path: **200 requests/s** with p95 <= 100 ms (T8b); numeric path: NOT MEASURED, no rate met p99 < 150 ms (T8a; the errors include a packaging defect that is not yet fixed, v0.2.2 not approved, `docs/results.md`); retrieval path: NOT MEASURED, no rate met the error limit (T8c) |
| Latency of uncached live questions (T7; `load/results/T7_server_side_2026-12-07.json`, `load/results/T7_live.json`) | 18 answers, p50 18.4 s, p95 25.8 s; numeric p50 3.0 s, narrative p50 21.7 s; $0.718 for the 18 (Haiku writer). 2 of the 20 asks got HTTP 429 and k6 counted 4 failures, so the sample is smaller than planned (`docs/results.md`) |
| Freshness, filing accepted to searchable (T10) | NOT MEASURED |
| Router: planner calls saved, live latency | NOT MEASURED (ADR-097) |

### Who checked the gold (ADR-094)

This matters for how far to trust the table. 31 of 35 sampled numeric rows were checked by Shekar; 4 numeric rows were checked by Claude. **The family E text items (60 drafted, 25 kept, all E2), the injected-error set (339 rows, of which Claude reviewed 20), 14 legacy fiscal-year labels and 12 judge relabels were checked by Claude, not by Shekar. None of that is "human-verified".** The other numeric rows of families A to D (428 in all) are built mechanically from XBRL facts with a second source (424 match, 4 unchecked). Gold files are checksummed (`make check-gold`) and are not edited after seeing a score.

## How to reproduce

You need `uv`, `make`, JDK 17 (Spark tests; the Makefile finds Homebrew's `openjdk@17` or a Debian JDK 17, or set `JAVA_HOME`), and Docker only for item 4 below. Python 3.12 is installed by uv. The commands in the block need no AWS account, no SEC access and no API key: the tests never call real services. They were run from a fresh clone on 2026-12-07 on a Mac, in separate pieces, not as one script (`docs/review/15_track_l_and_e_prep.md`).

```bash
git clone https://github.com/Dhanashekar-k/Verified-Financial-Research-Platform-over-SEC-EDGAR.git edgar-verified-qa
cd edgar-verified-qa
uv sync --all-groups       # not plain `uv sync`: the tests import the spark, api and ml groups
make fetch-model           # downloads the pinned bge-small ONNX model from Hugging Face (data/models); 48 tests need it
make lint                  # ruff, ruff format --check, mypy --strict on app/engine and app/llm (7 s)
make check-gold            # gold files match eval/sets/CHECKSUMS (under 1 s)
make test                  # unit and property tests, nothing live (about 7.5 minutes)
make report                # regenerates the auto tables of docs/results.md from eval/results/*.json, $0; it rewrites that file
```

1. `make test` after only `uv sync` fails at collection (60 errors: no `psycopg`, `pyspark`, `fastapi`, `pyarrow`); after `uv sync --all-groups` and before `make fetch-model`, 48 embedding and ingestion tests error with "embedding model not found".
2. **Re-running the evaluations is not a clone-and-go step.** `make bench ... MODE=replay` replays the recorded model calls (no API spend), but the retrieval still runs against the serving Postgres with the loaded corpus (`EDGARQA_SERVING_DSN`), which a fresh clone does not have. It is reproduced only after item 5. `make verify-adversarial` and `make verify-ablation` fail in a fresh clone (the first on an input-format error, the second because the saved trace is not the one the verdicts were given for); they are older targets that were not repaired.
3. The recorded results are in `eval/results/` and `docs/milestones/`; the cassettes of the model calls are under `eval/cassettes/`.
4. **The local stack and the mock-engine UI (not run in the fresh-clone test).** `make up` starts Postgres + pgvector, Redis and Jaeger; **host port 5432 must be free**, and on a machine that already runs a Postgres there it will not start. Then `make api-dev` and open http://localhost:8000. The mock engine has no filings and no model.
5. **Rebuild the real corpus (spends AWS money; you run these, with your own account).** The lake is built by Glue jobs (`make glue-deploy YES=1`, then the jobs named in `docs/plan/M01_xbrl_lakehouse.md` to `M03_serving_and_embeddings.md`), exported with `make export VERSION=1` and loaded into the box's Postgres (`make remote-load`). The live engine needs `EDGARQA_ANTHROPIC_API_KEY`. Infrastructure is Terraform under `infra/terraform` (`make tf-plan`; read the plan before `make tf-apply`); deploys are by tag (`make deploy TAG=vX.Y.Z YES=1`). `docs/runbook.md` has the order, the rollback and the incident table.

Repository map: `app/engine` (planner, compiler, retrieval, composer, verifier, router), `app/api` (FastAPI, limits, spend guard, cache), `app/llm` (the only model boundary), `pipelines` (fetch, parsing, Spark, ingestion Lambdas), `serving` (loader, schema, bench), `eval` (harness, gold sets, scorers, results), `ml/router`, `infra/terraform`, `load` (k6 scripts), `docs`.

## Cost and teardown

The serving box bills while it runs; the disk and the Elastic IP bill while it is stopped (`docs/runbook.md` section 7). `make stop-serving YES=1` pauses it and `make destroy-compute CONFIRM=yes` removes the CDN, the box and the IP (it keeps the lake). Dollar cost of the whole project: NOT MEASURED (credits zero Cost Explorer's dollar field here).

## Decisions: ADR index

The full text is `docs/decisions.md` (83 entries numbered up to 109, with gaps; ADR-010 is a "not needed" stub). The ones to read first:

| ADR | Decision |
|---|---|
| 001 | The Iceberg lake is the source of truth; Postgres is a rebuildable serving copy |
| 002, 050 | Numbers come from a typed plan compiled to SQL; the LLM never writes SQL; the SQL fallback was removed |
| 003, 007 | Iceberg over plain Parquet; DuckDB against Spark, measured |
| 017, 087 | Originally reported against restated values; a fiscal-year label is the company's own |
| 027 | Spark runs on AWS Glue 5.0 because an Organization policy denies EMR Serverless |
| 040 | HNSW `ef_search` 800, because recall@10 reaches 0.95 only at the top of the range |
| 041 | One refusal shape everywhere: reason, found, missing |
| 048, 052, 053 | A flexible front door over a deterministic numeric core; calculator and labelled text fallback; scoped retrieval |
| 051, 056, 055 | Equal-rules scoring; fair baselines B0 and B1; the `analyst_v2` generator |
| 057, 096 | The verifier reshaped to two checks, and left off by default |
| 070, 071, 072 | Limits and cache in Postgres; a static UI; CloudFront in front of one box |
| 074, 097 | A learned router, and why it is not deployed |
| 080, 081, 083 | Step Functions, delete-then-append merges, the incremental loader |
| 094 | Who checked which gold, and what "verified" means here |
| 099 | T1, T2 and T2b are computed from recorded runs |

The rest (data-quality rules, parser edge cases, the M3 serving decisions, the ingestion contracts, eval-harness fixes) are in the same file in order of entry.

## Limits

The test split was run once, and nothing in the system was changed in response to it. The `analyst_v2` text family is LLM-drafted and Claude-reviewed, and the judge's agreement with human labels was not measured on it. The fiscal range is 2020q1 to 2026q1, not the full history. The router's held-out labels are synthetic. Tester ratings are NOT MEASURED. Known gaps found on test are listed in `docs/review/18_test_results.md` section 5.

## Reference data snapshots


`curated.companies` is built from two files frozen under `data/` (gitignored; `make fetch-reference` recreates them):

| File | Source | Fetched on |
|---|---|---|
| `data/company_tickers_<date>.json` | `https://www.sec.gov/files/company_tickers.json`, fetched through the shared SEC client | 2026-11-17 |
| `data/sp500_<date>.csv` (`ticker,name`) | the public GitHub dataset `datasets/s-and-p-500-companies` (`constituents.csv`) | 2026-11-17 |

**S&P 500 membership is a single snapshot.** The index changes over time, so `in_sp500` is the
list as fetched on 2026-11-17, not who was a member in each fiscal year of the facts. The
upstream dataset's own as-of date is NOT MEASURED (it is a community-maintained file and can lag
the real index). The fetch dates and the SHA-256 of both files are stored as table properties on
`curated.companies` (`edgarqa.sp500_snapshot_date`, `edgarqa.sp500_sha256`,
`edgarqa.ticker_map_snapshot_date`, `edgarqa.ticker_map_sha256`; see `SHOW TBLPROPERTIES`).
`in_financebench` is NULL until the FinanceBench documents are loaded.
