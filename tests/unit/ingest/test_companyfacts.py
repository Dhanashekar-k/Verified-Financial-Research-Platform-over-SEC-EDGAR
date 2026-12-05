"""companyfacts -> curated.facts rows through the M1 reference, without the lake or the network."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from pipelines.ingest.companyfacts import (
    company_facts,
    parse_companyfacts,
    qtrs_of,
    served,
)
from pipelines.ingest.spark_hash import fact_id, fact_key
from tests.support.ingest_fixtures import companyfacts_json, fact

ORIG, N1, N2 = "0000000001-25-000001", "0000000001-26-000001", "0000000001-27-000001"


def doc(*facts: dict[str, Any]) -> dict[str, Any]:
    return parse_companyfacts(companyfacts_json(1, list(facts)))


def rev(accn: str, val: Any, fy: int, filed: str, end: str = "2024-12-31") -> dict[str, Any]:
    return fact("Revenues", end, val, accn, fy, "FY", "10-K", filed, f"{end[:4]}-01-01")


FY24 = fact_key(1, "Revenues", "us-gaap", date(2024, 12, 31), 4, "USD")


def test_qtrs_follow_the_duration_in_quarters() -> None:
    assert qtrs_of(None, "2024-12-31") == 0
    assert qtrs_of("2024-10-01", "2024-12-31") == 1
    assert qtrs_of("2024-01-01", "2024-06-30") == 2
    assert qtrs_of("2024-01-01", "2024-09-30") == 3
    assert qtrs_of("2024-01-01", "2024-12-31") == 4
    assert qtrs_of("2024-01-01", "2024-01-20") is None  # not a reporting period


def test_values_keep_exact_decimals() -> None:
    parsed = parse_companyfacts(
        b'{"facts": {"us-gaap": {"EPS": {"units": {"USD/shares": [{"val": 0.1}]}}}}}'
    )

    assert parsed["facts"]["us-gaap"]["EPS"]["units"]["USD/shares"][0]["val"] == Decimal("0.1")


def test_a_new_original_fact_is_one_row_with_both_flags_and_the_spark_ids() -> None:
    result = company_facts(
        1, doc(rev(ORIG, 100, 2024, "2025-02-01")), "1231", {ORIG: date(2024, 12, 31)}
    )

    (row,) = result.rows[ORIG]
    assert row["fact_key"] == FY24 and row["fact_id"] == fact_id(FY24, ORIG)
    assert (row["is_latest"], row["is_original"], row["n_versions"]) == (True, True, 1)
    assert (row["fiscal_year"], row["fiscal_period"], row["calendar_frame"]) == (
        2024,
        "FY",
        "CY2024",
    )
    assert row["value"] == Decimal("100.0000") and row["is_custom"] is False
    assert result.deletes[ORIG] == []


def test_a_restatement_splits_into_latest_and_original_and_is_flagged() -> None:
    d = doc(rev(ORIG, 100, 2024, "2025-02-01"), rev(N1, 110, 2025, "2026-02-01"))

    result = company_facts(1, d, "1231", {N1: date(2025, 12, 31)})

    rows = {r["accession"]: r for r in result.rows[N1]}
    assert set(rows) == {ORIG, N1}
    assert (rows[N1]["is_latest"], rows[N1]["is_original"]) == (True, False)
    assert (rows[ORIG]["is_latest"], rows[ORIG]["is_original"]) == (False, True)
    assert rows[N1]["is_restated"] and rows[ORIG]["n_versions"] == 2
    assert result.deletes[N1] == []


def test_a_second_restatement_deletes_the_version_that_stopped_being_latest() -> None:
    d = doc(
        rev(ORIG, 100, 2024, "2025-02-01"),
        rev(N1, 110, 2025, "2026-02-01"),
        rev(N2, 120, 2026, "2027-02-01"),
    )

    result = company_facts(1, d, "1231", {N2: date(2026, 12, 31)})

    assert {r["accession"]: r["is_latest"] for r in result.rows[N2]} == {ORIG: False, N2: True}
    assert result.deletes[N2] == [fact_id(FY24, N1)]  # the loader removes this id


def test_a_restatement_back_to_the_original_value_collapses_to_one_row() -> None:
    d = doc(rev(ORIG, 100, 2024, "2025-02-01"), rev(N1, 100, 2025, "2026-02-01"))

    result = company_facts(1, d, "1231", {N1: date(2025, 12, 31)})

    (row,) = result.rows[N1]
    assert row["accession"] == ORIG and row["is_latest"] and row["is_original"]
    assert result.deletes[N1] == [fact_id(FY24, N1)]


def test_a_derived_q4_belongs_to_the_filing_of_its_fy_parent_and_cites_both_parents() -> None:
    nine = fact(
        "Revenues",
        "2025-09-30",
        700,
        "0000000001-25-000050",
        2025,
        "Q3",
        "10-Q",
        "2025-11-01",
        "2025-01-01",
    )
    d = doc(nine, rev(N1, 1000, 2025, "2026-02-01", "2025-12-31"))

    result = company_facts(1, d, "1231", {N1: date(2025, 12, 31)})

    q4 = next(r for r in result.rows[N1] if r["fiscal_period"] == "Q4")
    assert q4["value"] == Decimal("300.0000") and q4["accession"] == N1
    nm = fact_key(1, "Revenues", "us-gaap", date(2025, 9, 30), 3, "USD")
    fy = fact_key(1, "Revenues", "us-gaap", date(2025, 12, 31), 4, "USD")
    assert q4["derived_from"] == [
        fact_id(fy, N1),
        fact_id(nm, "0000000001-25-000050"),
    ]
    assert q4["fact_id"] == fact_id(q4["fact_key"], N1, "0000000001-25-000050")  # ADR-022


def test_a_late_nine_month_amendment_retriggers_the_derived_q4() -> None:
    nine = fact(
        "Revenues",
        "2025-09-30",
        700,
        "0000000001-25-000050",
        2025,
        "Q3",
        "10-Q",
        "2025-11-01",
        "2025-01-01",
    )
    amended = fact(
        "Revenues",
        "2025-09-30",
        690,
        "0000000001-26-000077",
        2026,
        "Q3",
        "10-Q/A",
        "2026-03-01",
        "2025-01-01",
    )
    d = doc(nine, amended, rev(N1, 1000, 2025, "2026-02-01", "2025-12-31"))

    result = company_facts(1, d, "1231", {"0000000001-26-000077": date(2025, 9, 30)})

    q4 = [r for r in result.rows["0000000001-26-000077"] if r["fiscal_period"] == "Q4"]
    assert [(str(r["value"]), r["accession"]) for r in q4] == [("310.0000", N1)]  # FY 1000 - 9M 690
    # the 10-Q/A's own 9M restatement is a row of the same call
    assert any(
        r["accession"] == "0000000001-26-000077" for r in result.rows["0000000001-26-000077"]
    )


def test_an_accession_companyfacts_does_not_know_yet_is_reported_missing() -> None:
    result = company_facts(
        1, doc(rev(ORIG, 100, 2024, "2025-02-01")), "1231", {N1: date(2025, 12, 31)}
    )

    assert result.missing == {N1} and result.rows[N1] == [] and result.deletes[N1] == []


def test_the_served_filter_is_the_exports() -> None:
    d = doc(
        rev(ORIG, 100, 2024, "2025-02-01"),
        fact("Odd", "2024-12-31", 5, ORIG, 2024, "FY", "10-K", "2025-02-01", uom="acre"),
        fact(
            "EntityPublicFloat",
            "2024-06-30",
            9,
            ORIG,
            2024,
            "FY",
            "10-K",
            "2025-02-01",
            uom="USD",
            taxonomy="dei",
        ),
        fact(
            "Other",
            "2024-12-31",
            5,
            ORIG,
            2024,
            "FY",
            "10-K",
            "2025-02-01",
            uom="USD",
            taxonomy="ecd",
        ),
    )

    rows = company_facts(1, d, "1231", {ORIG: date(2024, 12, 31)}).rows[ORIG]

    assert {(r["taxonomy"], r["tag"]) for r in rows} == {
        ("us-gaap", "Revenues"), ("us-gaap", "Odd"), ("dei", "EntityPublicFloat"), ("ecd", "Other"),
    }  # fmt: skip
    assert {(r["taxonomy"], r["tag"]) for r in served(rows)} == {
        ("us-gaap", "Revenues"),
        ("dei", "EntityPublicFloat"),
    }


def test_forms_other_than_10k_and_10q_are_ignored() -> None:
    eightk = fact(
        "Revenues",
        "2024-12-31",
        5,
        "0000000001-25-000999",
        2024,
        "FY",
        "8-K",
        "2025-02-01",
        "2024-01-01",
    )

    result = company_facts(1, doc(eightk), "1231", {"0000000001-25-000999": date(2024, 12, 31)})

    assert result.missing == {"0000000001-25-000999"}


def test_the_output_does_not_depend_on_the_order_of_the_input() -> None:
    facts = [rev(ORIG, 100, 2024, "2025-02-01"), rev(N1, 110, 2025, "2026-02-01")]

    a = company_facts(1, doc(*facts), "1231", {N1: date(2025, 12, 31)})
    b = company_facts(1, doc(*reversed(facts)), "1231", {N1: date(2025, 12, 31)})

    key = lambda r: r["fact_id"]  # noqa: E731
    assert sorted(a.rows[N1], key=key) == sorted(b.rows[N1], key=key)


@pytest.mark.parametrize("bad", [b"[]", b"3"])
def test_a_companyfacts_body_that_is_not_an_object_is_rejected(bad: bytes) -> None:
    with pytest.raises(ValueError):
        parse_companyfacts(bad)


def test_json_roundtrip_helper_is_valid() -> None:
    assert json.loads(companyfacts_json(1, [rev(ORIG, 1, 2024, "2025-02-01")]))["cik"] == 1
