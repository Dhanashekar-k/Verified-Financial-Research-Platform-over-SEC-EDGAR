# V2 Evaluation and Roadmap: Verified Financial Research Platform over SEC EDGAR

Planning artifact 3 of 5. Written 2026-12-11. **Every number in a "target" column is a target, not a result.** V1 baselines are from files at commit `a4db6c9`; where a baseline does not exist yet, the table says how it will be measured. Nothing here starts before the cross-project review.

Assumptions used throughout: effort is the owner's focused hours; pace is 15 to 20 hours a week beside a job search; "hand-written" means typed by the owner without generated code; model spend is estimated from V1's recorded costs (test sprint: $10.68 for ten arms over 790 questions in batch mode); cloud spend assumes the lake still exists and the serving box can be restarted or rebuilt.

---

## 1. Pre-registration

V1's best habit is kept and extended. One file, `planning/v2/PREREG.md`, is written and committed **before any V2 engine code**, its sha256 pinned in a config that a CI test checks, exactly as `eval/gen/analyst_v2_prereg.json` does today.

Frozen in that file:
1. Construction rules, sizes and authorship of each new set; the split rule (company-disjoint for single turns, whole conversations kept together, seed fixed).
2. The `AnswerRecord` schema and the record-based scoring rules; which item types go to the judge.
3. The arms, their models, token caps and what each is told.
4. The decision rule and its thresholds (section 4). The practitioner-derived floors are filled in after discovery (milestone M2) and before any V2 system touches a test split; the commit that fills them is recorded.
5. The analysis plan (section 6), the regression limits (section 5), stopping rules, and what is labelled exploratory.

Rules carried over: gold is checksummed and never edited after a score is seen; each test split runs once per arm; no engine, prompt, scorer or config change after the first test result; anything found afterwards is reported, not fixed in place.

What V1 teaches about the rule itself: the old decision rule ("more correct and no more wrong than B0") could not be passed by any system that answers, because B0 abstained on 80 to 86% of questions. A pre-registered rule has to be checked for passability before it is frozen. The new rule is tested on V1's existing outputs first.

---

## 2. Data

### 2.1 Status of existing sets

| Set | n (test) | Status for V2 | Why |
|---|---:|---|---|
| `analyst_v2` A to G | 447 | **Regression and instrument validation only** | Seen once; this audit read its wrong rows; scorer defects known |
| Legacy numeric | 168 | Regression limit | Second look in V1 |
| FinanceBench | 105 (+45 dev) | **Development only** | Dev iterated; test seen twice. No final V2 claim rests on it |
| Narrative, unanswerable | 35 each | Regression monitor | Second look; narrative judge uncalibrated |
| Injected-error set | 339 | Regression for the overlay | Mechanical mutations; upper bound only |
| Tester questions (2026-12-07) | 118 | Development only | Fixes were built on them |

### 2.2 New sets (proposal)

| Set | Size target | Written by | Gold | Use |
|---|---|---|---|---|
| **PW-1** practitioner single-turn | 120 to 150 (minimum 80) | Practitioners and independent finance-literate participants, from their own recent look-ups; no template | Independent SQL oracle for numeric items, checked by the author; a marked passage for document items; two-annotator adjudication | Primary held-out for precision and coverage |
| **PW-C** human-written conversations | 60 to 100 conversations, 2 to 4 turns | Same people plus the owner and the second annotator; each turn labelled for ambiguity | SQL oracle per turn; ambiguous turns carry the accepted readings | Primary held-out for C1 |
| **GEN-3** regenerated analyst set | About 300 test | Generator, new company-disjoint draw, corpus-relative "latest year" | SQL oracle with second source, as V1 | Secondary; family-level regression with a validated scorer |
| **SUF** sufficiency pairs | About 300 pairs | Built by removing or inserting the gold passage | By construction | Development of the C3 gate only |
| **LBL** instrument labels | 306 V1 engine rows plus 60 baseline rows | Two annotators, blind to arm | Adjudicated | Instrument validation |

Dev and test: PW-1 and PW-C are split 30/70 before any system sees them. With sets this small the dev share is for prompt examples and debugging only.

Honest limits: practitioner sets will be small and their authors self-selected; intervals will be wide and will be printed. If recruitment yields fewer than 80 practitioner questions, the set is labelled "independent participants" and the claim wording changes (see the FDE document).

---

## 3. Arms

| Arm | What it is | Told the document? |
|---|---|---|
| V1 | Tag `v0.4.0`, Haiku writer, verifier off | No |
| R0 | V1 plus the previous turn's results in the planner prompt | No |
| IR | Typed program, checker, executor, template rendering; no session state | No |
| IR+S | IR plus server-side bindings and the reference resolver | No |
| IR+S+G | IR+S plus the sufficiency gate (cluster C3) | No |
| AGENT | Single tool loop over the same deterministic tools | No |
| RAG-F | Retrieval with a company and year filter, one writer call (a fair "standard RAG") | No |
| LONGCTX | Long-context read of the original filing text at the model's real context limit | **Yes**, and the tables say so |

An "engine told the document" arm is added on document questions so that the comparison with LONGCTX is like for like.

---

## 4. Metrics

| ID | Metric | V1 baseline | Numerator / denominator | Workload | Compared with | n and repeats | Statistics | Acceptance and failure | Target / stretch | Cost | Confounders |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P1 | Scorer validity | Not measured. Audit estimate: 42 of 72 analyst "wrong" verdicts are artifacts (one reader) | Sensitivity: scored correct and human correct / human correct. Specificity: scored not correct and human not correct / human not correct | LBL: 106 engine rows scored wrong, 150 scored correct, 50 abstained, 60 baseline rows | Old scorer on the same rows | 366 rows, one pass, two annotators | Wilson intervals by family; kappa between annotators | Accept if both rates have a lower 95% bound at or above 0.93. Fail: a family below 0.90 is reported on human labels only | 0.97 / 0.99 | $0 | Annotator leniency; rows reflect V1's answer style |
| P2 | Judge agreement | kappa 0.685, n 46, one annotator | Cohen's kappa of judge against adjudicated labels | 150 or more items across FinanceBench dev, narrative, false-premise | Rubric v3 | 150, one pass | Bootstrap interval | Accept at kappa 0.75 with lower bound 0.65. Fail: judged families reported on labelled subsets only | 0.75 / 0.85 | Under $3 | Prevalence shifts kappa; report raw agreement too |
| P3 | Conversation success | 9 of 21 on generated conversations (Wilson 24.5 to 63.5). On PW-C: measured in M3 | Conversations with every turn correct / conversations. A clarifying question counts as correct only on a turn labelled ambiguous | PW-C test | V1, R0, IR, AGENT | 60 or more conversations; 3 repeats on 20 | Exact McNemar, paired; bootstrap clustered by conversation | Accept if IR+S beats V1 by 20 points with a lower bound above 0 **and** is not worse than R0. Fail: report, keep the simpler arm | +20 points / 80% absolute | $3 to $6 | Authors' phrasing; ambiguity labels |
| P4 | Wrong-turn rate in conversations | 15 engine-caused of 60 turns by audit reading | Turns stating a wrong value or referent / turns | PW-C test | as P3 | 180 or more turns | Clustered interval | Accept at or under 8% | 8% / 4% | with P3 | as P3 |
| P5 | Relational single-turn correctness | Family D 48 of 73 as scored; 71 of 73 by audit reading | Correct / items; wrong / items | GEN-3 relational families and PW-1 relational subset | V1 rescored with the validated scorer | About 100 | Paired bootstrap | Accept if wrong is at or under 3% and no worse than V1 rescored | 3% / 1% | $1 to $2 | Generated phrasing |
| P6 | Answered precision at coverage | Analyst A to F: 86.0% at 88.4% answered. On PW-1: measured in M8 | Correct / answered, with answered / all beside it | PW-1 test | V1, RAG-F, AGENT, LONGCTX on document items | 85 or more test items | Wilson; paired difference with the strongest baseline | Floor set from discovery (planning value: 95% on numeric items at 80% coverage). Fail: below floor, reported as such | floor / floor + 3 | $4 to $8 | Small n; self-selected authors |
| P7 | Numeric latency and model cost | p50 3.0 s (n 9), 3.8 s (n 15), 4.7 s on the tester day (n 82); about $0.003 per numeric ask (n 9, Haiku) | Wall-clock per uncached numeric ask; model dollars per ask | 100 or more uncached numeric questions, V1 and V2 interleaved on the same questions | V1 | 100 each | Paired bootstrap on per-question differences; p50 and p95 | Accept at p50 at or under 2.0 s and cost down 40% | 2.0 s / 1.5 s | $2 to $4 plus box time | Provider latency drift, cache state, box class |
| P8 | Risk at coverage on document questions (C3) | FinanceBench test: 25 wrong of 93 answered (26.9%) at 88.6% coverage; development only | Wrong / answered at a fixed coverage; area under the risk-coverage curve | PW-1 document items and a fresh document set | V1, G1 threshold, G3 judge, LONGCTX | 80 or more | Bootstrap on the area; threshold chosen on dev only | Accept at risk at or under 12% at coverage at or above 70% | 12% / 8% | $10 to $20 | Evidence labels; reader cost |
| P9 | Abstain-or-escalate on insufficient evidence (C3) | 3 of 29 abstained (10%) | Abstained or escalated / cases whose context lacks the gold passage | SUF dev, then fresh | G0 to G3 | About 150 per class | Wilson | Accept at 70% with false abstention at or under 10% on sufficient cases (V1: 3 of 40) | 70% / 85% | with P8 | Counterfactual contexts differ from natural misses |
| P10 | Reproducibility | Fresh clone cannot replay evaluations without the box | Smoke set reproduced from a fresh clone with the local snapshot | 60-item smoke | none | pass or fail | none | Pass | pass | $0 | none |
| P11 | Practitioner acceptance | None | See the FDE document | Participants' own tasks | Their current method | 5 to 8 people | Counts with intervals; no significance claims | See the FDE document | | Box time | Selection, facilitator effect |

### Regression limits (section 5 of the pre-registration)

| Capability | V1 | Limit for any V2 arm that ships |
|---|---|---|
| Legacy numeric (168) | 160 correct, 5 wrong | at least 155 correct, at most 8 wrong |
| Families A and B (GEN-3) | 135 of 140 correct, 1 wrong | at least 94% correct, at most 2% wrong |
| Rightful refusal (fresh unanswerable items, 60 or more) | 31 of 35 | not below V1 measured on the same items |
| Provenance | every numeric claim carries fact ids | unchanged; enforced by the harness |
| Injected-error catch in cited claims | 229 of 229 | 229 of 229 with the overlay, with no answer text changed |

---

## 5. Experiments

| ID | Question | Design | Milestone | Cost |
|---|---|---|---|---|
| E0 | What are the scorer's error rates? | LBL labelling and both scorers on identical rows | M1 | $0 |
| E1 | Does result echo fix follow-ups? | V1 against R0 on PW-C dev | M3 | under $3 |
| E2 | Where does FinanceBench lose? | Engine told the document against LONGCTX, FinanceBench dev | M10 | under $2 |
| E3 | How large is run-to-run variance? | Three repeats of V1 on a 150-item subsample | M1 | about $1 |
| E4 | What does each part of C1 contribute? | V1, R0, IR, IR+S, IR+S with the composer on | M8 | in the M8 budget |
| E5 | Does a tool loop do as well? | AGENT on the same sets; trajectory measures | M8 | $3 to $6 |
| E6 | Did numeric latency and cost fall? | Interleaved V1 and V2 on the live box | M9 | $2 to $4 |
| E7 | Can sufficiency be predicted? | SUF pairs; G1, G2, G3; risk-coverage curves | M10 | $10 to $20 |
| E8 | Are statements missing from the parsed corpus? | Count filings with no statement heading in any chunk; read 20 | M1 | $0 |
| E9 | What throttles the retrieval path? | EXPLAIN on scoped dense queries; stage timings with `scoped` on and off | M12 | box time |

---

## 6. Analysis plan

- Every rate is printed with its n and a 95% interval. Single rates: Wilson. Differences between arms: question-level paired differences with a bootstrap of 10,000 resamples, clustered by company for single turns and by conversation for turns.
- Paired binary outcomes: exact McNemar.
- Families: Holm correction when more than one family-level claim is made.
- Repeats: three runs on a subsample give a run-to-run standard deviation, reported beside the headline. If it exceeds 2 points the headline is the mean of three full runs and the budget line grows.
- Power, stated before the run: 60 conversations detect a 25-point paired gain at 80% power with about 35% discordant pairs; 15 points needs about 100. With 85 PW-1 test items a single rate has a half-width near 8 points at 85%.
- Outcome states stay three-valued (correct, wrong, abstained), with "clarify" added for conversations.
- Negative and inconclusive results are reported in the same tables as positive ones.

---

## 7. Roadmap

Tiers: **Minimum coherent V2** = M0, M1, M3 to M8, M14. **Portfolio-ready** adds M2, M9, M13 and, if gate G2 favours it, M10. **Stretch** = M11, M12. M2 starts at M0 because recruitment has the longest lead time.

| # | Milestone | Depends on | Likely files or components | Tasks | Tests and acceptance | Effort (h) | Spend | Learning tasks | Risks | Stop or cut rule |
|---|---|---|---|---|---|---:|---|---|---|---|
| M0 | Corrections and freeze | Cross-project review | Resumes, `README.md`, `docs/resume_bullets.md`; `planning/v2/PREREG.md`; a local facts snapshot | Correct the four claims (BF-1). Confirm who used the tester keys. Write and pin the pre-registration. Restore facts for the tracked companies into local Postgres (BF-7). Confirm remaining credits | V1 numeric set replays locally to 160 / 5 / 3. Pin test passes | 6 to 10 | $0 to $3 | Read your own ADR-047 and the compiler end to end | Lake or box gone | If facts cannot be restored in 10 h, add a data-restore milestone and re-plan |
| M1 | Instrument validation | M0 | `eval/analyst_scorers.py`, `eval/schemas.py`, `eval/judges/`, new `eval/records.py`, `.github/workflows/ci.yml` | Labelling guide; two annotators label LBL; `AnswerRecord` contract; record scorer (hand-written); judge set of 150; BF-5, BF-6, BF-8; E3, E8; restated V1 table under both instruments | P1 and P2 thresholds; every audit artifact row is a regression test; CI fails on a type error and on the smoke set | 22 to 32 | $0 to $5 | Wilson, McNemar, cluster bootstrap and kappa by hand | Annotators disagree | If annotator kappa is under 0.6, fix the guide before going on |
| M2 | Discovery with practitioners | M0 | `planning/v2/research/` notes; requirements document | Recruit; 5 to 8 interviews; requirements; collect PW-1 and PW-C questions; fill the decision-rule floors | At least 5 interviews with people who read filings for work or study and are not friends; at least 80 participant-written questions | 12 to 18 | $0 to $160 (optional incentives) | Interview technique; writing requirements | Nobody responds | After 4 weeks under 3 practitioners: switch to the fallback protocol and relabel the sets |
| G2 | **Gate: order of C1 and C3** | M2 | none | Count participant tasks by type | If 60% or more are document questions, M10 moves ahead of M5 | 1 | $0 | | | |
| M3 | Follow-up baseline and conversation set | M1, part of M2 | A V2 branch of `app/engine/previous.py`; `eval/sets/pw_c/` | Build PW-C; implement R0 behind a flag; run E1 on dev | PW-C checksummed and split; E1 table | 10 to 14 | under $3 | Reproduce G-023 turn 2 and G-010 turn 3 as failing tests | Too few conversations | Under 40 conversations: add owner-written ones and label the authorship |
| G3 | **Gate: is typed state needed?** | M3 | none | Compare R0 with the P3 target on dev | If R0 meets it, M5 shrinks to R0 plus server-side storage | 1 | $0 | | | |
| M4 | IR core | M1 | new `app/engine/ir/` (`program.py`, `check.py`, `execute.py`); `docs/plan/05_data_contracts.md`; an ADR | Program and result models; checker; executor over V1 leaf resolution; differential tests against the generator's SQL; property tests | Invariants 2, 3, 5, 6 as property tests; differential agreement on GEN-3 dev | 40 to 55 | $0 to $5 | The four no-AI exercises in the master plan | Scope creep | Past 70 h: cut `formula` and `series` from the first version |
| M5 | Session state, resolver, `/v2/ask` | M4, G3 | `app/engine/session/`, `app/api/`, a migration, `serving/sql/api` | Tables; resolver and ambiguity table; API v2; shadow mode; read-only role (BF-3, BF-4) | Resolver table tests; tenant isolation test; shadow diff report | 22 to 32 | $0 | Design the ambiguity table on paper first | Planner cannot emit `ref` reliably | Program validity under 90% on dev after two prompt rounds: fall back to R0 for state |
| M6 | Template renderer and verification overlay | M4 | `app/engine/render/`, `app/engine/verify/` | Templates for each item kind; overlay that annotates and withholds; injected-error regression | "No free numerals" test; injected set 229 of 229 with unchanged text | 12 to 18 | $0 | | Stiff wording | Wording is polished only after M8 |
| M7 | Planner for programs | M4 to M6 | `app/engine/plan/planner.py`, few-shot file | Prompt and examples for programs; one repair attempt; dev iteration on GEN-3 dev and PW dev | Program validity and dev outcome tables | 14 to 20 | $8 to $15 | Structured output failure modes | Overfitting to dev | Two prompt rounds, then freeze |
| M13 | Agent baseline arm | M4 | `eval/systems.py`, a small tool module | Tool schemas, stop rules, trajectory logging | Runs on dev within budget | 8 to 12 | $3 to $6 | Tool-call loops and budgets | Cost | Cap at 8 calls per question |
| M8 | Final evaluation, once | M1 to M7, sets frozen | `eval/run.py`, `eval/final_report.py`, results directory | Gates, estimate, one run per arm, three repeats on the subsample, report | Pre-registration checks pass; tables with intervals; negative results included | 10 to 14 | $12 to $25 | Read every wrong row yourself | Budget | Arms are run in priority order; reader arms last |
| M9 | Acceptance sessions | M8, M2 participants | Live box; session notes | Task-based sessions; E6 latency A/B; triage | Criteria in the FDE document | 12 to 16 | $13 to $31 | Facilitation | No-shows | Minimum 4 sessions or use the fallback |
| M10 | Sufficiency gate (C3) | M1; ordered by G2 | `app/engine/gate/`, `eval/sets/suf/` | E2; SUF pairs; G1, G2, G3; curves; threshold on dev | P8 and P9 | 28 to 40 | $10 to $20 | Draw V1's risk-coverage curve by hand | Labels too few | If no selector beats the score threshold, ship the threshold and say so |
| M11 | Scoped reader escalation (stretch) | M10 | `app/engine/longctx.py` | Reader over original filing text, cap from the model's real limit, prompt caching, cost table | Cost-accuracy table | 16 to 24 | $10 to $25 | Token economics | Cost | Cut first |
| M12 | Retrieval-path diagnosis (stretch) | Box running | `app/engine/retrieval/dense.py` | E9; btree-plus-exact for selective scopes; rerun T8a and T8c | Before and after stage timings | 8 to 12 | $5 to $10 | Filtered vector search | Needs the box | Cut second |
| M14 | Write-up and interview drill | M8 | README, results, a design note, demo | One design document you wrote; results with limits; `/interview-me` on every hand-written module | You can whiteboard the checker and the resolver unaided | 10 to 14 | $0 | Mock interviews | | |

### Effort and calendar

| Tier | Milestones | Hours | Weeks at 18 h/week |
|---|---|---:|---:|
| Fallback "V1.5" | M0, M1, M2, M3, M9, M14 | 72 to 104 | 4 to 6 |
| Minimum coherent V2 | M0, M1, M3, M4, M5, M6, M7, M8, M14 | 146 to 209 | 8 to 12 |
| Portfolio-ready | minimum + M2, M9, M13 | 178 to 255 | 10 to 14 |
| Portfolio-ready with C3 | + M10 | 206 to 295 | 11 to 16 |
| Stretch | + M11, M12 | 230 to 331 | 13 to 18 |

Earliest points that change the resume: after M1 (about week 3) V1's numbers can be restated with a validated scorer; after M2 (weeks 3 to 5) discovery evidence exists; after M8 the V2 comparisons exist.

### Budget

| | Low budget | Realistic |
|---|---|---|
| Model API | $25 to $45: cassette replay for development, one final run, agent and reader arms on subsets | $50 to $90: three full repeats if variance demands, reader arms on all document items, C3 |
| Cloud | $0 to $5: local Postgres, one snapshot download | $20 to $40: box up for 5 to 10 days of sessions and one latency run, storage, address |
| Participants | $0 | $0 to $160 in optional gift cards |
| Total | about $25 to $50 | about $70 to $290 |

---

## 8. Disposition of every material V1 issue

| Issue | Disposition | Where |
|---|---|---|
| I-01 instrument | Address | M1 |
| I-02 multi-turn state | Address | M3, M5 |
| I-03 flat plan | Address | M4, M6 |
| I-04 no sufficiency gate; FinanceBench | Address if G2 or time allows; otherwise accept and state | M10, M11 |
| I-05 no practitioner questions; spent splits | Address | M2, M8 |
| I-06 customer evidence | Reword now; new evidence | M0, M2, M9 |
| I-07 inaccurate claims | Address now | M0 |
| I-08 ownership | Address | Hand-written M1, M4, M5; M14 |
| I-09 verifier | Address | M6 |
| I-10 baselines | Address | M8 arms |
| I-11 corpus gaps | Measure (E8); fix deferred unless M11 is built | M1 |
| I-12 latency | Numeric path addressed by rendering; narrative accepted | M6, M9 |
| I-13 throughput | Optional diagnosis; otherwise accept and keep claims to "cached" | M12 |
| I-14 client plan in prompt | Address | M5 |
| I-15 router | Drop from the roadmap; keep the code and the negative result | none |
| I-16 CI | Address | M1 |
| I-17 freshness, single box | Accept; state as a limit | none |
| I-18 decision rule | Address | Pre-registration |

---

## 9. Risks and stopping conditions

| Risk | Signal | Response |
|---|---|---|
| The planner cannot emit valid programs | Validity under 90% on dev after two prompt rounds | Keep the flat plan for parsing and compile it into a program in code; typed results and state still apply |
| The IR does not beat simple baselines | R0 or AGENT within the interval | Report it; ship the simpler arm; the write-up becomes a comparison study |
| Recruitment fails | Under 3 practitioners in 4 weeks | Fallback protocol; relabel evidence |
| Overfitting small human-written sets | Dev far above test | Test is run once; report both |
| Time overrun | Any milestone 40% over its upper estimate | Apply its cut rule; do not borrow from M1 or M8 |
| Budget overrun | Estimate before each paid run exceeds the remaining line | Drop arms from the bottom of the priority list |
| AI-written core again | A hand-written module you cannot explain | It does not merge until you can |

Overall stopping condition: if after M1 the validated instrument shows V1 already meets the practitioner floors on PW-1 and R0 fixes conversations, stop at the fallback tier and spend the remaining time on the acceptance sessions and on the other project.
