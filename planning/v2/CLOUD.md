> **Shared document — duplicated copy.** This file describes BOTH Project 1 and Project 2. An identical copy lives in the other project folder. If you edit it, edit both copies or they will diverge. Source of record: `Final_Approved_B/`.

# 04 — Cloud Deployment, Cost and Operations

Amended Scenario B · written 2026-12-11 · planning only: **nothing was provisioned, started, called or changed in this session.** Every figure is an estimate built from the formulas shown; none is a quote or a guarantee. All totals come from `cloud_cost_B.csv`.

**Labels.** [Certain] / [Likely] / [Unclear] / [Guessing]. `[V]` = read in a repository on 2026-12-11.

---

## 1. Position

- The shared budget is **$150 of cloud credits across both projects, applied once**. It is not a cap and not a target: the plan neither optimises for zero cloud spend nor tries to use the credits up.
- Before any estimate of coverage is relied on, the owner confirms the credits' **provider, balance, expiry, eligible services and existing resources** (`VT-16`, `VT-17`, `VT-19`, `VT-20`). I could not see the billing console; everything about coverage below is conditional on that check.
- Small changes are developed and tested locally or by replay. The cloud is used for integrated workloads at designated gates only: three access windows and one controlled run for Project 1, two cluster sessions for Project 2.
- No enormous data workload is rerun. No new lake, Glue, SageMaker or EMR job is planned.
- More infrastructure is not treated as more enterprise readiness. Each cloud element below exists because a named experiment needs it.

## 2. Account facts that constrain the schedule

**Amended 2026-12-11 (B-1.1).** The owner has decided to run cloud work in an unrestricted (paid-plan) account with about $200 of starter credits, separate from the old account's $150. The facts below still describe the **old** account. When to create, keep and destroy every resource, in which account, is now governed by `09_CLOUD_RESOURCE_LIFECYCLE.md`, which wins where the two differ.

| Fact | Status | Consequence |
|---|---|---|
| Both projects deploy to **one AWS account** in `us-east-2`, sharing a 16-vCPU quota | *verified* in Project 2's Terraform comments and Project 1's `CLAUDE.md` | Cloud windows of the two projects must not overlap: Project 2's `min12` profile uses 12 vCPU, Project 1's load window uses 4 |
| The account is on the AWS **Free plan**; allowed instance types are `m7i-flex.large`, `c7i-flex.large` and smaller; EMR and MSK are unavailable | *verified* in both `CLAUDE.md` files; an `m7i.large` request was refused on 2026-11-22 (Project 1 ADR-034, quoted in Terraform) | Sizing below uses only `m7i-flex.large`. MSK is not an option on this account |
| A Free-plan account ends six months after it was opened or when its credits run out, whichever comes first, with 90 days to upgrade afterwards; credits expire twelve months after opening; upgrading to a paid plan keeps unused credits until that date. Enrolling the account in AWS Organizations or Control Tower forces an upgrade and forfeits the credits | AWS Free Tier Terms, billing documentation and the AWS news post on the plan, read 2026-12-11. One version of the FAQ page gives six months for credit expiry, so the dates must be read from the console's Credits page [Likely] | If the account was opened in November 2026, the plan ends around **May 2027**. Cloud batches are therefore scheduled early (`P2-B04` near week 13 and `P1-B10` near week 16 at 22 hours a week). Anything later needs an upgrade to a paid plan, which is an owner decision (`OD-3`) |
| If the $150 are this account's own Free Tier credits [Guessing], every charge draws them down, **including idle storage and the Elastic IP**, and exhausting them ends the Free plan | Follows from the terms above; whether these are the credits in question is `VT-16` | Idle cost is then a schedule risk and not only a cost: park the Project 1 box between windows (section 7.4) or upgrade deliberately. Do not join an Organization |
| Project 1's notes mention an organization-level policy that denies EMR, and an Aurora cluster `database-1` whose cost was never measured | *verified* as notes in `CLAUDE.md`; current state unknown. An account that had really joined an Organization would no longer be on the Free plan, so one of the two notes is out of date | Check plan type, organization membership and the Aurora cluster in `P1-B00` before anything else; a forgotten database is the most likely source of surprise charges |
| Existing guardrails: AWS Budgets notifications at $20, $50 and $80 of actual monthly spend, and Cost Anomaly Detection with a daily email | *verified* in `infra/terraform/modules/budgets`, `cost_guardrails` | These notify. **They do not stop anything**, and cost data lags by hours. The hard stops are the session clock, scripted teardown and the owner |

## 3. Selected architecture, alternatives, and what each choice costs in evidence

### 3.1 Project 1

| Concern | Selected for B | Status | Why | Alternative considered | Why not now; what evidence is lost; revisit when |
|---|---|---|---|---|---|
| Compute | One EC2 `m7i-flex.large` running API, worker and Postgres; **a second one as app tier during the load window only** | Retained + new (window) | It exists, deploys by tag with rollback, and the workload is bound by the model provider, not by container orchestration | ECS on Fargate behind a load balancer | Repository rule forbids load balancers and new services without an ADR; Fargate availability on the Free plan is unverified; adds about $0.09 an hour of task and balancer cost for no measured need. **Lost:** rolling deploys across tasks, target-group health checks, task autoscaling. Revisit if the load ladder shows the app tier, not the provider, is the limit |
| Edge | CloudFront in front of the box, origin-verify header | Retained | Works; TLS and caching already there | Load balancer + certificate | As above |
| Run execution | Postgres-backed queue (`FOR UPDATE SKIP LOCKED`, leases) and a worker container; asynchronous `/v2/runs` | New | Research runs exceed the 60-second origin timeout; one store keeps state change and queue claim in one transaction | SQS + separate workers; Redis queue | A second system to operate for tens of runs. **Lost:** managed dead-letter queues and visibility timeouts as a talking point. Revisit at sustained backlog or more than one region |
| State and cache | Postgres | Retained | Already holds cache, limits, spend (ADR-070) | Redis; RDS | Redis is unused today by decision; RDS adds a second always-on bill. **Lost:** managed backups and failover evidence |
| Model inference | Anthropic API as today, with a **model-tier fallback** on overload and rate-limit responses; a **Bedrock adapter only if** account access and credit eligibility are confirmed | Retained + new + conditional | The client, cassettes and prices exist; fallback addresses the 20% live error rate | Bedrock as primary | Access under the organization policy and whether these credits cover third-party models are unknown (`VT-16`, `VT-18`). **Lost if skipped:** cross-provider failover evidence. A router product is not needed for two tiers |
| Observability | OpenTelemetry spans to Jaeger locally (existing); in the cloud window: CloudWatch logs, about ten metrics, four alarms, one dashboard | Retained + new (window) | The drills need alarms and a dashboard to show; logs are deleted or expire after 7 days | X-Ray; managed Grafana | More services for the same evidence |
| Identity | API keys with tenant scoping (existing); isolation property tests | Retained | Identity depth is Project 2's job; duplicating an OIDC stack here adds hours without a new competency | OIDC here too | **Lost:** nothing that Project 2 does not show |
| Secrets, network | SSM parameters; security group admits only the CDN prefix list and the peer box; **no NAT gateway**; SSM for access | Retained | Already built this way | Private subnets + NAT | A NAT gateway bills by the hour and per gigabyte for no benefit here |

### 3.2 Project 2

| Concern | Selected for B | Status | Why | Alternative considered | Why not now; what evidence is lost; revisit when |
|---|---|---|---|---|---|
| Orchestration | EKS, one managed node group, profile `min12` (6 × `m7i-flex.large`) | Retained | Terraform, Helm charts, guarded targets, a kind rehearsal and a teardown check exist and passed once | kind only | $0, but **lost:** a managed control plane, real node termination, Pod Identity, volume-backed state |
| Kafka | Strimzi on EKS (one broker, replication factor 1 in `min12`) | Retained | Works within the quota | Amazon MSK | **Not available on this account** (*verified*). Three brokers would need a larger profile. **Lost:** broker-failure tolerance evidence; stated as a limit |
| Stream processing | Flink Kubernetes operator | Retained | Checkpoints, savepoints and restarts are under the project's control and are what the drills exercise | Managed Service for Apache Flink | Hides exactly the mechanisms being tested; availability on the Free plan unverified |
| Schema registry | Existing registry chart | Retained | Present | Glue Schema Registry | No added evidence |
| Observability | Prometheus and Grafana (existing chart), lag exporter, new dashboards and alert rules | Retained + new | Stage latency, watermark lag, residual | CloudWatch Container Insights | Extra cost per metric; same evidence |
| Identity | Keycloak chart in-cluster; API verifies tokens; Pod Identity for AWS access | New + retained | The same provider locally, on kind and on EKS | Amazon Cognito | Would change the provider between local and cloud for no gain. **Lost:** a managed identity service on the resume |
| Scaling | Scorer replicas stepped by hand at 1, 2, 4 during the ladder | New | Shows where the limit is and what scaling changes | Event-driven autoscaling on consumer lag | Optional stretch: about 3–5 hours, no extra cloud cost; add only if session A finishes early |
| Fault injection | Scripted pod kills, one node termination, a broker pod restart, one long outage | New | Covers the faults the design claims to survive | AWS Fault Injection Service | The scripted faults give the same evidence; FIS adds a service to learn and per-action charges |
| Exposure | Port-forward only; no public endpoint | Retained | No ingress, no load balancer, no certificate to leave behind | Ingress + load balancer | Residual-charge risk for no evidence gain |

## 4. Where work runs

| Tier | Project 1 | Project 2 | Paid? |
|---|---|---|---|
| Unit, property and contract tests | Laptop, model calls stubbed or replayed | Laptop | No |
| Integrated local batch gate | docker-compose: Postgres, API, worker, Jaeger; cassettes | compose: Redpanda, Flink, connectors, Postgres, Keycloak, Grafana | Model calls only when recording |
| Rehearsal | The same k6 scripts and drills at small scale on compose | kind cluster with the same charts | No |
| Cloud smoke and acceptance | Box windows (`P1-A0`, `P1-A1`, `P1-A2`) | First 90 minutes of each EKS session | Yes |
| Purposeful cloud benchmark and failure exercises | `P1-C1` to `P1-C4` | `P2-C1` to `P2-C5` | Yes |
| Teardown and residual check | After every window | After every session | No |

Rule: no cloud run before the same workload has passed locally and the run's cost and cleanup plan are approved in writing (gates `G6`, `J7`).

## 5. Cloud runs

Each run needs the owner's approval in the session that starts it.

| Run | Batch | Purpose | Prerequisites | Workload and duration | Configuration | Monitoring | Success / failure | Artifacts | Estimate | Hard stop |
|---|---|---|---|---|---|---|---|---|---|---|
| P1-A0 | P1-B00 | Dump serving data for local replay | Inventory done; no local snapshot | Box up 3–8 h | Existing box | Console | Row counts match | Dump checksum | C-P1-01 | 8 h |
| P1-A1 | P1-B04 | Acceptance sessions on V1.5 | Regression limits pass locally; release tagged | 5–8 participants, 100–300 questions, box up 5–10 days | Existing box, V1.5 | Usage and latency reports; error rate | Sessions complete; errors logged with cause | Session sheets; usage file | C-P1-06, C-P1-07 | 10 days; model spend $5 |
| P1-C1 | P1-B10 | Deployed smoke of API + worker on two tiers | `G6`; Terraform plan reviewed | 20 asks, 5 runs; 2 h | App box + database box | CloudWatch dashboard | All complete; alarms silent | Smoke log | in C-P1-13 | 2 h |
| P1-C2 | P1-B10 | Uncached load ladder and research concurrency | P1-C1 passed | `/v1/ask` at 0.2, 0.5, 1, 2 requests a second × 10 min (about 2,200 requests); research runs at 1, 2, 4, 8 concurrent × about 10 min (150–250 runs) | Unique questions; cache bypassed | Latency by stage, error classes, CPU, connections, queue wait | Table produced; a rung aborts above 20% errors for 2 minutes | k6 summaries; ladder table | C-P1-15 | Model spend $50 |
| P1-C3 | P1-B10 | Recovery drills | P1-C2 done | 10 worker kills, 3 database restarts, 10 injected provider failures, 1 bad deploy | As above | Step log; alarms | 0 duplicate answers; 0 lost steps; ≥ 9 of 10 resumed | Drill table; recordings | in C-P1-13 | 6 h |
| P1-C4 | P1-B10 | Isolation tests and teardown | Drills done | 1 h | — | — | Isolation tests pass; second box destroyed; first stopped | Teardown checklist; next-day cost | in C-P1-13, C-P1-14 | Window total 120 h |
| P1-A2 | P1-B11 | Retest, demo, one confirmation rung for `/v2/ask` | Release candidate tagged | 1–3 days | Existing box, V2 | As P1-A1 | Demo recorded | Demo file | C-P1-16, C-P1-17 | 3 days |
| P2-C1 | P2-B04 | Cluster smoke and identity controls | `J7`; kind rehearsal green at the same commit | 1.5 h | `min12`; Keycloak chart | Grafana | Pipeline flows; 12 of 12 controls fail correctly | Session JSON | in C-P2-01 | 2 h |
| P2-C2 | P2-B04 | Latency with stage timestamps | P2-C1 | One replay, about 1.5 h; node clock offsets recorded | `min12` | Stage-latency dashboard | Fit reported against prediction | Latency table | in C-P2-01 | — |
| P2-C3 | P2-B04 | End-to-end throughput with scaling | P2-C2 | 3,000, 6,000, 10,000 messages a second × scorer replicas 1, 2, 4; about 10 min a cell | `min12` | Lag per stage | Table produced; limiting stage named | Throughput table | in C-P2-01 | 3 h |
| P2-C4 | P2-B04 | Failure and recovery drills | P2-C3 | 11 drills (two each of five fault types, one long outage); about 3 h | `min12` | Recovery time; accounting | Residual zero or located after each | Drill table | in C-P2-01, C-P2-02 | Session total 14 h or $14 |
| P2-C5 | P2-B09 | End-to-end demonstration with identity | `J7`; release candidate | 6–10 h | `min12` | All dashboards | Demo recorded; teardown clean | Demo file; teardown output | C-P2-08 | 10 h or $11 |

One repeat of session A is budgeted as contingency (C-P2-03).

## 6. Infrastructure, access and cleanup

| Topic | Project 1 | Project 2 |
|---|---|---|
| Infrastructure as code | Terraform under `infra/terraform/` `[V]`; new modules for the app box and observability carry an on/off flag | Terraform `envs/scale` and Helm `releases.yaml` `[V]`; only `make cloud-*` targets, never raw commands (repository rule) |
| Who applies | The owner, from a reviewed saved plan (`make tf-plan`, `make tf-apply`) | The owner (`make cloud-up`, `cloud-deploy`, `cloud-down`) |
| IAM | Instance role with SSM and the parameters it needs; GitHub OIDC role for deploys `[V]`; CloudWatch write for the window | Pod Identity associations per service `[V]`; no static keys in pods |
| Secrets | SSM parameters → environment file at deploy `[V]`; the API key variable is `EDGARQA_ANTHROPIC_API_KEY` | Kubernetes secrets from the Makefile flow; the app key is `AML_ANTHROPIC_API_KEY`; AI tools never read `.env` or `~/.aws` (repository rule) |
| Network | Security group: CDN prefix list and the peer box only; no NAT; access by SSM | Public subnets without NAT, S3 gateway endpoint `[V]`; port-forward for access; no ingress |
| Data | Public SEC data and synthetic test tenants only | Synthetic transactions only; bounded dataset; no real bank data, ever |
| Logs | CloudWatch groups with 7-day retention, deleted at teardown | In-cluster; gone with the cluster; results copied to `results/V2/` first |
| Rollback | `make rollback` (previous image over SSM) `[E]` | `make cloud-down`; redeploy previous chart values |
| Lifecycle | Second box destroyed after `P1-C4`; first box stopped after every window | Cluster destroyed at the end of every session, same day |

**Residual-charge checklist (run after every window or session, and again the next day).**

| Item | Project 1 | Project 2 |
|---|---|---|
| Running or stopped instances; unattached volumes; snapshots | `aws ec2 describe-instances`, `describe-volumes`, `describe-snapshots` | `make teardown-check STACK=scale` `[E]` must print clean |
| Elastic IPs and public IPv4 addresses | One Elastic IP is expected while the box exists; none else | None |
| Load balancers, NAT gateways | None should ever exist | None should ever exist (no ingress, no NAT) |
| Managed clusters and databases | No RDS or Aurora (`database-1` resolved in `P1-B00`) | No EKS cluster between sessions |
| Log groups, metrics, alarms | Window log groups deleted | — |
| Registries and buckets | ECR images pruned to the last three tags; lake size recorded | ECR pruned; state bucket and any Glue warehouse recorded |
| Cost Explorer by service for the last two days | `make cost-today` `[E]` | Same account view |

## 7. Cost model

### 7.1 Line items

Formula for every row: units × duration × rate, as written in the row. "Credit-eligible: likely" means an AWS usage charge that promotional credits usually cover; whether **these** credits cover it is `VT-16`. Model API charges are billed by the model provider and are not AWS charges.

| ID | Batch | Category | Item | Formula or basis | Low | Base | High | Credit-eligible | Recurrence |
|---|---|---|---|---|---|---|---|---|---|
| C-P1-01 | P1-B00 | cloud | Serving box started to dump facts for the local restore | 3-8 h x $0.112/h (box $0.0958 + disk and address) | $0 | $1 | $2 | likely | one-time |
| C-P1-02 | P1-B01 | llm | Judge calibration and repeat runs | about 150 judge calls and cassette misses on 3 x 150 replays | $1 | $3 | $5 | no | one-time |
| C-P1-03 | P1-B02 | llm | Result-echo development and one test read | about 300-600 planner and composer calls | $1 | $4 | $8 | no | one-time |
| C-P1-04 | P1-B02 | people | Thank-you gift cards for discovery and acceptance | 5-8 participants x $20 (optional) | $0 | $100 | $160 | no | one-time |
| C-P1-05 | P1-B03 | llm | Agent slice development (recorded once then replayed) | about 150 Haiku runs x $0.01 + about 50 Sonnet runs x $0.19 | $5 | $12 | $25 | no | one-time |
| C-P1-06 | P1-B04 | cloud | Serving box for the acceptance window | 120-240 h x $0.112/h | $13 | $20 | $27 | likely | one-time |
| C-P1-07 | P1-B04 | llm | Participants' questions | 100-300 asks x $0.003-0.01 | $1 | $2 | $4 | no | one-time |
| C-P1-08 | P1-B05 | llm | Harness development | as C-P1-05 | $5 | $12 | $25 | no | one-time |
| C-P1-09 | P1-B06 | llm | Planner prompt rounds | 2 rounds x about 400 dev items | $5 | $10 | $18 | no | one-time |
| C-P1-10 | P1-B07 | llm | Sufficiency pairs and judge arm | about 600 Haiku calls + about 300 Sonnet judge calls | $3 | $8 | $15 | no | one-time |
| C-P1-11 | P1-B08 | llm | Security runs | about 1200 Haiku agent runs x $0.01 + about 150 Sonnet runs x $0.19 | $15 | $40 | $65 | no | one-time |
| C-P1-12 | P1-B09 | llm | Final evaluation | arms once + 5 repeats on 30 tasks x 2 model tiers + budget sweep + long-context arm | $30 | $60 | $110 | no | one-time |
| C-P1-13 | P1-B10 | cloud | App box and database box for the integrated run | 2 boxes x 60-120 h x $0.112/h | $13 | $20 | $27 | likely | one-time |
| C-P1-14 | P1-B10 | cloud | Logs metrics and alarms | 2-5 GB logs x $0.50 + about 10 metrics x $0.30 + 4 alarms x $0.10 | $1 | $3 | $6 | likely | one-time |
| C-P1-15 | P1-B10 | llm | Uncached load ladder and reliability drills | about 2200 fast-path asks x $0.003-0.01 + 150-250 research runs x $0.05-0.15 | $15 | $30 | $50 | no | one-time |
| C-P1-16 | P1-B11 | cloud | Box for the retest and demo recording | 24-72 h x $0.112/h | $3 | $5 | $8 | likely | one-time |
| C-P1-17 | P1-B11 | llm | Retest and demo questions | small | $1 | $3 | $5 | no | one-time |
| C-P1-R1 | idle | cloud | Serving volume kept while the box is stopped | 60 GB (Terraform default; verify actual) x $0.08/GB-month | $4.80 | $4.80 | $8 | likely | monthly |
| C-P1-R2 | idle | cloud | Elastic IP held while the box is stopped | $0.005/h x 730 h | $3.65 | $3.65 | $3.65 | likely | monthly |
| C-P1-R3 | idle | cloud | Lake and images in S3 and ECR | GB x $0.023/GB-month (50-150 GB assumed) | $1 | $2.50 | $4 | likely | monthly |
| C-P2-01 | P2-B04 | cloud | EKS session A: control plane + 6 nodes + addresses + volumes | 8-14 h x $0.725/h ($0.10 + 6 x $0.0958 + 6 x $0.005 + about $0.02) | $6 | $8 | $10 | likely | one-time |
| C-P2-02 | P2-B04 | cloud | Images checkpoints and transfer | ECR + S3 requests + egress | $1 | $2 | $4 | likely | one-time |
| C-P2-03 | P2-B04 | cloud | Contingency: one repeat session | 0-10 h x $0.725/h | $0 | $4 | $8 | likely | one-time |
| C-P2-04 | P2-B05 | llm | Existing assistant re-run on mutation cases | small | $0 | $1 | $2 | no | one-time |
| C-P2-05 | P2-B06 | llm | Proposer arms on known formats | 300-800 Sonnet calls x about 10K input tokens | $5 | $12 | $25 | no | one-time |
| C-P2-06 | P2-B08 | llm | Proposer and question phrasing on new formats | small | $3 | $8 | $15 | no | one-time |
| C-P2-07 | P2-B08 | people | Thank-you gift cards for authors and integrators | 7-9 participants x $20 (optional) | $0 | $100 | $150 | no | one-time |
| C-P2-08 | P2-B09 | cloud | EKS session B: end-to-end demo with identity | 6-10 h x $0.725/h + transfer | $5 | $8 | $11 | likely | one-time |
| C-P2-09 | P2-B09 | llm | Draft-summary limit tests and demo drafts | $0.50 cap per session + tests | $1 | $2 | $4 | no | one-time |
| C-P2-R1 | idle | cloud | State bucket and any kept Glue warehouse | verify with make teardown-check STACK=all | $0 | $1 | $5 | likely | monthly |

### 7.2 Totals (low / base / high)

| Scope | Cloud (credit-eligible if the credits apply) | LLM API (not covered by AWS credits) | People (optional) | One-time total | Monthly idle cost if nothing is cleaned up |
|---|---|---|---|---|---|
| P1 | $30 / $49 / $70 | $82 / $184 / $330 | $0 / $100 / $160 | **$112 / $333 / $560** | $9.45 / $10.95 / $15.65 |
| P2 | $12 / $22 / $33 | $9 / $23 / $46 | $0 / $100 / $150 | **$21 / $145 / $229** | $0 / $1 / $5 |
| Both | $42 / $71 / $103 | $91 / $207 / $376 | $0 / $200 / $310 | **$133 / $478 / $789** | $9.45 / $11.95 / $20.65 |

| Quantity | Low / base / high | Notes |
|---|---|---|
| One-time cloud charges, both projects | $42 / $71 / $103 | Windows and sessions only |
| Idle cloud charges over the program | $47 / $84 / $206 | Monthly idle $9.45 / $11.95 / $20.65 × 5 / 7 / 10 months. [Guessing] on volume and bucket sizes until `VT-19` |
| Cloud including idle | $89 / $155 / $310 | |
| Shared credits applied once | $150 | Only if valid, unexpired and applicable |
| Cloud out of pocket after credits | $0 / $5 / $160 | Zero if idle cost is cut (section 7.4) |
| Model API (evaluation, security runs, load, development) | $91 / $207 / $376 | Not covered by AWS credits unless inference moves to Bedrock **and** the credits apply |
| Optional thank-you cards for participants | $0 / $200 / $310 | Owner's choice; $0 is acceptable |
| **Estimated out of pocket, without thank-you cards** | **$91 / $212 / $536** | |
| **Estimated out of pocket, with them** | **$91 / $412 / $846** | |
| GPU | $0 | None required |
| Development tools | Existing Claude Max subscription, already paid, amount not known to me | It is **not** assumed to cover application API usage or unlimited coding capacity (`VT-21`) |

Historical spend already paid (for example the $10.68 test run) is excluded.

### 7.3 Where the money goes

[Certain] The largest lines are model calls for Project 1's final evaluation (C-P1-12) and security runs (C-P1-11), not infrastructure. The second-largest cloud item is **idle storage and the Elastic IP**, which over several months can exceed all the experiment runs together.

### 7.4 Lower-cost alternatives and the evidence each gives up

| Costly choice | Cheaper alternative | Saves about | Evidence lost |
|---|---|---|---|
| Keeping the stopped box, its disk and address for months | After `P1-B04`, back up, run `make destroy-compute` (keeps lake, budgets, IAM, images), recreate for `P1-B10` | $8 a month while parked | 1–2 owner hours per recreate; none in evidence |
| Second box for the load window | Single box | $7–13 | Cannot separate app contention from database contention |
| Acceptance sessions on the deployed box | Laptop with a tunnel | $13–27 | The "deployed" qualifier for the sessions |
| EKS sessions | kind only | $12–33 | Managed control plane, real node loss, Pod Identity, volume-backed recovery |
| Sonnet arms in the final evaluation and repeats | Haiku only | Roughly half of C-P1-12 | The model-tier axis of the quality–cost curve |
| Interactive calls for single-shot baseline arms | Batch interface at half price | A few dollars | Nothing, but results arrive later |
| Thank-you cards | None | $200–310 | Possibly slower recruitment |

### 7.5 Recommended spending envelope (the owner decides)

| Envelope | Amount | Covers |
|---|---|---|
| Cloud | Up to the $150 credits, with a personal ceiling of $60 beyond them | Base case with idle cost; one repeat session |
| Model API | $250 across both projects, released in steps: $40 before `P1-B03`, $60 before `P1-B08`, $110 before `P1-B09`, $40 before `P1-B10` | Base case with margin |
| Participants | $0 to $200, decided at recruitment | Optional |

Approved-spend checkpoints: `G6` and `J7` (cloud), and the four model-API steps above. Each is recorded in the ledger with the amount approved, spent and remaining.

## 8. Monitoring, incidents, service levels

| | Project 1 | Project 2 |
|---|---|---|
| Indicators | Fast-path latency p50/p95 and error rate; run success rate, queue wait, time to resume; provider error classes; spend per day | Stage latency; watermark lag; consumer lag; checkpoint failures; accounting residual; DLQ and late rates; live mapping version |
| Objectives for the measured workload | Set from `P1-E16` and `P1-E17`: an error-rate ceiling and a concurrency limit that the system met in the ladder, stated with the workload | Set from `P2-E-B2`, `P2-E-B5`, `P2-E-B7`: a latency statement at real-time speed, a sustained rate, recovery times |
| Alarms | 5xx rate; queue age; worker heartbeat missing; daily spend near its cap | Job down over 300 s; residual not zero at run end; lag growing 5 minutes; checkpoint failures |
| Incident response | Runbooks: deploy, rollback, worker stuck, provider outage, teardown | Runbooks: onboard a bank, roll back a mapping, long outage, lag growing, lost partition, key rotation, cloud session |
| What is not promised | Any availability figure beyond the drills; any figure for a workload not measured | The same; one broker means no broker-failure tolerance |

## 9. Pricing sources

| Item | Rate used | Source, date read | Status |
|---|---|---|---|
| EKS control plane | $0.10 per cluster-hour (standard support) | AWS EKS pricing page, 2026-12-11 | Verified, official |
| `m7i-flex.large`, Linux on-demand, US East | $0.0958 per hour | Secondary price listing, 2026-12-11 | Verify in the console |
| Public IPv4 address | $0.005 per hour | From memory | Verify |
| gp3 volume | $0.08 per GB-month | From memory | Verify |
| S3 standard storage | $0.023 per GB-month | From memory | Verify |
| CloudWatch | $0.50 per GB ingested; $0.30 per custom metric-month; $0.10 per alarm-month | From memory | Verify |
| Fargate (not used) | $0.04048 per vCPU-hour; $0.004445 per GB-hour | Secondary listing, 2026-12-11 | Verify if revisited |
| Load balancer (not used) | $0.0225 per hour + $0.008 per capacity-unit-hour | Secondary listing, 2026-12-11 | Verify if revisited |
| Claude Haiku 5.5 / Sonnet 5.5 / Opus 5.5 | $0.10/$0.50, $2/$10, $4/$20 per million input/output tokens; batch half price; Haiku long prompts above 100K tokens $0.50/$2.50 | Project 1 `app/llm/prices.py` (dated 2026-11-16) and the provider's pricing documentation, 2026-12-11 | Verified against two sources |
| Bedrock model prices | Not priced | — | Verify only if the adapter is built |

Derived rates: Project 1 box ≈ $0.112 an hour (instance + address + 60 GB disk share); EKS `min12` session ≈ $0.725 an hour ($0.10 + 6 × $0.0958 + 6 × $0.005 + about $0.02 of volumes).
