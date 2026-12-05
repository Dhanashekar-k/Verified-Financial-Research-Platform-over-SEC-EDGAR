"""Promotion of the injected-error set (the tool Shekar runs; tests write only to tmp_path)."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest

from eval.check_gold import main as check_gold
from eval.gen import promote_gold as pg
from eval.verifier_inject import ROWS_PATH, load_rows, review_sheet

ON = date(2026, 12, 6)


def world(tmp_path: Path, verdicts: list[str] | None = None) -> tuple[Path, Path, Path]:
    """A fake repo root: ``eval/sets`` with one existing gold file and its CHECKSUMS."""
    sets = tmp_path / "eval" / "sets"
    sets.mkdir(parents=True)
    old = sets / "narrative.jsonl"
    old.write_text('{"id": "n1"}\n')
    (sets / "CHECKSUMS").write_text(
        f"{hashlib.sha256(old.read_bytes()).hexdigest()}  eval/sets/narrative.jsonl\n"
    )
    rows_path = tmp_path / "rows.jsonl"
    rows_path.write_bytes(ROWS_PATH.read_bytes())
    sheet = review_sheet(load_rows(rows_path))
    for v in verdicts if verdicts is not None else ["agree"] * 20:
        sheet = sheet.replace("- Verdict: pending", f"- Verdict: {v}", 1)
    sheet_path = tmp_path / "review.md"
    sheet_path.write_text(sheet)
    return sets, rows_path, sheet_path


def test_a_fully_agreed_sheet_promotes_the_rows_byte_for_byte_with_its_checksum(
    tmp_path: Path,
) -> None:
    sets, rows, sheet = world(tmp_path)
    out = pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)
    assert out.read_bytes() == rows.read_bytes()
    lines = (sets / "CHECKSUMS").read_text().splitlines()
    assert [ln.split("  ")[1] for ln in lines] == [
        "eval/sets/adversarial_claims.jsonl",
        "eval/sets/narrative.jsonl",
    ]
    assert check_gold(["--root", str(tmp_path)]) == 0
    summary = json.loads((sets / "adversarial_claims.summary.json").read_text())
    assert summary["review"]["agree"] == 20 and summary["verified_by"] == "Shekar"
    assert summary["rows_sha256"] == hashlib.sha256(rows.read_bytes()).hexdigest()


def test_it_accepts_two_disagreements_and_refuses_three(tmp_path: Path) -> None:
    ok = ["agree"] * 18 + ["disagree"] * 2
    sets, rows, sheet = world(tmp_path / "a", ok)
    pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)
    sets, rows, sheet = world(tmp_path / "b", ["agree"] * 17 + ["disagree"] * 3)
    with pytest.raises(ValueError, match="17 of 20 agree"):
        pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)
    assert not (sets / "adversarial_claims.jsonl").exists()


def test_an_undecided_row_is_refused(tmp_path: Path) -> None:
    sets, rows, sheet = world(tmp_path, ["agree"] * 19 + ["pending"])
    with pytest.raises(ValueError, match="undecided"):
        pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)


def test_a_sheet_from_another_build_of_the_rows_is_refused(tmp_path: Path) -> None:
    sets, rows, sheet = world(tmp_path)
    kept = rows.read_text().splitlines()[1:]  # the rows changed after the sheet was drawn
    rows.write_text("\n".join(kept) + "\n")
    with pytest.raises(ValueError, match="not the sheet"):
        pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)


def test_it_never_overwrites_and_needs_a_name(tmp_path: Path) -> None:
    sets, rows, sheet = world(tmp_path)
    with pytest.raises(ValueError, match="verified-by"):
        pg.promote_adversarial(sets, rows, sheet, None, ON)
    pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)
    with pytest.raises(ValueError, match="already exists"):
        pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)


def test_a_drifted_existing_gold_file_blocks_the_promotion(tmp_path: Path) -> None:
    sets, rows, sheet = world(tmp_path)
    (sets / "narrative.jsonl").write_text('{"id": "edited"}\n')
    with pytest.raises(ValueError, match="no longer matches"):
        pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)
    assert not (sets / "adversarial_claims.jsonl").exists()


def test_a_sheet_whose_rows_changed_under_the_same_ids_is_refused(tmp_path: Path) -> None:
    sets, rows, sheet = world(tmp_path)
    sheet.write_text(sheet.read_text().replace("- Expected: **drop**", "- Expected: **keep**", 1))
    with pytest.raises(ValueError, match="not the sheet"):
        pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)


def test_a_note_the_reviewer_adds_is_allowed(tmp_path: Path) -> None:
    sets, rows, sheet = world(tmp_path)
    sheet.write_text(sheet.read_text() + "\nNote from me: row 3 reads oddly but is right.\n")
    pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)


def test_missing_checksums_with_existing_gold_is_refused(tmp_path: Path) -> None:
    sets, rows, sheet = world(tmp_path)
    (sets / "CHECKSUMS").unlink()
    with pytest.raises(ValueError, match="CHECKSUMS is missing"):
        pg.promote_adversarial(sets, rows, sheet, "Shekar", ON)
