# Proposed amendment to `CLAUDE.md` (draft, P1-B00.6)

**The owner applies this; the batch that wrote it was not allowed to edit `CLAUDE.md`.** Per `WORKFLOW.md` rule 7, amendments to the repository rules are made by the owner in P1-B00, not by a packet. Review each block, edit, then paste it into `CLAUDE.md` at the place named. Nothing here is in force until then.

Sources: `planning/v2/PLANBOOK.md` section 5 ("Who writes what") and section 6 (P1-B00, B01, B03, B05, B08); `planning/v2/WORKFLOW.md` sections 2 to 6.

## 1. Owner-module list (replace the "Shekar-owned modules" heading's list; keep the existing entries)

Add these to the list under "## Shekar-owned modules". The rule is unchanged: create the stub once if missing (the signature, a docstring stating the contract, `raise NotImplementedError("owner")`, and the tests the owner specified); otherwise read, test and review only; propose changes as diffs in chat.

```
- `eval/record_scorer.py`; the additions to `eval/stats.py` (paired comparison, clustered bootstrap) (P1-B01)
- `app/engine/ir/checker.py` and the core of `app/engine/ir/executor.py` (P1-B03)
- `step` and `reduce` in `app/agent/loop.py` (P1-B03, extended in P1-B05)
- the no-free-numerals check in `app/agent/verify.py` (P1-B03)
- the threat-model text under `docs/security/` and two property tests in `eval/security/` (P1-B08)
```

Not owner-owned (Claude may implement, reviewed): Pydantic models, SQL migrations, API routes, worker scaffolding, tool wrappers over V1 leaves, the context builder, renderer templates, UI, CLI, replay tooling, dashboards, k6 scripts, evaluation plumbing, labeling sheets, report tables, documentation drafts, runbooks, Terraform changes (plan only; the owner applies).

Also decide, and say in the amendment, whether the new owner modules are added to the file-edit hook (`.claude/settings.json`) the way `fiscal_ref.py` is. `CLAUDE.md` currently hook-protects only `fiscal_ref.py` and the gold files; the other owner modules rely on the rule alone. This draft assumes the same convention (rule only), because hooks are outside what B00 may change.

## 2. Hard rule 8, cloud safety (extend the list of gated commands)

Replace the sentence with:

```
8. **Cloud safety:** never run `terraform apply/destroy`, mutating `aws` commands, `make emr-run`, `make deploy`, `make destroy*`, `make start-serving`, `make stop-serving` or `make tf-apply` unless Shekar explicitly asks in this session. `fmt`/`validate`/`plan` are fine. Read-only `aws describe-*`/`list-*`/`get-*` calls are for the owner's inventory script; Claude does not run them unless asked.
```

(`make start-serving` and `make stop-serving` spend or change cloud state; the B00 packet already forbids them, and `make tf-*` apart from plan. If you prefer to keep `plan` runnable, say so.)

## 3. New section: "Milestone batches for V2" (add after "How to work in this repo")

```
## Milestone batches for V2 (from 2026-12-11; authority: planning/v2/PLANBOOK.md, planning/v2/WORKFLOW.md)
V1 is frozen at the local tag `v1-final`; V2 work happens on the branch `v2` (and short-lived branches off it), never directly on `main`. `main` changes only through a pull request after CI passes; pushing is a separate, approved act.
- **One batch, one packet.** Each batch has a packet in `planning/v2/packets/`. Read, in order: the PLANBOOK section 6 entry, the packet, WORKFLOW sections 4 and 6, this file. Change only the paths the packet allows; the packet's "must not touch" list wins over any convenience. If a contract assumption in the packet turns out false, stop the dependent subtasks and report; do not invent an alternative.
- **Batch aggressively, gate once.** Work the whole batch, with cheap checks (lint, one focused test) as you go, then run the batch's gate once at the end (the standard gate is `make lint`, `make test`, `make test-api`, `make check-gold`, the type check on `app/engine`, and the 60-id smoke replay). Local commits at natural seams (two to four per batch) so a failure can be bisected. Do not run the full gate after every edit.
- **Report, do not claim.** Write `planning/v2/reports/<batch>.md`: files changed, decisions the packet did not dictate, deviations, errors, commands run with results, anything out of scope that looked wrong. Generated tests passing is not success; the owner's verification is.
- **Stop and ask only at the gates already in this file** (money, gold, cloud, contracts, anything irreversible), plus these: any `git push`, any outreach, any change to a pre-registered file after its pin, any change to a file outside the batch's allowed paths.
- **Checkpoints** are local tags, `ckpt/<batch>-pre` before and `ckpt/<batch>-done` after the owner signs the gate.
- **Pre-registrations** (`planning/v2/PREREG.md` and its pin) are frozen and hashed before the changes they govern are tested. A pin test fails if the file changes without a new pin; never regenerate a pin to make a test pass.
- **Negative and inconclusive results** go in the same place as positive ones. Every public number needs a row in `docs/CLAIMS.md` (value, numerator, denominator, condition, source); if it isn't there, it isn't claimed.
```

## 4. "Current status" (update after the batch is signed, in the owner's words)

Suggested facts, each already measured or recorded by B00 (nothing new is asserted): V1 frozen at tag `v1-final` (commit `a4db6c9`); branch `v2`; claims ledger at `docs/CLAIMS.md`; the owner-run items still open are the cloud inventory (`docs/cloud_inventory_2026-12.md` is a template), the local data restore, and the smoke replay.

## 5. Not proposed

No change to hard rules 1 to 7, to the "Do not add" list (each new service is covered by an ADR instead: `adr_drafts.md`), or to the gold-file hook. `CLAUDE.md`'s "Commit or push only when asked" and the memory rule "main via pull request" stay as they are.
