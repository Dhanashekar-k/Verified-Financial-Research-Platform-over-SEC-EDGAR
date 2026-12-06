# Sprint C, part 2a: ship it (2026-12-06)

Merge, plan, deploy, rollback test, invite codes. No gold write, no engine, retrieval or prompt change, no default
changed (verifier, tau and scope stay as they were; those are part 2b). Every number names its file.

## Where it is

- **URL:** https://d32m8s2vnowo3s.cloudfront.net (CloudFront in front of the box; `/v1/health` answers `status ok`,
  `engine real`, `version 0.1.0`, `corpus_version 1`).
- **Release:** tag `v0.1.0` on `6b5b782`, image `edgarqa-api:6b5b78287a47`, serving on the box as `current`.
- **Box:** `i-03c13a20998728a50` (m7i-flex.large, us-east-2) **running, left on** as asked. EC2 `LaunchTime`
  2026-12-06T04:26:45Z. Dollars NOT MEASURED (`docs/review/box_sessions.json`).
- **Applies:** three (ingestion stage 1, ingestion stage 2 with the image tag, the OIDC trust fix below). All run by Shekar.

## Release and deploy

| run | what | result |
|---|---|---|
| 47610308327, first attempt | `v0.1.0` push | failed at "Assume the deploy role (OIDC)" |
| 47610308327, rerun after apply 3 | same tag, same commit | success, 3m0s (GitHub's figure), public URL check passed |

**OIDC finding.** The repository uses GitHub's immutable subject claim, so its tokens carry
`repo:<owner>@<id>/<name>@<id>:ref:...`; the role trusted only `repo:<owner>/<name>:ref:...`. Fixed in Terraform
(`56239b8`, new variable `oidc_subject_prefix`, set in the gitignored `terraform.tfvars`; a mocked `terraform test`
pins both forms, 2 of 2). When a prefix is set only that prefix is trusted, so the rename-takeover protection of the
immutable claim stays. Plan was 0 add, 1 change, 0 destroy. A module-level lock file I committed by mistake was
removed (`82f2b58`) and module lock files are now ignored.

## Bad deploy and rollback

`gh workflow run deploy.yml --ref v0.1.0 -f intentional_bad_deploy=true`, run 47612385075
(`eval/results/sprint_c_part2a/bad_deploy_2026-12-06.json`).

- Image `6b5b78287a47-bad` refused to start ("intentional bad deploy: refusing to start"), `deploy.sh` logged
  "release 6b5b78287a47-bad failed its health check", "rolling back to 6b5b78287a47", "rolled back to 6b5b78287a47";
  the workflow passed ("failed its health check and rolled back, as intended").
- **Timing:** workflow 118 s (created 05:17:57Z, updated 05:19:55Z). The box's container was down for the health-check
  window: 150 probes of `/v1/health` through CloudFront every 2 s, 122 answered 200 and 28 answered 504, all 28 between
  45 s and 104 s after the dispatch, **about 62 s of outage** (a 2 s probe grid, so plus or minus 2 s).
- After: `current` is `6b5b78287a47`, container up, health `ok`. The rollback restored the previous release; the box
  has no older release than `v0.1.0` (`previous` is empty), so "previous" here is the same good release redeployed.
  A rollback of a first release to an older one has NOT been exercised (there is none).
- `make rollback YES=1` was not needed and not run.

## Smoke tests through CloudFront

Five asks with a redeemed smoke key (`eval/results/sprint_c_part2a/smoke_2026-12-06.json`; no key or code in the file).
Total `usage.cost_usd` of the five: **$0.1227** of the $0.50 allowed (the 2 extra smoke invite redemptions, the chunk
fetches and the cached repeat cost nothing).

| case | question | route | outcome |
|---|---|---|---|
| cross-company ratio | Microsoft revenue / Apple revenue, FY2023 | numeric | 0.55x from $211.9B and $383.3B, 3 claims, fiscal-year-end caveat shown; 7.9 s, $0.0184 |
| trend | Apple revenue, FY2020 to FY2023 | numeric | "increased by $108.8 billion", 1 claim; caveat says only the absolute change is available (no percentage); 4.6 s, $0.0034 |
| text, reranker | Nvidia export-control risks | narrative | 9 claims, chunk citations from the 10-K risk factors, caveat "Read from the filing text, not from XBRL"; 24.5 s, $0.0607 |
| labelled text fallback | Apple employees at end of FY2023 | narrative | ~161,000 full-time equivalent employees, caveat "read from the filing text, not from XBRL"; 8.3 s, $0.0402 |
| refusal | Tesla stock price next year | out_of_scope | refused ("outside what SEC filings can answer"), 1 LLM call, $0.00007 |

- **Citation click-through:** `GET /v1/facts/{id}` returned the Microsoft revenue fact (value 211,915,000,000, FY2023,
  10-K, SEC index URL); `GET /v1/chunks/{id}` returned the Nvidia and the Apple chunk (company, form, fiscal year,
  section, text, source URL); the Nvidia citation's quote occurs verbatim in the chunk text it points to.
- **Repeat ask:** the Nvidia question again returned `cached: true`, cost 0.
- **Reranker:** the engine retrieval span for the Nvidia ask took 5.25 s (retrieval stage 4.4 s in `latency_ms`), and the
  reranker loaded offline from `data/models/rerankers` and scored a relevant passage above an irrelevant one
  (2.388 vs -11.314, first call 1.32 s). The trace has no per-rerank span, so "this ask used the reranker" is read
  from the retrieval time plus that direct check, not from a span (NOT MEASURED as a span).
- The verifier is off (default unchanged), so `verification` is `null` in every response.

## Invite codes

Ten codes (`tester-01` to `tester-10`, 14 days, expire 2026-12-20, 1 use each) were created on the box with
`python -m app.api.ops invites` and **printed in the session, not sent**. They are shown once and only hashes are stored,
so they are not in this repo. Two more one-day codes (`smoke`, `smoke-2`) were used for the smoke test; their keys are
revoked. The ten testers' codes are all unused (`invite_codes.uses` 0 of 1 each). `make invite-codes` itself was not used
because it needs `EDGARQA_API_PEPPER` locally; the runbook's box command does the same thing.

## Ingestion (M10): schedule and first run

- State machine `edgarqa-ingest-daily`, daily schedule `cron(0 6 * * ? *)` UTC (ENABLED), hourly probe `rate(1 hour)`
  (ENABLED), SNS topic with the email subscription **PendingConfirmation**, ECR `edgarqa-ingest` image `c5dc698d088d`.
- **The first run fired at 06:00:14Z and FAILED after 3 seconds** (execution `846b14f9-e0e4-4f58-a935-a938923ccc1d`,
  error `KeyError: 'reference/tracked_ciks.csv'` in `discover`). Cause: runbook M10 section 4 step 1 (upload
  `data/targets/tracked_ciks.csv`, 500 rows, to `s3://edgarqa-lake-019593222039/reference/`) was never done.
  `reference/` holds only `company_tickers_2026-11-17.json` and `sp500_2026-11-17.csv`. I did not upload it: it is a
  mutating AWS call and you did not ask for it.
- **A second problem will follow it.** The hourly probe's SEC requests from the Lambda all got `403 Forbidden`
  (4 of 4 logged requests for the daily index, 04:41Z to 05:41Z). The same `sec_client` with the same user agent
  from this laptop got `200` and 321,483 bytes for the index of 2026-12-04. So the refusal is specific to the Lambda
  side; whether it is SEC refusing AWS egress IPs or something about the Lambda's request is NOT MEASURED. Uploading the
  CSV alone will therefore probably still fail at the index fetch. A NAT gateway is on the do-not-add list; the
  options (run discover from the box, a different egress, or accept manual runs) need your decision and an ADR.
- Nothing started by hand, per the instruction. Because the first run was 3 s, the "status after 06:15" is final:
  FAILED (checked at 06:04Z; no later execution exists before the next 06:00 slot).
- `s3://.../backups/` is empty (nothing to protect from the new 7-day lifecycle rule). No nightly dump has run
  yet there, so the rolling backup is NOT MEASURED.

## Other items

- `make ingest-image` ECR login fixed to use exported credentials (`6b5b782`, test `tests/unit/ingest/test_ingest_image_script.py`).
- Reranker synced to `s3://edgarqa-lake-019593222039/artifacts/models/rerankers/` (9 objects, 91,709,940 bytes; only
  `snapshots/`, `refs/`, metadata, no duplicate blobs).
- Step 4: no route accepts user documents or uploads; `tenant_id` is non-null on 0 of 1,081,461 chunks. Still no tenant
  filter on either retrieval path (open, from ADR-091).
- Cost estimates for always-on items are list prices and NOT MEASURED (about $0.13/day new items; box about $0.096/hour).

## For you

1. Upload the tracked CIKs (mutating, so yours to run or to ask me):
   `aws s3 cp data/targets/tracked_ciks.csv s3://edgarqa-lake-019593222039/reference/tracked_ciks.csv`
2. Decide the SEC 403 from the Lambda (above) before the next 06:00 slot, or the daily run will fail again.
3. Click the SNS confirmation email.
4. No Terraform change is outstanding.
