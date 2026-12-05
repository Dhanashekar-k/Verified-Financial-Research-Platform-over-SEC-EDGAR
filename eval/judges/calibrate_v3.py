"""Sprint B step: run correctness rubric v3 on the calibration items and list what to relabel.

    uv run python -m eval.judges.calibrate_v3 --estimate               # no calls
    uv run python -m eval.judges.calibrate_v3 --mode batch             # PAID, Sprint B only
    uv run python -m eval.judges.calibrate_v3 --mode replay            # $0, cassettes only

Why. ADR-051 (rubric v3) changed one rule: an answer that states the key fact and also says
something is missing is judged on what it states, where v2 called it "refused". Shekar's labels in
``eval/judges/calibration.jsonl`` were made against v2 answers, so the judge-versus-human kappa
(``eval/judges/kappa.json``, 0.6456 at n=46 under ``correctness-v2``) is not a measure of v3.

What this does, in order:
1. Runs the v3 correctness judge on every item of ``calibration.jsonl`` (the stored
   ``answer_markdown``; the file keeps no claims, so every answered item is judged on its text).
2. Computes Cohen's kappa of the v3 judge against the **existing** human labels and writes it to a
   draft file. It does not touch ``kappa.json``: that file is rewritten by
   ``python -m eval.judges.calibrate kappa --judge <v3 output> --allow-n`` once the labels are
   settled, and the command is printed at the end.
3. Writes the items **whose human label the rubric change could alter** to a blind relabel sheet:
   an answer that carries a refusal (a refusal object, or prose that says it cannot, does not,
   or has no information) **and** states something (claims). Under v2 such an answer was
   "refused"; under v3 it is "correct" or "incorrect" on what it states. The sheet shows the
   question, the gold, the answer and the current label, never a judge output (labelling stays
   blind). A second file lists every item where the v3 judge label differs from the v2 judge label
   recorded in the baseline results file, with both reasons, for reading after relabelling.

Writes only under ``eval/judges/drafts/``. It refuses to write ``calibration.jsonl`` or
``kappa.json``; gold is Shekar's to relabel and promote.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from eval.judges.calibrate import (
    KAPPA_PATH,
    LABELS,
    LABELS_PATH,
    cohen_kappa,
    paired_labels,
)

DRAFTS = Path("eval/judges/drafts")
JUDGE_OUT = DRAFTS / "calibration_v3_judge.jsonl"
KAPPA_OUT = DRAFTS / "calibration_v3_kappa.json"
RELABEL_OUT = DRAFTS / "calibration_v3_relabel.md"
CHANGES_OUT = DRAFTS / "calibration_v3_changes.md"
RESULTS_DIR = Path("eval/results")

# Prose that says part of the answer is missing, unknown or not in the filings.
_LIMIT = re.compile(
    r"\b(?:cannot|can't|can not|unable to|not able to|"
    r"(?:do|does|did)\s+not\s+(?:state|say|provide|specify|disclose|contain|include|confirm|"
    r"identify|mention|name|give|show|break\s+out|report|list|describe|indicate)|"
    r"(?:is|are|was|were)\s+not\s+(?:disclosed|stated|specified|provided|available|given|"
    r"reported|found|included|in\s+the)|not\s+(?:disclosed|specified|provided)|"
    r"no\s+(?:information|data|mention|disclosure|explicit)|"
    r"insufficient|not\s+enough\s+information|(?:passages|filings|excerpts)\s+do\s+not)\b",
    re.IGNORECASE,
)
MIN_STATED_WORDS = 15  # beyond a bare "not in the filings", the answer says something


@dataclass(frozen=True)
class Item:
    id: str
    question: str
    gold_answer: str
    answer_markdown: str
    human_label: str
    refusal: dict[str, Any] | None


def load_items(path: Path) -> list[Item]:
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    items = [
        Item(
            str(r["id"]),
            r.get("question", ""),
            r.get("gold_answer", ""),
            r.get("answer_markdown") or "",
            str(r.get("human_label", "")).strip(),
            r.get("refusal"),
        )
        for r in rows
    ]
    bad = sorted({i.human_label for i in items} - set(LABELS))
    if bad:
        raise ValueError(f"{path}: human labels outside {LABELS}: {bad}")
    return items


def why_label_could_change(item: Item) -> list[str]:
    """Reasons the v2 -> v3 change could alter this item's label; empty when none applies.

    The rule that changed concerns an answer that BOTH declines/limits itself AND states
    something. A refusal object with the answer text beyond its own reason, or prose limits in
    an answer that still has substance. A bare refusal or a plain answer cannot change."""
    text = item.answer_markdown.strip()
    reasons: list[str] = []
    if item.refusal:
        reason = str(item.refusal.get("reason", "")).strip()
        if text and text != reason:
            reasons.append("a refusal object, and answer text beyond its reason")
    limits = _LIMIT.findall(text)
    if limits and len(text.split()) >= MIN_STATED_WORDS:
        reasons.append(
            f"prose that says something is missing or not stated ({limits[0]!r}), "
            "and the answer still states content"
        )
    return reasons


def relabel_candidates(items: Sequence[Item]) -> list[tuple[Item, list[str]]]:
    return [(i, r) for i in items if (r := why_label_could_change(i))]


def relabel_sheet(found: Sequence[tuple[Item, list[str]]], n_total: int) -> str:
    lines = [
        "# Calibration relabel sheet for rubric v3 (BLIND: no judge output is shown)",
        "",
        f"{len(found)} of {n_total} calibration items carry a refusal (an object, or prose that "
        "says something is missing) and also state something. Rubric v2 called such an answer "
        '"refused" even when it stated the key fact; v3 judges what it states ("correct" or '
        '"incorrect"). For each item decide the label **under v3**: `correct` if it states '
        "the gold answer's key fact(s) (and nothing else is wrong), `incorrect` if it states "
        "something else or a wrong value, `refused` only if it states none of the gold's key "
        "facts. Leave `New label` as the current label if it still holds.",
        "",
        "Edit nothing in `eval/judges/calibration.jsonl` by hand: save your labels back through "
        "`make label-calibration` and promote them as before.",
        "",
    ]
    for n, (item, reasons) in enumerate(found, start=1):
        lines += [
            f"## {n}. {item.id}",
            "",
            f"- **Why flagged:** {'; '.join(reasons)}",
            f"- **Question:** {item.question}",
            f"- **Gold:** {item.gold_answer}",
            f"- **Answer:** {item.answer_markdown}",
            f"- **Refusal object:** {json.dumps(item.refusal)}",
            f"- **Current human label:** {item.human_label}",
            f"- **New label:** {item.human_label}",
            "",
        ]
    if not found:
        lines.append("No item can be altered by the rubric change.")
    return "\n".join(lines) + "\n"


def v2_judge_labels(results_path: Path | None) -> dict[str, tuple[str, str]]:
    """id -> (label, reason) from the results file the v2 kappa was computed on."""
    if results_path is None or not results_path.exists():
        return {}
    doc = json.loads(results_path.read_text())
    return {
        str(r["id"]): (str(r["judge_label"]), str(r.get("judge_reason", "")))
        for r in doc["per_question"]
        if r.get("judge_label") is not None
    }


def default_v2_results() -> Path | None:
    """The results file named in ``kappa.json`` (the run v2's kappa was measured on)."""
    if not KAPPA_PATH.exists():
        return None
    run_id = json.loads(KAPPA_PATH.read_text()).get("results_run_id")
    return RESULTS_DIR / f"{run_id}.json" if run_id else None


def changes_report(
    items: Sequence[Item],
    v3: dict[str, tuple[str, str]],
    v2: dict[str, tuple[str, str]],
) -> str:
    lines = ["# Judge label changes, rubric v2 to v3", ""]
    if not v2:
        lines += ["NOT MEASURED: no v2 judge labels were found (pass `--v2-results`).", ""]
        return "\n".join(lines) + "\n"
    changed = [i for i in items if i.id in v2 and i.id in v3 and v2[i.id][0] != v3[i.id][0]]
    lines += [f"{len(changed)} of {len(items)} items changed judge label.", ""]
    for item in changed:
        lines += [
            f"## {item.id}: v2 `{v2[item.id][0]}` -> v3 `{v3[item.id][0]}` "
            f"(human `{item.human_label}`)",
            "",
            f"- **v2 reason:** {v2[item.id][1]}",
            f"- **v3 reason:** {v3[item.id][1]}",
            f"- **Answer:** {item.answer_markdown}",
            "",
        ]
    return "\n".join(lines) + "\n"


JudgeFn = Callable[[Sequence[Item]], tuple[dict[str, tuple[str, str]], dict[str, str], Decimal]]


def live_judge(mode: str, cassettes: Path) -> tuple[JudgeFn, Callable[[], str]]:
    """The v3 correctness judge over the items, in the harness's batch rounds. Returns
    ``(fn, model name)``; ``fn`` gives (id -> (label, reason), id -> error, cost)."""
    from app.llm.client import BatchGaveUp, BatchPending, LLMClient, LLMResponseError
    from app.llm.types import LLMMode
    from eval.judges import correctness
    from eval.run import MAX_BATCH_ROUNDS
    from eval.systems import AccountingLLM

    client = LLMClient(mode=LLMMode(mode), cassette_dir=cassettes)
    judge = AccountingLLM(client)

    def run(items: Sequence[Item]) -> tuple[dict[str, tuple[str, str]], dict[str, str], Decimal]:
        verdicts: dict[str, tuple[str, str]] = {}
        errors: dict[str, str] = {}
        todo = list(items)
        for round_no in range(1, MAX_BATCH_ROUNDS + 1):
            pending: list[Item] = []
            for i in todo:
                try:
                    v, _ = correctness.judge_markdown(
                        judge,  # type: ignore[arg-type]
                        i.question,
                        i.gold_answer,
                        i.answer_markdown,
                    )
                    verdicts[i.id] = (v.label, v.reason)
                except BatchPending:
                    pending.append(i)
                except (LLMResponseError, BatchGaveUp) as err:
                    errors[i.id] = f"{type(err).__name__}: {err}"
            if not pending:
                break
            if client.mode is not LLMMode.batch:
                raise RuntimeError("BatchPending outside batch mode")
            if round_no == MAX_BATCH_ROUNDS:
                errors.update({i.id: "batch rounds exhausted" for i in pending})
                break
            client.run_pending_batch()
            todo = pending
        cost = sum((u.cost_usd for u in judge.ledger), Decimal(0)) + client.failed_usage_usd
        return verdicts, errors, cost

    return run, lambda: client.resolve("judge")


def judge_items(
    items: Sequence[Item], judge: JudgeFn
) -> tuple[dict[str, tuple[str, str]], dict[str, str], Decimal]:
    verdicts, errors, cost = judge(items)
    missing = sorted(i.id for i in items if i.id not in verdicts and i.id not in errors)
    if missing:
        raise ValueError(f"the judge returned nothing for {missing[:5]}")
    return verdicts, errors, cost


def kappa_record(
    items: Sequence[Item],
    verdicts: dict[str, tuple[str, str]],
    errors: dict[str, str],
    labels_path: Path,
    judge_model: str | None,
    cost: Decimal,
    found: Sequence[tuple[Item, list[str]]],
) -> dict[str, Any]:
    from eval.judges.correctness import RUBRIC_VERSION

    scored = [i for i in items if i.id in verdicts and i.id not in errors]
    human_rows = [{"id": i.id, "human_label": i.human_label} for i in scored]
    judge_rows = [{"id": i.id, "label": verdicts[i.id][0]} for i in scored]
    _, human, judge = paired_labels(human_rows, judge_rows)
    kappa = cohen_kappa(human, judge) if scored else None
    flagged = {i.id for i, _ in found}
    sub_h = [h for i, h in zip(scored, human, strict=True) if i.id in flagged]
    sub_j = [j for i, j in zip(scored, judge, strict=True) if i.id in flagged]
    old = json.loads(KAPPA_PATH.read_text()) if KAPPA_PATH.exists() else {}
    return {
        "status": "DRAFT: against the labels made under rubric v2; relabel, then recompute",
        "kappa_v3_on_existing_labels": kappa,
        "n": len(scored),
        "agreement": sum(h == j for h, j in zip(human, judge, strict=True)),
        "judge_errors": errors,
        "rubric_version": RUBRIC_VERSION,
        "judge_model": judge_model,
        "labels_sha256": hashlib.sha256(labels_path.read_bytes()).hexdigest(),
        "relabel_candidates": sorted(flagged),
        "agreement_on_relabel_candidates": (
            f"{sum(h == j for h, j in zip(sub_h, sub_j, strict=True))}/{len(sub_h)}"
        ),
        "kappa_v2_recorded": {
            "kappa": old.get("kappa"),
            "n": old.get("n"),
            "rubric_version": old.get("rubric_version"),
            "results_run_id": old.get("results_run_id"),
        },
        "cost_usd": str(cost),
        "computed_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }


def _under_drafts(path: Path) -> Path:
    resolved = path.resolve()
    if resolved in {LABELS_PATH.resolve(), KAPPA_PATH.resolve()}:
        raise ValueError(f"refusing to write {path}: gold and the recorded kappa are not drafts")
    if DRAFTS.resolve() not in resolved.parents:
        raise ValueError(f"refusing to write {path}: outputs go under {DRAFTS}/")
    return path


def write_outputs(
    items: Sequence[Item],
    verdicts: dict[str, tuple[str, str]],
    errors: dict[str, str],
    record: dict[str, Any],
    found: Sequence[tuple[Item, list[str]]],
    v2: dict[str, tuple[str, str]],
    *,
    judge_out: Path = JUDGE_OUT,
    kappa_out: Path = KAPPA_OUT,
    relabel_out: Path = RELABEL_OUT,
    changes_out: Path = CHANGES_OUT,
) -> None:
    for p in (judge_out, kappa_out, relabel_out, changes_out):
        _under_drafts(p)
        p.parent.mkdir(parents=True, exist_ok=True)
    judge_out.write_text(
        "".join(
            json.dumps({"id": i.id, "label": verdicts[i.id][0], "reason": verdicts[i.id][1]}) + "\n"
            for i in items
            if i.id in verdicts and i.id not in errors
        )
    )
    kappa_out.write_text(json.dumps(record, indent=2) + "\n")
    relabel_out.write_text(relabel_sheet(found, len(items)))
    changes_out.write_text(changes_report(items, verdicts, v2))


def estimate(items: Sequence[Item]) -> str:
    chars = sum(len(i.question) + len(i.gold_answer) + len(i.answer_markdown) for i in items)
    return (
        f"{len(items)} items; about {chars // 4 + len(items) * 400} input tokens "
        "(chars/4 plus the rubric). Dollars NOT MEASURED until a run."
    )


def main(argv: Sequence[str] | None = None, *, judge: JudgeFn | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m eval.judges.calibrate_v3")
    ap.add_argument("--labels", type=Path, default=LABELS_PATH, help="read only")
    ap.add_argument("--v2-results", type=Path, default=None, help="default: from kappa.json")
    ap.add_argument("--mode", default="replay", choices=["live", "record", "replay", "batch"])
    ap.add_argument("--cassettes", type=Path, default=Path("eval/cassettes"))
    ap.add_argument("--estimate", action="store_true", help="count the work, make no call")
    args = ap.parse_args(argv)

    items = load_items(args.labels)
    found = relabel_candidates(items)
    print(estimate(items))
    print(f"{len(found)} items carry a refusal and claims: their labels could change under v3")
    if args.estimate:
        return 0
    model = "injected"
    if judge is None:
        judge, model_fn = live_judge(args.mode, args.cassettes)
        model = model_fn()
    verdicts, errors, cost = judge_items(items, judge)
    record = kappa_record(items, verdicts, errors, args.labels, model, cost, found)
    v2 = v2_judge_labels(args.v2_results or default_v2_results())
    write_outputs(items, verdicts, errors, record, found, v2)
    k = record["kappa_v3_on_existing_labels"]
    print(
        f"v3 kappa on the existing labels: {'undefined' if k is None else f'{k:.4f}'} "
        f"(n={record['n']}, errors={len(errors)}, cost ${cost:.4f})"
    )
    print(f"wrote {JUDGE_OUT}, {KAPPA_OUT}, {RELABEL_OUT}, {CHANGES_OUT}")
    print(
        f"relabel {RELABEL_OUT.name}, save the labels, then recompute the recorded kappa:\n"
        f"  uv run python -m eval.judges.calibrate kappa --judge {JUDGE_OUT} --allow-n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
