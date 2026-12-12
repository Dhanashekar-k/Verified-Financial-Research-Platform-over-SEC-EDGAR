# Cloud inventory, December 2026 (TEMPLATE: the owner fills this in)

**Status: not run.** P1-B00.3 wrote the script; it was not executed and no AWS call was made. Every field below says `NOT FILLED` until the owner runs `planning/v2/tools/cloud_inventory.sh` (profile `edgarqa`, read-only calls only) and copies the figures from its output folder (`planning/v2/inventory_out/<stamp>/`). A figure that cannot be read from the output stays `NOT MEASURED`; nothing here is estimated.

Run date (UTC): `NOT FILLED` · Account: `019593222039` (from `CLAUDE.md`; confirm with `00_identity.json`) · Region: `us-east-2`; Cost Explorer, Budgets and Free Tier calls use `us-east-1`.

## 1. Account plan and credits

| Field | Value | Source (output file or console page) |
|---|---|---|
| Plan type (free / paid) | NOT FILLED | `01_plan_state.json` |
| Plan end date | NOT FILLED | `01_plan_state.json` |
| Credit balance (USD) | NOT FILLED | console Billing > Credits (the API may not return it) |
| Credit expiry date | NOT FILLED | console Billing > Credits |
| Services the credits are eligible for | NOT FILLED | console Billing > Credits; `01_free_tier_usage.json` |
| Free-tier usage worth noting (EC2 hours, RDS, S3) | NOT FILLED | `01_free_tier_usage.json` |

## 2. Cost by service, last 60 days

| Service | Month 1 | Month 2 | 60-day total | Billed or credit-zeroed |
|---|---|---|---|---|
| NOT FILLED | | | | |

Source: `02_cost_by_service_60d.json` (credits zero the dollar field in this account, `CLAUDE.md`) and `02_cost_by_service_60d_no_credit.json` (the same period with credits and refunds filtered out). Dollar cost of the whole project stays `NOT MEASURED` until the second file is read; state here which of the two a figure comes from.

## 3. Compute and storage

| Resource | What the output shows | Still billing? (owner's call) | Source |
|---|---|---|---|
| EC2 instances (serving box `edgarqa-serving-box`): id, type, state | NOT FILLED | NOT FILLED | `10_ec2_instances.json` |
| EBS volumes: id, size, attached or not | NOT FILLED | NOT FILLED | `11_ec2_volumes.json` |
| Elastic IPs: address, associated or not | NOT FILLED | NOT FILLED | `12_ec2_addresses.json` |
| EBS snapshots: id, size, date (a **serving-data snapshot** here would take restore path A) | NOT FILLED | NOT FILLED | `13_ec2_snapshots.json` |
| ECR repositories: name, image count | NOT FILLED | NOT FILLED | `40_ecr_repositories.json` |

## 4. Databases

| Resource | What the output shows | Source |
|---|---|---|
| RDS / Aurora clusters (the console-created Serverless v2 cluster `database-1`): status, engine, min and max capacity | NOT FILLED | `20_rds_clusters.json` |
| RDS instances | NOT FILLED | `21_rds_instances.json` |

**Decision on Aurora `database-1`** (owner only; the project's own notes say it is not managed by Terraform, was stopped, and restarts itself after 7 days and then bills): `NOT DECIDED`. Options to record: keep (why, what it costs per month), snapshot then delete, delete. Date and who decided: `NOT FILLED`.

## 5. S3

| Bucket | Objects | Total size | Largest prefixes | Source |
|---|---|---|---|---|
| `edgarqa-lake-019593222039` (lake, serving exports, backups, models) | NOT FILLED | NOT FILLED | NOT FILLED | `31_s3_*_summary.txt`, `32_s3_*_prefixes.txt` |
| `project-1-financial-report-terraform` (Terraform state) | NOT FILLED | NOT FILLED | NOT FILLED | same |
| Any other bucket the script found | NOT FILLED | NOT FILLED | NOT FILLED | `30_s3_project_buckets.txt` |

Look in particular for `exports/serving/` (a versioned Parquet export is what `make load VERSION=<n>` reads, restore path A) and `backups/`.

## 6. Budgets and organization

| Field | Value | Source |
|---|---|---|
| Budgets: name, limit, actual, forecast | NOT FILLED | `50_budgets.json` |
| Organization membership (management account id, feature set, SCPs known to apply: EMR Serverless is denied) | NOT FILLED | `51_organization.json` (a denial is expected for a member account and is itself a finding) |

## 7. Calls that failed or were refused

Copy `errors.txt` here. An SCP denial is a result, not an error to fix: `NOT FILLED`.

## 8. Findings for the owner

Anything still billing that should not be, with the monthly figure and the one command or console action that would stop it (the owner runs it; none was run): `NOT FILLED`.
