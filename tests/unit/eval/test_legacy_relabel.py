"""The legacy year-label review (ADR-087): the corrected questions are the company's own label, the
sheet starts every item pending, and the promote path rewrites only the question text of accepted or
edited items, refuses while any decision is pending, and re-checksums only what it changed."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from eval.gen import legacy_relabel as lr

# Gold question texts are long by nature.
# ruff: noqa: E501

NUM = {
    "id": "num-0067",
    "question": "What was the net cash provided by operating activities for Salesforce, Inc. in fiscal year 2022?",
    "cik": 1108524,
    "fiscal_year": 2022,
    "fiscal_period": "FY",
    "gold_value": 7111000000,
    "unit": "USD",
    "period_end": "2023-01-31",
    "compare_cik": None,
    "gold_fact_ids": [1],
}
CMP = {
    "id": "num-0202",
    "question": "In fiscal year 2023, how much more net cash from operating activities did McKesson Corp generate compared with TE Connectivity plc?",
    "cik": 927653,
    "fiscal_year": 2023,
    "fiscal_period": "FY",
    "gold_value": 1182000000,
    "unit": "USD",
    "period_end": "2024-03-31",
    "compare_cik": 1385157,
    "gold_fact_ids": [1, 2],
}
GROWTH = {
    "id": "num-0198",
    "question": "How much did McKesson's interest expense change in percentage terms between fiscal 2021 and fiscal 2022?",
    "cik": 927653,
    "fiscal_year": 2022,
    "fiscal_period": "FY",
    "gold_value": 0.393258427,
    "unit": "ratio",
    "period_end": "2023-03-31",
    "compare_cik": None,
    "gold_fact_ids": [1, 2],
}


def test_a_single_company_year_becomes_the_companys_own_label() -> None:
    assert lr.corrected_question(NUM).endswith("in fiscal year 2023?")


def test_a_comparison_names_each_companys_own_year() -> None:
    q = lr.corrected_question(CMP)
    assert q.startswith(
        "In fiscal year 2024 (McKesson Corp) and fiscal year 2023 (TE Connectivity plc),"
    )
    assert q.endswith("generate compared with TE Connectivity plc?")


def test_a_growth_question_moves_both_years() -> None:
    assert "between fiscal 2022 and fiscal 2023?" in lr.corrected_question(GROWTH)


def test_a_substitution_that_does_not_match_the_gold_question_is_an_error() -> None:
    with pytest.raises(ValueError, match="does not occur"):
        lr.corrected_question({**NUM, "question": "What was Salesforce's cash flow in 2022?"})


def test_every_listed_item_has_a_spec() -> None:
    assert len(lr.SPECS) == 14
    assert set(lr.SPECS) == {
        "num-0067", "num-0202", "num-0206", "nar-033", "num-0008", "num-0016", "num-0042",
        "num-0074", "num-0084", "num-0103", "num-0129", "num-0198", "num-0209", "nar-030",
    }  # fmt: skip


# --- the sheet and the promote path ------------------------------------------------------------


def build(tmp: Path) -> Path:
    sets = tmp / "eval" / "sets"
    sets.mkdir(parents=True)
    numeric = [NUM, CMP, {**GROWTH, "id": "num-9999", "question": "unrelated 2021"}]
    (sets / "numeric_auto.jsonl").write_text("".join(json.dumps(r) + "\n" for r in numeric))
    narrative = {"id": "nar-033", "question": "In Salesforce's fiscal 2021 10-K risk factors, what?",
                 "cik": 1108524, "fiscal_year": 2021, "gold_points": ["a"]}  # fmt: skip
    (sets / "narrative.jsonl").write_text(json.dumps(narrative) + "\n")
    lines = []
    for name in ("narrative.jsonl", "numeric_auto.jsonl"):
        digest = hashlib.sha256((sets / name).read_bytes()).hexdigest()
        lines.append(f"{digest}  eval/sets/{name}\n")
    (sets / "CHECKSUMS").write_text("".join(lines))
    return tmp


def ids_of(sheet: Path) -> frozenset[str]:
    return frozenset(i.id for i in lr.parse_sheet(sheet.read_text()))


def sheet_for(root: Path, decisions: dict[str, str]) -> Path:
    rows = {}
    for name in ("numeric_auto.jsonl", "narrative.jsonl"):
        for ln in (root / "eval" / "sets" / name).read_text().splitlines():
            r = json.loads(ln)
            rows[r["id"]] = (name, r)
    items = []
    for i, d in decisions.items():
        name, r = rows[i]
        corrected = {"num-0067": lr.corrected_question(NUM), "num-0202": lr.corrected_question(CMP),
                     "nar-033": r["question"].replace("fiscal 2021", "fiscal 2022")}[i]  # fmt: skip
        items.append(lr.Item(i, name, "dev", r["question"], corrected, d))
    path = root / "review.md"
    path.write_text(lr.render_sheet(items, details={}))
    return path


def test_the_sheet_round_trips_and_starts_pending() -> None:
    item = lr.Item("num-0067", "numeric_auto.jsonl", "dev", "old q?", "new q?", "pending")
    text = lr.render_sheet([item], details={"num-0067": ["- Period end (gold): 2023-01-31"]})
    assert "- Decision: pending" in text and "- Period end (gold): 2023-01-31" in text
    assert lr.parse_sheet(text) == [item]


def test_promote_refuses_while_any_decision_is_pending(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "accept", "num-0202": "pending"})
    before = (root / "eval/sets/numeric_auto.jsonl").read_bytes()
    with pytest.raises(ValueError, match="pending"):
        lr.promote(root, sheet, verified_by="S", expected=ids_of(sheet))
    assert (root / "eval/sets/numeric_auto.jsonl").read_bytes() == before


def test_promote_rewrites_only_the_question_of_accepted_items_and_rechecksums(
    tmp_path: Path,
) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "accept", "num-0202": "reject", "nar-033": "accept"})
    old = {
        r["id"]: r
        for r in map(json.loads, (root / "eval/sets/numeric_auto.jsonl").read_text().splitlines())
    }
    changed = lr.promote(root, sheet, verified_by="S", expected=ids_of(sheet))
    assert sorted(changed) == ["nar-033", "num-0067"]
    new = {
        r["id"]: r
        for r in map(json.loads, (root / "eval/sets/numeric_auto.jsonl").read_text().splitlines())
    }
    assert new["num-0067"]["question"].endswith("fiscal year 2023?")
    assert {k: v for k, v in new["num-0067"].items() if k != "question"} == {
        k: v for k, v in old["num-0067"].items() if k != "question"
    }
    assert new["num-0202"] == old["num-0202"] and new["num-9999"] == old["num-9999"]
    nar = json.loads((root / "eval/sets/narrative.jsonl").read_text())
    assert "fiscal 2022 10-K" in nar["question"] and nar["gold_points"] == ["a"]
    from eval.check_gold import main as check

    assert check(["--root", str(root)]) == 0


def test_an_edited_question_is_what_gets_written(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "edit"})
    sheet.write_text(
        sheet.read_text().replace(
            "fiscal year 2023?", "fiscal year 2023 (year ended January 31, 2023)?"
        )
    )
    lr.promote(root, sheet, verified_by="S", expected=ids_of(sheet))
    row = json.loads((root / "eval/sets/numeric_auto.jsonl").read_text().splitlines()[0])
    assert row["question"].endswith("(year ended January 31, 2023)?")


def test_promote_refuses_when_the_gold_question_is_not_the_one_reviewed(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "accept"})
    sheet.write_text(
        sheet.read_text().replace(
            "Salesforce, Inc. in fiscal year 2022?", "x in fiscal year 2022?", 1
        )
    )
    with pytest.raises(ValueError, match="no longer the question"):
        lr.promote(root, sheet, verified_by="S", expected=ids_of(sheet))


def test_promote_refuses_when_gold_no_longer_matches_checksums(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "accept"})
    with (root / "eval/sets/numeric_auto.jsonl").open("a") as f:
        f.write("\n")
    with pytest.raises(ValueError, match="CHECKSUMS"):
        lr.promote(root, sheet, verified_by="S", expected=ids_of(sheet))


def test_promote_needs_a_reviewer_name(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "accept"})
    with pytest.raises(ValueError, match="verified-by"):
        lr.promote(root, sheet, verified_by="  ")


def test_an_unknown_decision_word_is_refused(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "maybe"})
    with pytest.raises(ValueError, match="decision"):
        lr.promote(root, sheet, verified_by="S", expected=ids_of(sheet))


def test_an_edited_sheet_cannot_reach_another_row_or_file(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "accept"})
    with pytest.raises(ValueError, match="exactly"):  # a sheet cut down to one item
        lr.promote(root, sheet, verified_by="S")
    text = sheet.read_text().replace("(numeric_auto.jsonl, dev)", "(narrative.jsonl, dev)")
    sheet.write_text(text)
    with pytest.raises(ValueError, match="not the one"):
        lr.promote(root, sheet, verified_by="S", expected=ids_of(sheet))


def test_accept_needs_the_generated_text(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "accept"})
    sheet.write_text(sheet.read_text().replace("fiscal year 2023?", "fiscal year 2099?"))
    with pytest.raises(ValueError, match="use `edit`"):
        lr.promote(root, sheet, verified_by="S", expected=ids_of(sheet))


def test_a_sheet_that_lost_a_line_is_refused_cleanly(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "accept"})
    sheet.write_text(sheet.read_text().replace("- Decision: accept\n", ""))
    with pytest.raises(ValueError, match="lost its"):
        lr.promote(root, sheet, verified_by="S", expected=frozenset({"num-0067"}))


def test_a_gold_file_without_a_final_newline_is_refused(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "accept"})
    path = root / "eval/sets/numeric_auto.jsonl"
    path.write_text(path.read_text().rstrip("\n"))
    sums = root / "eval/sets/CHECKSUMS"
    sums.write_text(
        "".join(
            f"{hashlib.sha256((root / n).read_bytes()).hexdigest()}  {n}\n"
            for n in ("eval/sets/narrative.jsonl", "eval/sets/numeric_auto.jsonl")
        )
    )
    with pytest.raises(ValueError, match="plain newline"):
        lr.promote(root, sheet, verified_by="S", expected=ids_of(sheet))


def test_the_applied_log_keeps_earlier_runs(tmp_path: Path) -> None:
    root = build(tmp_path)
    sheet = sheet_for(root, {"num-0067": "accept"})
    lr.promote(root, sheet, verified_by="S", expected=ids_of(sheet))
    log = root / lr.APPLIED
    log.write_text(json.dumps([{"verified_by": "earlier"}]))
    sheet2 = sheet_for(root, {"num-0202": "accept"})
    lr.promote(root, sheet2, verified_by="S", expected=ids_of(sheet2))
    assert [r["verified_by"] for r in json.loads(log.read_text())] == ["earlier", "S"]
