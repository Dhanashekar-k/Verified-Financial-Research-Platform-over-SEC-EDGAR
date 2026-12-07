# 15. Track L and Sprint E prep (2026-12-07)

Every number names its file. `NOT MEASURED` means no run produced it. Written after the load runs; the code and result files are the source, not this page.

## 1. What was done

| step | result | file |
|---|---|---|
| Daily spend cap | Set to 5.00 in `/opt/edgarqa/api.override.env` (the step printed `CAP DONE`; the outcome of the 0.01 production cap test is not recorded in a file, so it is NOT MEASURED here). Rate limit set to 15 burst, 60 an hour in the same file (ADR-101); both live after the v0.2.1 restart (`docker exec edgarqa-api printenv`, read 2026-12-07). | `docs/decisions.md` ADR-101, `docs/runbook.md` |
| Ingestion 06:00Z run | Execution `846b164b-...` SUCCEEDED in 4 s, output `{"days":[]}`; the four queues (filings, serving-loads, and both DLQs) held 0 messages. Read-only. Why `days` was empty: from `pipelines/ingest/discover.py` (`target_days`, `_discover_one`) the 06:00Z run on Monday 2026-12-07 looks at the target day Sunday 12-06 and the three days before it that are not done; the done markers `ingest/done/2026-12-05.json` and `2026-12-06.json` were both written by that run (`completed_at` 06:00:16Z, `index_status` absent, 0 filings, `complete` true) because a weekend day with no index is marked done (ADR-093), and 12-03 and 12-04 were already done from the manual run, so nothing was left to ingest. Tuesday's run (scheduled 2026-12-08T06:00Z) has target 12-07, Monday; 12-04 to 12-06 are done, so it looks at 12-07 alone, and if Monday's index is not yet published a weekday under 3 days old is left undone and retried (it is not marked done). Not run or tested; read from the code and the S3 markers, nothing changed. | Step Functions `edgarqa-ingest-daily` |
| T1, T2, T2b | Computed from the recorded Glue runs, not re-run; Cost Explorer cross-check. | `docs/milestones/track_l_glue_costs.json`, `docs/results.md`, ADR-099 |
| README, demo script | Drafted; fresh-clone test run and the README corrected by it (below). | `README.md`, `docs/demo_script.md` |
| `{rN}` hotfix | Cause, fix, scorer rule, replay rescore of 15 arms at $0, v0.2.1 deployed. | ADR-100, `eval/results/sprint_c_part2b/rescored_v2/before_after.md` |
| T8 (stubbed) and T7 (live, Haiku) | Run by Shekar from CloudShell; parsed. | `load/results/T8a.json`, `T8b.json`, `T8c.json`, `T7_live.json`, `T7_server_side_2026-12-07.json` |
| Reports | `make latency-report` and `make usage-report` run once on the box. | `load/results/latency_report_2026-12-07.json`, `eval/results/users/2026-12-07_usage.json` (re-run with the internal tenants excluded: 0 real users, 0 real questions, 37 excluded) |
| Load-test key | `key_id` 5 (`load-test (Track L)`) revoked; a request with it now returns 401. | `api_keys` on the box |

## 2. Findings that matter

1. **`{r1}` reached readers (found after seeing dev results).** 12 of 244 recorded engine answers showed an unfilled result id; the scorers read claim values, so 11 of them still counted correct. The earlier "0 display bugs" check had looked for other patterns. Fixed in v0.2.1 (ADR-100); no question changed state in any of 15 replayed arms, because every leak was filled. The leak was worth 11 correct answers (engine, analyst dev: 135/41 against 124/53 under the new rule on the old text, `before_after.json`). The live smoke of av2-A1-002 now reads "$7.43 per share [1]" (`smoke_2026-12-07_v0.2.1.json`).
2. **A packaging defect, found by the T8a run; fixed in v0.2.2 (ADR-102, 2026-12-07 07:03Z).** The image does not contain `eval/gen/numeric_metrics_verified.txt` (`.dockerignore` excludes `eval/gen`), but `app/engine/plan/catalog.py` `VERIFIED_PATH` points there and the compiler reads it when a fallback needs the verified-metrics list. The API log has 242 HTTP 500s with `FileNotFoundError` in the T8a window (`load/results/box_log_counts_2026-12-07.json`; typed in from `docker logs`, the log is not kept; the 98 HTTP 503s in the same log are not explained). A real question that reaches such a fallback would get a 500 the same way. No 500 was seen outside the T8a window in the 4 hours of log read (a 500 leaves no `usage_log` row, so this is the only evidence); whether a tester could hit it is NOT MEASURED. v0.2.2 copies the file into the image and adds a test that fails if any runtime file is left out; smoke and the box log are in `docs/results.md` (last section). T8a is NOT MEASURED for v0.2.1.
3. **Load results are mostly NOT MEASURED, honestly.** T8a no rate passed (p99 1,536 ms at 25/s, with the 500s above in the error rate); T8b 200 requests/s passes p95 <= 100 ms; T8c no rate passed (1.6 to 4.7 requests/s achieved at any target, errors 14% to 100%, cause not diagnosed). See `docs/results.md`.
4. **T7 is 18 answers, not 20.** Two asks got HTTP 429 (15 burst, 60 an hour, one user; `box_log_counts_2026-12-07.json`), and k6 counted 4 failures of 20; the other 2 are unreconciled. Server side: p50 18.4 s, p95 25.8 s; numeric p50 3.0 s, narrative p50 21.7 s; `engine.compose` p50 11.2 s is the largest single stage across the 18 (routes mixed). The first two numeric asks took 19 s each against 0.9 to 3.7 s for the rest, not diagnosed.

## 3. Fresh-clone test (README "How to reproduce")

Run from a fresh clone on the Mac, in pieces, not as one script. Recorded in the scratchpad logs, not saved to the repo: `make test` after `uv sync --all-groups` and `make fetch-model` took 7 m 21.8 s (all pass); `make test` after only `uv sync` stopped in 23.7 s with collection errors. README states `make lint` 7 s and `make check-gold` under 1 s. Times for `uv sync --all-groups` and `make fetch-model`: NOT MEASURED. Four README gaps were found and fixed: `uv sync` was not enough (needs `--all-groups`), `make fetch-model` was missing, `make bench` replay needs the serving DB, and `verify-adversarial` and `verify-ablation` fail in a fresh clone (stated in the README). The M12 target of a quickstart under 30 minutes is therefore NOT MEASURED end to end.

## 4. API dollars spent in this prep

Server-side `cost_usd` of the rows (`usage_log`, via `make llm-spend` and the T7 query): T7 sample $0.7181 (18 answers); v0.2.1 smoke, three asks $0.0243 (`smoke_2026-12-07_v0.2.1.json`). `make llm-spend` shows $0.8675 for all of 2026-12-07 (25 requests), of which the rest, $0.1251 by subtraction, is earlier asks that day. The replay rescore cost $0.0000 (15 files). T8 used the stub path, $0. 

## 5. Open, for Shekar

- Optionally re-run T8a (25 and 50/s) on v0.2.2, and T8c (T8c's cause is separate and still unknown) and, if wanted, T7 with a higher burst (18 answers plus 2 refusals went through in about 3 minutes).
- Review the README and demo script edits; the demo asks list assumed 5 per key before, now 15 on the box.
- The `ORIGIN_VERIFY` header value appeared in this session's tool output once; rotate it if the transcript is shared.
- Existing loose ends in CLAUDE.md are unchanged.
