"""ADR-087: a year label is the company's own (DEI), never the calendar year of a period end."""

from __future__ import annotations

import json
from pathlib import Path

from app.engine.plan.fiscal_labels import fiscal_key, label_shift, own_label
from eval.fy_labels_scan import (
    build_shifts,
    company_shift,
    parse_cover_date,
    parse_dei_fiscal_year,
)

SALESFORCE = 1108524
HOME_DEPOT = 354950
APPLE = 320193


def _rows(cik: int, triples: list[tuple[int | None, int, str]]) -> list[dict[str, object]]:
    return [
        {"cik": cik, "dei": dei, "key": key, "period_end": pe, "accession": f"a{i}"}
        for i, (dei, key, pe) in enumerate(triples)
    ]


def test_parse_dei_inline_xbrl_with_nested_span() -> None:
    html = (
        '<ix:nonNumeric name="dei:DocumentFiscalYearFocus" id="x1"><span>2022</span>'
        "</ix:nonNumeric>"
    )
    assert parse_dei_fiscal_year(html) == 2022
    assert parse_dei_fiscal_year("<html>no xbrl</html>") is None


def test_parse_cover_date() -> None:
    html = "<p>For the fiscal year ended&#160; February 1 , 2020 OR</p>"
    assert parse_cover_date(html) == "February 1, 2020"


def test_end_year_namer_gets_shift_one() -> None:
    # Salesforce: the year ended 2022-01-31 is its fiscal 2022, the project key is 2021
    ev = _rows(SALESFORCE, [(2020, 2019, "2020-01-31"), (2022, 2021, "2022-01-31"),
                            (2023, 2022, "2023-01-31")])  # fmt: skip
    assert company_shift(ev) == (1, "verified")


def test_start_year_namer_and_december_control_get_shift_zero() -> None:
    hd = _rows(HOME_DEPOT, [(2021, 2021, "2022-01-31"), (2020, 2020, "2021-01-31")])
    assert company_shift(hd) == (0, "verified")
    aapl = _rows(APPLE, [(2022, 2022, "2022-09-30"), (2023, 2023, "2023-09-30")])
    assert company_shift(aapl)[0] == 0


def test_a_dei_typo_is_not_voted_and_a_single_filing_is_unverified() -> None:
    # Seagate-style 2027 on a 2025 period; the other filings still decide
    ev = _rows(1137789, [(2025, 2025, "2025-06-30"), (2024, 2024, "2024-06-30"),
                         (2027, 2025, "2025-06-30")])  # fmt: skip
    assert company_shift(ev) == (0, "verified")
    assert company_shift(_rows(5, [(2022, 2021, "2022-01-31")])) == (0, "unverified")
    assert company_shift(_rows(5, [(None, 2021, "2022-01-31")])) == (0, "unverified")


def test_a_minority_filing_does_not_flip_the_shift() -> None:
    ev = _rows(SALESFORCE, [(2020, 2019, "2020-01-31"), (2022, 2021, "2022-01-31"),
                            (2025, 2025, "2026-01-31")])  # fmt: skip
    shift, status = company_shift(ev)
    assert (shift, status) == (1, "verified_with_dissent")
    shifts, _ = build_shifts(ev)
    assert shifts == {SALESFORCE: 1}


def test_label_helpers_round_trip(tmp_path: Path) -> None:
    table = tmp_path / "shift.json"
    table.write_text(json.dumps({"shifts": {str(SALESFORCE): 1}}))
    assert label_shift(SALESFORCE, table) == 1
    assert own_label(SALESFORCE, 2021, table) == 2022
    assert fiscal_key(SALESFORCE, 2022, table) == 2021
    assert label_shift(HOME_DEPOT, table) == 0
    assert fiscal_key(None, 2022, table) == 2022


def test_the_cover_date_is_found_after_a_long_inline_xbrl_header() -> None:
    from eval.fy_labels_scan import parse_cover_date

    header = "<ix:header>" + "<ix:hidden>x</ix:hidden>" * 40_000 + "</ix:header>"
    doc = header + "<p>For the fiscal year ended <b>October&#160;1, 2022</b> or</p>"
    assert len(header) > 400_000
    assert parse_cover_date(doc) == "October 1, 2022"
