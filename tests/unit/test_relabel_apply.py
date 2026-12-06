"""eval.judges.relabel_apply: counts, the missing-label policy and the write guard."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eval.judges import relabel_apply as ra
from eval.judges.calibrate import LABELS_PATH


def _sheet(items: list[tuple[str, str, str | None]]) -> str:
    out = ["# Sheet\n\nintro text\n"]
    for i, (rid, cur, new) in enumerate(items, 1):
        out.append(f"## {i}. {rid}\n\n- **Question:** q\n- **Current human label:** {cur}\n")
        if new is not None:
            out.append(f"- **New label:** {new}\n")
        out.append("\n")
    return "".join(out)


def _setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sheet: str) -> tuple[Path, Path, Path]:
    drafts = tmp_path / "eval/judges/drafts"
    drafts.mkdir(parents=True)
    labels = tmp_path / "calibration.jsonl"
    labels.write_text(
        "".join(
            json.dumps({"id": rid, "answer_markdown": "a", "human_label": lab}) + "\n"
            for rid, lab in [
                ("a", "correct"),
                ("b", "incorrect"),
                ("c", "refused"),
                ("d", "correct"),
            ]
        )
    )
    sheet_path = drafts / "sheet.md"
    sheet_path.write_text(sheet)
    monkeypatch.setattr(ra, "DRAFTS_DIR", drafts)
    return labels, sheet_path, drafts / "out.jsonl"


def _run(labels: Path, sheet: Path, out: Path, *extra: str) -> int:
    return ra.main(["--sheet", str(sheet), "--labels", str(labels), "--out", str(out), *extra])


def test_counts_and_draft_rows(tmp_path, monkeypatch, capsys):
    labels, sheet, out = _setup(
        tmp_path,
        monkeypatch,
        _sheet([("a", "correct", "incorrect"), ("b", "incorrect", "incorrect")]),
    )
    assert _run(labels, sheet, out) == 0
    rows = [json.loads(ln) for ln in out.read_text().splitlines()]
    assert [r["human_label"] for r in rows] == ["incorrect", "incorrect", "refused", "correct"]
    assert rows[0]["answer_markdown"] == "a"  # other keys preserved
    text = capsys.readouterr().out
    assert "changed 1, kept 3, missing 0" in text
    assert f"cp {out} {LABELS_PATH}" in text
    assert "make kappa RESULTS=eval/results/" in text


def test_formatting_variants_accepted(tmp_path, monkeypatch):
    labels, sheet, out = _setup(tmp_path, monkeypatch, _sheet([("a", "correct", "`Refused`")]))
    assert _run(labels, sheet, out) == 0
    assert json.loads(out.read_text().splitlines()[0])["human_label"] == "refused"


@pytest.mark.parametrize("bad", [None, "", "   ", "maybe", "correct/incorrect"])
def test_missing_or_malformed_not_defaulted(tmp_path, monkeypatch, capsys, bad):
    labels, sheet, out = _setup(
        tmp_path, monkeypatch, _sheet([("a", "correct", bad), ("b", "incorrect", "correct")])
    )
    assert _run(labels, sheet, out) == 1
    assert not out.exists()  # nothing written, nothing silently defaulted
    text = capsys.readouterr().out
    assert "missing 1" in text and "missing: a" in text and "NOT written" in text


def test_allow_missing_keeps_old_label_but_reports(tmp_path, monkeypatch, capsys):
    labels, sheet, out = _setup(tmp_path, monkeypatch, _sheet([("a", "correct", "")]))
    assert _run(labels, sheet, out, "--allow-missing") == 0
    assert json.loads(out.read_text().splitlines()[0])["human_label"] == "correct"
    text = capsys.readouterr().out
    assert "missing 1" in text and "INCOMPLETE" in text


def test_stale_sheet_refused(tmp_path, monkeypatch, capsys):
    labels, sheet, out = _setup(tmp_path, monkeypatch, _sheet([("a", "incorrect", "correct")]))
    assert _run(labels, sheet, out) == 2
    assert not out.exists()
    assert "stale" in capsys.readouterr().out


def test_unknown_id_refused(tmp_path, monkeypatch):
    labels, sheet, out = _setup(tmp_path, monkeypatch, _sheet([("zzz", "correct", "correct")]))
    assert _run(labels, sheet, out) == 2


def test_refuses_calibration_jsonl_and_paths_outside_drafts(tmp_path, monkeypatch, capsys):
    labels, sheet, _ = _setup(tmp_path, monkeypatch, _sheet([("a", "correct", "correct")]))
    with pytest.raises(ValueError, match="Shekar's to promote"):
        ra.check_out(LABELS_PATH)
    with pytest.raises(ValueError, match="Shekar's to promote"):
        ra.check_out(Path("eval/judges/drafts/../calibration.jsonl"))  # resolves to the gold
    with pytest.raises(ValueError, match="under"):
        ra.check_out(tmp_path / "elsewhere.jsonl")
    with pytest.raises(ValueError):
        ra.write_draft([], LABELS_PATH)
    assert _run(labels, sheet, LABELS_PATH) == 2
    assert _run(labels, sheet, tmp_path / "x.jsonl") == 2
    assert "refusing" in capsys.readouterr().out


def test_previous_results_path_from_kappa_json(tmp_path):
    k = tmp_path / "kappa.json"
    k.write_text(json.dumps({"results_run_id": "run-1"}))
    assert ra.previous_results_path(k) == "eval/results/run-1.json"
