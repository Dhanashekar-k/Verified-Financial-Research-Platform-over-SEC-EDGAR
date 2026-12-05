# 04. The problem and the metrics, reframed

## The four findings that matter

1. **[Certain] "Beats naive RAG" is a weak claim in both directions as it stands.** The win (numeric, 96.4% vs 5.4%) is against a system that cannot find the company: it refused 155 of 168. The loss (FinanceBench, 17.1% vs 23.8%) compares different writers, different arithmetic rules and different refusal rules (`01_state.md`).
2. **[Likely] FinanceBench cannot carry your headline.** It is a single-document benchmark, and with the document in context a general model scored 79% in the original paper ([Islam et al., 2023](https://arxiv.org/abs/2311.11944)). Expect your own long-context baseline to beat the engine there. Report it anyway.
3. **[Likely] The claim you can win is about the setting an analyst actually works in:** no document named, 500 companies, six fiscal years, questions that span companies and years and need arithmetic. A long-context model cannot be handed fifteen filings, and a naive RAG cannot find or combine them. That is where a typed plan over XBRL earns its place, and the current eval has no such questions.
4. **[Certain] One metric definition has to change before any rerun:** a partial answer is not a refusal, and correcting a false premise is not a failure to refuse.

## What the product promises an analyst

1. **Every number traces to a filed fact or a quoted passage**, and any calculation is done by code from cited inputs.
2. **When the filings do not support an answer, it says so, and says what it did find.**
3. **It answers the question that was asked.** Where a convention exists it uses it and states it instead of asking.

The first two are in the code today. The third is not.

## What "better than naive RAG" means

On the same questions, with the same writer model, the same judge and the same scoring rules: **a higher correct rate and a confident-error rate that is no higher, with a paired-bootstrap interval on each difference, reported for every task family including the ones a baseline wins.** Against long context the claim is different and should be stated differently: comparable accuracy without being told which document to read, at a fraction of the tokens, and an answer at all on questions that span more filings than a context window holds.

## Metrics

Every question ends in exactly one of three states: **correct, wrong, abstained.** Report the three as a stacked share per family and per system. Everything else is derived from them.

| Metric | Definition | Why it is there |
|---|---|---|
| **Correct rate** (headline) | correct / all questions in the family | What the user gets |
| **Confident-error rate** (constraint) | wrong / all questions; also wrong / answered | An ungrounded number is worse than no answer. This is the product's reason to exist |
| Answer rate | 1 − abstained / all | Context for the two above; never a goal in itself |
| False refusal | abstained / answerable | The current weakness, 33.4% on test |
| Fabrication rate | on missing-fact questions: share that state a value. On false-premise questions: share that accept the premise. Correct behaviour is abstaining on the first and **correcting** the second | The direct measure of hallucination under pressure |
| Citation correctness | share of claims whose quote is a substring of the cited chunk, or whose expression re-executes to the stated value from the cited facts | Deterministic, no judge. Backs promise 1 |
| Evidence in context | share of questions where the gold page or fact reached the writer | Diagnostic only; separates retrieval from answering |
| Latency | p50 and p95 per route from the server's own spans | The current figures were timed from a laptop through a tunnel |

I disagree with the earlier position that accuracy and answer rate are joint headlines. I disagree because answer rate is not a good in itself: a system that answers everything maximises it. Here is what I would do instead: one headline (correct rate) and one constraint (confident-error rate no worse than the baseline's). The risk in the two-headline approach is that the simplest way to raise answer rate, loosening the refusal rule, also raises wrong answers, and the table would show it as progress.

**Definition changes, applied to every system and reported beside the old scoring:**
- *Abstained* means the answer has no claim that addresses the question. An answer with claims and a caveat is judged on its content.
- On false-premise questions, an answer that rejects the premise with a cited figure is correct.

## The comparisons

| System | Definition | Note |
|---|---|---|
| **B0, naive RAG** | Question embedded with the served embedder, top-k by cosine over all served chunks, no filter, no reranker, the baseline prompt (arithmetic allowed), **the engine's writer model and the engine's k** | Exists (`app/engine/baseline.py`) with a Sonnet writer. A Haiku run is `NOT MEASURED` |
| **B1, long context** | The source document pasted whole, same writer. FinanceBench: `app/engine/longctx.py`. New benchmark: the gold filing's Items 7, 7A and 8, up to the context cap; marked **not applicable** when a question needs more filings than fit | It is told which document to read; the engine is not. Say so wherever it appears. `NOT MEASURED` |
| **Engine** | Full system | |
| − SQL path | Numeric plans go to the text path with the calculator | What XBRL and the compiler earn. This is the answer to "a metadata filter is table stakes" |
| − filters | Retrieval over all chunks | What the planner's company and year earn |
| − rerank | Fused order as is | |
| − lexical | Dense only | The existing dev ablation has hybrid without rerank at 26.7% hit@8 on FinanceBench against 46.7% for dense alone, and lexical alone best on narrative at 86.7% (`ablation_filtered/...`). Lexical may be hurting one set and helping the other |
| − calculator | Today's behaviour | |
| − wide context | Top 8 chunks | |
| + verifier | The two checks of `03_architecture.md` | |

Your list had "without tables". There is no table switch in the system to turn off; "− wide context" is the nearest real ablation.

**Run discipline.** All arms on dev. On test, once: the engine, B0, B1 and at most the three ablations that mattered on dev. Any FinanceBench test run is a second look and is labelled as one.
