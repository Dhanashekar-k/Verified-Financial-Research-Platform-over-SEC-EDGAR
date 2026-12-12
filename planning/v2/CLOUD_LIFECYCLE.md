> **Shared document — duplicated copy.** This file describes BOTH Project 1 and Project 2. An identical copy lives in the other project folder. If you edit it, edit both copies or they will diverge. Source of record: `Final_Approved_B/`.

# 09 — Cloud Resource Lifecycle: when to create, keep and destroy

Amendment B-1.1 · written 2026-12-11 after the owner's decision on accounts · planning only: **nothing was created, started, stopped or destroyed, and no AWS command was run.** This file is the authority for resource lifecycle; where it differs from file 04 section 2 on the account's plan and timing, this file wins.

**Labels.** [Certain] / [Likely] / [Unclear] / [Guessing]. `[V]` = read in a repository's Terraform or Makefile on 2026-12-11. `[E]` = Makefile target exists, not executed.

---

## 1. What the owner decided, and what follows

| Decision (2026-12-11) | Consequence |
|---|---|
| Cloud work moves to an AWS account **without Free-plan restrictions** (a paid-plan account), with about **$200** of starter credits | Instance-type limits and the six-month plan clock stop driving the schedule. A paid plan **bills the card** once credits are used or lapse; nothing shuts off by itself. Lifecycle discipline replaces the plan's safety net |
| The **old account** (`019593222039`, Free plan, about **$150**) is a separate pool | It still holds everything V1 built (section 3). It keeps its own clock: about six months from opening. It must be emptied on purpose before then |
| "$200 is more than enough to deploy and record a video" | [Likely] true with room to spare: every planned cloud run in both projects totals $42 / $71 / $103 (low / base / high, `cloud_cost_B.csv`). The money is lost to **leftovers**, not to runs (section 7) |

Not verified by me: the new account's credit amount and expiry; whether a second account for the same person qualifies for new-customer credits [Unclear, check at sign-up]; its starting vCPU quota; the old account's real state. Tasks `VT-16`, `VT-17`, `VT-19`, `VT-25`, `VT-26`.

If you upgrade the old account in place instead of opening a new one, skip section 5 (migration); every other rule here still applies.

## 2. Seven rules

1. **Every resource has a class** (section 3). A resource with no class is a leftover and is destroyed.
2. **Create late.** Nothing is created before the batch that uses it has passed its local gate (`G6`, `J7`). The new account itself is opened about two weeks before its first session, not today: its credits start ageing the day it is opened.
3. **Sessions end the same day.** An EKS cluster never survives the night. The session clock is set before `cloud-up`.
4. **Windows end with a destroy, not a stop**, unless the next window on that resource starts within 14 days.
5. **Back up before destroy.** The Project 1 box's disk is the only copy of tenants, keys, usage and feedback `[V: Makefile destroy-compute note]`.
6. **Verify twice.** Run the residual check at the end of the window and again the next day, because billing data lags.
7. **The owner runs every create and destroy.** AI tools prepare plans and checklists; they do not apply, start, stop or destroy.

## 3. Resource register

Built from the Terraform and Makefiles in both repositories `[V]`. "Idle cost" is what the resource costs while it exists and does nothing.

### 3.1 Project 1 (`infra/terraform/envs/dev`)

| Resource (module) | Class | Create | Keep | Destroy | How | Idle cost |
|---|---|---|---|---|---|---|
| Serving box: EC2 instance, 60 GB disk, Elastic IP (`serving_db`) + CloudFront distribution (`cdn`) | **Parked** | Start of each access window (`P1-A0`, `P1-A1`, `P1-A2`) and of the cloud run (`P1-C1`) | Only while a window is open; stopped overnight is fine inside a window | End of the window, same day, after backup | Create: `serving_db_enabled = true` in `terraform.tfvars` `[V]` → `make tf-plan` → `make tf-apply` `[E]` → load data → `make deploy TAG=… YES=1` `[E]`. Pause: `make stop-serving YES=1` `[E]`. Destroy: backup, then `make destroy-compute CONFIRM=yes` `[E]` | Running ≈ $2.70 a day; stopped ≈ $0.28 a day (disk + address); destroyed $0 |
| Second app box, CloudWatch log groups, alarms, dashboard (new in `P1-B10`) | **Window** | `P1-C1` | Through `P1-C4` only (2.5–5 days) | End of `P1-C4` | Terraform flag off → `make tf-plan` / `make tf-apply`; log groups deleted | ≈ $2.70 a day while it exists |
| Daily ingestion: scheduler (06:00 UTC) and hourly probe, Lambda, Step Functions, 4 queues, 2 alarms (`ingest`) | **Decide once** | Exists if the image tag is set `[V: it is]`; schedule defaults to ENABLED `[V]` | Keep ENABLED only while a box exists to receive its deltas **and** freshness is being shown | Set DISABLED whenever the box is stopped for more than a day or destroyed; otherwise deltas pile into the dead-letter queue and its alarm fires | `ingest_schedule_state = "DISABLED"` in `terraform.tfvars` `[V]` → plan → apply. The hourly probe has its own state variable in the module `[V]`; check whether the environment exposes it | Cents a day, but it changes the corpus under an evaluation and writes to the lake every day |
| Lake: 2 S3 buckets, Glue catalog databases, Athena workgroup, Glue jobs (`lake`, `glue`, `athena`) | **Decide once** | Exists | Until the serving snapshot is safely copied out and the owner has decided whether the lake itself is needed again | With the old account's retirement (section 5), or keep by upgrading that account | No make target destroys the lake (`destroy-all` is a stub `[V]`); deletion is a deliberate console or Terraform act by the owner | Storage only: size unknown until `VT-19` |
| Smoke database `corpus_smoke` (`smoke_databases` in tfvars) | **Leftover** | — | — | Now (remove from tfvars, plan, apply) | The tfvars comment says to remove it when no smoke run is in progress `[V]` | ≈ $0 |
| ECR repositories with lifecycle policies (`ecr`, `app_registry`, `ingest`) | **Keep** | Exists | Whole program | Retirement | — | Cents to a few dollars a month by image size |
| Budgets, anomaly monitor, cost-allocation tag (`budgets`, `cost_guardrails`) | **Keep** | Exists; recreate first in any new account | Whole program | Never | Terraform | $0 |
| IAM roles, GitHub OIDC provider, SSM parameters (`github_oidc`, `app_secrets`) | **Keep** | Exists; recreate in a new account before the first deploy | Whole program | Retirement | Terraform | $0 |
| EMR Serverless application (`emr`) | **Must not exist** | `create_emr_application = false` `[V]` | — | — | — | — |
| Aurora cluster `database-1` | **Orphan (not in Terraform)** | — | — | In `P1-B00`, after a look inside and a snapshot decision | Console; owner only | Unknown; most likely source of surprise charges |

### 3.2 Project 2 (`infra/terraform/{bootstrap,glue,sagemaker,envs/scale}`)

| Resource (root) | Class | Create | Keep | Destroy | How | Idle cost |
|---|---|---|---|---|---|---|
| EKS cluster, node group, VPC, subnets, add-ons, session ECR repository, checkpoint bucket (3-day expiry), Pod Identity (`envs/scale`) | **Session** | Morning of session A (`P2-C1`) and of session B (`P2-C5`), after kind rehearsal and preflight | Hours: 8–14 for A, 6–10 for B | **Same day**, before the session clock runs out | `make cloud-preflight` → `make cloud-up PROFILE=min12` → `make cloud-images` → `make cloud-deploy` … → `make cloud-down` → `make teardown-check STACK=scale` must say CLEAN `[E]` | ≈ $0.73 an hour, **≈ $17 a day if forgotten** |
| State bucket and two budgets (`bootstrap`) | **Keep** | Once per account: `make cloud-bootstrap` `[E]`, at least a day before session A | Whole program | After the last session and a final clean check | `teardown-check STACK=bootstrap` lists it as kept `[E]` | Cents |
| Glue stack: bucket with the warehouse, databases, jobs, Athena workgroup (`glue`) | **Decide once** (V1 evidence; V2 does not rerun it) | Exists in the old account if never torn down | Only if the cluster replayer must read the warehouse in a session (`cloud-replayer-readcheck` exists `[V]`); otherwise not needed | Before the old account is retired, or now | `make cloud-glue-down` `[E]` (destroys the warehouse; results are already in `results/`) | Storage by size; `teardown-check STACK=glue` prints the monthly figure |
| SageMaker stack: bucket (7-day expiry), role, log groups (`sagemaker`) | **Leftover unless in use** | — | — | Now, if still present | `make cloud-sagemaker-down` `[E]` | Near $0; no endpoint should exist |
| Keycloak, Kafka, Flink, Postgres, Grafana inside the cluster | **Session** | `make cloud-deploy` | Dies with the cluster | `make cloud-down` (uninstalls releases and waits for volumes to disappear before destroying `[V]`) | — | Included above |

### 3.3 Must never exist, in either account

NAT gateways · load balancers and ingress controllers that create them · RDS or Aurora · MSK · SageMaker endpoints or notebooks · a started EMR application · unattached volumes · snapshots nobody listed · unattached Elastic IPs · an EKS cluster between sessions · any resource without the project or stack tag.

## 4. Calendar: what exists when

Steps and weeks are the combined sequence in file 05 (weeks at 22 focused hours a week, base hours). "Old" = the existing Free-plan account. "New" = the unrestricted account.

| Step (week) | Batch | Account | Create | Exists during | Destroy at the end | Left afterwards |
|---|---|---|---|---|---|---|
| S0 (1) | `P1-B00`, `P2-B00` | Old | Nothing new. Start the existing box only if no snapshot exists (`P1-A0`, 3–8 h) | Box running for hours | Stop the box the same day. Remove `corpus_smoke`. Resolve `database-1`. Tear down Project 2's SageMaker stack if present. Disable ingestion if the box will stay stopped | Old: stopped box (≈ $8.45 a month), lake, registries, guardrails |
| S1–S4 (2–8) | Local batches | — | Nothing | Nothing running | — | Same as above |
| S5 (9–10) | `P1-B04` acceptance (`P1-A1`) | Old | Start the box; deploy V1.5; enable ingestion only if freshness is part of the demo | 5–10 days; stop it overnight if no session is booked the next morning | **Backup, then destroy compute.** Disable ingestion | Old: lake, registries, guardrails only |
| before S6 (≈ 10–11) | Account set-up | **New** | Open the account about two weeks before session A. Same day: budgets and anomaly alerts, request the vCPU quota (`min12` needs 12; Project 1's window needs 4), `make cloud-bootstrap` | — | — | New: state bucket, budgets (≈ $0) |
| S6 (13) | `P2-B04` session A (`P2-C1`–`C4`) | New | Morning: preflight, `cloud-up`, images, deploy | 8–14 hours, one day | **Same day:** `cloud-down`, `teardown-check` CLEAN. Next morning: check again and read the cost page | New: state bucket, budgets |
| S7 (16) | `P1-B10` (`P1-C1`–`C4`) | New | Day 1: guardrails module, registries, roles and parameters, box + CDN, load the data dump from `P1-B00`, second app box, CloudWatch | 2.5–5 days; both boxes stopped overnight unless a long run is in progress | Last day: backup if anything new is on disk, flag off for the second box and observability, **destroy compute** | New: registries, roles, parameters, guardrails (≈ $0–3 a month) |
| after S7 | Old account retirement | Old | — | — | Section 5 | Old: nothing, or only what the owner chose to keep |
| S8–S12 (17–28) | Local batches | — | Nothing | Nothing running | — | — |
| S13 (30) | `P2-B09` session B (`P2-C5`) | New | Morning of the demo | 6–10 hours | Same day, as session A | State bucket, budgets |
| S13 (31) | `P1-B11` demo (`P1-A2`) | New | Box + CDN, load data, deploy V2 | 1–3 days | Backup, destroy compute | Registries, roles, guardrails |
| End | Close-out | New | — | — | Final `teardown-check STACK=all`; delete registries' images if the repositories are public elsewhere; leave budgets | ≈ $0 |

Outside the rows marked with a window or session, **the correct amount of running infrastructure is zero.**

## 5. The old account: empty it on purpose

Its plan ends about six months after it was opened, or sooner if its credits are used up; after that there are 90 days to upgrade before the content is erased. Do not let that be how the data leaves.

| Order | Step | When |
|---|---|---|
| 1 | Inventory everything (`P1-B00` script; `make status`; `make teardown-check STACK=all` in Project 2) and record it | Week 1 |
| 2 | Dump the serving database and copy the dump off AWS (it is also what the new account's box is loaded from) | Week 1 |
| 3 | Decide the lake: (a) not needed again → record sizes and counts in `CLAIMS.md` as historical evidence and let it go; (b) needed → copy it to the new account or upgrade this account instead of retiring it | By week 10 |
| 4 | Use the existing box for the V1.5 acceptance window | Weeks 9–10 |
| 5 | Backup → `make destroy-compute CONFIRM=yes` → ingestion schedules DISABLED → Project 2 `make cloud-glue-down` if the warehouse is not needed | End of week 10 |
| 6 | Residual check that day and the next; then either close the account or leave it with nothing billable | Week 11 |

## 6. The procedure for every window and session

| When | Do | Evidence in the ledger |
|---|---|---|
| The day before | Local gate green (`G6` or `J7`). Kind rehearsal green for Project 2. Run plan written: purpose, duration, hard stop in hours and dollars. Credits and month-to-date cost read from the console. The other project has nothing running. Calendar alarm set for the hard stop | Approved run plan |
| Start | Note the time. Create with the guarded targets only | Start time; plan output |
| During | Dashboard open. At each hour boundary say aloud whether the session is on plan; if a step is stuck for 45 minutes, tear down and repeat on kind or compose instead | Notes |
| End, same day | Copy results off the cluster or box first. Backup if a disk holds anything unique. Destroy. Run the residual check until it says clean | Teardown output |
| Next morning | Residual check again. Cost by service for the last two days (`make cost-today` `[E]`). Record actual cost against the estimate | Cost line actuals |
| Weekly, five minutes | `make status` (Project 1) and `make teardown-check STACK=all` (Project 2); console: EC2, EBS, Elastic IPs, EKS, RDS, NAT, load balancers, month-to-date by service | One ledger line |

## 7. What a mistake costs

| Leftover | Per day | Per month |
|---|---|---|
| EKS `min12` cluster left up | ≈ $17 | ≈ $530 |
| Both Project 1 boxes left running | ≈ $5.40 | ≈ $164 |
| One Project 1 box left running | ≈ $2.70 | ≈ $82 |
| One Project 1 box stopped, not destroyed | ≈ $0.28 | ≈ $8.45 |
| A forgotten managed database, NAT gateway or load balancer | Not priced here; each bills by the hour whether used or not | Verify and remove in `P1-B00` |

Derived from the rates in file 04 section 9 (cluster ≈ $0.725 an hour; box ≈ $0.112 an hour; disk 60 GB and one address while stopped). [Certain] On these numbers a single forgotten cluster for twelve days spends the whole $200.

## 8. Guardrails on a paid plan

- Budgets (both repositories already define them `[V]`): on the new account set monthly actual-spend notifications at $25, $50 and $100, and keep cost anomaly detection with its daily email. **These notify; they do not stop anything, and they lag by hours.**
- The hard stops are the session clock, the scripted teardown (`cloud-down` waits for volumes to disappear before destroying `[V]`), the residual checks, and the owner.
- Tag everything (`project`, `stack`) so the residual checks can find it; `teardown-check` already treats an untagged resource as a problem `[V]`.
- Keep `m7i-flex.large` and the `min12` profile even though larger types become available. A larger profile (for example three brokers to show broker-failure tolerance) is an owner choice with its own run plan, not a default.
- Do not enrol either account in an Organization while it holds starter credits.

## 9. Changes this makes elsewhere in the package

| Where | Was | Now |
|---|---|---|
| File 04 section 2 | Cloud batches scheduled early because the Free plan ends | The schedule is unchanged, but the reason is early evidence, not the plan's end. The old account's clock now governs only its retirement (section 5) |
| File 04 section 3.2 | MSK rejected because unavailable | Still rejected for this cycle: the Strimzi charts exist and the drills test mechanisms a managed service would hide; availability is no longer the reason |
| File 08 `OD-3` | Open | **Answered:** unrestricted (paid-plan) account with about $200; old account separate (`BD-18`) |
| File 08 `OD-7` | Keep or park the Project 1 box | **Answered by rule 4:** destroy between windows unless the next one is within 14 days |
| Idle cost lines C-P1-R1, C-P1-R2 | Assumed the stopped box is kept for months | Under this file they apply only inside windows; expected idle cost between windows is storage and registries only |
