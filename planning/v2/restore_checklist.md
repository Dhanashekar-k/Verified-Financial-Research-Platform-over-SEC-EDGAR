# Restore checklist: a local serving database for replaying V1 evaluations (P1-B00.4)

For the owner to run. Nothing here was run by the batch that wrote it. Goal: a local Postgres that holds the serving tables (`facts`, `chunks`, `companies`, `corpus_state`), so `make bench ... MODE=replay` can re-run retrieval against the recorded model calls. Every step that spends money, writes to the cloud or stops/starts the box is marked **OWNER GATE**.

Checked against the repository on 2026-12-11 (commit `a4db6c9`). Four things in the repository differ from what the plan assumed; they are in section 0 and change the commands below.

## 0. Findings that change the commands

1. **`make load VERSION=<n>` does not swap.** The Makefile target runs `python -m serving.load.load_snapshot --version N --source ./exports` with no `--swap`. Without a swap there is no `facts` view, no `chunks` view and no `corpus_state` row, and the eval harness reads `corpus_state` to stamp the run's corpus version (`eval/run.py`, `resolve_corpus_version`). Use the module directly with `--swap` (commands below). The Makefile is outside B00's allowed paths, so it is not changed here.
2. **Two different DSN variables.** The loader reads `EDGARQA_PG_DSN`; the eval harness reads `EDGARQA_SERVING_DSN`. Point both at the same database.
3. **Host port 5432 is already taken** on this Mac by `stream-aml-postgres-1` (Project 2's database, seen with `docker ps`). `make up` publishes `5432:5432` and will fail to start. Choose one: (a) stop Project 2's Postgres for the duration (the owner's call; it is another project's stack); or (b) run Project 1's database on another host port with a throwaway container, as in section 1. This is the shared-Docker-VM situation: give any container you start an explicit memory cap.
4. **`psql` is not installed on this Mac** (`which psql` found nothing). Run `psql` inside the database container (`docker exec -i <container> psql ...`), as below.

Not known and not guessed: the size of the serving tables, how long a load takes, and whether a serving snapshot exists anywhere. Section 2 finds out; write the answers in section 6.

## 1. Local database (both paths)

Option (b), a container on port 5433 (no repo file changes). The memory cap is the owner's call: the loader's default `maintenance_work_mem` is 1GB, so the cap must be comfortably above that.

```bash
docker run -d --name edgarqa-pg-local -m <CAP, e.g. 4g> \
  -e POSTGRES_USER=edgarqa -e POSTGRES_PASSWORD=edgarqa -e POSTGRES_DB=edgarqa \
  -p 127.0.0.1:5433:5432 -v edgarqa_pgdata_local:/var/lib/postgresql/data \
  pgvector/pgvector:pg17
export EDGARQA_PG_DSN='postgresql://edgarqa:edgarqa@localhost:5433/edgarqa'
export EDGARQA_SERVING_DSN="$EDGARQA_PG_DSN"
docker exec edgarqa-pg-local pg_isready -U edgarqa -d edgarqa
```

(Option (a): free port 5432, `make up`, and use `localhost:5432` in the two DSNs.) The image is the same one `docker-compose.yml` uses (`pgvector/pgvector:pg17`).

## 2. Decide the path

Read `docs/cloud_inventory_2026-12.md` once the owner has run `cloud_inventory.sh`, or check directly (read-only):

| Question | Where to look |
|---|---|
| Is a serving export on this Mac? | `ls exports/` (it does **not** exist today) |
| Is one in S3? | `aws s3 ls s3://edgarqa-lake-019593222039/exports/serving/ --profile edgarqa` (expect `corpus_version=<N>/` folders, each with `manifest.json`) |
| Is the box's Postgres the only copy? | if neither of the above, take path B |

**Path A: a snapshot (Parquet export) exists.** **Path B: only the box holds it.** If neither works (box gone, no export): stop and ask. The serving tables would have to be rebuilt from the lake (Glue, hours, money, README item 5).

## 3. Path A: load the export

```bash
# 1. get the export next to the repo (read-only S3 download; skip if ./exports already exists).
#    Under `aws login`, export credentials first (see docs/runbook.md and the Terraform note):
eval "$(aws configure export-credentials --profile edgarqa --format env)"; unset AWS_PROFILE
aws s3 sync s3://edgarqa-lake-019593222039/exports/serving ./exports --region us-east-2
cat exports/corpus_version=<N>/manifest.json        # row counts per table: keep for step 4

# 2. load and swap (the Make target omits --swap, see section 0)
uv run python -m serving.load.load_snapshot --version <N> --source ./exports --swap \
  --report-out planning/v2/restore_load_report.json
```

The loader preflights the manifest and the Parquet footers, loads `facts_vN`, `chunks_vN`, `companies_vN` with COPY, builds the indexes (HNSW last), validates against the manifest, then swaps. `--maintenance-work-mem` (default 1GB) and `--skip-indexes` exist; do not skip indexes for a replay, retrieval is slow without them.

## 4. Path B: dump from the box, copy, load locally

**OWNER GATE: starting the box spends money.** Planbook line C-P1-01: the box for "3-8 h x $0.112/h", direct cost $0 / $1 / $2 (low / base / high). The disk and the Elastic IP bill while it is stopped anyway.

```bash
# 1. start the box (a dry run without YES=1 prints what it would do)
make start-serving YES=1
# wait until it is "Online" in Systems Manager, then:
ID=$(aws ec2 describe-instances --profile edgarqa --region us-east-2 \
  --filters "Name=tag:Name,Values=edgarqa-serving-box" --query 'Reservations[0].Instances[0].InstanceId' --output text)
export AWS_REGION=us-east-2   # the shell exports us-east-1, which makes scripts/ssm_run.sh fail with exit 3

# 2. what is live, and how big is it (write the numbers in section 6)
scripts/ssm_run.sh $ID 'docker exec edgarqa-pg psql -U postgres -Atc "select live_version from corpus_state"'
scripts/ssm_run.sh $ID 'docker exec edgarqa-pg psql -U postgres -c "select count(*) from facts" -c "select count(*) from chunks" -c "select count(*) from companies" -c "\dt+"'

# 3. dump the serving tables on the box (V = the live_version from step 2); custom format, no owners
scripts/ssm_run.sh $ID 'docker exec edgarqa-pg pg_dump -U postgres -Fc --no-owner --no-privileges -t facts_v$V -t chunks_v$V -t companies_v$V -t companies -t corpus_state -t facts -t chunks postgres > /opt/edgarqa/serving_v$V.dump && ls -l /opt/edgarqa/serving_v$V.dump' 

# 4. copy it out through S3 (the box's role writes under backups/ already, see docs/runbook.md section 5)
scripts/ssm_run.sh $ID 'aws s3 cp /opt/edgarqa/serving_v$V.dump s3://edgarqa-lake-019593222039/backups/serving_v$V.dump'
aws s3 cp s3://edgarqa-lake-019593222039/backups/serving_v$V.dump ./exports/serving_v$V.dump --profile edgarqa --region us-east-2

# 4b. optional, while the box is up: the user tables (tenants, keys, usage, feedback) live only on the box disk
#     (CLOUD_LIFECYCLE.md rule 5): back them up with the runbook's manual command (docs/runbook.md section 5)
#     before anything is ever destroyed. This writes one more object to S3; your call.

# 5. STOP THE BOX as soon as the copy is verified (size equals the box's `ls -l`)
make stop-serving YES=1
aws ec2 describe-instances --profile edgarqa --region us-east-2 --instance-ids $ID --query 'Reservations[0].Instances[0].State.Name' --output text   # expect: stopped

# 6. restore locally (indexes, including HNSW, are rebuilt as part of the restore: record how long)
docker exec -i edgarqa-pg-local pg_restore -U edgarqa -d edgarqa --no-owner --no-privileges -j 2 < ./exports/serving_v$V.dump
docker exec edgarqa-pg-local psql -U edgarqa -d edgarqa -c "ANALYZE"
```

Notes: the `$V` inside the single-quoted SSM commands must be the literal number (replace it before running). If `pg_dump` over SSM output limits is a problem, the dump goes to a file on the box (as above), not through the SSM session. The dump file and the S3 copy are new objects: the owner decides when to delete them (storage bills). The planning note says the box may no longer exist (`VT-02`); if step 1 finds no box, stop and take path A or ask.

## 5. Verify (both paths)

```bash
# counts, corpus_state, indexes, and three known answers by gold id (SELECT-only script)
docker exec -i edgarqa-pg-local psql -U edgarqa -d edgarqa -X < planning/v2/tools/restore_verify.sql \
  | tee planning/v2/restore_verify_out.txt
```

Pass means: `corpus_state.live_version` is the version you meant; the counts equal the manifest (path A) or the counts printed on the box (path B); no chunk lacks an embedding or `tsv`; the HNSW, GIN and fact indexes exist; all three known-answer lines say `PASS`. Any FAIL: stop, do not replay.

Then the smoke replay (60 ids, `eval/smoke/smoke60.txt`; replay mode reads recorded model calls, so it makes no paid call, but run it only after the checks above pass):

```bash
uv run python -m eval.run --system engine \
  --sets analyst,financebench,numeric,narrative,unanswerable \
  --split test --mode replay --ids-file eval/smoke/smoke60.txt --out eval/results/v2/b00/
```

`make bench` cannot be used for this: its recipe has no way to pass `--ids-file`. Compare each of the 60 verdicts with the stored ones in `eval/results/test/2026-12-08T01-21-56Z_engine-0.7.0_haiku.json` (`state` per `id`; a conversation's turns are `<id>#t<k>`). Expected: 60 of 60 conversations or questions with identical verdicts. A cassette miss is **listed, not re-recorded** (a re-record is a paid call and needs the owner's approval). `--out eval/results/v2/b00/` is a new folder; the run writes only there.

## 6. Record

| Item | Value |
|---|---|
| Path taken (A or B) and date | **Path A** (S3 snapshot). 2026-12-11 |
| `corpus_state.live_version` | **1** |
| Rows: facts / chunks / companies (source, and local) | manifest: 1909504 / 1081461 / 12321 — local load: **identical** (1909504 / 1081461 / 12321) |
| Load or restore wall time; HNSW build time | total load ~300 s COPY + indexes; **HNSW build 1506.8 s (~25 min)**; copy_chunks 267.4 s |
| Disk used by the local database | chunks_v1 5.49 GB + facts_v1 612 MB + HNSW index 1.36 GB + GIN 265 MB (+ other indexes); ~8 GB total in the container volume |
| Box start and stop times (path B) and what the stop confirmed | N/A — Path A, box never started |
| `restore_verify.sql` verdicts | live_version=1; counts match; chunks_without_embedding=0, chunks_without_tsv=0; 6 indexes present; **all 3 known answers PASS** |
| Smoke replay: identical / different / cassette misses (of 60) | **68/68 verdicts identical, 0 differences, 0 cassette misses, 0 errors, $0.00** (smoke set is 68 ids). Replay vs eval/results/test/2026-12-08T01-21-56Z_engine-0.7.0_haiku.json |

## 7. Cut rule and rollback

- If the restore would take more than 10 hours, the planbook's cut is to load only the companies the evaluation sets use and record the limit. The loader has **no company filter** (its options are `--version --source --swap --rollback --skip-indexes --hnsw-m --hnsw-ef-construction --maintenance-work-mem --report-out`), so that cut is new work (a filtered export or a filtered restore): stop and ask first.
- Rollback: the local database is disposable (`docker rm -f edgarqa-pg-local && docker volume rm edgarqa_pgdata_local`). Nothing in the repository or the cloud depends on it. On path B the only cloud changes are the box having run for a while and one new object under `backups/`.
