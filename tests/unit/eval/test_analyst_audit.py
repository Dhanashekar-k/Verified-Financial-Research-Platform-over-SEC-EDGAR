"""ADR-092: the audited book, and the generator fixing only the picks it changes."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from eval.gen.analyst.audit import audit_book
from eval.gen.analyst.book import ValueBook
from eval.gen.analyst.source import CompanyInfo, InMemoryFactSource
from eval.gen.make_numeric_set import Value
from eval.gen.numeric_policy import Fact, Versioned
from tests.unit.eval import analyst_stub as st
from tests.unit.eval.analyst_run import run

END = date(2022, 12, 31)
ACC = "0000000001-23-000001"


def fact(tag: str, value: int, fid: int, *, acc: str = ACC, qtrs: int = 0, cik: int = 1) -> Fact:
    return Fact(
        fact_id=fid,
        cik=cik,
        tag=tag,
        taxonomy="us-gaap",
        uom="USD",
        qtrs=qtrs,
        period_start=date(2022, 1, 1) if qtrs else None,
        period_end=END,
        fiscal_year=2022,
        fiscal_period="FY",
        value=Decimal(value),
        accession=acc,
        form="10-K",
        filed=date(2023, 2, 1),
        is_latest=True,
        is_original=True,
        is_restated=False,
    )


def value(metric: str, f: Fact, fp: str = "FY") -> Value:
    return Value(
        metric,
        f.cik,
        2022,
        fp,
        f.value,
        "USD",
        END,
        "reported",
        (Versioned(f, None, "as_filed"),),
        "single_candidate",
    )


def source(
    facts: list[Fact], labelled: dict[str, list[tuple[str, str, str]]]
) -> InMemoryFactSource:
    return InMemoryFactSource(
        fact_rows=facts,
        company_rows=[CompanyInfo(1, "Fakeco", "FK", 3000, "1231")],
        pre_labels={
            acc: {s: [(t, lbl) for t, lbl, st_ in rows if st_ == s] for s in ("BS", "IS", "CF")}
            for acc, rows in labelled.items()
        },
    )


@pytest.fixture
def world() -> tuple[ValueBook, InMemoryFactSource]:
    chain = fact("LongTermDebtCurrent", 399, 1)
    cp = fact("ShortTermBorrowings", 2373, 2)
    cost = fact("CostOfGoodsAndServicesSold", 22, 3, qtrs=4)
    sales = fact("RevenueFromContractWithCustomerExcludingAssessedTax", 8600, 4, qtrs=4)
    other_acc = "0000000002-23-000001"
    single = fact("DebtCurrent", 50, 5, acc=other_acc, cik=2)
    subtotal_acc = "0000000003-23-000001"
    parts = fact("LongTermDebtCurrent", 7, 6, acc=subtotal_acc, cik=3)
    book = ValueBook(
        values={
            ("current_debt", 1, 2022, "FY"): value("current_debt", chain),
            ("cost_of_revenue", 1, 2022, "FY"): value("cost_of_revenue", cost),
            ("revenue", 1, 2022, "FY"): value("revenue", sales),
            ("current_debt", 2, 2022, "FY"): value("current_debt", single),
            ("current_debt", 3, 2022, "FY"): value("current_debt", parts),
            ("current_debt", 1, 2022, "Q4"): value("current_debt", chain, "Q4"),
        }
    )
    src = source(
        [
            chain,
            cp,
            cost,
            sales,
            single,
            parts,
            fact("ShortTermBorrowings", 1, 7, acc=subtotal_acc, cik=3),
        ],
        {
            ACC: [
                ("ShortTermBorrowings", "Loans and notes payable", "BS"),
                ("LongTermDebtCurrent", "Current maturities of long-term debt", "BS"),
                ("CostOfGoodsAndServicesSold", "Cost of revenues from clean coal activities", "IS"),
            ],
            other_acc: [("DebtCurrent", "Current debt", "BS")],
            subtotal_acc: [
                ("LongTermDebtCurrent", "Current maturities", "BS"),
                ("ShortTermBorrowings", "Total Short-term Debt", "BS"),
            ],
        },
    )
    return book, src


def test_current_debt_becomes_the_sum_of_the_printed_parts(world) -> None:
    book, src = world
    new, log = audit_book(book, src)
    v = new.values[("current_debt", 1, 2022, "FY")]
    assert v.value == Decimal(2772) and v.kind == "derived"
    assert {i.fact.tag for i in v.inputs} == {"LongTermDebtCurrent", "ShortTermBorrowings"}
    assert log.entries[("current_debt", 1, 2022, "FY")]["action"] == "corrected"


def test_a_single_line_is_kept_as_the_same_object(world) -> None:
    book, src = world
    new, _ = audit_book(book, src)
    key = ("current_debt", 2, 2022, "FY")
    assert new.values[key] is book.values[key]


def test_a_subtotal_or_an_activity_line_removes_the_value(world) -> None:
    book, src = world
    new, log = audit_book(book, src)
    assert ("current_debt", 3, 2022, "FY") not in new.values
    assert ("cost_of_revenue", 1, 2022, "FY") not in new.values
    assert log.entries[("current_debt", 3, 2022, "FY")]["reason"] == "subtotal"
    assert log.entries[("cost_of_revenue", 1, 2022, "FY")]["reason"] == (
        "label_names_an_activity_or_segment"
    )


def test_everything_else_is_untouched_and_the_input_book_is_not_mutated(world) -> None:
    book, src = world
    before = dict(book.values)
    new, _ = audit_book(book, src)
    assert book.values == before
    assert new.values[("revenue", 1, 2022, "FY")] is book.values[("revenue", 1, 2022, "FY")]
    assert (
        new.values[("current_debt", 1, 2022, "Q4")] is book.values[("current_debt", 1, 2022, "Q4")]
    )


def test_the_log_counts_by_metric_and_action(world) -> None:
    book, src = world
    _, log = audit_book(book, src)
    assert log.count() == {
        "cost_of_revenue": {"removed:label_names_an_activity_or_segment": 1},
        "current_debt": {"corrected": 1, "kept": 1, "removed:subtotal": 1},
    }


def test_a_filing_with_no_face_lines_fails_closed(world) -> None:
    book, src = world
    empty = InMemoryFactSource(fact_rows=src.fact_rows, company_rows=src.company_rows)
    new, log = audit_book(book, empty)
    assert ("current_debt", 2, 2022, "FY") not in new.values
    assert log.entries[("current_debt", 2, 2022, "FY")]["reason"] == "face_lines_unknown"


# --- the generator: only the changed picks move --------------------------------------------------

MODIFIED = {c.cik for c in st.companies() if c.cik % 5 == 0}
# other companies whose only cost line is an activity component (Gallagher's case)
MODIFIED_COST = {c.cik for c in st.companies() if c.cik % 7 == 0 and c.cik % 5 != 0}
DEBT = {"current_debt", "debt_to_equity", "debt_to_assets", "total_debt"}
COST = {"cost_of_revenue", "inventory_turnover"}  # the stub reports gross profit, never derives it
AUDITED_FAMILIES = "abcdfg"  # family E (text rows) is never audited


def with_commercial_paper() -> InMemoryFactSource:
    """Every FY balance sheet of a fifth of the companies also prints a "Commercial paper" line."""
    src = st.build()
    extra: list[Fact] = []
    nid = 10_000_000
    for f in src.fact_rows:
        tag = f.tag
        if (
            f.cik in MODIFIED
            and tag in ("DebtCurrent", "LongTermDebtCurrent")
            and f.fiscal_period == "FY"
            and f.is_original
        ):
            nid += 1
            extra.append(replace(f, fact_id=nid, tag="CommercialPaper", value=f.value / 2))
            src.pre[f.accession]["BS"].add("CommercialPaper")
        if f.cik in MODIFIED_COST and tag == "CostOfRevenue" and f.fiscal_period == "FY":
            src.pre_labels.setdefault(f.accession, {}).setdefault("IS", []).append(
                (tag, "Cost of revenues from clean coal activities")
            )
    src.fact_rows.extend(extra)
    return src


def rows_of(drafts: Path, family: str) -> list[dict]:
    path = drafts / "analyst_v2" / f"family_{family}.jsonl"
    return [json.loads(ln) for ln in path.read_text().splitlines() if ln.strip()]


@pytest.fixture(scope="module")
def two_runs(tmp_path_factory: pytest.TempPathFactory):
    src = with_commercial_paper()
    _, before = run(tmp_path_factory.mktemp("before"), src, audit=False)
    res, after = run(tmp_path_factory.mktemp("after"), src, audit=True)
    return before, after, res


def test_family_e_is_never_touched(two_runs) -> None:
    before, after, _ = two_runs
    name = "family_e.jsonl"
    assert (before / "analyst_v2" / name).read_bytes() == (after / "analyst_v2" / name).read_bytes()


def test_ids_and_order_do_not_move_in_any_audited_family(two_runs) -> None:
    before, after, _ = two_runs
    for fam in AUDITED_FAMILIES:
        assert [r["id"] for r in rows_of(before, fam)] == [r["id"] for r in rows_of(after, fam)]


def metrics_of(row: dict) -> set[str]:
    """A row's metrics; a conversation's are those of its turns."""
    return set(row.get("metrics", [])) | {m for t in row.get("turns", []) for m in t["metrics"]}


def uses_the_rule(row: dict) -> bool:
    m, ciks = metrics_of(row), set(row["ciks"])
    return bool((m & DEBT and ciks & MODIFIED) or (m & COST and ciks & MODIFIED_COST))


def test_only_rows_that_rest_on_a_modified_line_change(two_runs) -> None:
    before, after, _ = two_runs
    changed = {fam: 0 for fam in AUDITED_FAMILIES}
    for fam in AUDITED_FAMILIES:
        for old, new in zip(rows_of(before, fam), rows_of(after, fam), strict=True):
            if old == new:
                continue
            changed[fam] += 1
            assert uses_the_rule(old), old["id"]
    assert changed["c"] + changed["d"] > 0


def test_no_row_keeps_a_company_whose_cost_line_is_a_component(two_runs) -> None:
    _, after, _ = two_runs
    for fam in AUDITED_FAMILIES:
        for r in rows_of(after, fam):
            assert not (metrics_of(r) & COST and set(r["ciks"]) & MODIFIED_COST), r["id"]


def test_a_row_that_never_named_a_modified_company_is_kept_even_if_its_pool_shuffled(
    two_runs,
) -> None:
    """Dropping companies from a pool reshuffles the draws that follow. A row about the same metric
    that never named a dropped company keeps its content, in D and in G."""
    before, after, _ = two_runs
    kept = [
        o
        for fam in "dg"
        for o, n in zip(rows_of(before, fam), rows_of(after, fam), strict=True)
        if metrics_of(o) & (COST | DEBT) and not uses_the_rule(o) and o == n
    ]
    assert kept


def test_a_corrected_row_carries_the_added_part(two_runs) -> None:
    before, after, res = two_runs
    audit = res.summary["text"]["audit"]
    assert audit["book"]["current_debt"]["corrected"] > 0
    in_place = [v for v in audit["slots"].values() if v["action"] == "corrected_in_place"]
    assert in_place
    olds = {r["id"]: r for r in rows_of(before, "d") + rows_of(before, "c")}
    news = {r["id"]: r for r in rows_of(after, "d") + rows_of(after, "c")}
    grew = [
        i
        for i, n in news.items()
        if n != olds[i] and "CommercialPaper" in n["source_tags"] and n["ciks"] == olds[i]["ciks"]
    ]
    assert grew, "a corrected row lists the commercial paper fact among its inputs"


def test_a_corrected_row_is_second_source_checked_on_its_new_facts(two_runs) -> None:
    _, after, _ = two_runs
    for fam in "cd":
        for r in rows_of(after, fam):
            if "CommercialPaper" in r["source_tags"]:
                assert r["second_source_check"] in ("match", "unchecked"), r["id"]


def test_the_definition_is_in_every_current_debt_question_of_family_d(two_runs) -> None:
    _, after, _ = two_runs
    asked = [r for r in rows_of(after, "d") if "current_debt" in r["metrics"]]
    assert asked
    for r in asked:
        assert "total current debt" in r["question"].lower()
        assert "short-term borrowings, commercial paper" in r["question"]
    assert not [
        r
        for r in rows_of(after, "d")
        if "current_debt" not in r["metrics"] and "Total current debt means" in r["question"]
    ]
