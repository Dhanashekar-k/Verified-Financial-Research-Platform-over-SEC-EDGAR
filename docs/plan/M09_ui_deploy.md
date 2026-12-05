# M9: UI and cloud deployment (alpha by about Dec 10)

**Time:** about 12 h · **Roles:** FDE (a link people can use), SDE (IaC, CI/CD), cloud · **Depends on:** M6, plus the M8 security subset · **Status (Track P, 2026-12-05):** code, Terraform (`fmt`, `validate`, `plan` only) and the pipeline are written and tested locally. **Nothing has been applied, deployed or measured on AWS.** `docs/review/08_fast_finish.md` ("Track P") is the schedule.

## 1. Goal

A link a recruiter or tester can open on a phone: one page served by the API behind CloudFront, the API and Postgres on one serving box, everything in Terraform, deployed from GitHub Actions with OIDC, protected by invite codes and a spend cap.

## 2. Inputs → outputs

| Inputs | Outputs |
|---|---|
| API (M8), engine, ONNX embedder, exports | Terraform: `serving_db` (hardened, extended), `cdn`, `app_registry`, `app_secrets`, `github_oidc` (deploy permissions) |
| — | `app/ui/static/{index.html,style.css,lib.js,app.js}`, served by the API at `/` |
| — | `deploy/{Dockerfile,deploy.sh,ssm_run.sh,backup_users.sh,*.service,*.timer}`, `.github/workflows/deploy.yml` |
| — | `docs/runbook.md`, `docs/alpha_checklist.md`; Makefile `start-serving`, `stop-serving`, `deploy`, `rollback`, `destroy-compute`, `usage-report`, `invite-codes` |
| — | `https://<id>.cloudfront.net` (after Shekar's apply); invite codes issued (one per tester) |

## 3. What was built (and where it differs from the manual)

### 3.1 UI: one static page served by the API (ADR-071)
The manual's Next.js static export is replaced by **one page of plain HTML, CSS and JavaScript** in `app/ui/static/` that the API serves itself (`/`, `/static/*`): no build step, no second deploy target, same origin (no CORS, no S3 bucket or Origin Access Control to configure). All text goes into the page as text nodes (a test forbids the HTML-assigning APIs). Pure helpers (`lib.js`) are tested under node.
- **Invite redemption** on first visit; the key is kept in `localStorage` inside try/catch with a memory fallback; a 401 sends the user back to the code screen.
- **Four examples** (numeric, text, numeric + text, one that should refuse); a character counter (500).
- **Progress** text while waiting (three stages by timer: honest about being a wait indicator, not live server progress).
- **Answer** with `[n]` markers that open the **citation drawer**: a text citation shows the passage with the quote highlighted (whitespace-tolerant), the section and an "Open on SEC.gov" link (the stored anchor, else a text fragment of the quote); a fact citation shows each fact's tag, value, period, form, filing date and accession and a link to the filing's index page. The drawer is a side panel on a wide screen and **full screen on a phone** (`max-width: 640px`).
- **Verification** is shown only when it ran: a banner when claims were removed, a per-citation badge ("checked: passed/removed", "not individually checked", or "verifier not run"). **The manual's "verified against XBRL" badge is not shown unless the verifier ran**; it is off by default until Sprint C.
- **Refusals and partial answers** as "What I found / What is missing" (`refusal.found`, `refusal.missing`, or the kept claims' text); **caveats** in their own panel.
- **Feedback:** thumbs up or down with an optional comment → `POST /v1/feedback`.
- **Follow-ups, stateless:** the page keeps the previous question, its plan and its answer in memory and sends them back as `previous` with the next question; the API calls `engine.answer(question, cfg, previous=PreviousTurn(...))` and keeps nothing. A reload or "Start a new question" forgets the conversation.
- **About:** how it works, limits, "not investment advice", the privacy note (questions are logged against the invite code), data sources and the FinanceBench attribution (CC BY-NC).
- Local development with no model: `make up`, then `make api-dev` runs the API with the **mock engine** (a made-up company; nothing in it comes from a filing).
- **Checked:** the helpers under node; the whole page flow (gate, ask, render, drawer with the quote marked, feedback, follow-up) against a fake DOM (`tests/unit/api/ui_harness.js`); the invite screen in headless Chrome at 500 px wide in dark mode (one screenshot, looked at once). **Not done:** a phone test on iOS Safari and Android Chrome (alpha checklist), the answer screen and the drawer in a real browser, a layout check below 500 px.

### 3.2 Terraform: serving box (`modules/serving_db`, extended; ADR-072)
The box already existed (ADR-034): an x86_64 `m7i-flex.large` in the default VPC's public subnet, IMDSv2 required with hop limit 1, no key pair, SSM Session Manager only. The manual's `t4g.medium` Graviton box was ruled out by ADR-034 (memory, and Free-plan eligibility), so **the image is `linux/amd64`, not arm64**. Added:
- **Security group:** inbound **TCP 80 from CloudFront's origin-facing managed prefix list only** (`com.amazonaws.global.cloudfront.origin-facing`, about 55 entries; each counts toward the security group's inbound-rule quota of 60 by default, so the quota may need a raise); no 22, no 5432, no 16686; outbound HTTPS only.
- **Elastic IP** so the CloudFront origin name survives stop and start. Billed while the box runs *and* while it is stopped; `make destroy-compute` removes it.
- **Instance role** (each statement is commented in the module): read `exports/`, `artifacts/serving/*` (code, models, release bundles), `artifacts/models/*`; write `metrics/serving/*` and `backups/*`; `ecr:GetAuthorizationToken`; pull from the API repository only; `ssm:GetParameter(s)ByPath` on `/edgarqa/*` only (SecureStrings use the AWS managed key, whose policy already lets the account's principals decrypt through SSM).
- **`user_data` is unchanged** (a changed `user_data` would replace a loaded box). The plan against the real state would have replaced the stopped instance because `associate_public_ip_address` reads false while stopped; the module now ignores that attribute (the Elastic IP is the public address). The security group keeps its original description text so it is updated in place, not replaced.
- Docker, the release bundle and the container are installed and run by `deploy/deploy.sh` over SSM, not by `user_data`. The compose file of the manual is replaced by `docker run` in `deploy.sh` (no compose plugin to install); Postgres stays the container `edgarqa-pg` that `serving/box/setup_postgres.sh` starts (M3); Jaeger runs as `edgarqa-jaeger` bound to `127.0.0.1`.
- **Backups:** `deploy/backup_users.sh` (nightly `edgarqa-backup.timer`, 03:30 UTC) dumps `tenants`, `api_keys`, `invite_codes`, `usage_log` and `feedback` to `s3://<lake>/backups/` (7-day lifecycle, added to `modules/lake`).

### 3.3 Terraform: CDN (`modules/cdn`)
One distribution, **one origin** (the box, HTTP port 80, its Elastic IP's DNS name) because the API serves the UI too. Default behavior: `CachingDisabled`, the managed `AllViewerExceptHostHeader` origin-request policy (forwards `Authorization`; forgetting it makes every call a 401), all methods allowed, the managed security-headers policy. `/static/*`: a custom cache policy (5 minutes by default, 1 hour at most). Every origin request carries `X-Origin-Verify` (`/edgarqa/origin_verify`). `PriceClass_100`, the default `*.cloudfront.net` certificate. **A CloudFront VPC origin was not used:** it needs the box in a private subnet and VPC endpoints for SSM and ECR (billed hourly) in place of a NAT gateway; the prefix list plus the secret header is the manual's fallback. The leg CloudFront → box is plain HTTP over the public internet (the viewer's leg is HTTPS); the invite key crosses it in the `Authorization` header. A custom domain with ACM comes later, if at all.

### 3.4 Secrets (`modules/app_secrets`) and the image repository (`modules/app_registry`)
`/edgarqa/{api_pepper, origin_verify, admin_token}` are generated by Terraform (in state, which is a private encrypted bucket); `/edgarqa/anthropic_api_key` is a **placeholder** (`REPLACE_ME`, value ignored by later applies) that Shekar sets by hand so the key never enters state or a chat; `deploy.sh` refuses to run while it is the placeholder. `edgarqa-api` (ECR): immutable tags (git SHAs), scan on push, keep 10 images (**each image is about 2 GB uncompressed on the build host; ECR storage is billed per GB-month: NOT MEASURED, the compressed size is not known**; lower `keep_images` if it matters).

### 3.5 Deploy pipeline
`.github/workflows/deploy.yml`, on a `v*` tag: assume the `edgarqa-github-actions` role through OIDC (repository variable `AWS_DEPLOY_ROLE_ARN`) → build `deploy/Dockerfile` for `linux/amd64` natively (no QEMU) and push `edgarqa-api:<12-char sha>` → upload `bundle.tgz` (`deploy/` and the migration) to `artifacts/serving/releases/<tag>/` → find the running box by its `Name` tag → run `deploy/deploy.sh <tag>` over SSM (`deploy/ssm_run.sh` polls and returns non-zero unless SSM says Success) → check `https://$PUBLIC_HOST/v1/health`. `deploy.sh`: write `/opt/edgarqa/api.env` (mode 600) from SSM; sync the models; `docker login` and pull; stop the old container, start the new one (host network so it reaches Postgres on `127.0.0.1`; read-only root filesystem, every capability dropped but `NET_BIND_SERVICE`, `no-new-privileges`, no AWS credentials in reach); poll `/v1/health` for 60 s; **if unhealthy, start the previous image again and exit 1** (so the workflow fails). State is `/opt/edgarqa/current` and `/opt/edgarqa/previous`; only those two images are kept. A deploy has a few seconds of downtime (port 80 is held by one container).
**The OIDC role** may assume from `main` and from `v*` tags only (never a pull request) and can: log in to ECR, push to `edgarqa-api`, put objects under `artifacts/serving/releases/`, `ssm:SendCommand` with `AWS-RunShellScript` on instances tagged `Name=edgarqa-serving-box`, read command results, describe instances. It cannot read data, touch IAM or create infrastructure.
**The intentional bad deploy** (for Sprint C): Actions → deploy → Run workflow → tick `intentional_bad_deploy`. The image is built with `BAD_DEPLOY=1`, so the process refuses to start; the job **passes only if** the box reports the failed health check **and** "rolled back to <previous>". `make rollback YES=1` rolls back by hand. A deploy tested locally means `deploy.sh` against fake `aws`/`docker`/`curl` (`tests/unit/api/test_deploy_scripts.py`: healthy, bad → rollback, first release, manual rollback, placeholder key); the image itself was built and run once against a throwaway Postgres with the mock engine (health, redeem, ask, cache hit through the read-only container).
**Not done:** `make remote-load` (the M3 loader through SSM) stays the existing manual procedure; the manual's UI sync and CloudFront invalidation do not exist because there is no separate UI bucket.

### 3.6 Alpha checklist
`docs/alpha_checklist.md` (spend cap tested in production, console spend limit, one code per tester, friendly error page, privacy note, phone tests, re-measured latencies on the box, `make stop-serving` and `make destroy-compute` once). **None of it is ticked.**

## 4. Claude Code session plan (as run)
UI against the API contract with the mock engine; Terraform `fmt`/`validate`/`plan` against the real state (**no apply**); the pipeline and `docs/runbook.md`. Every IAM permission is commented where it is granted (`modules/serving_db`, `modules/github_oidc`).

## 5. You write
The ADR for "one EC2 box vs Lambda + Aurora" (ADR-005) with your measured numbers, the review of the IAM policies (read the plan's IAM and security-group diffs line by line before applying), and the runbook's incident section.

## 6. Definition of done (honest status)

- [ ] The public URL works on a phone; redeem → ask → citation → feedback round trip. **Not deployed.** The same round trip passes in `tests/api` and against the container with the mock engine.
- [ ] The tag → deploy pipeline works, including an intentional bad deploy that rolls back. **Written and unit-tested against fakes; not run on AWS or GitHub.**
- [x] Security group admits only CloudFront; no SSH; IMDSv2 enforced (the Terraform: `modules/serving_db/main.tf`). *Verified in the plan, not on a running box.*
- [ ] Alpha checklist complete; testers invited with codes. **Open.**
- [ ] `make destroy-compute` removes the compute and keeps the lake, budgets and IAM. **Written (targets the CDN, the box and its Elastic IP); not run.**

## 7. Pitfalls
- Forgetting to forward `Authorization` to the origin: the origin-request policy handles it.
- An x86 image on a Graviton box (and the reverse): this box is x86_64.
- An Elastic IP left allocated after destroy (charged): it is in `destroy-compute`'s targets.
- The security group's inbound-rule quota (about 55 prefix-list entries against a default of 60).
- CloudFront's origin read timeout (60 s) bounds an answer; the single-flight wait is 20 s.

## 8. Interview prep
- The request path and every control on it: CloudFront (HTTPS, header policy) → prefix-list security group → `X-Origin-Verify` → invite key (HMAC) → token bucket → tenant cap → cache and single-flight → spend guard → engine.
- Why CloudFront in front of one box (TLS, origin lockdown, no ALB cost) and what the plain-HTTP origin leg costs you.
- How a deploy rolls back (the image) and how a corpus rolls back (`corpus_state`, M3): two mechanisms.
- What you would change for production: multi-AZ managed Postgres, ALB and an autoscaling group or ECS, WAF, secret rotation, TLS to the origin.
