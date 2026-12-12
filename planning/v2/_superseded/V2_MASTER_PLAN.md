# V2 Master Plan: Verified Financial Research Platform over SEC EDGAR

Planning artifact 2 of 5. Written 2026-12-11. Planning only: nothing here is built. Allocation decisions are **provisional** until the cross-project review. Evidence for every V1 statement is in `V1_EVIDENCE_AUDIT.md` (sections cited as "Audit 5.x").

**Labels.** [Certain], [Likely], [Unclear], [Guessing] as in the audit. Statements are *observations* (from V1 files), *hypotheses*, *proposals* (what V2 would do) or *targets* (numbers to aim for, never achievements).

---

## 1. The recommendation in one page

**Proposal.** V2 is not a rebuild. It keeps the deterministic numeric core and the two-call workflow and changes three things, in this order:

| Order | Cluster | One-line problem | Why it is first, second, third |
|---|---|---|---|
| 1 | **C2. Measurement validity** | The scorer produced 42 of 72 wrong verdicts on the analyst set by mistake, and no question was written by a person | No V2 number means anything until the instrument is trusted. It is also the cheapest work and gives corrected V1 numbers within weeks |
| 2 | **C1. Typed analytical IR and session state** | Orderings, winners and follow-up references are produced by the LLM in prose, so they cannot be carried, verified or scored | One missing abstraction explains the multi-turn failures, the verifier's harm and most scorer errors. It is unique in the portfolio |
| 3 (conditional) | **C3. Evidence sufficiency and selective answering** | With the evidence missing, the engine answered 26 of 29 FinanceBench questions and got 14 wrong | It attacks the one benchmark V1 loses on. It is conditional because discovery interviews should decide whether analysts need document questions more than iterative numeric analysis |

Around them sit nine baseline fixes (section 8) and one practitioner engagement (`FDE_VALIDATION_AND_RESUME.md`). **No agent, no new vector store, no graph database, no fine-tuning, no retrieval rebuild.**

**Fallback** if time is short or the simple fix wins (section 4.3): C2 plus the baseline fixes plus the practitioner engagement, with follow-ups handled by passing the previous results to the planner. That is a credible "V1.5" on its own.

I disagree with treating "cross-company planning" or "a better verifier" as V2 themes, although the brief lists both as candidates. Cross-company is 71 of 73 once the scorer errors are removed (Audit 5.1). A stronger per-claim verifier would keep checking an error class that does not occur (Audit 5.5). What I would do instead is above. The risk in the original framing is spending the flagship effort on a weakness that is a measurement artifact.

---

## 2. Portfolio context

### 2.1 What the three resumes already demonstrate

One portfolio, three framings. Strength is rated on what can be shown, not on wording. The OSU, Zeru and AML rows rest on the resumes only; their repositories were not inspected.

| Source | Capabilities asserted | Evidence strength | Gap |
|---|---|---|---|
| **OSU GRA** (work) | Neo4j knowledge graph; multi-agent Graph RAG with reranking; NuSMV formal verification (6 scenarios confirmed, 1 new vulnerability); QLoRA fine-tune of a 7B model; AWQ and GPTQ quantization (about 60% smaller, under 0.5% judged loss); self-hosted multi-model routing up to 235B parameters | Strong if the thesis artifacts are available [Unclear]; "LLM-as-judge" is the only stated evaluation | No users; evaluation rigor not shown |
| **Zeru** (work) | Label-free wallet scoring; feature engineering; backtest on four airdrops; agent reasoning backend with persistent case memory; method adopted by the company | The only adoption evidence in the portfolio; the stakeholder was internal | Three months; no deployment or acceptance detail |
| **AML** (project, resume only) | Kafka and Flink streaming with exactly-once and fault injection; Spark, Glue, Iceberg at 180M rows; XGBoost with Optuna and SHAP; SageMaker batch; EKS with Terraform and Helm; LLM agent with an evidence validator; three LLMs benchmarked on cost and prompt-injection resistance; drift monitoring; React and FastAPI review app; config-driven onboarding of three simulated banks | Broad systems and ML coverage; the customers are simulated | No real users |
| **SEC EDGAR** (this project) | Typed plan to SQL; lakehouse; hybrid retrieval; evaluation harness with pre-registration; AWS deployment with rollback | Audited: numeric core strong, measurement and customer evidence weak | Audit section 9 |

### 2.2 Where V2 effort adds value, and where it repeats

| Verdict | Capability | Reason |
|---|---|---|
| **New to the portfolio** | A typed intermediate language with a checker and deterministic execution; conversational analytical state; instrument validation with human labels; selective answering measured by risk and coverage; discovery-to-acceptance work with practitioners | None of the four experiences shows these |
| **Worth deepening** | Evaluation (from "has a harness" to "knows the harness's error rate") | Every applied-AI posting read for this plan asks for evaluation design |
| **Wasteful to repeat here** | Another RAG or GraphRAG build (GRA); multi-agent orchestration (GRA); fine-tuning or self-hosting (GRA); streaming, Kubernetes, drift monitoring (AML); a grounding validator as the headline (AML); a prompt-injection benchmark as the headline (AML); persistent agent memory (Zeru) | Already asserted elsewhere; a fourth copy adds keywords, not depth |
| **Learn outside both projects** | Data structures and algorithms and system design interview practice; Kubernetes operations beyond a Helm deploy; one small MCP server exercise; frontend fluency (some new-grad FDE postings ask for a JavaScript framework) | Not project-shaped, or already scheduled in separate study tracks |

### 2.3 What current postings ask for (read 2026-12-11)

| Role | Postings read | What they ask of an early-career candidate |
|---|---|---|
| FDE, new grad | C3 AI "Forward Deployed Engineer, New Grad 2027" (open to December 2026 graduates); Palantir "Forward Deployed Software Engineer, New Grad - Commercial" (December 2026 or spring 2027 graduates); Luminai "Forward Deployed Engineer - New Grad"; Applied Intuition "Forward Deployed Engineer - New Grad (December 2026)" | Full-stack building in customer-facing engagements (demos, proofs, trials, production); turning ambiguous requirements into working systems; owning stakeholder relationships; Python plus one of Java, C++, TypeScript; cloud basics; a JavaScript framework at C3 AI |
| FDE, frontier labs | Anthropic "Forward Deployed Engineer" (4+ years in a technical customer-facing role); OpenAI FDE postings (several ask for 5+ years) | **Senior.** They describe owning discovery, scoping, design, build and rollout, and defining workloads, baselines and success criteria with the customer. Not an entry route; useful as a description of the skill |
| Applied AI, new grad | NVIDIA "Applied AI Engineer - New College Grad 2027"; iManage "Applied AI Engineer New Grad" | An LLM application built end to end (tool calling, context or memory, evaluation); shipped to people who relied on it; iterated on their feedback; evaluation through to serving |
| Applied AI, experienced | Workling (lists 3 to 8 years); Future (level not stated in the copy read) | Evaluation datasets and metrics you defined; observability; latency and cost control |
| SDE, new grad | Uber "Graduate 2026 Software Engineer I"; Google "Software Engineer, University Graduate, 2026"; Atlassian 2026 graduate | A language, data structures and algorithms, distributed-systems basics; end-to-end ownership including design documents and production quality |

URLs are in `PORTFOLIO_HANDOFF.md` (source list). Aggregator copies were used where the employer page was not returned by search; verify on the employer's site before quoting.

Three consequences for V2. (1) FDE evidence is the scarcest thing in the portfolio and no code change supplies it: it needs real people, a problem found before a solution, and acceptance on their tasks. (2) For applied AI the differentiator is an evaluation you can defend line by line. (3) For SDE and for every interview, the differentiator is code you wrote and can explain, which V1 does not yet give you (Audit 3.3).

---

## 3. Competency clusters considered

The 244-concept reference was used as a search space. Clusters below are problems, not framework names.

| Rank | Cluster | V1 evidence of need | Depth available | Marginal portfolio value | Customer relevance | Feasibility (one person, core hand-written) | Decision |
|---|---|---|---|---|---|---|---|
| 1 | C2 Measurement validity (evals: gold sets, judges, human labels, CI regression, statistics) | Critical (I-01, I-05, I-10, I-18) | High | High | High: acceptance criteria are evaluation | High | **Primary** |
| 2 | C1 Typed analytical IR and session state (structured outputs, planning, deterministic bypass, validation, session state, API contracts, typing, property tests) | Critical and high (I-02, I-03, I-09, I-14) | Very high | Very high | Medium to high: analysts iterate | Medium | **Primary** |
| 3 | C3 Evidence sufficiency and selective answering (grounding, hallucination control, calibration, cost, fallbacks) | High (I-04) | High | Medium to high | High: trust | Medium to high | **Primary if discovery supports it; otherwise stretch** |
| 4 | Workload-aware serving (filtered vector search, pooling, streaming, time to first token) | Medium (I-12, I-13) | High | Low: AML carries systems | Low | Medium, needs the box | Support: one fix falls out of C1; the rest deferred |
| 5 | Retrieval quality (chunking, contextual retrieval, parent-child, table handling) | High for FinanceBench | Medium | Low: GRA carries retrieval | Medium | Medium | Defer; C3 sidesteps it |
| 6 | Security (untrusted history, least privilege, injection tests) | Medium (I-14) | Medium | Low as a headline: AML has it | Medium | High | Baseline fixes only |
| 7 | Learned routing | Low (I-15) | Low | Low | Low | High | Drop |
| 8 | Agents and tools | None | Medium | Low: three agent stories exist | Low | High | Comparison arm only |

---

## 4. Alternatives

### 4.1 Six directions compared

Scores are ordinal, 1 (poor) to 5 (good), and are judgments. FDE relevance carries the most career weight, but a direction with weak evidence of need is not chosen on appeal.

| | Direction | Evidence of need | Depth | Marginal value | FDE relevance | Feasibility | Cost | Risk | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| A0 | **No major rebuild ("V1.5")**: repair the instrument, pass previous results to the planner, fix units and aliases, run the practitioner engagement | 5 | 2 | 2 | 4 | 5 | 5 | 5 | **Phase 1 of the plan, and the fallback** |
| A1 | **Typed analytical IR and session state**; deterministic, one planning call | 4 | 5 | 5 | 3 | 3 | 4 | 3 | **Primary flagship** |
| A2 | **Tool-using agent** over deterministic tools (lookup, rank, compute, search) | 2 | 3 | 1 | 3 | 4 | 2 | 2 | Comparison arm, not the product |
| A3 | **Document-centric rebuild**: better retrieval or long-context reading as the main path | 4 | 3 | 2 | 4 | 3 | 2 | 3 | Only the reader escalation inside C3 |
| A4 | **Serving and performance track** | 3 | 4 | 2 | 1 | 3 | 2 | 3 | Deferred |
| A5 | **Selective answering as the single flagship** | 4 | 4 | 3 | 4 | 4 | 3 | 3 | Becomes C3, scoped to a gate |

### 4.2 Why not an agent

Three reasons. (1) The tasks are well defined and the tool sequence is predictable: resolve, look up, compute, render. A fixed workflow is the simpler design for that shape, and Anthropic's own guidance on agents recommends the simplest workable design and adding autonomy only when it measurably helps (source list). (2) The product's value is that a number can be traced and reproduced; a loop that chooses its own steps makes that harder. (3) The portfolio already asserts agents three times. An agent is still worth **running once as a baseline** (section 6), because "a typed IR beats a tool loop on wrong answers, latency and cost, and here is by how much" is a stronger claim than an untested preference. If it does not beat the tool loop, the plan changes.

### 4.3 What would reverse the recommendation

| Evidence | Change |
|---|---|
| "V1 + result echo" (previous results placed in the planner prompt, about 20 lines) reaches the conversation target on the fresh human-written set | Session state shrinks to that fix. The IR must then justify itself on single-turn relations, rendering latency and scoring alone, or be cut back |
| The tool-agent arm matches IR v2 within the confidence interval on wrong-answer rate, at acceptable latency and cost | Keep whichever is simpler to operate and explain; report the comparison either way |
| Discovery interviews show practitioners mostly ask document questions (what changed in the risk factors, what does the note say) and rarely iterate on numbers | C3 moves ahead of C1; C1 is reduced to typed relations without session work |
| Instrument validation finds the scorer's false-positive rate is also high | Every V1 number is restated before anything else; C2 grows |
| Fewer than three practitioners can be recruited in four weeks | Use the fallback protocol in the FDE document and state the reduced evidence |
| The serving facts cannot be restored locally and the lake is gone | Add a data-restore milestone before C1; budget changes |

### 4.4 Non-goals and deferred work

Non-goals for V2: multi-agent designs; MCP as an architecture; a second vector store or graph database; fine-tuning; a larger model as the fix; retrieval rebuild; Kubernetes; multi-tenant document upload; autoscaling; the learned router; a text-to-SQL path. Deferred with reasons: 10-Q text embedding (cost, and no evidence yet that users need it); strict parse rate; ingestion freshness; high availability; streaming responses.

---

## 5. Deep technical designs

### 5.1 C1. Typed analytical IR and session state

**Problem.** Given an utterance and the session so far, produce a *program* in a small typed language; execute it deterministically over XBRL facts; return typed results with provenance; store them as the session's bindings. Required properties: every figure, difference, ratio, ordering and selection is computed by code; every reference to an earlier turn resolves to a typed binding or produces an explicit assumption or a clarifying question; a program is checked before any SQL runs.

**Assumptions.** Closed world: 502 tracked companies, fiscal periods present in the corpus, 54 catalog metrics with units. As-filed values by default, restated on request. Each company's own fiscal-year labels. The LLM parses; it never evaluates.

**Root-cause hypotheses it addresses** (Audit 5.2, 5.3, 5.5, 5.1): H1 state holds intent, not results; H2 the plan cannot express order, extreme, dependent lookup or n-ary formula; H3 relations exist only in prose, so they cannot be verified or scored.

**Language (proposal).** A program is a list of named bindings plus the names to answer with. It is a DAG with a size limit.

```json
{"bind": [
  {"name": "t", "op": "table", "metric": "operating_cash_flow",
   "entities": ["Sysco", "Genuine Parts", "Henry Schein"], "period": {"fy": 2023}},
  {"name": "w", "op": "arg_extreme", "of": "t", "which": "max"},
  {"name": "x", "op": "fact", "metric": "stockholders_equity",
   "entity": {"ref": "w"}, "period": {"fy": 2023}}],
 "answer": ["w", "x"]}
```

A follow-up "What was its net income in the same year?" becomes one binding: `fact(net_income, entity = ref(prev.w), period = ref(prev.x.period))`.

| Type | Produced by | Notes |
|---|---|---|
| `Scalar[unit]` | `fact`, `arith`, `formula`, `growth`, `cagr`, `avg`, `diff` | Decimal; units USD, shares, USD/share, ratio, days |
| `Table[Entity -> Scalar]` | `table` | one metric, one period, many entities |
| `Series[Period -> Scalar]` | `series` | one entity, many periods |
| `Ranking` | `rank(table, order, k)` | order is `asc` or `desc`, explicit, never implied |
| `Entity` | `arg_extreme(table, max or min)`, `nth(ranking, i)`, a resolved mention | a selection carries the table it came from |
| any of the above | `ref(turn, name)` | resolved against server-held bindings only |

**Static rules (the checker).** Unit algebra (USD minus USD is USD; USD over USD is a ratio; 365 times a ratio of a balance to a flow is days); periods compared must be of the same kind; `rank` and `arg_extreme` need a table of at least two entities; `ref` must name an existing binding of the expected type; unknown metrics are impossible because the schema carries the catalog as an enum; bounded size (for example 12 bindings, depth 4).

**Dynamic rules.** Leaves reuse V1's metric resolution (`_Run.evaluate`: tag rules, restatement notes, fiscal labels), so the audited numeric behaviour is retained. Missing data is a typed `NotFound` that propagates. Ties get a fixed tie-break and a flag. Provenance of a derived value is the union of its leaves' fact ids.

**Session state.** Server-side, two tables: `conversations(id, tenant_id, corpus_version, expires_at)` and `turns(conversation_id, n, question, program, bindings, answer_record)`. The client sends an opaque `conversation_id`; the server checks it belongs to the caller's tenant. The client-supplied `previous.plan` of V1 disappears from the planner prompt (issue I-14). A corpus-version change invalidates bindings.

**Reference resolution: three designs to compare.**

| Design | How | For | Against |
|---|---|---|---|
| R0 Result echo (the A0 baseline) | Put the previous turn's results as text in the planner prompt; keep the flat plan | About 20 lines; may fix most cases | The LLM re-reads prose; nothing checks the choice |
| R1 Standalone rewrite | An LLM rewrites the follow-up into a self-contained question | Common practice; engine unchanged | A silent wrong rewrite is invisible; an extra call |
| R2 Typed bindings (proposed) | The planner sees binding names and types and emits `ref` nodes; the checker validates them; a rule table handles ordinal and ambiguous cases | Verifiable; deterministic; scorable | More to build; the planner must learn the notation |

**Ambiguity policy (proposal).** A decision table, each row a unit test. Examples: a singular pronoun with exactly one entity or selection in the last turn resolves to it; a singular pronoun after a ranking with no selection asks a clarifying question; "first and last of them" resolves to the ends of the most recent ranking and the answer states that reading; "same direction" copies the last `rank` order; "the year before" shifts the last period by one in the company's own labels. The answer always states an assumption it made.

**Deterministic rendering.** For a program with no text retrieval, the answer is rendered by templates from the typed results; the composer LLM is not called. Hypothesis [Likely]: this removes the largest stage on the numeric path (compose p50 3.5 s live against plan 1.3 s and compile 22 ms) and the placeholder and wording defects that ADR-100 to ADR-107 patched one at a time.

**Verification becomes an overlay.** Each item of the answer record is checked and annotated; nothing is re-rendered or silently removed. A failed check withholds the item and says so.

**Invariants.**
1. No free numerals: every number, order and selected entity in a numeric answer is the value of a named binding.
2. Soundness: a program that passes the checker fails at run time only with `NotFound` or a data error, never a type error.
3. Determinism: same program and corpus version give byte-identical results.
4. Reference safety: a `ref` resolves only inside the caller's own conversation.
5. Duality: `rank(T, asc)` is the reverse of `rank(T, desc)` up to ties; `arg_extreme(T, max)` equals the first of `rank(T, desc)`.
6. Composition: a two-step program equals the same steps run as two turns joined by `ref`.

**Failure modes.** Wrong metric chosen by the planner (types cannot catch meaning); an invalid program (one repair attempt with the checker's message, then a V1 flat plan or a clarification); ties; mixed fiscal calendars; a winner whose follow-up fact is missing; a reference older than the history window; a stale corpus version.

**Complexity and resources.** One planning call as today. Execution is one query per (metric, period) batch, so a five-company ranking stays one round trip; a rank over all 502 companies is one query. Storage per turn is a few kilobytes. Target (not achieved): numeric p50 at or under 2.0 s end to end.

**Implementation contracts.** `Program` and result types as Pydantic models; `check(program, state) -> list[Problem]`; `execute(program, conn, state) -> Bindings`; `AnswerRecord` (section 7.3) as the one output shape for renderer, overlay, UI and scorer. Contract changes follow the repo's rule: data-contract document first, then models, then code, then an ADR.

**Test oracle.** (1) Differential: the evaluation generator's own SQL (`eval/gen/analyst`, which by rule does not import the compiler) is an independent oracle for values, orders and winners. (2) Property tests with Hypothesis on synthetic fact tables for invariants 2, 3, 5 and 6. (3) Metamorphic tests: permuting the companies named leaves a ranking unchanged; adding an unrelated company leaves the others' values unchanged; a paraphrase yields an equivalent program. (4) Golden programs for the planner's examples.

**Adversarial and boundary cases.** Exact ties; negative values under "lowest"; zero and near-zero denominators; a 53-week year; companies with January year ends in one comparison; a follow-up after a refusal; two rankings with different orders followed by "the first and last of them"; a pronoun after a ranking; a new company set mid-conversation; "in millions"; a question that asks for another tenant's conversation (impossible by construction, and tested).

**Ablations.** V1 flat plan; R0 result echo; R1 rewrite; IR without state; IR with state (R2); IR with the composer LLM kept on instead of templates; the tool-agent arm.

**Statistics.** Primary outcome: conversation success (every turn correct) on a fresh human-written set, paired against V1 on identical items, exact McNemar test, bootstrap intervals clustered by conversation. Power: with 60 conversations and about 35% discordant pairs, a 25-point gain is detectable at 80% power (about 42 needed); a 15-point gain needs about 100. Secondary: turn-level correct, wrong, abstain and clarify rates; wrong rate on single-turn relational questions; numeric latency and model cost.

**Debugging workflow.** Every stage writes a span: program JSON and hash, checker problems, SQL count, bindings, resolution rule used, render template. A failure gets one label from a fixed taxonomy (parse-metric, parse-reference, check-reject, exec-notfound, render, scorer) and becomes a unit test before it is fixed. Replays use cassettes at $0.

**Limitations.** A closed catalog; no check on whether the planner picked the *right* metric; state lives for one session; narrative questions are untouched; the language is small on purpose and some questions will be refused as inexpressible, which is reported as coverage.

### 5.2 C2. Measurement validity

**Problem.** A verdict (correct, wrong, abstained) comes from an instrument: code scorers plus an LLM judge. Its error rates are unknown except one kappa on 46 items. The questions it scores were all generated. Until both are fixed, differences between V1 and V2 cannot be attributed to the system.

**Assumptions.** Human adjudicated labels are the reference. Two annotators are available (the owner and one finance-literate second reader). Questions are a sample from a population of analyst questions, so intervals describe that population only as far as the sample resembles it.

**Root-cause hypotheses** (each confirmed on V1 rows, Audit 5.1): the scorer reads only the primary claim; alias matching is brittle; unit vocabulary is incomplete; trend facts are read from prose; gold froze "latest year"; the judge penalizes extra true content.

**Design (proposal).**
1. *One answer record for every system.* Engine and baselines all return the same structured record (winner by CIK, ordered list, values with units). The scorer compares records, not prose. Baselines fill the record through structured output, so the rules stay equal across arms.
2. *Instrument validation as an experiment.* On existing V1 test outputs ($0): two annotators, blind to arm, label every engine row scored wrong (106 across sets) and a stratified sample of 150 scored correct and 50 abstained. Report sensitivity and specificity of the old and the new instrument with Wilson intervals, by family. Disagreements are adjudicated and kept.
3. *Judge calibration.* At least 150 double-labelled items across FinanceBench, narrative and false-premise rubrics; Cohen's kappa with a bootstrap interval; the judge is used only where a record cannot decide, and its measured error is reported beside every judged number.
4. *Fresh sets.* PW-1: practitioner-written single-turn questions with gold from the independent SQL oracle or a marked passage. PW-C: conversations written by people. GEN-3: a regenerated analyst set on a new company-disjoint draw with corpus-relative gold, as a secondary check. FinanceBench is spent and becomes a development set only.
5. *A decision rule that a working system can pass and a bad one fails.* Replace "no more wrong than B0" with: answered precision at or above a floor at a stated minimum coverage on PW-1; paired superiority over the strongest baseline; regression limits on V1's strong families. The floor comes from what practitioners say is tolerable.
6. *Statistics.* Paired analysis on question-level differences; standard errors clustered by company and by conversation; n and standard error printed beside every rate; Holm correction across families; three repeats on a subsample to estimate run-to-run variance. These follow published guidance on reporting evaluations with error bars (Miller 2024; source list).
7. *Fair baselines.* Long context over the original filing text with the model's real context limit; "standard RAG" with a company and year filter; the tool agent.
8. *A regression gate in CI.* A 60-item replay-mode smoke set against a small fixture database, run on every push at $0.

**Invariants.** Gold is never edited after a score is seen; every arm is scored by the same code on the same record schema; a verdict stores how it was reached; the test split of a fresh set is run once per arm.

**Failure modes.** Annotators share a blind spot; practitioner questions drift outside the corpus; the record schema cannot represent an answer type (it then falls to the judge and is counted as such); too few items per family.

**Test oracle.** For the scorer: hand-built pairs of record and gold with known verdicts, including every artifact found in the audit as a regression case. For the statistics: recompute one published example by hand and by code.

**Ablations.** Old scorer against new on identical outputs; judge with and without the rubric change; clustered against naive intervals.

**Limitations.** Two annotators are not a panel; practitioner sets will be small (target 120 to 150 single-turn, 60 conversations); intervals will be wide and must be printed.

### 5.3 C3. Evidence sufficiency and selective answering (conditional)

**Problem.** For a document-grounded question the system must decide to answer, abstain, or escalate to a costlier reading, so that the wrong-answer rate among answered questions stays under a floor at useful coverage. V1 has no such decision (Audit 5.4).

**Formal frame.** Selective prediction: a selection score `g(question, context, draft answer)` with threshold tau. Risk is the wrong rate among answered questions; coverage is the share answered. The deliverable is the risk-coverage curve, its area, and the operating point, not one accuracy number. The survey by Wen et al. (source list) organizes the abstention literature this plan draws on.

**Root-cause hypotheses.** H1 within-document retrieval misses the evidence (recall at 20 is 0.305); H2 the writer answers on partial evidence, most visibly on list questions; H3 statements are missing from the parsed corpus for some filers. Discriminating results already in hand: accuracy is 80% with the evidence in context and 41% without.

**Competing designs.**

| Design | Signal | Cost | Expected weakness |
|---|---|---|---|
| G0 Always answer (V1) | none | 0 | the 14 wrong answers |
| G1 Score threshold | best reranker score, rank gap | 0 | scores are not calibrated to sufficiency |
| G2 Feature model (proposed first) | G1 plus: are the question's entity, period and key terms in the context; is the needed statement or section type present; did the writer report anything missing; do numeric text claims appear verbatim in their quotes | 0 per query | needs labelled data |
| G3 LLM sufficiency judge | "does this context contain what the question needs: yes, partly, no" | one small call | cost, and its own error rate |
| Escalation | on "insufficient", read the identified filing's relevant items in a scoped long-context call, then gate again | about 35 to 40 times the engine's per-question model cost in the V1 test run | cost; documents over the context limit |

**Training and development data at $0 retrieval cost.** For any question with a known gold passage, build two contexts: the retrieved one, and the same with the gold passage removed or inserted. That gives balanced sufficiency labels by construction. FinanceBench dev and the legacy narrative dev set are fair to develop on; final numbers come from the practitioner set.

**Invariants.** Lowering tau never lowers coverage; the gate never withholds a compiler-computed figure; a gate error fails closed to an abstention that names what was found and what is missing; escalation is bounded to one step.

**Failure modes.** Sufficient evidence with a wrong reading (the gate cannot see it); a definition mismatch (4 of the 25 FinanceBench errors, outside this cluster); over-abstention that destroys usefulness.

**Statistics.** Area under the risk-coverage curve with bootstrap intervals; wrong rate at fixed coverage; recall and precision of abstention on insufficient-evidence cases; reliability diagram for the score; threshold chosen on dev only. A conformal-style threshold with a stated risk level is the stretch version.

**Limitations.** Sufficiency is not correctness. Small n. The reader path spends real money per question, so it is reported as a cost-accuracy trade, not a free win.

---

## 6. The agent baseline (an experiment arm, not the product)

Single agent, one tool loop, no sub-agents. Tools: `resolve_company(mention)`, `get_fact(cik, metric, fiscal_year, period, basis)`, `rank(metric, ciks, fiscal_year, order)`, `compute(expression over returned handles)` evaluated by code, `search_filing(cik, fiscal_year, query)`. State: the message history and a handle table. Stop rules: at most 8 tool calls, a token budget, 45 seconds, no repeated identical call. Permissions: read-only; no action needs human approval because no tool has a side effect. No checkpointing: a run is seconds long. Measured: outcome states on the same sets, tool-call validity, redundant calls, steps per answer, latency, cost. Its purpose is to show whether the typed IR earns its complexity.

---

## 7. Architecture

### 7.1 Proposed V2 (R = retained, C = changed, N = new)

```mermaid
flowchart TD
  U[Client page - C: sends conversation_id, not a plan] --> API[API shell - R: auth, limits, cache, spend guard]
  API --> SS[(Session store - N: conversations, turns, bindings)]
  API --> PL[Planner LLM - C: emits a typed Program]
  SS --> PL
  PL --> CK[Checker - N: types, units, refs, size]
  CK -->|invalid: one repair, then V1 plan or clarify| PL
  CK --> RR[Reference resolver and ambiguity policy - N]
  RR --> EX[Executor - C: reuses V1 metric resolution for leaves]
  EX --> PG[(Postgres facts and chunks - R)]
  EX --> AR[AnswerRecord - N: typed items with provenance]
  AR --> TR[Template renderer - N: numeric answers, no LLM]
  TR --> OUT
  ABS --> AR
  PL -->|narrative or hybrid| RET[Hybrid retrieval - R]
  RET --> GATE[Sufficiency gate - N, cluster C3]
  GATE -->|sufficient| WR[Composer LLM - R: text answers only]
  GATE -->|insufficient| ESC[Scoped reader - N, stretch] 
  GATE -->|insufficient, no escalation| ABS[Typed abstention - C]
  ESC --> GATE
  WR --> AR
  AR --> OV[Verification overlay - C: annotate, never re-render]
  OV --> OUT[Response: record, markdown, citations, assumptions]
  AR --> SS
  subgraph EVAL[Evaluation - C]
    REC[Scorer on AnswerRecord - N] --- HL[Human labels and judge calibration - N]
    HL --- SETS[PW-1, PW-C, GEN-3 - N]
  end
  OUT -.-> REC
  subgraph DATA[Data plane - R]
    LAKE[(S3 and Iceberg lake)] --- GLUE[Glue jobs] --- ING[Daily ingestion]
  end
```

### 7.2 Retained, changed, new

| Retained | Changed | New |
|---|---|---|
| Lake, Glue jobs, ingestion, serving store and loader; API shell; metric catalog and tag resolution; restatement and fiscal-label logic; retrieval pipeline; composer for text; harness, cassettes, statistics module; Terraform, deploy and rollback | Planner output (flat plan to program); compiler entry point (executor over the same leaf logic); follow-up handling (client plan to server state); verifier (re-render to overlay); scorers (prose to record); refusal (free text to typed reason) | Checker; reference resolver and policy table; `AnswerRecord`; template renderer; session tables; sufficiency gate; scoped reader (stretch); fresh sets and label files; CI eval gate; local facts snapshot |

V1 stays reproducible: tag `v0.4.0` and its result files are untouched, V2 lives behind a flag, and every V2 comparison re-runs V1 on the new sets with the new scorer.

### 7.3 Interfaces and data contracts

```
POST /v2/ask      { question, conversation_id? }
              ->  { conversation_id, turn, status, answer_record, answer_markdown,
                    citations, assumptions, usage, latency_ms, engine_version }

AnswerRecord {
  status: answered | abstained | clarify
  items: [ { kind: value|difference|ratio|ranking|selection|series|text,
             entity_cik?, metric?, period?, value?: Decimal, unit?, order?: [cik],
             provenance: { expr, fact_ids } | { chunk_id, quote },
             check: passed | withheld(reason) } ]
  assumptions: [string]            # readings the system chose
  abstention?: { reason_code, found: [..], missing: [..] }
  clarification?: { question, options?: [..] }
}
```

`/v1/ask` keeps working unchanged. `reason_code` is a closed list (out of scope, not in corpus, not reported, ambiguous reference, insufficient evidence, inexpressible).

### 7.4 Trust boundaries

| Boundary | Treatment |
|---|---|
| Client to API | Question is untrusted text with a length limit; `conversation_id` is opaque and checked against the tenant; no client-supplied plan reaches a prompt |
| Planner output | Untrusted until the checker passes it; never executed as SQL; CIKs attached by code |
| Filing text to composer | Data, not instructions; the composer has no tools, so the worst outcome of an injected instruction is a bad sentence, which the overlay and the quote check can withhold; a small injected-passage test set belongs in the baseline fixes |
| Engine to database | A read-only role with a statement timeout (V1 documents that this role was never built) |

### 7.5 Deployment, rollback, recovery, observability

Development is local: Docker Postgres with a facts snapshot for the tracked companies. The cloud box is started only for acceptance sessions and a latency measurement. A request flag selects V1 or V2; V2 first runs in shadow (both engines, V1's answer returned, differences logged). Rollback is the flag, then the existing tag rollback. Session rows expire; losing them degrades a follow-up to a clarifying question, never to a wrong answer. Existing OpenTelemetry spans gain: program hash, checker result, resolution rule, ambiguity flag, gate score, path taken.

---

## 8. Baseline fixes (mandatory, none is a flagship)

| ID | Fix | Addresses |
|---|---|---|
| BF-1 | Correct the four resume claims and the matching README lines now | I-07 |
| BF-2 | `AnswerRecord` and record-based scoring | I-01 |
| BF-3 | Server-side conversation state; remove the client plan from the prompt | I-14, I-02 |
| BF-4 | Read-only database role and statement timeout for engine connections | I-14 |
| BF-5 | CI: mypy gating, replay-mode eval smoke gate, no branch-rule bypass | I-16 |
| BF-6 | Units (days), percent against dollar change, short-name aliases in resolver and scorer | I-01 |
| BF-7 | Local facts snapshot so evaluation does not depend on a stopped box | reproducibility |
| BF-8 | Corpus-relative "latest year" in gold | I-01 |
| BF-9 | Re-run the numeric load test after the packaging fix, or retire the throughput statement | I-13 (optional) |

---

## 9. Personal mastery plan

Rule for V2: the modules named "hand-written" are typed by you, without an assistant generating the body. An assistant may review afterwards and may write scaffolding and tests for other parts. The aim is that every interview question about the core has an answer you derived.

### C1
- **Prerequisites.** Abstract syntax trees and tree walking; simple type checking (read the first chapters of a compilers text or "Crafting Interpreters" on parsing and static checks); unit algebra; SQL execution plans; anaphora and ellipsis as linguistic notions; Hypothesis.
- **Exercises without AI.** (1) A 150-line interpreter for arithmetic with units that rejects USD plus days. (2) `rank` and `arg_extreme` with a deterministic tie rule, with the duality property test. (3) The reference resolver as a pure function over a hand-written state, driven by a table of 20 cases you wrote first. (4) Reproduce two V1 failures (G-023 turn 2, G-010 turn 3) as failing tests before writing any fix.
- **Decisions you own.** The language's size limit and what it refuses; R0 against R1 against R2 after seeing the numbers; the ambiguity table, row by row; where the composer LLM is still allowed.
- **Failure reproduction.** For each taxonomy label, one saved trace you can replay and explain.
- **Benchmark interpretation.** Explain why conversation success, not turn accuracy, is the primary outcome, and what a discordant pair is.
- **Interview questions and expected reasoning.** "Why not let the model write SQL?" (blast radius, verifiability, the ablation). "Why not an agent?" (task shape, the comparison arm's numbers). "What can your type checker not catch?" (meaning: a well-typed program for the wrong metric). "How do you resolve 'its' after a ranking?" (you do not; you ask, and here is the rule). "What happens when the corpus updates mid-conversation?" (version check, bindings invalidated).

### C2
- **Prerequisites.** Binomial intervals; paired designs and McNemar's test; bootstrap and clustered resampling; Cohen's kappa and why it depends on prevalence; sensitivity and specificity.
- **Exercises without AI.** Wilson interval, exact McNemar and a cluster bootstrap in plain Python, checked against a library; kappa with a bootstrap interval on V1's 46 labels; label 100 rows yourself before seeing any scorer output; write the record scorer for rankings and selections from a truth table you drew first.
- **Decisions you own.** The decision rule and its thresholds; the adjudication protocol; what counts as a different question type.
- **Benchmark interpretation.** Explain why 73.8% understated V1, why that still cannot be claimed, and why a baseline that abstains 86% of the time makes "no more wrong" unpassable.
- **Interview questions.** "How do you know your LLM judge is right?" "What is your scorer's false-negative rate and how did you measure it?" "Why did you retire a held-out set?" "What would make you distrust your own result?"

### C3
- **Prerequisites.** Selective classification, risk-coverage curves, calibration and reliability diagrams, logistic regression, the idea of conformal risk control.
- **Exercises without AI.** Draw V1's risk-coverage curve from the existing result files using reranker score as the selector; build the counterfactual sufficiency set; fit and calibrate a logistic model by hand.
- **Decisions you own.** The operating point and its cost; when escalation is worth 35 to 40 times the price.
- **Interview questions.** "Your system was wrong 24% of the time on FinanceBench; what did you do?" "Why not just retrieve better?" "What does your gate miss?"

---

## 10. Sources for sections 2 and 4

Listed with URLs and access dates in `PORTFOLIO_HANDOFF.md`, "Source coverage and evidence limitations".

---

## 11. Skeptical self-review, and what it changed

| Question | Answer | What changed in the plan |
|---|---|---|
| **Is the problem worthwhile?** | As a product, weakly: filing Q&A is crowded, and a long-context model already beats this engine on FinanceBench. As portfolio evidence, yes, on one condition: that it shows judgment (computing instead of generating, measuring its own measurement, listening to users) and not more features | Measurement (C2) and the practitioner engagement come first. Feature work is second |
| **Could a simpler approach work?** | Possibly, three times over. Passing the previous results to the planner may fix follow-ups. A reranker-score threshold may be most of a sufficiency gate. Handing the model the filing already beats the text path | Each simple option is now an explicit arm (R0, G1, LONGCTX) with a gate. The complex version ships only if it wins. The fallback tier is a legitimate end state |
| **Is the evidence valid?** | The central audit claim (42 of 72 wrong verdicts are artifacts) is one reader's comparison of answers with gold rows, not with filings, and "correct" rows were not sampled. The FinanceBench evidence split and the tester cadence are computed from files and are solid. Who typed the tester questions is unknown | Milestone M1 was redesigned to test the audit's own claim with two annotators before anything else depends on it |
| **Are the clusters deep enough?** | C1 is (a language, a checker, state, a resolver, tests). C2 is moderate in theory and high in consequence. C3 can collapse into "a threshold" unless the risk-coverage analysis is done properly | C3 is conditional and has its own "ship the threshold and say so" rule |
| **Does it complement the other experiences?** | Mostly. No overlap with streaming, Kubernetes, fine-tuning or GraphRAG. C3 sits near AML's validator and the research work's verification theme | C3 is framed as selective prediction, and its allocation is flagged as movable for the consolidation session |
| **Is real customer evidence feasible?** | Five to eight interviews are feasible for a student with one practitioner contact and a business school nearby. Getting practitioners instead of students is the risk, and so is the calendar: recruitment competes with a job search | Recruitment starts at M0; a fallback protocol with honest labels exists; the resume wording changes with the participant class |
| **What can be removed?** | M11 (reader escalation), M12 (retrieval diagnosis), the agent arm if money is short, GEN-3 if the human-written sets reach size, the `formula` and `series` operations, and C3 entirely. Not removable: M0, M1, M2 | Tiers and cut rules in the roadmap |
| **What would change the recommendation?** | Section 4.3 | none |
| **What is the largest risk to the owner, not the system?** | Eight to sixteen weeks of part-time work while applications go out, on a project whose core he has not yet written himself | The first three weeks (M0, M1, start of M2) are chosen to pay off alone: corrected claims, validated V1 numbers, first interviews |

One thing I would not soften: the four resume corrections and the description of the tester day do not depend on any of this and should be made before the next application goes out.
