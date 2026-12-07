# Alpha checklist (M9 section 3.5)

Tick an item only when you have seen it work on the deployed service. Nothing is ticked as of 2026-12-07 (the service has been deployed since 2026-12-07 03:04Z, v0.2.0, but each item needs to be seen working; one is partly seen). Commands are in `docs/runbook.md`.

## Before inviting anyone
- [ ] `terraform apply` done; `terraform output cloudfront_domain` answers on a phone and a laptop.
- [ ] The real Anthropic key is in SSM (`/edgarqa/anthropic_api_key`), not the `REPLACE_ME` placeholder.
- [ ] The Claude console spend limit for the workspace is set (the API's own cap is the second line of defense).
- [ ] **Spend cap tested in production (partly seen, not ticked):** set `EDGARQA_API_DAILY_SPEND_CAP_USD=0.01` in `/opt/edgarqa/api.override.env`, redeploy, ask a new question, confirm the `503 spend_cap_reached` message in the UI, then restore the value (default 3.00) and redeploy. Partly seen 2026-12-07 ~04:00Z through CloudFront with `POST /v1/ask` (the API response only; the UI message, which this item requires, was NOT seen, so it stays unticked): HTTP 503, `code: spend_cap_reached`, request_id `req_1a24ea19aebbe247b1e55ca67c5`; the cap was then set to 5.00 (not the 3.00 default; reason: the cap is global per day) and `/v1/health` answered 200. The UI rendering of the message was not checked.
- [ ] **Rate limit tested:** six distinct questions in a minute with one key give a `429` with a wait time on the sixth.
- [ ] One invite code per tester, each named in `tenants` (`docker exec edgarqa-api python -m app.api.ops invites --name ...`), so feedback is attributable.
- [ ] The error page is friendly: stop the container, load the page, ask a question: no stack trace, no raw JSON in the UI (`docker start edgarqa-api` afterwards).
- [ ] The privacy note is on the About page (questions are logged against the invite code; do not enter personal data).
- [ ] The origin is locked: `curl -i http://<elastic-ip>/v1/health` from outside the box times out (security group) and `curl -i https://<domain>/v1/health` answers.
- [ ] No SSH: the security group has no port 22; access is Session Manager only.
- [ ] Phone test on **iOS Safari** and **Android Chrome**: redeem, ask, open a citation (full-screen drawer), thumbs, follow-up.
- [ ] Re-measure the M3 latencies on the box (numeric lookup, hybrid search) and record them in `docs/results.md` through the results files.
- [ ] `make stop-serving` and `make destroy-compute` tested once (the second only in a window where the box may go away; back up first).

## Release pipeline
- [ ] A tag deploy ran green end to end.
- [ ] The intentional bad deploy ran: the job passed, the log says "rolled back to", the public URL still answers.

## While testers use it
- [ ] `make usage-report` each day (`eval/results/users/<date>_usage.json`); `make llm-spend` and `make cost-today` on Monday and Thursday.
- [ ] Every thumbs-down and refusal triaged (`feedback.triage_label`).
