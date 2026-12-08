"""The test-split tables: the counting, the rule and the pairing (Sprint D)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eval import final_report as fr


def q(qid: str, state: str | None, *, set_name: str = "analyst_a", **extra: object) -> dict:
    return {"id": qid, "set": set_name, "state": state, "correct": state == "correct", **extra}


def run_file(directory: Path, name: str, rows: list[dict], **config: object) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    config = {"system": "engine", "composer": "claude-haiku-5-5", "split": "test", **config}
    (directory / name).write_text(
        json.dumps({"config": config, "per_question": rows, "cost": {"total_usd": "0.5"}})
    )


def test_state_keeps_errors_unscored_and_not_applicable_apart() -> None:
    assert fr.state(q("1", "abstained", error="boom")) == "error"
    assert fr.state(q("1", None, judge_error="x")) == "unscored"
    assert fr.state(q("1", None)) == "unscored"
    assert fr.state(q("1", None, not_applicable="no conversation")) == "n/a"
    assert fr.state(q("1", "wrong")) == "wrong"


@pytest.mark.parametrize(
    ("config", "arm"),
    [
        ({"system": "b0"}, "B0"),
        ({"system": "longctx"}, "B1"),
        ({"system": "b1"}, "B1"),
        ({"system": "engine", "verifier": "off", "router": "planner"}, "engine"),
        ({"system": "engine", "verifier": "on"}, "engine+verifier"),
        ({"system": "engine", "router": "onnx+llm@0.7"}, "engine+router@0.7"),
        ({"system": "engine", "composer": "claude-sonnet-5-5"}, "engine (Sonnet writer)"),
        ({"system": "engine_nosql"}, "engine_nosql"),
    ],
)
def test_arm_names(config: dict, arm: str) -> None:
    assert fr.arm_of({"composer": "claude-haiku-5-5", **config}) == arm


def table(*states: str) -> dict[str, dict]:
    return {str(i): q(str(i), s) for i, s in enumerate(states)}


def test_rule_needs_more_correct_and_no_more_wrong() -> None:
    b0 = table("correct", "abstained", "abstained", "abstained")
    better = table("correct", "correct", "correct", "abstained")
    riskier = table("correct", "correct", "correct", "wrong")
    passes, fails = fr.rule(better, b0), fr.rule(riskier, b0)
    assert passes is not None and fails is not None
    assert passes["passes"] and not fails["passes"]
    assert passes["correct"]["diff"] == pytest.approx(0.5)
    assert fails["wrong"]["a"] == 1 and fails["wrong"]["b"] == 0


def test_pairs_leave_out_what_either_side_could_not_score() -> None:
    a = {"1": q("1", "correct"), "2": q("2", "correct"), "3": q("3", "correct")}
    b = {
        "1": q("1", None, not_applicable="no"),
        "2": q("2", None, judge_error="x"),
        "3": q("3", "wrong"),
    }
    pair = fr.paired(a, b, "correct")
    assert pair is not None and pair["n"] == 1 and (pair["a"], pair["b"]) == (1, 0)


def test_rightful_abstention_counts_only_under_the_flag_reading() -> None:
    a = {"1": {**q("1", "abstained", set_name="analyst_f"), "correct": True}}
    b = {"1": {**q("1", "wrong", set_name="analyst_f"), "correct": False}}
    primary, flagged = fr.rule(a, b), fr.by_flag_rule(a, b)
    assert primary is not None and flagged is not None
    assert not primary["passes"] and flagged["passes"]
    right, wrong = fr.abstain_right(a), fr.abstain_right(b)
    assert (right["right"], right["wrong"], right["errors"]) == (1, 0, 0)
    assert (wrong["right"], wrong["wrong"], wrong["errors"]) == (0, 1, 0)
    judged = fr.abstain_rule(a, b)
    assert judged is not None and judged["passes"] and judged["right"]["diff"] == 1.0


def test_unpublishable_is_labelled_and_interrupted_is_listed_not_counted(tmp_path: Path) -> None:
    runs, sets, page = tmp_path / "test", tmp_path / "sets", tmp_path / "results.md"
    page.write_text("# Results\n")
    run_file(runs / "unpublishable", "v.json", [q("a1", "correct")], verifier="on")
    run_file(runs / "interrupted", "v0.json", [q("a1", "wrong")], verifier="on")
    (runs / "spend.json").write_text('{"total_usd": "1.25"}')
    assert fr.main(["--runs-dir", str(runs), "--sets-dir", str(sets), "--page", str(page)]) == 0
    text = page.read_text()
    assert "marked this run unpublishable" in text
    assert "Interrupted run, not counted" in text and "$1.2500" in text
    assert "| A lookup and period mechanics (n 1) | 1 / 0 / 0 |" in text


def test_an_arm_may_not_hold_the_same_question_twice(tmp_path: Path) -> None:
    run_file(tmp_path, "one.json", [q("1", "correct")])
    run_file(tmp_path, "two.json", [q("1", "wrong")])
    with pytest.raises(ValueError, match="already has 1"):
        fr.load(tmp_path)


def test_a_dev_file_is_refused(tmp_path: Path) -> None:
    run_file(tmp_path, "one.json", [q("1", "correct")], split="dev")
    with pytest.raises(ValueError, match="not test"):
        fr.load(tmp_path)


def test_main_writes_the_tables_and_the_page(tmp_path: Path) -> None:
    runs, sets, page = tmp_path / "test", tmp_path / "sets", tmp_path / "results.md"
    (sets / "analyst_v2").mkdir(parents=True)
    (sets / "analyst_v2" / "family_f.jsonl").write_text('{"id": "f1", "subtype": "F1"}\n')
    page.write_text("# Results\n")
    rows = [
        q("a1", "correct"),
        q("f1", "abstained", set_name="analyst_f") | {"correct": True},
        q("n1", "answered", set_name="narrative") | {"coverage": 0.5, "contradiction": False},
    ]
    run_file(runs, "e.json", rows)
    run_file(runs, "b.json", [q("a1", "abstained")], system="b0")
    assert fr.main(["--runs-dir", str(runs), "--sets-dir", str(sets), "--page", str(page)]) == 0
    text = page.read_text()
    assert fr.START in text and "| A lookup and period mechanics (n 1) |" in text
    doc = json.loads((runs / "tables.json").read_text())
    assert doc["abstain_right"]["F1"]["engine"]["right"] == 1
    assert doc["narrative"]["engine"]["coverage"] == 0.5
    first = page.read_text()
    fr.main(["--runs-dir", str(runs), "--sets-dir", str(sets), "--page", str(page)])
    assert page.read_text() == first  # idempotent
