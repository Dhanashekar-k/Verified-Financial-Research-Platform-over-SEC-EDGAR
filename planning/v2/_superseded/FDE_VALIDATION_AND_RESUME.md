# FDE Validation and Resume Impact: Verified Financial Research Platform over SEC EDGAR

Planning artifact 4 of 5. Written 2026-12-11. No outreach has been made and none should be until the cross-project review. Work experience is not altered anywhere in this document. Every future bullet is conditional and carries placeholders in braces.

---

## 1. Where the customer-facing evidence stands

Software features do not show customer-facing ability. People do. The portfolio's evidence, by class:

| Evidence class | What it can support | What exists today |
|---|---|---|
| **Real customer or adopting organization** | "They changed what they do because of my work" | Zeru adopted the wallet-scoring method (work experience; an internal stakeholder during a three-month internship) |
| **Practitioners** (people who do the job the tool is for) | "The problem is real and the solution passed their test" | **None** |
| **Independent participants** (finance-literate, not friends, not practitioners) | "People with relevant knowledge could use it unaided" | **None** |
| **Friends** | "It ran for someone other than me" | Possibly the tester day (see below) |
| **Independent engineering testers** | "It is robust and usable" | None |
| **Simulated engagement** | "I can run the process" | AML: three simulated banks (the resume says "simulated") |

These classes are not interchangeable, and a resume line must name the class it rests on.

**The tester day, as the logs show it** (Audit 5.9): nine non-owner keys, 106 questions, 28 minutes of total activity, a median of 13.5 seconds between questions, the same list shape under every key, no ratings, no comments, no session notes. Whoever typed, this was a scripted functional test through the live URL. It found real defects (company short names, mixed fiscal calendars) and that is worth saying. It is not a beta, it is not user feedback, and the participants were not analysts. One project note also suggests `tester-20` was the owner's own phone test, which would make it eight keys and 96 questions.

**What I need from you before any wording is final:** who submitted the questions under keys 12 to 20, and where the question lists came from.

**The origin story.** The repo records no request from an analyst, and the 25 analyst-written questions planned in `docs/review/05_eval_design.md` were never collected. If a practising analyst in your family did ask for this, that is a good reason to build it and a good first discovery interview. It is not evidence of customer demand and should not appear on a resume as such.

---

## 2. What the new engagement must add

| Must be new | Why |
|---|---|
| Problem discovery **before** showing the system | The existing work started from a solution |
| Participants who are practitioners or at least independent | The existing participants were friends or the owner |
| Observed sessions with notes | The existing run was unobserved and lasted minutes |
| Requirements written from what was heard, with a decision record of what was not built | Nothing like it exists |
| Acceptance on the participant's own tasks, decided before they see V2 | The existing "13 of 14" is a replay of the questions the fixes were built from |
| Fresh questions after a fix | Same reason |

It cannot add: production use, revenue, an organization's adoption, or proof that analysts in general want this. Do not claim any of them.

---

## 3. Recruitment approach (for after the review)

**Target participants, in order of evidentiary value.**
1. Practitioners who read 10-K or 10-Q filings for work: equity research associates, FP&A and corporate development analysts, credit analysts, audit and assurance associates, investor relations staff.
2. Finance-literate independents: CFA candidates, finance master's or MBA students who have held a finance internship, members of a student-managed investment fund, teaching assistants for financial statement analysis.
3. Independent engineers, for robustness and usability only, counted separately.

**Channels.** Warm introductions first: ask the family contact for three to five colleagues or former classmates, and count her own interview as "related practitioner", not independent. Then finance and investment student organizations and the finance master's cohort at your university's business school, alumni in research or FP&A roles through LinkedIn, and the local CFA society's candidate community. Cold online communities last.

**Numbers.** Invite 20 to 25 to get 5 to 8 [Guessing at the response rate]. Minimum useful: 5 discovery interviews with at least 3 practitioners.

**Message (edit into your own voice).**
> I'm a CS master's student building a research tool for people who pull numbers and passages out of SEC filings. Before I change anything, I want to understand how people who do this for work actually do it. Could I ask you about the last time you needed something from a 10-K, for 30 minutes on a call? No sales, no demo unless you want one afterwards, public filings only. I'll share what I learn.

**Screening (three questions).** What is your role? When did you last look something up in a 10-K or 10-Q? What did you use to do it?

**Consent and privacy, said at the start and written down.** Participation is voluntary and can stop at any time. Only public filings are used; no client, employer or personal information should be entered or discussed. Questions typed into the tool are logged against a participant code, not a name. Notes are anonymized; quotes are used only with permission; data is deleted on request. Recording only if they agree. Participants from audit or advisory firms take part in a personal capacity; if they are unsure about their firm's outside-activity rules, they should check first. If any of this might be published or used for a thesis, confirm with the university's human-subjects office before the first interview [Unclear whether review is required; a portfolio usability study usually is not, a publication may be].

**Incentive.** Optional. A small gift card is common for 30-minute sessions; many students will take part without one. Never pay friends and call them independent.

---

## 4. Discovery interview guide (30 minutes, no demo)

| Minutes | Topic | Questions |
|---|---|---|
| 0 to 3 | Consent | Section 3 script |
| 3 to 8 | Context | What do you do? Which filings do you read, and how often? |
| 8 to 18 | The last real task | Tell me about the last time you needed a number or a passage from a filing. What were you trying to decide or produce? Walk me through each step. Where did the time go? What went wrong or nearly went wrong? |
| 18 to 23 | Trust | How do you check a number before it goes into a deliverable? What error would be unacceptable? What would make you distrust a tool permanently? |
| 23 to 26 | Tools | What do you use now: EDGAR search, a terminal, spreadsheets, a chat assistant? What do you like and dislike? |
| 26 to 30 | Their questions | Write or dictate five to ten questions you asked of filings in the last month, as you would type them, including any follow-ups. May I use them, anonymized, as test questions? |

Rules for the interviewer: ask about past behaviour, not hypothetical wishes; do not describe your system; do not suggest answers; write notes within ten minutes of the call.

**Session note template.**
```
Participant code / role / date / class (practitioner, independent, related)
Task described (their words)
Steps and tools
Time taken (their estimate)
Failure or near miss
How they verify
Unacceptable errors
Questions contributed (count; consent to use: yes or no)
My one takeaway
```

---

## 5. Requirements template

One row per need. A need with no observed source does not enter the table.

| Field | Content |
|---|---|
| ID | R-01 ... |
| Source | Participant codes that raised it |
| User task | In their words |
| Frequency | Daily, weekly, quarterly |
| Current method and time | What they do now and how long it takes |
| Pain | What goes wrong |
| Required output | Number, table, passage, comparison |
| Accuracy and verification need | Tolerance; what they must be able to check |
| Acceptance test | Given a real example, when asked, then the system must ... |
| Priority | Frequency times severity |
| Decision | In V2, deferred, or declined, with the reason |

The "declined, with the reason" rows are as valuable in an interview as the built ones.

---

## 6. From requirements to acceptance

1. **Translate.** Requirements become acceptance tests and, where they are questions, rows of PW-1 and PW-C with gold. The decision-rule floors in the pre-registration are filled from the "unacceptable error" answers.
2. **Decide.** Gate G2 in the roadmap: the mix of tasks decides whether typed conversations (C1) or evidence sufficiency (C3) is built first.
3. **Adapt.** Build to the requirements marked "in V2". Keep a change log that maps each change to a requirement ID.
4. **Demonstrate.** A 10-minute walkthrough to each participant who wants one, on their own earlier task.
5. **Accept.** Task-based sessions (section 7).
6. **Iterate once.** Triage, regression tests, one release, then re-test with **new** tasks. A replay of old tasks is reported as a replay.

---

## 7. Acceptance test protocol

**Before the session** each participant sends five tasks of their own, written before they have seen V2. Three standard tasks are added for comparability.

**Session (30 to 40 minutes, observed, think-aloud).** The facilitator does not help unless the participant is stuck for two minutes. For each task the participant opens the cited source and says whether the answer is right.

**Measured.**
| Measure | Definition |
|---|---|
| Task success | Participant-verified correct answer, unaided / tasks attempted |
| Wrong-answer incidents | Any wrong figure or passage presented without a flag; each one is written up with severity |
| Useful abstention | The system declined or asked, and the participant agrees that was right |
| Time to a verified answer | Start of typing to "I'd use this", against their stated current time for the same task |
| Trust | "Would you put this number in a deliverable?" yes, after checking, no; and why |
| Reuse | "Would you use this again, and for what?" |

**Acceptance criteria (planning values; frozen after discovery, before sessions).**
- At least 70% of participant-defined tasks succeed unaided.
- Zero unflagged wrong figures on the numeric path. One incident fails the criterion and is reported.
- At least two thirds of participants name a task they would use it for again.
- Median time to a verified answer is no worse than their current method.

With five to eight people these are counts, reported as "5 of 7", with no percentages and no significance language.

**Failure is a result.** If the criteria are not met, the write-up says so, lists what was learned, and the resume line describes the process and the finding, not a success.

---

## 8. Fallback if practitioners cannot be recruited

| Situation after four weeks | Protocol | What may be claimed |
|---|---|---|
| Fewer than 3 practitioners, 5 or more independents | Same protocol with independents | "independent finance-literate participants"; no claim about practitioner needs |
| Fewer than 5 of either | Simulated engagement: take published analyst-style tasks (ratio analysis, peer comparison, year-over-year explanations), write requirements and acceptance tests from them, and have independent engineers run the acceptance sessions for usability | "simulated engagement" and "independent engineering testers"; it shows the process only |

The reduced value is real: the fallback demonstrates that you can run discovery-to-acceptance, not that anyone needs the product. Say which one happened.

---

## 9. Hiring review by role

### FDE (dream role)
- **Defensible today.** Scoping an unlabeled fraud problem into a method the company adopted (Zeru, work). End-to-end ownership on AWS. Integrating messy public data with restatements and fiscal calendars. Working around an organization-level constraint (EMR denied, moved to Glue). A triage-to-release loop, described as a functional test.
- **Gaps.** No practitioner contact, no discovery, no requirements, no acceptance, no ratings.
- **A skeptic will ask.** Who were your users and how long did each one use it? What did you learn that changed the design? What did you decide not to build, and who disagreed? How did you know it was done?
- **What V2 evidence answers.** Discovery notes, the requirements table with declined rows, acceptance counts on participants' own tasks, and one documented change of direction (gate G2).

### AI Engineer
- **Defensible today.** A typed plan compiled to SQL with an ablation that shows its worth. A pre-registered evaluation, run once, with baselines that sometimes win and are reported winning. A verifier built, measured and switched off for a stated reason. A router trained and not deployed for a stated reason.
- **Gaps.** Unknown scorer error; generated questions only; a loss to long context on the one human-written benchmark; no abstention when evidence is missing; LLM-performed comparisons.
- **A skeptic will ask.** Your baseline abstains 86% of the time, so what does 74 against 9 show? How do you know your scorer is right? Why not just hand the model the filing? Why not an agent? Who wrote the compiler?
- **What V2 evidence answers.** Measured scorer sensitivity and specificity; practitioner-written sets; a like-for-like comparison with long context and with a tool loop; a risk-coverage curve; a core you wrote.

### SDE
- **Defensible today.** A lakehouse at the stated row counts; Terraform, tag deploys and an exercised rollback; a zero-error swap test under read load; a Spark against DuckDB differential; a load test on the cached path.
- **Gaps.** Authorship of the core; the CI sentence; an undiagnosed throughput ceiling; one box.
- **A skeptic will ask.** Walk me through `compile_plan`. What exactly blocks a merge? Why does the numeric path stop at 40 requests a second? What is your type checker's soundness argument?
- **What V2 evidence answers.** A hand-written checker and executor with property tests; a CI that really gates; server-side state with tenant checks; optionally the retrieval diagnosis.

---

## 10. The current bullets: corrections to make now

These do not wait for V2. Each replacement uses only values already measured.

| Resume | Current wording (abridged) | Problem | Replacement |
|---|---|---|---|
| AI | "... the engine beat a long-context LLM given the source filing on paired questions, and removing the structured path cut accuracy from 85% to 13%" | On FinanceBench the long-context baseline wins (74 against 68 correct, 10 against 25 wrong) | "Developed an evaluation harness with baselines, ablations, paired bootstrap intervals and an LLM judge checked against human labels; removing the structured path cut accuracy from 85% to 13%" |
| AI | "hybrid retrieval over 2.9M filing passages" | 1.08M passages are served; 2.86M were parsed | "hybrid retrieval over 1.1M filing passages (2.9M parsed)" |
| SDE | "gated every AI-assisted change in CI with automated tests and strict type checks" | The CI type-check step cannot fail the build; CI was red for a stretch and the branch rule was bypassed | "covered by 4,800+ automated tests and strict type checks on the engine, run before each release" |
| FDE | "Ran a 1-day beta with 9 users on the live app, triaged all 118 of their questions ..." | 106 questions under non-owner keys; 28 minutes of activity; scripted | If friends ran the lists: "Had {8 or 9} friends run 106 prepared questions against the live app, triaged the 36 refusals by cause, and shipped a same-day release after which 13 of the 14 wrong refusals answered on replay". If you ran them: "Ran a 106-question functional test through the live app ..." with the same ending |
| FDE | "Built a research assistant for financial analysts, who need ..." | Target user, not a tested one | Keep, but do not let the bullet below it imply analysts used it |
| All | "74% correct on 447 held-out analyst questions against 9% for a standard RAG baseline" | True; the questions are generated and the baseline has no company filter | Add "generated": "447 held-out generated analyst questions". Be ready to give 86% answered precision and the long-context result when asked |
| All | Education "Aug 2024 - Aug 2026" | New-grad postings screen on graduation date | If the degree is conferred in December 2026, state "Expected Dec 2026" |

Also be ready for the skills lines. This repository deliberately does **not** use LangChain or LlamaIndex (`CLAUDE.md`), Redis (ADR-070 replaced it with Postgres) or RAGAS. Those skills have to be backed by the other experiences, and you should know which.

---

## 11. Conditional future bullets

Placeholders only. A bullet is usable only when its experiment has run, its caveat is true, and its ownership evidence exists.

| ID | Role | Bullet | Required experiment | Baseline | Caveat that must stay attached | Ownership evidence |
|---|---|---|---|---|---|---|
| F1 | FDE | "Interviewed {N_p} people who read SEC filings for work ({roles}) before changing the system, turned {K} recurring tasks into written requirements and acceptance tests, and delivered a release that passed {S} of {T} of their own tasks in observed sessions" | M2, M9 | Their current method on the same tasks | Small, self-selected group; public data; say "independent participants" if they were not practitioners | Anonymized notes, requirements table, acceptance sheets |
| F2 | FDE | "Declined {D} requested features with written reasons and reordered the roadmap after discovery showed {finding}" | M2, gate G2 | none | Only if it happened | Requirements table, decision record |
| A1 | AI | "Replaced a flat LLM query plan with a typed analytical language and server-side session state, raising fully correct multi-turn conversations from {b}% to {v}% on {n} human-written conversations (paired, 95% CI {lo} to {hi})" | M3 to M8, metric P3 | V1 and the result-echo fix on the same set | Small set; name who wrote it | Hand-written checker, executor, resolver; commit history without generated bodies |
| A2 | AI | "Showed by two-annotator labelling of {n} answers that {x}% of the old scorer's wrong verdicts were scoring errors, rebuilt it to {sens} sensitivity and {spec} specificity, and restated every result" | M1, metric P1 | Old scorer on the same rows | The restated V1 numbers are post hoc | Label files, adjudication log |
| A3 | AI | "Compared the typed engine with a tool-calling agent and a long-context reader on the same questions: {result}" | M8, M13 | Both baselines | Report it whichever way it comes out | Arms in the results directory |
| A4 | AI | "Cut wrong answers on document questions from {r0}% to {r1}% at {c}% coverage with an evidence-sufficiency gate, and published the risk-coverage curve" | M10, metrics P8, P9 | Always-answer and score-threshold selectors | Sufficiency is not correctness; small n | Gate code, curves |
| S1 | SDE | "Designed and hand-wrote a small typed query language (checker with unit algebra, deterministic executor, {k} property-based invariants, differential tests against an independent SQL oracle)" | M4 | none | Do not claim soundness beyond the tested invariants | The module, its tests, a design note in your words |
| S2 | SDE | "Rendered numeric answers from typed results without a model call, cutting median latency from {t0} s to {t1} s on {n} interleaved live questions" | M6, M9, metric P7 | V1 interleaved on the same questions | Box class and model named | Timing file |
| S3 | SDE | "Moved conversation state server-side behind tenant-checked ids and a read-only database role, and gated merges on type checks and a replay-mode evaluation smoke test" | M1, M5 | none | True only once CI really blocks | Workflow file, migration |

Things no bullet may claim: customers, production guarantees, "analysts use", universal grounding or safety, accuracy numbers from spent test sets presented as fresh, or any gain not measured against a named baseline.

---

## 12. Skills listed and skills verified

| Listed on a resume | Verified by this audit | Verified mastery |
|---|---|---|
| Python, SQL, FastAPI, PostgreSQL, pgvector, Terraform, Docker, AWS (S3, Glue, Iceberg, Lambda, Step Functions, EC2, CloudFront), GitHub Actions, RAG, hybrid search, reranking, LLM evaluation, structured outputs, MLflow (router training only) | Present and working in the repo | **Not yet shown.** The code is real, but most of it was written by a coding agent and the owner's review of the core is recorded as pending. Mastery is what milestone M14 and the no-AI exercises are for |
| LangChain, LangGraph, RAGAS, Redis, Kubernetes, Helm, vLLM, QLoRA, Neo4j, Kafka, Flink | Not used in this repo (LangChain and Redis deliberately; a Redis service remains in the compose file but nothing imports it) | Must come from the other experiences; not assessed here |

The coherent story across roles, once V2 exists: *I built a system that computes financial answers instead of generating them, found that my own evaluation was wrong before I trusted it, went to the people who do the job, and can show what changed because of them.* That is one narrative for FDE, AI Engineer and SDE, with a different half emphasized for each.
