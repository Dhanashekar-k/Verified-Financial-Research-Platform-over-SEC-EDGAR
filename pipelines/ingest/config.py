"""Environment-driven settings of the ingestion Lambdas (one place, one prefix `EDGARQA_INGEST_*`).

Terraform sets every value on the function (`infra/terraform/modules/ingest`). `SEC_USER_AGENT` is
read by `sec_client` itself and is the only non-prefixed variable.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class IngestConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EDGARQA_INGEST_", env_file=None, extra="ignore")

    lake_bucket: str = ""
    tracked_ciks_key: str = (
        "reference/tracked_ciks.csv"  # `cik,ticker,name`, from `make export-companies`
    )
    filings_queue_url: str = ""
    filings_dlq_url: str = ""
    serving_loads_queue_url: str = ""
    state_machine_arn: str = ""  # the single-execution guard in discover; empty = guard off
    namespace: str = "curated"  # the Glue database holding filings, chunks, chunk_embeddings, facts
    catalog: str = "glue"  # glue (AWS) | sql (tests: SqlCatalog, set sql_uri and warehouse)
    catalog_sql_uri: str = ""
    catalog_warehouse: str = ""
    region: str = "us-east-2"
    # Requests per second this function may make; reserved concurrency x this <= 8 (Hard rule 9).
    sec_rate: float = 4.0
    embed_model_dir: str = "/opt/model"
    max_receive_count: int = 3  # the filings queue's redrive maxReceiveCount
    lookback_days: int = 3  # days before the target day that are retried when not done
    gave_up_after_days: int = 3  # a weekday without an index this old is treated as no filings
