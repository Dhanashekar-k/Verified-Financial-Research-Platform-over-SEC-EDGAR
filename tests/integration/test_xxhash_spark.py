"""The ingestion path's pure-Python fact_key / fact_id must equal Spark's `xxhash64` exactly.

If they differed, an incremental upsert would add a second row for a fact that the batch build
already holds instead of replacing it. Same expressions as `pipelines/spark/fiscal.py`.
"""

from __future__ import annotations

from datetime import date

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from pipelines.ingest.spark_hash import fact_id, fact_key

ROWS = [
    (320193, "RevenueFromContractWithCustomerExcludingAssessedTax", "us-gaap", date(2024, 9, 28), 4, "USD", "0000320193-24-000123", "0000320193-24-000081"),
    (1, "A", "dei", date(1969, 12, 31), 0, "shares", "0000000001-26-000001", "0000000001-25-000001"),
    (2, "EarningsPerShareDiluted", "us-gaap", date(2030, 1, 1), 1, "USD/shares", "0000000002-26-000001", "0000000002-25-000099"),
    (3, "Tag" + "x" * 80, "custom", date(2023, 6, 30), 3, "pure", "0000000003-26-000001", "0000000003-25-000001"),
    (4, "Überschuss", "us-gaap", date(2022, 2, 28), 2, "EUR", "0000000004-26-000001", "0000000004-25-000001"),
]  # fmt: skip


def test_fact_key_and_fact_id_equal_sparks_xxhash64(spark: SparkSession) -> None:
    df = spark.createDataFrame(
        ROWS,
        "cik int, tag string, taxonomy string, period_end date, qtrs int, uom string, "
        "adsh string, nm_adsh string",
    )
    out = (
        df.withColumn("fact_key", F.xxhash64("cik", "tag", "taxonomy", "period_end", "qtrs", "uom"))
        .withColumn("fact_id", F.xxhash64("fact_key", "adsh"))
        .withColumn("derived_id", F.xxhash64("fact_key", "adsh", "nm_adsh"))
        .collect()
    )

    for r in out:
        key = fact_key(r.cik, r.tag, r.taxonomy, r.period_end, r.qtrs, r.uom)
        assert key == r.fact_key
        assert fact_id(key, r.adsh) == r.fact_id
        assert fact_id(key, r.adsh, r.nm_adsh) == r.derived_id
    assert len(out) == len(ROWS)
