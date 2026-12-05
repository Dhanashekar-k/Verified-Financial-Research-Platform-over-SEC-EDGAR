"""The label job (batch rounds, the spend gate, idempotence) and the tau sweep's aggregation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.engine.plan.schema import QueryPlan
from app.llm.client import BatchPending
from app.llm.types import Usage
from ml.router import label_job, sweep
from ml.router.schemas import PoolQuestion


class FakeClient:
    """Batch semantics without the SDK: a miss raises BatchPending and is queued; the batch
    'runs' and the next ask is served."""

    def __init__(self, intents: dict[str, str]) -> None:
        self.intents = intents
        self.queued: set[str] = set()
        self.served: set[str] = set()
        self.batches = 0
        self.ledger: list[Usage] = []

    def resolve(self, role: str) -> str:
        return "claude-haiku-5-5"

    def structured(
        self, role: str, system: str, messages: list[dict[str, Any]], schema: Any, **kw: Any
    ):
        q = messages[0]["content"]
        if q not in self.served:
            self.queued.add(q)
            raise BatchPending(q)
        usage = Usage.model_construct(
            model="m", input_tokens=1, cache_write_tokens=0, cache_read_tokens=0,
            output_tokens=1, cost_usd=0, latency_ms=0,
        )  # fmt: skip
        return QueryPlan(intent=self.intents[q]), usage  # type: ignore[arg-type]

    def run_pending_batch(self) -> None:
        self.batches += 1
        self.served |= self.queued
        self.queued.clear()


QS = [
    PoolQuestion(
        id="p1",
        question="What was Alpha's revenue in fiscal year 2022?",
        source="template_numeric",
    ),
    PoolQuestion(
        id="p2",
        question="What did Alpha say about tariffs in its fiscal year 2022 10-K?",
        source="template_narrative",
    ),
    PoolQuestion(id="p3", question="Should I buy Alpha stock?", source="template_out_of_scope"),
]
INTENTS = {
    QS[0].question: "numeric",
    QS[1].question: "narrative",
    QS[2].question: "out_of_scope",
}


def test_every_question_is_labelled_by_the_planner_in_one_batch_round() -> None:
    client = FakeClient(INTENTS)
    rows, failed = label_job.label_all(client, QS)  # type: ignore[arg-type]
    assert failed == {} and client.batches == 1
    assert [r.label for r in rows] == ["numeric", "narrative", "out_of_scope"]
    assert all(r.label == r.planner_intent and r.planner_model == "claude-haiku-5-5" for r in rows)
    assert [r.group.split(":")[0] for r in rows] == ["numeric", "narrative", "oos"]


def test_a_question_that_never_comes_back_is_reported_not_dropped_silently() -> None:
    class Stuck(FakeClient):
        def run_pending_batch(self) -> None:
            self.batches += 1  # the batch ends and serves nothing

    rows, failed = label_job.label_all(Stuck(INTENTS), QS, max_rounds=2)  # type: ignore[arg-type]
    assert rows == [] and set(failed) == {"p1", "p2", "p3"}


def test_the_estimate_is_printed_and_nothing_is_spent_without_confirmation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pool = tmp_path / "pool.jsonl"
    pool.write_text("".join(q.model_dump_json() + "\n" for q in QS))
    oos = tmp_path / "oos.jsonl"
    oos.write_text(QS[2].model_dump_json().replace("p3", "o1") + "\n")
    out = tmp_path / "labels.jsonl"
    code = label_job.main(
        ["--pool", str(pool), "--oos", str(oos), "--out", str(out), "--mode", "batch"]
    )
    text = capsys.readouterr().out
    assert code == 0 and "usd_batch_estimate" in text and "nothing spent" in text
    assert not out.exists()


def test_the_estimate_scales_with_the_questions_and_uses_the_batch_price() -> None:
    one = label_job.estimate(QS[:1], "x" * 7000)
    three = label_job.estimate(QS, "x" * 7000)
    assert three["n"] == 3 and three["input_tokens"] > 2 * one["input_tokens"]
    assert float(three["usd_batch_estimate"]) >= float(one["usd_batch_estimate"])


def test_a_missing_pool_is_a_clear_stop(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert label_job.main(["--pool", str(tmp_path / "none.jsonl")]) == 2
    assert "does not exist" in capsys.readouterr().out


# --- the sweep ----------------------------------------------------------------------------------


def results(path: Path, router: str, correct: list[bool | None], local: int, *, split: str = "dev",
            latency: float | None = None) -> Path:  # fmt: skip
    pq = []
    for i, c in enumerate(correct):
        row: dict[str, Any] = {"id": f"q{i}", "set": "numeric", "correct": c, "route": "numeric"}
        if router != "planner":
            row["route_source"] = "classifier" if i < local else "planner"
            row["route_conf"] = 0.9
        pq.append(row)
    path.write_text(
        json.dumps(
            {
                "run_id": path.stem, "git_sha": "x", "corpus_version": 1,
                "config": {
                    "router": router, "split": split,
                    "latency_note": None if latency else "batch mode",
                },
                "sets": {
                    "numeric": {"n": len(pq), "accuracy": sum(bool(c) for c in correct) / len(pq)}
                },
                "latency_ms": {"p50": None, "p95": latency},
                "cost": {"total_usd": 1.0, "per_question_usd": 1.0 / len(pq)},
                "per_question": pq,
            }
        )
    )  # fmt: skip
    return path


def test_the_sweep_table_and_the_knee(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sweep, "OUT", tmp_path / "sweep.json")
    n = 200
    good = [True] * 180 + [False] * 20
    base = results(tmp_path / "b.json", "planner", good, 0)
    same = results(tmp_path / "t5.json", "onnx+llm@0.5", good, 150)  # as accurate, 75% local
    worse = results(tmp_path / "t3.json", "onnx+llm@0.3", [True] * 120 + [False] * 80, 190)
    table = sweep.aggregate([base, same, worse])
    assert [t["tau"] for t in table["taus"]] == [0.3, 0.5]
    assert table["baseline"]["local_share"] == 0.0
    t5 = table["taus"][1]
    assert t5["local_share"] == 0.75 and t5["accuracy_vs_planner"]["mean_diff"] == 0.0
    assert t5["p95_latency_ms"] == "NOT MEASURED"
    assert table["taus"][0]["accuracy_vs_planner"]["ci95"][1] < 0  # clearly worse
    assert table["knee_tau"] == 0.5, "the cheaper-but-worse tau is outside the margin"
    assert n == len(good)


def test_a_measured_latency_is_reported_and_no_knee_is_invented(tmp_path: Path) -> None:
    base = results(tmp_path / "b.json", "planner", [True] * 50 + [False] * 50, 0, latency=900.0)
    bad = results(
        tmp_path / "t.json", "onnx+llm@0.9", [True] * 20 + [False] * 80, 90, latency=400.0
    )
    table = sweep.aggregate([base, bad])
    assert table["taus"][0]["p95_latency_ms"] == 400.0
    assert table["knee_tau"].startswith("NOT MEASURED")


def test_the_sweep_never_reads_the_test_split_and_needs_one_baseline(tmp_path: Path) -> None:
    base = results(tmp_path / "b.json", "planner", [True, False], 0)
    test_run = results(tmp_path / "t.json", "onnx+llm@0.5", [True, False], 1, split="test")
    with pytest.raises(ValueError, match="dev only"):
        sweep.aggregate([base, test_run])
    with pytest.raises(ValueError, match="exactly one planner"):
        sweep.aggregate([test_run])


def test_the_sweep_commands_are_dev_runs_with_the_router_flag() -> None:
    cmds = [
        sweep.run_command(t, mode="batch", sets="numeric", router_dir=Path("a"), out=Path("o"))
        for t in (None, 0.7)
    ]
    assert "planner" in cmds[0] and "--router-dir" not in cmds[0]
    assert "onnx+llm@0.7" in cmds[1] and cmds[1][cmds[1].index("--split") + 1] == "dev"


def test_equal_local_share_goes_to_the_higher_tau(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sweep, "OUT", tmp_path / "sweep.json")
    good = [True] * 90 + [False] * 10
    base = results(tmp_path / "b.json", "planner", good, 0)
    a = results(tmp_path / "a.json", "onnx+llm@0.8", good, 50)
    b = results(tmp_path / "c.json", "onnx+llm@0.9", good, 50)
    assert sweep.aggregate([base, a, b])["knee_tau"] == 0.9


def test_only_a_dev_run_is_read(tmp_path: Path) -> None:
    base = results(tmp_path / "b.json", "planner", [True, False], 0)
    for split in ("all", "test"):
        other = results(tmp_path / f"{split}.json", "onnx+llm@0.5", [True, False], 1, split=split)
        with pytest.raises(ValueError, match="dev only"):
            sweep.aggregate([base, other])
