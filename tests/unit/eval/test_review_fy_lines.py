"""The reviewer's own-label and cover-date lines (ADR-087): added before each Verdict, never
touching one, and idempotent."""

from __future__ import annotations

from eval.gen import review_fy_lines as rf

SHEET = """# sheet

### 1. av2-A4-014 (A4)
- Question: What was Salesforce's operating cash flow for fiscal year 2022?
- Verdict: agree

### 2. av2-A1-003 (A1)
- Question: Disney revenue in fiscal year 2022?
- Verdict: pending

## F1 missing-fact check (1 rows)

### F1-1. av2-F1-001 (F1)
- Question: x
- Verdict: disagree
"""


def lookup(cik: int, key: int) -> tuple[str, str | None, str | None]:
    return {1108524: ("Salesforce, Inc.", "0001108524-22-000013", "January 31, 2022")}.get(
        cik, ("Walt Disney Co", "0001744489-22-000213", None)
    )


def test_each_row_gets_its_line_before_its_verdict_and_verdicts_are_untouched() -> None:
    lines = {
        "av2-A4-014": [rf.year_lines(1108524, 2021, lookup)],
        "av2-A1-003": [rf.year_lines(1744489, 2022, lookup)],
        "av2-F1-001": [rf.year_lines(1744489, 2022, lookup)],
    }
    out = rf.insert_lines(SHEET, lines)
    assert (
        "Salesforce, Inc.: fiscal year 2022 (project key 2021; its label is the year it ends in, "
        "one more than the project key)" in out
    )
    assert "10-K cover: fiscal year ended January 31, 2022 (10-K 0001108524-22-000013)" in out
    assert "cover date not read" in out  # said, not skipped
    assert [ln for ln in out.splitlines() if ln.startswith("- Verdict:")] == [
        "- Verdict: agree",
        "- Verdict: pending",
        "- Verdict: disagree",
    ]
    rows = out.split("### ")[1:]
    assert all(r.index(rf.MARK) < r.index("- Verdict:") for r in rows)


def test_running_it_twice_changes_nothing() -> None:
    lines = {"av2-A4-014": [rf.year_lines(1108524, 2021, lookup)]}
    once = rf.insert_lines(SHEET, lines)
    assert rf.insert_lines(once, lines) == once


def test_an_unshifted_company_label_is_its_key() -> None:
    text = rf.year_lines(
        354950, 2021, lambda c, k: ("Home Depot", "0000354950-22-000010", "January 30, 2022")
    )
    assert (
        "fiscal year 2021 (project key 2021; its label is the same number as the project key"
        in text
    )
