# Packet P1-B00 — Truth-up, freeze, data restore, cloud inventory

Prepared 2026-12-11 against commit `a4db6c9` on `main` of `edgar-verified-qa`. Planbook: `PROJECT_1_V2_IMPLEMENTATION_PLANBOOK.md`, section 6, `P1-B00`. **Run the Cowork preparation prompt first** to confirm nothing has drifted; then give sections 0–9 to Claude Code.

## 0. Read first
`CLAUDE.md` (every hard rule applies: never invent numbers; never edit `eval/sets/*.jsonl`, `eval/sets/CHECKSUMS`, `eval/judges/calibration.jsonl`; never create or reference `ANTHROPIC_API_KEY`; tests never call real services; never run `terraform apply/destroy`, mutating `aws` commands, `make deploy`, `make destroy*`). `docs/runbook.md`. `docs/decisions.md` (format of an ADR). The planbook batch specification.

## 1. Goal and final state
V1 is frozen under a local tag; every public number has a ledger row with numerator, denominator, condition and source; the pieces the owner needs for the data restore, the cloud inventory and the rule amendments exist as files ready for him to run or approve. **No product behaviour changes.** No file under `app/`, `infra/` or `eval/sets/` changes.

## 2. Shared contract
`docs/CLAIMS.md` table columns, exactly:
`id | claim text | value | numerator | denominator | condition | source path | recomputed (y/n) | date | status (keep / reword / retire — proposal) | proposed wording`

Values this packet expects you to **recompute from files** (do not copy these; report any difference):

| Claim | Expected | Source |
|---|---|---|
| FinanceBench, engine, all | 68 correct / 25 wrong / 12 abstained of 105 | `eval/results/test/2026-12-08T01-21-56Z_engine-0.7.0_haiku.json` |
| FinanceBench, long-context | 74 / 10 / 2 of 86 run (19 errors: document over cap) | `eval/results/test/2026-12-08T00-47-24Z_longctx-0.1.0_haiku.json` |
| FinanceBench, engine on the same 86 | 60 / 16 / 10 | join of the two files by question id |
| Discordant pairs on the 86 | engine-only correct 4; long-context-only correct 18 | same join |
| Analyst set, engine | 330 / 72 / 45 of 447 | engine file |
| Analyst set, naive baseline | 39 correct / 22 wrong / 386 abstained | `…T00-36-23Z_b0-0.2.0_haiku.json` |
| Test-run spend | $10.68 total, ten arms | `eval/results/test/spend.json` |
| Tester day | 10 keys, 118 questions, 0 rated, refusal rate 0.322, p50 4,409 ms, p95 12,993 ms | `eval/results/users/2026-12-07_usage.json` |
| Live uncached load | 20 requests, 0.06 rps, error rate 0.2, p50 16.5 s, p95 60 s | `load/results/T7_live.json` |
| Judge calibration | 46 labels: 34 the owner's, 12 re-read by an AI (11 kept, 1 changed) | `docs/decisions.md`, ADR-094 |

## 3. Files
May change or create: `docs/CLAIMS.md`, `docs/cloud_inventory_2026-12.md` (template only), `planning/v2/**`, `tests/unit/eval/test_prereg_v2_pin.py`, `eval/smoke/smoke60.txt`, `eval/run.py` (**only** to add an ids-file option, and only if step 1 found none), `README.md` (**only** claims the owner marked for change in the preparation report).
Must not change: `app/**`, `infra/**`, `eval/sets/**`, `eval/judges/**`, `eval/results/**`, `CLAUDE.md`, `docs/decisions.md` (ADR drafts go to `planning/v2/adr_drafts.md`; the owner moves them).
Owner-only: answers to `VT-01` and `VT-06`; resume PDFs; every cloud command; applying `CLAUDE.md` changes; approving ADRs; any push.

## 4. Subtasks, in order
B00.1 Create local branch `v2` from the current head and a local annotated tag `v1-final` at that commit. Record the commit hash in `planning/v2/LEDGER.md`. Do not push.
B00.2 Write `planning/v2/tools/claims_extract.py`: reads the result files in the table above and prints each row's numerator and denominator. Use it to fill `docs/CLAIMS.md`. Add one row for every other numeric claim found in `README.md` and `docs/results.md`, with its source or "source not found". Propose a status and wording; do not decide.
B00.3 Write `planning/v2/tools/cloud_inventory.sh` for the owner to run with profile `edgarqa`: **read-only calls only** (cost by service for 60 days; `ec2 describe-instances`, `describe-volumes`, `describe-addresses`, `describe-snapshots`; `rds describe-db-clusters` and `describe-db-instances`; `s3 ls --summarize` per project bucket; `ecr describe-repositories`; `budgets describe-budgets`; `organizations describe-organization`). Write `docs/cloud_inventory_2026-12.md` as a template with a field for each output plus: plan type, plan end date, credit balance, credit expiry, eligible services, decision on the Aurora cluster `database-1`. **Do not run the script.**
B00.4 Write `planning/v2/restore_checklist.md`: path A (a snapshot exists: `make load VERSION=<n>`); path B (owner starts the box, dumps the serving tables, copies, loads locally, stops the box). Write `planning/v2/tools/restore_verify.sql`: row counts of `facts_v`, `chunks_v`, `companies_v` and three known answers chosen from the gold set by id.
B00.5 Write `eval/smoke/smoke60.txt`: 60 question ids, ten per family where families allow, chosen with a fixed seed from items already in the stored test results. If `eval/run.py` cannot filter by an id list, add `--ids-file` (a filter applied after set loading; default none; one unit test).
B00.6 Write `planning/v2/adr_drafts.md` with five proposed ADRs in the repository's format: (1) bounded agent under `app/agent/`, no framework; (2) asynchronous runs and a worker process, Postgres-backed queue; (3) CloudWatch logs, metrics and alarms for cloud windows only; (4) a second box for the load window only; (5) Bedrock adapter conditional on access and credit checks. Each with context, decision, alternatives, consequences, revisit condition (source: `02_PROJECT_1_ARCHITECTURE_AGENT_AND_EVALUATION.md` sections 3–7 and `04_CLOUD_DEPLOYMENT_COST_AND_OPERATIONS.md` section 3.1). Write `planning/v2/CLAUDE_md_amendment.md`: proposed additions to the owner-module list (planbook section 5) and a "milestone batch" execution note. The owner applies both.
B00.7 Write `planning/v2/PREREG.md` (skeleton with the headings: sets, scoring rules, arms, thresholds, analysis plan, regression limits, stopping rules; all bodies "to be frozen in P1-B01") and `planning/v2/prereg_pin.json` with its sha256. Add `tests/unit/eval/test_prereg_v2_pin.py`, modelled on the existing pin test for `eval/gen/analyst_v2_prereg.json` (see `tests/unit/eval/test_analyst_guards.py`).
B00.8 Copy `TEMPLATE_progress_ledger.md` to `planning/v2/LEDGER.md`; fill the batch list from the planbook table in section 3.3.

## 5. Tests to write alongside
Pin test (fails if `PREREG.md` changes without the pin). Ids-file test, if that option was added. `claims_extract.py`: a test that its output for the engine file sums to 105 and 447.

## 6. Cheap checks allowed while implementing
`make lint` on changed files; the two or three new tests.

## 7. End-of-batch verification
`make lint` · `make test` · `make check-gold` · `git diff --stat v1-final..HEAD` (only allowed paths appear). Expected: all pass; gold checksums unchanged.
Owner-run afterwards, in this order: the inventory script; the restore; `restore_verify.sql`; then `make bench SYSTEM=engine SETS=<sets> SPLIT=test MODE=replay` with the smoke ids. Expected: 60 of 60 verdicts identical to the stored ones; any cassette miss is listed, not re-recorded.

## 8. Report
To `planning/v2/reports/P1-B00.md`, in the template's format. Include every recomputed value that differs from section 2.

## 9. Hard rules for this packet
No model calls. No cloud commands. No push. No edits to gold, results, `CLAUDE.md` or `docs/decisions.md`. No resume files. Do not "fix" a number to match this packet: report it.
