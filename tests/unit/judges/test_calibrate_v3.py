"""The rubric-v3 recalibration step: runs on a stub judge only, never calls a model."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from eval.judges import calibrate_v3 as cv3
from eval.judges.calibrate import LABELS_PATH

ROWS: list[dict[str, Any]] = [
    {  # plain correct answer: cannot change
        "id": "a",
        "question": "Q a",
        "gold_answer": "G a",
        "answer_markdown": "Revenue was $5 billion in FY2022 [1].",
        "refusal": None,
        "human_label": "correct",
    },
    {  # states a fact AND says something is missing: v2 "refused", v3 judges the stated part
        "id": "b",
        "question": "Q b",
        "gold_answer": "G b",
        "answer_markdown": (
            "Revenue was $5 billion in FY2022 [1]. The passages do not state the segment split, "
            "so the regional figures could not be given from these filings."
        ),
        "refusal": None,
        "human_label": "incorrect",
    },
    {  # a bare refusal: judged in code, cannot change
        "id": "c",
        "question": "Q c",
        "gold_answer": "G c",
        "answer_markdown": "Not in the filings.",
        "refusal": {"reason": "Not in the filings."},
        "human_label": "incorrect",
    },
    {  # a refusal object and answer text beyond its reason
        "id": "d",
        "question": "Q d",
        "gold_answer": "G d",
        "answer_markdown": "Net income was $1 billion [1]. Cash flow is not covered.",
        "refusal": {"reason": "Cash flow is not covered.", "found": ["Net income $1 billion"]},
        "human_label": "correct",
    },
]


def write_labels(tmp: Path, rows: list[dict[str, Any]] = ROWS) -> Path:
    path = tmp / "labels.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def test_only_items_that_both_limit_themselves_and_state_something_are_flagged(
    tmp_path: Path,
) -> None:
    items = cv3.load_items(write_labels(tmp_path))
    flagged = {i.id: reasons for i, reasons in cv3.relabel_candidates(items)}
    assert set(flagged) == {"b", "d"}
    assert "prose" in flagged["b"][0] and "refusal object" in flagged["d"][0]


def test_the_relabel_sheet_is_blind(tmp_path: Path) -> None:
    items = cv3.load_items(write_labels(tmp_path))
    found = cv3.relabel_candidates(items)
    sheet = cv3.relabel_sheet(found, len(items))
    assert "2 of 4" in sheet and "## 1. b" in sheet and "## 2. d" in sheet
    assert "Current human label" in sheet and "judge" not in sheet.split("## 1.")[1].lower()


def stub_judge(labels: dict[str, str]) -> cv3.JudgeFn:
    def run(items):  # type: ignore[no-untyped-def]
        return {i.id: (labels[i.id], f"reason {i.id}") for i in items}, {}, Decimal("0.01")

    return run


def test_main_writes_only_drafts_and_a_kappa_against_the_existing_labels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    labels = write_labels(tmp_path)
    drafts = tmp_path / "eval/judges/drafts"
    monkeypatch.chdir(tmp_path)  # relative DRAFTS now lives in tmp_path
    before = labels.read_bytes()
    judge = stub_judge({"a": "correct", "b": "correct", "c": "refused", "d": "correct"})
    v2 = tmp_path / "v2.json"
    v2.write_text(
        json.dumps(
            {
                "per_question": [
                    {"id": "b", "judge_label": "refused", "judge_reason": "old reason"},
                    {"id": "a", "judge_label": "correct", "judge_reason": "same"},
                ]
            }
        )
    )
    rc = cv3.main(["--labels", str(labels), "--v2-results", str(v2)], judge=judge)
    assert rc == 0
    assert labels.read_bytes() == before  # the labels are read only
    record = json.loads((drafts / "calibration_v3_kappa.json").read_text())
    assert record["n"] == 4 and record["agreement"] == 2  # a and d agree; b and c do not
    assert record["relabel_candidates"] == ["b", "d"]
    assert record["rubric_version"] == "correctness-v3" and record["judge_model"] == "injected"
    assert "relabel" in record["status"]
    judged = [
        json.loads(x) for x in (drafts / "calibration_v3_judge.jsonl").read_text().split("\n") if x
    ]
    assert [j["id"] for j in judged] == ["a", "b", "c", "d"]
    changes = (drafts / "calibration_v3_changes.md").read_text()
    assert "1 of 4 items changed judge label" in changes and "old reason" in changes
    assert (drafts / "calibration_v3_relabel.md").exists()


def test_it_refuses_to_write_gold_or_the_recorded_kappa(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not drafts"):
        cv3._under_drafts(LABELS_PATH)
    with pytest.raises(ValueError, match="not drafts"):
        cv3._under_drafts(cv3.KAPPA_PATH)
    with pytest.raises(ValueError, match="outputs go under"):
        cv3._under_drafts(tmp_path / "x.json")
    cv3._under_drafts(cv3.RELABEL_OUT)


def test_estimate_makes_no_call_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    labels = write_labels(tmp_path)
    monkeypatch.chdir(tmp_path)

    def boom(*a: Any, **k: Any) -> None:
        raise AssertionError("no judge may be built for --estimate")

    monkeypatch.setattr(cv3, "live_judge", boom)
    assert cv3.main(["--labels", str(labels), "--estimate"]) == 0
    assert "4 items" in capsys.readouterr().out
    assert not (tmp_path / "eval").exists()


def test_a_missing_judge_answer_is_an_error_not_a_smaller_kappa(tmp_path: Path) -> None:
    items = cv3.load_items(write_labels(tmp_path))
    with pytest.raises(ValueError, match="returned nothing"):
        cv3.judge_items(items, lambda its: ({"a": ("correct", "")}, {}, Decimal(0)))


def test_an_unknown_human_label_fails_loudly(tmp_path: Path) -> None:
    bad = [{**ROWS[0], "human_label": "maybe"}]
    with pytest.raises(ValueError, match="outside"):
        cv3.load_items(write_labels(tmp_path, bad))


def test_the_real_calibration_file_loads_and_flags_a_subset() -> None:
    items = cv3.load_items(LABELS_PATH)
    flagged = cv3.relabel_candidates(items)
    assert len(items) == 46 and 0 < len(flagged) < len(items)
