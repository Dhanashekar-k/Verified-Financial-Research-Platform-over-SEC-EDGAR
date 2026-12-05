"""The delete-then-append writes of `Lake` on a SQLite Iceberg catalog."""

from __future__ import annotations

from datetime import date
from typing import Any

from pipelines.ingest.companyfacts import company_facts, parse_companyfacts
from pipelines.ingest.lake import Lake
from tests.support.ingest_fixtures import companyfacts_json, fact

ACC = "0000000001-26-000001"
ACC2 = "0000000001-27-000001"


def rows_for(*facts: dict[str, Any]) -> list[dict[str, Any]]:
    doc = parse_companyfacts(companyfacts_json(1, list(facts)))
    result = company_facts(1, doc, "1231", {ACC: date(2025, 12, 31)})
    return result.rows[ACC]


def fy(value: int, year: int = 2025) -> dict[str, Any]:
    return fact(
        "Revenues", "2025-12-31", value, ACC, year, "FY", "10-K", "2026-02-01", "2025-01-01"
    )


def stored(lake: Lake) -> list[dict[str, Any]]:
    return lake.table("facts").scan().to_arrow().to_pylist()


def test_the_same_facts_written_twice_are_stored_once(lake: Lake) -> None:
    rows = rows_for(fy(100))

    lake.replace_facts(rows, [], {2025})
    lake.replace_facts(rows, [], {2025})

    assert len(stored(lake)) == 1


def test_a_changed_value_replaces_the_row_and_deleted_ids_go(lake: Lake) -> None:
    first = rows_for(fy(100))
    lake.replace_facts(first, [], {2025})

    lake.replace_facts(rows_for(fy(120)), [], {2025})
    (row,) = stored(lake)
    assert str(row["value"]) == "120.0000"

    lake.replace_facts([], [row["fact_id"]], {2025})
    assert stored(lake) == []


def test_a_row_in_the_neighbouring_fiscal_year_partition_is_still_replaced(lake: Lake) -> None:
    # the batch build labelled the same fact fiscal year 2024; the refresh labels it 2025
    old = rows_for(fy(100))
    old[0] = {**old[0], "fiscal_year": 2024}
    lake.replace_facts(old, [], {2024})

    lake.replace_facts(rows_for(fy(100)), [], {2025})

    assert [r["fiscal_year"] for r in stored(lake)] == [2025]


def test_chunks_of_a_reparsed_accession_are_replaced_even_if_the_filings_year_moved(
    lake: Lake,
) -> None:
    def chunk(i: int, year: int) -> dict[str, Any]:
        return {
            "chunk_id": f"{ACC}#1#{i:04d}", "cik": 1, "accession": ACC, "form": "10-K",
            "fiscal_year": year, "fiscal_period": "FY", "section": "1", "section_title": "t",
            "chunk_index": i, "text": f"text {i}", "n_tokens": 50, "is_table": False,
            "source_url": "u", "anchor": None, "page": None, "doc_source": "edgar_html",
        }  # fmt: skip

    lake.replace_chunks([chunk(0, 2024), chunk(1, 2024)], existing={}, new_years=[2024])
    # an earlier run crashed after committing filings with the NEW year (2025)
    lake.replace_chunks([chunk(0, 2025)], existing={ACC: 2025}, new_years=[2025])

    rows = lake.table("chunks").scan().to_arrow().to_pylist()
    assert [(r["chunk_id"], r["fiscal_year"]) for r in rows] == [(f"{ACC}#1#0000", 2025)]
