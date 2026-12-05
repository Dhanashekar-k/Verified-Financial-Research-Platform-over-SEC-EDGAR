# analyst_v2 generator

Builds the drafts of the `analyst_v2` eval set exactly as pre-registered in
`docs/review/05_eval_design.md` (pinned in `eval/gen/analyst_v2_prereg.json`): 620 single-turn
questions in families A to F, 40 multi-turn conversations (G), a router pool, a company-disjoint
split and the two review sheets. Built and tested on stub data in Sprint A; **first real run is
Sprint B.** Contract: `docs/plan/05_data_contracts.md` section 6; decision: ADR-055.

## Guards (all fail closed)

1. Refuses to run unless `05_eval_design.md` hashes to the pinned sha256 AND
   `git log -1 --format=%H -- docs/review/05_eval_design.md` is the pinned commit.
2. Never imports `app.engine.plan.compiler`, directly or transitively (a test walks the import
   graph). Gold numbers come from the `FactSource` interface (`source.py`) only.
3. Writes only under `eval/sets/drafts/` (every path is resolved first; `--out eval/sets/analyst_v2`
   and `../..` are refused). Gold is promoted by `promote_gold`, run by Shekar.

## Sprint B: exact commands

Inputs: the box on (serving Postgres with `facts`, `companies`, `chunks`), the local FSDS `pre`
table (`warehouse/raw/fsds_pre`, the default of `--pre-table`), `sec.gov` through `sec_client`
(companyfacts), `EDGARQA_ANTHROPIC_API_KEY` for paraphrases and text drafts. Optional inputs, one
question per line, put there before the run (`#` lines and blanks are ignored):

- `eval/sets/drafts/analyst_v2/analyst_written.txt` (the analyst, `author: analyst`)
- `eval/sets/drafts/analyst_v2/author_written.txt` (Shekar, `author: shekar`)

```
export EDGARQA_SERVING_DSN=postgresql://...        # read-only session is forced
# 1. Dry run: counts and the worst-case dollars of every paid step. No LLM call, no file written.
uv run python -m eval.gen.make_analyst_set --paraphrase batch --drafts batch --estimate-only
# 2. The run. Each paid step prints its worst case first and refuses above its cap.
uv run python -m eval.gen.make_analyst_set --paraphrase batch --drafts batch \
    --max-usd-paraphrase 0.6 --max-usd-drafts 1.5 --max-usd-pool 0.4
# 3. Rerun for $0 (cassettes in eval/cassettes/analyst_v2_*): same flags, or --paraphrase replay --drafts replay
```

Flags: `--second-source off` skips companyfacts (every item `unchecked`, F1 impossible: for a dry
look only; promotion refuses such drafts). `--paraphrase off|batch|record|replay`, `--drafts off|batch|record|replay`
(`--drafts off` leaves family E out). `--pool-n 2000`, `--pool-paraphrase-share 0.4`.
Cost: `NOT MEASURED` (Hard rule 1). The Sprint B cap for set paraphrases plus text drafts is
$2.50 in total (`docs/review/08_fast_finish.md`; the router labels, $1, are a separate line). The
three caps above add up to 0.6 + 1.5 + 0.4 = $2.50, so with those flags the worst case equals that
cap, and the pool paraphrases are counted inside it. Each cap is checked against a worst case
(every call at max tokens), not against a measured spend.
Time: `NOT MEASURED`. The dominant step is companyfacts, one company at a time through
`sec_client`, at most 8 requests a second.

Side effects outside `eval/sets/drafts/`: the LLM client in `record` or `batch` mode may write
cassettes under `eval/cassettes/analyst_v2_*` (not gold, not drafts, and not covered by the output
guard, which only confines the files this generator writes itself). `eval/gen/analyst_v2_prereg.json`
and the promoted `eval/sets/analyst_v2/` are protected by the edit hook (`.claude/hooks/protect-paths.sh`,
2026-12-05; drafts stay writable); git history is the control for the pin, and the guard compares the
design file with the pin and with `git log`, not the pin with anything.

## Outputs (`eval/sets/drafts/analyst_v2/` unless noted)

| File | What |
|---|---|
| `family_a.jsonl` ... `family_g.jsonl` | `AnalystRow` (A to F) and `AnalystConversation` (G) drafts |
| `splits.json` | frozen, company-disjoint, stratified by subtype and SIC division, seed 13, dev 0.3; shape of `eval/sets/splits.json` with set names `analyst_a` ... `analyst_g` |
| `summary.json` | the pin, every quota as ACHIEVED next to its target, drops by reason, second-source mismatches, phrasing and cost, the router pool |
| `review_numeric.md` | 30 rows stratified over A to D: SQL value, filing URL, statement line, a `Verdict:` line (agree / disagree). At least 28 must agree. Its header carries the sha256 of every family file, `splits.json` and `summary.json`: change a draft and the sheet must be regenerated |
| `review_text.md` | the 60 family E items: question, passage, gold points, a `Decision:` line (accept / edit / reject) |
| `unmapped.txt` | person-written questions the matcher could not map (never guessed), with the reason |
| `CHECKSUMS` | draft checksums of the family files and `splits.json` |
| `eval/sets/drafts/router_pool.jsonl` | about 2,000 template draws (seed 29) plus paraphrases; rows `{id, question, source}`, no label |

After review: `make promote-gold SET=analyst_v2 VERIFIED_BY=<name>`, then
`python -m eval.gen.analyst.checksums --verify eval/sets/analyst_v2` (and `make check-gold` for
the legacy files). Promotion refuses: below 28 of 30 agree; fewer than 30 rows sampled or an
agree mark on an id that was not sampled; drafts changed after the sheet was written; the second-source check off; undecided
text items; a changed design file; or an existing `eval/sets/analyst_v2/`. It prints (and records)
how many A to D rows are `unchecked`.

## What the gold rests on

Per-input rules (05 rules 2 to 4): facts from the `facts` view only (consolidated, us-gaap),
`numeric_policy` screening and as-filed versions (ADR-044, ADR-017), revenue and other multi-tag
metrics through `revenue_resolver` in agreement-only mode (one candidate, candidates agree, or
exactly one on the income statement), every input tag on a balance sheet, income statement or cash
flow statement of its own filing (FSDS `pre`; an unknown filing fails), and SEC companyfacts
agreement by accession, period and unit (a mismatch drops the item and is logged in `summary.json`;
a filing companyfacts does not carry is `unchecked`, counted in the summary).

## Assumptions and known limits

- F1 absence is checked against the us-gaap probe tags (the facts view and the us-gaap section of
  companyfacts) and against the labels of the filing's face-statement lines under any tag: a
  candidate whose filing has a balance-sheet, income-statement or cash-flow line labelled like the
  item (a company's own extension tags included) is dropped. Five F1 rows are added to
  `review_numeric.md` for a hand check against the filing; they sit outside the 30-row A to D
  count. A filing whose statement lines are unknown drops the candidate (fail closed).
- The split is connected over every company an item names. Each company's side is fixed before any
  item is picked (within each SIC division the 30% with the smallest seeded hash are dev; a company
  with a person-written question is test), and multi-company items are only drawn inside one side.
  `summary.json` `split.report` gives the achieved dev share overall, by subtype and by division.
- B1 and F4 skip a pair whose year t-1 or year t is restated (the as-filed values come from two
  different 10-Ks); the count is in `summary.json` `family_drops`.

- The tag chains and the ratio table live in `metrics.py` (this generator's own, not the engine's
  catalog). Operating margin and net margin are added to the 14 pre-registered ratios (standard
  definitions); `current_debt` is `DebtCurrent` or `LongTermDebtCurrent`.
- Periods are the corpus's fiscal labels (`fiscal_ref`). A4 questions say "fiscal year N" (and
  sometimes "ended around Month YYYY"); the 52/53-week list in `family_a.py` is a hand list.
- Q4 gold is FY minus 9M, both as originally filed, from the same tag; the assumption is in the row.
- Multi-turn follow-ups are elliptical; a runner must send the earlier turns as context.
- F1 absence uses probe tags wider than the chain, in divisions where absence is plausible
  (`metrics.ABSENCE_PROBES`), and needs companyfacts to hold none of them.
- F2 asks about names that are not 10-K filers (`family_f.OUTSIDE_NAMES`), removed when the corpus
  holds the first word of the name.
- Company-cap and metric-cap are applied while picking; a missed quota is reported, never blocks.
