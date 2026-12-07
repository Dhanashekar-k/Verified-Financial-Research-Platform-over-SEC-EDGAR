# Runbook: the serving box, the API and the UI (M8, M9)

Everything here is for the person who runs the service (Shekar). Commands that start billing, change AWS or push to git are marked **[you run]**. Nothing in this file has been run against AWS yet (written 2026-12-05, Track P).

Conventions: profile `edgarqa`, region `us-east-2`, account `019593222039`, state bucket `project-1-financial-report-terraform`. Terraform and boto3 need exported credentials (`aws login --profile edgarqa` expires about hourly):

```
eval "$(aws configure export-credentials --profile edgarqa --format env)"; export AWS_REGION=us-east-2; unset AWS_PROFILE
```

## 1. First-time setup, in order **[you run]**

1. **Terraform** (adds the API image repository, the secrets, CloudFront, the Elastic IP, the OIDC deploy role; changes the box's security group and role policy in place; destroys nothing. The plan of 2026-12-05 said 16 to add, 3 to change, 0 to destroy; re-read it, the state may have moved):
   ```
   terraform -chdir=infra/terraform/envs/dev init -reconfigure -backend-config="bucket=project-1-financial-report-terraform"
   terraform -chdir=infra/terraform/envs/dev plan -out=tfplan
   terraform -chdir=infra/terraform/envs/dev apply tfplan
   ```
   Read the IAM and security-group blocks of the plan line by line. Cost: CloudFront and SSM standard parameters are free at this scale; the Elastic IP is billed hourly all the time; ECR storage per GB-month; the box itself only while it runs.
2. **The Anthropic key** (never paste it into a chat or a file in the repo):
   ```
   aws ssm put-parameter --profile edgarqa --region us-east-2 --name /edgarqa/anthropic_api_key --type SecureString --overwrite --value 'sk-ant-...'
   ```
   Also set the Claude console spend limit for the workspace (alpha checklist).
3. **GitHub repository variables:** `AWS_DEPLOY_ROLE_ARN` = `terraform output github_deploy_role_arn`, `PUBLIC_HOST` = `terraform output cloudfront_domain` (`gh variable set ...`).
4. **Start the box** (billed per second while it runs): `make start-serving YES=1`. Wait until it is "Online" in Systems Manager. The Postgres container (`edgarqa-pg`, M3) restarts by itself and holds the loaded corpus; check with `scripts/ssm_run.sh <instance-id> 'docker ps; docker exec edgarqa-pg psql -U postgres -Atc "select live_version from corpus_state"'`.
5. **Models on the box:** the embedder must be in `s3://edgarqa-lake-<acct>/artifacts/models/` (`make stage-model YES=1`); the cross-encoder reranker must be staged under `artifacts/models/rerankers/` (`aws s3 sync data/models/rerankers s3://edgarqa-lake-<acct>/artifacts/models/rerankers`). `deploy.sh` syncs `artifacts/models/` to `/opt/edgarqa/data/models/`.
6. **Release:** `make deploy TAG=v0.1.0 YES=1` pushes the tag; watch the `deploy` workflow. It builds the image, has the box deploy it and checks the public URL.
7. **Invite codes** (one tester per tenant; each prints once): over an SSM session or `scripts/ssm_run.sh`:
   ```
   docker exec edgarqa-api python -m app.api.ops invites --name "Alice" --n 1 --days 14
   ```
8. **Smoke test** through `https://<cloudfront-domain>/`: redeem a code, ask the four examples, open a citation, give feedback; then the alpha checklist (`docs/alpha_checklist.md`).

## 2. Deploy, and the intentional bad deploy

- Normal: `make deploy TAG=vX.Y.Z YES=1`. The workflow fails if the new image is unhealthy after 60 s; the box has then **already restarted the previous image** (look for "rolled back to" in the job log).
- **The bad deploy (Sprint C):** Actions → deploy → Run workflow → tick `intentional_bad_deploy`. The image is built to refuse to start. The job is green only if the failed health check and the rollback both happened. Afterwards confirm the public URL still answers: `curl -fsS https://<domain>/v1/health`.
- State on the box: `/opt/edgarqa/current`, `/opt/edgarqa/previous`, `/opt/edgarqa/api.env` (secrets, mode 600), `/opt/edgarqa/api.override.env` (your tuning: one `KEY=value` per line, e.g. `EDGARQA_API_DAILY_SPEND_CAP_USD=0.01`; read at the next deploy, or by re-running `deploy.sh` for the live release, §3).

## 3. Rollback

- **The app (an image):** `make rollback YES=1` (runs `deploy.sh --rollback` on the box: the previous image, the same secrets) or run it in a Session Manager shell: `bash /opt/edgarqa/releases/$(cat /opt/edgarqa/current)/deploy/deploy.sh --rollback`.
- **The corpus (a data version):** a different mechanism, in M3: `python -m serving.load.load_snapshot --rollback` on the box (`corpus_state.previous_version`). Cached answers carry the corpus version in their key, so a corpus rollback does not serve stale answers.
- **Current box tuning (set 2026-12-07, ADR-101; keep until teardown).** `/opt/edgarqa/api.override.env` holds `EDGARQA_API_DAILY_SPEND_CAP_USD=5.00` (the code default is 3.00; the cap is global per UTC day), `EDGARQA_API_RATE_CAPACITY=15` and `EDGARQA_API_RATE_REFILL_PER_HOUR=60` (the code defaults are 5 and 20). The rate bucket is per key (`key:<key_id>`, `app/api/service.py`) but these two numbers are box-wide, so they apply to every tester. The file is read when `deploy.sh` runs, so a new release keeps them; re-check with `docker exec edgarqa-api printenv | grep EDGARQA_API_`. The cap line was applied on 2026-12-07 (Track L step 1); the two rate lines were written to the file the same day and take effect at the next restart of the API (the v0.2.1 deploy).
- **Writer on the box (set 2026-12-07).** `api.override.env` also holds `EDGARQA_API_COMPOSER=planner`, so the default writer is Haiku, the one every engine eval used (ADR-012). Without it the API's default is Sonnet. The answer cache is keyed on the request's `composer` option and the engine version, not on the model or the release: after changing the writer, or after a release that changes answers, expire it with `docker exec edgarqa-pg psql -U postgres -c "UPDATE api_cache SET expires_at = now() WHERE expires_at > now()"`.
- **Tuning without a deploy:** edit `/opt/edgarqa/api.override.env`, then `bash /opt/edgarqa/releases/$(cat /opt/edgarqa/current)/deploy/deploy.sh $(cat /opt/edgarqa/current)` (it re-reads SSM and the override and restarts the same release).

## 4. Rotate secrets

- **API keys:** revoke one: `docker exec edgarqa-pg psql -U postgres -c "UPDATE api_keys SET revoked_at = now() WHERE key_id = N"` (it stops working at once). A tester loses a key: new invite code (§1.7).
- **Pepper** (invalidates every key and invite code, everyone redeems again): `terraform apply -replace=module.app_secrets.random_password.pepper` **[you run]**, then redeploy (§2) and issue new codes.
- **Origin secret:** `terraform apply -replace=module.app_secrets.random_password.origin_verify` updates both the SSM parameter and the CloudFront origin header; redeploy right after (CloudFront takes minutes to propagate; requests fail with 403 until the box and the distribution agree).
- **Admin token** (the stub load path): `-replace=module.app_secrets.random_password.admin_token`, then redeploy.
- **Anthropic key:** `aws ssm put-parameter ... --overwrite` (§1.2), then redeploy.

## 5. Backups and restore

`edgarqa-backup.timer` (03:30 UTC) dumps `tenants`, `api_keys`, `invite_codes`, `usage_log`, `feedback` to `s3://edgarqa-lake-<acct>/backups/users-<time>.sql.gz` (7 days kept). Manual backup (also before any teardown): `bash /opt/edgarqa/backup_users.sh edgarqa-lake-<acct>` on the box. Restore: `aws s3 cp s3://.../users-<time>.sql.gz - | gunzip | docker exec -i edgarqa-pg psql -U postgres postgres` (on a fresh database the API creates empty tables at start; drop them first or restore into a clean one). The facts, chunks and `companies` are rebuildable from the lake exports and are not in the backup.

## 6. Looking at the system

- **Health:** `curl -fsS https://<domain>/v1/health` (Postgres, corpus version, engine mode).
- **Logs:** `docker logs --tail 100 edgarqa-api` (JSON lines with `trace_id` and `request_id`).
- **Jaeger** (bound to localhost on the box): `aws ssm start-session --target <instance-id> --document-name AWS-StartPortForwardingSession --parameters '{"portNumber":["16686"],"localPortNumber":["16686"]}'` then http://localhost:16686 (service `edgarqa-api`). Take the README screenshot from one `api.ask` trace.
- **Reports** (on the box, inside the container, so the pepper and DSN are in its environment): `docker exec edgarqa-api python -m app.api.ops llm-spend | latency-report | usage-report`; `make usage-report` writes `eval/results/users/<date>_usage.json` when run where the database is reachable (inside the container the filesystem is read-only: run `python -m app.api.ops usage-report --out-dir /tmp` and copy the printed JSON, or port-forward Postgres and run `make usage-report` locally).
- **Spend today:** `llm-spend` prints `spend_guard_total` (reservations plus reconciled actuals) beside the logged cost.

## 7. Stop, and teardown **[you run]**

- **Pause:** `make stop-serving YES=1`. The API is down; the disk (corpus, users) and the Elastic IP still bill. `make start-serving YES=1` to resume; the container and Postgres restart by themselves.
- **Teardown (only when told, 08 "Teardown"):** (1) back up the user tables (§5) **and copy `usage_log` and `feedback` into the repo** (`docker exec edgarqa-pg psql -U postgres -c "\copy usage_log to stdout csv header"` through SSM); (2) disable the ingestion schedule if Track I is applied; (3) `make destroy-compute CONFIRM=yes` (a `terraform destroy` of the CloudFront distribution, the instance and its Elastic IP, with Terraform's own approval prompt; it keeps the lake, budgets, IAM, ECR, SSM parameters and the security group and instance role); (4) `make status`; (5) `make cost-today` the next day; (6) confirm in the EC2 console that no Elastic IP is left allocated.
  The instance's root volume is deleted with it (the corpus is rebuildable from the lake export; the users are in the backup).

## 8. Incidents

Write the incident section yourself (M9 "You write"): what you saw, what you did, what you changed. Starting points:

| Symptom | First checks |
|---|---|
| Everything 403 | CloudFront and the box disagree on `X-Origin-Verify` (a rotation in progress, §4); `docker logs edgarqa-api` shows nothing because the middleware refuses first. |
| Everything 401 after a deploy | The pepper changed (§4) or `Authorization` is not forwarded (CloudFront origin-request policy). |
| 503 `spend_cap_reached` | `llm-spend`; the cap is `EDGARQA_API_DAILY_SPEND_CAP_USD` (default 3.00), resets at 00:00 UTC; raise it in `api.override.env` only on purpose. |
| 503 `busy` / slow | All engine instances are in use (`EDGARQA_API_ENGINE_POOL`) or more distinct questions than leaders at once; look at the `api.engine` spans. |
| `/v1/health` 503 | Postgres is down: `docker ps`, `docker logs edgarqa-pg`. |
| Deploy "no running serving box" | `make start-serving YES=1`. |
| Deploy fails, "still the placeholder" | §1.2. |
| 502/504 from CloudFront | The container is down or the answer took over 60 s: `docker ps`, `docker logs`. |
