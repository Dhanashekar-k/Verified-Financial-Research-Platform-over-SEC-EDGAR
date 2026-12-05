# M7: Learned query router (the ML component), as built (fast track, ADR-074)

**Status:** code, tests and the stub-data run are done (Sprint R, 2026-12-05). Nothing real is trained or measured yet: the label job, the training run and the tau sweep need paid batch calls and the pool from the `analyst_v2` generator (Sprint B / Sprint C). Every result below is `NOT MEASURED` until those run.

## 1. Goal

The route decides which pipeline runs and which model is paid for:

| Route | Planner decides everything (default) | With a confident classifier |
|---|---|---|
| out_of_scope | planner call, then a templated refusal | **no LLM call**: templated refusal |
| narrative | planner (Haiku), retrieval, composer (Sonnet) | **no planner call** when the rules place company and years; retrieval; composer (Sonnet) |
| numeric | planner, compiler **and** retrieval, composer (Sonnet) | planner, compiler, **Haiku composer, no retrieval** |
| hybrid | planner, both, Sonnet | unchanged |

The classifier input is the bge-small query embedding the engine already computes for dense retrieval, so a routing decision costs one ONNX call (CPU, one thread). Its p99 latency is reported by the training run (stub-data value is a code check, not a measurement).

## 2. What exists

| Piece | Where | Notes |
|---|---|---|
| Question pool and out-of-scope draws | `eval/sets/drafts/router_pool.jsonl` (written by the `analyst_v2` generator in Sprint B), `eval/sets/drafts/router_oos.jsonl` (`ml/router/oos.py`) | disjoint from every eval, legacy and FinanceBench question and the planner few-shots; `assert_disjoint` stops on an overlap |
| Labels | `ml/router/label_job.py`, `make router-label` | the **planner's `intent`** is the label (distillation); batch mode only; prints the token and dollar estimate and spends nothing without `CONFIRM=1` |
| Data | `ml/router/data.py` | group split (template, else source) 60/20/20, every class in every part, near-duplicate drop at cosine 0.92 against val and test, data hash |
| Models | `ml/router/model_fns.py` (Shekar-owned stub: `fit_model`, `evaluate_model`) | majority floor, logistic regression, gradient boosting on frozen embeddings |
| Calibration | same file | temperature scaling on val; ECE (15 bins) before and after, on test |
| Export | `ml/router/export_onnx.py` | skl2onnx; equivalence test against scikit-learn on 1,000 vectors, tolerance 1e-5 |
| Training | `ml/router/train.py`, `make router-train SEED=13` (`STUB=1` for planted data) | MLflow file store `ml/router/mlruns/`; report `eval/results/router/<date>_seed<S>_train.json`; artifacts `artifacts/router/v<n>/` (`model.onnx`, `labels.json`, `calibration.json`, `card.md`) |
| Cascade | `app/engine/router/cascade.py` (Shekar-owned stub) | `Cascade(classifier, tau).route(embedding, question, fallback=None) -> Route(label, source, confidence, top)`; classifier decides at `max_p >= tau`, else the planner |
| Classifier | `app/engine/router/classifier.py` | loads the ONNX artifacts, applies the temperature |
| Narrative rules | `app/engine/router/rules.py` | company by the index, fiscal years by regex; declines relative wording, quarters, unknown companies (the planner then plans) |
| Engine | `app/engine/engine.py` | a `route` span (`model=router-onnx`, tokens 0, cost 0, `route`, `route_source`, `route_conf`, `tau`); off by default and byte-identical; follow-up turns are not routed |
| Eval | `eval/run.py --router planner|onnx+llm@<tau> --router-dir <dir>` | per-question `route_source`, `route_conf`; `config.router` |
| Sweep | `ml/router/sweep.py`, `make router-sweep` | dev only; per tau: local share, accuracy per set, paired bootstrap difference to the planner baseline, cost, p95 latency (`NOT MEASURED` unless a live run) |

## 3. Differences from the first plan, on purpose

- **Labels come from the planner, not a hand-labelled test set.** The router replaces the planner's route decision, so agreement with the planner is the thing to learn; the end-to-end tau sweep decides whether that is good enough. `eval/sets/router_test.jsonl` (Shekar's real-question labels) is still welcome: `train.py` adds a `real_test` block when it exists. The held-out split in the report is whole pool groups of synthetic questions with planner labels, so it is inflated by construction and is labelled as such in the report and the card.
- **No TF-IDF model, no MLP, no fine-tuned encoder** (fast track). Models are the majority floor, logistic regression and gradient boosting on frozen embeddings. HistGradientBoosting is not used: skl2onnx cannot export it.
- **No paraphrase or Sonnet-teacher stage.** One batch call per question by the existing Haiku planner.
- **`llm` fallback is the existing planner.** The numeric route uses the Haiku composer and skips text retrieval; hybrid and narrative are unchanged.

## 4. How to run it (Sprint B and C, money gates)

1. `make router-label` prints the estimate. After approval: `make router-label CONFIRM=1` (batch, then rerun until the batch returns).
2. `make router-train SEED=13` (local, $0): report, artifacts, MLflow run.
3. Sprint C: `make router-sweep` prints the dev runs it needs (`planner` and a grid of tau), runs them in batch with `CONFIRM=1`, and `python -m ml.router.sweep --aggregate ...` writes `eval/results/router/tau_sweep.json`. The knee rule is fixed before the sweep: the tau with the largest local share whose paired accuracy difference to the planner baseline has a 95% lower bound of at least -0.02; ties go to the higher tau. The choice and its ADR belong to Sprint C. The test split is not touched.

## 5. Definition of done (fast track)

- [x] Code, contracts (05) and unit tests; ONNX equivalence test green on stub data.
- [x] Default off; with no router configured the engine path and results are unchanged.
- [ ] Real labels, real training run: macro-F1 per model and the majority floor, per-class P/R/F1, confusion matrix, ECE before and after: **NOT MEASURED**.
- [ ] p99 routing latency on the real model: **NOT MEASURED** (the stub run measures plumbing only).
- [ ] tau from the end-to-end dev sweep, T12 with paired bootstrap intervals: **NOT MEASURED**.

## 6. Pitfalls kept in view

- Planner labels carry the planner's mistakes; a router that matches it perfectly is as wrong as it is. The sweep scores outcomes, not agreement.
- Template leakage inflates val: groups are split whole and near-duplicates are dropped; the count dropped is in the report.
- Error cost is not symmetric (numeric sent down narrative loses the number; hybrid sent down narrative may cost nothing). The report carries the confusion matrix; the sweep carries the cost.
- The planner is still needed on the numeric route; the saving is the dropped retrieval and the cheaper composer, and the planner calls avoided on out_of_scope and rule-planned narrative questions.
