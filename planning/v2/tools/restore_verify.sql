-- restore_verify.sql (P1-B00.4). READ-ONLY: SELECT statements only. Run against the LOCAL database
-- after the restore, before any replay:
--
--   psql "$EDGARQA_SERVING_DSN" -X -f planning/v2/tools/restore_verify.sql | tee planning/v2/restore_verify_out.txt
--
-- Part 1 prints what was loaded; compare it by eye with the export manifest
-- (exports/corpus_version=<N>/manifest.json, row counts per table) or, on restore path B, with the
-- counts printed on the box before the dump. Part 2 checks three facts that gold rows point at by
-- fact_id. Every expected value below was copied from the gold file named beside it; the gold
-- files are not edited by this script and the script was NOT run when it was written.
-- Any FAIL, or any count that differs from the manifest, means the restore is not usable: stop.

\echo '== 1a. which corpus version is live =='
SELECT live_version, previous_version, swapped_at FROM corpus_state WHERE id = 1;

\echo '== 1b. row counts: the live views and the unversioned companies table =='
SELECT 'facts (view, live version)'  AS relation, count(*) AS n FROM facts
UNION ALL SELECT 'chunks (view, live version)', count(*) FROM chunks
UNION ALL SELECT 'companies (table)', count(*) FROM companies;

\echo '== 1c. row counts of every versioned table (facts_v<N>, chunks_v<N>, companies_v<N>) =='
SELECT table_name,
       (xpath('/row/n/text()',
              query_to_xml(format('select count(*) as n from public.%I', table_name),
                           false, true, '')))[1]::text::bigint AS n
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_type = 'BASE TABLE'
  AND table_name ~ '^(facts|chunks|companies)_v[0-9]+$'
ORDER BY table_name;

\echo '== 1d. chunks without an embedding or without searchable text (both should be 0) =='
SELECT count(*) FILTER (WHERE embedding IS NULL) AS chunks_without_embedding,
       count(*) FILTER (WHERE tsv IS NULL)       AS chunks_without_tsv
FROM chunks;

\echo '== 1e. the indexes the engine relies on exist (HNSW, GIN, fact lookups) =='
SELECT indexname FROM pg_indexes
WHERE schemaname = 'public'
  AND (indexname ~ '^facts_v[0-9]+_(orig|key|tag)_idx$'
       OR indexname ~ '^chunks_v[0-9]+_(cik_fy_idx|tsv_gin|hnsw)$')
ORDER BY indexname;

\echo '== 2. three known answers, by gold id (expect PASS on each line) =='
WITH expected(gold_id, source, fact_id, cik, tag, fiscal_year, fiscal_period, value) AS (
  VALUES
    -- eval/sets/numeric_auto.jsonl, num-0001: Brown & Brown Q1 2023 capex, as originally reported
    ('num-0001',   'numeric_auto', -6651281536542086215::bigint,  79282, 'PaymentsToAcquirePropertyPlantAndEquipment', 2023, 'Q1', 11800000::numeric),
    -- eval/sets/numeric_auto.jsonl, num-0002: Hartford stockholders' equity, Q3 FY2022, as originally reported
    ('num-0002',   'numeric_auto', -1143845038444912632::bigint, 874766, 'StockholdersEquity',                          2022, 'Q3', 12955000000::numeric),
    -- eval/sets/analyst_v2/family_a.jsonl, av2-A1-010: TE Connectivity capex FY2022
    ('av2-A1-010', 'analyst_v2 A', -7961391551153247038::bigint, 1385157, 'PaymentsToAcquirePropertyPlantAndEquipment', 2022, 'FY', 768000000::numeric)
)
SELECT e.gold_id,
       e.value                                   AS expected_value,
       f.value                                   AS found_value,
       f.cik, f.tag, f.fiscal_year, f.fiscal_period, f.is_original,
       CASE WHEN f.fact_id IS NULL THEN 'FAIL: fact_id not found'
            WHEN f.value = e.value AND f.cik = e.cik AND f.tag = e.tag
                 AND f.fiscal_year = e.fiscal_year AND f.fiscal_period = e.fiscal_period
              THEN 'PASS'
            ELSE 'FAIL: value or metadata differs' END AS verdict
FROM expected e
LEFT JOIN facts f ON f.fact_id = e.fact_id
ORDER BY e.gold_id;
