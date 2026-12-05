"""Re-score OLD results files under the equal rules of ADR-051 (06_plan.md step 1B).

    uv run python -m eval.rejudge --results eval/results/<run>.json --mode batch

Every run since ADR-051 applies the new rule itself (``eval.run``); this module exists only for
the files recorded before it, where a refusal object scored zero. For each FinanceBench row that
carries a refusal object **and** some answer text beyond the refusal's own reason (an answer with
claims and a refusal), the stored ``answer_markdown`` goes to the correctness judge on its
content. Every other row keeps its recorded flag.

What an old file cannot give, and this module does not guess:
- Numeric rows: a results file stores neither claims nor values, so a numeric row cannot be
  re-scored. The output says so (``numeric_rescore``) instead of reporting a number.
- Claims: files before ADR-051 do not store ``n_claims``. "Has claims" is read as "has a refusal
  object and answer text that is not the refusal's reason" (the engine writes a templated refusal
  as its own reason). The reading over-includes at worst: the judge labels a pure refusal
  ``refused`` and the row stays as it was. Files that do store ``n_claims`` are read exactly.

The output is ``eval/results/rejudge/<source run id>.json`` (a subdirectory: ``eval.report``
reads only top-level results files). It is not a results file.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.llm.client import BatchGaveUp, BatchPending, LLMClient, LLMResponseError
from app.llm.types import LLMMode
from eval.judges import correctness
from eval.run import COMPOSERS, MAX_BATCH_ROUNDS, _with_ci, rates_from_states
from eval.systems import AccountingLLM

FINANCEBENCH = "financebench"


@dataclass(frozen=True)
class Candidate:
    id: str
    question: str
    gold_answer: str
    answer_markdown: str
    old_label: str | None


def has_claims(row: dict[str, Any]) -> bool:
    """Whether the recorded answer made a claim (see the module docstring for the old files)."""
    if "n_claims" in row:
        return int(row["n_claims"]) > 0
    text = (row.get("answer_markdown") or "").strip()
    if not text:
        return False
    refusal = row.get("refusal")
    if refusal is None:
        return True  # an answer with no refusal object has claims (or the run flagged it)
    return text != str(refusal.get("reason", "")).strip()


def candidates(doc: dict[str, Any]) -> list[Candidate]:
    """FinanceBench rows that carry a refusal object and made at least one claim."""
    out = []
    for row in doc["per_question"]:
        if row.get("set") != FINANCEBENCH or not row.get("refusal") or row.get("error"):
            continue
        if has_claims(row):
            out.append(
                Candidate(
                    id=row["id"],
                    question=row.get("question", ""),
                    gold_answer=row.get("gold_answer", ""),
                    answer_markdown=row.get("answer_markdown", ""),
                    old_label=row.get("judge_label"),
                )
            )
    return out


def rescored_rows(doc: dict[str, Any], verdicts: dict[str, str]) -> list[dict[str, Any]]:
    """Every FinanceBench row with its old and new flag and state. ``verdicts``: candidate id ->
    the judge's new label. A row keeps its old flag unless it is a candidate."""
    rows = []
    for r in doc["per_question"]:
        if r.get("set") != FINANCEBENCH:
            continue
        old = r.get("correct")
        new, state = old, None
        if r["id"] in verdicts:
            label = verdicts[r["id"]]
            new = label == "correct"
            # it has claims, so it is judged on content; a judge that finds it states nothing
            # relevant ("refused") leaves it what it was: an abstention
            state = "correct" if new else "abstained" if label == "refused" else "wrong"
        elif r.get("error") or not has_claims(r):
            state = "abstained"
        elif new is not None:
            state = "correct" if new else "wrong"
        if "judge_error" in r or "scoring_error" in r:
            state = None
        rows.append({"id": r["id"], "old_correct": old, "new_correct": new, "state": state})
    return rows


def summarize(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    old, old_ci, n_old = _with_ci([r["old_correct"] for r in rows])
    new, new_ci, n_new = _with_ci([r["new_correct"] for r in rows])
    return {
        "n": len(rows),
        "accuracy_old": old,
        "accuracy_old_ci95": old_ci,
        "accuracy_old_n": n_old,
        "accuracy_new": new,
        "accuracy_new_ci95": new_ci,
        "accuracy_new_n": n_new,
        **rates_from_states([r["state"] for r in rows]),
    }


def run_judge(
    items: Sequence[Candidate], judge: AccountingLLM, client: LLMClient
) -> tuple[dict[str, str], dict[str, str]]:
    """(id -> label, id -> error). Batch mode runs in rounds, as ``eval.run`` does."""
    verdicts: dict[str, str] = {}
    errors: dict[str, str] = {}
    todo = list(items)
    for round_no in range(1, MAX_BATCH_ROUNDS + 1):
        pending: list[Candidate] = []
        for c in todo:
            try:
                verdict, _ = correctness.judge_markdown(
                    judge,
                    c.question,
                    c.gold_answer,
                    c.answer_markdown,  # type: ignore[arg-type]
                )
                verdicts[c.id] = verdict.label
            except BatchPending:
                pending.append(c)
            except (LLMResponseError, BatchGaveUp) as err:
                errors[c.id] = f"{type(err).__name__}: {err}"
        if not pending:
            return verdicts, errors
        if client.mode is not LLMMode.batch:
            raise RuntimeError("BatchPending outside batch mode")
        if round_no == MAX_BATCH_ROUNDS:
            break
        client.run_pending_batch()
        todo = pending
    for c in pending:
        errors[c.id] = "batch rounds exhausted"
    return verdicts, errors


def build_output(
    doc: dict[str, Any],
    source: Path,
    found: Sequence[Candidate],
    verdicts: dict[str, str],
    errors: dict[str, str],
    judge_model: str | None,
    cost_usd: Decimal,
) -> dict[str, Any]:
    ok = {k: v for k, v in verdicts.items() if k not in errors}
    rows = rescored_rows(doc, ok)
    for r in rows:
        r["judge_error"] = errors.get(r["id"])
        if r["judge_error"]:  # unscored under the new rule: excluded from every rate
            r["new_correct"], r["state"] = None, None
    changed = [r["id"] for r in rows if r["id"] in ok and r["old_correct"] != r["new_correct"]]
    numeric = [r for r in doc["per_question"] if r.get("set") == "numeric" and r.get("refusal")]
    return {
        "source_run_id": doc["run_id"],
        "source_file": str(source),
        "judge": judge_model,
        "rubric_version": correctness.RUBRIC_VERSION,
        "n_candidates": len(found),
        "n_judge_errors": len(errors),
        "changed_ids": changed,
        "cost_usd": str(cost_usd),
        "sets": {FINANCEBENCH: summarize(rows)},
        "rows": rows,
        "numeric_rescore": (
            "NOT MEASURED: a results file stores neither claims nor values, so numeric rows "
            f"cannot be re-scored; {len(numeric)} numeric rows carry a refusal object"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Re-score an old results file under ADR-051.")
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("eval/results/rejudge"))
    ap.add_argument("--mode", default="replay", choices=[m.value for m in LLMMode])
    ap.add_argument("--cassettes", type=Path, default=Path("eval/cassettes"))
    ap.add_argument(
        "--estimate", action="store_true", help="print the candidate count and input size, no calls"
    )
    args = ap.parse_args(argv)
    doc = json.loads(args.results.read_text())
    found = candidates(doc)
    chars = sum(len(c.question) + len(c.gold_answer) + len(c.answer_markdown) for c in found)
    print(
        f"{len(found)} FinanceBench rows carry a refusal object and an answer; "
        f"about {chars // 4 + len(found) * 400} input tokens (chars/4 plus the rubric)"
    )
    if args.estimate:
        return 0
    if args.mode == "stub":
        raise SystemExit("--mode stub produces fake verdicts; no file is written")
    client = LLMClient(
        mode=LLMMode(args.mode),
        cassette_dir=args.cassettes,
        registry={"composer": COMPOSERS["haiku"]},
    )
    judge = AccountingLLM(client)
    verdicts, errors = run_judge(found, judge, client)
    cost = sum((u.cost_usd for u in judge.ledger), Decimal(0)) + client.failed_usage_usd
    out = build_output(doc, args.results, found, verdicts, errors, client.resolve("judge"), cost)
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"{doc['run_id']}.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    s = out["sets"][FINANCEBENCH]
    print(f"wrote {path}: accuracy {s['accuracy_old']} -> {s['accuracy_new']}, cost ${cost:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
