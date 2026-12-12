# Progress ledger — edgar-verified-qa (Project 1)

Authority: `Final_Approved_B` version B-1.0. Update at every checkpoint. Estimates come from `milestones_B.csv`; do not edit them here. The batch list, estimated base hours, base cost and unattended runtime below are copied from `PLANBOOK.md` section 3.3 (base column); actuals are the owner's to fill.

## Batches

| Batch | Status (not started / prepared / implementing / verifying / signed / cut) | Started | Signed | Est. base h | Actual h | Prep | Assisted | Unaided | Debug | Validation | External | Runtime h | Cost est. base | Cost actual | Gate result | Checkpoint commit | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P1-B00 | verifying | 2026-12-11 | | 8 | | | | | | | | 1 | $1 | | batch run done; owner checks pending (restore, inventory, smoke replay) | tag `v1-final` = a4db6c9c8bb6b1240101d839725a56517f8f382e | Truth-up, freeze, data restore, cloud inventory. Branch `v2` created at the same commit. Nothing pushed. See `planning/v2/reports/P1-B00.md`. |
| P1-B01 | not started | | | 32 | | | | | | | | 1 | $3 | | | | Instrument validation (V1.5) |
| P1-B02 | not started | | | 28 | | | | | | | | 0.5 | $104 | | | | Practitioner discovery, result-echo baseline, conversation set (V1.5) |
| P1-B03 | not started | | | 36 | | | | | | | | 0.5 | $12 | | | | Agent vertical slice (local) (V2-alpha) |
| P1-B04 | not started | | | 24 | | | | | | | | 0 | $22 | | | | Adaptation round, acceptance sessions, V1.5 release (V1.5) |
| P1-B05 | not started | | | 39 | | | | | | | | 1 | $12 | | | | Agent harness: durable runs, async API and worker (V2) |
| P1-B10 | not started | | | 30.5 | | | | | | | | 10 | $53 | | | | Cloud integrated run (V2) |
| P1-B06 | not started | | | 30.5 | | | | | | | | 0.5 | $10 | | | | Fast path and sessions (V2) |
| P1-B07 | not started | | | 22 | | | | | | | | 0.5 | $8 | | | | Evidence sufficiency and claim verification (V2) |
| P1-B08 | not started | | | 28.5 | | | | | | | | 3 | $40 | | | | AI security (V2) |
| P1-B09 | not started | | | 31 | | | | | | | | 6 | $60 | | | | Evaluation and production-path decision (V2) |
| P1-B11 | not started | | | 22 | | | | | | | | 0 | $8 | | | | Release (V2) |

## Gates and decisions

| Date | Gate or decision | Rule applied | Evidence (path) | Outcome | Signed by |
|---|---|---|---|---|---|
| 2026-12-11 | V1 frozen: local tag `v1-final` and branch `v2` at `a4db6c9c8bb6b1240101d839725a56517f8f382e` | P1-B00.1; WORKFLOW rule 5 | `git rev-parse v1-final^{commit}` | created locally, not pushed | (owner to sign) |

## Approvals to spend, deploy, push or contact

| Date | What | Amount or scope approved | Spent | Remaining in envelope |
|---|---|---|---|---|
| 2026-12-11 | P1-B00 implementation run | no spend, no cloud call, no push approved or made | $0 (no model or cloud calls) | n/a |

## Verification tasks

| ID | Question | Answer | Evidence | Date |
|---|---|---|---|---|
| VT-01 | Who typed the tester-day questions? | OPEN (owner) | | |
| VT-06 | Official degree date | OPEN (owner) | | |
| VT-02 / VT-03 | Does a serving snapshot exist locally or in S3; is the box intact? | OPEN: inventory script and restore checklist written, not run | `planning/v2/tools/cloud_inventory.sh`, `planning/v2/restore_checklist.md` | |
| VT-16 / VT-17 / VT-19 | Credit balance and expiry; plan type and end date; does Aurora `database-1` still exist? | OPEN: template written, not filled | `docs/cloud_inventory_2026-12.md` | |

## Open issues

| # | Found in | Description | Blocks | Owner | Status |
|---|---|---|---|---|---|
| 1 | B00.4 | `make load VERSION=<n>` has no `--swap`, so it leaves no `facts`/`chunks` views or `corpus_state`; the loader reads `EDGARQA_PG_DSN`, the harness `EDGARQA_SERVING_DSN` | the restore | owner (Makefile is outside B00) | open; checklist uses the module with `--swap` |
| 2 | B00.4 | Host port 5432 is held by Project 2's `stream-aml-postgres-1`; `make up` will not start | the restore | owner | open; checklist offers a port-5433 container |
| 3 | B00.2 | `docs/results.md` lines 307 (kappa 0.646) and 353 (0 real users, 37 excluded) disagree with later files (0.685 / 0.776; 10 keys, 118 questions, 41 excluded) | `CLAIMS.md` sign-off | owner | open; proposed `retire` in CLAIMS M-02, M-03 |
| 4 | B00.5 | `make bench` cannot pass `--ids-file`; the smoke replay needs the module command | the smoke replay | owner | open; command in the checklist |

## Recalibration (`R1`)

| After batches | Actual ÷ base by category | Verification failures and minutes to locate | Decision (keep / cut / stop) |
|---|---|---|---|
