"""The label job: the existing planner labels every pool question's route (M07 section 3.1).

    make router-label                       # prints the estimate, spends nothing
    make router-label CONFIRM=1             # batch mode (Sprint B), spends what it printed

A label is the planner's ``intent`` for the question: a distillation of the planner, not gold, and
the router inherits the planner's mistakes (the model card says so). The job reads
``eval/sets/drafts/router_pool.jsonl`` (written by the analyst_v2 generator) and the out-of-scope
draws (``ml/router/oos.py``, written to ``eval/sets/drafts/router_oos.jsonl`` when missing), refuses
any question that equals an eval question, and writes ``data/router/labels.jsonl``. Idempotent: a
rerun keeps the labels already written and asks only for the rest; batch results are cassettes, so a
crashed job resumes without paying twice.

Paid modes (``live``, ``record``, ``batch``) print the estimate and stop unless ``--confirm-spend``.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.engine.plan.planner import build_system_prompt, plan_question
from app.llm.client import BatchGaveUp, BatchPending, LLMClient
from app.llm.prices import cost_usd
from app.llm.types import LLMMode
from ml.router import data as D
from ml.router.oos import build_oos
from ml.router.schemas import LabeledQuestion, PoolQuestion

PLANNER_MODEL = "claude-haiku-5-5"
# What one planner call costs, from the recorded dev runs' typical plan: the system prompt (the
# catalog and the few-shots) is the bulk of the input. An ESTIMATE, printed before any spend.
EST_OUTPUT_TOKENS = 220
CHARS_PER_TOKEN = 3.5


def estimate(questions: Sequence[PoolQuestion], system: str) -> dict[str, Any]:
    """Tokens and USD (batch price) the job would use for ``questions``, by a chars-per-token
    guess. Printed before a paid run; the real cost is whatever the ledger says afterwards."""
    per_request = [int((len(system) + len(q.question)) / CHARS_PER_TOKEN) for q in questions]
    in_tokens = sum(per_request)
    out_tokens = EST_OUTPUT_TOKENS * len(questions)
    # priced one request at a time: the long-prompt tier of a model applies to a request, and a
    # plan request is a few thousand tokens, not the job's total
    usd = sum(
        (cost_usd(PLANNER_MODEL, n, 0, 0, EST_OUTPUT_TOKENS, batch=True) for n in per_request),
        Decimal(0),
    )
    return {
        "n": len(questions),
        "input_tokens": in_tokens,
        "output_tokens": out_tokens,
        "usd_batch_estimate": str(usd.quantize(Decimal("0.01"))),
        "basis": f"{CHARS_PER_TOKEN} chars per token; {EST_OUTPUT_TOKENS} output tokens a plan; "
        "the system prompt is not cached across batch requests",
    }


def label_all(
    client: LLMClient, questions: Sequence[PoolQuestion], *, max_rounds: int = 6
) -> tuple[list[LabeledQuestion], dict[str, str]]:
    """Plan every question and keep its intent. In batch mode this runs in rounds: misses are
    queued, ``run_pending_batch`` submits and collects them, the rest is read from cassettes.
    Returns the labelled rows and ``{id: reason}`` for the questions that could not be labelled."""
    system = build_system_prompt()
    done: dict[str, LabeledQuestion] = {}
    failed: dict[str, str] = {}
    todo = list(questions)
    for _ in range(max_rounds):
        pending: list[PoolQuestion] = []
        for q in todo:
            try:
                plan, _ = plan_question(q.question, client, system=system)  # type: ignore[arg-type]
            except BatchPending:
                pending.append(q)
                continue
            except BatchGaveUp as err:
                failed[q.id] = f"batch gave up: {err.args[0] if err.args else err}"
                continue
            done[q.id] = LabeledQuestion(
                id=q.id,
                question=q.question,
                source=q.source,
                label=plan.intent,
                planner_intent=plan.intent,
                planner_model=client.resolve("planner"),
                group=D.group_of(q.question, q.source, plan.intent),
            )
        if not pending:
            break
        client.run_pending_batch()
        todo = pending
    for q in todo:
        if q.id not in done and q.id not in failed:
            failed[q.id] = "still pending after the last round"
    return [done[q.id] for q in questions if q.id in done], failed


def load_existing(path: Path) -> dict[str, LabeledQuestion]:
    if not path.exists():
        return {}
    return {r.id: r for r in D.load_labeled(path)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pool", type=Path, default=D.POOL_PATH)
    ap.add_argument("--oos", type=Path, default=D.OOS_PATH)
    ap.add_argument("--out", type=Path, default=D.LABELS_PATH)
    ap.add_argument("--mode", default="batch", choices=[m.value for m in LLMMode])
    ap.add_argument("--cassettes", type=Path, default=Path("eval/cassettes"))
    ap.add_argument("--confirm-spend", action="store_true")
    ap.add_argument("--limit", type=int, default=None, help="label only the first N (a trial)")
    args = ap.parse_args(argv)

    forbidden = D.forbidden_questions()
    if not args.pool.exists():
        print(
            f"{args.pool} does not exist: generate it first (the analyst_v2 generator writes the "
            "router pool; Sprint B step 4)."
        )
        return 2
    pool = D.load_pool(args.pool)
    if not args.oos.exists():
        args.oos.parent.mkdir(parents=True, exist_ok=True)
        oos = build_oos(forbidden)
        args.oos.write_text("".join(r.model_dump_json() + "\n" for r in oos))
        print(f"wrote {len(oos)} out-of-scope draws -> {args.oos}")
    questions = pool + D.load_pool(args.oos)
    D.assert_disjoint(questions, forbidden)

    existing = load_existing(args.out)
    todo = [q for q in questions if q.id not in existing]
    if args.limit is not None:
        todo = todo[: args.limit]
    est = estimate(todo, build_system_prompt())
    print(f"{len(existing)} already labelled; {len(todo)} to label")
    print(json.dumps(est, indent=2))
    paid = LLMMode(args.mode) in (LLMMode.live, LLMMode.record, LLMMode.batch)
    if paid and todo and not args.confirm_spend:
        print("estimate printed, nothing spent: rerun with --confirm-spend to run it")
        return 0
    if not todo:
        return 0
    client = LLMClient(mode=LLMMode(args.mode), cassette_dir=args.cassettes)
    rows, failed = label_all(client, todo)
    merged = {**existing, **{r.id: r for r in rows}}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.out.with_suffix(".jsonl.tmp")
    tmp.write_text(
        "".join(merged[q.id].model_dump_json() + "\n" for q in questions if q.id in merged)
    )
    tmp.replace(args.out)
    print(f"wrote {len(merged)} labels -> {args.out}; {len(failed)} could not be labelled")
    for qid, why in list(failed.items())[:10]:
        print(f"  {qid}: {why}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
