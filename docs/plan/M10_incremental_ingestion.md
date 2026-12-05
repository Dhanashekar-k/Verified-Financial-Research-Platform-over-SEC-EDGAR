# M10: Incremental ingestion (the platform stays current without you)

**Status (2026-12-05, Track I):** built and tested locally; **not deployed**. Nothing here has run against AWS or the live SEC. The freshness numbers (T10), the index-publication time and the cost of the path are **NOT MEASURED**; the five-day window of automated runs has not started. What exists and how it was checked is in section 7. The decisions are ADR-080 to ADR-083 in `docs/decisions.md`; the contract additions are `05_data_contracts.md` section 3.1.

**Depends on:** M2 (parsing library), M3 (loader, versioned tables), M9 (serving box).

## 1. Goal

New 10-K/10-Q filings from tracked companies become searchable within 24 h, with no manual steps. Rerunning a day changes nothing, missed days are backfilled, and failures alert you.

## 2. Inputs and outputs, as built

| Inputs | Outputs |
|---|---|
| Daily index `master.{YYYYMMDD}.idx`, submissions API, companyfacts API (all through `sec_client`) | EventBridge Scheduler (daily) -> Step Functions state machine `edgarqa-ingest-daily` (ADR-080) |
| `pipelines/parsing`, `pipelines/common/fiscal_ref.py` (the M1 reference), the bge-small model | Six arm64 container Lambdas from one image: `discover`, `process_filing`, `drain`, `merge`, `companyfacts`, `probe` |
| `tracked_ciks.csv` in the lake bucket | SQS `filings` + DLQ; SQS `serving-loads` + DLQ; SNS email alarms |
| The serving box | `edgarqa-incremental-loader.service` (systemd; long-polls `serving-loads`) |
| | `ingest_log` (Postgres + S3 mirror) and `make freshness-report` -> `eval/results/ingest/<date>_freshness.json` |

## 3. Design (as built)

```
EventBridge Scheduler  cron(0 6 * * ? *), input {"scheduled_time": "<aws.scheduler.scheduled-time>"}   (state ENABLED from the first apply, ADR-084)
  └─> Step Functions (Standard, TimeoutSeconds 14400)
       Discover ──> AnyDays? ──no──> Succeed
                      │yes
                      v
       Map over days, MaxConcurrency 1:   CheckDrain ──> Drained? ──no──> Wait 60 s ──> CheckDrain
                                                          │yes
                                                          v
                                                        Merge ──> CompanyFacts
EventBridge rule (FAILED | TIMED_OUT | ABORTED) ──> SNS email
CloudWatch alarms: filings DLQ visible > 0, serving-loads DLQ visible > 0 ──> SNS email
EventBridge Scheduler rate(1 hour) ──> probe  (logs when master.D.idx first returns 200)

discover(event)       read master.D.idx (404 = no filings, see below) -> forms {10-K, 10-K/A, 10-Q, 10-Q/A} of tracked
                      CIKs -> submissions API: primary document, acceptance time, fiscal year end -> ingest/manifests/D.json
                      -> one SQS message per filing. Days = the target day (the day before scheduled_time) plus every
                      day of the 3-day lookback without a complete done marker. Refuses to start beside a RUNNING execution.
SQS filings -> process_filing   batch 1, max concurrency 2, reserved concurrency 2, 2 req/s each. download -> raw/ (gz) -> parse
                      -> chunk -> embed (10-K/10-K/A only) -> staging Parquet, then _META.json last. Idempotent by accession
                      and sha256. A failure on the third receive writes _FAILED.json; SQS then dead-letters it.
drain(day)            drained = manifest older than 150 s AND queue empty AND (staged + failed) == manifest, where failed =
                      _FAILED.json or in the DLQ (peeked repeatedly). A rerun of the day clears the old _FAILED.json first.
merge(day)            the single writer: PyIceberg delete-then-append per table in one transaction each, order filings,
                      chunks, chunk_embeddings; a chunks delta export + one serving-loads message per 10-K; ingest_log "merged".
companyfacts(day)     per CIK that filed: companyfacts JSON -> fiscal_ref (derive_fiscal, select_versions_ref) over the whole
                      company -> rows of the touched fact keys + ids to delete -> curated.facts, a facts delta + message per
                      accession, then the day's done marker.
serving box loader    per message, one transaction: lock corpus_state FOR SHARE, delete what the delta drops, upsert into
                      facts_v<live> / chunks_v<live>, ingest_log (searchable_at once), corpus_state.minor + 1; then purge
                      api_cache (again after 90 s) and mirror the log record to S3.
```

Why this shape: SQS gives per-filing retries and a DLQ. Reserved concurrency plus per-function rate enforce the SEC limit (Hard rule 9). One writer commits to Iceberg, so there is no commit race. The day's done marker and the lookback make "process day D" idempotent and back-fillable. **No Kafka:** a day is tens to a few hundred filings (a guess, not measured) which SQS plus a daily batch covers (ADR-004).

### SEC rate arithmetic

Every function builds its own `SecClient`; the worst case is the sum of what can run at the same time. The module variable `sec_requests` holds: `process_filing` 2 x 2.0 = 4.0, one phase function (`discover` or `companyfacts`, never both at once) 3.0, `probe` 0.5: 7.5 in total, and the validation requires `workers_concurrency x workers_rate + phase_rate + probe_rate <= 8`. The phase functions do overlap the workers (`discover` enqueues every open day before it reads the next day's submissions; a day's `companyfacts` runs while later days are still queued), which is why they are in the sum. The specified "2 x 4" would be 11.5 with them (ADR-080). Tested by `terraform test` (section 5).

### Day boundaries and 404s

`master.D.idx` does not exist on weekends and holidays. A 404 on a weekend, or on a weekday that is at least `gave_up_after_days` (3) old, closes the day with no filings. A 404 on a younger weekday leaves the day open, so the next run looks again (the index may not be published yet; when it appears is what `probe` records).

### Cache invalidation without touching the API

`app/api` keys its answer cache on `live_version` (cached 30 s per process). The loader deletes `api_cache` rows after each commit, and again 90 s later, instead of the API reading `minor` (ADR-083). Suggested follow-up for the API owner (not applied): read `live_version, minor` in `app/api/main.py` `corpus_version()` and fold the minor into the cache key.

## 4. Operating it (in order; Shekar runs these, nothing here has been applied)

Prerequisites: `aws login --profile edgarqa`, then export credentials (`eval "$(aws configure export-credentials --profile edgarqa --format env)"; export AWS_REGION=us-east-2; unset AWS_PROFILE`). The `terraform plan` of this module (with no image tag: 34 of the plan's 50 resources to add are this module's, from a plan run on 2026-12-05) also contains Track P's unapplied resources and 3 in-place changes that are not this module's; read the plan before applying.

1. **Tracked CIKs:** `aws s3 cp data/targets/tracked_ciks.csv s3://<lake-bucket>/reference/tracked_ciks.csv` (the file `make export-companies` writes; columns `cik,ticker,name`).
2. **Terraform, first stage** (repository, queues, topic, IAM, alarms; no functions yet): in `infra/terraform/envs/dev/terraform.tfvars` set `ingest_sec_user_agent = "<name> <email>"`; `terraform plan`, `terraform apply`. **Click the SNS confirmation link** that arrives at `alert_email`.
3. **Image:** `scripts/ingest_image.sh` builds locally (dry run); `YES=1 scripts/ingest_image.sh` pushes `<account>.dkr.ecr.us-east-2.amazonaws.com/edgarqa-ingest:<git-sha>` (commit first: a dirty tree is refused).
4. **Terraform, second stage:** set `ingest_image_tag = "<git-sha>"`; plan and apply (creates the six functions, the event source mapping, the state machine and the two schedules; both schedules are `ENABLED`: the daily run starts at 06:00 UTC the next morning and catches up the lookback days, the hourly probe keeps logging when the index first answers).
5. **Serving box:** `YES=1 scripts/serving_deploy.sh`, then on the box (`scripts/ssm_run.sh <instance-id> '...'`): `bash /opt/edgarqa/code/serving/box/pull_bundle.sh <lake-bucket>` and `bash /opt/edgarqa/code/serving/box/setup_incremental_loader.sh <lake-bucket> <serving-loads-queue-url>` (the URL is the Terraform output `ingest_serving_loads_queue_url`). The loader creates `ingest_log` and the `minor` column itself at start.
6. **First run by hand:** start an execution with `{"date": "<a recent weekday>"}` (console or `aws stepfunctions start-execution`), watch the DLQ and the log groups, query `ingest_log`.
7. **After a few days of the probe:** read `s3://<lake-bucket>/ingest/first_seen/*.json` and check that the index was out before 06:00 UTC on each day; if it was not, change `schedule_expression` (ADR-084 says how to revisit). The schedule is already enabled; a by-hand run (step 6) is optional before the first scheduled one.
8. **Report:** `make freshness-report SOURCE=s3://<lake-bucket>` (writes `eval/results/ingest/<date>_freshness.json`; with no data it writes `NOT MEASURED`).

A poisoned filing: read the message in the DLQ and `ingest/staging/{day}/{accession}/_FAILED.json`, fix the cause, then rerun the day with `{"date": "<day>"}` (a rerun is safe and clears the failure marker). Redriving the DLQ alone stages the accession but does not merge it: rerun the day afterwards.

## 5. Tests (all local; no real AWS or SEC)

- `tests/unit/ingest/`: discover (index parsing, 404 rules, tracked filter, lookback, done markers, probe), process_filing (staging, idempotency, skip, poison marker, 503), companyfacts (restatements, derived Q4, deletes, served filter, missing), pipeline end to end (idempotency, catch-up, backfill, poison with drain), freshness, schema equivalence with the Spark schemas, the Terraform module's static checks.
- `tests/integration/test_incremental_loader_pg.py`: the loader against Postgres 17 + pgvector in a memory-capped Testcontainer.
- `tests/integration/test_xxhash_spark.py`: Python `fact_key` / `fact_id` against Spark `xxhash64`.
- `terraform -chdir=infra/terraform/modules/ingest test`: the rate arithmetic and the planned shape, with a mocked provider (no credentials).
- Image: built locally for linux/arm64 and smoke-tested (handlers import without Spark, a sentence embeds to 384 dimensions).

## 6. Pitfalls (kept from the plan, with what was done)

- SEC rate across Lambdas: per-function budget and validation above. Hard rule 9 holds only while nobody raises `sec_requests` past the validation. The workers are slower at 2 req/s; the effect on a day's lag is NOT MEASURED.
- Index timing, weekends, holidays: the 404 rules in section 3. `first_seen` is written by the probe only and says whether the probe saw a 404 first (`earlier_404_seen`); without it the time is only an upper bound.
- A killed Lambda (timeout, out of memory) writes no failure marker; if the DLQ peek misses it the day does not drain and the execution times out after 4 hours (alarm mail). The first run on the smoke namespace should check the memory and time of `merge` and `companyfacts`; the delete on `chunk_embeddings` on a rerun is the heaviest step and is NOT MEASURED.
- Iceberg commit conflicts: only `merge` and `companyfacts` write, and `discover` refuses to overlap executions.
- Upserts into the live HNSW table: fine at this volume by reasoning, **NOT MEASURED** under load (ADR-083).
- `facts_missing`: companyfacts may not hold a new accession yet; the day is still marked done and the accession is flagged (ADR-082).
- Lambda concurrency quota: a read-only `aws lambda get-account-settings` (2026-12-05) showed `ConcurrentExecutions` 400 and `UnreservedConcurrentExecutions` 400; this module reserves 7 (2 + 5 x 1), so Lambda's rule of at least 10 unreserved holds. The variable `apply_reserved_concurrency = false` turns the reservations off for an account with a low quota; the event source mapping's maximum concurrency of 2 still limits the workers.

## 7. Definition of done

- [x] Lambdas, queues, alarms, state machine, schedules, loader and `ingest_log` built; `terraform validate` and `terraform test` pass.
- [x] Idempotency and catch-up tests green; the poison-message test green (DLQ after 3 attempts, the day completes for the others, the drain counts the DLQ).
- [ ] Deployed and one deliberate failure produced an alarm email: **not done**.
- [ ] Five consecutive days of automated runs with no manual intervention: **not started** (M11's window).
- [ ] **T10** freshness report over those days: **NOT MEASURED** (`make freshness-report` writes that status until `ingest_log` has searchable rows).
- [ ] Cost of the incremental path for the window, from Cost Explorer by tag `component=ingest`: **NOT MEASURED**.
- [ ] When `master.D.idx` first returns 200 (the decision gate): **NOT MEASURED**; the `probe` function and the hourly schedule exist to measure it. If the lag from acceptance would exceed 24 h for early-day filings, add the intraday submissions poll (M10 plan, step 7), which is not built.
- [ ] Weekly lake maintenance (compact small files, expire snapshots): **not built**.

## 8. Interview prep

- Why idempotency is by key (accession, sha256, day, `fact_id`) and not by the scheduler's date semantics; what the done marker and the lookback replace from Airflow.
- How the global SEC rate limit is enforced across distributed workers (reserved concurrency x per-function rate, validated in Terraform).
- Why workers write staging and one step commits (Iceberg optimistic concurrency), and why every write is delete-then-append in one transaction.
- What a poisoned filing does to the day, and how the drain counts it.
- Why the loader purges the cache instead of the API reading the minor version, and what that costs.
- Why not Kafka; what volume would change your mind (continuous intraday streams, many consumers, replay needs).
