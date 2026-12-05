# Cassettes Sprint A made stale (nothing was recorded or deleted)

A cassette key hashes the model, the system prompt, the messages, the output schema and the token
cap (`app/llm/client.py` `request_key`). Counted by the shape of each recorded output in
`eval/cassettes/` (2,098 files, counted 2026-12-05):

| Recorded call | Files | Stale? | Why |
|---|---:|---|---|
| Planner (Haiku, `QueryPlan`) | 490 | **all** | the planner instructions, the 54-metric catalog list and the `QueryPlan` schema (`operation` values, `assumptions`) changed (ADR-052, ADR-054) |
| Writer, `Answer` (Haiku 537, Sonnet 642) | 1,179 | **all** | the `Answer` schema gained `caveats` and the `calc` provenance (ADR-051, ADR-052); the engine's composer prompt changed; the passages it is shown changed (ADR-053). Baseline and long-context cassettes go with them: same schema |
| Correctness judge (Sonnet) | 306 | **all** | rubric v3 (ADR-051) |
| Narrative judge (Sonnet) | 123 | no | prompt and schema untouched |
| Support judge | 0 recorded | n/a | |

So Sprint B must re-record: the planner for every question it runs (dev: 4 legacy sets, 168 + 45 +
15 + 15 ... per `eval/sets/splits.json`), the engine writer, the baseline writer (B0 now uses Haiku
and k 24, so it is a new run in any case), the long-context writer if B1 is run on FinanceBench,
and the correctness judge on every FinanceBench row. `eval.rejudge` re-judges the two old results
files from their stored answer text and is the only call that needs no re-run of a system.

The narrative judge cassettes stay valid only while the narrative answers they judged are the same
text; a new engine run produces new answers and therefore new judge calls.
