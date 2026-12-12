# Template — Batch verification and recovery

Copy into `planning/v2/reports/<BATCH-ID>_gate.md` and fill in.

## A. Verification

| # | Check | Command or method | Expected | Result | Artifact |
|---|---|---|---|---|---|
| 1 | Standard gate | <project STD commands> | all pass | | |
| 2 | Batch-specific tests | <from the planbook test matrix> | | | |
| 3 | Regression limits | <project limits> | within limits | | |
| 4 | Diff review | read the full diff against the contract | no file outside the allowed list; no weakened test; no secret; no forbidden dependency | | |
| 5 | Invariants | <the batch's invariant list> | each has a test that fails when the invariant is broken (seed one violation to prove it) | | |
| 6 | Failure cases | <tool failure, kill, bad input…> | behave as specified | | |
| 7 | Security / integrity gate if applicable | <tests> | exact thresholds | | |
| 8 | Runtime evidence | logs, traces, tables saved | present | | |

## B. Mastery and signoff

| Item | Done |
|---|---|
| Mastery questions answered aloud or in writing, unaided | |
| One failure reproduced and explained | |
| Owner-written pieces: can be rebuilt from a blank file | |
| Gate decision: pass / pass with recorded limitation / fail | |

## C. If the gate fails

1. First failing check: ______. Class: test wrong / code wrong / contract wrong / environment.
2. Action taken: ______. Time spent: ______.
3. If not resolved in 2 hours: bisect between `ckpt/<BATCH-ID>-pre` and head across the batch's local commits. Culprit: ______.
4. If the contract is wrong: stop; amend contract and ADR; re-prepare the affected subtasks.
5. If over the batch's high estimate: apply the cut rule (______) or roll back to the checkpoint.
6. Second review by Opus requested? yes / no. Outcome: ______.

No dependent batch starts until section B records a decision.

## D. Checkpoint

| Item | Value |
|---|---|
| Local tag `ckpt/<BATCH-ID>-done` at commit | |
| Actual owner hours by category (prep / assisted / unaided / debugging / validation / external) | |
| Unattended runtime; external wait | |
| Direct cost by line (model API, cloud) | |
| Open issues carried forward | |
| Next batch prerequisites satisfied? | |
