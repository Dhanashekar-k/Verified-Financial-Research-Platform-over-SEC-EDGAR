"""Eval harness: score one system on the gold sets and write ``eval/results/<run_id>.json``.

    uv run python -m eval.run --system baseline|engine|stub --sets numeric,financebench,... \\
        --split dev|test|all --mode replay|live|record|batch|stub --composer sonnet|haiku

Systems are called in-process through ``answer(question, cfg) -> Answer`` (eval.systems), so the
baseline and the engine are scored by the same metric functions (eval.metrics, Shekar's) and
the same judges (eval.judges). Cost comes from accounting: every LLM call's ``Usage`` is
recorded by ``AccountingLLM``, system calls and judge calls separately. Batch mode runs in
rounds: questions whose requests are queued are rerun after each ``run_pending_batch()``.

A metric function that still raises ``NotImplementedError`` leaves the question unscored
(``correct = null``) and its aggregate ``null``; nothing is guessed. Every aggregate carries
n and a 95% bootstrap CI (10,000 resamples, seed 13).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import time
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.engine.answer import Answer, CalcProvenance, ChunkProvenance, ExprProvenance
from app.engine.longctx import NotApplicable
from app.engine.previous import PreviousTurn
from app.engine.router.cascade import parse_router_spec
from app.llm.client import BatchGaveUp, BatchPending, LLMClient, LLMResponseError
from app.llm.types import LLMMode, Usage
from eval import metrics
from eval.analyst_scorers import score_gold, score_row
from eval.judges.narrative import InvalidJudgeOutput
from eval.schemas import (
    ANALYST_DIR,
    ANALYST_FAMILIES,
    SET_FILES,
    AnalystConversation,
    AnalystRow,
    AnalystTurnRow,
    ClaimsResult,
    CostSummary,
    FinanceBenchRow,
    LatencySummary,
    NarrativeRow,
    NumericRow,
    PerQuestion,
    ResultsFile,
    RunConfig,
    SetResult,
    UnanswerableRow,
    conversation_turns,
    load_analyst_family,
    load_set,
)
from eval.splits import check_coverage, ids_for
from eval.stats import bootstrap_ci, percentile
from eval.systems import (
    SYSTEMS,
    AccountingLLM,
    EvalCfg,
    compiled_facts_sink,
    reset_compiled_facts,
    reset_retrieval,
    reset_route,
    reset_verification,
    retrieval_sink,
    route_sink_set,
    verification_sink,
)

COMPOSERS = {"sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}
# The engine's default writer was picked from the dev Pareto (ADR-012). Other systems stay on
# sonnet, which their recorded runs and cassettes used.
SYSTEM_DEFAULT_COMPOSER = {
    "engine": "haiku",
    **dict.fromkeys(("engine_nosql", "engine_nocalc", "engine_nowide", "engine_noscope"), "haiku"),
    # B0 and B1 use the engine's writer so the comparison changes one thing (04_reframe.md)
    "b0": "haiku",
    "b1": "haiku",
}


def default_composer(system: str) -> str:
    return SYSTEM_DEFAULT_COMPOSER.get(system, "sonnet")


DEFAULT_TOP_K = 24
RECORDED_BASELINE_TOP_K = 8  # eval/results/*baseline-0.2.0*: `--system baseline` reproduces them
RECALL_KS = (5, 10, 20)
MAX_BATCH_ROUNDS = 12  # a 3-turn family G conversation needs more than 6 sequential rounds
ANSWERABLE = ("numeric", "financebench", "narrative")
# analyst_v2 (ADR-055). Family G (multi-turn) is run turn by turn (ADR-057) and reported on its
# own; F is judged on abstaining (F1) or correcting (F4), so it is not "answerable".
ABSTAIN_RIGHT = ("F1", "F2", "F3")  # analyst_v2 subtypes where stating no value is correct
ANALYST_RUNNABLE = tuple(f"analyst_{f.lower()}" for f in ANALYST_FAMILIES if f != "G")
ANALYST_ANSWERABLE = tuple(n for n in ANALYST_RUNNABLE if n != "analyst_f")
ANALYST_CONVERSATIONS = ("analyst_g",)  # run turn by turn, never pooled with A to E
ANALYST_ALL = ANALYST_RUNNABLE + ANALYST_CONVERSATIONS


def is_answerable(set_name: str) -> bool:
    return set_name in ANSWERABLE or set_name in ANALYST_ANSWERABLE


def analyst_dir(sets_dir: Path) -> Path:
    """The promoted ``analyst_v2`` set, else its drafts (Sprint B runs on drafts). A promoted set
    is read only if it still matches its CHECKSUMS: gold is never edited to change a score."""
    promoted = sets_dir / ANALYST_DIR
    if not promoted.exists():
        return sets_dir / "drafts" / ANALYST_DIR
    from eval.gen.analyst.checksums import verify

    if problems := verify(promoted):
        raise SystemExit("analyst_v2 does not match its CHECKSUMS: " + "; ".join(problems))
    return promoted


def analyst_source(sets_dir: Path) -> str:
    """``promoted`` or ``drafts``: recorded in the results, so a run on unreviewed drafts cannot
    be mistaken for one on promoted gold."""
    return "promoted" if (sets_dir / ANALYST_DIR).exists() else "drafts"


@dataclass
class Outcome:
    """Everything recorded for one question (becomes a PerQuestion row)."""

    row: BaseModel
    set_name: str
    split: str | None
    answer: Answer | None = None
    error: str | None = None
    latency_ms: int = 0
    retrieved: list[str] | None = field(default_factory=list)  # None: system doesn't retrieve
    system_usage: list[Usage] = field(default_factory=list)
    judge_usage: list[Usage] = field(default_factory=list)
    scores: dict[str, Any] = field(default_factory=dict)
    route: str = "n/a"
    route_source: str | None = None  # "classifier" | "planner" when a learned router ran
    route_conf: float | None = None
    # fact ids the system's compiler returned for this answer; checked, never written out
    compiled_facts: set[int] = field(default_factory=set)
    verification: dict[str, Any] = field(default_factory=dict)  # empty: the verifier didn't run
    # the plan the system built for this question, captured right after it answered (family G
    # hands it to the next turn: the engine keys its diagnostics by question text, which repeats)
    plan: Any = None


def _unimplemented(fn: Callable[..., Any], *args: Any) -> Any:
    """Call a metric; None when Shekar hasn't written it yet."""
    try:
        return fn(*args)
    except NotImplementedError:
        return None


# --- scoring --------------------------------------------------------------------------------


def score(
    outcome: Outcome,
    judge: AccountingLLM | None,
    gold_chunks: dict[str, list[str]],
) -> None:
    """Fill ``outcome.scores``. Judge calls may raise BatchPending (caller retries the round)."""
    try:
        _score(outcome, judge, gold_chunks)
    finally:  # the state and the legacy flag follow whatever the scorers decided, even a failure
        _finish_states(outcome)


def _finish_states(outcome: Outcome) -> None:  # noqa: C901
    """ADR-051: the three-state outcome, and the pre-ADR-051 flag (a refusal object scores zero)
    computed from the same run so both can be reported side by side."""
    ans, s = outcome.answer, outcome.scores
    if "judge_error" in s or "scoring_error" in s:
        return  # unscored: no state, excluded from every rate
    if ans is None and not outcome.error:
        return  # a batch round still pending
    unanswerable = isinstance(outcome.row, UnanswerableRow) or (
        isinstance(outcome.row, AnalystRow) and outcome.row.subtype in ABSTAIN_RIGHT
    )
    if isinstance(outcome.row, NarrativeRow):  # no correct flag: it either made a claim or not
        s["state"] = "abstained" if ans is None or metrics.abstained(ans) else "answered"
    elif isinstance(outcome.row, AnalystRow) and outcome.row.subtype in ABSTAIN_RIGHT:
        # a missing fact, a company outside the corpus, a future period: not stating a value IS
        # the right answer, so (as on `unanswerable`) abstained is the desired state, and a
        # claim that states one is wrong
        stated = s.get("correct") is False
        s["state"] = "wrong" if stated and ans is not None and ans.claims else "abstained"
        if s.get("correct") is None and ans is not None and ans.claims:
            s["state"] = None
    else:
        s["state"] = metrics.outcome_state(ans, s.get("correct"), unanswerable=unanswerable)
    correct = s.get("correct")
    if unanswerable:  # the old rule: only a refusal object counts as declining
        refused = s.get("refused")
        s["correct_legacy"] = None if refused is None else bool(refused)
    elif correct is not None:
        s["correct_legacy"] = bool(correct) and not s.get("refused")


def _score(
    outcome: Outcome,
    judge: AccountingLLM | None,
    gold_chunks: dict[str, list[str]],
) -> None:
    ans, row, s = outcome.answer, outcome.row, outcome.scores
    if ans is None:
        if outcome.error:
            # A system failure counts against the system: incorrect on answerable sets, not a
            # refusal on unanswerable. Dropping it would make failing on hard questions pay.
            s["correct"] = None if isinstance(row, NarrativeRow) else False
            s["refused"] = False
            if isinstance(row, NarrativeRow):
                s["coverage"] = 0.0
        return
    refused = _unimplemented(metrics.refused, ans)
    s["refused"] = refused

    if isinstance(row, UnanswerableRow):
        # the system did not assert an answer: a refusal object, or no claim at all (ADR-051)
        s["correct"] = None if refused is None else bool(refused or metrics.abstained(ans))
        return
    if isinstance(row, NumericRow):
        s["correct"] = _unimplemented(metrics.numeric_correct, ans, row)
    elif isinstance(row, FinanceBenchRow):
        if judge is not None:
            from eval.judges.correctness import judge_correctness

            mark = len(judge.ledger)
            try:
                verdict, _ = judge_correctness(judge, row.question, row.gold_answer, ans)  # type: ignore[arg-type]
            finally:  # a billed judge failure still costs money
                outcome.judge_usage += judge.ledger[mark:]
            s["judge_label"], s["judge_reason"] = verdict.label, verdict.reason
            s["correct"] = _unimplemented(metrics.financebench_correct, verdict.label)
        else:
            s["correct"] = None
        _recall(outcome, gold_chunks.get(row.id, []))
    elif isinstance(row, AnalystRow | AnalystTurnRow):
        _score_analyst(outcome, row, ans, judge)
    elif isinstance(row, NarrativeRow):
        if judge is not None:
            from eval.judges.narrative import judge_narrative

            mark = len(judge.ledger)
            try:
                nverdict, _ = judge_narrative(judge, row.question, row.gold_points, ans)  # type: ignore[arg-type]
            finally:
                outcome.judge_usage += judge.ledger[mark:]
            covered = [False] * len(row.gold_points)
            for p in nverdict.points:  # covered if any entry says so (as NarrativeVerdict does)
                if 0 <= p.index < len(covered):
                    covered[p.index] = covered[p.index] or p.covered
            s["coverage"] = _unimplemented(metrics.narrative_coverage, covered)
            s["contradiction"] = nverdict.contradiction
        s["correct"] = None  # narrative has no single correct flag; coverage is the metric
        _recall(outcome, row.gold_chunk_ids)


def _score_analyst(
    outcome: Outcome, row: AnalystRow | AnalystTurnRow, ans: Answer, judge: AccountingLLM | None
) -> None:
    """analyst_v2 rows (ADR-055): code scores numbers, ranks and abstentions; the correctness
    judge sees F4 (against the generated correction) and E (against the gold points) only."""
    s = outcome.scores
    mark = len(judge.ledger) if judge is not None else 0

    def label(question: str, gold_text: str, answer: Answer) -> str:
        from eval.judges.correctness import judge_correctness

        assert judge is not None
        verdict, _ = judge_correctness(judge, question, gold_text, answer)  # type: ignore[arg-type]
        s["judge_label"], s["judge_reason"] = verdict.label, verdict.reason
        return verdict.label

    try:
        if isinstance(row, AnalystTurnRow):  # each turn against its own gold (ADR-057)
            result = score_gold(row.gold, row.question, ans, label if judge is not None else None)
        else:
            result = score_row(row, ans, label if judge is not None else None)
    finally:  # a billed judge failure still costs money
        if judge is not None:
            outcome.judge_usage += judge.ledger[mark:]
    s["correct"] = result.correct
    s["detail"] = result.detail


def _recall(outcome: Outcome, gold: list[str]) -> None:
    if not gold or outcome.retrieved is None:  # no gold, or a system that doesn't retrieve
        return
    for k in RECALL_KS:
        outcome.scores[f"recall_at_{k}"] = _unimplemented(
            metrics.recall_at_k, outcome.retrieved, gold, k
        )
    if outcome.retrieved:  # the gold page anywhere in what the writer saw
        outcome.scores["recall_in_context"] = _unimplemented(
            metrics.recall_at_k, outcome.retrieved, gold, len(outcome.retrieved)
        )


# --- aggregation ----------------------------------------------------------------------------


def _with_ci(values: Sequence[Any]) -> tuple[float | None, list[float] | None, int]:
    vals = [float(v) for v in values if v is not None]
    if not vals:
        return None, None, 0
    lo, hi = bootstrap_ci(vals)
    return sum(vals) / len(vals), [lo, hi], len(vals)


STATES = ("correct", "wrong", "abstained")


def rates_from_states(states: Sequence[str | None], *, with_correct: bool = True) -> dict[str, Any]:
    """``correct_rate``, ``wrong_rate`` and ``abstain_rate`` with bootstrap CIs over the questions
    that have a state (ADR-051). Without a correct flag (narrative) only ``abstain_rate`` exists
    and the other two are None."""
    have = [s for s in states if s is not None]
    res: dict[str, Any] = {"n_states": len(have)}
    for state, key in zip(STATES, ("correct_rate", "wrong_rate", "abstain_rate"), strict=True):
        if state != "abstained" and not with_correct:
            res[key], res[f"{key}_ci95"] = None, None
            continue
        v, ci, _ = _with_ci([s == state for s in have])
        res[key], res[f"{key}_ci95"] = v, ci
    return res


def state_rates(rows: Sequence[Outcome], *, with_correct: bool = True) -> dict[str, Any]:
    """``rates_from_states`` over outcomes; a question whose judge or scorer failed has none."""
    return rates_from_states(
        [
            o.scores.get("state")
            for o in rows
            if "judge_error" not in o.scores and "scoring_error" not in o.scores
        ],
        with_correct=with_correct,
    )


def conversation_summary(rows: Sequence[Outcome]) -> dict[str, Any]:
    """Family G by conversation (ADR-057): a conversation is correct when every one of its turns
    is, wrong when any is, unscored when a turn has no verdict or was not applicable."""
    by_conv: dict[str, list[Outcome]] = {}
    for o in rows:
        by_conv.setdefault(o.row.conversation_id, []).append(o)  # type: ignore[attr-defined]
    flags: list[bool] = []
    for turns in by_conv.values():
        got = [t.scores.get("correct") for t in turns]
        if (
            "not_applicable" in {k for t in turns for k in t.scores}
            or len(got) != turns[0].row.n_turns
        ):  # type: ignore[attr-defined]
            continue
        if False in got:
            flags.append(False)
        elif None not in got:
            flags.append(True)
    rate, ci, n_scored = _with_ci(flags)
    return {
        "n": len(by_conv),
        "n_scored": n_scored,
        "conversation_correct_rate": rate,
        "conversation_correct_rate_ci95": ci,
    }


def aggregate(outcomes: list[Outcome], kappa: float | None) -> dict[str, Any]:
    by_set: dict[str, list[Outcome]] = {}
    for o in outcomes:
        by_set.setdefault(o.set_name, []).append(o)
    sets: dict[str, Any] = {}
    for name, rows in by_set.items():
        res: dict[str, Any] = {"n": len(rows)}
        if name == "unanswerable":
            rate, ci, n_scored = _with_ci([o.scores.get("refused") for o in rows])
            res.update(refusal_rate=rate, refusal_rate_ci95=ci, n_scored=n_scored)
        elif name == "narrative":
            for key in ("coverage", "contradiction"):
                v, ci, n_scored = _with_ci([o.scores.get(key) for o in rows])
                res.update({key: v, f"{key}_ci95": ci, f"{key}_n": n_scored})
            res["judge"] = "uncalibrated"
        else:
            acc, ci, n_scored = _with_ci([o.scores.get("correct") for o in rows])
            res.update(accuracy=acc, ci95=ci, n_scored=n_scored)
            leg, leg_ci, _ = _with_ci([o.scores.get("correct_legacy") for o in rows])
            res.update(accuracy_legacy=leg, accuracy_legacy_ci95=leg_ci)
            if name == "financebench":
                res["judge_kappa"] = kappa
                rr, rci, _ = _with_ci([o.scores.get("refused") for o in rows])
                res["judge_kappa_source"] = None if kappa is None else "eval/judges/kappa.json"
                res.update(refusal_rate=rr, refusal_rate_ci95=rci)
        res.update(state_rates(rows, with_correct=name != "narrative"))
        v, ci, n_scored = _with_ci([o.scores.get("recall_in_context") for o in rows])
        if n_scored:
            res.update(recall_in_context=v, recall_in_context_ci95=ci, recall_in_context_n=n_scored)
        for k in RECALL_KS:
            v, ci, n_scored = _with_ci([o.scores.get(f"recall_at_{k}") for o in rows])
            if n_scored:
                res.update(
                    {f"recall_at_{k}": v, f"recall_at_{k}_ci95": ci, f"recall_at_{k}_n": n_scored}
                )
        if name in ANALYST_ALL:  # every subtype is reported on its own (05: no hiding)
            res["by_subtype"] = {
                sub: {
                    "n": len(group),
                    "accuracy": _with_ci([o.scores.get("correct") for o in group])[0],
                    **{
                        k: v
                        for k, v in state_rates(group).items()
                        if not k.endswith("_ci95") or k == "correct_rate_ci95"
                    },
                }
                for sub in sorted({o.row.subtype for o in rows})  # type: ignore[attr-defined]
                for group in [[o for o in rows if o.row.subtype == sub]]  # type: ignore[attr-defined]
            }
        if name in ANALYST_CONVERSATIONS:
            res["turn_correct_rate"] = res.get("accuracy")
            res["conversations"] = conversation_summary(rows)
        res["not_applicable"] = sum("not_applicable" in o.scores for o in rows)
        res["errors"] = sum(o.error is not None for o in rows)
        res["judge_errors"] = sum("judge_error" in o.scores for o in rows)
        res["scoring_errors"] = sum("scoring_error" in o.scores for o in rows)
        sets[name] = SetResult.model_validate(res)
    answerable = [o for o in outcomes if is_answerable(o.set_name)]
    fr, _, _ = _with_ci([o.scores.get("refused") for o in answerable])
    sets["answerable_false_refusal"] = fr
    # Pooled rates, each over comparable questions only: the legacy sets that have a correct flag
    # (unanswerable excluded, its desired state differs), and analyst_v2 families A to E.
    legacy = [o for o in answerable if o.set_name in ("numeric", "financebench")]
    if legacy:
        sets["overall"] = SetResult.model_validate({"n": len(legacy), **state_rates(legacy)})
    pooled = [o for o in answerable if o.set_name in ANALYST_ANSWERABLE]
    if pooled:
        sets["overall_analyst"] = SetResult.model_validate(
            {"n": len(pooled), **state_rates(pooled)}
        )
    # n is the number of claims asked about; the unsupported-claim rates need the support judge
    # with chunk text (M6) and stay NOT MEASURED.
    n_claims = sum(len(o.answer.claims) for o in outcomes if o.answer is not None)
    sets["claims"] = ClaimsResult(n=n_claims)
    return sets


MAX_SCORING_ERROR_SHARE = 0.10


def provenance_gaps(
    answer: Answer, *, strict: bool = False, compiled: Collection[int] | None = None
) -> list[str]:
    """Claims whose provenance is present in shape but empty in substance: an `expr` claim with no
    fact ids, a `chunk` claim with no chunk id or a blank quote. 05 section 4.3 gives every claim
    exactly one provenance; DoD M5 asserts that none is missing. ``strict`` (the engine) also
    flags an answer that has prose, no claim and no refusal: nothing in it carries provenance.

    ``compiled``: the fact ids the compiler returned for this answer. When given, every `expr`
    claim may cite only those (an invented id is a gap), and a numeric claim must cite fact ids.
    It checks the ids, not that the expression is one the compiler built."""
    gaps: list[str] = []
    for c in answer.claims:
        p = c.provenance
        if compiled is not None:
            if isinstance(p, ExprProvenance):
                unknown = sorted(set(p.fact_ids) - set(compiled))
                if unknown:
                    gaps.append(f"{c.id}: cites fact ids the compiler did not return: {unknown}")
            elif isinstance(p, CalcProvenance):
                ids = {i.fact_id for i in p.inputs if i.fact_id is not None}
                if unknown := sorted(ids - set(compiled)):
                    gaps.append(
                        f"{c.id}: a calc cites fact ids the compiler did not return: {unknown}"
                    )
                if c.value is None:
                    gaps.append(f"{c.id}: a calc claim code never evaluated")
            elif c.kind != "text":
                gaps.append(f"{c.id}: a numeric claim without fact-id provenance")
        if isinstance(p, ExprProvenance):
            if not p.fact_ids:
                gaps.append(f"{c.id}: expr provenance without fact ids")
        elif isinstance(p, ChunkProvenance) and (not p.chunk_id.strip() or not p.quote.strip()):
            gaps.append(f"{c.id}: chunk provenance without a chunk id or quote")
    if strict and not answer.claims and answer.refusal is None and answer.answer_markdown.strip():
        gaps.append("answer has prose but no claim and no refusal")
    return gaps


def provenance_breaches(outcomes: list[Outcome], *, strict: bool = False) -> dict[str, list[str]]:
    """``{question id: gaps}`` over every answered question (the harness asserts this is empty).
    ``strict`` (the engine) also holds each answer to the fact ids compiled for it; an answer for
    which none were reported may cite none."""
    out: dict[str, list[str]] = {}
    for o in outcomes:
        if o.answer is None:
            continue
        compiled = getattr(o, "compiled_facts", set()) if strict else None
        if gaps := provenance_gaps(o.answer, strict=strict, compiled=compiled):
            out[o.row.id] = gaps  # type: ignore[attr-defined]
    return out


def scoring_error_breaches(
    outcomes: list[Outcome], max_share: float = MAX_SCORING_ERROR_SHARE
) -> dict[str, tuple[int, int]]:
    """Sets where more than ``max_share`` of the questions hit a scoring error (a metric raised
    ValueError): ``{set: (errors, n)}``. A few malformed rows are tolerated and reported; a
    metric that rejects most rows (say a new judge label) makes every aggregate meaningless."""
    n: dict[str, int] = {}
    bad: dict[str, int] = {}
    for o in outcomes:
        n[o.set_name] = n.get(o.set_name, 0) + 1
        bad[o.set_name] = bad.get(o.set_name, 0) + ("scoring_error" in o.scores)
    return {k: (bad[k], n[k]) for k in n if bad[k] > max_share * n[k]}


# --- running --------------------------------------------------------------------------------


def _git_sha() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _load_rows(
    set_names: list[str], split: str, sets_dir: Path, splits_path: Path
) -> list[tuple[str, BaseModel, str | None]]:
    legacy = json.loads(splits_path.read_text()) if splits_path.exists() else None
    a_dir = analyst_dir(sets_dir)
    a_splits_path = a_dir / "splits.json"
    analyst = json.loads(a_splits_path.read_text()) if a_splits_path.exists() else None
    out: list[tuple[str, BaseModel, str | None]] = []
    for name in set_names:
        is_analyst = name in ANALYST_ALL
        splits = analyst if is_analyst else legacy
        keep = ids_for(split, name, splits)
        rows: list[Any] = (
            load_analyst_family(name, a_dir) if is_analyst else load_set(name, sets_dir)
        )
        if splits and name in splits["sets"]:
            check_coverage(name, {r.id for r in rows}, splits)
        for row in rows:
            if keep is None or row.id in keep:
                which = None
                if splits and name in splits["sets"]:
                    which = "dev" if row.id in set(splits["sets"][name]["dev"]) else "test"
                if isinstance(row, AnalystConversation):  # one item per turn, in order (ADR-057)
                    out.extend((name, turn, which) for turn in conversation_turns(row))
                else:
                    out.append((name, row, which))
    return out


def read_ids_file(path: Path) -> list[str]:
    """Question ids from a text file: one per line, blank lines and ``#`` comments ignored."""
    ids = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not ids:
        raise SystemExit(f"--ids-file {path} holds no ids")
    return ids


def filter_by_ids(
    items: list[tuple[str, BaseModel, str | None]], ids: Collection[str]
) -> list[tuple[str, BaseModel, str | None]]:
    """Keep the items whose id is listed. Applied after the sets and the split are loaded, so it
    can only narrow them. A family G conversation is listed by its conversation id and keeps all
    its turns. An id that matches nothing is an error: a smoke run that silently dropped a
    question would still print "all identical"."""
    want = set(ids)
    kept = [
        i
        for i in items
        if i[1].id in want or getattr(i[1], "conversation_id", None) in want  # type: ignore[attr-defined]
    ]
    found = {i[1].id for i in kept} | {
        c for i in kept if (c := getattr(i[1], "conversation_id", None))
    }
    missing = sorted(want - found)
    if missing:
        shown = ", ".join(missing[:10])
        raise SystemExit(f"--ids-file: {len(missing)} id(s) not in the loaded sets/split: {shown}")
    return kept


def sample_items(
    items: list[tuple[str, BaseModel, str | None]], n: int, seed: int
) -> list[tuple[str, BaseModel, str | None]]:
    """A seeded random sample of ``n`` rows per set (all of them when a set has fewer), in the
    original order. The same seed and rows give the same questions on every run. Rows are picked by
    position; the turns of a family G conversation are one unit, so a follow-up is never drawn
    without the turns before it (ADR-057)."""
    out: list[tuple[str, BaseModel, str | None]] = []
    for name in dict.fromkeys(i[0] for i in items):
        positions = [k for k, i in enumerate(items) if i[0] == name]
        unit_of = {
            k: getattr(items[k][1], "conversation_id", k)  # a conversation shares one unit key
            for k in positions
        }
        units = list(dict.fromkeys(unit_of[k] for k in positions))
        chosen = set(random.Random(f"{seed}|{name}").sample(units, min(n, len(units))))
        out += [items[k] for k in positions if unit_of[k] in chosen]
    return out


def previous_turn(before: Outcome) -> PreviousTurn:
    """What a follow-up is given of the turn before it (ADR-057): its question, the plan the
    system built for it (kept on the outcome when it answered) and its answer's text. A turn that
    failed leaves the plan and answer out, so the follow-up is still asked."""
    text = before.answer.answer_markdown if before.answer is not None else None
    return PreviousTurn(question=before.row.question, plan=before.plan, answer=text)  # type: ignore[attr-defined]


def run_questions(
    system: Any,
    cfg: EvalCfg,
    judge: AccountingLLM | None,
    items: list[tuple[str, BaseModel, str | None]],
    gold_chunks: dict[str, list[str]],
    client: LLMClient,
    *,
    batch_rounds: int = MAX_BATCH_ROUNDS,
    log: Callable[[str], None] = print,
) -> tuple[list[Outcome], dict[str, Any]]:
    retrieves = getattr(system, "retrieves", True)
    outcomes = {
        row.id: Outcome(  # type: ignore[attr-defined]
            row=row, set_name=name, split=sp, retrieved=[] if retrieves else None
        )
        for name, row, sp in items
    }
    todo = list(outcomes)
    batches: list[dict[str, Any]] = []
    pending: list[str] = []
    for round_no in range(1, batch_rounds + 1):
        pending = []
        for qid in todo:
            o = outcomes[qid]
            if o.answer is None and o.error is None and "not_applicable" not in o.scores:
                previous = None
                if isinstance(o.row, AnalystTurnRow):
                    if getattr(system, "multi_turn", True) is False:
                        o.scores["not_applicable"] = "a system that holds no conversation"
                    elif o.row.previous_id is not None:
                        before = outcomes[o.row.previous_id]
                        if "not_applicable" in before.scores:
                            o.scores["not_applicable"] = before.scores["not_applicable"]
                        elif before.answer is None and before.error is None:
                            pending.append(qid)  # turn k-1 is still waiting on a batch
                            continue
                        else:
                            previous = previous_turn(before)
                if "not_applicable" in o.scores:
                    continue
                sink, token = retrieval_sink()
                route_sink, route_token = route_sink_set()
                compiled, compiled_token = compiled_facts_sink()
                verified, verified_token = verification_sink()
                mark = len(cfg.llm.ledger)
                start = time.monotonic()
                try:
                    if previous is None:
                        o.answer = system.answer(o.row.question, cfg)  # type: ignore[attr-defined]
                    else:
                        o.answer = system.answer(o.row.question, cfg, previous=previous)
                    o.latency_ms = int((time.monotonic() - start) * 1000)
                    plan_for = getattr(system, "plan_for", None)
                    if isinstance(o.row, AnalystTurnRow) and callable(plan_for):
                        o.plan = plan_for(o.row.question)
                    o.retrieved = list(sink) if getattr(system, "retrieves", True) else None
                    o.compiled_facts = set(compiled)
                    o.verification = dict(verified)
                except BatchPending:
                    pending.append(qid)
                except NotApplicable as err:
                    # not a failure: the system cannot be asked this (B1 over many filings), so
                    # the question is left out of its rates and counted as not applicable
                    o.scores["not_applicable"] = str(err)
                except Exception as err:  # noqa: BLE001
                    # Any system failure (LLM, DB, lookup) is recorded on the question and
                    # counted against the system, not allowed to abort the whole run.
                    o.error = f"{type(err).__name__}: {err}"
                finally:
                    o.system_usage += cfg.llm.ledger[mark:]
                    reset_retrieval(token)
                    reset_compiled_facts(compiled_token)
                    reset_verification(verified_token)
                    o.route = route_sink.get("route", "n/a")
                    o.route_source = route_sink.get("route_source")
                    o.route_conf = route_sink.get("route_conf")
                    reset_route(route_token)
                if qid in pending:
                    continue  # errored answers still go to score(), which marks them
            try:
                score(o, judge, gold_chunks)
            except BatchPending:
                o.scores.clear()
                pending.append(qid)
            except (LLMResponseError, BatchGaveUp, InvalidJudgeOutput) as err:
                # billed judge failures are already on the ledger (sliced in score's finally)
                o.scores["judge_error"] = f"{type(err).__name__}: {err}"
            except (ValueError, ArithmeticError) as err:
                # A metric rejected this row (e.g. narrative_coverage on a row with no gold
                # points). Unscored and recorded; one bad row must not abort a paid run.
                # ArithmeticError: decimal.Overflow on a huge model-emitted exponent, say.
                # After the judge errors above: InvalidJudgeOutput is a ValueError.
                o.scores["scoring_error"] = f"{type(err).__name__}: {err}"
        if not pending:
            break
        if client.mode is not LLMMode.batch:
            raise RuntimeError("BatchPending outside batch mode")
        if round_no == batch_rounds:
            break  # submitting now would pay for results no round is left to use
        log(f"round {round_no}: {len(pending)} questions waiting on {client.pending} requests")
        report = client.run_pending_batch()
        batches.append(
            {
                "batch_id": report.batch_id,
                "submitted": report.submitted,
                "succeeded": report.succeeded,
                "failed": len(report.failed),
            }
        )
        todo = pending
    for qid in pending:
        o = outcomes[qid]
        if o.answer is None:
            o.error = o.error or "batch rounds exhausted"
        else:
            o.scores["judge_error"] = "batch rounds exhausted"
    return list(outcomes.values()), {"batches": batches}


def build_results(
    outcomes: list[Outcome],
    config: RunConfig,
    corpus_version: int | None,
    kappa: float | None,
    failed_usage_usd: Decimal,
) -> ResultsFile:
    per_q: list[PerQuestion] = []
    for o in outcomes:
        cost = sum((u.cost_usd for u in o.system_usage + o.judge_usage), Decimal(0))
        ans = o.answer
        extra: dict[str, Any] = {
            "split": o.split,
            "question": o.row.question,  # type: ignore[attr-defined]
            "system_cost_usd": str(sum((u.cost_usd for u in o.system_usage), Decimal(0))),
            "judge_cost_usd": str(sum((u.cost_usd for u in o.judge_usage), Decimal(0))),
            "input_tokens": sum(u.input_tokens for u in o.system_usage),
            "output_tokens": sum(u.output_tokens for u in o.system_usage),
            "retrieved_top20": None if o.retrieved is None else o.retrieved[:20],
            # every id the writer was shown, search ranks first then wide-context statements, so
            # recall at the depth actually used exists (ADR-053)
            "shown_chunk_ids": None if o.retrieved is None else o.retrieved,
            "error": o.error,
            **{k: v for k, v in o.scores.items() if k != "correct"},
        }
        if o.verification:
            extra["verification"] = o.verification
        if o.route_source is not None:  # a learned router ran (ADR-074)
            extra["route_source"] = o.route_source
            extra["route_conf"] = o.route_conf
        if isinstance(o.row, FinanceBenchRow):
            extra["gold_answer"] = o.row.gold_answer
        if ans is not None:
            extra["answer_markdown"] = ans.answer_markdown
            extra["n_claims"] = len(ans.claims)
            extra["caveats"] = list(ans.caveats)
            extra["refusal"] = ans.refusal.model_dump() if ans.refusal else None
        per_q.append(
            PerQuestion(
                id=o.row.id,  # type: ignore[attr-defined]
                set=o.set_name,
                correct=o.scores.get("correct"),
                route=o.route,
                cost_usd=cost,
                latency_ms=o.latency_ms,
                **extra,
            )
        )
    total = sum((p.cost_usd for p in per_q), Decimal(0)) + failed_usage_usd
    lat = [o.latency_ms for o in outcomes if o.answer is not None]
    measured = config.mode in ("live", "record") and lat
    utc = datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ")
    short = {v: k for k, v in COMPOSERS.items()}.get(config.composer, config.composer)
    return ResultsFile(
        run_id=f"{utc}_{config.system}-{config.system_version}_{short}"
        + ("_verifier" if config.verifier == "on" else ""),
        git_sha=_git_sha(),
        corpus_version=corpus_version,
        config=config,
        sets=aggregate(outcomes, kappa),
        latency_ms=LatencySummary(
            p50=percentile(lat, 50) if measured else None,
            p95=percentile(lat, 95) if measured else None,
        ),
        cost=CostSummary(
            total_usd=total, per_question_usd=total / len(per_q) if per_q else Decimal(0)
        ),
        per_question=per_q,
    )


def _read_live_corpus_version(dsn: str) -> int | None:
    """``corpus_state.live_version`` from the serving DB (read-only session). Retrieval goes
    through the ``chunks`` view, which follows this value, so it is the version a run used."""
    import psycopg

    with psycopg.connect(
        dsn, autocommit=True, options="-c default_transaction_read_only=on"
    ) as conn:
        # the table does not exist before the first swap
        if conn.execute("SELECT to_regclass('corpus_state')").fetchone() == (None,):
            return None
        row = conn.execute("SELECT live_version FROM corpus_state").fetchone()
    return None if row is None else int(row[0])


def resolve_corpus_version(system: object, dsn: str | None, explicit: int | None) -> int | None:
    """The corpus version to record in the results file.

    A system that reads the corpus (``reads_corpus``) is stamped with the live version from the
    DB. An explicit ``--corpus-version`` is accepted only when it equals the live one: retrieval
    cannot be pointed at another version, so a different value would mislabel the run. A system
    that reads no corpus (long-context, stub) records ``explicit`` as given, usually None.
    """
    if not getattr(system, "reads_corpus", False):
        return explicit
    if not dsn:
        raise RuntimeError("cannot record corpus_version: no serving DSN (EDGARQA_SERVING_DSN)")
    live = _read_live_corpus_version(dsn)
    if live is None:
        raise RuntimeError("corpus_state is empty: no live corpus version to record")
    if explicit is not None and explicit != live:
        raise SystemExit(
            f"--corpus-version {explicit} but the serving DB's live version is {live}; "
            "retrieval reads the live version, so the run would be mislabeled"
        )
    return live


def corpus_version_drifted(system: object, dsn: str | None, started: int | None) -> int | None:
    """The live version now, when it differs from the one the run started under (a swap or
    rollback mid-run: later questions retrieved from another corpus); else None."""
    if not getattr(system, "reads_corpus", False) or not dsn or started is None:
        return None
    now = _read_live_corpus_version(dsn)
    return None if now == started else now


def _kappa(path: Path, judge_model: str | None, rubric: str) -> float | None:
    """Judge-vs-human kappa written by ``eval.judges.calibrate kappa``, used only when it was
    measured for this run's judge model and correctness rubric version (else None)."""
    if judge_model is None or not path.exists():
        return None
    data = json.loads(path.read_text())
    if data.get("judge_model") != judge_model or data.get("rubric_version") != rubric:
        return None
    value = data.get("kappa")
    return float(value) if value is not None else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Score a system on the eval sets.")
    ap.add_argument("--system", required=True, choices=sorted(SYSTEMS))
    ap.add_argument("--sets", default=",".join(SET_FILES))
    ap.add_argument("--split", default="dev", choices=["dev", "test", "all"])
    ap.add_argument("--mode", default="replay", choices=[m.value for m in LLMMode])
    ap.add_argument(
        "--composer",
        default=None,
        choices=sorted(COMPOSERS),
        help="default: haiku for the engine (ADR-012), sonnet for every other system",
    )
    ap.add_argument("--out", type=Path, default=Path("eval/results"))
    ap.add_argument("--sets-dir", type=Path, default=Path("eval/sets"))
    ap.add_argument("--splits", type=Path, default=Path("eval/sets/splits.json"))
    ap.add_argument(
        "--gold-chunks",
        type=Path,
        default=Path("eval/sets/drafts/financebench_evidence_chunks.json"),
        help="FinanceBench row id -> gold chunk ids (evidence pages) for recall@k",
    )
    ap.add_argument("--ef-search", type=int, default=800, help="HNSW ef_search, pinned (ADR-040)")
    ap.add_argument(
        "--top-k",
        type=int,
        default=None,
        help="chunks to the writer: 24 (ADR-053), except 8 for the recorded `baseline` system",
    )
    ap.add_argument(
        "--router",
        default="planner",
        help="engine only (ADR-074): 'planner' (default, the planner decides the route) or "
        "'onnx+llm@<tau>' (the classifier decides when its calibrated top probability is at least "
        "tau, else the planner)",
    )
    ap.add_argument(
        "--router-dir",
        type=Path,
        default=Path("artifacts/router/latest"),
        help="the trained router's artifacts (model.onnx, labels.json, calibration.json)",
    )
    ap.add_argument(
        "--verifier",
        default="off",
        choices=["on", "off"],
        help="the deterministic claim verifier (engine only, ADR-049); default off",
    )
    ap.add_argument(
        "--year-filter",
        action="store_true",
        help="the old behaviour: the fiscal year is a hard filter, not a bonus (ADR-053 ablation)",
    )
    ap.add_argument(
        "--retry-failed",
        type=Path,
        default=None,
        help="a results file: its questions that ended in BatchGaveUp get --max-answer-tokens "
        "(B0 and B1 only); every other question keeps its request and replays from its cassette",
    )
    ap.add_argument(
        "--max-answer-tokens",
        type=int,
        default=8192,
        help="the output-token cap for the --retry-failed questions (default: the engine's 8192)",
    )
    ap.add_argument("--corpus-version", type=int, default=None)
    ap.add_argument(
        "--dsn",
        default=os.environ.get("EDGARQA_SERVING_DSN"),
        help="serving Postgres DSN (default: $EDGARQA_SERVING_DSN; keeps it out of make's echo)",
    )
    ap.add_argument(
        "--allow-stub-results",
        action="store_true",
        help="write a results file for --mode stub (tests only; report.py never shows them)",
    )
    ap.add_argument(
        "--no-judge",
        action="store_true",
        help="skip LLM judges (FinanceBench, narrative, analyst E and F4 are then unscored)",
    )
    ap.add_argument(
        "--sample",
        type=int,
        default=None,
        help="a seeded random sample of N questions per set (e.g. 30 for long-context)",
    )
    ap.add_argument("--sample-seed", type=int, default=13)
    ap.add_argument(
        "--ids-file",
        type=Path,
        default=None,
        help="run only the question ids listed in this file (one per line, # comments); "
        "applied after set and split loading, before --sample (e.g. eval/smoke/smoke60.txt)",
    )
    ap.add_argument(
        "--request-timeout",
        type=float,
        default=None,
        help="seconds per API call (default 120); raise it for ~150K-token long-context prompts",
    )
    ap.add_argument("--kappa-file", type=Path, default=Path("eval/judges/kappa.json"))
    ap.add_argument("--cassettes", type=Path, default=Path("eval/cassettes"))
    args = ap.parse_args(argv)
    if args.top_k is None:  # the recorded baseline keeps the k its results were made with
        args.top_k = RECORDED_BASELINE_TOP_K if args.system == "baseline" else DEFAULT_TOP_K
    if args.sample is not None and args.sample < 1:
        ap.error("--sample must be at least 1")
    if args.request_timeout is not None and args.request_timeout <= 0:
        ap.error("--request-timeout must be positive")

    try:
        parse_router_spec(args.router)
    except ValueError as err:
        ap.error(str(err))
    if args.router != "planner" and not args.system.startswith("engine"):
        ap.error("--router applies to the engine systems only")
    if args.verifier == "on":
        if not args.system.startswith("engine"):
            ap.error("--verifier on applies to the engine systems only")
        # Per-question errors are recorded, not raised: a stubbed core must stop the run here,
        # before the first model call.
        from app.engine.verify.pipeline import VerifierNotImplemented, require_implemented

        try:
            require_implemented()
        except VerifierNotImplemented as err:
            raise SystemExit(str(err)) from err

    if args.mode == "stub" and not args.allow_stub_results:
        raise SystemExit("--mode stub produces fake answers; no results file is written")
    if args.split == "test":
        print("NOTE: test split. Iterate on dev; run test only at milestones (rules/eval.md).")
    set_names = [s.strip() for s in args.sets.split(",") if s.strip()]
    if "analyst" in set_names:  # every runnable analyst_v2 family
        set_names = [n for s in set_names for n in (ANALYST_ALL if s == "analyst" else (s,))]
    composer = COMPOSERS[args.composer or default_composer(args.system)]
    timeout = {} if args.request_timeout is None else {"request_timeout_s": args.request_timeout}
    client = LLMClient(
        mode=LLMMode(args.mode),
        cassette_dir=args.cassettes,
        registry={"composer": composer},
        **timeout,
    )
    system_llm, judge_llm = AccountingLLM(client), AccountingLLM(client)
    cfg = EvalCfg(
        llm=system_llm,
        composer="composer",
        ef_search=args.ef_search,
        top_k=args.top_k,
        corpus_version=args.corpus_version,
        dsn=args.dsn,
        verifier=args.verifier,
        extra=extra_from_args(args),
    )
    system = SYSTEMS[args.system]()
    gold_chunks: dict[str, list[str]] = {}
    if args.gold_chunks.exists():
        gold_chunks = json.loads(args.gold_chunks.read_text()).get("gold_chunk_ids", {})
    items = _load_rows(set_names, args.split, args.sets_dir, args.splits)
    if args.ids_file is not None:
        items = filter_by_ids(items, read_ids_file(args.ids_file))
    corpus_version = resolve_corpus_version(system, args.dsn, args.corpus_version)
    cfg.corpus_version = corpus_version
    if args.sample is not None:
        items = sample_items(items, args.sample, args.sample_seed)
    try:
        outcomes, batch_info = run_questions(
            system, cfg, None if args.no_judge else judge_llm, items, gold_chunks, client
        )
    finally:
        close = getattr(system, "close", None)
        if callable(close):
            close()
    config = RunConfig(
        system=args.system,
        system_version=str(getattr(system, "version", "0")),
        composer=composer,
        mode=args.mode,
        split=args.split,
        sets=set_names,
        embedder=getattr(system, "embedder_name", None),
        ef_search=args.ef_search,
        top_k=args.top_k,
        verifier=args.verifier if args.system.startswith("engine") else None,
        router=args.router if args.system.startswith("engine") else None,
        judge=None if args.no_judge else client.resolve("judge"),
        judge_rubrics=_rubric_versions(),
        batches=batch_info["batches"],
        failed_usage_usd=str(client.failed_usage_usd),
        sample=args.sample,
        sample_seed=None if args.sample is None else args.sample_seed,
        request_timeout_s=args.request_timeout,
        year_mode="hard" if args.year_filter else "boost",
        analyst_set=analyst_source(args.sets_dir)
        if any(n in ANALYST_RUNNABLE for n in set_names)
        else None,
        latency_note=None
        if args.mode in ("live", "record")
        else f"{args.mode} mode: latency is not a system measurement",
    )
    results = build_results(
        outcomes,
        config,
        corpus_version,
        _kappa(
            args.kappa_file,
            None if args.no_judge else client.resolve("judge"),
            _rubric_versions()["correctness"],
        ),
        client.failed_usage_usd,
    )
    # With the verifier on, a question that errored may have errored in a check: its numbers
    # are not publishable. Kept (the calls were paid for), where report.py never reads.
    unpublishable = args.verifier == "on" and any(o.error for o in outcomes)
    out_dir = args.out / "unpublishable" if unpublishable else args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{results.run_id}.json"
    path.write_text(results.model_dump_json(indent=2) + "\n")
    print(f"wrote {path} ({len(outcomes)} questions, ${results.cost.total_usd:.4f})")
    if unpublishable:
        bad = [o.row.id for o in outcomes if o.error]  # type: ignore[attr-defined]
        print(f"FAIL: {len(bad)} questions errored with the verifier on: {bad[:10]}")
        return 2
    drifted = corpus_version_drifted(system, args.dsn, corpus_version)
    if drifted is not None:  # the file is written first: cost and answers are not lost
        print(
            f"FAIL: the live corpus version changed from {corpus_version} to {drifted} during "
            "the run; later questions may have retrieved from another corpus. Rerun."
        )
        return 2
    # The gate is the engine's contract (DoD M5). The baselines' claims carry a model-written
    # quote and are not held to it: one blank quote must not abort a paid baseline run.
    gaps = provenance_breaches(outcomes, strict=True) if args.system.startswith("engine") else {}
    if gaps:  # the file is written first; a claim without provenance breaks the contract
        for qid, why in list(gaps.items())[:10]:
            print(f"FAIL: {qid} breaks the provenance contract: {why}")
        return 2
    breaches = scoring_error_breaches(outcomes)
    if breaches:  # the file is written first: the run's cost and answers are not lost
        for name, (bad, n) in breaches.items():
            print(f"FAIL: {bad}/{n} {name} questions hit a scoring error (> 10%); see per_question")
        return 2
    return 0


def extra_from_args(args: argparse.Namespace) -> dict[str, Any]:
    """Per-run switches a system reads from ``cfg.extra``: the old year filter and the router."""
    extra: dict[str, Any] = {"year_mode": "hard"} if args.year_filter else {}
    retry = getattr(args, "retry_failed", None)
    if retry is not None:
        failed = {
            q["question"]: int(args.max_answer_tokens)
            for q in json.loads(retry.read_text())["per_question"]
            if str(q.get("error") or "").startswith("BatchGaveUp")
        }
        extra["answer_token_overrides"] = failed
    router = getattr(args, "router", "planner")
    if router != "planner":
        extra["router"] = router
        extra["router_dir"] = str(args.router_dir)
    return extra


def _rubric_versions() -> dict[str, str]:
    from eval.judges import correctness, narrative, support

    return {
        "correctness": correctness.RUBRIC_VERSION,
        "narrative": narrative.RUBRIC_VERSION,
        "support": support.RUBRIC_VERSION,
    }


if __name__ == "__main__":
    raise SystemExit(main())
