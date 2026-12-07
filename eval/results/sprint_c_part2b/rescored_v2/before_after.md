# {rN} fix: before and after (correct / wrong / abstained, dev)

### B0

`2026-12-07T01-31-00Z_b0-0.2.0_haiku.json` -> `2026-12-07T04-58-44Z_b0-0.2.0_haiku.json`; answers with a placeholder: 0 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| analyst_a | 5 / 1 / 28 | 5 / 1 / 28 | 5 / 1 / 28 |
| analyst_b | 5 / 2 / 14 +err 3 | 5 / 2 / 14 +err 3 | 5 / 2 / 14 +err 3 |
| analyst_c | 4 / 0 / 36 | 4 / 0 / 36 | 4 / 0 / 36 |
| analyst_d | 0 / 0 / 37 | 0 / 0 / 37 | 0 / 0 / 37 |
| analyst_e | 1 / 1 / 4 +err 2 | 1 / 1 / 4 +err 2 | 1 / 1 / 4 +err 2 |
| analyst_f | 1 / 2 / 30 | 1 / 2 / 30 | 1 / 2 / 30 |
| analyst_g | 0 / 2 / 21 | 0 / 2 / 21 | 0 / 2 / 21 |
| financebench | 12 / 5 / 26 +err 2 | 12 / 5 / 26 +err 2 | 12 / 5 / 26 +err 2 |

### B1

`2026-12-07T01-29-44Z_b1-0.1.0_haiku.json` -> `2026-12-07T04-59-24Z_b1-0.1.0_haiku.json`; answers with a placeholder: 0 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| analyst_a | 17 / 2 / 13 +err 2 | 17 / 2 / 13 +err 2 | 17 / 2 / 13 +err 2 |
| analyst_b | 0 / 0 / 0 +n/a 24 | 0 / 0 / 0 +n/a 24 | 0 / 0 / 0 +n/a 24 |
| analyst_c | 23 / 10 / 6 +err 1 | 23 / 10 / 6 +err 1 | 23 / 10 / 6 +err 1 |
| analyst_d | 0 / 0 / 0 +n/a 37 | 0 / 0 / 0 +n/a 37 | 0 / 0 / 0 +n/a 37 |
| analyst_e | 5 / 0 / 1 +err 2 | 5 / 0 / 1 +err 2 | 5 / 0 / 1 +err 2 |
| analyst_f | 11 / 1 / 9 +err 4 +n/a 8 | 11 / 1 / 9 +err 4 +n/a 8 | 11 / 1 / 9 +err 4 +n/a 8 |
| analyst_g | 0 / 0 / 0 +n/a 23 | 0 / 0 / 0 +n/a 23 | 0 / 0 / 0 +n/a 23 |

### engine

`2026-12-07T01-28-56Z_engine-0.7.0_haiku.json` -> `2026-12-07T04-35-02Z_engine-0.7.0_haiku.json`; answers with a placeholder: 12 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| analyst_a | 29 / 1 / 4 | 24 / 6 / 4 | 29 / 1 / 4 |
| analyst_b | 13 / 10 / 1 | 12 / 11 / 1 | 13 / 10 / 1 |
| analyst_c | 35 / 3 / 2 | 34 / 5 / 1 | 35 / 3 / 2 |
| analyst_d | 20 / 15 / 2 | 19 / 16 / 2 | 20 / 15 / 2 |
| analyst_e | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 |
| analyst_f | 14 / 5 / 14 | 12 / 7 / 14 | 14 / 5 / 14 |
| analyst_g | 16 / 7 / 0 | 15 / 8 / 0 | 16 / 7 / 0 |
| financebench | 24 / 13 / 8 | 24 / 13 / 8 | 24 / 13 / 8 |

### engine+verifier

`2026-12-07T01-33-22Z_engine-0.7.0_haiku_verifier.json` -> `2026-12-07T04-38-45Z_engine-0.7.0_haiku_verifier.json`; answers with a placeholder: 1 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| analyst_a | 29 / 1 / 4 | 28 / 2 / 4 | 29 / 1 / 4 |
| analyst_b | 13 / 9 / 2 | 13 / 9 / 2 | 13 / 9 / 2 |
| analyst_c | 34 / 3 / 3 | 34 / 3 / 3 | 34 / 3 / 3 |
| analyst_d | 17 / 18 / 2 | 17 / 18 / 2 | 17 / 18 / 2 |
| analyst_e | 7 / 1 / 0 | 7 / 1 / 0 | 7 / 1 / 0 |
| analyst_f | 14 / 5 / 14 | 14 / 5 / 14 | 14 / 5 / 14 |
| analyst_g | 16 / 7 / 0 | 16 / 7 / 0 | 16 / 7 / 0 |
| financebench | 23 / 14 / 8 | 23 / 14 / 8 | 23 / 14 / 8 |

### engine_noscope

`2026-12-07T01-31-56Z_engine_noscope-0.7.0_haiku.json` -> `2026-12-07T04-41-45Z_engine_noscope-0.7.0_haiku.json`; answers with a placeholder: 12 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| analyst_a | 29 / 1 / 4 | 24 / 6 / 4 | 29 / 1 / 4 |
| analyst_b | 13 / 10 / 1 | 12 / 11 / 1 | 13 / 10 / 1 |
| analyst_c | 35 / 3 / 2 | 34 / 5 / 1 | 35 / 3 / 2 |
| analyst_d | 20 / 15 / 2 | 19 / 16 / 2 | 20 / 15 / 2 |
| analyst_e | 5 / 3 / 0 | 5 / 3 / 0 | 5 / 3 / 0 |
| analyst_f | 14 / 6 / 13 | 12 / 8 / 13 | 14 / 6 / 13 |
| analyst_g | 16 / 7 / 0 | 15 / 8 / 0 | 16 / 7 / 0 |
| financebench | 21 / 12 / 12 | 21 / 12 / 12 | 21 / 12 / 12 |

### engine_nocalc

`2026-12-07T01-33-08Z_engine_nocalc-0.7.0_haiku.json` -> `2026-12-07T04-45-05Z_engine_nocalc-0.7.0_haiku.json`; answers with a placeholder: 0 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| analyst_a | 29 / 1 / 4 | 29 / 1 / 4 | 29 / 1 / 4 |
| analyst_b | 13 / 10 / 1 | 13 / 10 / 1 | 13 / 10 / 1 |
| analyst_c | 35 / 4 / 1 | 35 / 4 / 1 | 35 / 4 / 1 |
| analyst_d | 21 / 14 / 2 | 21 / 14 / 2 | 21 / 14 / 2 |
| analyst_e | 7 / 1 / 0 | 7 / 1 / 0 | 7 / 1 / 0 |
| analyst_f | 15 / 4 / 14 | 15 / 4 / 14 | 15 / 4 / 14 |
| analyst_g | 13 / 10 / 0 | 13 / 10 / 0 | 13 / 10 / 0 |
| financebench | 19 / 21 / 5 | 19 / 21 / 5 | 19 / 21 / 5 |

### engine_nosql

`2026-12-07T02-21-22Z_engine_nosql-0.7.0_haiku.json` -> `2026-12-07T04-56-54Z_engine_nosql-0.7.0_haiku.json`; answers with a placeholder: 0 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| analyst_a | 0 / 20 / 14 | 0 / 20 / 14 | 0 / 20 / 14 |
| analyst_b | 5 / 13 / 6 | 5 / 13 / 6 | 5 / 13 / 6 |
| analyst_c | 8 / 9 / 23 | 8 / 9 / 23 | 8 / 9 / 23 |
| analyst_d | 1 / 21 / 15 | 1 / 21 / 15 | 1 / 21 / 15 |
| analyst_e | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 |
| analyst_f | 6 / 8 / 19 | 6 / 8 / 19 | 6 / 8 / 19 |
| analyst_g | 2 / 10 / 11 | 2 / 10 / 11 | 2 / 10 / 11 |
| financebench | 25 / 13 / 7 | 25 / 13 / 7 | 25 / 13 / 7 |

### longctx (FinanceBench)

`2026-12-07T01-29-24Z_longctx-0.1.0_haiku.json` -> `2026-12-07T04-59-41Z_longctx-0.1.0_haiku.json`; answers with a placeholder: 0 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| financebench | 29 / 3 / 2 +err 11 | 29 / 3 / 2 +err 11 | 29 / 3 / 2 +err 11 |

### engine, legacy dev sets, router planner

`2026-12-07T02-25-54Z_engine-0.7.0_haiku.json` -> `2026-12-07T05-03-00Z_engine-0.7.0_haiku.json`; answers with a placeholder: 6 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| financebench | 24 / 13 / 8 | 24 / 13 / 8 | 24 / 13 / 8 |
| numeric | 69 / 1 / 2 | 63 / 7 / 2 | 69 / 1 / 2 |
| narrative | 15 answered | 15 answered | 15 answered |
| unanswerable | 0 / 2 / 13 | 0 / 2 / 13 | 0 / 2 / 13 |

### engine, legacy dev sets, router onnx+llm@0.5

`2026-12-07T02-36-13Z_engine-0.7.0_haiku.json` -> `2026-12-07T05-06-35Z_engine-0.7.0_haiku.json`; answers with a placeholder: 6 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| financebench | 22 / 11 / 12 | 22 / 11 / 12 | 22 / 11 / 12 |
| numeric | 69 / 1 / 2 | 63 / 7 / 2 | 69 / 1 / 2 |
| narrative | 15 answered | 15 answered | 15 answered |
| unanswerable | 0 / 2 / 13 | 0 / 2 / 13 | 0 / 2 / 13 |

### engine, legacy dev sets, router onnx+llm@0.6

`2026-12-07T02-40-42Z_engine-0.7.0_haiku.json` -> `2026-12-07T05-09-33Z_engine-0.7.0_haiku.json`; answers with a placeholder: 6 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| financebench | 23 / 12 / 10 | 23 / 12 / 10 | 23 / 12 / 10 |
| numeric | 69 / 1 / 2 | 63 / 7 / 2 | 69 / 1 / 2 |
| narrative | 15 answered | 15 answered | 15 answered |
| unanswerable | 0 / 2 / 13 | 0 / 2 / 13 | 0 / 2 / 13 |

### engine, legacy dev sets, router onnx+llm@0.7

`2026-12-07T02-44-16Z_engine-0.7.0_haiku.json` -> `2026-12-07T05-13-14Z_engine-0.7.0_haiku.json`; answers with a placeholder: 6 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| financebench | 24 / 12 / 9 | 24 / 12 / 9 | 24 / 12 / 9 |
| numeric | 69 / 1 / 2 | 63 / 7 / 2 | 69 / 1 / 2 |
| narrative | 15 answered | 15 answered | 15 answered |
| unanswerable | 0 / 2 / 13 | 0 / 2 / 13 | 0 / 2 / 13 |

### engine, legacy dev sets, router onnx+llm@0.8

`2026-12-07T02-47-22Z_engine-0.7.0_haiku.json` -> `2026-12-07T05-16-45Z_engine-0.7.0_haiku.json`; answers with a placeholder: 6 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| financebench | 24 / 13 / 8 | 24 / 13 / 8 | 24 / 13 / 8 |
| numeric | 69 / 1 / 2 | 63 / 7 / 2 | 69 / 1 / 2 |
| narrative | 15 answered | 15 answered | 15 answered |
| unanswerable | 0 / 2 / 13 | 0 / 2 / 13 | 0 / 2 / 13 |

### engine, legacy dev sets, router onnx+llm@0.9

`2026-12-07T02-50-23Z_engine-0.7.0_haiku.json` -> `2026-12-07T05-19-50Z_engine-0.7.0_haiku.json`; answers with a placeholder: 6 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| financebench | 24 / 13 / 8 | 24 / 13 / 8 | 24 / 13 / 8 |
| numeric | 69 / 1 / 2 | 63 / 7 / 2 | 69 / 1 / 2 |
| narrative | 15 answered | 15 answered | 15 answered |
| unanswerable | 0 / 2 / 13 | 0 / 2 / 13 | 0 / 2 / 13 |

### engine, legacy dev sets, router onnx+llm@0.95

`2026-12-07T02-53-23Z_engine-0.7.0_haiku.json` -> `2026-12-07T05-23-17Z_engine-0.7.0_haiku.json`; answers with a placeholder: 6 before, 0 after.

| set | before | rule only | after |
|---|---|---|---|
| financebench | 24 / 13 / 8 | 24 / 13 / 8 | 24 / 13 / 8 |
| numeric | 69 / 1 / 2 | 63 / 7 / 2 | 69 / 1 / 2 |
| narrative | 15 answered | 15 answered | 15 answered |
| unanswerable | 0 / 2 / 13 | 0 / 2 / 13 | 0 / 2 / 13 |
