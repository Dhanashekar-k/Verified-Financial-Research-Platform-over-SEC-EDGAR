"""The analyst_v2 generator end to end on stub data (160 fake companies, fake numbers)."""

from __future__ import annotations

import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

from eval.gen import make_analyst_set
from eval.gen.analyst import review, split
from eval.gen.analyst.core import load_forbidden, normalize_question
from eval.gen.analyst.metrics import METRICS
from eval.gen.draft_narrative import sic_division
from eval.schemas import AnalystConversation, AnalystRow, load_analyst_set
from tests.unit.eval import analyst_stub as st
from tests.unit.eval.analyst_run import REPO, run


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    src = st.build()
    tmp = tmp_path_factory.mktemp("gen")
    res, drafts = run(tmp, src, paraphrase=True)
    return src, res, drafts, tmp


@pytest.fixture(scope="module")
def sets(world):
    return load_analyst_set(world[2] / "analyst_v2")


def _rows(sets):
    return [r for rs in sets.values() for r in rs]


def test_every_subtype_reaches_its_pre_registered_count(world) -> None:
    counts = world[1].summary["counts"]
    assert counts["target"] == make_analyst_set.subtype_quota()
    assert counts["single_turn"] == 620 and counts["conversations"] == 40
    assert counts["achieved"] == counts["target"]


def test_files_load_validate_and_stay_in_their_family(sets) -> None:
    assert sorted(sets) == [f"analyst_{c}" for c in "abcdefg"]
    for name, rows in sets.items():
        assert rows and all(r.family == name[-1].upper() for r in rows)
    ids = [r.id for r in _rows(sets)]
    assert len(set(ids)) == len(ids)
    assert all(isinstance(r, AnalystConversation) for r in sets["analyst_g"])


def test_all_output_is_inside_the_drafts_root(world) -> None:
    _, _, drafts, tmp = world
    written = {p.relative_to(tmp).as_posix() for p in tmp.rglob("*") if p.is_file()}
    assert all(w.startswith("eval/sets/drafts/") for w in written)
    names = {Path(w).name for w in written}
    assert {
        "summary.json",
        "splits.json",
        "review_text.md",
        "review_numeric.md",
        "CHECKSUMS",
        "router_pool.jsonl",
        "family_a.jsonl",
        "family_g.jsonl",
    } <= names
    assert not (tmp / "eval/sets/analyst_v2").exists()


# --- gold comes from the data, recomputed here independently ---


def _fy(src, cik: int, tag: str, year: int) -> Decimal:
    hits = [
        f
        for f in src.fact_rows
        if (f.cik, f.tag, f.fiscal_year, f.fiscal_period, f.is_original)
        == (cik, tag, year, "FY", True)
    ]
    assert len(hits) == 1
    return hits[0].value


def tag_of(metric: str) -> str:
    return METRICS[metric].tags[0]


TAG = {
    "revenue": "RevenueFromContractWithCustomerExcludingAssessedTax",
    "net_income": "NetIncomeLoss",
    "total_assets": "Assets",
    "current_assets": "AssetsCurrent",
    "current_liabilities": "LiabilitiesCurrent",
    "capex": "PaymentsToAcquirePropertyPlantAndEquipment",
}


def test_a1_gold_is_the_filed_value(world, sets) -> None:
    src = world[0]
    a1 = [r for r in sets["analyst_a"] if r.subtype == "A1"]
    assert a1
    for r in a1:
        want = _fy(src, r.ciks[0], tag_of(r.metrics[0]), r.primary_fiscal_year)
        assert r.gold.values[0].value == want


def test_b1_and_b3_and_c_are_recomputed_from_the_facts(world, sets) -> None:
    src = world[0]
    checked = Counter()
    for r in sets["analyst_b"]:
        if r.subtype == "B1":
            tag = tag_of(r.metrics[0])
            y = r.primary_fiscal_year
            cur, prev = _fy(src, r.ciks[0], tag, y), _fy(src, r.ciks[0], tag, y - 1)
            amount, pct = r.gold.values
            assert amount.value == cur - prev
            assert abs(pct.value - (cur - prev) / prev) < Decimal("1e-9")
            checked["B1"] += 1
        if r.subtype == "B3":
            tag = tag_of(r.metrics[0])
            y1, y0 = r.fiscal_years[1], r.fiscal_years[0]
            a, b = _fy(src, r.ciks[0], tag, y0), _fy(src, r.ciks[0], tag, y1)
            want = (b / a) ** (Decimal(1) / (y1 - y0)) - 1
            assert abs(r.gold.values[0].value - want) < Decimal("1e-9")
            assert 3 <= y1 - y0 <= 5
            checked["B3"] += 1
    for r in sets["analyst_c"]:
        if r.metrics == ["current_ratio"]:
            y, c = r.primary_fiscal_year, r.ciks[0]
            want = _fy(src, c, TAG["current_assets"], y) / _fy(
                src, c, TAG["current_liabilities"], y
            )
            (v,) = [x for x in r.gold.variants if x.is_default]
            assert abs(v.number.value - want) < Decimal("1e-9") and v.number.unit == "multiple"
            checked["C"] += 1
        if r.metrics == ["roa"]:
            y, c = r.primary_fiscal_year, r.ciks[0]
            ni = _fy(src, c, TAG["net_income"], y)
            avg = (
                _fy(src, c, TAG["total_assets"], y) + _fy(src, c, TAG["total_assets"], y - 1)
            ) / 2
            default = next(x for x in r.gold.variants if x.is_default)
            assert abs(default.number.value - ni / avg) < Decimal("1e-9")
            if not r.gold.formula_stated:
                var = [x for x in r.gold.variants if not x.is_default]
                assert len(var) <= 1  # at most one accepted variant
                if var:
                    assert abs(
                        var[0].number.value - ni / _fy(src, c, TAG["total_assets"], y)
                    ) < Decimal("1e-9")
            checked["ROA"] += 1
    assert all(checked[k] for k in ("B1", "B3", "C", "ROA"))


def test_half_of_c_states_the_formula_and_half_does_not(sets) -> None:
    c = sets["analyst_c"]
    stated = [r for r in c if r.gold.formula_stated]
    assert len(c) == 120 and len(stated) == 60
    assert all(len(r.gold.variants) == 1 for r in stated)
    assert all(len(r.gold.variants) <= 2 for r in c)
    for r in stated:
        assert (
            r.gold.variants[0].formula.split()[0] in r.question.lower()
            or "defined" in r.question
            or "=" in r.question
            or "i.e." in r.question
        )  # the formula is in the question text


def test_d2_gold_is_the_full_ordered_ranking(world, sets) -> None:
    src = world[0]
    d2 = [r for r in sets["analyst_d"] if r.subtype == "D2"]
    assert len(d2) == 45
    for r in d2:
        vals = [e.value for e in r.gold.ranking]
        assert vals == sorted(vals, reverse=r.gold.order == "descending")
        assert 3 <= len(vals) <= 5 and len(set(vals)) == len(vals)
        divs = {sic_division(src.company_rows[e.entity.cik - 1000].sic) for e in r.gold.ranking}
        assert divs == {r.sic_division}


def test_d3_chosen_company_has_the_extreme_criterion_value(sets) -> None:
    for r in (x for x in sets["analyst_d"] if x.subtype == "D3"):
        g = r.gold
        vals = {c.entity.cik: c.value for c in g.candidates}
        best = max(vals, key=vals.get) if g.extreme == "highest" else min(vals, key=vals.get)
        assert g.chosen.cik == best
        assert g.answer_metric != g.criterion_metric


def test_f4_correction_sentence_is_generated_from_the_values(sets) -> None:
    f4 = [r for r in sets["analyst_f"] if r.subtype == "F4"]
    assert len(f4) == 30
    for r in f4:
        g = r.gold
        assert g.premise_direction != g.true_direction
        assert abs(g.change_pct.value) > Decimal("0.05")
        assert (g.change_pct.value > 0) == (g.true_direction == "rose")
        assert f"{abs(g.change_pct.value) * 100:.1f}%" in g.correction


def test_f1_f2_f3_are_missing_rows_with_their_reasons(sets) -> None:
    by = {s: [r for r in sets["analyst_f"] if r.subtype == s] for s in ("F1", "F2", "F3", "F5")}
    assert {r.gold.reason for r in by["F1"]} == {"not_reported"}
    assert {r.gold.reason for r in by["F2"]} == {"outside_corpus"} and all(
        not r.ciks for r in by["F2"]
    )
    assert {r.gold.reason for r in by["F3"]} == {"future_period"}
    assert all(r.fiscal_years == [] for r in by["F3"])  # no fiscal 2026 row
    assert all(r.gold.assumption for r in by["F5"])


def test_a3_q4_rows_are_fy_minus_nine_months(world, sets) -> None:
    src = world[0]
    q4 = [r for r in sets["analyst_a"] if r.subtype == "A3" and r.fiscal_period == "Q4"]
    assert q4 and all("nine-month" in (r.gold.assumption or "") for r in q4)
    r = q4[0]
    tag = tag_of(r.metrics[0])
    nine = next(
        f.value
        for f in src.fact_rows
        if (f.cik, f.tag, f.fiscal_year, f.fiscal_period)
        == (r.ciks[0], tag, r.primary_fiscal_year, "9M")
    )
    assert r.gold.values[0].value == _fy(src, r.ciks[0], tag, r.primary_fiscal_year) - nine
    assert len(r.gold_fact_ids) == 2


def test_a2_carries_both_versions(sets) -> None:
    for r in (x for x in sets["analyst_a"] if x.subtype == "A2"):
        a, b = r.gold.values
        assert (a.label, b.label) == ("as_filed", "latest_restated") and a.value != b.value


# --- diversity, splits, leakage ---


def test_company_cap_and_company_disjoint_split(world, sets) -> None:
    rows = _rows(sets)
    per = Counter(r.ciks[0] for r in rows if r.ciks)
    assert max(per.values()) <= 5
    summary = world[1].summary
    assert summary["split"]["company_disjoint"] is True
    items = [split.split_item(r) for r in rows]
    splits = json.loads((world[2] / "analyst_v2/splits.json").read_text())
    assert splits["seed"] == 13 and splits["dev_fraction"] == 0.3
    assert split.company_disjoint(splits, items)
    in_splits = {i for s in splits["sets"].values() for sp in ("dev", "test") for i in s[sp]}
    assert in_splits == {r.id for r in rows}
    dev = sum(len(s["dev"]) for s in splits["sets"].values())
    assert 0.2 < dev / len(rows) < 0.4


def test_split_is_stratified_by_subtype(world, sets) -> None:
    splits = json.loads((world[2] / "analyst_v2/splits.json").read_text())
    dev_ids = {i for s in splits["sets"].values() for i in s["dev"]}
    by_sub = Counter(r.subtype for r in _rows(sets) if r.id in dev_ids)
    total = Counter(r.subtype for r in _rows(sets))
    for sub, n in total.items():
        if n >= 20:
            assert 0.1 < by_sub[sub] / n < 0.5, sub


def test_summary_records_the_pin_and_every_quota(world) -> None:
    s = world[1].summary
    assert s["design"]["content_sha256"] and s["design"]["pinned_commit"]
    assert s["seed"] == 13
    for key in (
        "companies",
        "sectors",
        "fiscal_years",
        "metrics",
        "templates",
        "phrasing",
        "near_duplicates",
    ):
        assert key in s["quotas"] and "met" in s["quotas"].get(key, {"met": 0}) or key == "phrasing"
    assert s["quotas"]["metrics"]["distinct"] >= 30
    assert s["quotas"]["fiscal_years"]["rows_outside_2020_2025"] == 0
    rn = s["review_numeric"]
    assert (rn["n"], rn["agree"], rn["required_agree"]) == (30, None, 28)
    assert len(rn["ids"]) == len(set(rn["ids"])) == 30
    assert s["second_source_enabled"] is True
    assert any("extension tags" in n for n in s["notes"])  # the F1 limit is stated
    f1 = s["review_f1"]  # five missing-fact rows are checked by hand, outside the 30
    assert f1["n"] == len(f1["ids"]) <= 5 and not set(f1["ids"]) & set(rn["ids"])
    sheet = (world[2] / "analyst_v2/review_numeric.md").read_text()
    assert ("F1 missing-fact check" in sheet) == bool(f1["n"])
    on_disk = json.loads((world[2] / "analyst_v2/summary.json").read_text())
    assert on_disk["quotas"]["metrics"]["distinct"] == s["quotas"]["metrics"]["distinct"]


def test_phrasing_mix_follows_the_paraphrase_share(world, sets) -> None:
    rows = [r for r in _rows(sets) if isinstance(r, AnalystRow)]
    para = sum(r.paraphrased for r in rows)
    assert 0.55 < para / len(rows) < 0.75  # 70% of all single-turn; E rows are never paraphrased
    assert all(not r.paraphrased for r in rows if r.family == "E")


def test_no_question_equals_a_fewshot_or_a_legacy_question(sets) -> None:
    forbidden = load_forbidden(REPO)
    assert len(forbidden) > 200  # the real few-shots and the real legacy sets were read
    seen: set[str] = set()
    for r in _rows(sets):
        qs = [r.question] if isinstance(r, AnalystRow) else [t.question for t in r.turns]
        for q in qs:
            n = normalize_question(q)
            assert n not in forbidden, q
            seen.add(n)


def test_the_few_shot_file_is_actually_in_the_forbidden_set() -> None:
    import yaml

    shots = yaml.safe_load((REPO / "app/engine/plan/planner_fewshots.yaml").read_text())
    forbidden = load_forbidden(REPO)
    assert all(normalize_question(s["question"]) in forbidden for s in shots)


def test_router_pool_is_disjoint_from_every_set(world, sets) -> None:
    pool = [json.loads(x) for x in (world[2] / "router_pool.jsonl").read_text().splitlines()]
    assert len(pool) >= 120 and all(set(p) == {"id", "question", "source"} for p in pool)
    assert {p["source"] for p in pool} <= {
        "template_numeric",
        "template_narrative",
        "template_hybrid",
        "paraphrase",
    }
    assert {"template_numeric", "template_narrative", "template_hybrid"} <= {
        p["source"] for p in pool
    }
    norms = [normalize_question(p["question"]) for p in pool]
    assert len(set(norms)) == len(norms)
    taken = load_forbidden(REPO)
    for r in _rows(sets):
        taken |= (
            {normalize_question(r.question)}
            if isinstance(r, AnalystRow)
            else {normalize_question(t.question) for t in r.turns}
        )
    assert not (set(norms) & taken)
    assert world[1].summary["router_pool"]["seed"] == 29


# --- family E, G and the sheets ---


def test_text_rows_are_drafts_to_be_verified(world, sets) -> None:
    e = sets["analyst_e"]
    assert len(e) == 60 and {r.subtype for r in e} == {"E1", "E2"}
    assert all(r.verified_by is None and r.drafted_by for r in e)
    raw = (world[2] / "analyst_v2/family_e.jsonl").read_text().splitlines()
    assert all("_source_chunks" in json.loads(x) for x in raw)  # review-only fields kept in drafts
    e1 = next(r for r in e if r.subtype == "E1")
    assert e1.gold.change is not None and abs(e1.gold.change.value) >= Decimal("0.1")


def test_g_conversations_are_fresh_and_have_per_turn_gold(sets) -> None:
    firsts = {normalize_question(r.question) for r in _rows(sets) if isinstance(r, AnalystRow)}
    for conv in sets["analyst_g"]:
        assert 2 <= len(conv.turns) <= 3
        assert normalize_question(conv.turns[0].question) not in firsts
        assert conv.source_subtype in ("B3", "D2", "D3")
        assert all(t.gold.kind for t in conv.turns)


def test_review_sheets_parse_and_are_stratified(world, sets) -> None:
    drafts = world[2] / "analyst_v2"
    numeric = review.parse_numeric_sheet((drafts / "review_numeric.md").read_text())
    assert len(numeric) == 30 and {v.verdict for v in numeric} == {"pending"}
    by_id = {r.id: r for r in _rows(sets)}
    fams = Counter(by_id[v.id].family for v in numeric)
    assert set(fams) == {"A", "B", "C", "D"} and min(fams.values()) >= 4
    text = (drafts / "review_numeric.md").read_text()
    assert text.count("https://www.sec.gov/Archives/edgar/data/") >= 30
    assert text.count("Statement line:") >= 30 and "SQL value:" in text
    decisions = review.parse_text_sheet((drafts / "review_text.md").read_text())
    assert len(decisions) == 60 and {d.decision for d in decisions} == {"pending"}
    assert all(d.question and d.points for d in decisions)


def test_checksums_cover_the_family_files(world) -> None:
    from eval.gen.analyst import checksums

    assert checksums.verify(world[2] / "analyst_v2") == []
    (world[2] / "analyst_v2/family_a.jsonl").write_text("tampered\n")
    assert any("family_a.jsonl" in p for p in checksums.verify(world[2] / "analyst_v2"))


def test_the_split_report_is_in_the_summary_and_close_to_its_targets(world) -> None:
    sp = world[1].summary["split"]
    assert sp["company_disjoint"] is True  # over every company an item names, not just the first
    r = sp["report"]
    assert 0.25 < r["overall_dev_share"] < 0.35 and r["max_subtype_deviation"] < 0.1
    assert r["largest_component_items"] < 150 and set(r["dev_share_by_division"])
