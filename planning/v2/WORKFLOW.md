> **Shared document — duplicated copy.** This file describes BOTH Project 1 and Project 2. An identical copy lives in the other project folder. If you edit it, edit both copies or they will diverge. Source of record: `Final_Approved_B/`.

# 07 — Batch Execution Workflow

Amended Scenario B · written 2026-12-11. How each batch is prepared, implemented, verified, signed off and checkpointed. Templates and the first four filled-in packets are in `Execution_Packets/`. Batch contents are in the two planbooks, section 6.

---

## 1. Roles

| Role | Tool and model | Does | Does not |
|---|---|---|---|
| Preparation | Cowork connected to the repository folder, Opus (4.7, 4.8 or the current equivalent) | Reads the planbook and ledger; verifies paths and interfaces against current code; finds drift; writes one combined execution packet and a test matrix | Redesign the architecture as routine; edit product code; spend money |
| Implementation | Claude Code with Sonnet | Executes the packet in dependency order; writes tests alongside; reports changed files, decisions, deviations and errors | Write owner-only modules; invent an alternative when a contract assumption breaks; claim success from its own tests alone |
| Review | Opus, only where file 06 section 1 requires it or a gate failed | Reads the diff against the contract; looks for invariant violations | Review every small change |
| Owner | Shekar | Writes the small cores; labels; approves anything that spends, deploys, pushes or contacts people; reproduces a failure; signs the gate | Delegate understanding |
| Hard design questions | The strongest available model, sparingly | A decision the planbook did not foresee | Everyday implementation |

These are the owner's chosen tools, not an assumption of unlimited capacity, speed or free API use. If a model is unavailable, substitute an appropriate one and keep the method.

## 2. The sequence for every batch

| Step | Who | Input | Output | Time line in the estimates |
|---|---|---|---|---|
| 1. Prepare | Cowork/Opus + owner | Planbook batch specification; ledger; current code | Drift report; one execution packet; test matrix; owner-only list | "Planning and prompt preparation" |
| 2. Implement | Claude Code/Sonnet; owner for hand-written pieces | The packet | Code and tests on a branch; implementation report | "AI-assisted implementation and review"; "unaided learning and coding" |
| 3. Verify | Owner, with tools | The batch's test matrix and "done" list | Gate outputs saved; diff reviewed; invariants checked | "Validation"; "debugging" when it fails |
| 4. Master and sign | Owner | Mastery questions; one failure to reproduce | Answers recorded; gate signed or refused | Inside "unaided" |
| 5. Checkpoint | Owner | — | Local checkpoint tag; ledger row with actual hours and costs; next prerequisites | 20 minutes |

**Step 1 always runs, even for the four packets already written here**: it takes a few minutes to confirm nothing moved since 2026-12-11. For later batches it is essential; filenames in the planbooks will be stale.

**Cheap checks during step 2 are encouraged** (compile, type, schema, a focused test) when they prevent rework. The full gate runs once, at the end of the batch. Verification of a batch is never postponed past the start of a batch that depends on it.

## 3. What goes in one batch, and what must be split

Combine subtasks that share a contract and a final state, even across several files. Start a new batch at: an incompatible schema or API change; a data migration; authentication or authorization; transaction or checkpoint semantics; an irreversible operation; any cloud provisioning. This is why, for example, `P2-B02` (identity) is its own batch and `P1-B05` contains the only migration of Project 1.

A packet is too large when its instructions cannot name every file it may change, or when its verification could fail in more than about three independent ways. Split it then.

## 4. Standing rules

1. No destructive action, remote push, paid call, infrastructure apply or outreach without the owner's explicit approval in that session.
2. No security-sensitive code is deployed or exposed to real data unverified. No unrestricted SQL, shell, code execution or credential access for any model.
3. Evaluation holdouts, labels, thresholds and acceptance rules are never changed to pass a test. Pre-registrations are frozen and hashed before the changes they govern are tested.
4. No cloud experiment before the locally integrated workload passes and the cost and cleanup plan is approved.
5. A known-good checkpoint exists before each risky batch; work happens on a branch or worktree.
6. If a contract assumption breaks, dependent subtasks stop and the break is reported.
7. Repository rules in each `CLAUDE.md` stay in force, including the forbidden environment variable name, the gold-file hooks, the owner-module lists and the cloud-command restrictions. Amendments are made by the owner in `P1-B00` and `P2-B00`, not by a packet.
8. Negative and inconclusive results are recorded in the same place as positive ones.
9. No cryptographic primitive is implemented.

## 5. When verification fails

```
gate fails
  ├─ read the FIRST failing check only; classify: test wrong | code wrong | contract wrong | environment
  ├─ environment (service down, stale container, cassette miss) → fix, rerun the gate once
  ├─ test wrong → fix the test only if the contract says so; never weaken an assertion to pass
  ├─ code wrong → debug inside the batch (budget: 2 hours)
  │      └─ not found → bisect between the pre-batch checkpoint and head across the batch's few local commits
  ├─ contract wrong → STOP. Amend the contract (data-contracts file + ADR), re-prepare the packet for the affected subtasks
  └─ still failing after the batch's high estimate → apply the batch's cut rule, or roll back to the checkpoint and re-plan with an Opus review
no dependent batch starts until the gate passes or the fallback is recorded
```

Rollback means returning the branch to the pre-batch checkpoint and reversing any migration with its down script. Nothing in these plans requires an irreversible step outside a cloud window.

## 6. Batch index: boundaries, preflight, gate, checkpoint

Standard gates. **Project 1 `STD`:** `make lint`, `make test`, `make test-api`, `make check-gold`, the type check on `app/engine`, and the 60-item smoke replay. **Project 2 `STD`:** `make test`, `make itest`, `make test-rls`; plus `make parity` and `make restart-test` whenever connector, Flink or scorer code changed. Preflight for every batch: clean tree on the batch branch, local stack up (`make up`), previous gate recorded in the ledger.

| Batch | May change | Must not touch | Extra preflight | End-of-batch gate | Why a separate batch |
|---|---|---|---|---|---|
| P1-B00 | `docs/`, `planning/v2/`, `README.md`, `CLAUDE.md` (owner-approved text), the new pin test, a smoke id list, `eval/run.py` (ids-file option only) | `app/`, `eval/sets/`, `infra/` | Owner answers to `VT-01`, `VT-06` | `STD` + smoke replay identical | Freeze before any change |
| P1-B01 | `app/engine/record.py`, `eval/` (new files, `stats.py`), CI workflow, data-contracts doc | Engine behaviour; gold files; `calibration.jsonl` except through its make target | Local database restored | `STD` + scorer and statistics tests + seeded CI failures | Measurement instrument; everything later depends on it |
| P1-B02 | `app/engine/previous.py`, `app/api/schemas.py`, new sets through the promote target | Compiler, retrieval | Outreach approved | `STD` + flag-off equals V1 on stored follow-ups | External engagement; data freeze |
| P1-B03 | New `app/engine/ir/`, `app/agent/`, `eval/agent/`, `eval/systems.py` | `/v1` routes, compiler internals, database schema | Record scorer available | `STD` + property tests + 12 tasks in replay | New subsystem, no schema change |
| P1-B04 | Adaptation files chosen in the batch; release notes | Agent code | Regression limits pass | `STD` + deployed smoke | Deployment and people |
| P1-B05 | Migration `002`, `app/worker/`, `app/api/v2.py`, `app/agent/` loop, retrieval scoped path, UI | `/v1` behaviour, gold | Pre-batch checkpoint; down-migration written first | `STD` + `make test-integration` + resume matrix + race test + isolation properties | Migration and durable-state semantics |
| P1-B10 | `infra/terraform` new modules, `deploy/`, `load/`, `ops/drills/`, runbooks | Application logic | `G6`; plan reviewed | Run tables; teardown checklist | Cloud provisioning |
| P1-B06 | `app/engine/ir/planner.py`, `render/`, `session.py`, `/v2/ask` | Agent loop semantics | `G3` recorded | `STD` + regression limits + renderer golden files | API surface change |
| P1-B07 | `app/agent/reader.py`, `sufficiency.py`, sets | Fast path | — | `STD` + quote property test + development curves | Verification semantics |
| P1-B08 | `docs/security/`, `eval/security/`, defense switch, property tests | Production corpus | Attack sets frozen before defenses | `STD` + zero-violation properties + arm tables | Security |
| P1-B09 | Sets, results, evaluation docs | Any engine, prompt or scorer file | Pre-registration final | Tables with intervals; decision record | Test splits are read once |
| P1-B11 | Docs, release files | Code, except fixes found by the retest | Scorecard inputs present | Full `STD`; scorecard | Release |
| P2-B00 | `docs/`, `planning/v2/`, `README.md`, `CLAUDE.md` (owner-approved), draft-label default | Streaming code, `data/` | — | `STD`; `make results` unchanged except the re-scored line | Freeze before any change |
| P2-B01 | Scorer receive stamp and its optional schema field, replayer jitter flag, `ops/` new files, `contracts/timestamps.md` | The Flink job; feature definitions; existing stamps | Pre-batch checkpoint | `STD` + parity + restart + schema compatibility + 40 accounting runs | Touches the scoring path and a schema; parity is the guard |
| P2-B02 | `services/common/auth.py`, API identity, roles, evidence filter, web login, compose Keycloak | RLS policies; streaming | Visibility decision recorded | `STD` + negative controls + evidence property + rotation | Authentication and authorization |
| P2-B03 | `ops/disorder.py`, dashboards, runbooks, replayer flags | Operator logic; identity | `J1` | Run tables; regression limits | Long experiments |
| P2-B04 | `infra/helm/keycloak`, `ops/cloud_drills.py`, report | Terraform apply logic, guarded targets | `J7`; kind rehearsal green | Session JSON; teardown clean | Cloud provisioning |
| P2-B05 | `stream/connectors/contract_check.py`, `onboarding/reference.py`, `tools/mutate_mapping.py`, tests | Engine `map_record`; existing mappings | `J2`; pre-registration frozen | `STD` + suite tables | New verification subsystem |
| P2-B06 | `onboarding/` | Checks (frozen in B05); connector runtime | `J3` recorded | `STD` + selection tests + development arm table | Algorithmic core |
| P2-B07 | Migration, `onboarding/rollout.py`, routes, connector start-up check, review page | Identity verification code | Pre-batch checkpoint; down-migration first | `STD` + approval negative tests + recorded onboarding | Migration and authorization |
| P2-B08 | Readers, renderers, new bank mappings, FDE files | Checks, thresholds, proposer after freeze | Authors recruited | Per-format tables; `J4`, `J6` | External engagement; frozen comparisons |
| P2-B09 | CI, docs, release files | Product logic | `J7` for a cloud session | Full `STD`; scorecard; teardown | Release |

Checkpoint names: `ckpt/<batch>-pre` before work and `ckpt/<batch>-done` after signoff, as local tags. Pushing is a separate, approved act.

## 7. Recalibration (`R1`)

After `P1-B00`, `P1-B01`, `P2-B00` and `P2-B01`, compute for each: actual ÷ base hours by category; verification failures and minutes to locate each; packet preparation time. Then: multiply every remaining batch's categories by the observed ratios (bounded between 0.7 and 2.0), regenerate the tables from `milestones_B.csv`, and decide in writing whether to keep the scope, apply the cut order (file 05 section 10), or stop at the intermediate releases. Repeat lightly after every fourth batch.

## 8. Templates and packets

| File in `Execution_Packets/` | Use |
|---|---|
| `TEMPLATE_cowork_prep_prompt.md` | Paste into Cowork at step 1; fill the angle-bracket fields |
| `TEMPLATE_claude_code_packet.md` | The shape of every execution packet |
| `TEMPLATE_verification_and_recovery.md` | Step 3 and section 5 as a checklist |
| `TEMPLATE_progress_ledger.md` | Copy to `planning/v2/LEDGER.md` in each repository |
| `P1-B00_packet.md`, `P1-B01_packet.md`, `P2-B00_packet.md`, `P2-B01_packet.md` | Copy-ready; still run step 1 first to confirm no drift |
