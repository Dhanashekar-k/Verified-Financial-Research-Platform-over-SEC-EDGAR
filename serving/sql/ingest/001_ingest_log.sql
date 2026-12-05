-- Incremental ingestion on the box (M10, ADR-080). Idempotent: the loader applies it at start.
--
-- ingest_log: one row per accession; the S3 mirror `ingest/log/{accession}.json` carries the
-- same fields (and `filed`). `searchable_at` is set ONCE, by the transaction that applied the last
-- of the filing's expected deltas (10-K: chunks and facts; 10-Q: facts), and never changes after.
CREATE TABLE IF NOT EXISTS ingest_log (
  accession text PRIMARY KEY,
  cik int NOT NULL,
  form text NOT NULL,
  day date NOT NULL,
  accepted_at timestamptz,
  processed_at timestamptz,
  merged_at timestamptz,
  searchable_at timestamptz,
  status text NOT NULL,
  expected_kinds text[] NOT NULL,
  applied_kinds text[] NOT NULL DEFAULT '{}',
  facts_missing boolean NOT NULL DEFAULT false,
  error text,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ingest_log_day ON ingest_log (day);

-- The corpus MINOR version: how many incremental transactions the live version has seen. The API
-- keys its cache on live_version only (app/api/cache.py), so the loader purges api_cache after each
-- commit instead (ADR-080); `minor` is what a future API change would add to the key.
ALTER TABLE corpus_state ADD COLUMN IF NOT EXISTS minor int NOT NULL DEFAULT 0;
