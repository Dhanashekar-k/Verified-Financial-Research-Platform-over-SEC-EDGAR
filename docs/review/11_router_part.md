# Router, Sprint C part 1.5 (step 6): calibration refit, router-only tau sweep, out-of-scope check

**Caveat on every table below: held-out rows are synthetic and planner-labelled.** The 615 test questions are whole
template groups from the pool, labelled with the planner's own `intent`. They say how well the router learned the
planner's routing on unseen templates, not how it does on real questions (`real_test` is NOT MEASURED).

Source of every number: `eval/results/router/2026-12-06_seed13_recalibrate.json` (written by
`uv run python -m ml.router.recalibrate --seed 13`; the file name's date is UTC). The run first reproduces the existing
report (`2026-12-05_seed13_train_stratified.json`, `models.logreg`) to 1e-9: test macro-F1, temperature and
test ECE after temperature are identical (`reproduces_existing_report.identical = true`). Same seed 13, same stratified
split, same 615 test rows. Nothing under `artifacts/` was written or changed.

## What changed

- New `ml/router/recalibrate.py` (calibrators, grouped out-of-fold comparison, router-only tau sweep, out-of-scope
  candidate check) and `tests/unit/ml/test_router_recalibrate.py` (9 tests, pure functions on planted data).
- No change to `model_fns.py`, `cascade.py`, `classifier.py`, `train.py`, or the served artifacts. Nothing was adopted
  (see 1 and 3), so nothing needed changing there.

## 1. Calibration refit on val only

Fit on val only (723 rows, 12 template groups); test never fitted on. Candidates: temperature (existing) and Platt
scaling of the top-class confidence (`sigmoid(a * logit(conf) + b)`). Rule, written before the run: lower
out-of-fold ECE on val (4 folds, whole groups left out); temperature wins unless Platt is better by more than 0.005.

| calibration | ECE val, in sample | ECE val, out of fold | ECE test (held-out) |
|---|---|---|---|
| none (before) | 0.132 | n/a | 0.044 |
| temperature, T = 1.804 (the one served) | 0.039 | 0.069 | **0.160** |
| Platt, a = 0.566, b = -0.330 | 0.059 | 0.157 | not computed (not chosen) |

Keys: `calibration.methods.{none,temperature}.{ece_val,ece_test}`, `calibration.choice.table.*.{ece_val_in_sample,
ece_val_out_of_fold,params}`, `calibration.chosen`.

**Chosen: temperature.** Its out-of-fold val ECE (0.069) is far below Platt's (0.157), so Platt loses by the rule; Platt
also has one more parameter. Consequence, stated plainly: refitting temperature on the same val rows gives the same T
(1.8037), so **held-out ECE after calibration stays 0.160**. This refit does not fix it, and no val-fitted method will:
the problem is val versus test, not the method. Top-class accuracy is 0.705 on val and 0.870 on test
(`top_class_accuracy`), so val's 12 groups are much harder than test's, and any calibrator fitted there softens test
confidences too much (uncalibrated test ECE is 0.044, better than every val-fitted option). Choosing "none" because
it scores best on test would be tuning on held-out rows; I did not. Fixes that would be legitimate, not done here:
more out-of-scope and other templates in val (new wordings), or fitting calibration on pooled leave-template-out
predictions over train+val (more groups, but no longer "val only"), or leaving calibration to the end-to-end tau sweep
(ADR-074: tau comes from there anyway).

## 2. Router-only tau sweep on the held-out rows (no tau chosen)

Cascade rule: classifier decides when calibrated top probability >= tau, else the planner decides (the LLM fallback
route). Calibration here is the served temperature (T = 1.804). Shares are of all 615 rows. "Decided" metrics score
the classifier on the rows it decides; macro-F1 (all rows) assumes the planner returns the row's label on deferred
rows, true by construction because the label is the planner's intent, so it says nothing about the planner on real
questions. Out-of-scope (OOS) recall: share of the 46 OOS rows the classifier itself routed to out_of_scope; the rest
are deferred to the planner or misrouted to another route. Caveat: held-out rows are synthetic and planner-labelled.

| tau | share classifier | numeric | narrative | hybrid | out_of_scope | planner (LLM) | acc decided | macro-F1 decided | macro-F1 all (planner agrees) | OOS recall routed | OOS deferred | OOS misrouted | false refusals (rows) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.50 | 0.857 | 0.223 | 0.416 | 0.192 | 0.026 | 0.143 | 0.907 | 0.850 | 0.892 | 0.326 | 0.413 | 0.261 | 1 |
| 0.60 | 0.678 | 0.167 | 0.343 | 0.145 | 0.023 | 0.322 | 0.969 | 0.939 | 0.968 | 0.304 | 0.587 | 0.109 | 0 |
| 0.70 | 0.501 | 0.127 | 0.249 | 0.102 | 0.023 | 0.499 | 0.981 | 0.968 | 0.986 | 0.304 | 0.652 | 0.043 | 0 |
| 0.80 | 0.392 | 0.104 | 0.193 | 0.072 | 0.023 | 0.608 | 0.983 | 0.978 | 0.992 | 0.304 | 0.674 | 0.022 | 0 |
| 0.90 | 0.207 | 0.067 | 0.098 | 0.020 | 0.023 | 0.793 | 1.000 | 1.000 | 1.000 | 0.304 | 0.696 | 0.000 | 0 |
| 0.95 | 0.083 | 0.024 | 0.034 | 0.002 | 0.023 | 0.917 | 1.000 | 1.000 | 1.000 | 0.304 | 0.696 | 0.000 | 0 |
| 0.99 | 0.002 | 0.000 | 0.000 | 0.000 | 0.002 | 0.998 | 1.000 | 0.250 (1 row; meaningless) | 1.000 | 0.022 | 0.978 | 0.000 | 0 |

Keys: `tau_sweep.by_calibration.temperature[i].{tau, share_classifier, share_routed.*, share_planner, accuracy_decided,
macro_f1_decided, macro_f1_if_planner_agrees, oos_recall_routed, oos_deferred_to_planner, oos_misrouted_to_other,
false_refusals}`; each row also carries `caveat`. The same file has the sweep for uncalibrated probabilities
(`by_calibration.none`) for comparison; calibration mostly shifts the tau axis. The grid is `ml.router.sweep.DEFAULT_TAUS`
plus 0.99. OOS recall routed plateaus at 0.304 (14 of 46) for tau 0.6 to 0.95: the other OOS rows are either confidently
misrouted (mostly to numeric) or deferred to the planner. At tau 0.5, 0.261 of OOS rows are misrouted, so a lower tau
sends more OOS questions down the numeric path. No tau is chosen here; that is the end-to-end sweep (part 2).

## 3. Cheap out-of-scope recall change: tried, not adopted

Candidates: extra class weight on out_of_scope (x1, x2, x4, on top of `balanced`) and a multiplier on the OOS
probability at decision time (x1, x2, x4); C fixed at the production value (100). Scored by leave-template-out CV over
train+val (6 folds, 41 groups), never on test (val alone has recall 0.85 already and only 4 OOS templates, so it
cannot rank them). Rule before the run: adopt only if CV macro-F1 beats the baseline by 0.01.

| candidate (weight, multiplier) | CV macro-F1 | CV OOS recall | CV OOS precision |
|---|---|---|---|
| baseline (1, 1) | 0.877 | 0.904 | 0.967 |
| (1, 2) | 0.878 | 0.948 | 0.936 |
| (2, 1) | 0.878 | 0.930 | 0.951 |
| (4, 1), the CV-best | 0.879 | 0.939 | 0.931 |
| (4, 4) | 0.860 | 0.961 | 0.792 |

(all 9 in `out_of_scope_change.cv_candidates`.) CV gain of the best over the baseline is 0.0019, under the 0.01 margin,
so **not adopted**: recall rises, but precision falls by about as much (more in-scope questions refused), and macro-F1
does not move. Held-out, scored once for the CV-best candidate only (`out_of_scope_change.held_out_*`), same 615 rows:

| | macro-F1 | accuracy | OOS recall | OOS precision | OOS rows routed numeric |
|---|---|---|---|---|---|
| baseline (served) | 0.808 | 0.870 | 0.500 | 0.920 | 20 |
| CV-best (4, 1), not adopted | 0.809 | 0.863 | 0.565 | 0.839 | 18 |

A small recall gain (23 to 26 of 46) at lower precision; not worth a model change on its own. The gap between CV recall
(0.90) and held-out recall (0.50) says the held-out 5 OOS templates are harder than the average template, not that
the model is failing on most. The label noise in ADR-086 (the planner calls 24 of 300 OOS draws numeric) bounds what
any router can learn here. Not tried: a feature tweak, more OOS templates (needs new wordings, a labelling job), a
real-question set.

## 4. Checks

- `uv run pytest tests/unit -q -k "router"`: 70 passed, 4396 deselected.
- `uv run ruff check ml app/engine/router tests/unit/ml`: all checks passed; `ruff format` applied to the two new files.
- `uv run mypy --strict app/engine`: success, no issues in 45 source files. `ml/` is not under the strict gate;
  `mypy ml/router/recalibrate.py` reports no errors in the new file (pre-existing ones are in `ml/router/data.py`).

## Skipped, and why

- Installing a new calibration in `artifacts/router/`: none was chosen over the served one, so there is nothing to install.
- Held-out ECE for Platt: not chosen, so not computed (held-out is reported once, for the chosen method).
- Real-question router test, new OOS templates, end-to-end tau: outside this step (part 2 / Shekar's labels).
