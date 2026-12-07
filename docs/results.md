# Results

Every number on this page comes from `eval/results/*.json` and is written by `eval/report.py`
between the AUTO markers. Nothing inside the markers is typed by hand. Each metric shows n and a
95% bootstrap CI (10,000 resamples). System-vs-system differences, when reported, use a
paired bootstrap.

**Tuning discipline:** systems are tuned on the **dev** split only; **test** is run at
milestones. FinanceBench accuracy is judged by an LLM, and the judge's agreement with human
labels (Cohen's kappa, `eval/judges/`) is printed next to it. The narrative judge is
uncalibrated and labelled as such.

<!-- AUTO:START -->
### Accuracy by set

| run | split | set | n | n scored | errors | metric | value | 95% CI | judge |
|---|---|---|---:|---:|---:|---|---:|---|---|
| `2026-11-25T00-43-10Z_baseline-0.2.0_sonnet` | all | numeric | 240 | 240 | 0 sys / 0 judge | accuracy | 4.6% | [2.1, 7.5] | - |
| `2026-11-25T00-43-10Z_baseline-0.2.0_sonnet` | all | financebench | 150 | 150 | 0 sys / 0 judge | accuracy | 24.0% | [17.3, 30.7] | kappa 0.65 (answered rows only) |
| `2026-11-25T00-43-10Z_baseline-0.2.0_sonnet` | all | financebench | 150 | 150 | 0 sys / 0 judge | refusal rate | 69.3% | [62.0, 76.7] | - |
| `2026-11-25T00-43-10Z_baseline-0.2.0_sonnet` | all | financebench | 150 | 150 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 16.7% | [10.7, 22.7] | - |
| `2026-11-25T00-43-10Z_baseline-0.2.0_sonnet` | all | financebench | 150 | 150 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 20.7% | [14.7, 27.3] | - |
| `2026-11-25T00-43-10Z_baseline-0.2.0_sonnet` | all | financebench | 150 | 150 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 20.7% | [14.7, 27.3] | - |
| `2026-11-25T05-46-32Z_baseline-0.2.0_sonnet` | all | narrative | 50 | 50 | 0 sys / 0 judge | gold-point coverage | 40.5% | [28.0, 53.5] | uncalibrated |
| `2026-11-25T05-46-32Z_baseline-0.2.0_sonnet` | all | narrative | 50 | 50 | 0 sys / 0 judge | contradiction rate | 0.0% | [0.0, 0.0] | uncalibrated |
| `2026-11-25T05-46-32Z_baseline-0.2.0_sonnet` | all | narrative | 50 | 50 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 36.0% | [24.0, 50.0] | - |
| `2026-11-25T05-46-32Z_baseline-0.2.0_sonnet` | all | narrative | 50 | 50 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 40.0% | [26.0, 54.0] | - |
| `2026-11-25T05-46-32Z_baseline-0.2.0_sonnet` | all | narrative | 50 | 50 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 40.0% | [26.0, 54.0] | - |
| `2026-11-25T05-46-32Z_baseline-0.2.0_sonnet` | all | unanswerable | 50 | 50 | 0 sys / 0 judge | refusal rate | 94.0% | [86.0, 100.0] | - |
| `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | dev | numeric | 72 | 72 | 0 sys / 0 judge | accuracy | 2.8% | [0.0, 6.9] | - |
| `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | dev | financebench | 45 | 45 | 0 sys / 0 judge | accuracy | 24.4% | [13.3, 37.8] | kappa 0.65 (answered rows only) |
| `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | dev | financebench | 45 | 45 | 0 sys / 0 judge | refusal rate | 68.9% | [55.6, 82.2] | - |
| `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 15.6% | [4.4, 26.7] | - |
| `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 20.0% | [8.9, 33.3] | - |
| `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 20.0% | [8.9, 33.3] | - |
| `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | test | numeric | 168 | 168 | 0 sys / 0 judge | accuracy | 5.4% | [2.4, 8.9] | - |
| `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | test | financebench | 105 | 105 | 0 sys / 0 judge | accuracy | 23.8% | [16.2, 32.4] | kappa 0.65 (answered rows only) |
| `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | test | financebench | 105 | 105 | 0 sys / 0 judge | refusal rate | 69.5% | [61.0, 78.1] | - |
| `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | test | financebench | 105 | 105 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 17.1% | [10.5, 24.8] | - |
| `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | test | financebench | 105 | 105 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 21.0% | [13.3, 28.6] | - |
| `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | test | financebench | 105 | 105 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 21.0% | [13.3, 28.6] | - |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | numeric | 72 | 72 | 0 sys / 0 judge | accuracy | 98.6% | [95.8, 100.0] | - |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | accuracy | 44.4% | [31.1, 60.0] | kappa NOT MEASURED |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | refusal rate | 26.7% | [13.3, 40.0] | - |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 17.8% | [6.7, 28.9] | - |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 22.2% | [11.1, 35.6] | - |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 26.7% | [13.3, 40.0] | - |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | narrative | 15 | 15 | 0 sys / 0 judge | gold-point coverage | 73.3% | [56.7, 86.7] | uncalibrated |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | narrative | 15 | 15 | 0 sys / 0 judge | contradiction rate | 0.0% | [0.0, 0.0] | uncalibrated |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 53.3% | [26.7, 80.0] | - |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 60.0% | [33.3, 86.7] | - |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 93.3% | [80.0, 100.0] | - |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | unanswerable | 15 | 15 | 0 sys / 0 judge | refusal rate | 93.3% | [80.0, 100.0] | - |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | numeric | 72 | 72 | 0 sys / 0 judge | accuracy | 100.0% | [100.0, 100.0] | - |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | financebench | 45 | 45 | 0 sys / 0 judge | accuracy | 11.1% | [2.2, 20.0] | kappa 0.65 (answered rows only) |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | financebench | 45 | 45 | 0 sys / 0 judge | refusal rate | 86.7% | [75.6, 95.6] | - |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 17.8% | [6.7, 28.9] | - |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 17.8% | [6.7, 28.9] | - |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 17.8% | [6.7, 28.9] | - |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | narrative | 15 | 15 | 0 sys / 0 judge | gold-point coverage | 61.7% | [40.0, 81.7] | uncalibrated |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | narrative | 15 | 15 | 0 sys / 0 judge | contradiction rate | 0.0% | [0.0, 0.0] | uncalibrated |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 60.0% | [33.3, 86.7] | - |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 66.7% | [40.0, 86.7] | - |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 66.7% | [40.0, 86.7] | - |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | unanswerable | 15 | 15 | 0 sys / 0 judge | refusal rate | 100.0% | [100.0, 100.0] | - |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | numeric | 168 | 168 | 0 sys / 0 judge | accuracy | 96.4% | [93.5, 98.8] | - |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | financebench | 105 | 105 | 0 sys / 0 judge | accuracy | 17.1% | [10.5, 24.8] | kappa 0.65 (answered rows only) |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | financebench | 105 | 105 | 0 sys / 0 judge | refusal rate | 79.0% | [71.4, 86.7] | - |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | financebench | 105 | 105 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 34.3% | [25.7, 43.8] | - |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | financebench | 105 | 105 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 38.1% | [28.6, 47.6] | - |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | financebench | 105 | 105 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 38.1% | [28.6, 47.6] | - |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | narrative | 35 | 35 | 0 sys / 0 judge | gold-point coverage | 40.7% | [27.9, 54.3] | uncalibrated |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | narrative | 35 | 35 | 0 sys / 0 judge | contradiction rate | 2.9% | [0.0, 8.6] | uncalibrated |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | narrative | 35 | 35 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 54.3% | [37.1, 71.4] | - |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | narrative | 35 | 35 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 65.7% | [48.6, 80.0] | - |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | narrative | 35 | 35 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 65.7% | [48.6, 80.0] | - |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | unanswerable | 35 | 35 | 0 sys / 0 judge | refusal rate | 100.0% | [100.0, 100.0] | - |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | numeric | 72 | 72 | 0 sys / 0 judge | accuracy | 2.8% | [0.0, 6.9] | - |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | accuracy | 28.9% | [15.6, 42.2] | kappa NOT MEASURED |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | refusal rate | 57.8% | [42.2, 71.1] | - |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 15.6% | [4.4, 26.7] | - |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 20.0% | [8.9, 33.3] | - |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 20.0% | [8.9, 33.3] | - |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | narrative | 15 | 15 | 0 sys / 0 judge | gold-point coverage | 43.3% | [23.3, 63.3] | uncalibrated |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | narrative | 15 | 15 | 0 sys / 0 judge | contradiction rate | 0.0% | [0.0, 0.0] | uncalibrated |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 26.7% | [6.7, 46.7] | - |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 40.0% | [13.3, 66.7] | - |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 53.3% | [26.7, 80.0] | - |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | dev | unanswerable | 15 | 15 | 0 sys / 0 judge | refusal rate | 100.0% | [100.0, 100.0] | - |
| `2026-12-05T21-22-12Z_longctx-0.1.0_haiku` | dev | financebench | 45 | 45 | 7 sys / 0 judge | accuracy | 66.7% | [53.3, 80.0] | kappa NOT MEASURED |
| `2026-12-05T21-22-12Z_longctx-0.1.0_haiku` | dev | financebench | 45 | 45 | 7 sys / 0 judge | refusal rate | 4.4% | [0.0, 11.1] | - |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | numeric | 72 | 72 | 0 sys / 0 judge | accuracy | 98.6% | [95.8, 100.0] | - |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | financebench | 45 | 45 | 0 sys / 0 judge | accuracy | 33.3% | [20.0, 46.7] | kappa NOT MEASURED |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | financebench | 45 | 45 | 0 sys / 0 judge | refusal rate | 35.6% | [22.2, 51.1] | - |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 17.8% | [6.7, 28.9] | - |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 22.2% | [11.1, 35.6] | - |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 26.7% | [13.3, 40.0] | - |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | narrative | 15 | 15 | 0 sys / 0 judge | gold-point coverage | 78.3% | [63.3, 91.7] | uncalibrated |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | narrative | 15 | 15 | 0 sys / 0 judge | contradiction rate | 6.7% | [0.0, 20.0] | uncalibrated |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 53.3% | [26.7, 80.0] | - |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 60.0% | [33.3, 86.7] | - |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | narrative | 15 | 15 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 93.3% | [80.0, 100.0] | - |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | dev | unanswerable | 15 | 15 | 0 sys / 0 judge | refusal rate | 93.3% | [80.0, 100.0] | - |
| `2026-12-05T21-36-54Z_engine_nowide-0.7.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | accuracy | 40.0% | [26.7, 53.3] | kappa NOT MEASURED |
| `2026-12-05T21-36-54Z_engine_nowide-0.7.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | refusal rate | 22.2% | [11.1, 35.6] | - |
| `2026-12-05T21-36-54Z_engine_nowide-0.7.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@5 (eval/metrics.py) | 17.8% | [6.7, 28.9] | - |
| `2026-12-05T21-36-54Z_engine_nowide-0.7.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@10 (eval/metrics.py) | 22.2% | [11.1, 35.6] | - |
| `2026-12-05T21-36-54Z_engine_nowide-0.7.0_haiku` | dev | financebench | 45 | 45 | 0 sys / 0 judge | recall@20 (eval/metrics.py) | 26.7% | [13.3, 40.0] | - |

### Judge calibration (FinanceBench correctness judge vs human labels)

| run | kappa | n labeled (answered rows) | vs 0.70 target | rubric | judge model | labels sha256 | source |
|---|---:|---:|---|---|---|---|---|
| `2026-11-25T00-43-10Z_baseline-0.2.0_sonnet` | 0.646 | 46 | below target | correctness-v2 | claude-sonnet-5-5 | `494b5d395281` | eval/judges/kappa.json |
| `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | 0.646 | 46 | below target | correctness-v2 | claude-sonnet-5-5 | `494b5d395281` | eval/judges/kappa.json; labels measured on run 2026-11-25T00-43-10Z_baseline-0.2.0_sonnet, not on this run's rows (same judge and rubric; answer identity not checked by report.py) |
| `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | 0.646 | 46 | below target | correctness-v2 | claude-sonnet-5-5 | `494b5d395281` | eval/judges/kappa.json; labels measured on run 2026-11-25T00-43-10Z_baseline-0.2.0_sonnet, not on this run's rows (same judge and rubric; answer identity not checked by report.py) |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | 0.646 | 46 | below target | correctness-v2 | claude-sonnet-5-5 | `494b5d395281` | eval/judges/kappa.json; labels measured on run 2026-11-25T00-43-10Z_baseline-0.2.0_sonnet, not on this run's rows (same judge and rubric; answer identity not checked by report.py) |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | 0.646 | 46 | below target | correctness-v2 | claude-sonnet-5-5 | `494b5d395281` | eval/judges/kappa.json; labels measured on run 2026-11-25T00-43-10Z_baseline-0.2.0_sonnet, not on this run's rows (same judge and rubric; answer identity not checked by report.py) |

### Cost and latency

| run | mode | composer | questions | total $ | $ / question | p50 ms | p95 ms | ef_search |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-11-25T00-43-10Z_baseline-0.2.0_sonnet` | batch | claude-sonnet-5-5 | 390 | 2.2862 | 0.00586 | NOT MEASURED | NOT MEASURED | 800 |
| `2026-11-25T05-46-32Z_baseline-0.2.0_sonnet` | batch | claude-sonnet-5-5 | 100 | 0.0009 | 0.00001 | NOT MEASURED | NOT MEASURED | 800 |
| `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | replay | claude-sonnet-5-5 | 117 | 0.0000 | 0.00000 | NOT MEASURED | NOT MEASURED | 800 |
| `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | replay | claude-sonnet-5-5 | 273 | 0.0000 | 0.00000 | NOT MEASURED | NOT MEASURED | 800 |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | batch | claude-haiku-5-5 | 147 | 0.0110 | 0.00008 | NOT MEASURED | NOT MEASURED | 800 |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | batch | claude-sonnet-5-5 | 147 | 0.6951 | 0.00473 | NOT MEASURED | NOT MEASURED | 800 |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | batch | claude-haiku-5-5 | 343 | 0.1988 | 0.00058 | NOT MEASURED | NOT MEASURED | 800 |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | batch | claude-haiku-5-5 | 147 | 0.0161 | 0.00011 | NOT MEASURED | NOT MEASURED | 800 |
| `2026-12-05T21-22-12Z_longctx-0.1.0_haiku` | batch | claude-haiku-5-5 | 45 | 0.1749 | 0.00389 | NOT MEASURED | NOT MEASURED | 800 |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | batch | claude-haiku-5-5 | 147 | 0.0059 | 0.00004 | NOT MEASURED | NOT MEASURED | 800 |
| `2026-12-05T21-36-54Z_engine_nowide-0.7.0_haiku` | batch | claude-haiku-5-5 | 45 | 0.0030 | 0.00007 | NOT MEASURED | NOT MEASURED | 800 |

### False refusal on answerable sets

| run | false-refusal rate |
|---|---:|
| `2026-11-25T00-43-10Z_baseline-0.2.0_sonnet` | 83.6% |
| `2026-11-25T05-46-32Z_baseline-0.2.0_sonnet` | 52.0% |
| `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | 83.8% |
| `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | 83.5% |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | 9.1% |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | 32.6% |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | 33.4% |
| `2026-12-05T21-24-31Z_b0-0.2.0_haiku` | 73.5% |
| `2026-12-05T21-22-12Z_longctx-0.1.0_haiku` | 4.4% |
| `2026-12-05T21-38-41Z_engine-0.7.0_haiku_verifier` | 12.1% |
| `2026-12-05T21-36-54Z_engine_nowide-0.7.0_haiku` | 22.2% |

Source: `eval/results/<run_id>.json`. Claims / unsupported-claim rate: NOT MEASURED until the support judge has chunk text to read (M6).

### Engine vs baseline (paired bootstrap)

| engine run | baseline run | split | set | paired n | engine | baseline | difference | 95% CI | p | reading |
|---|---|---|---|---:|---:|---:|---:|---|---:|---|
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | dev | numeric | 72 | 98.6% | 2.8% | +95.8 pp | [90.3, 100.0] | 0.0002 | engine higher |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | dev | financebench | 45 | 44.4% | 24.4% | +20.0 pp | [6.7, 33.3] | 0.0028 | engine higher |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | dev | numeric | 72 | 100.0% | 2.8% | +97.2 pp | [93.1, 100.0] | 0.0002 | engine higher |
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | `2026-11-25T05-47-32Z_baseline-0.2.0_sonnet` | dev | financebench | 45 | 11.1% | 24.4% | -13.3 pp | [-28.9, 0.0] | 0.0954 | no difference shown |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | test | numeric | 168 | 96.4% | 5.4% | +91.1 pp | [86.3, 95.2] | 0.0002 | engine higher |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | `2026-11-25T05-48-47Z_baseline-0.2.0_sonnet` | test | financebench | 105 | 17.1% | 23.8% | -6.7 pp | [-15.2, 1.9] | 0.1658 | no difference shown |

The difference is engine minus baseline on the questions both runs scored; the CI is a paired bootstrap (10,000 resamples) and `reading` only says whether it excludes 0.

### Composer Pareto (accuracy, cost, latency per composer)

| run | split | composer | numeric accuracy | FinanceBench accuracy | narrative coverage | system $ / question (no judge) | p95 ms |
|---|---|---|---:|---:|---:|---:|---:|
| `2026-11-26T00-51-47Z_engine-0.6.1_sonnet` | dev | claude-sonnet-5-5 | 100.0% | 11.1% | 61.7% | 0.00457 | 15350 (dev live sample, n=32) |
| `2026-12-05T21-24-42Z_engine-0.7.0_haiku` | dev | claude-haiku-5-5 | 98.6% | 44.4% | 73.3% | 0.00000 | NOT MEASURED |
| `2026-11-26T01-30-25Z_engine-0.6.1_haiku` | test | claude-haiku-5-5 | 96.4% | 17.1% | 40.7% | 0.00042 | 14100 (dev live sample, n=32) |

Latency sample `2026-11-26T00-56-19Z_engine-0.6.1_sonnet` (engine, claude-sonnet-5-5, dev split, sets numeric, financebench, narrative, unanswerable, n=32 answered, refusals included): p50 5905 ms, p95 15350 ms. Live calls from a laptop that runs the whole engine (embedding and reranking included) against the box's database, so it includes the laptop-to-box network delay and is not a server-side number.

Latency sample `2026-11-26T00-59-58Z_engine-0.6.1_haiku` (engine, claude-haiku-5-5, dev split, sets numeric, financebench, narrative, unanswerable, n=32 answered, refusals included): p50 5736 ms, p95 14100 ms. Live calls from a laptop that runs the whole engine (embedding and reranking included) against the box's database, so it includes the laptop-to-box network delay and is not a server-side number.

The cost column is the system's own spend (judges excluded) on calls the run paid for: planner replies already recorded are served from cassettes at no cost.
The planner cost $0.00008 per question in `2026-11-25T11-00-52Z_intent_planner-claude-haiku-5-5` (batch, dev).

### Retrieval ablation (dev split)

Run `2026-11-25T12-38-14Z_retrieval-ablation`, corpus version 1, 60 questions, plan: oracle: the gold company and fiscal year, not the planner; narrative rows also get their gold chunk's section as the hint (a best case for the boost; FinanceBench PDFs have no section, so that row repeats the one before); reranker `Xenova/ms-marco-MiniLM-L-6-v2`. Latency is client-side wall time per call, including the tunnel and the query embedding; not the serving box's own speed.


**financebench** (hit@k, 95% CI)

| component | n | @1 | @3 | @5 | @8 | vs row above (@8, paired) | p50 ms | p95 ms |
|---|---:|---|---|---|---|---|---:|---:|
| lexical only | 45 | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | - | 19844 | 33756 |
| dense only | 45 | 11.1% [2.2, 20.0] | 15.6% [4.4, 26.7] | 15.6% [4.4, 26.7] | 20.0% [8.9, 33.3] | +20.0 pp [8.9, 33.3] | 572 | 6633 |
| hybrid (RRF) | 45 | 0.0% [0.0, 0.0] | 8.9% [2.2, 17.8] | 15.6% [4.4, 26.7] | 15.6% [4.4, 26.7] | -4.4 pp [-11.1, 0.0] | 21464 | 34267 |
| hybrid + rerank | 45 | 8.9% [2.2, 17.8] | 15.6% [6.7, 26.7] | 15.6% [6.7, 26.7] | 17.8% [6.7, 28.9] | +2.2 pp [-4.4, 11.1] | 19265 | 34973 |
| hybrid + rerank + filters | 45 | 20.0% [8.9, 31.1] | 37.8% [24.4, 51.1] | 44.4% [28.9, 57.8] | 46.7% [31.1, 60.0] | +28.9 pp [15.6, 42.2] | 1192 | 1574 |
| hybrid + rerank + filters + section boost (oracle hint) | 45 | 20.0% [8.9, 31.1] | 37.8% [24.4, 51.1] | 44.4% [28.9, 57.8] | 46.7% [31.1, 60.0] | +0.0 pp [0.0, 0.0] | 1270 | 1565 |

**narrative** (hit@k, 95% CI)

| component | n | @1 | @3 | @5 | @8 | vs row above (@8, paired) | p50 ms | p95 ms |
|---|---:|---|---|---|---|---|---:|---:|
| lexical only | 15 | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | - | 19844 | 33756 |
| dense only | 15 | 20.0% [0.0, 40.0] | 26.7% [6.7, 46.7] | 26.7% [6.7, 46.7] | 33.3% [13.3, 60.0] | +33.3 pp [13.3, 60.0] | 572 | 6633 |
| hybrid (RRF) | 15 | 0.0% [0.0, 0.0] | 13.3% [0.0, 33.3] | 13.3% [0.0, 33.3] | 13.3% [0.0, 33.3] | -20.0 pp [-40.0, 0.0] | 21464 | 34267 |
| hybrid + rerank | 15 | 13.3% [0.0, 33.3] | 20.0% [0.0, 40.0] | 20.0% [0.0, 40.0] | 33.3% [13.3, 60.0] | +20.0 pp [0.0, 40.0] | 19265 | 34973 |
| hybrid + rerank + filters | 15 | 40.0% [13.3, 66.7] | 53.3% [26.7, 80.0] | 60.0% [33.3, 86.7] | 66.7% [40.0, 86.7] | +33.3 pp [13.3, 60.0] | 1192 | 1574 |
| hybrid + rerank + filters + section boost (oracle hint) | 15 | 40.0% [13.3, 66.7] | 53.3% [26.7, 80.0] | 60.0% [33.3, 86.7] | 66.7% [40.0, 86.7] | +0.0 pp [0.0, 0.0] | 1270 | 1565 |

Read with care. FinanceBench hit@k counts only the chunks of the FinanceBench PDF copy: the same passage retrieved from the EDGAR copy of that filing counts as a miss, so these understate evidence retrieval. Each row searches one query (the question); the engine adds a company-and-topics query when its planner returns topics. Rows run in a fixed order with no warm-up, so latency differences between rows do not isolate a component's cost. 'vs row above' compares neighbouring rows, which are not each one added component (dense only does not add to lexical only).

### Retrieval components with the company and year filter on (dev split)

Run `2026-11-25T12-43-19Z_retrieval-ablation-filtered`, corpus version 1, 60 questions, plan: oracle: the gold company and fiscal year, not the planner; narrative rows also get their gold chunk's section as the hint (a best case for the boost; FinanceBench PDFs have no section, so that row repeats the one before); reranker `Xenova/ms-marco-MiniLM-L-6-v2`. Latency is client-side wall time per call, including the tunnel and the query embedding; not the serving box's own speed.


**financebench** (hit@k, 95% CI)

| component | n | @1 | @3 | @5 | @8 | vs row above (@8, paired) | p50 ms | p95 ms |
|---|---:|---|---|---|---|---|---:|---:|
| lexical + filters | 45 | 4.4% [0.0, 11.1] | 8.9% [2.2, 17.8] | 13.3% [4.4, 24.4] | 22.2% [11.1, 35.6] | - | 371 | 614 |
| dense + filters | 45 | 28.9% [15.6, 42.2] | 35.6% [22.2, 51.1] | 37.8% [24.4, 53.3] | 46.7% [31.1, 62.2] | +24.4 pp [11.1, 37.8] | 347 | 387 |
| hybrid + filters | 45 | 11.1% [2.2, 22.2] | 17.8% [6.7, 28.9] | 24.4% [13.3, 37.8] | 26.7% [13.3, 40.0] | -20.0 pp [-35.6, -4.4] | 696 | 926 |
| lexical + filters + rerank | 45 | 17.8% [6.7, 28.9] | 22.2% [11.1, 35.6] | 22.2% [11.1, 35.6] | 24.4% [13.3, 37.8] | -2.2 pp [-6.7, 0.0] | 1072 | 1328 |
| hybrid + filters + rerank | 45 | 20.0% [8.9, 31.1] | 37.8% [24.4, 51.1] | 44.4% [28.9, 57.8] | 46.7% [31.1, 60.0] | +22.2 pp [8.9, 35.6] | 1349 | 1627 |

**narrative** (hit@k, 95% CI)

| component | n | @1 | @3 | @5 | @8 | vs row above (@8, paired) | p50 ms | p95 ms |
|---|---:|---|---|---|---|---|---:|---:|
| lexical + filters | 15 | 40.0% [13.3, 66.7] | 80.0% [60.0, 100.0] | 86.7% [66.7, 100.0] | 86.7% [66.7, 100.0] | - | 371 | 614 |
| dense + filters | 15 | 46.7% [20.0, 73.3] | 46.7% [20.0, 73.3] | 66.7% [40.0, 86.7] | 66.7% [40.0, 86.7] | -20.0 pp [-46.7, 6.7] | 347 | 387 |
| hybrid + filters | 15 | 46.7% [20.0, 73.3] | 66.7% [40.0, 86.7] | 73.3% [53.3, 93.3] | 80.0% [60.0, 100.0] | +13.3 pp [0.0, 33.3] | 696 | 926 |
| lexical + filters + rerank | 15 | 46.7% [20.0, 73.3] | 46.7% [20.0, 73.3] | 60.0% [33.3, 86.7] | 66.7% [40.0, 86.7] | -13.3 pp [-46.7, 20.0] | 1072 | 1328 |
| hybrid + filters + rerank | 15 | 40.0% [13.3, 66.7] | 53.3% [26.7, 80.0] | 60.0% [33.3, 86.7] | 66.7% [40.0, 86.7] | +0.0 pp [-20.0, 20.0] | 1349 | 1627 |

Read with care. FinanceBench hit@k counts only the chunks of the FinanceBench PDF copy: the same passage retrieved from the EDGAR copy of that filing counts as a miss, so these understate evidence retrieval. Each row searches one query (the question); the engine adds a company-and-topics query when its planner returns topics. Rows run in a fixed order with no warm-up, so latency differences between rows do not isolate a component's cost. 'vs row above' compares neighbouring rows, which are not each one added component (dense only does not add to lexical only).
<!-- AUTO:END -->

## Reading the baseline numbers (hand-written; the numbers above are generated)

- **Who checked the gold (ADR-094).** Family E text (60 drafted, 25 kept, all E2; E1 has 0 items, the generator failed), the injected-error set, the 14 legacy year labels and 12 rubric-v3 judge relabels were checked by Claude, not by Shekar; 31 of 35 sampled numeric rows were checked by Shekar, 4 by Claude. None of it is "human-verified". Judge kappa under rubric v3 is **0.685** against the labels as of `453621c` and **0.776** against the labels at HEAD (they differ in one label, fb-01328, changed by Claude); target 0.70; `eval/results/sprint_c_part2b/judge_kappa_v3_two_label_sets.json`.

- **Splits.** `eval/sets/splits.json` (seed 13, 30% dev) now exists. The `00-43` run and the narrative/unanswerable run use `--split all`; the two `replay` rows are the dev (117 questions) and test (273) halves of numeric + FinanceBench. Dev is the number to iterate on; test was run once, at M4 close.
- **Judge calibration is below target, and the labels are not fully blind.** Cohen's kappa is 0.646 on n = 46 (`eval/judges/kappa.json`), under the 0.70 target; it is reported, not tuned. The five disagreements are listed in `eval/judges/drafts/calibration_disagreements.md`. `eval/judges/drafts/calibration_labeled.ai-seed.jsonl` holds an AI-prepared first pass of the same 46 rows; `eval/judges/calibration.jsonl` differs from it on 3 of 46 labels. Treat kappa as "judge vs human labels that started from an AI draft", not as an independent human estimate. How the seed was produced is not recorded in the repo.
- **Kappa covers only the answered FinanceBench rows.** The 46 labeled rows are the answered ones. The other 104 of the 150 are refusals, scored incorrect deterministically with no judge. So the 24.0% accuracy rests on the judge only for its 46 answered rows (36 judged correct), and kappa 0.65 says nothing about the refusals.
- **recall@10 and recall@20 are the same number (20.7%).** The baseline retrieves `top_k` = 8 chunks (`config.top_k` in the results file), so neither can see past rank 8 and they are not separate measurements. recall@8 is NOT MEASURED (only @5, @10 and @20 are computed).
- **False refusal is pooled.** The 83.6% covers the numeric (240) and FinanceBench (150) rows together. Numeric accuracy is low mostly because the baseline refuses: it has retrieval over chunks and no access to XBRL facts.
- **Corpus version.** The `00-43` run predates the harness stamping `corpus_version` (key `corpus_version` is null in its file): NOT MEASURED for it. The three later runs carry `corpus_version` = 1, read from `corpus_state` before and after the run.
- **The replay reproduces the recorded baseline.** Dev + test replay (from the banked cassettes, retrieval re-run against the serving DB at `ef_search` 800) was compared with the `00-43` run for all 390 ids: `correct`, `refused`, `retrieved_top20` and `answer_markdown` are identical for every one. Pooled, the two replays give 11/240 numeric and 36/150 FinanceBench, the same counts as the all-rows run. The comparison was an ad-hoc script run in the session, not a committed check.
- **Narrative (50) and unanswerable (50).** Run `05-46-32` (`sets.narrative`, `sets.unanswerable` in its results file). Gold-point coverage 40.5% and contradiction rate 0.0% are from the narrative judge, which is **uncalibrated** (no human labels; kappa exists only for the FinanceBench correctness judge). A contradiction rate of 0.0% with a CI of [0, 0] means the judge flagged none; it does not show the answers are free of contradictions. Unanswerable refusal rate is the deterministic `refusal is not None` test: 94.0% [86, 100]. The narrative false-refusal rate is 52.0% (`answerable_false_refusal`), so about half of the answerable narrative questions are refused; coverage counts those rows as 0.
- **Narrative recall@10 = recall@20 (40.0%)** for the same reason as FinanceBench: `top_k` = 8. The narrative recall rows are hit@k on `gold_chunk_ids` (one or two chunks per question).
- **This run needed a rerun.** The first narrative/unanswerable attempt (`eval/results/superseded/2026-11-25T05-43-05Z_baseline-0.2.0_sonnet.json`, $0.8084, kept for the record) lost one row, `nar-001`, to a dropped database connection (the SSM tunnel idled out), which scored it as a system failure. Rerunning from the banked cassettes submitted only the missing judge request; that file (`05-46-32`) has 0 errors and cost $0.0009 by itself, so its row in the cost table understates the run. The narrative/unanswerable batch cost $0.8093 in total ($0.8084 + $0.0009, `cost.total_usd` of the two files).
- **Box time.** Start call 2026-11-25T04:58:19Z, stop call 05:50:11Z: 51 min 52 s of wall time. Box dollars are NOT MEASURED.

## Track L: pipeline cost and load (hand-written; every figure names its file)

### Pipeline cost, T1, T2, T2b (2026-12-07)

**Computed from the recorded Glue runs of M1 to M3, not re-run (ADR-099).** File: `docs/milestones/track_l_glue_costs.json`, produced by `scripts/track_l_glue_costs.py` (read-only AWS calls). Dollars are billed DPU-hours times $0.44 (`infra/pricing/glue.yaml`); what was charged to a card is NOT MEASURED (credits zero Cost Explorer's dollar field). Cost Explorer cross-check by usage type and UTC day, not by tag (cost allocation tags cannot be activated in this account): 69.973 DPU-hours in Cost Explorer for 2026-11-19 to 26 against 69.944 from the 26 records (`cost_explorer.total_dpu_hours`, `total_recorded.dpu_hours`).

| figure | value | key in the file |
|---|---|---|
| T1 `raw.fsds_num` rows (25 quarters, 2020q1 to 2026q1) | 83,533,877 | `T1."raw.fsds_num_rows"` |
| T1 `raw.fsds_num` bytes, current snapshot (25 data files) | 1,615,286,668 | `T1."raw.fsds_num_current_snapshot_data_files"` |
| T1 `curated.facts` rows | 23,437,869 | `T1."curated.facts_rows"` |
| T1 `curated.facts` bytes, current snapshot (79 data files) | 844,555,086 | `T1."curated.facts_current_snapshot_data_files"` |
| T1 FSDS source ZIPs staged in S3 (`raw/fsds/`, 125 objects) | 2,530,459,233 bytes | `T1.raw_fsds_zips_s3` |
| T2 full rebuild: `fsds_to_iceberg` + `normalize_facts` | 4.244 DPU-hours, $1.868, 1,527 s of job run time | `T2.dpu_hours`, `T2.cost_usd`, `T2.execution_seconds_sum` |
| T2 per million `curated.facts` rows | $0.0797 | `T2.usd_per_million_facts` |
| T2b embedding, 1,097,376 chunks, 4 waves of 20 x G.1X | 39.986 DPU-hours, $17.594 | `T2b.dpu_hours`, `T2b.cost_usd` |
| T2b per 100k chunks / chunks per minute (whole runs) | $1.603 / 9,150 | `T2b.usd_per_100k_chunks`, `T2b.chunks_per_minute_whole_runs` |
| All 26 recorded Glue runs, M1 to M3 (smokes, failed and stray runs included) | 69.944 DPU-hours, $30.776 (M1 $2.024, M2 $10.021, M3 $18.731) | `total_recorded`, `per_milestone_glue` |

Limits: T1 and T2 cover 25 quarters, not "since 2009q2" as the plan's T1 wording says. T2 is Glue 5.0, not EMR Serverless (ADR-027). `glue:GetJobs` is denied by the Organization SCP, so runs were found per job name; 8 runs of `aml-*` jobs exist in the account (2026-12-02 and 03), are not edgarqa jobs and are not counted.

### Load and live latency, T8 and T7 (2026-12-07, v0.2.1 on the box)

**Generator:** CloudShell us-east-2, k6 (the 1.0.0 pinned in the setup commands, version not recorded in a result file), through CloudFront (`https://d32m8s2vnowo3s.cloudfront.net`); the box is the single serving instance. **T8 uses the server-side stub LLM** (planner, composer, reranker stubbed; the real entity resolution, compiler SQL and retrieval), so it says nothing about model latency. Files: `load/results/T8a.json`, `T8b.json`, `T8c.json`, `T7_live.json` (from `python -m load.parse_k6`, copied from the k6 summaries in `load/results/raw/`).

| test | thresholds | `max_passing_rate` | what the runs show (file) |
|---|---|---|---|
| T8a numeric path, stubbed | p99 < 150 ms, errors < 1%, kept up | **NOT MEASURED** for v0.2.1 (no run passed; its errors include the 242 HTTP 500s of the packaging defect below, so it says nothing about capacity) | At the lowest rate, 25/s: 24.4/s achieved, p99 1,536 ms, errors 1.41%, 14 dropped. From 50/s up the achieved rate plateaued at 36 to 41 requests a second whatever the target (the generator, CloudFront and the box are not separated, so the box is not shown to be the limit), with p50 3.5 s at 50/s growing to 36.7 s at 400/s (`T8a.json`, `runs[]`). |
| T8b cached path, stubbed | p95 <= 100 ms, errors < 1%, kept up | **200 requests/s** | 50/s: p95 11 ms; 100/s: p95 10 ms; 200/s: achieved 199.6/s, p50 7 ms, p95 44 ms, p99 216 ms, 0.01% errors. At 400/s it achieved 212/s with 10,398 dropped and p95 8.4 s (`T8b.json`). |
| T8c retrieval path, stubbed | errors < 1%, kept up | **NOT MEASURED** (no run passed) | Every rate failed: even at 5/s, 1.8/s achieved, p50 33 s, errors 14.2%; at 80/s errors 100%, p50 60 s (the k6 timeout) (`T8c.json`). The cause is not diagnosed. |
| T7 live sample, 20 asks, one user, Haiku writer | none set on the command line; the parser default of 1% errors was applied and it did not pass | not applicable | k6 saw 4 of 20 fail (20%), p50 16.5 s, p95 60.0 s (the timeout) (`T7_live.json`). See below for what the server logged. |

**T8a errors include a packaging defect, not only capacity.** The API log (`load/results/box_log_counts_2026-12-07.json`, counts read from `docker logs` on the box and typed in; the log itself is not kept) holds 242 HTTP 500s, each `FileNotFoundError: /app/eval/gen/numeric_metrics_verified.txt`, all between 06:04Z and 06:12Z, the T8a runs. The image excludes `eval/gen` (`.dockerignore`) while the compiler reads that file when a fallback needs the verified-metrics list (`app/engine/plan/catalog.py` `VERIFIED_PATH`, `compiler.py` `verified()`). The stub planner picks a metric by hash of the question (`app/api/stubs.py`), which is how the load run reached such a fallback (an inference from the traceback, not shown by a separate test). A real question that reaches the same fallback would get the same 500. No 500 was seen outside that window in the 4 hours of log read, but a 500 leaves no row in `usage_log`, so that is the only evidence. The same log has 98 HTTP 503s in the last 6 hours, cause not looked at (a 503 is also a designed answer, ADR-070). The k6 error counts of T8a come to about 413 requests (error rate times requests, over the 7 runs) against 340 5xx in the log, so the errors are not fully reconciled.

**T7, from the server** (`load/results/T7_server_side_2026-12-07.json`, a read-only query on the box over the T7 window, non-stub rows): 18 answers (9 numeric, 9 narrative), p50 18.4 s, p95 25.8 s, API cost $0.718 (narrative $0.688, numeric $0.030). Numeric p50 3.0 s (p95 19.2 s), narrative p50 21.7 s (p95 30.4 s). Stage p50 across the 18: `engine.plan` 1.1 s, `engine.retrieve` 3.8 s (11 asks), `engine.compose` 11.2 s (16 asks), `engine.compile` 21 ms (9 asks); `api.cache` encloses the engine, so its time is not additional. The first two numeric asks took 19.0 s and 19.4 s (server `latency_ms`, read from `usage_log` and not saved; the other seven numeric asks took between 0.9 s and 3.7 s) and the cause is not diagnosed. Two asks were refused with HTTP 429 at 06:30Z (`box_log_counts_2026-12-07.json`): with a burst of 15 and 60 an hour, 18 answers plus the 2 refusals went through the bucket in about 3 minutes (06:27 to 06:30 in the access log), so the bucket ran dry at ask 19 at the earliest. k6 counted 4 failures; the other 2 are not reconciled with the server log (k6 shows a p95 of 60 s, the server's longest answer was 34.6 s). `api.cache` appears to enclose the engine (its time is about the engine's plus the rest), so stage times are not additive. So the live sample is 18 answers, not 20 and not 50.
**All real asks so far** (`load/results/latency_report_2026-12-07.json`, `make latency-report` on the box, 32 non-stub requests: smoke asks, T7 and earlier days): numeric uncached p50 3.8 s, p95 19.1 s (n 15); narrative uncached p50 20.0 s, p95 27.9 s (n 14); out-of-scope p50 1.3 s (n 2). `eval/results/users/2026-12-07_usage.json` (`usage-report --exclude-tenant`, run after v0.2.2): **0 users and 0 questions are real.** Every tenant that has asked a question is internal (smoke, smoke-2, smoke-ingest, smoke-ingest-2, smoke-v020, smoke-v022, `load-test (Track L)`, and tester-20, the owner's phone) and is left out of every user metric; 37 questions were excluded. So n_users 0, refusal rate, cache hit rate, latency and helpful rate are all NOT MEASURED as user figures. (An earlier version of this file, run before the exclusion, read 5 users and 32 questions; those were all internal and it is replaced.)
**API spend** (`make llm-spend` on the box): 2026-12-06 $0.2006 over 7 requests; 2026-12-07 $0.8675 over 25 requests (it includes the T7 sample and the v0.2.1 smoke asks).

### v0.2.2 fix of the packaging defect and what is still unmeasured (2026-12-07)

ADR-102. v0.2.2 (deploy run 47768346437, `/v1/health` version 0.2.2, container image `edgarqa-api:2d456d6c1eb1`) carries `eval/gen/numeric_metrics_verified.txt`; in the running container `verified_metrics_in(load_catalog())` loads 17 metrics. Smoke through CloudFront (`eval/results/sprint_c_part2b/smoke_2026-12-07_v0.2.2.json`): 120 stubbed asks of the T8a shape (48 of them gross-margin or operating-margin questions, the metrics whose stub asks reached the fallback) all returned 200, and 5 real margin questions returned 200. From the box log since the container started (read on the box, not saved as a file): 125 `POST /v1/ask`, all 200, 0 `FileNotFoundError`, 0 `unhandled error`. The question that 500ed in the T8a run is not recoverable (a 500 leaves no `usage_log` row and the access log has no question text), so no individual 500ed question was replayed; whether each smoke ask reached the fallback was not measured separately. **T8a is not re-run: it stays NOT MEASURED for v0.2.1, and it is not measured for v0.2.2 either until it is run.** The real answers: Apple gross margin FY2023 44.1% [1] and Microsoft operating margin FY2023 41.8% [1] (answers); Exxon Mobil gross margin FY2022 and Walmart operating margin FY2021 refused (Walmart: two candidate revenue tags disagreed); Pfizer gross margin FY2022 read "was (not computed) ." and was marked refused. Those three are engine behaviour that this change did not touch; they are not diagnosed here.
