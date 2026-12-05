"""Row models, loaders, splits and determinism of the analyst_v2 generator."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from eval import schemas
from eval.gen.analyst import rows as rows_mod
from eval.gen.analyst import split
from eval.gen.analyst.gold_numbers import make_number
from eval.schemas import (
    AnalystConversation,
    AnalystRow,
    AnalystTurn,
    MissingGold,
    NumbersGold,
    TrendGold,
    TrendPoint,
    Variant,
    VariantGold,
    load_analyst_family,
    load_analyst_set,
)
from tests.unit.eval import analyst_stub as st
from tests.unit.eval.analyst_run import run

D = Decimal


def numbers(v: str = "1000") -> NumbersGold:
    return NumbersGold(values=[make_number("value", D(v), "USD")])


def make(**kw) -> AnalystRow:  # type: ignore[no-untyped-def]
    base = dict(
        id="r",
        family="A",
        subtype="A1",
        question="q",
        template_id="t",
        ciks=[1],
        sic_division="retail",
        gold=numbers(),
    )
    base.update(kw)
    return AnalystRow(**base)


def test_the_existing_set_registry_is_untouched() -> None:
    assert schemas.SET_FILES == {
        "numeric": "numeric_auto.jsonl",
        "financebench": "financebench.jsonl",
        "narrative": "narrative.jsonl",
        "unanswerable": "unanswerable.jsonl",
    }
    assert set(schemas.ROW_MODELS) == set(schemas.SET_FILES)
    assert schemas.ANALYST_SET_FILES["analyst_g"] == "family_g.jsonl"
    assert len(schemas.ANALYST_SUBTYPES) == 22


def test_a_subtype_must_match_its_family_and_its_gold_kind() -> None:
    make()
    with pytest.raises(ValidationError, match="does not belong"):
        make(family="B")
    with pytest.raises(ValidationError, match="needs gold kind"):
        make(family="D", subtype="D2")
    with pytest.raises(ValidationError, match="needs gold kind"):
        make(family="F", subtype="F1")  # numbers where a missing-fact gold is needed


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        make(surprise=1)
    with pytest.raises(ValidationError):
        NumbersGold(values=[make_number("v", D(1), "USD")], extra=1)  # type: ignore[call-arg]


def test_a_variant_gold_has_exactly_one_default() -> None:
    def v(d: bool) -> Variant:
        return Variant(
            label="l", formula="f", keywords=["k"], is_default=d,
            number=make_number("v", D(1), "ratio"),
        )  # fmt: skip

    VariantGold(ratio="roa", formula_stated=False, variants=[v(True), v(False)])
    with pytest.raises(ValidationError, match="exactly one"):
        VariantGold(ratio="roa", formula_stated=False, variants=[v(True), v(True)])
    with pytest.raises(ValidationError):
        VariantGold(ratio="roa", formula_stated=False, variants=[v(False)])
    with pytest.raises(ValidationError):
        VariantGold(ratio="roa", formula_stated=False, variants=[v(True), v(False), v(False)])


def test_trend_series_is_three_to_five_years() -> None:
    pts = lambda n: [TrendPoint(fiscal_year=2020 + i, value=D(i)) for i in range(n)]  # noqa: E731
    for n in (3, 5):
        TrendGold(
            metric="m", unit="USD", series=pts(n), direction="mixed", peak_year=2020, n_increases=1
        )
    for n in (2, 6):
        with pytest.raises(ValidationError):
            TrendGold(
                metric="m",
                unit="USD",
                series=pts(n),
                direction="mixed",
                peak_year=2020,
                n_increases=1,
            )


def test_a_conversation_has_two_or_three_turns_with_matching_gold() -> None:
    def t(s: str = "A1") -> AnalystTurn:
        return AnalystTurn(question="q", subtype=s, template_id="t", gold=numbers())  # type: ignore[arg-type]

    args = dict(id="c", source_subtype="B3", ciks=[1], sic_division="retail")
    AnalystConversation(turns=[t(), t(), t()], **args)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        AnalystConversation(turns=[t()], **args)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        AnalystConversation(turns=[t()] * 4, **args)  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="needs gold kind"):
        t("D2")


def test_f2_may_have_no_cik_but_a_cited_row_needs_the_gold_it_matches() -> None:
    g = MissingGold(reason="outside_corpus", item="revenue", subject="Cargill", detail="private")
    r = make(family="F", subtype="F2", ciks=[], gold=g)
    assert r.ciks == []


def test_decimals_are_written_exactly() -> None:
    row = make(gold=NumbersGold(values=[make_number("v", D("0.1234567891"), "ratio")]))
    line = rows_mod.dump(row)
    assert '"value": 0.1234567891' in line and "e-" not in line
    assert AnalystRow.model_validate_json(line).gold.values[0].value == D("0.1234567891")  # type: ignore[union-attr]


def test_loaders_drop_review_fields_and_report_the_line(tmp_path: Path) -> None:
    line = rows_mod.dump(make(), {"source_chunks": [{"chunk_id": "x"}], "note": "n"})
    assert '"_source_chunks"' in line
    (tmp_path / "family_a.jsonl").write_text(line + "\n\n")
    (got,) = load_analyst_family("analyst_a", tmp_path)
    assert got.id == "r"
    assert list(load_analyst_set(tmp_path)) == ["analyst_a"]
    (tmp_path / "family_a.jsonl").write_text(line + "\n" + '{"id": "bad"}\n')
    with pytest.raises(ValueError, match=r"family_a.jsonl:2"):
        load_analyst_family("analyst_a", tmp_path)


# --- split ---


def items(n_companies: int = 60, per: int = 3, forced: set[int] = frozenset()):  # type: ignore[no-untyped-def]
    out = []
    for c in range(n_companies):
        for k in range(per):
            out.append(
                split.SplitItem(
                    f"i{c}-{k}",
                    str(c),
                    f"A{1 + k}",
                    f"div{c % 4}",
                    "analyst_a",
                    forced_test=c in forced,
                )
            )
    return out


def test_split_is_company_disjoint_stratified_and_deterministic() -> None:
    its = items()
    a = split.split(its)
    assert a == split.split(its) and split.company_disjoint(a, its)
    dev = a["sets"]["analyst_a"]["dev"]
    assert 0.25 < len(dev) / len(its) < 0.35
    assert a["seed"] == 13 and a["dev_fraction"] == 0.3
    by_sub = {s: sum(i.subtype == s and i.id in set(dev) for i in its) for s in ("A1", "A2", "A3")}
    assert all(14 <= v <= 22 for v in by_sub.values())  # about 30% of 60 each
    assert a != split.split(its, seed=14)


def test_forced_test_companies_are_never_in_dev() -> None:
    its = items(forced={3, 7, 11})
    a = split.split(its)
    dev = set(a["sets"]["analyst_a"]["dev"])
    assert not any(i.id in dev for i in its if i.company in {"3", "7", "11"})
    assert split.company_disjoint(a, its)


def test_a_company_with_one_item_in_two_splits_is_detected() -> None:
    its = items(n_companies=4, per=2)
    bad = {"sets": {"analyst_a": {"dev": ["i0-0"], "test": ["i0-1", *[i.id for i in its[2:]]]}}}
    assert split.company_disjoint(bad, its) is False


def test_the_split_has_the_shape_the_runner_reads() -> None:
    from eval.splits import ids_for

    a = split.split(items())
    assert ids_for("dev", "analyst_a", a) == set(a["sets"]["analyst_a"]["dev"])
    assert ids_for("all", "analyst_a", a) is None


# --- determinism and dry run ---


def test_two_runs_write_identical_files(tmp_path: Path) -> None:
    src = st.build(n=70)
    _, d1 = run(tmp_path / "a", src, with_text=False)
    _, d2 = run(tmp_path / "b", st.build(n=70), with_text=False)
    names = sorted(p.name for p in (d1 / "analyst_v2").iterdir())
    assert names == sorted(p.name for p in (d2 / "analyst_v2").iterdir())
    for n in names:
        assert (d1 / "analyst_v2" / n).read_bytes() == (d2 / "analyst_v2" / n).read_bytes(), n
    assert (d1 / "router_pool.jsonl").read_bytes() == (d2 / "router_pool.jsonl").read_bytes()


def test_estimate_only_writes_nothing(tmp_path: Path) -> None:
    src = st.build(n=30)
    drafts = tmp_path / "eval/sets/drafts"
    drafts.mkdir(parents=True)
    run(tmp_path, src, with_text=False, estimate_only=True)
    assert [p.name for p in drafts.rglob("*") if p.is_file()] == []


def test_summary_json_is_valid_json_with_the_pin(tmp_path: Path) -> None:
    _, d = run(tmp_path, st.build(n=30), with_text=False)
    s = json.loads((d / "analyst_v2/summary.json").read_text())
    assert s["design"]["pinned_commit"] and s["version_policy"] == "as_filed"


def test_estimate_only_prints_the_paraphrase_worst_case_and_calls_nothing(tmp_path, capsys) -> None:
    from tests.unit.eval.analyst_run import EchoParaphraser

    client = EchoParaphraser()
    run(tmp_path, st.build(n=40), with_text=False, estimate_only=True, paraphrase_client=client)
    out = capsys.readouterr().out
    assert "paraphrase of the set" in out and "router pool" in out and "worst case $" in out
    assert client.calls == 0


# --- the split is connected over every company an item names ---


def rank(i: str, *companies: str, forced: bool = False) -> split.SplitItem:
    return split.SplitItem(
        i, companies[0], "D2", "retail", "analyst_d", forced_test=forced, companies=companies
    )


def test_two_rankings_that_share_one_company_cannot_straddle_the_split() -> None:
    a, b = rank("d2-1", "A", "B", "C"), rank("d2-2", "C", "D", "E")
    for seed in range(40):  # whatever the seed, the two stay together
        s = split.split([a, b], seed=seed)
        assert split.company_disjoint(s, [a, b])
        sp = s["sets"]["analyst_d"]
        assert {"d2-1", "d2-2"} <= set(sp["dev"]) or {"d2-1", "d2-2"} <= set(sp["test"])
    bad = {"sets": {"analyst_d": {"dev": ["d2-1"], "test": ["d2-2"]}}}
    assert split.company_disjoint(bad, [a, b]) is False  # C is on both sides


def test_a_chain_of_rankings_is_one_component_and_a_forced_item_moves_all_of_it() -> None:
    chain = [rank("x1", "A", "B"), rank("x2", "B", "C"), rank("x3", "C", "D", forced=True)]
    lone = rank("x4", "Z", "Y")
    assert [len(c) for c in split.components([*chain, lone])] == [3, 1]
    s = split.split([*chain, lone])
    assert set(s["sets"]["analyst_d"]["test"]) >= {"x1", "x2", "x3"}


def test_preassigned_sides_are_honoured_and_a_disagreeing_component_goes_to_test() -> None:
    a, b, c = rank("a", "A", "B"), rank("b", "C", "D"), rank("c", "B", "C")
    ok = split.split([a], preassigned={"A": "dev", "B": "dev"})
    assert ok["sets"]["analyst_d"]["dev"] == ["a"]
    s = split.split([a, b, c], preassigned={"A": "dev", "B": "dev", "C": "dev", "D": "test"})
    assert s["sets"]["analyst_d"]["test"] == ["a", "b", "c"]  # one component, sides disagree
    assert split.company_disjoint(s, [a, b, c])


def test_the_report_states_how_far_the_split_is_from_its_targets() -> None:
    its = items()
    r = split.report(split.split(its), its)
    assert 0.25 < r["overall_dev_share"] < 0.35 and r["components"] == 60
    assert set(r["dev_share_by_subtype"]) == {"A1", "A2", "A3"} and r["max_subtype_deviation"] < 0.1


def test_company_sides_are_stratified_by_division_and_fixed_before_picking() -> None:
    from eval.gen.analyst import book as bk
    from eval.gen.analyst.ctx import Ctx

    src = st.build()
    ctx = Ctx(bk.build_book(src), src)
    by_div: dict[str, list[str]] = {}
    for cik in ctx.book.ciks():
        by_div.setdefault(ctx.division(cik), []).append(ctx.side(cik))
    for div, sides in by_div.items():
        assert abs(sides.count("dev") / len(sides) - 0.3) < 0.04, div
    first = ctx.book.ciks()[0]
    assert ctx.side(first) == Ctx(bk.build_book(src), src).side(first)  # deterministic
    ctx.forced_test = {str(c) for c in ctx.book.ciks()}
    assert {ctx.side(c) for c in ctx.book.ciks()} == {"test"}  # held in test
