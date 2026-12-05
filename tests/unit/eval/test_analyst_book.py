"""The admitted-value book: face-statement rule, agreement-only revenue, restatements, Q4,
second-source drops, the F1 absence check and the tolerance rule of the gold numbers."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from eval.gen.analyst import book as bk
from eval.gen.analyst import family_f
from eval.gen.analyst.core import Cand, SecondSourceChecker, Selector
from eval.gen.analyst.gold_numbers import DAYS_ABS, accepts, make_number, tolerance
from eval.gen.analyst.metrics import METRICS, RATIOS
from eval.gen.analyst.source import InMemoryFactSource
from eval.gen.make_numeric_set import check_fact
from eval.gen.numeric_policy import Fact
from tests.unit.eval import analyst_stub as st
from tests.unit.eval.analyst_run import run

REV = METRICS["revenue"].tags[0]
D = Decimal


@pytest.fixture(scope="module")
def small() -> InMemoryFactSource:
    return st.build(n=16)


def _acc(src: InMemoryFactSource, cik: int, year: int, tag: str) -> str:
    return next(
        f.accession
        for f in src.fact_rows
        if (f.cik, f.fiscal_year, f.fiscal_period, f.tag, f.is_original)
        == (cik, year, "FY", tag, True)
    )


# --- face-statement rule ---


def test_a_tag_on_a_primary_statement_is_admitted(small) -> None:
    b = bk.build_book(small)
    assert b.get("total_assets", 1000, 2023) is not None
    assert b.get("revenue", 1000, 2023) is not None


def test_a_tag_not_on_any_primary_statement_is_dropped() -> None:
    src = st.build(n=16)
    acc = _acc(src, 1001, 2023, "Assets")
    src.pre[acc]["BS"].discard("Assets")  # shown only in the notes of that filing
    b = bk.build_book(src)
    assert b.get("total_assets", 1001, 2023) is None
    assert b.get("total_assets", 1001, 2022) is not None
    assert b.drops["not_on_primary_statement"] >= 1


def test_an_unknown_filing_fails_closed() -> None:
    src = st.build(n=16)
    del src.pre[_acc(src, 1001, 2023, "Assets")]
    b = bk.build_book(src)
    assert b.get("total_assets", 1001, 2023) is None and b.drops["face_unknown_filing"] >= 1


def test_statements_are_bs_is_cf_only() -> None:
    src = st.build(n=16)
    acc = _acc(src, 1002, 2023, "NetIncomeLoss")
    src.pre[acc]["IS"].discard("NetIncomeLoss")
    src.pre[acc]["EQ"] = {"NetIncomeLoss"}  # the statement of equity is not a face statement here
    b = bk.build_book(src)
    assert b.get("net_income", 1002, 2023) is None


# --- agreement-only revenue ---


def _two_tag_source(shown: set[str], other_value: Decimal) -> InMemoryFactSource:
    src = st.build(n=4)
    f = next(
        x
        for x in src.fact_rows
        if (x.cik, x.tag, x.fiscal_year, x.fiscal_period, x.is_original)
        == (1000, REV, 2023, "FY", True)
    )
    src.fact_rows.append(replace(f, fact_id=10**9, tag="Revenues", value=other_value))
    src.pre[f.accession]["IS"] = shown
    return src


def test_revenue_candidates_that_agree_are_admitted() -> None:
    src = _two_tag_source({REV}, _fy_value(st.build(n=4)))
    assert bk.build_book(src).get("revenue", 1000, 2023) is not None


def _fy_value(src: InMemoryFactSource) -> Decimal:
    return next(
        x.value
        for x in src.fact_rows
        if (x.cik, x.tag, x.fiscal_year, x.fiscal_period, x.is_original)
        == (1000, REV, 2023, "FY", True)
    )


def test_revenue_with_exactly_one_tag_on_the_income_statement_is_admitted() -> None:
    base = _fy_value(st.build(n=4))
    b = bk.build_book(_two_tag_source({REV}, base * 2))
    v = b.get("revenue", 1000, 2023)
    assert v is not None and v.value == base and v.resolution == "presented_on_income_statement"


def test_revenue_conflict_settled_only_by_a_top_line_rule_is_not_admitted() -> None:
    base = _fy_value(st.build(n=4))
    b = bk.build_book(_two_tag_source(set(), base * 2))  # neither tag on the face, Revenues larger
    assert b.get("revenue", 1000, 2023) is None
    assert any(k.startswith(("resolver:", "not_agreement_only:")) for k in b.drops)


def test_only_agreement_reasons_pass_the_filter(monkeypatch: pytest.MonkeyPatch) -> None:
    assert bk.AGREEMENT_ONLY == {
        "single_candidate",
        "candidates_agree",
        "presented_on_income_statement",
    }
    base = _fy_value(st.build(n=4))
    monkeypatch.setattr(bk, "AGREEMENT_ONLY", frozenset({"single_candidate"}))
    b = bk.build_book(_two_tag_source({REV}, base))  # the two tags agree: "candidates_agree"
    assert b.get("revenue", 1000, 2023) is None
    assert b.drops["not_agreement_only:candidates_agree"] == 1


def test_revenue_conflict_with_nothing_to_settle_it_is_not_admitted() -> None:
    base = _fy_value(st.build(n=4))
    b = bk.build_book(_two_tag_source(set(), base / 2))  # total below component
    assert b.get("revenue", 1000, 2023) is None


# --- restated, Q4, years ---


def test_restated_pairs_need_a_material_difference(small) -> None:
    b = bk.build_book(small)
    pairs = [
        bk.restated_pair(b, v)
        for v in b.values.values()
        if v.fiscal_period == "FY" and v.is_restated
    ]
    pairs = [p for p in pairs if p]
    assert pairs and all(p[0] != p[1] for p in pairs)
    plain = b.get("revenue", 1000, 2019)
    assert plain is not None and (bk.restated_pair(b, plain) is not None) == plain.is_restated


def test_q4_is_fy_minus_nine_months_with_both_parents(small) -> None:
    b = bk.build_book(small)
    q4 = b.get("revenue", 1000, 2023, "Q4")
    assert q4 is not None and q4.kind == "derived" and q4.resolution == "fy_minus_9m"
    fy = b.get("revenue", 1000, 2023)
    nine = next(
        f.value
        for f in small.fact_rows
        if (f.cik, f.tag, f.fiscal_year, f.fiscal_period) == (1000, REV, 2023, "9M")
    )
    assert fy is not None and q4.value == fy.value - nine and len(q4.inputs) == 2


def test_q4_needs_a_nine_month_parent_on_a_face_statement() -> None:
    src = st.build(n=8)
    nine = next(
        f
        for f in src.fact_rows
        if (f.cik, f.tag, f.fiscal_period) == (1000, REV, "9M") and f.fiscal_year == 2023
    )
    src.pre[nine.accession]["IS"].discard(REV)
    b = bk.build_book(src)
    assert (
        b.get("revenue", 1000, 2023, "Q4") is None
        and b.get("revenue", 1000, 2022, "Q4") is not None
    )


def test_no_fiscal_2026_value_is_ever_admitted() -> None:
    src = st.build(n=6, years=range(2019, 2027))
    b = bk.build_book(src)
    assert max(k[2] for k in b.values) == 2025


# --- second source ---


def test_second_source_mismatch_drops_the_item_and_is_logged(tmp_path: Path) -> None:
    src = st.build(n=100)
    bad_cik = 1003
    corrupt = {f.fact_id for f in src.fact_rows if f.cik == bad_cik}
    res, drafts = run(tmp_path, src, corrupt=corrupt, with_text=False)
    bad_ids = set(corrupt)
    for item in res.items:
        ids = (
            {i for t in item.turns for i in t.gold_fact_ids}
            if hasattr(item, "turns")
            else set(item.gold_fact_ids)
        )
        assert not ids & bad_ids  # no admitted item rests on a fact companyfacts disagrees with
    s = res.summary
    assert s["second_source_mismatches"] and s["selection_drops"]["second_source_mismatch"] >= 1
    assert {m["cik"] for m in s["second_source_mismatches"]} == {bad_cik}


def test_checker_without_a_source_marks_everything_unchecked() -> None:
    f = st.build(n=2).fact_rows[0]
    assert SecondSourceChecker(None).check("x", [f]) == "unchecked"
    assert SecondSourceChecker(None).check("x", []) == "n/a"


def test_check_fact_matches_accession_period_and_unit() -> None:
    f = Fact(
        1,
        1,
        "Assets",
        "us-gaap",
        "USD",
        0,
        None,
        date(2023, 12, 31),
        2023,
        "FY",
        D("5"),
        "a-1",
        "10-K",
        date(2024, 2, 1),
        True,
        True,
        False,
    )
    doc = {
        "facts": {
            "us-gaap": {
                "Assets": {"units": {"USD": [{"accn": "a-1", "end": "2023-12-31", "val": 5}]}}
            }
        }
    }
    assert check_fact(f, doc)[0] == "match"
    doc["facts"]["us-gaap"]["Assets"]["units"]["USD"][0]["val"] = 6
    assert check_fact(f, doc)[0] == "mismatch"


# --- F1 absence ---


def _present(src: InMemoryFactSource) -> set[tuple[int, str]]:
    from eval.gen.analyst.metrics import ABSENCE_PROBES

    tag_metric = {t: m for m, (tags, _) in ABSENCE_PROBES.items() for t in tags}
    return {(f.cik, tag_metric[f.tag]) for f in src.facts(family_f.absence_probe_tags(), 0)}


def test_f1_needs_the_company_to_lack_the_tags_in_the_facts_and_in_companyfacts() -> None:
    from eval.gen.analyst.ctx import Ctx

    src = st.build(n=40)
    book = bk.build_book(src)
    cands = family_f._f1(Ctx(book, src), _present(src))
    inventory = [c for c in cands if c.metrics == ("inventory",)]
    assert inventory and all(book.division_of(c.cik) in ("finance", "services") for c in inventory)
    cf = st.companyfacts_for(src)
    check = family_f.absence_check(cf)
    assert all(check(c) is None for c in inventory)
    victim = inventory[0]
    doc = cf(victim.cik)
    assert doc is not None
    doc["facts"]["us-gaap"]["InventoryNet"] = {"units": {}}  # companyfacts DOES report it
    assert check(victim) == "f1_present_in_companyfacts"
    assert family_f.absence_check(None)(victim) == "f1_no_second_source"
    assert family_f.absence_check(lambda cik: None)(victim) == "f1_companyfacts_missing"


def test_f1_never_asks_about_a_company_that_reports_the_item() -> None:
    from eval.gen.analyst.ctx import Ctx

    src = st.build(n=40)
    present = _present(src)
    for c in family_f._f1(Ctx(bk.build_book(src), src), present):
        assert (c.cik, c.metrics[0]) not in present


# --- selection caps ---


def _cand(i: int, cik: int, metric: str = "revenue", q: str | None = None) -> Cand:
    from eval.schemas import NumbersGold

    return Cand(
        "A",
        "A1",
        f"u{i}",
        "t",
        q or f"What was company {cik} {metric} in year {2020 + i}?",
        (cik,),
        "retail",
        2020 + i % 6,
        (2020 + i % 6,),
        "FY",
        (metric,),
        NumbersGold(values=[make_number("v", D(1), "USD")]),
    )


def test_selector_caps_items_per_company_and_per_metric() -> None:
    sel = Selector(metric_cap=3)
    cands = [_cand(i, 1) for i in range(10)] + [_cand(i, 2 + i, "cash") for i in range(10)]
    got = sel.pick(cands, 20)
    per_co = {}
    for p in got:
        per_co[p.cand.cik] = per_co.get(p.cand.cik, 0) + 1
    assert per_co[1] == 5  # the company cap
    assert sel.drops["company_cap"] > 0


def test_selector_skips_forbidden_and_duplicate_questions() -> None:
    from eval.gen.analyst.core import normalize_question

    q = "What was Foo revenue in fiscal 2023?"
    sel = Selector(forbidden={normalize_question(q)})
    got = sel.pick(
        [
            _cand(1, 1, q=q),
            _cand(2, 2, q="Foo's  revenue in FISCAL 2023 what was"),
            _cand(3, 3, q=q.upper() + "!!"),
        ],
        3,
    )
    assert [p.cand.uid for p in got] == ["u2"]
    assert sel.drops["equals_fewshot_or_legacy"] == 2


def test_selector_rejects_near_duplicates_within_a_subtype() -> None:
    sel = Selector()
    a = _cand(1, 1, q="What was Foo Corporation's revenue in fiscal year 2023 as filed?")
    b = _cand(2, 2, q="What was Foo Corporation's revenue in fiscal year 2022 as filed?")
    got = sel.pick([a, b], 2)
    assert len(got) == 1 and sel.drops["near_duplicate"] == 1


# --- tolerances ---


def test_every_derived_ratio_uses_a_tenth_of_a_point_or_one_percent() -> None:
    for unit in ("ratio", "multiple"):
        rel, abs_, basis = tolerance(unit, D("0.3"))
        assert (rel, abs_) == (D("0.01"), D("0.001")) and "whichever is larger" in basis
    assert tolerance("days", D("40"))[1] == DAYS_ABS


def test_money_keeps_adr_044_four_significant_figures() -> None:
    rel, abs_, _ = tolerance("USD", D("1e9"))
    assert (rel, abs_) == (D("0.0005"), D("0.5"))
    assert tolerance("USD/shares", D("5"))[:2] == (D(0), D("0.005"))


def test_accepts_uses_the_larger_of_the_two() -> None:
    g = make_number("cagr", D("0.05"), "ratio")
    assert accepts(D("0.051"), g) and not accepts(D("0.0511"), g)  # abs 0.001 beats 1% of 0.05
    big = make_number("cagr", D("2.0"), "ratio")
    assert accepts(D("2.02"), big) and not accepts(D("2.021"), big)  # 1% of 2.0 beats 0.001


def test_every_ratio_in_the_fixed_table_is_defined_with_its_group() -> None:
    assert len(RATIOS) == 16  # the 14 of the pre-registration plus the two margins
    for name in (
        "current_ratio",
        "quick_ratio",
        "working_capital",
        "debt_to_equity",
        "debt_to_assets",
        "interest_coverage",
        "roa",
        "roe",
        "asset_turnover",
        "inventory_turnover",
        "dso",
        "fcf",
        "capex_intensity",
        "payout_ratio",
    ):
        assert name in RATIOS
    assert RATIOS["roa"].expr == "net_income / avg_total_assets"
    assert RATIOS["dso"].expr == "365 * avg_receivables / revenue"
    assert RATIOS["quick_ratio"].expr == "(current_assets - inventory) / current_liabilities"
    assert {r.group for r in RATIOS.values()} == {"C1", "C2", "C3", "C4", "C5"}


def test_fsds_pre_presentation_reads_the_statements_it_is_given(
    tmp_path: Path, monkeypatch
) -> None:
    """The one edit to make_numeric_set: ``stmts``. Real SQL over a real parquet file."""
    import duckdb

    from eval.gen import iceberg_files, make_numeric_set

    path = tmp_path / "pre.parquet"
    con = duckdb.connect()
    con.execute(
        "CREATE TABLE pre AS SELECT * FROM (VALUES "
        "('a1', 'IS', 0, 'Revenues'), ('a1', 'BS', 0, 'Assets'), ('a1', 'CF', 0, 'NetIncomeLoss'), "
        "('a1', 'BS', 1, 'Parenthetical'), ('a1', 'EQ', 0, 'StockholdersEquity'), "
        "('a2', 'IS', 0, 'Revenues')) t(adsh, stmt, inpth, tag)"
    )
    con.execute(f"COPY pre TO '{path}' (FORMAT PARQUET)")
    monkeypatch.setattr(
        iceberg_files, "snapshot_files", lambda d: iceberg_files.SnapshotFiles([str(path)], 1, "m")
    )
    default = make_numeric_set.fsds_pre_presentation(tmp_path)({"a1", "a2", "zz"})
    assert default == {"a1": frozenset({"Revenues"}), "a2": frozenset({"Revenues"})}  # IS only
    face = make_numeric_set.fsds_pre_presentation(tmp_path, ("BS", "IS", "CF"))({"a1", "zz"})
    assert face == {
        "a1": frozenset({"Revenues", "Assets", "NetIncomeLoss"})
    }  # no EQ, no parenthetical


def _restated_base():  # type: ignore[no-untyped-def]
    """Fake companies; the stub restates the revenue of about one company-year in five."""
    from eval.gen.analyst.ctx import Ctx

    src = st.build(n=40)
    book = bk.build_book(src)
    return Ctx(book, src), book


def test_b1_and_f4_skip_a_restated_input_and_log_it() -> None:
    from eval.gen.analyst import family_b

    ctx, book = _restated_base()
    restated = [
        k for k, v in book.values.items() if k[0] == "revenue" and k[3] == "FY" and v.is_restated
    ]
    assert restated
    metric, cik, fy, _ = next(
        k for k in restated if book.get("revenue", k[1], k[2] - 1) is not None
    )
    assert family_b.b1_cand(ctx, metric, cik, fy) is None  # restated current year
    if book.get(metric, cik, fy + 1) is not None:
        assert family_b.b1_cand(ctx, metric, cik, fy + 1) is None  # restated base year
    assert ctx.drops["b1_restated_input"] >= 1
    # every B1 and F4 candidate that is built rests on two as-filed, unrestated facts
    pools = family_b.build(ctx)
    assert pools["B1"]
    for c in pools["B1"]:
        assert not any(
            book.get("revenue", c.ciks[0], y) is not None
            and book.get("revenue", c.ciks[0], y).is_restated  # type: ignore[union-attr]
            for y in c.fiscal_years
            if c.metrics == ("revenue",)
        )
    f4 = family_f._f4(ctx)
    assert f4
    assert ctx.drops["f4_restated_input"] >= 1
    for c in f4:
        if c.metrics == ("revenue",):
            assert not any(
                book.get("revenue", c.cik, y).is_restated for y in (c.primary_fy, c.primary_fy - 1)
            )  # type: ignore[union-attr, operator]


def test_the_drops_reach_summary_json(tmp_path: Path) -> None:
    res, _ = run(tmp_path, st.build(n=40), with_text=False)
    assert res.summary["family_drops"]["b1_restated_input"] >= 1
