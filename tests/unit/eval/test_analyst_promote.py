"""Promotion of analyst_v2 drafts (Shekar's command; tests write only under tmp_path)."""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from eval.gen import promote_gold
from eval.gen.analyst import checksums
from eval.schemas import load_analyst_set
from tests.unit.eval import analyst_stub as st
from tests.unit.eval.analyst_run import PIN, REPO, run

ON = date(2026, 12, 6)


def git_ok(p: str) -> str:
    return PIN


@pytest.fixture(scope="module")
def master(tmp_path_factory: pytest.TempPathFactory) -> Path:
    tmp = tmp_path_factory.mktemp("promote_master")
    _, drafts = run(tmp, st.build())
    return drafts / "analyst_v2"


@pytest.fixture
def drafts(master: Path, tmp_path: Path) -> Path:
    d = tmp_path / "drafts"
    shutil.copytree(master, d)
    return d


def mark_numeric(d: Path, agree: int, disagree: int = 0) -> None:
    p = d / "review_numeric.md"
    out, k = [], 0
    for line in p.read_text().splitlines():
        if line == "- Verdict: pending":
            line = "- Verdict: " + (
                "agree" if k < agree else "disagree" if k < agree + disagree else "pending"
            )
            k += 1
        out.append(line)
    p.write_text("\n".join(out) + "\n")


def mark_text(d: Path, decisions: list[str]) -> None:
    p = d / "review_text.md"
    out, k = [], 0
    for line in p.read_text().splitlines():
        if line == "Decision: pending":
            line = f"Decision: {decisions[k % len(decisions)]}"
            k += 1
        out.append(line)
    p.write_text("\n".join(out) + "\n")


def prepare(d: Path, who: str | None = "Shekar", git=git_ok):  # type: ignore[no-untyped-def]
    return promote_gold.prepare_analyst(d, who, ON, root=REPO, git_lookup=git)


def test_a_reviewed_draft_set_is_promoted_with_checksums_and_review_counts(
    drafts, tmp_path
) -> None:
    mark_numeric(drafts, 29, 1)
    mark_text(drafts, ["accept"])
    sets = tmp_path / "sets"
    sets.mkdir()
    out = promote_gold.promote_analyst(sets, drafts, "Shekar", ON, root=REPO, git_lookup=git_ok)
    assert out == sets / "analyst_v2"
    assert checksums.verify(out) == []
    assert (out / "CHECKSUMS").read_text().count("\n") == 8  # 7 families + splits.json
    summary = json.loads((out / "summary.json").read_text())
    assert summary["review_numeric"] == {
        "n": 30,
        "agree": 29,
        "disagree": 1,
        "pending": 0,
        "required_agree": 28,
    }
    assert summary["review_text"]["accept"] > 0 and summary["review_text"]["reject"] == 0
    loaded = load_analyst_set(out)
    assert sum(len(v) for v in loaded.values()) == summary["n_rows"]
    e = loaded["analyst_e"]
    assert all(r.verified_by == "Shekar" and r.verified_at == ON for r in e)
    assert all(
        "_source_chunks" not in line for line in (out / "family_e.jsonl").read_text().splitlines()
    )
    assert not (sets / ".analyst_v2.tmp").exists()


def test_fewer_than_28_of_30_agree_is_refused_and_writes_nothing(master, drafts, tmp_path) -> None:
    mark_text(drafts, ["accept"])
    for agree, disagree in ((27, 3), (27, 0), (0, 0)):
        shutil.copy(master / "review_numeric.md", drafts / "review_numeric.md")
        mark_numeric(drafts, agree, disagree)
        with pytest.raises(ValueError, match=rf"{agree} of 30 rows agree"):
            promote_gold.promote_analyst(
                tmp_path, drafts, "Shekar", ON, root=REPO, git_lookup=git_ok
            )
        assert not (tmp_path / "analyst_v2").exists()


def test_28_of_30_is_enough(drafts, tmp_path) -> None:
    mark_numeric(drafts, 28, 2)
    mark_text(drafts, ["accept"])
    assert prepare(drafts)["summary"]["review_numeric"]["agree"] == 28


def test_the_cli_refuses_with_the_agree_count(drafts, tmp_path, capsys) -> None:
    mark_numeric(drafts, 10)
    rc = promote_gold.main(
        ["analyst_v2", "--verified-by", "S", "--drafts", str(drafts), "--sets-dir", str(tmp_path)]
    )
    assert rc == 2
    assert "10 of 30" in capsys.readouterr().err and not (tmp_path / "analyst_v2").exists()


def test_undecided_text_items_are_refused(drafts) -> None:
    mark_numeric(drafts, 30)
    with pytest.raises(ValueError, match="undecided"):
        prepare(drafts)


def test_rejected_items_are_dropped_and_edits_are_applied(drafts, tmp_path) -> None:
    mark_numeric(drafts, 30)
    mark_text(drafts, ["accept", "edit", "reject"])
    sheet = drafts / "review_text.md"
    parts = sheet.read_text().split("\nQuestion: ")
    parts[2] = "EDITED " + parts[2]  # item 2 is the one decided "edit"
    sheet.write_text("\nQuestion: ".join(parts))
    plan = prepare(drafts)
    s = plan["summary"]["review_text"]
    assert s["reject"] > 0 and s["edit"] > 0
    all_ids = {
        json.loads(x)["id"]
        for name, t in plan["files"].items()
        if name.startswith("family_")
        for x in t.splitlines()
    }
    splits = json.loads(plan["files"]["splits.json"])
    in_splits = {i for v in splits["sets"].values() for sp in ("dev", "test") for i in v[sp]}
    assert in_splits == all_ids  # a dropped item leaves the split too
    e_rows = [json.loads(x) for x in plan["files"]["family_e.jsonl"].splitlines()]
    assert len(e_rows) == s["accept"] + s["edit"]
    # the first edited item took its question from the sheet
    first_edit = next(r for r in e_rows if r["question"].startswith("EDITED "))
    assert first_edit["verified_by"] == "Shekar"


def test_an_edited_item_needs_text(drafts) -> None:
    mark_numeric(drafts, 30)
    mark_text(drafts, ["edit"])
    sheet = drafts / "review_text.md"
    text = sheet.read_text()
    start = text.index("\nQuestion:") + 1
    sheet.write_text(text[:start] + "Question:" + text[text.index("\n", start) :])
    with pytest.raises(ValueError, match="needs a question"):
        prepare(drafts)


def test_a_reviewer_name_is_required(drafts) -> None:
    mark_numeric(drafts, 30)
    mark_text(drafts, ["accept"])
    for who in (None, "", "  "):
        with pytest.raises(ValueError, match="verified-by"):
            prepare(drafts, who)


def test_a_changed_design_file_blocks_promotion(drafts) -> None:
    mark_numeric(drafts, 30)
    mark_text(drafts, ["accept"])
    with pytest.raises(ValueError, match="pin says"):
        prepare(drafts, git=lambda p: "deadbeef")
    with pytest.raises(ValueError, match="fail closed"):
        prepare(drafts, git=lambda p: "")


def test_an_existing_gold_directory_is_never_overwritten(drafts, tmp_path) -> None:
    mark_numeric(drafts, 30)
    mark_text(drafts, ["accept"])
    (tmp_path / "analyst_v2").mkdir()
    (tmp_path / "analyst_v2" / "keep.txt").write_text("gold")
    with pytest.raises(ValueError, match="already exists"):
        promote_gold.promote_analyst(tmp_path, drafts, "S", ON, root=REPO, git_lookup=git_ok)
    assert (tmp_path / "analyst_v2" / "keep.txt").read_text() == "gold"


def test_an_invalid_row_fails_validation_and_leaves_no_directory(drafts, tmp_path) -> None:
    mark_numeric(drafts, 30)
    mark_text(drafts, ["accept"])
    f = drafts / "family_a.jsonl"
    rows = [json.loads(x) for x in f.read_text().splitlines()]
    rows[0]["surprise"] = 1  # extra fields are forbidden
    f.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(ValueError):
        promote_gold.promote_analyst(tmp_path, drafts, "S", ON, root=REPO, git_lookup=git_ok)
    assert not (tmp_path / "analyst_v2").exists() and not (tmp_path / ".analyst_v2.tmp").exists()


def test_a_text_row_missing_from_the_sheet_is_refused(drafts) -> None:
    mark_numeric(drafts, 30)
    mark_text(drafts, ["accept"])
    sheet = drafts / "review_text.md"
    t = sheet.read_text()
    cut = t.index("### 2.")
    sheet.write_text(t[:cut])  # the sheet lost every item after the first
    with pytest.raises(ValueError, match="no entry in review_text.md"):
        prepare(drafts)


def test_verify_detects_a_changed_file_and_a_missing_checksums(drafts, tmp_path) -> None:
    mark_numeric(drafts, 30)
    mark_text(drafts, ["accept"])
    out = promote_gold.promote_analyst(tmp_path, drafts, "S", ON, root=REPO, git_lookup=git_ok)
    (out / "family_b.jsonl").write_text((out / "family_b.jsonl").read_text() + " ")
    assert any("family_b.jsonl" in p for p in checksums.verify(out))
    (out / "CHECKSUMS").unlink()
    assert checksums.verify(out) == [f"{out / 'CHECKSUMS'} is missing"]


def test_the_checksums_cli_verifies(drafts, tmp_path, capsys) -> None:
    mark_numeric(drafts, 30)
    mark_text(drafts, ["accept"])
    out = promote_gold.promote_analyst(tmp_path, drafts, "S", ON, root=REPO, git_lookup=git_ok)
    assert checksums.main([str(out), "--verify"]) == 0
    (out / "splits.json").write_text("{}")
    assert checksums.main([str(out), "--verify"]) == 1
