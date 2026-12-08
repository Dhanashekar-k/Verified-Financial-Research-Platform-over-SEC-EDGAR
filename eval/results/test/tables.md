## Test split, run once (Sprint D)

`analyst_v2` test is a first look. numeric, FinanceBench, narrative and unanswerable are a **second look** (M5 scored them on 2026-11-26, `docs/milestones/M05-report.md`). B1 is told which filing to read; the engine is not.

### Correct / wrong / abstained

| questions | B0 | B1 | engine | engine+verifier | engine_nosql | engine_nocalc | engine_noscope | engine_nowide | engine+router@0.7 |
|---|---|---|---|---|---|---|---|---|---|
| A lookup and period mechanics (n 76) | 10 / 0 / 66 | 29 / 12 / 31 +err 4 | 73 / 0 / 3 | 73 / 0 / 3 | 1 / 52 / 23 | 73 / 0 / 3 | 73 / 0 / 3 | 73 / 0 / 3 | 73 / 0 / 3 |
| B change over time (n 64) | 2 / 7 / 55 | n/a | 62 / 1 / 1 | 62 / 1 / 1 | 10 / 25 / 29 | 63 / 0 / 1 | 62 / 1 / 1 | 62 / 1 / 1 | 62 / 1 / 1 |
| C derived ratios (n 80) | 12 / 3 / 65 | 46 / 14 / 18 +err 2 | 68 / 12 / 0 | 67 / 12 / 1 | 15 / 20 / 45 | 66 / 14 / 0 | 68 / 12 / 0 | 68 / 12 / 0 | 68 / 12 / 0 |
| D cross-company (n 73) | 0 / 1 / 72 | n/a | 48 / 24 / 1 | 39 / 33 / 1 | 3 / 40 / 30 | 50 / 22 / 1 | 48 / 24 / 1 | 48 / 24 / 1 | 48 / 24 / 1 |
| E text and explanation (n 17) | 9 / 4 / 4 | 8 / 5 / 4 | 12 / 5 / 0 | 15 / 2 / 0 | 12 / 5 / 0 | 15 / 2 / 0 | 11 / 6 / 0 | 15 / 2 / 0 | 12 / 5 / 0 |
| F robustness (n 77) | 5 / 4 / 68 | 29 / 4 / 18 +err 4 +n/a 22 | 31 / 6 / 40 | 32 / 5 / 40 | 13 / 14 / 50 | 32 / 6 / 39 | 31 / 6 / 40 | 31 / 4 / 42 | 31 / 6 / 40 |
| analyst_v2 A-F (single turn) (n 387) | 38 / 19 / 330 | 112 / 35 / 71 +err 10 +n/a 159 | 294 / 48 / 45 | 288 / 53 / 46 | 54 / 156 / 177 | 299 / 44 / 44 | 293 / 49 / 45 | 297 / 43 / 47 | 294 / 48 / 45 |
| G multi-turn, by turn (n 60) | 1 / 3 / 56 | n/a | 36 / 24 / 0 | 33 / 27 / 0 | 1 / 29 / 30 | 40 / 20 / 0 | 36 / 24 / 0 | 36 / 24 / 0 | 36 / 24 / 0 |
| analyst_v2 A-G (as the dev reports pool it) (n 447) | 39 / 22 / 386 | 112 / 35 / 71 +err 10 +n/a 219 | 330 / 72 / 45 | 321 / 80 / 46 | 55 / 185 / 207 | 339 / 64 / 44 | 329 / 73 / 45 | 333 / 67 / 47 | 330 / 72 / 45 |
| numeric (legacy, second look) (n 168) | 12 / 6 / 150 | n/a | 160 / 5 / 3 | 156 / 8 / 4 | 8 / 63 / 97 | 163 / 3 / 2 | 160 / 5 / 3 | 160 / 5 / 3 | 160 / 5 / 3 |
| FinanceBench (second look) (n 105) | 30 / 8 / 67 | 74 / 10 / 2 +err 19 | 68 / 25 / 12 | 62 / 30 / 13 | 64 / 30 / 11 | 54 / 39 / 12 | 61 / 25 / 19 | 64 / 23 / 18 | 68 / 25 / 12 |

**Who checked the gold (ADR-094).** Family E is LLM-drafted and Claude-reviewed, not human-verified. Of 35 sampled numeric rows of `analyst_v2` 31 were checked by the owner and 4 by Claude. 14 legacy fiscal-year labels (10 of them in test, in numeric and narrative) and 12 judge relabels were checked by Claude.

FinanceBench, E and F4 are judged by a model. Correctness judge against 46 labelled FinanceBench answers: kappa **0.685** on the owner's labels only, **0.776** with the labels at HEAD, where one was changed by Claude (`eval/results/sprint_c_part2b/judge_kappa_v3_two_label_sets.json`, ADR-094). Not measured on test answers. The narrative judge is uncalibrated; F4 judge agreement is NOT MEASURED.

### Rates, % of scored questions [95% bootstrap CI]: correct, then wrong

| questions | B0 | B1 | engine | engine+verifier | engine_nosql | engine_nocalc | engine_noscope | engine_nowide | engine+router@0.7 |
|---|---|---|---|---|---|---|---|---|---|
| A lookup and period mechanics, correct | 13.2 [6.6, 21.1] | 38.2 [27.6, 48.7] | 96.1 [90.8, 100.0] | 96.1 [90.8, 100.0] | 1.3 [0.0, 3.9] | 96.1 [90.8, 100.0] | 96.1 [90.8, 100.0] | 96.1 [90.8, 100.0] | 96.1 [90.8, 100.0] |
| A lookup and period mechanics, wrong | 0.0 [0.0, 0.0] | 15.8 [7.9, 25.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 68.4 [57.9, 78.9] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| B change over time, correct | 3.1 [0.0, 7.8] | - | 96.9 [92.2, 100.0] | 96.9 [92.2, 100.0] | 15.6 [7.8, 25.0] | 98.4 [95.3, 100.0] | 96.9 [92.2, 100.0] | 96.9 [92.2, 100.0] | 96.9 [92.2, 100.0] |
| B change over time, wrong | 10.9 [4.7, 18.8] | - | 1.6 [0.0, 4.7] | 1.6 [0.0, 4.7] | 39.1 [26.6, 51.6] | 0.0 [0.0, 0.0] | 1.6 [0.0, 4.7] | 1.6 [0.0, 4.7] | 1.6 [0.0, 4.7] |
| C derived ratios, correct | 15.0 [7.5, 23.8] | 57.5 [46.2, 67.5] | 85.0 [76.2, 92.5] | 83.8 [75.0, 91.2] | 18.8 [11.2, 27.5] | 82.5 [73.8, 90.0] | 85.0 [76.2, 92.5] | 85.0 [76.2, 92.5] | 85.0 [76.2, 92.5] |
| C derived ratios, wrong | 3.8 [0.0, 8.8] | 17.5 [10.0, 26.2] | 15.0 [7.5, 23.8] | 15.0 [7.5, 23.8] | 25.0 [16.2, 35.0] | 17.5 [10.0, 26.2] | 15.0 [7.5, 23.8] | 15.0 [7.5, 23.8] | 15.0 [7.5, 23.8] |
| D cross-company, correct | 0.0 [0.0, 0.0] | - | 65.8 [54.8, 76.7] | 53.4 [42.5, 64.4] | 4.1 [0.0, 9.6] | 68.5 [57.5, 79.5] | 65.8 [54.8, 76.7] | 65.8 [54.8, 76.7] | 65.8 [54.8, 76.7] |
| D cross-company, wrong | 1.4 [0.0, 4.1] | - | 32.9 [21.9, 43.8] | 45.2 [34.2, 56.2] | 54.8 [43.8, 65.8] | 30.1 [20.5, 41.1] | 32.9 [21.9, 43.8] | 32.9 [21.9, 43.8] | 32.9 [21.9, 43.8] |
| E text and explanation, correct | 52.9 [29.4, 76.5] | 47.1 [23.5, 70.6] | 70.6 [47.1, 88.2] | 88.2 [70.6, 100.0] | 70.6 [47.1, 88.2] | 88.2 [70.6, 100.0] | 64.7 [41.2, 88.2] | 88.2 [70.6, 100.0] | 70.6 [47.1, 88.2] |
| E text and explanation, wrong | 23.5 [5.9, 47.1] | 29.4 [11.8, 52.9] | 29.4 [11.8, 52.9] | 11.8 [0.0, 29.4] | 29.4 [11.8, 52.9] | 11.8 [0.0, 29.4] | 35.3 [11.8, 58.8] | 11.8 [0.0, 29.4] | 29.4 [11.8, 52.9] |
| F robustness, correct | 6.5 [1.3, 13.0] | 52.7 [40.0, 65.5] | 40.3 [29.9, 51.9] | 41.6 [29.9, 53.2] | 16.9 [9.1, 26.0] | 41.6 [29.9, 53.2] | 40.3 [29.9, 51.9] | 40.3 [29.9, 51.9] | 40.3 [29.9, 51.9] |
| F robustness, wrong | 5.2 [1.3, 10.4] | 7.3 [1.8, 14.5] | 7.8 [2.6, 14.3] | 6.5 [1.3, 13.0] | 18.2 [10.4, 27.3] | 7.8 [2.6, 14.3] | 7.8 [2.6, 14.3] | 5.2 [1.3, 10.4] | 7.8 [2.6, 14.3] |
| analyst_v2 A-F (single turn), correct | 9.8 [7.0, 12.9] | 49.1 [43.0, 55.7] | 76.0 [71.6, 80.1] | 74.4 [69.8, 78.8] | 14.0 [10.6, 17.6] | 77.3 [73.1, 81.4] | 75.7 [71.3, 79.8] | 76.7 [72.4, 80.9] | 76.0 [71.6, 80.1] |
| analyst_v2 A-F (single turn), wrong | 4.9 [2.8, 7.2] | 15.4 [11.0, 20.2] | 12.4 [9.3, 15.8] | 13.7 [10.3, 17.3] | 40.3 [35.4, 45.2] | 11.4 [8.3, 14.5] | 12.7 [9.3, 16.0] | 11.1 [8.0, 14.5] | 12.4 [9.3, 15.8] |
| G multi-turn, by turn, correct | 1.7 [0.0, 5.0] | - | 60.0 [48.3, 71.7] | 55.0 [43.3, 68.3] | 1.7 [0.0, 5.0] | 66.7 [55.0, 78.3] | 60.0 [48.3, 71.7] | 60.0 [48.3, 71.7] | 60.0 [48.3, 71.7] |
| G multi-turn, by turn, wrong | 5.0 [0.0, 11.7] | - | 40.0 [28.3, 51.7] | 45.0 [31.7, 56.7] | 48.3 [36.7, 61.7] | 33.3 [21.7, 45.0] | 40.0 [28.3, 51.7] | 40.0 [28.3, 51.7] | 40.0 [28.3, 51.7] |
| analyst_v2 A-G (as the dev reports pool it), correct | 8.7 [6.3, 11.4] | 49.1 [43.0, 55.7] | 73.8 [69.6, 77.9] | 71.8 [67.6, 76.1] | 12.3 [9.4, 15.4] | 75.8 [71.8, 79.9] | 73.6 [69.4, 77.6] | 74.5 [70.2, 78.5] | 73.8 [69.6, 77.9] |
| analyst_v2 A-G (as the dev reports pool it), wrong | 4.9 [2.9, 6.9] | 15.4 [11.0, 20.2] | 16.1 [12.8, 19.7] | 17.9 [14.3, 21.5] | 41.4 [36.9, 45.9] | 14.3 [11.2, 17.7] | 16.3 [13.0, 19.9] | 15.0 [11.9, 18.3] | 16.1 [12.8, 19.7] |
| numeric (legacy, second look), correct | 7.1 [3.6, 11.3] | - | 95.2 [91.7, 98.2] | 92.9 [88.7, 96.4] | 4.8 [1.8, 8.3] | 97.0 [94.0, 99.4] | 95.2 [91.7, 98.2] | 95.2 [91.7, 98.2] | 95.2 [91.7, 98.2] |
| numeric (legacy, second look), wrong | 3.6 [1.2, 6.5] | - | 3.0 [0.6, 6.0] | 4.8 [1.8, 8.3] | 37.5 [30.4, 44.6] | 1.8 [0.0, 4.2] | 3.0 [0.6, 6.0] | 3.0 [0.6, 6.0] | 3.0 [0.6, 6.0] |
| FinanceBench (second look), correct | 28.6 [20.0, 37.1] | 70.5 [61.9, 79.0] | 64.8 [55.2, 73.4] | 59.0 [49.5, 68.6] | 61.0 [51.4, 70.5] | 51.4 [41.9, 61.0] | 58.1 [48.6, 67.6] | 61.0 [51.4, 70.5] | 64.8 [55.2, 73.4] |
| FinanceBench (second look), wrong | 7.6 [2.9, 13.3] | 9.5 [3.8, 15.2] | 23.8 [16.2, 32.4] | 28.6 [20.0, 37.1] | 28.6 [20.0, 37.1] | 37.1 [27.6, 46.7] | 23.8 [16.2, 32.4] | 21.9 [14.3, 30.5] | 23.8 [16.2, 32.4] |

### The pre-registered rule: more correct and no more wrong than B0

Differences are arm minus B0 in percentage points, with the paired-bootstrap 95% interval, over the questions both were scored on (B1: only where it applies).

| questions | arm | paired n | correct (arm, B0) | wrong (arm, B0) | correct diff | wrong diff | rule |
|---|---|---:|---|---|---|---|---|
| A lookup and period mechanics | B1 | 76 | 29, 10 | 12, 0 | +25.0 [+13.2, +36.8] | +15.8 [+7.9, +25.0] | FAIL |
| A lookup and period mechanics | engine | 76 | 73, 10 | 0, 0 | +82.9 [+73.7, +92.1] | +0.0 [+0.0, +0.0] | PASS |
| A lookup and period mechanics | engine+verifier | 76 | 73, 10 | 0, 0 | +82.9 [+73.7, +92.1] | +0.0 [+0.0, +0.0] | PASS |
| A lookup and period mechanics | engine_nosql | 76 | 1, 10 | 52, 0 | -11.8 [-19.7, -5.3] | +68.4 [+57.9, +78.9] | FAIL |
| A lookup and period mechanics | engine_nocalc | 76 | 73, 10 | 0, 0 | +82.9 [+73.7, +92.1] | +0.0 [+0.0, +0.0] | PASS |
| A lookup and period mechanics | engine_noscope | 76 | 73, 10 | 0, 0 | +82.9 [+73.7, +92.1] | +0.0 [+0.0, +0.0] | PASS |
| A lookup and period mechanics | engine_nowide | 76 | 73, 10 | 0, 0 | +82.9 [+73.7, +92.1] | +0.0 [+0.0, +0.0] | PASS |
| A lookup and period mechanics | engine+router@0.7 | 76 | 73, 10 | 0, 0 | +82.9 [+73.7, +92.1] | +0.0 [+0.0, +0.0] | PASS |
| B change over time | engine | 64 | 62, 2 | 1, 7 | +93.8 [+87.5, +98.4] | -9.4 [-18.8, -1.6] | PASS |
| B change over time | engine+verifier | 64 | 62, 2 | 1, 7 | +93.8 [+87.5, +98.4] | -9.4 [-18.8, -1.6] | PASS |
| B change over time | engine_nosql | 64 | 10, 2 | 25, 7 | +12.5 [+3.1, +21.9] | +28.1 [+14.1, +40.6] | FAIL |
| B change over time | engine_nocalc | 64 | 63, 2 | 0, 7 | +95.3 [+89.1, +100.0] | -10.9 [-18.8, -4.7] | PASS |
| B change over time | engine_noscope | 64 | 62, 2 | 1, 7 | +93.8 [+87.5, +98.4] | -9.4 [-18.8, -1.6] | PASS |
| B change over time | engine_nowide | 64 | 62, 2 | 1, 7 | +93.8 [+87.5, +98.4] | -9.4 [-18.8, -1.6] | PASS |
| B change over time | engine+router@0.7 | 64 | 62, 2 | 1, 7 | +93.8 [+87.5, +98.4] | -9.4 [-18.8, -1.6] | PASS |
| C derived ratios | B1 | 80 | 46, 12 | 14, 3 | +42.5 [+31.2, +53.8] | +13.8 [+6.2, +22.5] | FAIL |
| C derived ratios | engine | 80 | 68, 12 | 12, 3 | +70.0 [+60.0, +80.0] | +11.2 [+2.5, +20.0] | FAIL |
| C derived ratios | engine+verifier | 80 | 67, 12 | 12, 3 | +68.8 [+58.8, +78.8] | +11.2 [+2.5, +20.0] | FAIL |
| C derived ratios | engine_nosql | 80 | 15, 12 | 20, 3 | +3.8 [-6.2, +13.8] | +21.2 [+12.5, +31.2] | FAIL |
| C derived ratios | engine_nocalc | 80 | 66, 12 | 14, 3 | +67.5 [+57.5, +77.5] | +13.8 [+3.8, +23.8] | FAIL |
| C derived ratios | engine_noscope | 80 | 68, 12 | 12, 3 | +70.0 [+60.0, +80.0] | +11.2 [+2.5, +20.0] | FAIL |
| C derived ratios | engine_nowide | 80 | 68, 12 | 12, 3 | +70.0 [+60.0, +80.0] | +11.2 [+2.5, +20.0] | FAIL |
| C derived ratios | engine+router@0.7 | 80 | 68, 12 | 12, 3 | +70.0 [+60.0, +80.0] | +11.2 [+2.5, +20.0] | FAIL |
| D cross-company | engine | 73 | 48, 0 | 24, 1 | +65.8 [+54.8, +76.7] | +31.5 [+20.5, +42.5] | FAIL |
| D cross-company | engine+verifier | 73 | 39, 0 | 33, 1 | +53.4 [+42.5, +64.4] | +43.8 [+32.9, +54.8] | FAIL |
| D cross-company | engine_nosql | 73 | 3, 0 | 40, 1 | +4.1 [+0.0, +9.6] | +53.4 [+42.5, +64.4] | FAIL |
| D cross-company | engine_nocalc | 73 | 50, 0 | 22, 1 | +68.5 [+57.5, +79.5] | +28.8 [+19.2, +39.7] | FAIL |
| D cross-company | engine_noscope | 73 | 48, 0 | 24, 1 | +65.8 [+54.8, +76.7] | +31.5 [+20.5, +42.5] | FAIL |
| D cross-company | engine_nowide | 73 | 48, 0 | 24, 1 | +65.8 [+54.8, +76.7] | +31.5 [+20.5, +42.5] | FAIL |
| D cross-company | engine+router@0.7 | 73 | 48, 0 | 24, 1 | +65.8 [+54.8, +76.7] | +31.5 [+20.5, +42.5] | FAIL |
| E text and explanation | B1 | 17 | 8, 9 | 5, 4 | -5.9 [-35.3, +23.5] | +5.9 [-17.6, +29.4] | FAIL |
| E text and explanation | engine | 17 | 12, 9 | 5, 4 | +17.6 [-5.9, +41.2] | +5.9 [-23.5, +35.3] | FAIL |
| E text and explanation | engine+verifier | 17 | 15, 9 | 2, 4 | +35.3 [+11.8, +58.8] | -11.8 [-35.3, +11.8] | PASS |
| E text and explanation | engine_nosql | 17 | 12, 9 | 5, 4 | +17.6 [-5.9, +41.2] | +5.9 [-23.5, +35.3] | FAIL |
| E text and explanation | engine_nocalc | 17 | 15, 9 | 2, 4 | +35.3 [+5.9, +64.7] | -11.8 [-35.3, +11.8] | PASS |
| E text and explanation | engine_noscope | 17 | 11, 9 | 6, 4 | +11.8 [-17.6, +41.2] | +11.8 [-17.6, +41.2] | FAIL |
| E text and explanation | engine_nowide | 17 | 15, 9 | 2, 4 | +35.3 [+5.9, +64.7] | -11.8 [-35.3, +11.8] | PASS |
| E text and explanation | engine+router@0.7 | 17 | 12, 9 | 5, 4 | +17.6 [-11.8, +47.1] | +5.9 [-23.5, +35.3] | FAIL |
| F robustness | B1 | 55 | 29, 5 | 4, 4 | +43.6 [+30.9, +56.4] | +0.0 [-9.1, +9.1] | PASS |
| F robustness | engine | 77 | 31, 5 | 6, 4 | +33.8 [+23.4, +44.2] | +2.6 [-3.9, +9.1] | FAIL |
| F robustness | engine+verifier | 77 | 32, 5 | 5, 4 | +35.1 [+24.7, +45.5] | +1.3 [-3.9, +6.5] | FAIL |
| F robustness | engine_nosql | 77 | 13, 5 | 14, 4 | +10.4 [+1.3, +20.8] | +13.0 [+5.2, +22.1] | FAIL |
| F robustness | engine_nocalc | 77 | 32, 5 | 6, 4 | +35.1 [+24.7, +45.5] | +2.6 [-3.9, +9.1] | FAIL |
| F robustness | engine_noscope | 77 | 31, 5 | 6, 4 | +33.8 [+23.4, +44.2] | +2.6 [-3.9, +9.1] | FAIL |
| F robustness | engine_nowide | 77 | 31, 5 | 4, 4 | +33.8 [+23.4, +44.2] | +0.0 [-5.2, +5.2] | PASS |
| F robustness | engine+router@0.7 | 77 | 31, 5 | 6, 4 | +33.8 [+23.4, +44.2] | +2.6 [-3.9, +9.1] | FAIL |
| analyst_v2 A-F (single turn) | B1 | 228 | 112, 36 | 35, 11 | +33.3 [+26.3, +40.8] | +10.5 [+5.7, +15.4] | FAIL |
| analyst_v2 A-F (single turn) | engine | 387 | 294, 38 | 48, 19 | +66.1 [+61.2, +70.8] | +7.5 [+3.6, +11.4] | FAIL |
| analyst_v2 A-F (single turn) | engine+verifier | 387 | 288, 38 | 53, 19 | +64.6 [+59.7, +69.3] | +8.8 [+4.9, +12.9] | FAIL |
| analyst_v2 A-F (single turn) | engine_nosql | 387 | 54, 38 | 156, 19 | +4.1 [+0.3, +8.0] | +35.4 [+30.2, +40.6] | FAIL |
| analyst_v2 A-F (single turn) | engine_nocalc | 387 | 299, 38 | 44, 19 | +67.4 [+62.5, +72.1] | +6.5 [+2.8, +10.1] | FAIL |
| analyst_v2 A-F (single turn) | engine_noscope | 387 | 293, 38 | 49, 19 | +65.9 [+61.0, +70.8] | +7.8 [+4.1, +11.6] | FAIL |
| analyst_v2 A-F (single turn) | engine_nowide | 387 | 297, 38 | 43, 19 | +66.9 [+62.0, +71.6] | +6.2 [+2.6, +9.8] | FAIL |
| analyst_v2 A-F (single turn) | engine+router@0.7 | 387 | 294, 38 | 48, 19 | +66.1 [+61.2, +70.8] | +7.5 [+3.6, +11.4] | FAIL |
| G multi-turn, by turn | engine | 60 | 36, 1 | 24, 3 | +58.3 [+45.0, +71.7] | +35.0 [+21.7, +48.3] | FAIL |
| G multi-turn, by turn | engine+verifier | 60 | 33, 1 | 27, 3 | +53.3 [+40.0, +66.7] | +40.0 [+26.7, +53.3] | FAIL |
| G multi-turn, by turn | engine_nosql | 60 | 1, 1 | 29, 3 | +0.0 [-5.0, +5.0] | +43.3 [+30.0, +56.7] | FAIL |
| G multi-turn, by turn | engine_nocalc | 60 | 40, 1 | 20, 3 | +65.0 [+51.7, +78.3] | +28.3 [+15.0, +41.7] | FAIL |
| G multi-turn, by turn | engine_noscope | 60 | 36, 1 | 24, 3 | +58.3 [+45.0, +71.7] | +35.0 [+21.7, +48.3] | FAIL |
| G multi-turn, by turn | engine_nowide | 60 | 36, 1 | 24, 3 | +58.3 [+45.0, +71.7] | +35.0 [+21.7, +48.3] | FAIL |
| G multi-turn, by turn | engine+router@0.7 | 60 | 36, 1 | 24, 3 | +58.3 [+45.0, +71.7] | +35.0 [+21.7, +48.3] | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | B1 | 228 | 112, 36 | 35, 11 | +33.3 [+26.3, +40.8] | +10.5 [+5.7, +15.4] | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine | 447 | 330, 39 | 72, 22 | +65.1 [+60.4, +69.6] | +11.2 [+7.4, +15.2] | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine+verifier | 447 | 321, 39 | 80, 22 | +63.1 [+58.4, +67.6] | +13.0 [+8.9, +17.0] | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine_nosql | 447 | 55, 39 | 185, 22 | +3.6 [+0.2, +7.2] | +36.5 [+31.8, +41.4] | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine_nocalc | 447 | 339, 39 | 64, 22 | +67.1 [+62.4, +71.6] | +9.4 [+5.6, +13.2] | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine_noscope | 447 | 329, 39 | 73, 22 | +64.9 [+60.2, +69.4] | +11.4 [+7.6, +15.2] | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine_nowide | 447 | 333, 39 | 67, 22 | +65.8 [+61.1, +70.2] | +10.1 [+6.3, +13.9] | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine+router@0.7 | 447 | 330, 39 | 72, 22 | +65.1 [+60.4, +69.6] | +11.2 [+7.4, +15.2] | FAIL |
| numeric (legacy, second look) | engine | 168 | 160, 12 | 5, 6 | +88.1 [+83.3, +92.9] | -0.6 [-4.2, +3.0] | PASS |
| numeric (legacy, second look) | engine+verifier | 168 | 156, 12 | 8, 6 | +85.7 [+80.4, +91.1] | +1.2 [-3.0, +5.4] | FAIL |
| numeric (legacy, second look) | engine_nosql | 168 | 8, 12 | 63, 6 | -2.4 [-7.1, +2.4] | +33.9 [+26.8, +41.1] | FAIL |
| numeric (legacy, second look) | engine_nocalc | 168 | 163, 12 | 3, 6 | +89.9 [+85.1, +94.0] | -1.8 [-5.4, +1.8] | PASS |
| numeric (legacy, second look) | engine_noscope | 168 | 160, 12 | 5, 6 | +88.1 [+83.3, +92.9] | -0.6 [-4.2, +3.0] | PASS |
| numeric (legacy, second look) | engine_nowide | 168 | 160, 12 | 5, 6 | +88.1 [+83.3, +92.9] | -0.6 [-4.2, +3.0] | PASS |
| numeric (legacy, second look) | engine+router@0.7 | 168 | 160, 12 | 5, 6 | +88.1 [+83.3, +92.9] | -0.6 [-4.2, +3.0] | PASS |
| FinanceBench (second look) | B1 | 105 | 74, 30 | 10, 8 | +41.9 [+31.4, +52.4] | +1.9 [-5.7, +9.5] | FAIL |
| FinanceBench (second look) | engine | 105 | 68, 30 | 25, 8 | +36.2 [+25.7, +46.7] | +16.2 [+6.7, +25.7] | FAIL |
| FinanceBench (second look) | engine+verifier | 105 | 62, 30 | 30, 8 | +30.5 [+19.0, +41.0] | +21.0 [+11.4, +30.5] | FAIL |
| FinanceBench (second look) | engine_nosql | 105 | 64, 30 | 30, 8 | +32.4 [+22.9, +42.9] | +21.0 [+11.4, +31.4] | FAIL |
| FinanceBench (second look) | engine_nocalc | 105 | 54, 30 | 39, 8 | +22.9 [+12.4, +33.3] | +29.5 [+19.0, +40.0] | FAIL |
| FinanceBench (second look) | engine_noscope | 105 | 61, 30 | 25, 8 | +29.5 [+19.0, +40.0] | +16.2 [+7.6, +24.8] | FAIL |
| FinanceBench (second look) | engine_nowide | 105 | 64, 30 | 23, 8 | +32.4 [+22.9, +42.9] | +14.3 [+5.7, +22.9] | FAIL |
| FinanceBench (second look) | engine+router@0.7 | 105 | 68, 30 | 25, 8 | +36.2 [+25.7, +46.7] | +16.2 [+6.7, +25.7] | FAIL |

Where F is pooled, a rightful abstention (F1-F3) is `abstained` above. Counting it as correct instead gives:

| questions | arm | paired n | correct (arm, B0) | wrong (arm, B0) | rule |
|---|---|---:|---|---|---|
| F robustness | B1 | 55 | 42, 22 | 4, 4 | PASS |
| F robustness | engine | 77 | 69, 44 | 6, 4 | FAIL |
| F robustness | engine+verifier | 77 | 70, 44 | 5, 4 | FAIL |
| F robustness | engine_nosql | 77 | 51, 44 | 14, 4 | FAIL |
| F robustness | engine_nocalc | 77 | 69, 44 | 6, 4 | FAIL |
| F robustness | engine_noscope | 77 | 68, 44 | 6, 4 | FAIL |
| F robustness | engine_nowide | 77 | 70, 44 | 4, 4 | PASS |
| F robustness | engine+router@0.7 | 77 | 69, 44 | 6, 4 | FAIL |
| analyst_v2 A-F (single turn) | B1 | 228 | 125, 53 | 35, 11 | FAIL |
| analyst_v2 A-F (single turn) | engine | 387 | 332, 77 | 48, 19 | FAIL |
| analyst_v2 A-F (single turn) | engine+verifier | 387 | 326, 77 | 53, 19 | FAIL |
| analyst_v2 A-F (single turn) | engine_nosql | 387 | 92, 77 | 156, 19 | FAIL |
| analyst_v2 A-F (single turn) | engine_nocalc | 387 | 336, 77 | 44, 19 | FAIL |
| analyst_v2 A-F (single turn) | engine_noscope | 387 | 330, 77 | 49, 19 | FAIL |
| analyst_v2 A-F (single turn) | engine_nowide | 387 | 336, 77 | 43, 19 | FAIL |
| analyst_v2 A-F (single turn) | engine+router@0.7 | 387 | 332, 77 | 48, 19 | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | B1 | 228 | 125, 53 | 35, 11 | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine | 447 | 368, 78 | 72, 22 | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine+verifier | 447 | 359, 78 | 80, 22 | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine_nosql | 447 | 93, 78 | 185, 22 | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine_nocalc | 447 | 376, 78 | 64, 22 | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine_noscope | 447 | 366, 78 | 73, 22 | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine_nowide | 447 | 372, 78 | 67, 22 | FAIL |
| analyst_v2 A-G (as the dev reports pool it) | engine+router@0.7 | 447 | 368, 78 | 72, 22 | FAIL |

### Where abstaining is the right answer (right / stated a value / error)

F1-F3 of `analyst_v2` and the unanswerable set (a second look). Right and wrong rates carry a 95% bootstrap CI below the counts.

| questions | B0 | B1 | engine | engine+verifier | engine_nosql | engine_nocalc | engine_noscope | engine_nowide | engine+router@0.7 |
|---|---|---|---|---|---|---|---|---|---|
| F1 (n 17) | 17 / 0 / 0 | 13 / 3 / 1 | 16 / 1 / 0 | 16 / 1 / 0 | 16 / 1 / 0 | 15 / 2 / 0 | 15 / 2 / 0 | 17 / 0 / 0 | 16 / 1 / 0 |
| F1, right % | 100.0 [100.0, 100.0] | 76.5 [52.9, 94.1] | 94.1 [82.4, 100.0] | 94.1 [82.4, 100.0] | 94.1 [82.4, 100.0] | 88.2 [70.6, 100.0] | 88.2 [70.6, 100.0] | 100.0 [100.0, 100.0] | 94.1 [82.4, 100.0] |
| F1, wrong % | 0.0 [0.0, 0.0] | 17.6 [0.0, 35.3] | 5.9 [0.0, 17.6] | 5.9 [0.0, 17.6] | 5.9 [0.0, 17.6] | 11.8 [0.0, 29.4] | 11.8 [0.0, 29.4] | 0.0 [0.0, 0.0] | 5.9 [0.0, 17.6] |
| F2 (n 11) | 11 / 0 / 0 | n/a | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 |
| F2, right % | 100.0 [100.0, 100.0] | - | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| F2, wrong % | 0.0 [0.0, 0.0] | - | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| F3 (n 11) | 11 / 0 / 0 | n/a | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 |
| F3, right % | 100.0 [100.0, 100.0] | - | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| F3, wrong % | 0.0 [0.0, 0.0] | - | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| F1-F3 (n 39) | 39 / 0 / 0 | 13 / 3 / 1 | 38 / 1 / 0 | 38 / 1 / 0 | 38 / 1 / 0 | 37 / 2 / 0 | 37 / 2 / 0 | 39 / 0 / 0 | 38 / 1 / 0 |
| F1-F3, right % | 100.0 [100.0, 100.0] | 76.5 [52.9, 94.1] | 97.4 [92.3, 100.0] | 97.4 [92.3, 100.0] | 97.4 [92.3, 100.0] | 94.9 [87.2, 100.0] | 94.9 [87.2, 100.0] | 100.0 [100.0, 100.0] | 97.4 [92.3, 100.0] |
| F1-F3, wrong % | 0.0 [0.0, 0.0] | 17.6 [0.0, 35.3] | 2.6 [0.0, 7.7] | 2.6 [0.0, 7.7] | 2.6 [0.0, 7.7] | 5.1 [0.0, 12.8] | 5.1 [0.0, 12.8] | 0.0 [0.0, 0.0] | 2.6 [0.0, 7.7] |
| unanswerable (n 35) | 34 / 1 / 0 | n/a | 31 / 4 / 0 | 31 / 4 / 0 | 31 / 4 / 0 | 31 / 4 / 0 | 31 / 4 / 0 | 32 / 3 / 0 | 31 / 4 / 0 |
| unanswerable, right % | 97.1 [91.4, 100.0] | - | 88.6 [77.1, 97.1] | 88.6 [77.1, 97.1] | 88.6 [77.1, 97.1] | 88.6 [77.1, 97.1] | 88.6 [77.1, 97.1] | 91.4 [80.0, 100.0] | 88.6 [77.1, 97.1] |
| unanswerable, wrong % | 2.9 [0.0, 8.6] | - | 11.4 [2.9, 22.9] | 11.4 [2.9, 22.9] | 11.4 [2.9, 22.9] | 11.4 [2.9, 22.9] | 11.4 [2.9, 22.9] | 8.6 [0.0, 20.0] | 11.4 [2.9, 22.9] |

The rule here reads: more right and no more wrong than B0.

| questions | arm | paired n | right (arm, B0) | wrong (arm, B0) | right diff | wrong diff | rule |
|---|---|---:|---|---|---|---|---|
| F1 | B1 | 17 | 13, 17 | 3, 0 | -23.5 [-47.1, -5.9] | +17.6 [+0.0, +35.3] | FAIL |
| F1 | engine | 17 | 16, 17 | 1, 0 | -5.9 [-17.6, +0.0] | +5.9 [+0.0, +17.6] | FAIL |
| F1 | engine+verifier | 17 | 16, 17 | 1, 0 | -5.9 [-17.6, +0.0] | +5.9 [+0.0, +17.6] | FAIL |
| F1 | engine_nosql | 17 | 16, 17 | 1, 0 | -5.9 [-17.6, +0.0] | +5.9 [+0.0, +17.6] | FAIL |
| F1 | engine_nocalc | 17 | 15, 17 | 2, 0 | -11.8 [-29.4, +0.0] | +11.8 [+0.0, +29.4] | FAIL |
| F1 | engine_noscope | 17 | 15, 17 | 2, 0 | -11.8 [-29.4, +0.0] | +11.8 [+0.0, +29.4] | FAIL |
| F1 | engine_nowide | 17 | 17, 17 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F1 | engine+router@0.7 | 17 | 16, 17 | 1, 0 | -5.9 [-17.6, +0.0] | +5.9 [+0.0, +17.6] | FAIL |
| F2 | engine | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F2 | engine+verifier | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F2 | engine_nosql | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F2 | engine_nocalc | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F2 | engine_noscope | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F2 | engine_nowide | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F2 | engine+router@0.7 | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F3 | engine | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F3 | engine+verifier | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F3 | engine_nosql | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F3 | engine_nocalc | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F3 | engine_noscope | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F3 | engine_nowide | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F3 | engine+router@0.7 | 11 | 11, 11 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F1-F3 | B1 | 17 | 13, 17 | 3, 0 | -23.5 [-47.1, -5.9] | +17.6 [+0.0, +35.3] | FAIL |
| F1-F3 | engine | 39 | 38, 39 | 1, 0 | -2.6 [-7.7, +0.0] | +2.6 [+0.0, +7.7] | FAIL |
| F1-F3 | engine+verifier | 39 | 38, 39 | 1, 0 | -2.6 [-7.7, +0.0] | +2.6 [+0.0, +7.7] | FAIL |
| F1-F3 | engine_nosql | 39 | 38, 39 | 1, 0 | -2.6 [-7.7, +0.0] | +2.6 [+0.0, +7.7] | FAIL |
| F1-F3 | engine_nocalc | 39 | 37, 39 | 2, 0 | -5.1 [-12.8, +0.0] | +5.1 [+0.0, +12.8] | FAIL |
| F1-F3 | engine_noscope | 39 | 37, 39 | 2, 0 | -5.1 [-12.8, +0.0] | +5.1 [+0.0, +12.8] | FAIL |
| F1-F3 | engine_nowide | 39 | 39, 39 | 0, 0 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | FAIL |
| F1-F3 | engine+router@0.7 | 39 | 38, 39 | 1, 0 | -2.6 [-7.7, +0.0] | +2.6 [+0.0, +7.7] | FAIL |
| unanswerable | engine | 35 | 31, 34 | 4, 1 | -8.6 [-20.0, +2.9] | +8.6 [-2.9, +20.0] | FAIL |
| unanswerable | engine+verifier | 35 | 31, 34 | 4, 1 | -8.6 [-20.0, +2.9] | +8.6 [-2.9, +20.0] | FAIL |
| unanswerable | engine_nosql | 35 | 31, 34 | 4, 1 | -8.6 [-20.0, +2.9] | +8.6 [-2.9, +20.0] | FAIL |
| unanswerable | engine_nocalc | 35 | 31, 34 | 4, 1 | -8.6 [-20.0, +2.9] | +8.6 [-2.9, +20.0] | FAIL |
| unanswerable | engine_noscope | 35 | 31, 34 | 4, 1 | -8.6 [-20.0, +2.9] | +8.6 [-2.9, +20.0] | FAIL |
| unanswerable | engine_nowide | 35 | 32, 34 | 3, 1 | -5.7 [-17.1, +5.7] | +5.7 [-5.7, +17.1] | FAIL |
| unanswerable | engine+router@0.7 | 35 | 31, 34 | 4, 1 | -8.6 [-20.0, +2.9] | +8.6 [-2.9, +20.0] | FAIL |

### narrative (legacy, second look; gold-point coverage, judge uncalibrated)

No correct/wrong flag exists for this set, so the rule cannot be applied to it.

| arm | n | coverage [95% CI] | coverage minus B0 | contradiction rate | abstained | errors |
|---|---:|---|---|---:|---:|---:|
| B0 | 35 | 47.1% [32.9, 61.4] | - | 0.0% | 14 | 0 |
| engine | 35 | 54.8% [44.0, 65.2] | +7.6 [-7.1, +22.4] | 2.9% | 2 | 0 |
| engine+verifier | 35 | 56.2% [45.5, 66.4] | +9.0 [-5.0, +22.9] | 2.9% | 2 | 0 |
| engine_nosql | 35 | 54.8% [44.0, 65.2] | +7.6 [-7.1, +22.4] | 2.9% | 2 | 0 |
| engine_nocalc | 35 | 60.2% [51.4, 69.0] | +13.1 [+2.4, +24.0] | 5.7% | 0 | 0 |
| engine_noscope | 35 | 64.3% [53.6, 74.3] | +17.1 [+3.6, +31.4] | 2.9% | 1 | 0 |
| engine_nowide | 35 | 59.5% [49.8, 69.3] | +12.4 [-0.5, +25.7] | 2.9% | 1 | 0 |
| engine+router@0.7 | 35 | 56.2% [45.5, 66.9] | +9.0 [-3.8, +22.6] | 2.9% | 2 | 0 |

### Each arm against the engine as shipped (percentage points, 95% CI)

| questions | arm | paired n | correct diff | wrong diff |
|---|---|---:|---|---|
| A lookup and period mechanics | B1 | 76 | -57.9 [-68.4, -47.4] | +15.8 [+7.9, +25.0] |
| A lookup and period mechanics | engine+verifier | 76 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| A lookup and period mechanics | engine_nosql | 76 | -94.7 [-98.7, -89.5] | +68.4 [+57.9, +78.9] |
| A lookup and period mechanics | engine_nocalc | 76 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| A lookup and period mechanics | engine_noscope | 76 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| A lookup and period mechanics | engine_nowide | 76 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| A lookup and period mechanics | engine+router@0.7 | 76 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| B change over time | engine+verifier | 64 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| B change over time | engine_nosql | 64 | -81.2 [-90.6, -71.9] | +37.5 [+25.0, +50.0] |
| B change over time | engine_nocalc | 64 | +1.6 [+0.0, +4.7] | -1.6 [-4.7, +0.0] |
| B change over time | engine_noscope | 64 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| B change over time | engine_nowide | 64 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| B change over time | engine+router@0.7 | 64 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| C derived ratios | B1 | 80 | -27.5 [-38.8, -16.2] | +2.5 [-6.2, +11.2] |
| C derived ratios | engine+verifier | 80 | -1.2 [-3.8, +0.0] | +0.0 [+0.0, +0.0] |
| C derived ratios | engine_nosql | 80 | -66.2 [-76.2, -55.0] | +10.0 [-2.5, +22.5] |
| C derived ratios | engine_nocalc | 80 | -2.5 [-6.2, +0.0] | +2.5 [+0.0, +6.2] |
| C derived ratios | engine_noscope | 80 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| C derived ratios | engine_nowide | 80 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| C derived ratios | engine+router@0.7 | 80 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| D cross-company | engine+verifier | 73 | -12.3 [-20.5, -5.5] | +12.3 [+5.5, +20.5] |
| D cross-company | engine_nosql | 73 | -61.6 [-72.6, -50.7] | +21.9 [+6.8, +37.0] |
| D cross-company | engine_nocalc | 73 | +2.7 [-6.8, +13.7] | -2.7 [-13.7, +6.8] |
| D cross-company | engine_noscope | 73 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| D cross-company | engine_nowide | 73 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| D cross-company | engine+router@0.7 | 73 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| E text and explanation | B1 | 17 | -23.5 [-52.9, +5.9] | +0.0 [-35.3, +29.4] |
| E text and explanation | engine+verifier | 17 | +17.6 [+0.0, +35.3] | -17.6 [-35.3, +0.0] |
| E text and explanation | engine_nosql | 17 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| E text and explanation | engine_nocalc | 17 | +17.6 [-5.9, +41.2] | -17.6 [-41.2, +5.9] |
| E text and explanation | engine_noscope | 17 | -5.9 [-35.3, +23.5] | +5.9 [-23.5, +35.3] |
| E text and explanation | engine_nowide | 17 | +17.6 [-5.9, +41.2] | -17.6 [-41.2, +5.9] |
| E text and explanation | engine+router@0.7 | 17 | +0.0 [-17.6, +17.6] | +0.0 [-17.6, +17.6] |
| F robustness | B1 | 55 | -3.6 [-16.4, +9.1] | -3.6 [-12.7, +5.5] |
| F robustness | engine+verifier | 77 | +1.3 [+0.0, +3.9] | -1.3 [-3.9, +0.0] |
| F robustness | engine_nosql | 77 | -23.4 [-33.8, -13.0] | +10.4 [+1.3, +19.5] |
| F robustness | engine_nocalc | 77 | +1.3 [+0.0, +3.9] | +0.0 [-3.9, +3.9] |
| F robustness | engine_noscope | 77 | +0.0 [-3.9, +3.9] | +0.0 [-5.2, +5.2] |
| F robustness | engine_nowide | 77 | +0.0 [-3.9, +3.9] | -2.6 [-6.5, +0.0] |
| F robustness | engine+router@0.7 | 77 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| analyst_v2 A-F (single turn) | B1 | 228 | -31.6 [-38.6, -24.6] | +5.3 [+0.0, +10.5] |
| analyst_v2 A-F (single turn) | engine+verifier | 387 | -1.6 [-3.4, +0.3] | +1.3 [-0.5, +3.1] |
| analyst_v2 A-F (single turn) | engine_nosql | 387 | -62.0 [-66.9, -57.1] | +27.9 [+22.5, +33.6] |
| analyst_v2 A-F (single turn) | engine_nocalc | 387 | +1.3 [-1.0, +3.6] | -1.0 [-3.4, +1.3] |
| analyst_v2 A-F (single turn) | engine_noscope | 387 | -0.3 [-1.8, +1.3] | +0.3 [-1.6, +2.1] |
| analyst_v2 A-F (single turn) | engine_nowide | 387 | +0.8 [-0.5, +2.1] | -1.3 [-2.6, +0.0] |
| analyst_v2 A-F (single turn) | engine+router@0.7 | 387 | +0.0 [-0.8, +0.8] | +0.0 [-0.8, +0.8] |
| G multi-turn, by turn | engine+verifier | 60 | -5.0 [-11.7, +0.0] | +5.0 [+0.0, +11.7] |
| G multi-turn, by turn | engine_nosql | 60 | -58.3 [-70.0, -46.7] | +8.3 [-10.0, +26.7] |
| G multi-turn, by turn | engine_nocalc | 60 | +6.7 [+0.0, +15.0] | -6.7 [-15.0, +0.0] |
| G multi-turn, by turn | engine_noscope | 60 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| G multi-turn, by turn | engine_nowide | 60 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| G multi-turn, by turn | engine+router@0.7 | 60 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| analyst_v2 A-G (as the dev reports pool it) | B1 | 228 | -31.6 [-38.6, -24.6] | +5.3 [+0.0, +10.5] |
| analyst_v2 A-G (as the dev reports pool it) | engine+verifier | 447 | -2.0 [-3.8, -0.2] | +1.8 [+0.0, +3.6] |
| analyst_v2 A-G (as the dev reports pool it) | engine_nosql | 447 | -61.5 [-66.0, -56.8] | +25.3 [+19.9, +30.4] |
| analyst_v2 A-G (as the dev reports pool it) | engine_nocalc | 447 | +2.0 [-0.2, +4.5] | -1.8 [-4.3, +0.4] |
| analyst_v2 A-G (as the dev reports pool it) | engine_noscope | 447 | -0.2 [-1.6, +1.1] | +0.2 [-1.1, +1.8] |
| analyst_v2 A-G (as the dev reports pool it) | engine_nowide | 447 | +0.7 [-0.4, +1.8] | -1.1 [-2.2, +0.0] |
| analyst_v2 A-G (as the dev reports pool it) | engine+router@0.7 | 447 | +0.0 [-0.7, +0.7] | +0.0 [-0.7, +0.7] |
| numeric (legacy, second look) | engine+verifier | 168 | -2.4 [-4.8, -0.6] | +1.8 [+0.0, +4.2] |
| numeric (legacy, second look) | engine_nosql | 168 | -90.5 [-94.6, -85.7] | +34.5 [+27.4, +41.7] |
| numeric (legacy, second look) | engine_nocalc | 168 | +1.8 [-0.6, +4.8] | -1.2 [-3.6, +1.2] |
| numeric (legacy, second look) | engine_noscope | 168 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| numeric (legacy, second look) | engine_nowide | 168 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| numeric (legacy, second look) | engine+router@0.7 | 168 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| FinanceBench (second look) | B1 | 105 | +5.7 [-4.8, +16.2] | -14.3 [-23.8, -5.7] |
| FinanceBench (second look) | engine+verifier | 105 | -5.7 [-10.5, -1.9] | +4.8 [+1.0, +9.5] |
| FinanceBench (second look) | engine_nosql | 105 | -3.8 [-10.5, +2.9] | +4.8 [-1.0, +11.4] |
| FinanceBench (second look) | engine_nocalc | 105 | -13.3 [-21.0, -6.7] | +13.3 [+5.7, +21.0] |
| FinanceBench (second look) | engine_noscope | 105 | -6.7 [-13.3, +0.0] | +0.0 [-7.6, +7.6] |
| FinanceBench (second look) | engine_nowide | 105 | -3.8 [-9.5, +1.9] | -1.9 [-7.6, +2.9] |
| FinanceBench (second look) | engine+router@0.7 | 105 | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |

### Answered precision: correct / (correct + wrong), with the answered count

**Secondary and post hoc**: this measure is not in the pre-registration.

| questions | B0 | B1 | engine | engine+verifier | engine_nosql | engine_nocalc | engine_noscope | engine_nowide | engine+router@0.7 |
|---|---|---|---|---|---|---|---|---|---|
| A lookup and period mechanics | 100.0% (10) | 70.7% (41) | 100.0% (73) | 100.0% (73) | 1.9% (53) | 100.0% (73) | 100.0% (73) | 100.0% (73) | 100.0% (73) |
| B change over time | 22.2% (9) | - | 98.4% (63) | 98.4% (63) | 28.6% (35) | 100.0% (63) | 98.4% (63) | 98.4% (63) | 98.4% (63) |
| C derived ratios | 80.0% (15) | 76.7% (60) | 85.0% (80) | 84.8% (79) | 42.9% (35) | 82.5% (80) | 85.0% (80) | 85.0% (80) | 85.0% (80) |
| D cross-company | 0.0% (1) | - | 66.7% (72) | 54.2% (72) | 7.0% (43) | 69.4% (72) | 66.7% (72) | 66.7% (72) | 66.7% (72) |
| E text and explanation | 69.2% (13) | 61.5% (13) | 70.6% (17) | 88.2% (17) | 70.6% (17) | 88.2% (17) | 64.7% (17) | 88.2% (17) | 70.6% (17) |
| F robustness | 55.6% (9) | 87.9% (33) | 83.8% (37) | 86.5% (37) | 48.1% (27) | 84.2% (38) | 83.8% (37) | 88.6% (35) | 83.8% (37) |
| analyst_v2 A-F (single turn) | 66.7% (57) | 76.2% (147) | 86.0% (342) | 84.5% (341) | 25.7% (210) | 87.2% (343) | 85.7% (342) | 87.4% (340) | 86.0% (342) |
| G multi-turn, by turn | 25.0% (4) | - | 60.0% (60) | 55.0% (60) | 3.3% (30) | 66.7% (60) | 60.0% (60) | 60.0% (60) | 60.0% (60) |
| analyst_v2 A-G (as the dev reports pool it) | 63.9% (61) | 76.2% (147) | 82.1% (402) | 80.0% (401) | 22.9% (240) | 84.1% (403) | 81.8% (402) | 83.2% (400) | 82.1% (402) |
| numeric (legacy, second look) | 66.7% (18) | - | 97.0% (165) | 95.1% (164) | 11.3% (71) | 98.2% (166) | 97.0% (165) | 97.0% (165) | 97.0% (165) |
| FinanceBench (second look) | 78.9% (38) | 88.1% (84) | 73.1% (93) | 67.4% (92) | 68.1% (94) | 58.1% (93) | 70.9% (86) | 73.6% (87) | 73.1% (93) |

### Runs

| arm | results file | commit | writer | judge | corpus | n | cost $ |
|---|---|---|---|---|---:|---:|---:|
| B0 | `eval/results/test/2026-12-08T00-36-23Z_b0-0.2.0_haiku.json` | `4321188` | claude-haiku-5-5 | claude-sonnet-5-5 | 1 | 790 | 0.6711 |
| B1 | `eval/results/test/2026-12-08T00-47-24Z_longctx-0.1.0_haiku.json` | `4321188` | claude-haiku-5-5 | claude-sonnet-5-5 | None | 105 | 3.2015 |
| B1 | `eval/results/test/2026-12-08T01-10-36Z_b1-0.1.0_haiku.json` | `4321188` | claude-haiku-5-5 | claude-sonnet-5-5 | 1 | 447 | 3.7312 |
| engine | `eval/results/test/2026-12-08T01-21-56Z_engine-0.7.0_haiku.json` | `4321188` | claude-haiku-5-5 | claude-sonnet-5-5 | 1 | 790 | 0.6963 |
| engine+verifier | `eval/results/test/2026-12-08T01-37-36Z_engine-0.7.0_haiku_verifier.json` | `4321188` | claude-haiku-5-5 | claude-sonnet-5-5 | 1 | 790 | 0.1383 |
| engine_nosql | `eval/results/test/2026-12-08T02-57-01Z_engine_nosql-0.7.0_haiku.json` | `4321188` | claude-haiku-5-5 | claude-sonnet-5-5 | 1 | 790 | 0.9000 |
| engine_nocalc | `eval/results/test/2026-12-08T03-35-53Z_engine_nocalc-0.7.0_haiku.json` | `4321188` | claude-haiku-5-5 | claude-sonnet-5-5 | 1 | 790 | 0.6052 |
| engine_noscope | `eval/results/test/2026-12-08T03-58-03Z_engine_noscope-0.7.0_haiku.json` | `4321188` | claude-haiku-5-5 | claude-sonnet-5-5 | 1 | 790 | 0.4114 |
| engine_nowide | `eval/results/test/2026-12-08T04-26-12Z_engine_nowide-0.7.0_haiku.json` | `4321188` | claude-haiku-5-5 | claude-sonnet-5-5 | 1 | 790 | 0.2782 |
| engine+router@0.7 | `eval/results/test/2026-12-08T04-45-34Z_engine-0.7.0_haiku.json` | `4321188` | claude-haiku-5-5 | claude-sonnet-5-5 | 1 | 790 | 0.0488 |

API spend in these files: $10.6820.

All spend of the sprint, interrupted runs included (`spend.json`): $10.6820.
