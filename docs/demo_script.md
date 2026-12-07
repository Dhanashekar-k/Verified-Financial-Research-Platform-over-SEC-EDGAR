# Demo script: 3 minutes

Draft for Shekar to rehearse and rewrite in your own voice. **Nothing here was run live in this prep.** Each question below has a recorded result from a dev run (`eval/results/sprint_c_part2b/rescored/2026-12-07T01-28-56Z_engine-0.7.0_haiku.json`, the row id is given); the wording the system gives live can differ, and the latencies in that file are from cassette replay, not from the live service, so quote none of them. The only live figures I have are the four smoke asks of 2026-12-07 (`eval/results/sprint_c_part2b/smoke_2026-12-07.json`, one ask each).

## Before you start (not on camera)

- **Make a handful of asks, no more than about 15 (the burst) in a row.** Since 2026-12-07 the box allows a burst of 15 and a refill of 60 an hour for every key (ADR-101, `/opt/edgarqa/api.override.env`; the code defaults are 5 and 20), taken *before* the cache lookup, so a cached ask still spends a token. A key that runs dry gets `429` with a wait time (in the T7 run it did after 18 answers in about 3 minutes, `load/results/box_log_counts_2026-12-07.json`). The script uses 4 asks.
- **The box must be up** (`make status`), `/v1/health` must answer, and the daily spend cap (5.00 since 2026-12-07) must not be spent (`make llm-spend`). The dollar cost of this exact list of asks is NOT MEASURED; the smoke asks cost $0.0139 (numeric), $0.0540 (text) and $0.00007 (refusal) each (`smoke_2026-12-07.json`, one ask each).
- **Open the Jaeger tunnel before you start** (runbook section 6, a Session Manager port-forward to 16686 on the box) so the last beat is one click.
- **Rehearse each ask once the day before** and write down what you actually saw. If a question changes its answer, swap it; do not edit the script to match what you hoped for.
- The `{r1}` leak (12 of 244 recorded answers showed it, e.g. av2-D2-001 "Accenture plc at {r1}") is fixed in v0.2.1 (ADR-100): the live smoke of av2-A1-002, av2-D2-001 and av2-C1-001 showed the figures filled (`eval/results/sprint_c_part2b/smoke_2026-12-07_v0.2.1.json`). The latencies in the recorded dev file are replay times; the live ones are in `docs/results.md` (T7).

## The five beats

### 0:00 to 0:20. What this is (say, no click)
"You can ask questions about SEC filings. Numbers come out of the filing's XBRL data through a compiled query, not from the model's memory. Text comes from retrieval. Every claim has a citation, and when the filings do not support an answer, it says so and shows what it did find."

### 0:20 to 0:55. A cross-company question
Ask: **"EOG RESOURCES INC versus SLB LIMITED/NV: who reported the larger net cash provided by operating activities in fiscal year 2021, and by what amount?"** (av2-D1-002)

Recorded answer: EOG larger, $8.8 billion against SLB's $4.7 billion, difference $4.1 billion, three citations. Say: "The two numbers are facts from the filings; the difference is computed by code from those two cited numbers. The model does not do the subtraction."
*A ratio across two companies is not in the recorded dev items* (the D family compares amounts and ranks). If you want a ratio, ask "Compare the current ratio of Insulet Corp and Xylem Inc. in fiscal 2021" as an unrehearsed extra and keep it only if it answers cleanly; Insulet's current ratio alone was 5.81x (av2-C1-004) and Xylem's quick ratio 1.77x (av2-C1-014) in the recorded run.

### 0:55 to 1:20. Click a citation
Click `[1]`. The drawer opens full-screen on a phone. Say: "A numeric citation is a fact id; it names the XBRL concept, the period and the filing." For a text citation (next beats) the drawer shows the exact passage and links to the SEC document with a text fragment. The click-through was checked on the live service for one chunk (Hormel `0000048465-26-000071#1A#0017`, HTTP 200, `docs/review/14_sprint_c_part2b.md` section 4); the 5-in-a-browser fragment check is still open (CLAUDE.md, loose ends), so do not promise that every link scrolls to the quote.

### 1:20 to 1:45. A trend
Ask: **"How did W.W. GRAINGER, INC.'s net cash provided by operating activities trend from fiscal year 2021 to fiscal year 2023? Say whether it was increasing, decreasing or mixed, ..."** (av2-B2-001; use the full question text from the row)

Recorded: increasing, $937.0 million, $1.3 billion, $2.0 billion, FY2023 the peak, three citations. Say: "Each point is its own cited fact."

### 1:45 to 2:10. A labelled text fallback
Ask: **"What does Microsoft say about competition in its cloud business?"** (live smoke ask: narrative route, 6 claims, 6 citations, caveat "read from the filing text, not from XBRL", $0.0540, 19,406 ms in `smoke_2026-12-07.json`).

Say: "There is no number to look up, so it reads the filing text and says so in the caveat. That label is the point: you can always tell XBRL from prose." Wait out the 19 seconds (it is one ask, one data point): talk through the architecture slide or the refusal setup while it runs.
Alternate if you want a *numeric* question that falls back to text: "MGM Resorts International's revenue dropped in fiscal year 2022. What was the reason?" (av2-F4-001: it says revenue did not drop, rose 36%, labelled "read from the filing text, not from XBRL").

### 2:10 to 2:35. A refusal that says what it found
Ask: **"What was Alexandria Real Estate Equities' cost of revenue in 2022?"** (av2-F1-001)

Recorded: it declines, and shows what it found (total revenues for 2022 of $33,052 thousand and total expenses of $277,647 thousand, "a total that is not broken out into cost of revenue") and what is missing (an explicit cost of revenue line). Say: "A refusal is an answer. It tells you which numbers it did find and which one it could not." If you want the out-of-scope kind as well: "Will Tesla's stock price go up next year?" (live smoke ask: refused, `out_of_scope`, $0.00007, 1,238 ms), but that is a fifth ask.

### 2:35 to 3:00. The cost and latency trace
Open Jaeger (http://localhost:16686, service `edgarqa-api`), find the `api.ask` trace of the text ask. Show the child spans (`api.spend`, `api.engine`, the model calls) with `model`, `input_tokens`, `output_tokens`, `cost_usd`. Say: "Every stage is a span with its tokens and dollars; the 19 seconds are mostly the writer, not the database." *That last sentence is a guess until you read the real trace; replace it with what the spans show.* Per-stage p50 and p95 across the T7 sample are in `load/results/T7_server_side_2026-12-07.json`: across all 18 asks (numeric and narrative mixed) `engine.compose`, the writer call, was the largest single stage at p50 11.2 s, then `engine.retrieve` 3.8 s, `engine.plan` 1.1 s, `engine.compile` 21 ms; no narrative-only stage figure exists, and retrieval is not split into embedding, rerank and database time. A narrative ask took p50 21.7 s in total.

## If something goes wrong

- A `503 spend_cap_reached` or `busy` page: say what it is; it is the system working as designed (ADR-070, ADR-072). Do not retry in a loop.
- A `429`: you went past 5 asks. Wait for the retry time shown.
- A wrong answer: say so, then open the citation. The honest line is the one in the README: dev results, the pre-registered rule against the naive baseline still fails on FinanceBench dev (`docs/review/14_sprint_c_part2b.md` section 3).
- The box is stopped: the page shows the friendly error; start it (`make start-serving YES=1`, billed while it runs) or demo from the recorded screenshots.
