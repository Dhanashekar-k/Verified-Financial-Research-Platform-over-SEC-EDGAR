"""The injected-error set (ADR-057): the rows are built mechanically and deterministically from
the saved dev trace, each error type has rows, the scorer cannot be gamed by a verifier that keeps
or drops everything, and the committed draft file is what the generator makes."""

from __future__ import annotations

from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from app.engine.answer import Claim
from app.engine.verify.models import CheckOutcome, Checks
from app.engine.verify.pipeline import Verifier
from eval import verifier_inject as inj
from eval.verifier_inputs import load_reference, load_trace

# The trace the committed draft rows were built from (Sprint B), pinned: Shekar reviews those rows
# by id, and a trace that also holds the inputs of calc claims (the capture fix of Sprint C) makes
# the generator produce other rows. The rows are scored against the live trace in injected_dev.json.
ROWS_TRACE = Path(__file__).resolve().parents[2] / "fixtures/verifier/gate0_dev_trace_rows_v1.json"


@cache
def world():  # type: ignore[no-untyped-def]
    trace, reference = load_trace(ROWS_TRACE), load_reference()
    return trace, reference, inj.build(trace, reference)


def test_every_error_type_has_rows_and_each_changes_its_claim() -> None:
    _, _, rows = world()
    for category in inj.ERROR_TYPES:
        made = [r for r in rows if r.category == category]
        assert made, category
        assert all(r.expected == "drop" and r.claim != r.base for r in made), category
    controls = [r for r in rows if r.category == inj.CONTROL]
    assert len(controls) == inj.CONTROLS
    assert all(r.expected == "keep" and r.claim == r.base for r in controls)
    assert {r.authored_by for r in rows} == {"mechanical:seed13"}


def test_the_calc_rows_are_built_from_real_facts_and_passages() -> None:
    _, _, rows = world()
    calc = [r for r in rows if r.category.startswith("calc_")]
    # the Sprint B trace has real calc claims too; the synthetic ones still come from real facts
    assert calc and all(r.claim.provenance.type == "calc" for r in calc)
    assert any(r.synthetic for r in calc)
    assert any(
        i.chunk_id
        for r in calc
        for i in r.base.provenance.inputs  # type: ignore[union-attr]
    ), "scale errors need quoted inputs"


def test_the_build_is_deterministic() -> None:
    trace, reference, rows = world()
    again = inj.build(trace, reference)
    assert [r.model_dump_json() for r in again] == [r.model_dump_json() for r in rows]


def test_the_committed_draft_file_is_intact_and_is_the_file_that_was_scored() -> None:
    """The draft rows are a frozen artefact under hand review (by id), so they are not compared
    with what the generator makes today: it keeps only bases the verifier keeps, and a verifier fix
    (Sprint C: ``**``, average balances) keeps more of them, which changes the seeded draw. What
    must hold: the ids are unique, every error type has rows, and the file is the one
    ``injected_dev.json`` was scored on."""
    import hashlib
    import json

    path = Path(inj.ROWS_PATH)
    assert path.exists(), "run: uv run python -m eval.verifier_inject"
    committed = inj.load_rows(path)
    assert len({r.id for r in committed}) == len(committed)
    assert {r.category for r in committed} >= set(inj.ERROR_TYPES)
    scored = json.loads(Path(inj.OUT_PATH).read_text())["rows_sha256"]
    assert scored == hashlib.sha256(path.read_bytes()).hexdigest()


def accept_all() -> Verifier:
    def keep(claim: Claim, *_: object) -> CheckOutcome:
        return CheckOutcome(
            checks=Checks(
                provenance_exec="pass",
                metadata_match="pass",
                number_in_text="pass",
                quote_substring="pass",
            )  # fmt: skip
        )

    return Verifier(check_numeric=keep, check_text=keep)


def drop_all() -> Verifier:
    def drop(claim: Claim, *_: object) -> CheckOutcome:
        return CheckOutcome(
            checks=Checks(provenance_exec="fail", quote_substring="fail"), reason="x"
        )

    return Verifier(check_numeric=drop, check_text=drop)


def test_a_verifier_that_keeps_everything_catches_nothing() -> None:
    trace, reference, rows = world()
    report = inj.score(rows, trace, reference, accept_all())
    assert report["all_errors"]["caught"] == 0 and report["controls"]["false_flagged"] == 0
    assert all(t["caught"] == 0 for t in report["per_error_type"].values())


def test_a_verifier_that_drops_everything_scores_nothing_either() -> None:
    """A drop of a claim that was already dropped proves nothing: the rows are vacuous."""
    trace, reference, rows = world()
    report = inj.score(rows, trace, reference, drop_all())
    assert report["all_errors"]["caught"] == 0 and report["all_errors"]["n"] == 0
    # a dropped control is a false flag, kept or not: dropping everything is flagged, not hidden
    assert report["controls"]["false_flag_rate"] == 1.0


def test_the_reshaped_verifier_on_the_dev_rows() -> None:
    """A regression guard on the measured draft result (injected_dev.json), not a target."""
    trace, reference, rows = world()
    report = inj.score(rows, trace, reference)
    for category, stats in report["per_error_type"].items():
        if category in inj.KNOWN_LIMIT:  # measured, not assumed: the verifier cannot see these
            assert stats["catch_rate"] == 0.0, (category, stats)
        else:
            assert stats["catch_rate"] >= 0.9, (category, stats)
    assert report["controls"]["false_flag_rate"] <= 0.05
    assert all(s["outcome"] != "vacuous" for s in report["rows"])


def test_controls_are_every_dev_base_not_only_the_ones_the_verifier_keeps() -> None:
    trace, reference, rows = world()
    bases = inj.real_bases(trace) + inj.calc_bases(
        trace, reference, __import__("random").Random(13)
    )
    controls = [r for r in rows if r.category == inj.CONTROL]
    assert len(controls) == inj.CONTROLS and len(bases) > len(controls)


def test_the_text_gaps_are_in_the_set_and_the_known_limit_is_a_miss() -> None:
    trace, reference, rows = world()
    for category in ("wrong_number_in_text", "direction_word", "calc_text_number"):
        assert any(r.category == category for r in rows), category
    report = inj.score(rows, trace, reference)
    limit = report["per_error_type"]["text_number_invented"]
    assert limit["n"] > 0 and limit["caught"] == 0 and limit["known_limit"] is True
    assert report["all_errors"]["n"] == sum(
        t["n"] - t["vacuous"]
        for k, t in report["per_error_type"].items()
        if k not in inj.KNOWN_LIMIT
    )


def test_the_review_sheet_has_twenty_rows_across_the_types() -> None:
    _, _, rows = world()
    sheet = inj.review_sheet(rows)
    assert sheet.count("\n## ") == inj.REVIEW_ROWS
    assert all(f"({c}," in sheet for c in (*inj.ERROR_TYPES[:4], inj.CONTROL))


@pytest.mark.parametrize("variant", ["value_display_text_x1000", "value_only_x1000"])
def test_a_scale_mutation_moves_the_value_by_exactly_a_thousand(variant: str) -> None:
    _, _, rows = world()
    pairs = [r for r in rows if r.category == "scale_off_1000" and r.variant == variant]
    assert pairs
    for r in pairs:
        assert r.base.value is not None and r.claim.value == r.base.value * 1000


# --- in-plan swaps (ADR-076) -------------------------------------------------------------------


def test_in_plan_rows_cite_a_result_the_compiler_returned_for_that_answer() -> None:
    trace, _, rows = world()
    in_plan = [r for r in rows if r.scope == "in_plan"]
    assert in_plan and {r.category for r in in_plan} <= set(inj.IN_PLAN_TYPES)
    for r in in_plan:
        assert r.context.question_id is not None
        results = inj.row_by_id(trace, r.context.question_id).results
        prov = r.claim.provenance
        assert any(x.expr == prov.expr and x.fact_ids == prov.fact_ids for x in results)  # type: ignore[union-attr]
        assert r.claim.provenance != r.base.provenance and r.expected == "drop"
    # the first set is untouched: same rows, in the same order, ahead of the in-plan ones
    assert [r.scope for r in rows].index("in_plan") > max(
        i for i, r in enumerate(rows) if r.scope == "original" and r.category != inj.CONTROL
    )


def test_in_plan_rows_pass_provenance_exec_so_only_the_label_checks_can_catch_them() -> None:
    trace, reference, rows = world()
    report = inj.score(rows, trace, reference)
    scored = [s for s in report["rows"] if s["scope"] == "in_plan"]
    assert scored and not any(s["failed_check"] == "provenance_exec" for s in scored)
    block = report["in_plan"]
    assert block["label"] == "DRAFT"
    per = block["per_error_type"]
    assert sum(per[t]["n"] for t in ("wrong_year", "wrong_company", "swapped_metric")) == len(
        scored
    )
    for t in ("wrong_year", "wrong_company", "swapped_metric"):
        if per[t]["n"] == 0:  # a type with no eligible rows says so instead of a rate
            assert per[t] == {"n": 0, "catch_rate": "NOT MEASURED"}
    # the original table is unchanged by the new rows
    assert all(
        s["scope"] == "original" for s in report["rows"] if s["category"] == "scale_off_1000"
    )


def test_year_and_metric_swaps_are_built_when_an_answer_has_such_sibling_results() -> None:
    """The dev trace has none, so the mutator is exercised on a trace with the siblings added."""
    trace = world()[0].model_copy(deep=True)  # world() is cached: never edit it in place

    def usable(r: Any) -> bool:
        if not (r.answer and r.composed and len(r.results) == 1):
            return False
        mine_ = r.results[0]
        return mine_.operation == "value" and any(
            c.provenance.type == "expr"
            and c.provenance.fact_ids == mine_.fact_ids
            and c.value is not None
            and c.display
            and (c.display in c.text or "{" + c.id + "}" in c.text)
            and abs(c.value - mine_.value) <= Decimal("0.005") * abs(mine_.value)
            for c in r.answer.claims
        )

    row = next(r for r in trace.rows if usable(r))
    mine = row.results[0]
    fact = trace.facts[mine.fact_ids[0]]
    year_id, metric_id = 7_000_000_001, 7_000_000_002
    trace.facts[year_id] = fact.model_copy(
        update={"fact_id": year_id, "fiscal_year": fact.fiscal_year - 1, "value": fact.value * 2}
    )
    trace.facts[metric_id] = fact.model_copy(
        update={"fact_id": metric_id, "tag": "OtherTag", "value": fact.value * 3}
    )
    row.results.append(
        mine.model_copy(
            update={
                "fiscal_year": mine.fiscal_year - 1,
                "value": mine.value * 2,
                "expr": f"f:{year_id}",
                "fact_ids": [year_id],
            }
        )
    )
    row.results.append(
        mine.model_copy(
            update={
                "metric": "other_metric",
                "value": mine.value * 3,
                "expr": f"f:{metric_id}",
                "fact_ids": [metric_id],
            }
        )
    )
    claim = next(
        c
        for c in row.answer.claims
        if c.provenance.type == "expr" and c.provenance.fact_ids == mine.fact_ids  # type: ignore[union-attr]
    )
    ctx = inj.Context(question_id=row.id)
    year = inj.mutate_in_plan("wrong_year", claim, trace, ctx)
    metric = inj.mutate_in_plan("swapped_metric", claim, trace, ctx)
    company = inj.mutate_in_plan("wrong_company", claim, trace, ctx)
    assert [v for v, *_ in year] == ["cites_sibling_result_fiscal_year"]
    assert [v for v, *_ in metric] == ["cites_sibling_result_metric"]
    assert company == []  # no sibling differs by company alone
    assert year[0][1].value == mine.value * 2 and metric[0][1].value == mine.value * 3


class FakeLookup:
    """Every fact and chunk exists; the text says what was asked for."""

    def fact(self, fact_id: int) -> inj.FactInfo | None:
        return inj.FactInfo(
            "Salesforce, Inc.", "CRM", "Revenues", 2021, 2022, "FY", "2022-01-31", "26492000000",
            "0001108524-22-000013",
        )  # fmt: skip

    def chunk(self, chunk_id: str) -> inj.ChunkInfo | None:
        return inj.ChunkInfo("Corning Inc", "7", 2022, f"PASSAGE TEXT OF {chunk_id} " + "x " * 40)


def test_the_sheet_shows_every_cited_fact_and_passage_without_changing_the_rows() -> None:
    _, _, rows = world()
    plain, rich = inj.review_sheet(rows), inj.review_sheet(rows, FakeLookup())
    heads = [ln for ln in plain.splitlines() if ln.startswith("## ")]
    assert heads == [ln for ln in rich.splitlines() if ln.startswith("## ")]  # same 20, same order
    assert rich.count("- Verdict: pending") == plain.count("- Verdict: pending") == 20
    assert "Salesforce, Inc. (CRM), Revenues, FY 2022 by the company's own label (key 2021)" in rich
    assert "period end 2022-01-31, value 26492000000" in rich
    assert "PASSAGE TEXT OF" in rich  # every quote row shows its passage
    n_quote_rows = sum(1 for ln in plain.splitlines() if '"type":"chunk"' in ln)
    assert rich.count("- Passage `") >= n_quote_rows // 2 > 0


def test_every_fact_id_in_a_base_or_changed_provenance_is_listed() -> None:
    _, _, rows = world()
    swapped = next(r for r in rows if r.category == "wrong_company")
    facts, _ = inj.provenance_refs(swapped.base, swapped.claim)
    assert len(facts) == 2  # the base's fact and the other company's fact
    sheet = inj.review_sheet([swapped], FakeLookup())
    assert all(f"`f:{fid}`" in sheet for fid in facts)


def test_a_missing_fact_is_said_not_skipped() -> None:
    class Missing(FakeLookup):
        def fact(self, fact_id: int) -> inj.FactInfo | None:
            return None

    _, _, rows = world()
    sheet = inj.review_sheet([r for r in rows if r.category == "scale_off_1000"][:1], Missing())
    assert "NOT FOUND in the serving database" in sheet


def test_a_long_passage_is_cut_around_its_quote() -> None:
    text = "a " * 4000 + "THE QUOTE HERE " + "b " * 4000
    cut = inj._passage(text, "THE QUOTE HERE")
    assert "THE QUOTE HERE" in cut and len(cut) < 2600
