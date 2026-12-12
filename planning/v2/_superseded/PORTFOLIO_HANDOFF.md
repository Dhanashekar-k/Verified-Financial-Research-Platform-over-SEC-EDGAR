# Portfolio Handoff: Project 1, Verified Financial Research Platform over SEC EDGAR

Planning artifact 5 of 5, for the consolidation session. Self-contained: readable without either repository. Written 2026-12-11 from an independent planning session that saw only this project's repository, its number bank and three resumes. **All allocations are provisional.**

Labels: [Certain] read or recomputed from files; [Likely] strong inference; [Unclear] missing or conflicting evidence; [Guessing] gap-filling. Kinds: *observation*, *claim*, *hypothesis*, *proposal*, *target*. Targets are never achievements.

## Project identity and current scope

- **What it is.** Question answering over SEC filings for S&P 500 companies. An LLM fills a typed query plan; code compiles it to parameterized SQL over XBRL facts and does the arithmetic; text questions use hybrid retrieval (Postgres full-text plus pgvector) and an LLM writer; every figure carries fact ids or a quoted passage; unsupported questions are refused in a fixed shape.
- **State.** Repo `edgar-verified-qa`, commit `a4db6c9`, tags to `v0.4.0`. Built 2026-11-16 to 2026-12-08, 385 commits, 377 of them carrying an AI co-author line. Deployed on one AWS box behind a CDN; teardown was planned after a demo video.
- **Data.** 83.5M raw XBRL rows and 23.4M curated facts in an S3 and Iceberg lake; 1.92M facts and 1.08M text passages served (2.86M parsed; 10-Q text is not embedded).
- **Shape.** A fixed workflow of two model calls (plan, write) with code between them. Not an agent.
- **Scope of this plan.** Investigation and architecture planning only. No V1 code, gold or cloud resource was changed.

## Source coverage and evidence limitations

- **Read.** Three resumes in full; README, CLAUDE.md, 18 review reports, milestone reports, the ADR index and seven ADRs in full; the engine, planner, compiler, retrieval, API and evaluation code; CI and deploy workflows; all ten test-split result files re-tabulated per question; load, router, ingestion, judge and tester files.
- **Not read.** The other project's repository; the live cloud account; most of the 263 KB decision log; cassettes.
- **Limits.** (1) Wrong answers were re-read against gold rows, not against filings, by one reader. (2) "Correct" rows were not sampled, so the scorer's false-positive rate is unknown. (3) Nothing was re-run; performance causes are hypotheses. (4) Who typed the tester questions cannot be established from the repo. (5) Role requirements come from postings read on 2026-12-11, several through aggregator copies.
- **Sources (accessed 2026-12-11).**
  - C3 AI, Forward Deployed Engineer, New Grad 2027: https://c3.ai/job-description?gh_jid=8804558002
  - Palantir, Forward Deployed Software Engineer, New Grad - Commercial: https://jobs.lever.co/palantir/e500bcf3-19d8-4d3c-b340-4d76e4a55b40 (graduation wording from https://www.tealhq.com/job/forward-deployed-software-engineer-new-grad-commercial_7ea1ad2ba7dfc388ccd3a3cc95efc6bccf2f1)
  - Luminai, Forward Deployed Engineer - New Grad (aggregator): https://jobright.ai/jobs/info/6ad125b118608b6f36f81ed0
  - Applied Intuition, Forward Deployed Engineer - New Grad (December 2026) (aggregator): https://rolesprint.io/jobs/YXNoYnk6YXBwbGllZDozMTE0MDk1OC1kNzY4LTQ1MmMtODQ5OC0wYjFjN2Y0MDM5NDM
  - Anthropic, Forward Deployed Engineer: https://www.anthropic.com/careers/jobs/4985877008 (experience wording from https://www.indexventures.com/startup-jobs/anthropic/forward-deployed-engineer-6/)
  - OpenAI, Forward Deployed Engineer: https://openai.com/careers/forward-deployed-engineer-(fde)-sf-san-francisco/ and https://openai.com/careers/forward-deployed-engineer-(fde)-ai-infra-sf-san-francisco/
  - NVIDIA, Applied AI Engineer - New College Grad 2027: https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite/job/Applied-AI-Engineer--Hardware-Infrastructure---New-College-Grad-2027_JR2030766
  - iManage, Applied AI Engineer New Grad (aggregator): https://simplify.jobs/p/9f70bf51-8203-4e85-85f8-f1b6a62f09a1/Applied-AI-Engineer-New-Grad
  - Uber, Graduate 2026 Software Engineer I (aggregator): https://www.themuse.com/jobs/uber/graduate-2026-software-engineer-i-us
  - Google, Software Engineer, University Graduate, 2026 (aggregator): https://jobs.anitab.org/companies/google-24698/jobs/48714330-software-engineer-university-graduate-2026
  - Atlassian, Software Engineer, 2026 Graduate U.S.: https://campus-americas.icims.com/jobs/20901/software-engineer,-2026-graduate-u.s./job
  - Islam et al., FinanceBench, arXiv:2311.11944 (2023): https://arxiv.org/abs/2311.11944
  - Chen et al., ConvFinQA, EMNLP 2022, arXiv:2210.03849: https://arxiv.org/abs/2210.03849
  - Miller, Adding Error Bars to Evals, arXiv:2411.00640 (2024): https://arxiv.org/abs/2411.00640
  - Wen et al., Know Your Limits: A Survey of Abstention in Large Language Models, TACL 2025, arXiv:2407.18418: https://arxiv.org/abs/2407.18418
  - Anthropic, Building effective agents (December 2024): https://www.anthropic.com/engineering/building-effective-agents
  - pgvector 0.8.0 release note (2024-11-11): https://www.postgresql.org/about/news/pgvector-080-released-2952/

## Existing portfolio evidence

| Source | Asserted | Strength |
|---|---|---|
| **Work: OSU graduate research (Aug 2025 to Aug 2026)** | Neo4j knowledge graph of ISO 15118; multi-agent Graph RAG with reranking; NuSMV verification (6 attack scenarios confirmed, 1 new vulnerability); QLoRA on a 7B model; AWQ and GPTQ quantization (about 60% smaller, under 0.5% judged loss); self-hosted multi-model routing | Resume only. Strong if thesis artifacts exist [Unclear]. No users |
| **Work: Zeru internship (Jun to Aug 2025)** | Label-free wallet-credibility scoring; four-airdrop backtest ($7.3M flagged, up to 87% lower exposure, 20 to 112% higher retention); agent backend with persistent memory; **method adopted by the company** | Resume only. The portfolio's only adoption evidence; internal stakeholder |
| **Own project: SEC EDGAR (this one)** | Audited. Strong: numeric path 160 of 168 against 12 for naive RAG; lookups and changes 135 of 140 with 1 wrong; SQL ablation 84.8% to 13.2%; lakehouse and release engineering; pre-registered evaluation with honest negatives. Weak: see the issue table | Repository-verified |
| **Other project: AML (inferred from resumes only)** | Kafka and Flink with exactly-once and fault injection; Spark, Glue, Iceberg at 180M rows; XGBoost with Optuna and SHAP (7 times the detections at the same alert volume, 97% fewer false alarms on 35.9M held-out transactions); SageMaker; EKS with Terraform and Helm; LLM agent with an evidence validator (unsupported claims 29.5% to none shown); three LLMs benchmarked on cost and prompt-injection resistance; drift monitoring; React and FastAPI review app; config-driven onboarding of three simulated banks | Not inspected. Customers are simulated |

Resume discrepancies found in this project's bullets (to correct regardless of V2): the long-context comparison (false on FinanceBench: 74 against 68 correct, 10 against 25 wrong); "retrieval over 2.9M passages" (1.08M served); "gated every change in CI" (type check non-gating, CI red for a stretch, branch rule bypassed); "9 users, all 118 of their questions" (106 questions under non-owner keys, 28 minutes of total activity, scripted cadence; possibly 8 keys).

## Ranked V1 issues

| ID | Severity | Evidence | Proposed disposition |
|---|---|---|---|
| I-01 | Critical | Scorer, gold and judge artifacts account for 42 of 72 wrong verdicts on the 447-question analyst test set (one-reader re-read); "cross-company" 48 of 73 as scored, 71 of 73 on that reading; false positives found but unmeasured | Fix first (cluster C2) |
| I-02 | Critical | Conversations: 9 of 21 fully correct; 12 fail because the engine carries the previous plan, never the previous result | Cluster C1 |
| I-03 | High | Flat plan: one operation, no ordering direction, no "lowest of", no select-then-lookup, no formula over three metrics; the writer LLM picks winners and orders | Cluster C1 |
| I-04 | High | FinanceBench: evidence in context 32 of 40 correct; evidence absent 12 of 29 correct with 14 wrong and 3 abstentions; long context 74 correct against the engine's 60 on the 86 questions it could run | Cluster C3 (conditional) |
| I-05 | High | No question written by a person; generated set shares the engine's metric catalog; four of five sets are second looks; FinanceBench spent | Fresh practitioner-grounded sets |
| I-06 | High | "Beta": 106 questions, nine keys, 28 minutes, median 13.5 s between questions, 0 ratings | New engagement; reword now |
| I-07 | High | Four inaccurate or misleading resume claims | Correct now |
| I-08 | High | Core modules written by a coding agent against its own tests; owner review recorded as pending | Hand-written V2 core |
| I-09 | Medium | Verifier catches 229 of 229 planted errors, then rebuilds the answer and drops the conclusion; 9 correct cross-company answers became wrong with every claim "verified" | Non-destructive overlay |
| I-10 | Medium | Baselines: naive RAG has no company filter and abstains on 386 of 447; the "given the filing" baseline reads parsed chunks that often lack the statements | Fair baselines |
| I-11 | Medium | Corpus gaps: statements missing from parsed items for some filers; 1.76M 10-Q chunks not embedded | Measure; fix deferred |
| I-12 | Medium | Uncached latency: narrative about 20 s median, numeric about 3 s (small samples) | Template rendering on the numeric path |
| I-13 | Medium | Throughput: about 40 requests a second on the numeric path with a contaminated run; under 2 on retrieval; cause undiagnosed | Optional diagnosis |
| I-14 | Medium | Client-supplied previous plan is placed in the planner prompt | Server-side state |
| I-15 | Low | Router "decided" 528 of 790 routes but could skip the planner call on at most 73 | Drop |
| I-16 | Low | CI does not gate on types; no evaluation regression gate | Baseline fix |
| I-17 | Low | Ingestion freshness unmeasured; one box | Accept, state |
| I-18 | Low | Pre-registered rule compared wrong counts with a baseline that abstains 80 to 86% of the time | New rule |

## Primary competency clusters

| ID | Problem | Depth | Evidence to produce | Relevance (FDE / AI / SDE) | Incremental value |
|---|---|---|---|---|---|
| **C2** Measurement validity | The instrument's error rates are unknown and no question came from a person | Two-annotator labelling of 366 answers; record-based scoring shared by all arms; judge calibration on 150 items; clustered paired statistics; a passable pre-registered rule; fresh practitioner sets | Scorer sensitivity and specificity with intervals; restated V1 table; kappa with interval | High / Very high / Medium | High: nothing else in the portfolio shows an evaluation whose own error is measured |
| **C1** Typed analytical IR and session state | Orders, winners and follow-up references are produced in prose by the LLM, so they cannot be carried, verified or scored | A small typed language (tables, rankings, selections, dependent lookups, formulas, references), a checker with unit algebra, a deterministic executor reusing V1's metric logic, server-side bindings, a rule-table reference resolver with an explicit ambiguity policy, template rendering, property and differential tests | Conversation success on human-written conversations against V1, a 20-line "result echo" fix and a tool-agent arm; numeric latency and cost | Medium-high / Very high / Very high | Very high: unique in the portfolio |
| **C3** Evidence sufficiency and selective answering (conditional) | With evidence missing the engine answers anyway and is wrong about half the time | Selective-prediction framing; counterfactual sufficiency pairs; threshold, feature-model and LLM-judge selectors; optional escalation to a scoped long-context read; risk-coverage reporting | Risk-coverage curve; abstention recall on insufficient evidence; cost-accuracy table | High / High / Low | Medium-high: adjacent to the AML validator, so framing matters |

Compact comparison table:

| Competency cluster | Current evidence | Proposed depth | Incremental evidence | Primary / support / defer | Estimated effort (h) | Overlap risk |
|---|---|---|---|---|---:|---|
| C2 Measurement validity | Harness, pre-registration, kappa 0.685 on 46 items; scorer error unmeasured | Validated instrument, human labels, fresh practitioner sets | Sensitivity, specificity, restated results | **Primary** | 22 to 32 (plus sets within M2, M3) | Low |
| C1 Typed IR and session state | Flat plan, plan-only follow-ups, 9 of 21 conversations | Language, checker, executor, state, resolver, renderer | Paired conversation result against three baselines | **Primary** | 88 to 125 | Low |
| C3 Sufficiency and selective answering | None; verifier off | Gate with risk-coverage evaluation; optional reader escalation | Curve and operating point | **Primary if discovery supports it, else defer** | 28 to 40 (plus 16 to 24 for escalation) | Medium (AML validator, research verification theme) |
| Practitioner engagement | Scripted 28-minute run | Discovery, requirements, acceptance | Notes, requirements, acceptance counts | **Primary** (for the portfolio) | 24 to 34 | Medium: only one deep engagement is realistic across both projects |
| Security baseline | API auth, limits, spend cap | Server-side state, read-only role, injected-passage tests | Tests | Support | within C1 | Medium (AML has an injection benchmark) |
| Serving performance | Cached path 200 rps; uncached weak | One diagnosis | Stage timings before and after | Defer (optional 8 to 12) | 8 to 12 | High (AML carries systems) |
| Retrieval quality | Hybrid retrieval, recall at 20 of 0.305 on FinanceBench | None | None | Defer | 0 | High (research work carries retrieval) |
| Agents and tools | None here | Baseline arm only | Comparison numbers | Support | 8 to 12 | High (three agent stories exist) |
| Learned routing | Trained, not deployed | None | None | Drop | 0 | Low |

## Supporting competencies and baseline fixes

Mandatory, none a flagship: correct the four resume claims now; one structured answer record for every system and record-based scoring; server-side conversation state replacing the client-supplied plan; a read-only database role with a statement timeout; CI that fails on type errors and on a replay-mode evaluation smoke set; unit, percent-change and alias fixes; a local facts snapshot so evaluation does not need the cloud box; corpus-relative gold for "latest year"; optionally re-run the contaminated load test or retire the statement.

Covered elsewhere and not repeated here: streaming, Kubernetes and model operations (AML); fine-tuning, quantization, self-hosting, GraphRAG and multi-agent work (research); persistent agent memory (Zeru). To learn outside both projects: interview fundamentals, Kubernetes operations, a small MCP exercise, frontend fluency.

## Alternative directions and rejected options

| Direction | Verdict | Reason |
|---|---|---|
| A0 No major rebuild: repair the instrument, pass previous results to the planner, fix units and aliases, run the engagement | **Phase 1 and the fallback** (72 to 104 h) | Highest evidence of need, lowest risk, modest depth |
| A1 Typed IR and session state, deterministic | **Primary flagship** | One abstraction explains three failure families; deepest; unique |
| A2 Tool-using agent | Comparison arm only | Task shape is predictable; traceability matters; agents are already asserted three times |
| A3 Document-centric rebuild (better retrieval or long context as the main path) | Rejected except as an escalation inside C3 | Overlaps the research work; about 35 to 40 times the per-question model cost |
| A4 Serving and performance track | Deferred | Low FDE value; AML carries systems |
| A5 Selective answering as the only flagship | Folded into C3 | Strong need, but alone it leaves conversations and scoring unfixed |
| A better per-claim verifier; a cross-company planning rebuild; the learned router | Rejected | The verifier checks an error class that does not occur; cross-company is a scoring artifact; the router cannot skip the planner where it matters |

Evidence that would reverse the choice: the 20-line result-echo fix meets the conversation target; the agent arm matches the IR within the interval; discovery shows practitioners mostly ask document questions; the scorer's false-positive rate is also high; fewer than three practitioners can be recruited.

## Recommended V2 architecture and boundaries

- **Retained.** Lake, batch jobs, ingestion, serving store; API shell (auth, limits, cache, spend guard); metric catalog, tag resolution, restatement and fiscal-calendar logic; retrieval pipeline; writer for text answers; evaluation harness, cassettes, statistics; infrastructure code and rollback.
- **Changed.** Planner output (flat plan to typed program); compiler entry (executor over the same leaf logic); follow-ups (client-held plan to server-held bindings); verifier (rebuild to annotate-only overlay); scorers (prose patterns to structured records); refusal (free text to typed reason codes).
- **New.** Checker; reference resolver with an ambiguity table; `AnswerRecord` (status, typed items with provenance, assumptions, abstention or clarification); template renderer for numeric answers (no model call); session tables; sufficiency gate; optional scoped reader; fresh sets and label files.
- **Boundaries.** No agent loop, no new store, no fine-tuning, no retrieval rebuild, no multi-tenant uploads, no autoscaling. V1 stays reproducible at its tag; V2 runs behind a flag and in shadow first; `/v1/ask` is unchanged and `/v2/ask` takes a `conversation_id`.
- **Trust.** Questions are untrusted text; conversation ids are opaque and tenant-checked; planner output is untrusted until checked and is never SQL; filing text is data and the writer has no tools; the engine reads the database through a read-only role.

## Proposed experiments and success metrics

| Metric | Baseline (V1) | Target (not achieved) | Workload | Cost | Caveats |
|---|---|---|---|---|---|
| Scorer sensitivity and specificity against two-annotator labels | Not measured; audit estimate 42 of 72 wrong verdicts are artifacts | Lower 95% bound at or above 0.93 for both | 366 V1 answers | $0 | Two annotators; V1 answer style |
| Judge agreement | kappa 0.685, n 46, one annotator | 0.75 with lower bound 0.65 | 150 double-labelled items | under $3 | Prevalence-sensitive |
| Conversation success | 9 of 21 on generated conversations; to be measured on the new set | +20 points over V1, not worse than the result-echo fix; stretch 80% | 60 to 100 human-written conversations | $3 to $6 | Small; authors' phrasing |
| Wrong-turn rate in conversations | 15 engine-caused of 60 turns (audit reading) | at or under 8% | same | with above | same |
| Answered precision at coverage | 86.0% at 88.4% coverage on generated single-turn; to be measured on the new set | Floor from discovery (planning value 95% on numeric items at 80% coverage) | 120 to 150 practitioner-written questions | $4 to $8 | Self-selected authors |
| Numeric latency and model cost | Median 3.0 to 4.7 s across three small samples; about $0.003 per ask | Median at or under 2.0 s; cost down 40% | 100 interleaved live questions | $2 to $4 plus box time | Provider latency drift |
| Risk at coverage on document questions (C3) | 26.9% wrong among answered at 88.6% coverage (FinanceBench, spent) | at or under 12% at 70% coverage or more | Fresh document questions, 80 or more | $10 to $20 | Sufficiency is not correctness |
| Abstain or escalate when evidence is missing (C3) | 3 of 29 | 70% with at most 10% false abstention | Counterfactual pairs, then fresh | with above | Constructed contexts |
| Regression limits | Numeric 160 of 168; lookups and changes 135 of 140 | at least 155 of 168; at least 94% | Existing sets | under $2 | Second looks |
| Practitioner acceptance | None | At least 70% of participants' own tasks unaided; zero unflagged wrong figures; two thirds would reuse | 5 to 8 observed sessions | box time | Counts only |

Analysis: three-state outcomes; paired question-level differences; bootstrap clustered by company or conversation; exact McNemar; Holm across families; three repeats on a subsample for run-to-run variance; everything frozen in a hash-pinned pre-registration before engine work; each test split run once.

## Customer-facing validation plan

- **Existing evidence.** Zeru's adoption (work, internal stakeholder). This project's tester day (scripted, 28 minutes, friends or the owner). AML's three simulated banks. None is a practitioner engagement.
- **Plan.** Recruit 5 to 8 people who read filings for work or study, practitioners first (warm introductions through a family contact who is a practising analyst, a business school's finance students with internships, alumni, CFA candidates). Discovery interviews with no demo, about the last real task. A requirements table with acceptance tests and declined items. Participant-written questions feed the held-out sets. Build to the requirements. Observed task-based acceptance on tasks participants defined beforehand. One fix round, re-tested on new tasks.
- **Safeguards.** Public filings only; consent script; participant codes, not names; no client or employer information; participants from audit firms act in a personal capacity; human-subjects review confirmed if anything may be published.
- **Fallback.** Independents instead of practitioners, or a simulated engagement with independent engineering testers; each is named as what it is and carries less weight.
- **Not claimable.** Customers, adoption, production use, or that analysts in general want this.

## Milestones, dependencies, effort and budget

Assumptions: owner's focused hours; 15 to 20 hours a week; core modules hand-written; model costs scaled from V1's recorded spend.

| Milestone | Dependency | Effort (h) | Cost | Acceptance evidence | Essential / optional |
|---|---|---:|---|---|---|
| M0 Corrections, pre-registration, local data | Consolidation review | 6 to 10 | $0 to $3 | Corrected claims; pinned pre-registration; V1 numeric set replays locally | Essential |
| M1 Instrument validation | M0 | 22 to 32 | $0 to $5 | Scorer and judge thresholds met; restated V1 table; CI gates | Essential |
| M2 Discovery | M0 (parallel) | 12 to 18 | $0 to $160 | 5 or more interviews; requirements; 80 or more participant-written questions | Essential for FDE evidence |
| M3 Result-echo baseline and conversation set | M1 | 10 to 14 | under $3 | Frozen set; baseline table | Essential |
| M4 IR core: language, checker, executor | M1 | 40 to 55 | $0 to $5 | Property and differential tests | Essential |
| M5 Session state, resolver, API v2 | M4, gate after M3 | 22 to 32 | $0 | Resolver tests; tenant isolation; shadow report | Essential unless the gate says the simple fix suffices |
| M6 Renderer and verification overlay | M4 | 12 to 18 | $0 | No-free-numerals test; planted-error regression | Essential |
| M7 Planner for programs | M4 to M6 | 14 to 20 | $8 to $15 | Program validity; dev tables | Essential |
| M13 Agent baseline arm | M4 | 8 to 12 | $3 to $6 | Runs within budget | Optional (needed for the "why not an agent" claim) |
| M8 Final evaluation, once | M1 to M7 | 10 to 14 | $12 to $25 | Pre-registered tables with intervals | Essential |
| M9 Acceptance sessions | M8, M2 | 12 to 16 | $13 to $31 | Acceptance counts; latency comparison | Essential for FDE evidence |
| M10 Sufficiency gate | M1; order set after M2 | 28 to 40 | $10 to $20 | Risk-coverage results | Optional (conditional primary) |
| M11 Scoped reader escalation | M10 | 16 to 24 | $10 to $25 | Cost-accuracy table | Optional |
| M12 Retrieval-path diagnosis | Box running | 8 to 12 | $5 to $10 | Stage timings | Optional |
| M14 Write-up and interview drill | M8 | 10 to 14 | $0 | Owner explains the core unaided | Essential |

Totals: fallback tier 72 to 104 h; minimum coherent V2 146 to 209 h; portfolio-ready 178 to 255 h; with C3 206 to 295 h. Budget: low about $25 to $50; realistic about $70 to $290 including optional participant incentives.

## Overlap risks and suggested allocation

| Competency | Suggested for this project | Rationale | Flexibility |
|---|---|---|---|
| Typed IR, deterministic execution, session state | Primary | Demonstrated need; nothing similar elsewhere | Firm |
| Measurement validity | Primary | Prerequisite for any claim here | Firm here; the method could also be applied to AML's validator as support |
| Practitioner engagement | Primary | Financial analysts are reachable for this owner; compliance analysts are harder | **Movable**: if AML can reach real analysts, host it there and run the fallback here. Only one deep engagement is realistic |
| Selective answering and sufficiency | Primary, conditional | Addresses the one benchmark V1 loses | **Movable**: defer if AML V2 deepens its validator into abstention |
| Security (injection, least privilege) | Support | AML already benchmarks injection | AML primary |
| Agents, tools, MCP | Support (one baseline arm) | Three agent stories exist | AML or neither |
| Streaming, Kubernetes, drift, model operations | Defer | AML | AML primary |
| Retrieval quality, GraphRAG | Defer | Research work | Neither |
| Serving performance | Defer | Low FDE value | Either, optional |
| LLM cost and latency engineering (prompt caching, streaming responses) | Unallocated | Not evidenced anywhere | Candidate for either project's stretch |

## Remaining portfolio gaps and unknowns

- **Gaps even after this plan.** Production use by an organization other than Zeru; a team setting; frontend depth; long-running operations.
- **Unknowns that affect consolidation.** Who typed the tester questions. Whether the lake and box still exist and how many credits remain. Whether the research artifacts can be shown. What AML's repository really contains and whether its numbers have the same instrument problem. Whether its core was also agent-written. Whether new-grad FDE screens value "independent participant" evidence. The education end date on the resumes (August 2026 as printed, against a December 2026 conferral if that is correct).
- **Risk shared by both projects.** Skills listed on resumes exceed what the owner has demonstrably written by hand.

## Conditional resume outcomes

All conditional; placeholders in braces; none usable until its experiment has run.

| Role | Bullet | Requires | Caveat |
|---|---|---|---|
| FDE | "Interviewed {N_p} people who read SEC filings for work before changing the system, turned {K} recurring tasks into requirements and acceptance tests, and delivered a release that passed {S} of {T} of their own tasks in observed sessions" | M2, M9 | Name the participant class; small n |
| FDE | "Declined {D} requested features with written reasons and reordered the roadmap after discovery showed {finding}" | M2 | Only if it happened |
| AI | "Replaced a flat LLM query plan with a typed analytical language and server-side session state, raising fully correct multi-turn conversations from {b}% to {v}% on {n} human-written conversations (paired, 95% CI {lo} to {hi})" | M3 to M8 | Against V1 and the simple fix |
| AI | "Showed by two-annotator labelling of {n} answers that {x}% of the old scorer's wrong verdicts were scoring errors, rebuilt it to {sens} sensitivity and {spec} specificity, and restated every result" | M1 | Restated V1 numbers are post hoc |
| AI | "Cut wrong answers on document questions from {r0}% to {r1}% at {c}% coverage with an evidence-sufficiency gate" | M10 | Sufficiency is not correctness |
| SDE | "Designed and hand-wrote a small typed query language (checker with unit algebra, deterministic executor, {k} property-based invariants, differential tests against an independent SQL oracle)" | M4 | No soundness claim beyond the tests |
| SDE | "Rendered numeric answers from typed results without a model call, cutting median latency from {t0} s to {t1} s on {n} interleaved live questions" | M6, M9 | Name box and model |

Immediate corrections (no V2 needed): drop the long-context clause; "1.1M passages (2.9M parsed)"; "tests and strict type checks, run before each release"; describe the tester day as a functional test with its real counts; add "generated" to the 447-question claim.

## Decisions for consolidation

| # | Decision | Trade-off | Alternatives | Depends on | May be changed? |
|---|---|---|---|---|---|
| D1 | Which project hosts the practitioner engagement | Depth of one engagement against two shallow ones | This project (recommended); AML; split | Who can be recruited | Yes |
| D2 | Whether C3 belongs here or yields to AML's validator | Addresses this project's one benchmark loss, but echoes AML's theme | Here as conditional primary; defer; frame AML's as grounding and this as selective prediction | AML V2 direction; discovery mix | Yes |
| D3 | How much total time each project gets | This plan's minimum is 146 to 209 h; the fallback is 72 to 104 h | Fallback here plus more on AML; minimum here; portfolio-ready here | Job-search calendar | Yes |
| D4 | Whether the agent baseline arm is run here | 8 to 12 h and a few dollars buy a defensible "why not an agent" | Skip; borrow an agent harness from AML | AML having a reusable tool loop | Yes |
| D5 | Hand-written core as a rule for both projects | Slower, but answers the ownership question in every interview | Apply to this project only | Owner's time | Should not change |
| D6 | Order of C1 and C3 | Unique depth first, or the benchmark loss first | Gate after discovery (recommended) | M2 | Yes |
| D7 | Resume corrections | None: they are factual | Do now | Owner's answer about the tester day | Should not change |
| D8 | One shared answer-record and statistics module across projects | Reuse against coupling | Share the method, not the code | AML's evaluation shape | Yes |

Outcome of this session's self-review (full text in `V2_MASTER_PLAN.md`, section 11): the third cluster was made conditional; a 20-line baseline and a gate were added so the typed-state work must beat the simple fix; the first milestone was changed to test this audit's own central claim with two annotators; the fallback tier is a legitimate end state.
