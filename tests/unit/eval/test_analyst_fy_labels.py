"""ADR-087: analyst_v2 questions name a year by the company's own label, never by its key."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.engine.plan import fiscal_labels
from app.engine.plan.fiscal_labels import label_shift
from eval.schemas import AnalystRow, TrendGold, load_analyst_set
from tests.unit.eval import analyst_stub as st
from tests.unit.eval.analyst_run import run

SHIFTED_PARITY = 0  # stub companies with an even CIK name their years by the year they end in


@pytest.fixture(scope="module")
def rows(tmp_path_factory: pytest.TempPathFactory) -> list[AnalystRow]:
    mp = pytest.MonkeyPatch()
    tmp = tmp_path_factory.mktemp("fy")
    table = tmp / "shift.json"
    src = st.build()
    table.write_text(
        json.dumps(
            {"shifts": {str(c.cik): 1 for c in src.company_rows if c.cik % 2 == SHIFTED_PARITY}}
        )
    )
    mp.setattr(fiscal_labels, "SHIFT_FILE", table)
    _, drafts = run(tmp, src, paraphrase=False)
    sets = load_analyst_set(drafts / "analyst_v2")
    mp.undo()
    return [r for name, rs in sets.items() if name != "analyst_g" for r in rs]  # type: ignore[misc]


def _years_in(text: str) -> set[int]:
    return {int(y) for y in re.findall(r"\b(20\d\d)\b", text)}


def test_a_shifted_company_question_names_its_own_label_not_the_key(rows) -> None:
    single = [
        r for r in rows
        if r.family in "AC" and len(r.ciks) == 1 and r.ciks[0] % 2 == SHIFTED_PARITY
        and "ended around" not in r.question  # a date, not a year label
    ]  # fmt: skip
    assert single
    for r in single:
        key = r.primary_fiscal_year
        assert key is not None
        assert key + 1 in _years_in(r.question), r.question
        assert key not in _years_in(r.question), r.question


def test_an_unshifted_company_question_names_the_key(rows) -> None:
    single = [
        r for r in rows
        if r.family in "AC" and len(r.ciks) == 1 and r.ciks[0] % 2 != SHIFTED_PARITY
        and "ended around" not in r.question
    ]  # fmt: skip
    assert single
    assert all(r.primary_fiscal_year in _years_in(r.question) for r in single)


def test_b2_gold_years_are_the_labels_the_answer_will_write(rows) -> None:
    trends = [
        r for r in rows
        if r.subtype == "B2" and r.ciks[0] % 2 == SHIFTED_PARITY
        and isinstance(r.gold, TrendGold)
    ]  # fmt: skip
    assert trends
    for r in trends:
        assert isinstance(r.gold, TrendGold)
        assert [p.fiscal_year for p in r.gold.series] == [y + 1 for y in r.fiscal_years]
        assert r.gold.peak_year in {p.fiscal_year for p in r.gold.series}


def test_peer_questions_never_mix_naming_conventions(rows) -> None:
    peers = [r for r in rows if r.family == "D"]
    assert peers
    for r in peers:
        shifts = {1 if c % 2 == SHIFTED_PARITY else 0 for c in r.ciks}
        assert len(shifts) == 1, (r.id, r.ciks)


def test_the_real_table_is_what_runs_without_the_patch() -> None:
    assert label_shift(1108524, Path(fiscal_labels.SHIFT_FILE)) == 1  # Salesforce
    assert label_shift(354950) == 0  # Home Depot


def _generate(tmp: Path, shifts: dict[str, int]) -> dict[str, AnalystRow]:
    mp = pytest.MonkeyPatch()
    table = tmp / "shift.json"
    table.write_text(json.dumps({"shifts": shifts}))
    mp.setattr(fiscal_labels, "SHIFT_FILE", table)
    try:
        _, drafts = run(tmp, st.build(), paraphrase=False)
        sets = load_analyst_set(drafts / "analyst_v2")
    finally:
        mp.undo()
    return {r.id: r for name, rs in sets.items() if name != "analyst_g" for r in rs}  # type: ignore[attr-defined,misc]


def test_adding_the_labels_moves_no_row_that_names_no_shifted_company(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """The draw is decided on the old (key-labelled) text, so only a row that names a company with a
    different year convention may change; every other row keeps its id, position and content."""
    src = st.build()
    shifted = {str(c.cik): 1 for c in src.company_rows if c.cik % 10 == 0}  # about 1 in 10
    plain = _generate(tmp_path_factory.mktemp("plain"), {})
    labelled = _generate(tmp_path_factory.mktemp("labelled"), shifted)
    assert list(plain) == list(labelled)  # same ids, same order
    touched = {
        i
        for i in plain
        if any(str(c) in shifted for c in plain[i].ciks)
        or any(str(c) in shifted for c in labelled[i].ciks)
    }
    for i in plain:
        if i in touched:
            continue
        assert plain[i].model_dump() == labelled[i].model_dump(), i
    assert touched  # the stub world does exercise the shifted companies


def test_a_label_can_bring_two_texts_together_and_the_selector_sees_it() -> None:
    from types import SimpleNamespace

    from app.engine.plan.fiscal_labels import SHIFT_FILE  # noqa: F401
    from eval.gen.analyst.core import Selector

    sel = Selector()
    tail = "interest expense trend from fiscal year {} to fiscal year {} say whether"
    a = "How did Avery " + tail.format(2021, 2023)
    b_key = "How did Marvell " + tail.format(2020, 2022)
    b_own = "How did Marvell " + tail.format(2021, 2023)
    sel.own_by_subtype["B2"] = [a, b_own]
    changed = SimpleNamespace(subtype="B2", question=b_own, gate_question=b_key)
    unchanged = SimpleNamespace(subtype="B2", question=a, gate_question=a)
    assert sel.clashes(changed)  # type: ignore[arg-type]
    assert not sel.clashes(unchanged)  # type: ignore[arg-type]
