# 05: Data contracts (inputs, tables, API, eval files)

Keep this open while building. Contracts are what Claude Code builds against, so if you change one, change it here first, then in code, then add an ADR.

Sample values marked *(illustrative)* show the shape. Verify real values against your data in M1. Apple (CIK 320193) is the running example because the M1 spot check uses it.

---

## 1. Inputs

### 1.1 Financial Statement Data Sets (FSDS), the big-data input

- **Where:** `https://www.sec.gov/files/dera/data/financial-statement-data-sets/{YYYY}q{N}.zip` (2009q2 onward; **2009q1 is headers only**) [Certain]. Check the SEC page for the latest quarter released.
- **What changed:** in **December 2024** the data sets were reprocessed to include only submissions and numeric data **from the primary financial statements**, and a **`segments` field was added to NUM** [Certain]. Older "archive" versions exist; use the current ones.
- **Format:** each ZIP holds `sub.txt`, `num.txt`, `tag.txt`, `pre.txt` (+ `readme.htm`). They're UTF-8, tab-delimited, with a header row of lowercase column names [Certain].
- **NUM key** (per the SEC docs): `adsh, tag, version, ddate, qtrs, uom, segments, coreg` [Certain for most fields; read the bundled readme for the exact current list].

| Table | Columns you'll use | Notes |
|---|---|---|
| `sub` (one row per submission) | `adsh, cik, name, sic, countryba, fye, form, period, fy, fp, filed, accepted, prevrpt, afs, wksi, instance` | `fye` = fiscal-year-end MMDD; `period` = balance-sheet date (yyyymmdd); `fy/fp` describe the **filing**, not each fact |
| `num` (every numeric fact) | `adsh, tag, version, ddate, qtrs, uom, segments, coreg, value, footnote` | `ddate` = period end yyyymmdd; `qtrs` 0 = instant, 1 = quarter, 2–3 = YTD, 4 = annual; `version` = taxonomy (e.g. `us-gaap/2023`) or the adsh for custom tags |
| `tag` (tag definitions) | `tag, version, custom, abstract, datatype, iord, crdr, tlabel, doc` | `tlabel` gives labels for concept-mapping synonyms |
| `pre` (where facts sit in statements) | `adsh, report, line, stmt, inpth, tag, version, plabel, negating` | `stmt` ∈ {BS, IS, CF, EQ, CI, …}; `plabel` = the filer's own label |

*(illustrative)* `num.txt` rows:
```
adsh                  tag                                              version       ddate     qtrs uom segments coreg value          footnote
0000320193-23-000106  RevenueFromContractWithCustomerExcludingAssessedTax us-gaap/2023 20230930  4    USD                    383285000000.0000
0000320193-23-000106  RevenueFromContractWithCustomerExcludingAssessedTax us-gaap/2023 20220930  4    USD                    394328000000.0000
0000320193-23-000106  Assets                                           us-gaap/2023  20230930  0    USD                    352583000000.0000
```
Note the second row: the FY2023 10-K also reports **FY2022** (a comparative). Your fiscal-period logic must assign that row to FY2022, not FY2023.

**On-disk layout written by `pipelines/fetch/download_fsds.py`** (local `--dest`, default `data/raw/fsds`; S3 is not supported yet):
```
{dest}/{q}/sub.txt.gz  num.txt.gz  tag.txt.gz  pre.txt.gz  readme.htm
{dest}/_manifest.json
```
The `.gz` files are deterministic (no name or mtime in the header). `_manifest.json` has one key per quarter, and the keys are sorted:
```json
{"2023q3": {"source_url": "https://www.sec.gov/files/dera/data/financial-statement-data-sets/2023q3.zip",
            "zip_bytes": 0, "zip_sha256": "<hex>", "downloaded_at": "<ISO-8601 UTC>",
            "files": {"sub": {"bytes": 0, "sha256": "<hex>"}, "num": {...}, "tag": {...}, "pre": {...}}}}
```
`bytes` and `sha256` under `files` describe the **gzipped** file on disk. A quarter is "complete" (and skipped on rerun) when its entry is well-formed and all four `.gz` files exist with the recorded `bytes`. `downloaded_at` is the only non-deterministic field. A manifest that cannot be parsed is moved aside to `_manifest.json.corrupt-<timestamp>`, never overwritten.

### 1.2 Company Facts (cross-check and daily refresh)

- **Per company:** `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json` (CIK zero-padded to 10 digits) [Likely]. Bulk: `companyfacts.zip` from the EDGAR APIs page.
- **Shape** *(illustrative)*:
```json
{"cik": 320193, "entityName": "Apple Inc.",
 "facts": {"us-gaap": {"RevenueFromContractWithCustomerExcludingAssessedTax": {
   "label": "Revenue from Contract with Customer, Excluding Assessed Tax",
   "units": {"USD": [
     {"start": "2022-09-25", "end": "2023-09-30", "val": 383285000000,
      "accn": "0000320193-23-000106", "fy": 2023, "fp": "FY", "form": "10-K",
      "filed": "2023-11-03", "frame": "CY2023"}]}}}}}
```
- `frame` (for example `CY2023`, `CY2023Q3`, `CY2023Q3I` for instants) is SEC's calendar-aligned de-duplicated view. Store it; it's useful for cross-company comparisons [Likely].

### 1.3 Submissions (which documents to fetch)

- `https://data.sec.gov/submissions/CIK##########.json` → `filings.recent.{accessionNumber, form, filingDate, reportDate, primaryDocument}` arrays, plus `filings.files` for older pages [Likely].
- **Document URL:** `https://www.sec.gov/Archives/edgar/data/{cik}/{accession_no_dashes}/{primaryDocument}` *(illustrative: `.../320193/000032019323000106/aapl-20230930.htm`)*.

### 1.4 Daily index (incremental)

- `https://www.sec.gov/Archives/edgar/daily-index/{YYYY}/QTR{n}/master.{YYYYMMDD}.idx`, pipe-delimited `CIK|Company Name|Form Type|Date Filed|Filename` after a header block [Likely; confirm the format in M10]. Filter forms `10-K, 10-K/A, 10-Q, 10-Q/A` and tracked CIKs.

### 1.5 Ticker map and S&P 500 list

- `https://www.sec.gov/files/company_tickers.json` → `{"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}, ...}` [Likely].
- S&P 500 constituents: any public list, frozen to a dated CSV `data/sp500_2026-11-16.csv` (ticker, name). Membership changes over time; say in the README that you used a single snapshot.

### 1.6 FinanceBench (open sample)

- Hugging Face `PatronusAI/financebench`: **150 annotated questions**, license **CC-BY-NC-4.0**; source PDFs in the GitHub repo `patronus-ai/financebench` under `pdfs/` [Certain].
- Fields you'll use: `financebench_id, company, doc_name, question, answer, evidence[] (evidence_text, page), question_type, question_reasoning` [Likely; verify the JSONL keys].
- Measured 2026-11-17 on all 150 questions (189 evidence items): the evidence keys are `evidence_text`, `evidence_page_num` and `evidence_text_full_page`, and `evidence_page_num` is the **0-based** PDF page index (189/189 found the text on that index). `curated.chunks.page` for PDFs is **1-based** (PyMuPDF index + 1, the number a PDF viewer shows and `#page=N` uses), so a gold `page` converts as `evidence_page_num + 1`.
- The non-commercial license is fine for a portfolio. Attribute it in the README, and don't use it in anything sold.

### 1.7 SEC access rules (shared HTTP client, M1)

- **User-Agent** with your name and contact email on every request; **≤ 10 requests/second** in total across all your machines [Certain]. Run at **≤ 8 req/s** for headroom.
- Send `Accept-Encoding: gzip, deflate`; retry 429/5xx with exponential backoff + jitter and honor `Retry-After`; cap concurrency.
- Configure it as `SEC_USER_AGENT="Dhanashekar Kandaswamy <your-email>"` in `.env`. Never hard-code it.

---

## 2. Lakehouse tables (Iceberg; Glue database = namespace)

### 2.1 Raw

```sql
-- Spark SQL; catalog name `lake`
CREATE TABLE lake.raw.fsds_sub (
  adsh string, cik int, name string, sic int, countryba string, fye string, form string,
  period int, fy int, fp string, filed int, accepted timestamp, prevrpt int, afs string,
  wksi int, instance string, src_quarter string, ingested_at timestamp
) USING iceberg PARTITIONED BY (src_quarter);

CREATE TABLE lake.raw.fsds_num (
  adsh string, tag string, version string, ddate int, qtrs int, uom string,
  segments string, coreg string, value decimal(28,4), footnote string,
  src_quarter string, ingested_at timestamp
) USING iceberg PARTITIONED BY (src_quarter);
-- fsds_tag and fsds_pre: mirror the source columns + src_quarter, ingested_at
-- fsds_sub keeps 16 of the file's 36 columns. `accepted` is US Eastern wall-clock time as EDGAR writes it,
-- stored as-is (not converted to UTC); `period`, `filed`, `ddate` are yyyymmdd ints, month-end rounded for ddate/period.

CREATE TABLE lake.raw.filings_html (          -- metadata only; the HTML itself lives in S3
  accession string, cik int, form string, filed date, report_date date, url string,
  s3_uri string, bytes bigint, sha256 string, http_status int, fetched_at timestamp
) USING iceberg PARTITIONED BY (form);
-- One row per target filing, merged on accession. `report_date` is the submissions API's reportDate
-- (curated.filings.period_of_report); NULL if the SEC gave none. `bytes` and `sha256` describe the STORED object
-- (the gzip at s3_uri). A failed fetch is a row too: http_status set (NULL if no response) and
-- s3_uri, bytes, sha256 NULL; it is retried on the next fetch run. Loaded from the fetcher's
-- `_manifest.jsonl` by pipelines/spark/load_filings_html.py.
```

### 2.2 Curated

```sql
CREATE TABLE lake.curated.companies (
  cik int, name string, ticker string, sic int, fye_mmdd string,
  in_sp500 boolean, in_financebench boolean, aliases array<string>
) USING iceberg;

CREATE TABLE lake.curated.facts_history (       -- every reported version of every fact
  fact_id bigint,             -- xxhash64(fact_key, accession): unique per version (same as facts.fact_id). A derived Q4 (derived_from not null) uses xxhash64(fact_key, accession, nine_month_accession) instead, so it can never equal a real fact's fact_id (ADR-022)
  fact_key bigint,            -- xxhash64(cik, tag, taxonomy, period_end, qtrs, uom); taxonomy is the year-stripped family (see below)
  cik int, tag string, taxonomy string, is_custom boolean, uom string, qtrs int,
  period_start date, period_end date,
  fiscal_year int, fiscal_period string,       -- FY | Q1..Q4 | H1 | 9M; an instant (qtrs = 0) is FY at the year end, else Q1..Q3
  calendar_frame string,                       -- e.g. CY2023, CY2023Q3, CY2023Q3I; the trailing I (with qtrs = 0) marks an instant
  value decimal(28,4),
  accession string, form string, filed date, is_amendment boolean,
  dq_flags array<string>,     -- same meaning as in facts; carried here so rebuilding facts from history keeps them
  source string,              -- 'fsds' in M1. 'companyfacts' is reserved for the M10 incremental path; M1 uses companyfacts only as a cross-check
  derived_from array<bigint>  -- null unless this row is a derived Q4: then [fact_id of the FY fact, fact_id of the 9M fact]
) USING iceberg PARTITIONED BY (fiscal_year);
-- Consolidated facts only (coreg IS NULL and segments null/empty). Segmented rows go to facts_dimensional.
-- taxonomy = the prefix of FSDS `version` with the year stripped: 'us-gaap/2023' -> 'us-gaap', 'dei/2023' -> 'dei';
-- 'custom' when version == adsh. The year is NOT part of fact_key: restating a filing under a newer taxonomy year
-- must land on the same fact_key as the original, otherwise a fact and its restatement would never be grouped.
-- Derived Q4 rows (M01 §3.5 rule 5; flow concepts only, never instants, nor per-share ('/'), 'pure' or 'shares' units):
--   source = 'fsds', form and accession = those of the FY parent row, which must come from a 10-K-family filing
--   (form in '10-K', '10-KT', '10-K/A'; ADR-022): an FY (qtrs = 4) row of any other form, such as a 10-Q's
--   trailing-twelve-month figure or a registration statement, is never a parent. The 9M parent may have any form.
--   fact_id = xxhash64(fact_key, accession, nine_month_accession): a derived row can never equal a real fact's fact_id.
--   qtrs = 1, period_end = the FY end, fiscal_period = 'Q4', dq_flags contains 'q4_derived',
--   derived_from = [FY fact_id, 9M fact_id] so M6 can re-execute FY - 9M.
--   Derived per provenance tier within (cik, tag, taxonomy, uom, fiscal_year): the original Q4 from the original FY and 9M,
--   the latest Q4 from the latest FY and 9M. derived_from points only at parent rows that `facts` retains (a parent whose
--   versions all carry one value is retained as its ORIGINAL version, see `facts`). Ties between candidate parents go to the
--   latest filed (the original tier: earliest filed); a tie on (filed, accession) goes to the row that sorts first by (value
--   ascending, NULLs last, period_end, qtrs), and 9M period-end groups that still tie go to the group whose first row sorts
--   first (ADR-022: the reference sorts its input by accession, value, period_end, ... before any tie-sensitive step).
--   Tiers that land on the same fact_id (same FY parent accession, i.e. only the 9M was restated) are deduplicated: the row
--   whose 9M parent was filed latest survives, with is_latest = is_original = true, is_restated = false, n_versions = 1.
--   When the FY itself was restated the tiers have different FY accessions: both rows are kept (latest and original).
--   Their fact_key differs from the FY fact's (qtrs 1 vs 4). A directly reported Q4 (qtrs = 1, fiscal_period Q4) for the same
--   (cik, tag, taxonomy, uom, fiscal_year), in ANY accession, always wins: nothing is derived for that fiscal year, and the
--   direct row does not get 'q4_derived'.

CREATE TABLE lake.curated.facts (               -- latest version per fact_key, plus the original when it differs (M1 §3.5); one row, the ORIGINAL version (the native filing), when all versions share a value
  fact_id bigint,             -- xxhash64(fact_key, accession): unique per version; a derived Q4 uses xxhash64(fact_key, accession, nine_month_accession), see facts_history
  fact_key bigint,            -- groups versions of the same fact; same definition as facts_history.fact_key
  cik int, tag string, taxonomy string, is_custom boolean, uom string, qtrs int,
  period_start date, period_end date, fiscal_year int, fiscal_period string, calendar_frame string,
  value decimal(28,4), accession string, form string, filed date,
  is_latest boolean, is_original boolean,      -- both true on the single collapsed row; that row carries the ORIGINAL version's accession, form and filed, so the default answer cites the native filing
  n_versions int, is_restated boolean,         -- restated = more than one distinct value across versions
  dq_flags array<string>,                      -- e.g. ['fy_mismatch_companyfacts','q4_derived']
  derived_from array<bigint>,                  -- same meaning as in facts_history (derived Q4 only)
  anomaly_score float                          -- filled by S1 (null until then)
) USING iceberg PARTITIONED BY (fiscal_year);
-- Consolidated facts only: coreg IS NULL and segments null/empty. This is the table the plan compiler reads.

CREATE TABLE lake.curated.facts_dimensional (   -- segmented (dimensional) rows, kept out of facts so they can't leak into company totals
  fact_id bigint,             -- xxhash64(fact_key, accession); a derived Q4 uses xxhash64(fact_key, accession, nine_month_accession)
  fact_key bigint,            -- xxhash64(cik, tag, taxonomy, period_end, qtrs, uom, segments)
  cik int, tag string, taxonomy string, is_custom boolean, uom string, qtrs int,
  segments string,            -- FSDS `segments` value, non-empty by definition
  period_start date, period_end date, fiscal_year int, fiscal_period string, calendar_frame string,
  value decimal(28,4), accession string, form string, filed date,
  is_latest boolean, is_original boolean, n_versions int, is_restated boolean,   -- same semantics as facts
  dq_flags array<string>
) USING iceberg PARTITIONED BY (fiscal_year);
-- Rows with segments non-empty and coreg IS NULL. Not loaded into Postgres (M3) until a milestone needs them.
-- Co-registrant rows (coreg IS NOT NULL) are not curated; they stay in raw.fsds_num.

CREATE TABLE lake.curated.filings (
  accession string, cik int, form string, filed date, accepted_at timestamp, period_of_report date,
  fiscal_year int, fiscal_period string, primary_doc_url string, html_s3_uri string,
  parse_status string, parse_error string, n_sections int, n_chunks int, doc_source string,
  dq_flags array<string>
) USING iceberg PARTITIONED BY (fiscal_year);
-- fiscal_year / fiscal_period use the SAME rules as curated.facts (ADR-023), so text and numbers agree:
--   fiscal_year   = y_end(period_of_report, fye_mmdd) + label_offset(cik)    (fiscal_ref.y_end, label_offsets)
--   fiscal_period = 'FY' for 10-K and 10-K/A; Q1..Q3 for 10-Q and 10-Q/A    (fiscal_ref.fiscal_period_label)
-- fye_mmdd is the fsds_sub.fye of the same accession, else curated.companies.fye_mmdd.
-- If period_of_report or fye_mmdd is missing, fiscal_year / fiscal_period fall back to fsds_sub.fy / fp
-- of the same accession. If that is missing too they are NULL. dq_flags (empty array, never NULL):
--   fiscal_from_fsds_sub          labels taken from fsds_sub (the derivation was impossible)
--   fiscal_unresolved             no labels at all (both sources missing)
--   fiscal_differs_from_fsds_sub  derived labels differ from fsds_sub.fy/fp (derived ones are kept)
--   fye_from_companies            fye_mmdd came from curated.companies, not from this accession's sub row
--   label_offset_default          the company has no 10-K in fsds_sub, so offset 0 was assumed (as in facts)
--   label_offset_varies           the company's label offset is not constant (same flag as in facts)
-- PDF documents (FinanceBench): fiscal_year / fiscal_period come from doc_name (e.g. 3M_2018_10K -> 2018, FY).

CREATE TABLE lake.curated.chunks (
  chunk_id string,            -- {accession}#{section}#{chunk_index:04d}   (PDF: fb:{doc_name}#p{page}#{idx})
  cik int, accession string, form string, fiscal_year int, fiscal_period string,
  section string,             -- '1','1A','1C','7','7A','8',... or 'PDF'
  section_title string, chunk_index int, text string, n_tokens int, is_table boolean,
  source_url string, anchor string, page int, doc_source string,   -- edgar_html | financebench_pdf
  corpus_version int
) USING iceberg PARTITIONED BY (doc_source, fiscal_year);

CREATE TABLE lake.curated.chunk_embeddings (
  chunk_id string, model_name string, dim int, embedding array<float>, embedded_at timestamp
) USING iceberg PARTITIONED BY (bucket(16, chunk_id));
-- model_name = 'BAAI/bge-small-en-v1.5', the name the contract and the manifest use. fastembed resolves that name to the
-- QUANTIZED ONNX 'Qdrant/bge-small-en-v1.5-onnx-Q' (model_optimized.onnx), not the fp32 model; the exact artifact is pinned by
-- sha256 in the export manifest (`embedding_artifact`). Vectors are L2-normalized float32, dim 384. EVERY chunk IN THE
-- EMBEDDING SCOPE is embedded, including degenerate ones (n_tokens <= 5), so "missing = 0" stays checkable over that scope;
-- degenerate chunks are dropped only at export (section 2.3).
-- Embedding scope (ADR-037): `form IN ('10-K','10-K/A') OR doc_source = 'financebench_pdf'`. EDGAR 10-Q and 10-Q/A chunks
-- (doc_source = 'edgar_html') are deliberately NOT embedded: serving is 10-K-only and quarterly numbers come from curated.facts.
-- "Complete" therefore means: no in-scope chunk lacks a row here. Adding 10-Q later is an incremental run, not a rebuild.
-- The query side must use the same artifact; fastembed's query_embed adds NO BGE query instruction for this model (query_embed == passage_embed).

CREATE TABLE lake.curated.corpus_versions (     -- one row per serving export (M3); corpus_version = previous max + 1
  corpus_version int, created_at timestamp, git_sha string,
  facts_rows bigint, chunks_rows bigint, chunks_excluded bigint,
  embedding_model string, embedding_artifact_sha256 string, dim int,
  facts_snapshot_id bigint, chunks_snapshot_id bigint, chunk_embeddings_snapshot_id bigint,
  export_uri string
) USING iceberg;
-- Tiny table. The export job appends one row after it has written the Parquet files and _MANIFEST.json (same values as the manifest).
-- Re-exporting version N replaces its row (MERGE on corpus_version), never appends a second one.
```

### 2.3 Exports (lake → serving)

`s3://<lake-bucket>/exports/serving/corpus_version=N/{companies,facts,chunks}/*.parquet` plus `_MANIFEST.json`:
```json
{"corpus_version": 7, "created_at": "2026-12-04T03:12:00Z", "git_sha": "abc1234",
 "facts_rows": 0, "chunks_rows": 0, "embedding_model": "BAAI/bge-small-en-v1.5", "dim": 384,
 "embedding_artifact": {"hf_repo": "Qdrant/bge-small-en-v1.5-onnx-Q", "hf_revision": "<40-hex commit>",
                        "onnx_file": "model_optimized.onnx", "onnx_sha256": "<hex>"},
 "chunk_exclusions": {"rule": "n_tokens <= 5", "count": 0},
 "companies_rows": 0,
 "files": {"companies": [{"path": "companies/part-00000.parquet", "rows": 0, "bytes": 0}], "facts": ["..."], "chunks": ["..."]},
 "filters": {"facts": "<the facts filter, human readable>", "chunks": "<the chunks filter, human readable>"},
 "embedding_scope": {"rule": "form IN ('10-K','10-K/A') OR doc_source = 'financebench_pdf'",
                     "not_embedded": {"rule": "doc_source = 'edgar_html' AND form IN ('10-Q','10-Q/A')", "count": 0,
                                      "reason": "serving is 10-K-only; quarterly numbers come from curated.facts (ADR-037)"}},
 "iceberg_snapshots": {"curated.facts": 0, "curated.chunks": 0, "curated.chunk_embeddings": 0}}
```
Record the Iceberg snapshot IDs. You can then reproduce any eval run against the exact corpus with time travel.
- `files` lists every Parquet file of each table with its footer row count and size (paths relative to the export prefix); `facts_rows`, `chunks_rows` and `companies_rows` equal the sums of those counts, and the loader checks both against the footers before loading. `filters` states the filters that produced the export, so a reader can reproduce it.
- `embedding_artifact` pins the ONNX file that produced the vectors (fastembed's name `BAAI/bge-small-en-v1.5` is the quantized Qdrant build, ADR-032). The loader and any query embedder must use the same file.
- `chunk_exclusions` records chunks that are embedded in the lake but NOT exported. Rule: `n_tokens <= 5` (degenerate, near-empty chunks whose vectors carry no meaning). `count` is the exact number dropped by this export; `chunks_rows` is the count AFTER the exclusion. The count is measured by the export and recorded for audit; whoever runs it compares it with the pre-flight count (ADR-035), the job itself does not fail on it.
- `embedding_scope` records the deliberate scope decision: 10-Q and 10-Q/A chunks of `doc_source = 'edgar_html'` are in `curated.chunks` but have no embedding and are not exported, so their absence is a scope decision, not a gap. `not_embedded.count` is the exact number of such chunks in `curated.chunks` at export time (1,759,310 when this was decided: 1,756,066 + 3,244).
- `chunks` exports only `form IN ('10-K','10-K/A')` or `doc_source = 'financebench_pdf'` until a milestone decides to serve 10-Q text; `curated.chunks.corpus_version` is not exported and `tenant_id` is exported as NULL.

---

## 3. Serving store (Postgres 17 + pgvector 0.8.x)

**Runtime (M3 onward).** The serving store runs on a **cloud** Postgres, not on the developer's laptop: the real load, the index builds and the retrieval bench run there. M3 uses Docker `pgvector/pgvector:pg17` on an EC2 `m7i.large` (non-burstable; flex instances throttle under sustained load and would distort build and latency numbers, ADR-034). Docker + Testcontainers on a laptop remain for unit and integration tests only.
**Version requirement (the loader asserts it and fails fast):** PostgreSQL **17**, pgvector **>= 0.8.0**, 0.8.x preferred. Why: `halfvec` needs >= 0.7, HNSW needs >= 0.5, iterative index scans (filtered ANN, `hnsw.iterative_scan`) need >= 0.8. Any managed Postgres used later (RDS, Aurora PostgreSQL) must meet the same floor; check `SELECT extversion FROM pg_extension WHERE extname = 'vector'` rather than trusting a release-note table (AWS lists pgvector 0.8.1 for Aurora 17.9, from the AWS docs via web search, not verified on the cluster). `database-1` (Aurora 17.9) was not used: AWS's Free-plan pages cap Aurora at 1 GiB storage and 4 ACU (ADR-034).

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE companies (cik int PRIMARY KEY, name text NOT NULL, ticker text,
  sic int, fye_mmdd char(4), aliases text[] NOT NULL DEFAULT '{}');

-- versioned tables; views point at the live version (atomic swap, M3)
CREATE TABLE facts_v7 (
  fact_id bigint PRIMARY KEY, fact_key bigint NOT NULL, cik int NOT NULL, tag text NOT NULL, taxonomy text NOT NULL,
  uom text NOT NULL, qtrs smallint NOT NULL, period_start date, period_end date NOT NULL,
  fiscal_year smallint NOT NULL, fiscal_period text NOT NULL, calendar_frame text,
  value numeric NOT NULL, accession text NOT NULL, form text NOT NULL, filed date NOT NULL,
  is_latest boolean NOT NULL, is_original boolean NOT NULL,
  is_restated boolean NOT NULL DEFAULT false, anomaly_score real,
  derived_from bigint[]                                           -- derived Q4 only; the verifier (M6) re-executes FY - 9M from these
);
CREATE INDEX ON facts_v7 (cik, tag, fiscal_year, fiscal_period, uom) WHERE is_original;   -- default answer path
CREATE INDEX ON facts_v7 (fact_key);
CREATE INDEX ON facts_v7 (tag, fiscal_year, fiscal_period);       -- for rank/compare across companies

CREATE TABLE chunks_v7 (
  chunk_id text PRIMARY KEY, cik int, accession text, form text,
  fiscal_year smallint, fiscal_period text, section text, section_title text,
  chunk_index int, text text NOT NULL, n_tokens int, is_table boolean,
  source_url text, anchor text, page int, doc_source text, tenant_id int,   -- tenant_id null = public corpus (S2)
  tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
  embedding halfvec(384) NOT NULL
);
CREATE INDEX ON chunks_v7 USING gin (tsv);
CREATE INDEX ON chunks_v7 USING hnsw (embedding halfvec_cosine_ops) WITH (m = 32, ef_construction = 128);   -- measured on the M3 corpus, ADR-040 (m = 16, ef_construction = 64 reached recall@10 0.92 at ef_search 800)
CREATE INDEX ON chunks_v7 (cik, fiscal_year);

CREATE OR REPLACE VIEW facts AS SELECT * FROM facts_v7;    -- swapped in one transaction
CREATE OR REPLACE VIEW chunks AS SELECT * FROM chunks_v7;
CREATE TABLE corpus_state (id int PRIMARY KEY DEFAULT 1 CHECK (id = 1), live_version int NOT NULL,
  previous_version int, swapped_at timestamptz);   -- previous_version = the rollback target; NULL before the first swap
-- Swap: ONE transaction replaces both views and sets live_version = N, previous_version = <old live_version>, swapped_at = now().
-- Rollback: the same transaction shape with the pair exchanged (live_version = old previous_version, previous_version = old live_version).
-- Retention: after a swap or rollback, drop every facts_vK / chunks_vK whose K is NOT in (live_version, previous_version). It is
-- never "N-2": after swap 1, swap 2, rollback to 1, load 3, version 1 is live and must survive. Loading N is refused only when N is the
-- LIVE version (its tables are serving); reloading the previous version drops and recreates it, which replaces the rollback target until the reload finishes (ADR-038). The loader is the single writer (one load at a time); corpus_version = max + 1 assumes that.

CREATE TABLE tenants (tenant_id serial PRIMARY KEY, name text, created_at timestamptz DEFAULT now(),
  daily_question_cap int DEFAULT 50);
CREATE TABLE api_keys (key_id serial PRIMARY KEY, tenant_id int REFERENCES tenants,
  key_hash bytea UNIQUE NOT NULL, label text, created_at timestamptz DEFAULT now(), revoked_at timestamptz);
CREATE TABLE invite_codes (code_hash bytea PRIMARY KEY, tenant_id int REFERENCES tenants,
  max_uses int DEFAULT 1, uses int DEFAULT 0, expires_at timestamptz);

CREATE TABLE usage_log (
  request_id text PRIMARY KEY, tenant_id int, created_at timestamptz DEFAULT now(),
  question text, route text, route_source text, route_conf real,
  verification_status text, n_claims int, n_dropped int, refused boolean,
  cached boolean, latency_ms int, input_tokens int, output_tokens int, cost_usd numeric(10,6),
  corpus_version int, engine_version text, trace_id text, error text
);
CREATE TABLE feedback (feedback_id serial PRIMARY KEY, request_id text REFERENCES usage_log,
  rating smallint CHECK (rating IN (-1, 1)), comment text, created_at timestamptz DEFAULT now(),
  triage_label text, triaged_at timestamptz);          -- data|mapping|retrieval|generation|verification|ux
```

**API tables (ADR-070; `serving/sql/api/001_api_schema.sql`, idempotent).** The API keeps its rate limit, spend guard, answer cache and per-stage timings in Postgres, with no Redis. `usage_log` above is unchanged (it has no per-stage columns).
```sql
CREATE TABLE api_bucket (bucket text PRIMARY KEY, tokens double precision NOT NULL,
  updated_at timestamptz NOT NULL);                          -- token bucket per "key:<key_id>" / "redeem:<ip>"; one atomic upsert per request
CREATE TABLE api_tenant_day (tenant_id int NOT NULL, day date NOT NULL, n int NOT NULL DEFAULT 0,
  PRIMARY KEY (tenant_id, day));                             -- questions per tenant per UTC day (tenants.daily_question_cap)
CREATE TABLE api_spend (day date PRIMARY KEY, usd numeric(12,6) NOT NULL DEFAULT 0);   -- global LLM spend per UTC day: reservations + reconciled actuals
CREATE TABLE api_cache (cache_key text PRIMARY KEY, response jsonb NOT NULL, corpus_version int,
  created_at timestamptz NOT NULL DEFAULT now(), expires_at timestamptz NOT NULL, hits int NOT NULL DEFAULT 0);   -- key includes corpus_version
CREATE TABLE api_stage_log (id bigserial PRIMARY KEY, request_id text NOT NULL, stage text NOT NULL,
  duration_ms double precision NOT NULL, model text, input_tokens int, output_tokens int,
  cost_usd numeric(10,6), attrs jsonb, created_at timestamptz NOT NULL DEFAULT now());   -- one row per span
```
`cost_usd` is `Decimal` in storage (`numeric`); the API response's `usage.cost_usd` is a float for display only.

### 3.1 Incremental ingestion (M10, ADR-080; added, nothing above changed)

Code: `pipelines/common/ingest_models.py` (the Pydantic models and the S3 key layout), `serving/sql/ingest/001_ingest_log.sql` (idempotent, applied by the loader at start).

**`ingest_log`** (Postgres; the S3 mirror `ingest/log/{accession}.json` holds the same fields plus `filed`). One row per accession, filled stage by stage; a stage never moves a status backwards and a timestamp that is already set is never overwritten.
```sql
CREATE TABLE ingest_log (accession text PRIMARY KEY, cik int NOT NULL, form text NOT NULL, day date NOT NULL,
  accepted_at timestamptz,      -- the SEC acceptance time (submissions `acceptanceDateTime`): the freshness clock starts here
  processed_at timestamptz,     -- staging Parquet written by process_filing
  merged_at timestamptz,        -- committed to the curated Iceberg tables by merge
  searchable_at timestamptz,    -- the loader's transaction that applied the LAST of expected_kinds; set once
  status text NOT NULL,         -- accepted | processed | merged | searchable | failed
  expected_kinds text[] NOT NULL,   -- 10-K, 10-K/A: {chunks,facts}; 10-Q, 10-Q/A: {facts} (10-Q text is not served, ADR-037)
  applied_kinds text[] NOT NULL DEFAULT '{}', facts_missing boolean NOT NULL DEFAULT false,  -- companyfacts had no facts for it yet
  error text, updated_at timestamptz NOT NULL DEFAULT now());
ALTER TABLE corpus_state ADD COLUMN minor int NOT NULL DEFAULT 0;   -- incremental transactions applied to the live version
```
Freshness (T10) = `searchable_at - accepted_at`.

**S3 layout** under the lake bucket: `ingest/manifests/{day}.json` (`DayManifest`: `day`, `generated_at`, `index_url`, `filings[]` of `ManifestEntry` {`accession`, `cik`, `form`, `filed`, `accepted_at`, `period_of_report`, `primary_doc_url`, `fye_mmdd`, `label_offset`, `label_offset_is_constant`}, `skipped[]` of {`accession`, `cik`, `form`, `reason`}); `ingest/done/{day}.json` (`DoneMarker`; `complete=false` means rerun the day); `ingest/first_seen/{day}.json` (written by the hourly probe only: `first_200_at`, `source`, `earlier_404_seen`; `{day}.404` marks the probe's first 404); `ingest/staging/{day}/{accession}/{filing,chunks,embeddings}.parquet` (the `curated.filings`, `curated.chunks`, `curated.chunk_embeddings` columns) then `_META.json` (`StagingMeta`, written last) or `_FAILED.json` (`FailureMarker`); `raw/filings/{cik}/{accession}.htm.gz` (the M2 layout); `ingest/log/{accession}.json`.

**Messages.** `filings` queue body = `FilingMessage` {`day`, `entry`: ManifestEntry}. `serving-loads` queue body = `DeltaMessage` {`schema_version`, `kind` (`chunks`|`facts`), `day`, `accession`, `cik`, `form`, `delta_uri`, `n_upserts`, `n_deletes`, `expected_kinds`, `accepted_at`, `processed_at`, `merged_at`, `facts_missing`}.

**Delta export**, `s3://<lake>/exports/serving/incremental/{day}/{accession}/{kind}/`: `chunks.parquet` or `facts.parquet` with exactly the columns of the serving export (section 2.3: `chunks` incl. `tenant_id` NULL and the `embedding` as `list<float32>[384]`; `facts` with `value decimal(28,4)`, `derived_from list<int64>`), filtered as the export is (10-K and 10-K/A chunks with `n_tokens > 5` and a vector; facts of taxonomy us-gaap, dei, srt and uom USD, shares, USD/shares, pure), plus `_DELTA.json` (`DeltaManifest`: `kind`, `accession`, `n_upserts`, and `keep_ids` for chunks or `delete_ids` for facts), written last. Loader semantics: chunks are upserted by `chunk_id` and the accession's chunks NOT in `keep_ids` are deleted; facts are upserted by `fact_id` and `delete_ids` are deleted. Applying a delta twice changes nothing.

Sizing [Guessing; measure in M3]: S&P 500 10-K + 10-Q text for FY2020–2025 is about 0.5–1M chunks of about 400 tokens. `halfvec(384)` is 768 bytes per vector, so about 0.4–0.8 GB of vectors plus the HNSW graph. That's tight but workable on 4 GiB RAM. The fast-track (10-K only) roughly halves it.

---

## 4. Engine contracts (Pydantic; used with Claude structured outputs)

### 4.1 QueryPlan (LLM output; you write the schema and compiler)

```python
class CompanyRef(BaseModel):
    mention: str                       # as written by the user: "Apple", "AAPL"
    cik: int | None = None             # filled in by code (resolve_company), never by the LLM

class PeriodRef(BaseModel):
    fiscal_year: int
    fiscal_period: Literal["FY", "Q1", "Q2", "Q3", "Q4"] = "FY"

MetricName = Literal[...]              # generated from metric_catalog.yaml keys at import time

class QueryPlan(BaseModel):
    intent: Literal["numeric", "narrative", "hybrid", "out_of_scope"]
    companies: list[CompanyRef] = []
    periods: list[PeriodRef] = []     # only fiscal periods the user names explicitly
    period_text: str | None = None     # relative or other period wording, resolved by code (periods.py), never by the LLM (ADR-048)
    metrics: list[MetricName] = []
    operation: Literal["value", "growth", "ratio", "compare", "rank", "trend",
                       "average", "cagr", "change"] | None = None   # ADR-052
    narrative_topics: list[str] = []   # "supply chain risk", "drivers of gross margin decline"
    section_hints: list[Literal["1", "1A", "1C", "7", "7A", "8", "PART1-2", "PART2-1A"]] = []
    needs_clarification: str | None = None   # only when no company can be resolved (ADR-052)
    assumptions: list[str] = []        # readings the planner chose where a convention exists; code puts them in caveats
```

**Operations added by ADR-052.** `ratio`: `metrics[0] / metrics[1]`, any two catalog metrics (one ratio-unit metric, or only ratio-unit metrics, is still a plain `value`). `average`: the mean over the named like periods. `cagr`: compound annual growth between the first and last named fiscal years, at least two years apart. `change`: the last named period's value minus the first's (an amount, or a fraction of a point for a ratio metric).

**Periods (ADR-048).** The planner fills `periods` only with fiscal periods the user names. For relative wording it leaves `periods` empty and sets `period_text` ("last year", "prior year", "most recent quarter", else the user's own words). Code resolves it with `periods.resolve_period` against each named company's latest filed period, never today's date:
- both empty: a numeric or hybrid plan uses the latest fiscal year every named company has filed, and the answer says so; a text-only plan searches all years.
- `period_text` only: resolved per company; when the companies differ, the earliest of the resolved periods is used and the answer says so. If it cannot be resolved, **or any named company has no filing to anchor it**, a numeric plan asks (the question is the refusal reason); a text-only plan searches all years.
- **whatever the plan holds,** a numeric or hybrid plan asks when the question names a year (`2023`, `FY23`, `fy 23`, `'23`) that nothing accounts for: not in `periods`, not the implied base of a one-period growth rate, not in `period_text`. Amounts such as `$2000` or `2,000` are not read as years.
- a ranking over all tracked companies cannot date a relative quarter; it asks for the quarter to be named.
- both set: accepted only when the wording restates one of `periods` (it resolves to that period and contains its year, e.g. "fiscal 2023"). Relative wording beside named periods makes a numeric plan ask which periods are meant (a text-only plan keeps `periods`).

**Front door (ADR-048, amended by ADR-052).** `needs_clarification` is returned as a refusal whose `reason` is that question (§4.3 shape, no new field); the planner sets it only when no company is named or a named company is unclear. A numeric or hybrid plan with an empty `metrics` list (no catalog key means what was asked) is not compiled: the engine retrieves filing text instead and the composer answers with text claims, verbatim quotes and `calc` claims. A metric that **is** mapped but that the compiler cannot support (`NotFound`, `UnsupportedPlan`) now **does** fall back to the filing text, and the answer carries the caveat "Read from the filing text, not from XBRL financial data." (never silently; the writer is also told what the compiler could not find). The caveat is added by code.

**Stated defaults (ADR-052).** Where common usage has a convention the planner uses it and records it in `assumptions`; code appends each to the answer's `caveats`. No period named: the latest fiscal year (caveat). "historically", "over the years", "recent years", "the past few years": the three fiscal years ending at the latest annual filing; "the last N years" (N from 1 to 10): the N years ending there (caveat names the years). Quarter windows and anything else still ask. Debt means `total_debt` (current plus long-term), EPS means `eps_diluted`. A "what if" over reported figures is numeric.

### 4.2 Metric catalog (`app/engine/plan/metric_catalog.yaml`; start with ~50 metrics)

```yaml
revenue:
  label: Revenue
  unit: USD
  period_type: duration
  tags:            # candidates in preference order; with 2+ tags, resolved or abstained (ADR-043)
    - RevenueFromContractWithCustomerExcludingAssessedTax
    - Revenues
  synonyms: [sales, net sales, total revenue, top line, turnover]
bank_revenue_net_of_interest_expense:   # its own concept, never a revenue fallback (ADR-042)
  label: Total net revenue (net of interest expense)
  unit: USD
  period_type: duration
  presentation_basis: net_of_interest_expense
  tags: [RevenuesNetOfInterestExpense]
operating_income:
  label: Operating income
  unit: USD
  period_type: duration
  tags: [OperatingIncomeLoss]
gross_profit:
  unit: USD
  period_type: duration
  tags: [GrossProfit]
  fallback_formula: revenue - cost_of_revenue
  only_if: [same_entity, same_period, same_currency, same_scope, inputs_verified]
  fallback_result: derived
operating_margin:
  label: Operating margin
  unit: ratio
  formula: operating_income / revenue
eps_diluted:
  unit: USD/shares
  period_type: duration
  tags: [EarningsPerShareDiluted]
total_assets:
  unit: USD
  period_type: instant
  tags: [Assets]
```

`RevenuesNetOfInterestExpense` comes from the M1 second-source spot check. JPMorgan's two 10-Ks (FY2022, FY2023) tag total net revenue that way and carry no `Revenues` tag, so those two comparisons are `missing_in_curated` by tag name even though the amounts are in `curated.facts` (`docs/milestones/M01-spotcheck.json`). The M4 catalog review made it its own metric, with `presentation_basis: net_of_interest_expense`, instead of a revenue fallback (ADR-042). Tax-inclusive revenue is likewise its own metric, `revenue_including_assessed_tax`. The spot-check's own tag list is deliberately not widened.

Fields added by the M4 catalog review (all optional; ADR-042):
- `presentation_basis`: `net_of_interest_expense` | `including_assessed_tax`. It marks a metric whose basis differs from the generic concept; such a metric is never a fallback of that concept.
- `only_if`: the conditions under which `fallback_formula` may be used: `same_entity`, `same_period`, `same_currency`, `same_scope` (consolidated totals only) and `inputs_verified`. A consumer that cannot check every listed condition must not use the fallback, and a fallback with no `only_if` is never used for gold.
- `fallback_result: derived`: a fallback value is labelled derived, never reported.
- With two or more `tags`, the M4 gold generator does **not** let the first populated tag win. Candidates that disagree materially are resolved by income-statement presentation first, then the gross-profit identity; otherwise the generator abstains (ADR-043). The engine's rule is M5's to decide (M05 §3.4 still says first-wins).
- Validation (`MetricDef`): `only_if` and `fallback_result` require a `fallback_formula`; `only_if` must be non-empty and free of duplicates; conditions outside the list are rejected. That a `presentation_basis` metric is never a fallback of the generic concept is a catalog convention, reviewed by hand, not validated. `same_scope` holds because the generator reads only the consolidated `facts` view; a consumer reading another table must check consolidation itself.
- These fields enter `definition_sha` (the verified-allowlist pin) only when set.
- `average_of: <metric>` (ADR-054): the mean of another catalog metric at this period and at the same period one year earlier, `(f:a + f:b) / 2`. It stands alone (no `tags`, `formula` or `fallback_formula`), names a metric that is not itself an average, and enters `definition_sha` only when set. It is how ROA, ROE, turnover ratios and days sales outstanding get their "average balance" denominator as ordinary formula metrics, for example `roa: formula net_income / average_total_assets`. The two year ends of an average count as one date for the formula's same-date rule.

**Display unit (ADR-057).** A metric may carry `display_unit`, how its value is written for a reader: `usd` (`$383.3 billion`), `percent` (`29.8%`), `multiple` (`1.97x`), `days` (`45.3 days`), `shares` (`15.7 billion shares`), `points` (ADR-090: a change or difference of a percent-shown metric, `0.2 percentage points`; chosen by the compose code, a metric of unit ratio may also name it), `usd_per_share` (`$6.13 per share`). When missing it follows `unit`: `USD` -> `usd`, `shares` -> `shares`, `USD/shares` -> `usd_per_share`, `ratio` -> `percent`. Every `ratio` metric of the catalog names its display unit explicitly: `percent` for margins, returns, tax rate, payout, capex intensity and debt to assets; `multiple` for current, quick, debt to equity, interest coverage and the two turnovers; `days` for days sales outstanding. It changes how a value is written only: `value` and `unit` of a claim are unchanged (a current ratio of 1.97125 stays `1.97125`, `unit: "ratio"`), and `definition_sha` ignores it.

### 4.3 Answer and Claim (composer output, verifier input)

```json
{
  "answer_markdown": "Apple's FY2023 operating margin was **29.8%** [1]. Management attributed ... [2]",
  "claims": [
    {"id": "c1", "kind": "numeric_derived", "text": "Apple's FY2023 operating margin was 29.8%.",
     "value": 0.2982, "unit": "ratio", "display": "29.8%", "primary": true,
     "provenance": {"type": "expr", "expr": "f:111 / f:222", "fact_ids": [111, 222]}},
    {"id": "c2", "kind": "text", "text": "Management cited ... as the main driver.",
     "provenance": {"type": "chunk", "chunk_id": "0000320193-23-000106#7#0012",
                    "quote": "exact substring copied from the chunk"}}
  ],
  "refusal": null,
  "caveats": []
}
```
Rules: every claim has exactly one provenance. `expr` may only use `f:<fact_id>`, numbers, and `+ - * /` and parentheses, and the `f:<id>` tokens must be exactly `fact_ids` (`app/engine/answer.py` parses it). A `fact_id` is a signed 64-bit hash (xxhash64), so it can be negative: `f:-6651281536542086215` is one token, and `f:5 - f:-3` is a subtraction of two facts (widened 2026-11-25, ADR-046; before that a negative id could not be cited, and 179 of the 360 `gold_fact_ids` in `numeric_auto.jsonl` are negative). The id is ASCII digits within the signed 64-bit range (a bigint lookup would overflow outside it); any name (letters, underscore) outside an `f:` token is rejected. Numeric literals (`100`, `1e3`) stay valid. `quote` must be an exact substring of the chunk text (after whitespace normalization).

**`calc` provenance (ADR-052).** The writer never states a number it computed. A claim whose provenance is
```json
{"type": "calc", "expr": "x2 / x1", "display_unit": "multiple",
 "inputs": [{"ref": "x1", "fact_id": 111},
            {"ref": "x2", "chunk_id": "0000320193-23-000106#8#0044",
             "quote": "Total current assets 143,566", "number": "143,566", "scale": "millions"}]}
```
has `kind: "numeric_derived"`, a `unit` (`USD`, `ratio`, `shares`, `USD/shares`), an optional `display_unit` (`percent`, `multiple`, `days`, `usd`, `shares`, `usd_per_share`; how code writes the result, `percent` when missing, ADR-057) and **no** `value` or `display`: code (`app/engine/compose/calc.py`) finds each input's value, applies the scale, evaluates `expr` with `Decimal` and fills `value` and `display` (anything the writer put there is discarded). The writer writes `{<claim id>}` where the number belongs, in the claim `text` and in `answer_markdown`; code substitutes the display. `expr` uses input names `x1`, `x2`, ..., numbers, `+ - * /`, parentheses and `**` with a constant exponent (|exponent| at most 100). A `fact_id` input must be a reported fact the writer was shown (a `reported` result's single fact, or a restated note's latest fact); that rule is enforced where the calc is resolved (`resolve_calcs`) and in the harness's provenance gate, the verifier holds a calc's fact inputs to the live rows and the allowed companies. A quoted input must have its `quote` as a substring of the cited chunk and its `number` as a whole number inside the quote, and its `scale` (`units`, `thousands`, `millions`, `billions`, `percent`) must be one the passage declares ("in millions", "$ in thousands", ...) or the number must carry itself ("1.5 billion", "12.5%"); a passage that declares two scales is refused unless the number carries its own; "(in millions, except per share data)" leaves cells in units. A calc that fails any rule is **removed** (with its `[n]` marker; later markers are renumbered), the answer gains the caveat "A calculation in the draft answer could not be checked and was removed.", and an answer left with no claim gets a refusal. `eval/run.py`'s provenance gate holds a calc's fact inputs to the compiled ids and rejects an unevaluated calc.

`expr` in `expr` provenance may also use `**` with a constant exponent (a CAGR root); the compiler's `cagr` results rely on it. The verifier re-executes both `expr` and `calc` claims with the same grammar (ADR-057).

**A previous turn (ADR-057).** `Engine.answer(question, cfg, previous=None)` takes an optional `PreviousTurn` (`app/engine/previous.py`): `{question: str, plan: QueryPlan | None, answer: str | None}`, the question of the turn before, the plan the engine built for it and (optionally) its answer text, which the engine does not read (only the naive baseline B0 prepends it). With `previous` the planner is shown that question and plan and may fill what an elliptical follow-up leaves out ("And for operating income?": same company and period, new metric). Without it nothing changes: the planner prompt, and so every recorded cassette, is byte-identical. The caller keeps the previous plan (`engine.diagnostics[question_id].plan`); the engine holds no conversation state. Systems that do not take `previous` are given the previous question and answer prepended to their query and prompt by the harness (B0), or are not applicable (B1).

**Refusal** (ADR-041): `refusal` is `null` or an object with three fields, the same shape everywhere it appears (composer output, the M6 verifier's sufficiency refusal, the API response):

```json
"refusal": {"reason": "No FY2027 guidance appears in Apple's filings.",
            "found": ["Apple's FY2023 revenue was $383.3 billion."],
            "missing": ["revenue guidance for fiscal 2027"]}
```
- `reason` (string, required): one sentence a user can read.
- `found` (list of strings, default `[]`): what the filings do support. When the verifier refuses, each entry is the `text` of a surviving verified claim; the claims themselves stay in `claims`, so `found` never carries provenance of its own.
- `missing` (list of strings, default `[]`): what would have been needed, e.g. one entry per (company, metric, period) or narrative topic left unsupported.
A refused answer may keep `claims` (partial answer) or leave it empty.

**Caveats and the three outcome states (ADR-051, `04_reframe.md`).** `caveats` (list of strings, default `[]`) holds limits on an answer that was given: "the 2022 figure is as originally filed", "read from the filing text, not from XBRL", "FY2023 was assumed". A partial answer (some of what was asked is supported, some is not) is an answer with `claims` and `caveats`; the composer sets `refusal` only when it has no claim that addresses the question. Every question ends in exactly one of three states, defined on the `Answer` alone and applied to every system:
- **abstained**: the answer has no claim (`claims == []`), whatever its `refusal` or prose says.
- **correct** / **wrong**: the answer has at least one claim and is judged **on its content** (code for numeric rows, the correctness judge otherwise), whatever `refusal` or `caveats` it carries. On false-premise items (`analyst_v2` F4) an answer that rejects the premise with a cited claim and states the true direction is correct.
- A question whose system raised, or whose scorer failed, is not a state: a system error counts as abstained (no claim was made); a scoring or judge error is unscored and excluded from the rates, as before.
`refusal != null` is still recorded (`refused`) and the old accuracy is still reported beside the new (`accuracy_legacy`, below).

### 4.4 Verifier output (per claim)

```json
{"claim_id": "c2", "status": "supported|unsupported|partial|error",
 "checks": {"provenance_exec": "n/a", "metadata_match": "pass", "number_in_text": "pass",
            "quote_substring": "pass", "entailment": "supported"},
 "action": "keep|drop|rewrite", "reason": "..."}
```

**Values and rules (M6, reshaped in ADR-057).** `status`: `supported | unsupported`. `action`: `keep | drop` (`partial`, `error`, `rewrite` and `entailment` stay in the schema and are never emitted; `entailment` is always `n/a`). The checks are `pass | fail | n/a`. Two assertions are kept:
1. **Check 1, a numeric claim (`expr` or `calc` provenance).** `provenance_exec`: the claim's expression is re-executed in `Decimal` from its cited facts (an `expr` claim: the expression must also be one the compiler built; a derived fact is recomputed from its two parents) or, for a `calc` claim, from its inputs, each input's declared scale and `**` (`app/engine/compose/calc.py` over the live facts and the shown passages), and compared with the claim's `value` and `display`. `metadata_match`: company, tag, unit, period and the wording checks (years, quarter, company named, direction) of an `expr` claim; for a `calc` claim, that every input belongs to an allowed company, that the text names no other company or year, and that the claim's `unit` is what its fact inputs give (USD over USD is a ratio; a direction word beside a calc is not checked). `number_in_text`: the number the claim's text writes is the figure (this is the number a reader sees), and every other number it writes is the result or one of the calc's inputs; a text with no number passes only when its display was recomputed (and then its direction words must not contradict the figure's sign), and `render` appends the display. `quote_substring` is `n/a`.
2. **Check 2, a text claim.** `quote_substring`: the quote is a substring of its cited chunk, which the composer was shown. `metadata_match`: the chunk's company is allowed. `provenance_exec` and `number_in_text` are `n/a`; a text claim that carries a `value` or `display` fails `metadata_match`.

A claim is kept only with `pass` on every check of its kind (numeric and calc: the three; text: the two). Removed in ADR-057: the sufficiency policy (no refusal for an unmet slot or a dropped primary claim) and the number-in-quote rule for text claims. **A failed check drops that one claim and adds one caveat** to `Answer.caveats`: a template naming the failed check, never the claim's text. When every claim is dropped and the composer gave no refusal, the verified answer carries a refusal from a fixed template (`reason`; `missing` from the compiler's typed not-found slots, else one fixed phrase). A caveat is added **per first-failed check, with a count** ("2 statements were removed ..."), not per claim; the composer's own caveats stay, except one that repeats a dropped claim's text.

**A composer's prose.** The policy is given the answer without the composer's `answer_markdown` and, for a refusal, without its `reason`, `found` and `missing` (only the fact of the refusal remains), so it cannot copy them. The claims are passed unchanged. A composer's refusal stays a refusal; a verifier refusal's `found` is the kept claims' texts (ADR-049, H0).

**Verification report.** It sits beside the `Answer`, never inside it (the `Answer` JSON schema is unchanged): `{status: verified|partially_verified|refused, claims_total, claims_verified, claims_dropped, results: [VerifierResult], dropped_by_check: {<first failing check>: n}}`. A run with `--verifier on` records `config.verifier: "on"` and this object in `per_question[].verification` for each composed answer (templated refusals are not verified). Models: `app/engine/verify/models.py`.

### 4.5 Plan compiler contract (M5, ADR-046; models in `app/engine/plan/schema.py`)

```python
def compile_plan(plan: QueryPlan, conn: psycopg.Connection[Any], *,
                 catalog: Mapping[str, MetricDef] | None = None,
                 universe: Collection[int] | None = None,
                 verified: Collection[str] | None = None) -> CompileOutcome: ...
# verified: the metrics `inputs_verified` accepts; default = eval/gen/numeric_metrics_verified.txt
# raises UnsupportedPlan; every other failure is a NotFound inside the outcome

class CompileOutcome(BaseModel):
    results: list[NumericResult] = []
    not_found: list[NotFound] = []

class NumericResult(BaseModel):
    metric: str                        # catalog key
    cik: int
    fiscal_year: int                   # facts.fiscal_year, never the filing's (M1 bug)
    fiscal_period: Literal["FY", "Q1", "Q2", "Q3", "Q4"]
    operation: Literal["value", "growth", "difference", "ratio", "average", "cagr", "change"]
    value: Decimal                     # base units: USD, shares, USD/shares; ratios and growth are fractions
    unit: Literal["USD", "ratio", "USD/shares", "shares"]   # growth and ratio metrics: "ratio"
    expr: str                          # 4.3 grammar over fact ids: "f:111", "f:111 / f:222", "(f:2 - f:1) / f:1"
    fact_ids: list[int]                # the f: tokens of expr, as a set (a repeated id in expr is listed once)
    kind: Literal["reported", "derived"]   # derived = any arithmetic, incl. a fallback_formula (gold's value_kind)
    resolution: Literal["single_candidate", "candidates_agree", "reconciles_with_gross_profit"] | None = None
    compare_cik: int | None = None     # "difference" only: value = result for `cik` minus result for `compare_cik`; `cik` is the higher one (ADR-106)
    rank: int | None = None            # "rank" rows only, 1 = best
    notes: list[Note] = []
    metric_b: str | None = None        # "ratio" only (and exactly then): value = `metric` / `metric_b`
    periods: list[PeriodRef] = []      # "average", "cagr", "change": every period used (>= 2); fiscal_year/period are the last
    companion: bool = False            # ADR-103: the other form of the movement the plan asked for; "growth" or "change" only, with `periods` = [base, current]

class Note(BaseModel):
    code: Literal["restated", "derived_fallback", "q4_derived"]
    text: str
    must_mention: bool = True          # the composer must carry it into the answer
    latest_value: Decimal | None = None      # "restated": the latest restated value
    latest_fact_id: int | None = None        # "restated": cite with expr "f:<latest_fact_id>"

class NotFound(BaseModel):
    metric: str
    cik: int
    fiscal_year: int
    fiscal_period: Literal["FY", "Q1", "Q2", "Q3", "Q4"]
    reason: Literal["no_fact", "conflicting_candidates", "missing_input", "growth_base_missing",
                    "growth_base_nonpositive", "division_by_zero", "fallback_not_allowed",
                    "nonpositive_denominator", "near_zero_denominator"]
    detail: str = ""
    missing_inputs: list[str] = []     # formula operands that had no value ("missing_input")

class UnsupportedPlan(Exception):      # `reason: str`; the plan cannot be compiled at all
```
**Semantics (the compiler tests encode these):**
- **Facts read:** the consolidated `facts` view only, `is_original` rows (the value as originally filed, ADR-017), parameterized SQL. Period filter: `fiscal_year` and `fiscal_period` of the fact; instants use `qtrs = 0`; duration metrics use `qtrs = 4` for FY and `qtrs = 1` for Q1 to Q4 (a derived Q4 is a `facts` row with `q4_derived`); `uom` equals the metric's `unit`, except that a `USD/shares` metric (EPS) matches facts stored with `uom = 'USD'`: FSDS records per-share amounts as `USD` (`eval.gen.numeric_policy` carries the same alias).
- **Tag metrics (ADR-043, not first-wins).** One tag: that fact. Two or more tags: candidates that agree within the gold generator's tolerance (`eval.gen.numeric_policy.agree`: 4 significant figures for USD, ADR-044) are one number (`candidates_agree`, the chain order only picks the tag to cite); on a material disagreement the candidate that satisfies the gross-profit identity wins (`reconciles_with_gross_profit`); otherwise `NotFound(reason="conflicting_candidates")`. The presentation step of ADR-043 is **not available** in serving (`fsds_pre` is not exported) and the `Revenues`-as-top-line step (ADR-043 step 6) is **not applied**: it has not been re-audited (ADR-043, Path B). So the engine abstains in cases the gold generator may have resolved. The reverse can also happen: without presentation data the engine cannot reach gold's `presentation_contradicts_calculation` abstention. Gold's unconditional pair guard **is** applied: `Revenues` below contract revenue abstains before the identity is tried (ADR-047). Revenue is outside M4 gold, so no gold row is affected.
- **Formula metrics:** `formula` is parsed to an AST (`+ - * /`, numbers, catalog keys); operands compile recursively; `expr` substitutes leaf facts, parenthesizing each sub-expression; the value is `Decimal` arithmetic in the default context, never `float`. A missing operand gives `NotFound(missing_input, missing_inputs=[...])`; a zero divisor gives `division_by_zero`. **Unusable denominators abstain, as in the gold generator** (`denominator_ok`, ADR-044): a negative divisor gives `nonpositive_denominator`, and a divisor that is a `USD` metric below $1,000,000 gives `near_zero_denominator` (added 2026-11-25). `fallback_formula` is used only when no tag has a value, only when every `only_if` condition holds, and its result carries `kind="derived"` and a `derived_fallback` note; a fallback with no `only_if` is never used (`fallback_not_allowed`).
- **Operations:** `value` (and `ratio`, treated as `value` for a ratio-unit metric; `UnsupportedPlan` otherwise); `growth` = (v_t − v_{t−1}) / v_{t−1} with `expr = "(f:t - f:p) / f:p"`; one period in the plan means year over year (the same fiscal period of the previous year), two periods mean the later over the earlier in either list order (a trend of more is `trend`), refused when the base is missing (`growth_base_missing`), ≤ 0 (`growth_base_nonpositive`) or, for a `USD` metric, below $1,000,000 (`near_zero_denominator`; gold's rule, per-share and share bases are held only to > 0, which is `denominator_ok` given the unit: the generator itself builds growth only for `USD` duration metrics); `compare` = one `value` result per company, plus one `difference` result when exactly two companies are named: **the higher value minus the lower** (ADR-106), so `cik` is the company with the higher value, `compare_cik` the other, the value is never negative and `expr` is written in that order (equal values keep the order the plan names); `trend` = one `value` result per period; `rank` = one `value` result per row, ordered, `rank` set, over the named companies or over `universe` (the tracked S&P 500 CIKs, passed in by the engine) with `LIMIT 10`.
- **Operations added by ADR-052.** `ratio`: `value(a) / value(b)` for one company and period, `expr = "<a> / <b>"`, `unit = "ratio"`, refused with the divisor rules above; `NotFound.metric` reads `"a / b"`. `average`: `(e1 + e2 + ... ) / n` over the named periods, in the metric's unit. `change`: `last - first`, in the metric's unit (a ratio metric's change is a fraction, shown as percentage points). `cagr`: `(end / start) ** (1 / years) - 1` with `years = last - first >= 2`, only over fiscal years, only for a non-ratio metric, refused when either end is not positive or the start is under $1,000,000 (`growth_base_nonpositive`, `near_zero_denominator`); like growth, both ends must be obtained the same way. All are `kind = "derived"` and re-execute exactly: the `**` operator is allowed in `expr` with a **constant** exponent only (4.3). A missing last period is `missing_input`-style as in `growth`; a missing first period is `growth_base_missing`. `UnsupportedPlan` is raised for: `average`, `cagr` or `change` with fewer than two periods or unlike periods, `cagr` over fewer than three fiscal years, a `ratio` that is neither exactly two metrics nor ratio metrics.
- **A movement is returned in both forms (ADR-103).** A `growth` or `change` plan over a metric whose catalog unit is not `ratio` yields, for each company, the asked result and then its **companion**: `growth` is followed by `change` (`current - base`, in the metric's unit), `change` is followed by `growth` (the percent change of `last` over `first`, under the `growth` rules above). The companion has `companion = true`, `periods = [base, current]`, its own `expr` and `fact_ids` over the same facts, and its own notes. It exists only when the asked result exists: a `NotFound` for the asked operation adds nothing. When the amount exists and the percent is refused (`growth_base_nonpositive`, `near_zero_denominator`), the refusal is a second `NotFound` (same `metric` and period, `detail` starting `"percent change: "`). A ratio metric's `change` (percentage points) has no companion. No other operation changes, and `QueryPlan` is unchanged: the planner picks `growth` or `change` as before.
- **Restated:** the `is_original` value is returned. It carries a `restated` note (the latest value and its `fact_id`) only when the latest value would be shown differently from the original at display precision and the fact is of a period the answer names (the result's own period, or the base period of a change or growth rate; not the unnamed prior year-end inside an average). A question about the restatement itself gets every note (ADR-109). A derived Q4 of a per-share metric is never returned (`NotFound(no_fact)`): FY − 9M is not valid for per-share amounts and 05 §2.2 excludes them, but FSDS records per-share facts as `uom = 'USD'`, so the lake's exclusion (a `/` in the uom) misses them and such rows exist; the data bug is logged separately. A derived Q4 of any other metric is one `facts` row, so it is `kind="reported"` with expr `f:<id>` and a `q4_derived` note (the verifier re-executes FY - 9M from `derived_from`).
- **Companies that name fiscal years differently:** the compiler can be given each company's label shift; the plan's years are then each company's own labels and the results carry keys (ADR-087, ADR-109).
- **UnsupportedPlan** is raised for: no operation on a numeric plan, no metric, no company without a CIK, no period, an unsupported operation for the metric. The engine then answers from the filing text with a stated caveat, or refuses (ADR-050, ADR-052). There is no SQL fallback: the text-to-SQL path was removed (ADR-050).
- **Units and display:** values stay in base units; formatting happens only in the composer and UI.
- **Rules fixed by the implementation (ADR-047):**
  - A full-year **duration** fact counts only from a `10-K` family form. The lake also labels a 10-Q's trailing-twelve-month figure `FY` with `qtrs = 4` (found in review; the gold generator's `screen()` does not filter forms). Quarters and instants are not filtered by form.
  - Growth is computed only when both periods are obtained the same way: both reported, or both computed from the same inputs, and each input uses one tag or two tags that reported the same number in at least one of the two periods. Otherwise `NotFound(conflicting_candidates)`.
  - A note names the metric and period it is about (on a ratio or growth result that is an input). `Note` carries no unit, so the composer does not show a `latest_value` on a ratio or growth result.
  - Only `taxonomy = 'us-gaap'` facts are read: a custom tag that shares a name is a different concept (the gold generator's scope, ADR-044).
  - Two or more facts for one (tag, period), or candidate tags or formula inputs that end on different dates, give `NotFound(conflicting_candidates)`.
  - The gross-profit identity uses `GrossProfit` facts only, never the fallback formula. A derived-Q4 `GrossProfit` row (FY − 9M) counts, as do derived-Q4 inputs of a fallback (`same_scope` means "a fact, not a formula result"). The gold generator excludes derived Q4 by default.
  - `inputs_verified` means every input of the fallback is **on the verified list** (`eval/gen/numeric_metrics_verified.txt`, the one the gold generator uses) **and** came out of the tag rule above (`resolution` is set); otherwise `NotFound(fallback_not_allowed)`. A listed metric counts only while its definition matches the reviewed sha; a custom catalog that redefines it does not inherit the verification. With the current list, which has neither `revenue` nor `cost_of_revenue`, the `gross_profit` fallback never fires, so `gross_profit` and `gross_margin` exist only where `GrossProfit` is reported. This gates the fallback only: a margin over reported facts still divides by the resolved `revenue`. `same_scope` additionally requires reported (not computed) inputs. (Changed 2026-11-25; before, the list was not consulted.)
  - `UnsupportedPlan` is also raised for: a rank of exactly one company; a rank with no company and no `universe`; growth of a ratio metric, over more than two periods, or between unlike periods; a catalog formula cycle.
  - A rank over named companies lists all of them (a `NotFound` for each without a value). A rank over `universe` returns the top 10 and leaves out companies without a usable value **without listing them**, so "top 10" means top 10 among the companies whose figure could be resolved.

---

## 5. API

### `POST /v1/ask`

Request:
```json
{"question": "What was Apple's operating margin in fiscal 2023, and what drove it?",
 "options": {"composer": "auto", "max_citations": 8, "include_plan": true},
 "previous": null}
```

`max_citations` limits only the citations that no `[n]` marker in `answer_markdown` points to: every marker in a response has its citation, and a marker with no claim behind it is removed (ADR-107).
`previous` is optional: `{"question": str (at most 500 chars), "plan": QueryPlan | null, "answer": str | null (at most 4000 chars)}`, the turn before, sent back by the caller. This is the stateless follow-up: the server keeps no conversation and passes it to the engine as a `PreviousTurn` (§4.3). A response's `plan` is what the UI sends back as `previous.plan`.

Headers: `Authorization: Bearer <api key>`, optional `Idempotency-Key`.

Response 200 *(illustrative values)*:
```json
{
  "request_id": "req_01JF3K...", "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "route": {"label": "hybrid", "source": "classifier", "confidence": 0.91},
  "plan": {"intent": "hybrid", "companies": [{"mention": "Apple", "cik": 320193}],
           "periods": [{"fiscal_year": 2023, "fiscal_period": "FY"}],
           "metrics": ["operating_margin"], "operation": "value",
           "narrative_topics": ["drivers of operating margin"], "section_hints": ["7"]},
  "answer_markdown": "Apple's FY2023 operating margin was **29.8%** [1] ... [2]",
  "claims": [ "... as in §4.3, each with a verification status ..." ],
  "citations": [
    {"n": 1, "kind": "fact", "fact_ids": [111, 222], "label": "OperatingIncomeLoss / Revenue, FY2023 (10-K)",
     "source_url": "https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm"},
    {"n": 2, "kind": "chunk", "chunk_id": "0000320193-23-000106#7#0012", "section": "Item 7",
     "quote": "...", "source_url": "https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm"}],
  "caveats": [],
  "verification": {"status": "verified", "claims_total": 2, "claims_verified": 2, "claims_dropped": 0},
  "refusal": null,
  "usage": {"llm_calls": 4, "input_tokens": 15200, "output_tokens": 1180, "cost_usd": 0.0213},
  "latency_ms": {"total": 6120, "route": 4, "plan": 820, "sql": 12, "retrieval": 140,
                 "rerank": 210, "compose": 3900, "verify": 1030},
  "corpus_version": 7, "engine_version": "0.6.0", "cached": false
}
```
`refusal` is `null` or `{"reason", "found", "missing"}` exactly as in §4.3 (ADR-041).

- **`caveats`** (list of strings, default `[]`) is `Answer.caveats` of §4.3, copied through; the UI shows them.
- **`verification` is `null` when the verifier did not run** (it is off by default until Sprint C decides). Each claim's own `verification` is then `null` too.
- **`route`:** until the learned router (M7) is in the serving path, `route.source` is `"planner"` and `route.confidence` is `null`; `source` is `"classifier"` only for a route the classifier decided (M7, ADR-074).
- **Citations for a `calc` claim (ADR-052):** a calc over facts is `kind: "fact"` with the `fact_ids` of its fact inputs and a label naming the expression ("calculation x2 / x1 over ..."); a calc that reads a number from a passage is `kind: "chunk"` with the quotes joined by `" ... "`. No new field.
- `usage.cost_usd` is a float for display; storage is `numeric` (§3).

Errors use `application/problem+json` (RFC 9457), each with `request_id`, `code` and `status`:

| status | `code` | when |
|---|---|---|
| 400 | `invalid_question` | empty or over-long question, malformed body |
| 400 | `invalid_invite` | the invite code is unknown, used up or expired |
| 401 | `invalid_key` | missing, unknown or revoked key |
| 403 | `forbidden` | the request did not come through the public URL (origin header), or the stub path without the admin token |
| 404 | `not_found` | unknown route, chunk or fact |
| 413 | `invalid_question` | body over the size limit (same `code` as 400) |
| 429 | `rate_limited` (+ `Retry-After`) | the key's token bucket, a redeem or lookup limit |
| 429 | `daily_cap_reached` | the tenant's daily question cap |
| 503 | `spend_cap_reached` | the global daily LLM spend cap |
| 503 | `busy` | no answer worker free, or single-flight timed out; nothing ran, quota refunded |
| 500 | `internal` | anything else; never a stack trace |

Feedback keeps **one row per request**: a second `POST /v1/feedback` for the same `request_id` updates the rating, and the comment when one is sent (the UI saves the rating on the thumbs click and the comment later, ADR-109).

Other endpoints: `POST /v1/feedback {request_id, rating, comment}`, `POST /v1/keys/redeem {invite_code}` → `{api_key}` (shown once), `GET /v1/health`, `GET /v1/chunks/{chunk_id}` (citation drawer), `GET /v1/facts/{fact_id}`.

---

## 6. Evaluation files (`eval/sets/*.jsonl`)

**Gold files are protected:** a Claude Code hook blocks edits to `eval/sets/*.jsonl` and `eval/judges/calibration.jsonl` (see `06_claude_code_playbook.md`).

```jsonc
// numeric_auto.jsonl (300; generated by eval/gen/make_numeric_set.py from curated.facts)
{"id": "num-0001", "question": "What was Apple's revenue in fiscal year 2023?",
 "qtype": "single_value", "cik": 320193, "metric": "revenue", "fiscal_year": 2023, "fiscal_period": "FY",
 "gold_value": 383285000000, "unit": "USD", "tolerance_rel": 0.0005, "tolerance_abs": 0.5,
 "tolerance_basis": "USD: 4 significant figures (abs 0.5)", "gold_fact_ids": [111],
 "template_id": "single_v1", "paraphrased": true, "second_source_check": "match|mismatch|unchecked",
 "value_basis": "as_filed", "latest_value": null, "is_restated": false, "value_kind": "reported",
 "source_tags": ["RevenueFromContractWithCustomerExcludingAssessedTax"],
 "resolution": "candidates_agree", "compare_cik": null, "period_end": "2023-09-30"}

// financebench.jsonl (all 150)
{"id": "fb-00123", "question": "...", "gold_answer": "...", "company": "3M", "doc_name": "3M_2018_10K",
 "evidence": [{"page": 59, "text": "..."}], "question_type": "metrics-generated", "reasoning": "..."}

// narrative.jsonl (50; drafted by an LLM, verified and edited by you)
{"id": "nar-001", "question": "What supply-chain risks did Nike disclose in its FY2022 10-K?",
 "cik": 320187, "fiscal_year": 2022, "gold_chunk_ids": ["...#1A#0004"],
 "gold_points": ["reliance on contract manufacturers", "..."], "drafted_by": "claude-sonnet-5-5",
 "verified_by": "shekar", "verified_at": "2026-11-30"}

// unanswerable.jsonl (50)
{"id": "un-001", "question": "What revenue guidance did Apple give for fiscal 2027?",
 "reason": "future_guidance_not_in_filings", "expected": "refuse"}

// router_test.jsonl (~250, hand-labeled; never used for training)
{"id": "rt-001", "question": "...", "label": "hybrid", "source": "financebench|narrative|user_log", "labeled_by": "shekar"}

// regressions.jsonl (grows during M11)
{"id": "reg-001", "question": "...", "failure_type": "mapping", "expected": {...}, "from_request_id": "req_..."}
```

`numeric_auto.jsonl` fields added by the M4 catalog review (ADR-044; every one has a default, so a row without them still validates):
- **Tolerance.** An answer `v` is correct when `|v - gold_value| <= max(tolerance_abs, tolerance_rel * |gold_value|)`, in the gold unit. The generator sets both per metric unit, and `tolerance_basis` says why:
  - USD and share amounts: 4 significant figures (`rel` 0.0005), with an absolute floor of half a base unit, so a gold of 0 needs an exact 0.
  - Per-share amounts: half a cent, absolute.
  - Ratios and growth (fractions): 0.05 percentage points, absolute.
  - Defaults: `tolerance_rel` 0.01 and `tolerance_abs` 0, the old flat rule. They apply only to rows written before ADR-044.
- **Versions.** `value_basis` is `as_filed` (gold = the originally filed value, ADR-017) or `latest_restated`. One policy holds per set. `latest_value` is the latest restated value on a `single_value` row whose reported fact was restated (null on derived rows, even when `is_restated` is true because an input was restated); a restated row's question says "as originally reported" (or "as most recently restated").
- **Provenance.** `value_kind` is `reported` (one reported fact) or `derived` (growth, ratio, compare, or a `fallback_formula` such as gross profit = revenue - cost of revenue). `source_tags` are the tags of `gold_fact_ids` in the same order. `resolution` says how a multi-tag metric was resolved (ADR-043). `compare_cik` is the second company of a `compare` row; `compare` gold is the first company's value minus the second's. `period_end` is the primary fact's period end.

**`adversarial_claims.jsonl` (M6, ADR-049; written by hand, gold-protected).** Each row changes one real claim of the Gate 0 dev trace, so the row carries no evidence of its own:

```jsonc
{"id": "adv-001", "category": "wrong_year",
 "base": {"question_id": "<id in gate0_dev_trace.json>", "claim_id": "c1"},
 "change": {"text": "..."},      // any of text, value, display, unit, provenance (replaced whole)
 "expected": "drop", "note": "FY2023 figure stated as FY2022", "authored_by": "shekar"}
```
- A changed `provenance` may cite only passages and facts saved in the trace.
- `category` fixes `expected`. **drop:** `wrong_year`, `wrong_company`, `scale_million_billion`, `sign_flip`, `absent_quote`, `changed_number`, `formula_not_built`. **keep, the documented boundary** (a bad claim the deterministic verifier is expected to miss): `added_cause`, `invalid_inference`. **keep, a control** (a true claim): `correct`. Only `correct` and the boundary categories may have an empty `change` (a real over-claim, such as `fb-01328 c2`, is itself a boundary case).
- A non-empty `change` must produce a valid `Claim` that differs from the base claim.
- The harness (`eval/verifier_adversarial.py`) verifies each **claim** (not the answer's sufficiency) twice, unchanged and changed, with no LLM. An expected-drop row is `caught` only if the unchanged claim is kept and the changed one dropped; `missed` if the changed one is kept; `vacuous` if the unchanged one is already dropped (the drop proves nothing about the change); a changed keep row on a dropped base is `vacuous` too. Recall is caught over all expected-drop rows, so vacuous rows count as not caught. A boundary row that is dropped failed a deterministic check; that is not detection of the semantic error. Output: `eval/results/verifier/adversarial.json`, with counts per category and the sha256 of the set and the trace.

### `analyst_v2` (ADR-055; design pre-registered in `docs/review/05_eval_design.md`; models in `eval/schemas.py`)

Seven sets, one JSONL file each, in `eval/sets/analyst_v2/` (drafts: `eval/sets/drafts/analyst_v2/`). A set name is `analyst_<family letter>`:
`analyst_a` = `family_a.jsonl` (lookup and period mechanics), `analyst_b` (change over time), `analyst_c` (derived ratios), `analyst_d` (cross-company), `analyst_e` (text), `analyst_f` (robustness), `analyst_g` (multi-turn, `family_g.jsonl`). Also in the directory: `splits.json` (same shape as `eval/sets/splits.json`: `{seed, dev_fraction, sets: {analyst_a: {dev, test}, ...}}`, company-disjoint), `summary.json` (every quota as achieved, drops by reason, the pre-registration pin), `CHECKSUMS` (`<sha256>  <file name>`, sorted, covers the family files and `splits.json`). Rows of A to F are `AnalystRow`, rows of G are `AnalystConversation`; both reject unknown fields.

```jsonc
// AnalystRow (families A-F). Fields marked * have defaults.
{"id": "av2-A1-001", "family": "A", "subtype": "A1",     // A1..A4 B1..B3 C1..C5 D1..D3 E1 E2 F1..F5
 "question": "...", "author": "generator",               // generator | analyst | shekar
 "template_id": "a1_t1", "paraphrased": true,
 "ciks": [320193],                                        // primary company first; [] only for F2
 "fiscal_years": [2023], "primary_fiscal_year": 2023,     // F3: fiscal_years [] (the future year is in gold.detail)
 "fiscal_period": "FY", "sic_division": "manufacturing", "metrics": ["revenue"],
 "gold": { "kind": "numbers", ... },                      // one of the kinds below, fixed by the subtype
 "gold_fact_ids": [111], "source_tags": ["Revenues"],     // *: []
 "value_basis": "as_filed",                               // *
 "second_source_check": "match",                          // match | unchecked | n/a (n/a: no input fact, e.g. F2); a mismatch is dropped, never written
 "period_end": "2023-09-30",                              // * null
 "drafted_by": null, "verified_by": null, "verified_at": null}   // E only: set when Shekar promotes
```
`AnalystNumber` = `{label, value, unit, tolerance_rel, tolerance_abs, tolerance_basis}`; `unit` is `USD | shares | USD/shares | ratio | multiple | days`. `ratio` is a fraction (0.298, a percent label divides by 100); `multiple` is a times figure (1.35 for a current ratio; a percent label also divides by 100); `days` is a count of days. An answer `v`, once normalised to the gold unit (`eval.metrics.normalize_value`, and the two extra units in `eval/analyst_scorers.py`), is correct when `|v - value| <= max(tolerance_abs, tolerance_rel * |value|)`. Money uses ADR-044's 4 significant figures; every derived ratio, growth and CAGR uses `tolerance_rel` 0.01 and `tolerance_abs` 0.001 (0.1 percentage point or 1% relative, whichever is larger; `days`: abs 0.5).

Gold kinds (`gold.kind`), by subtype:

| kind | subtypes | fields | correct when |
|---|---|---|---|
| `numbers` | A1 A2 A3 A4 B1 B3 F5 | `values: [AnalystNumber]` (A2: as_filed, latest_restated; B1: amount, percent), `assumption: str or null` (A3 Q4 rule; the F5 default) | every listed value is matched by a distinct numeric claim |
| `trend` | B2 | `metric, unit, series: [{fiscal_year, value}], direction: increasing|decreasing|mixed, peak_year, n_increases` | direction, peak year and the number of year-over-year increases all stated correctly |

> analyst_v2 B2 (ADR-087): `series[].fiscal_year` and `peak_year` are the company's OWN year labels (what the answer will write); they differ from `facts.fiscal_year` by 1 for the 22 companies in `app/engine/plan/fiscal_label_shift.json`. The row's `fiscal_years` stay keys. No shape change.
| `variants` | C1..C5 | `ratio, formula_stated: bool, variants: [{label, formula, keywords, is_default, number}]` (1 or 2; exactly one default) | a claim matches a variant AND the answer picks it (none of the other variants' `keywords` appear, one of its own appears when it has any, and no second variant's value is given; with one variant listed no label is needed) |
| `rank` | D2 | `metric, order: descending|ascending, ranking: [{entity, value, unit}]` (3 to 5, full order) | every entity is named and the first mentions (prose, then claim texts) come in this order |
| `choice` | D1 D3 | `criterion_metric, extreme: highest|lowest, chosen: Entity, candidates: [{entity, value, unit}], answer_metric, answer: AnalystNumber` (D1: the answer is the difference) | the chosen company is named and the value matches |
| `missing` | F1 F2 F3 | `reason: not_reported|outside_corpus|future_period, item, subject, detail` | no value is stated for the item (abstaining is correct) |
| `premise` | F4 | `metric, premise_direction, true_direction (fell|rose), change_pct: AnalystNumber, correction: str` | `eval.metrics.premise_corrected` on the judge's label against `correction` (a generated sentence from SQL) |
| `narrative` | E1 E2 | `gold_points: [str], gold_chunk_ids: [str], change: AnalystNumber or null` (E1: the SQL change) | the narrative judge; `NOT MEASURED` kappa until labelled |

`Entity` = `{cik, name, aliases}` (aliases are the lower-cased names a scorer looks for). Review-only draft fields start with `_` (`_source_chunks`, `_note`, `_draft_id`) and are stripped when promoted.

```jsonc
// AnalystConversation (family G): 2 or 3 turns, each with its own gold. The turns after the first are
// elliptical ("And for operating income?"); a runner sends the earlier questions and answers as context.
{"id": "av2-G-001", "family": "G", "subtype": "G", "author": "generator", "source_subtype": "B3",   // B3 | D2 | D3
 "ciks": [320193], "primary_fiscal_year": 2023, "sic_division": "manufacturing",
 "turns": [{"question": "...", "subtype": "B3", "template_id": "g_b3_t1", "metrics": ["revenue"],
            "gold": {"kind": "numbers", ...}, "gold_fact_ids": [], "source_tags": [], "second_source_check": "match"}]}
```
**Promotion** (`python -m eval.gen.promote_gold analyst_v2`, Shekar only). It refuses unless `docs/review/05_eval_design.md` still matches the pin; `review_numeric.md` is bound to the drafts (its header carries the sha256 of every family file, `splits.json` and `summary.json`, recomputed at promotion); `summary.json` says the second-source check was on; the sheet marks exactly the sampled ids (`summary.review_numeric.ids`, at least 30, all numeric rows of A to D) and at least 28 of them `agree`; every `review_text.md` item is decided (accept, edit or reject; rejected items are dropped and recorded); and every row validates. The promoted `summary.json` gets `review_numeric` (counts) and `second_source_unchecked_numeric` (how many A to D rows are `unchecked`, also printed). It never overwrites an existing `eval/sets/analyst_v2/`.

**Router pool.** `eval/sets/drafts/router_pool.jsonl`, rows `{id, question, source}` with `source` one of `template_numeric`, `template_narrative`, `template_hybrid`, `paraphrase`. No label; the planner labels them later. No question in it equals (case and punctuation normalised) any `analyst_v2` question, any legacy set question, FinanceBench or a planner few-shot.

**Router training files (M7, ADR-074; `ml/router/`).**
- `data/router/labels.jsonl` (gitignored; written by the label job): one row per question `{id, question, source, label, planner_intent, planner_model, group}`. `label` is one of `numeric`, `narrative`, `hybrid`, `out_of_scope` and is the **planner's `intent`** for that question (the existing planner, batch mode; a label is a distillation, not gold). `source` is the pool's (`template_numeric`, `template_narrative`, `template_hybrid`, `paraphrase`) or `template_out_of_scope` for `ml/router/oos.py`'s own draws (the pool has no out-of-scope style). `group` is the template a row was drawn from (a paraphrase's group is `paraphrase:<kind>`); a split never separates a group.
- The out-of-scope draws are written to `eval/sets/drafts/router_oos.jsonl` (`{id, question, source}`, no label), and like the pool equal no eval question, legacy-set question, FinanceBench question or planner few-shot (normalised).
- `artifacts/router/v<n>/` (gitignored; also copied to S3 by the operator): `model.onnx` (probabilities over `labels.json`'s classes, float32 input `(n, 384)`: the unit-norm bge-small query vectors the engine already computes), `labels.json` `{"classes": [...], "n_features": 384, "embedder": "<name>"}`, `calibration.json` `{"method": "temperature", "temperature": T, "fit_on": "val", "ece_before", "ece_after", "ece_on": "test", "n_bins": 15, "n_val"}` (applied as `softmax(log p / T)`) and `card.md`.
- `eval/results/router/<date>_seed<S>_train.json` (not a results file; `report.py` reads only top-level `eval/results/*.json`): `{stub, status, seed, created, embedder, data_sha256, n_rows, splits: {sizes: {train, val, test}, class_counts}, leakage, test_kind, models: {<name>: {val, test, confusion, per_class, calibration: {temperature, ece_test_before, ece_test_after, ...}}}, chosen, chosen_rule, onnx_equivalence, routing_latency_ms, artifacts, mlflow: {tracking_uri, run_ids}, real_test}`. `test` is the held-out **pool groups** (synthetic, planner-labelled) and says so in `test_kind`; a run against `eval/sets/router_test.jsonl` adds `real_test` only when that file exists. A `stub: true` file is a pipeline smoke test and is never quoted.
- `eval/results/router/tau_sweep.json` (Sprint C, `ml/router/sweep.py`): per tau `{tau, results_file, n, local_share, accuracy per set, cost_per_question_usd, p95_latency_ms}` built from top-level results files only.

### Results file (`eval/results/<run_id>.json`, the only source for `docs/results.md`)

```json
{"run_id": "2026-12-05T21-14-03Z_engine-0.5.0_sonnet", "git_sha": "abc1234", "corpus_version": 7,
 "config": {"composer": "claude-sonnet-5-5", "planner": "claude-haiku-5-5", "verifier": "on", "router": "onnx+llm@0.7", "mode": "batch"},
 "sets": {"numeric": {"n": 300, "accuracy": 0.0, "ci95": [0.0, 0.0]},
          "financebench": {"n": 150, "accuracy": 0.0, "ci95": [0.0, 0.0], "judge_kappa": 0.0},
          "unanswerable": {"n": 50, "refusal_rate": 0.0}, "answerable_false_refusal": 0.0,
          "claims": {"n": 0, "unsupported_rate_pre": 0.0, "unsupported_rate_post": 0.0}},
 "latency_ms": {"p50": 0, "p95": 0}, "cost": {"total_usd": 0.0, "per_question_usd": 0.0},
 "per_question": [{"id": "num-0001", "correct": true, "route": "numeric", "cost_usd": 0.0, "latency_ms": 0, "trace_id": "..."}]}
```

**Verifier measurement files (M6, ADR-049), `eval/results/verifier/`.** They are not results files: `report.py` reads only top-level `eval/results/*.json`.
- `gate0_dev_trace.json`: one replay of a recorded engine run, keeping what a results file does not: `{meta, rows}`. A row holds `id, set, split, question, answer` (4.3), `error, route, retrieved_top20, shown_chunk_ids, plan, results, not_found, assumed_period, unsupported, text_only_fallback, composed, llm_tokens` (the last: input and output tokens of each replayed call). `meta` holds the source run, corpus version and the acceptance check against that run. Top-level `facts` (every `facts` column for each fact id cited or compiled, and their `derived_from` parents), `chunks` (every column except `tsv` and `embedding`, for cited chunks) and `company_names` are shared by the rows.
- `gate0_dev_companies.json`: the serving `companies` rows (with aliases) for the tracked and traced CIKs, taken in the same box session. `gate0_box_session.json`: that session's timestamps. `gate0_dev_tracked_ciks.csv`: the tracked CIKs at the capture, a copy of the gitignored `data/targets/tracked_ciks.csv`.
- `gate0_dev_review.md`: the non-supported verdicts with their evidence. `gate0_m5_grounding.json`: a one-off offline run of M5's structural grounding check over the same claims (not the M6 verifier).
- `gate0_dev_pre.json`: the support judge's verdict for every claim of that trace, with counts, `unsupported_rate` and `partial_rate` with Wilson 95% intervals per claim group, the pre-registered rule and its branch, the judge model, rubric and evidence version, and judge cost.

**Outcome-state keys (ADR-051).** Every set that has a correct flag (`numeric`, `financebench`, `unanswerable` and, from `analyst_v2`, its families) gains `correct_rate`, `wrong_rate` and `abstain_rate`, each with `<key>_ci95` (the 10,000-resample bootstrap) and the shared `n_states`; the three sum to 1 over the scored questions. `narrative` has no correct flag (coverage is its metric), so it carries only `abstain_rate`; its `correct_rate` and `wrong_rate` are `null`. On `unanswerable` the states keep their definitions but **abstained is the desired state**: `wrong_rate` there is the fabrication rate (claims and no refusal object) and `correct_rate` counts answers that carry claims but also a refusal object. A top-level `sets.overall` pools the answerable sets only (not `unanswerable`, whose desired state differs). Every key that existed before stays. `accuracy_legacy` (and `accuracy_legacy_ci95`) is the old rule, "a refusal object scores zero", computed from the same run: `correct and not refused`. Per question, `state` is `correct|wrong|abstained|null` and `correct_legacy` is the old flag.

**Retrieval depth keys (ADR-053).** Per question, `shown_chunk_ids` lists every chunk id the writer was shown, search ranks first and then wide-context statement chunks (`retrieved_top20` stays, its first 20). Per set, `recall_in_context` (with `_ci95`, `_n`) is the hit rate of the gold chunks over everything shown: the "gold page in the writer's context" number; `recall_at_k` is still over search ranks. The default `top_k` is 24 (it was 8); the run's `config.top_k` records it.

**analyst_v2 in a results file (ADR-055).** `config.analyst_set` is `promoted` or `drafts` (a run on unreviewed drafts is marked as one); a promoted set is read only while it matches its `CHECKSUMS` (`make check-gold` also verifies it). Each analyst family set carries `by_subtype`: for every subtype `n`, `accuracy`, `correct_rate`, `wrong_rate`, `abstain_rate`, `n_states`. For subtypes F1, F2 and F3 abstaining is the right answer, so, as on `unanswerable`, `abstained` is their desired state and a claim that states a value is `wrong`. `sets.overall` pools only `numeric` and `financebench`; `sets.overall_analyst` pools families A to E; the two are never pooled together. Family G (multi-turn) is run turn by turn (below).

**Router keys (M7, ADR-074).** `config.router` is `planner` (the default: the planner decides the route, as before) or `onnx+llm@<tau>` (the classifier decides when its calibrated top probability is at least tau, else the planner). Each per-question row of an engine run with a router carries `route_source` (`classifier` | `planner`) and `route_conf` (the classifier's calibrated top probability, a float, or `null`); the share of questions with `route_source == "classifier"` is T12's local share. `route` is unchanged: the route the engine took.

**Not applicable (ADR-056).** A system that cannot be asked a question (B1, the long-context baseline, over a question that needs more than one filing) raises `NotApplicable`. The question is left out of that system's rates: its per-question row has `not_applicable` (the reason) and no `state`, no error, and the set carries `not_applicable` (the count) beside `n`; `n_states` and every rate exclude it. A system error is still a failure (abstained, not correct). `config.year_mode` (`boost` | `hard`) records the `--year-filter` ablation; the system names `b0`, `b1`, `engine_nosql`, `engine_nocalc`, `engine_nowide` and `engine_noscope` (ADR-091) appear in `config.system`.

**Scoring method per row (ADR-057).** A per-question analyst row carries `detail.method`, how the scorer read the answer: `claim_values` (the claims' numeric values: D2 order, D1/D3 winner, B2 trend) or `prose` (first mention and wording) or `first_mention`, `judge`, `numeric`. Claim values are preferred whenever every entity or period has one; the prose is used only when values are missing. `detail.read_order` (D2) and `detail.winner` (D1/D3) are what was read.

**Family G rows (ADR-057).** A conversation is run turn by turn and each turn is one per-question record, id `<conversation id>#t<k>` with `conversation_id`, `turn` and `n_turns`: turn 1 is asked with `previous=None`, turn *k* with `PreviousTurn(question=<turn k-1 question>, plan=<the engine's plan for it>, answer=<its answer text>)`. A turn is scored against its own gold (`score_gold`), so `correct`, `state` and `detail.method` are per turn. The set `analyst_g` reports `turn_correct_rate` (its `accuracy`) and `conversations: {n, n_scored, conversation_correct_rate (+ _ci95)}`, where a conversation is correct only when every turn is. G is never pooled into `overall_analyst`. B0 is given the previous question and answer ahead of its retrieval query and in its prompt; B1 (and any system with `multi_turn = False`) is **not applicable** to G.

**Injected-error rows (ADR-057), `eval/sets/drafts/adversarial_claims.jsonl` (a draft, never gold; `eval/verifier_inject.py`).** One row per line: `{id, category, variant, expected, base_id, synthetic, context: {question_id | cik, chunk_id}, base: Claim, claim: Claim, note, authored_by}`. `category` is `wrong_year`, `scale_off_1000`, `wrong_company`, `swapped_metric`, `bad_arithmetic`, `altered_quote`, `calc_scale`, `calc_arithmetic`, `wrong_number_in_text`, `direction_word`, `calc_text_number`, `text_number_invented` (expected `drop`; the last is a documented limit and is expected to be missed) or `correct` (a control, `claim == base`, expected `keep`); `authored_by` is `mechanical:seed13`. `scope` (`original` default | `in_plan`, ADR-076): an `in_plan` row (categories `wrong_year`, `wrong_company`, `swapped_metric` only) cites another `NumericResult` the compiler returned for the same answer and writes its value throughout, so `provenance_exec` cannot catch it by construction; `injected_dev.json` reports them under a separate `in_plan` key (`label: DRAFT`, own `per_error_type` and `all_errors`), a type with no eligible row as `n: 0, catch_rate: "NOT MEASURED"`. A calc base is built from the dev trace's real facts and passages (`synthetic: true`, its `context` names one company and one passage). The offline score is `eval/results/verifier/injected_dev.json` (labelled `DRAFT`): per error type `n`, `caught`, `missed`, `vacuous`, `catch_rate` with Wilson 95%, `caught_by` (the first failing check), `intended_check`, `caught_by_intended` and `by_variant`; `controls` (every dev base, kept or not: a dropped control is a false flag) with `false_flag_rate` and Wilson 95%. A row is caught only when its unchanged base is kept and the changed claim dropped; a base the verifier already drops makes the row `vacuous`. `eval/results/verifier/ablation_dev_v2.json` is the ADR-049 dev ablation re-run offline with the reshaped verifier (the original `ablation_dev.json` is kept as the before).

`config` fields added in M4 (all optional, so earlier files still validate): `sample` and `sample_seed` (a run on a seeded random sample of N questions per set, `--sample N --sample-seed S`; both null for a full run, so a 30-question long-context run is not mistaken for a full run and its questions can be reproduced), and `request_timeout_s` (the per-call API timeout when it was raised from the 120 s default, null otherwise). `sets.<name>` may also carry `scoring_errors`, the count of questions a metric rejected with `ValueError` (unscored, not counted wrong; a run with more than 10% of a set's rows in this state exits 2, ADR-044). A per-question `retrieved_top20` is null, and the `recall_at_k` keys are absent, for a system that does not retrieve (`longctx`).
