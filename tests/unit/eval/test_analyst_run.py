"""analyst_v2 through the harness (ADR-055): rows load with their own splits, are scored by the
analyst scorers, and report the three states. Uses the generator's stub world, not real data."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.engine.answer import Answer, Refusal
from app.llm.client import LLMClient
from app.llm.types import LLMMode
from eval import run
from eval.systems import AccountingLLM, EvalCfg
from tests.unit.eval import analyst_stub as st
from tests.unit.eval.analyst_run import run as generate


@pytest.fixture(scope="module")
def sets_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    tmp = tmp_path_factory.mktemp("analyst_run")
    generate(tmp, st.build())
    return tmp / "eval/sets"


class Abstains:
    name = "abstains"

    def answer(self, question: str, cfg: EvalCfg) -> Answer:
        return Answer(answer_markdown="no", refusal=Refusal(reason="not in the filings"))


NAMES = list(run.ANALYST_RUNNABLE)


def test_the_families_load_from_the_drafts_with_their_own_dev_and_test_splits(
    sets_dir: Path,
) -> None:
    dev = run._load_rows(NAMES, "dev", sets_dir, sets_dir / "nope.json")
    test = run._load_rows(NAMES, "test", sets_dir, sets_dir / "nope.json")
    both = run._load_rows(NAMES, "all", sets_dir, sets_dir / "nope.json")
    ids = lambda items: {r.id for _, r, _ in items}  # noqa: E731
    assert ids(dev) and ids(test) and not ids(dev) & ids(test)
    assert ids(dev) | ids(test) == ids(both)
    assert {w for _, _, w in dev} == {"dev"} and {w for _, _, w in test} == {"test"}
    assert {n for n, _, _ in both} == set(NAMES)


def test_the_multi_turn_family_loads_one_item_per_turn(sets_dir: Path) -> None:
    """Family G is run turn by turn (ADR-057; tests/unit/eval/test_analyst_g_run.py)."""
    rows = run._load_rows(["analyst_g"], "dev", sets_dir, sets_dir / "nope.json")
    assert rows and all(r.id.count("#t") == 1 for _, r, _ in rows)


def test_an_abstaining_system_gets_abstained_everywhere_and_correct_only_on_missing_facts(
    sets_dir: Path,
) -> None:
    items = run._load_rows(NAMES, "dev", sets_dir, sets_dir / "nope.json")
    client = LLMClient(mode=LLMMode.stub)
    cfg = EvalCfg(llm=AccountingLLM(client))
    outcomes, _ = run.run_questions(Abstains(), cfg, None, items, {}, client)
    sets = run.aggregate(outcomes, None)
    for name in ("analyst_a", "analyst_b", "analyst_c", "analyst_d"):
        s = sets[name]
        assert s.abstain_rate == 1.0 and s.correct_rate == 0.0, name  # type: ignore[union-attr]
        assert s.accuracy == 0.0, name  # type: ignore[union-attr]
    f = [o for o in outcomes if o.set_name == "analyst_f"]
    f1 = [o for o in f if o.row.subtype == "F1"]  # type: ignore[attr-defined]
    assert f1 and all(o.scores["correct"] is True for o in f1), (
        "abstaining is right on a missing fact"
    )
    f4 = [o for o in f if o.row.subtype == "F4"]  # type: ignore[attr-defined]
    assert f4 and all(not o.scores["correct"] for o in f4), "a refusal is not a correction"
    assert "overall" not in sets, "legacy and analyst questions are not pooled together"
    assert sets["overall_analyst"].n == sum(  # type: ignore[union-attr]
        len([o for o in outcomes if o.set_name == n]) for n in run.ANALYST_ANSWERABLE
    )
    # F1 to F3: abstaining is the desired state and is also what scores correct
    f123 = [o for o in f if o.row.subtype in run.ABSTAIN_RIGHT]  # type: ignore[attr-defined]
    assert f123 and all(o.scores["state"] == "abstained" for o in f123)
    by_sub = sets["analyst_f"].by_subtype  # type: ignore[union-attr]
    assert by_sub["F1"]["accuracy"] == 1.0 and by_sub["F4"]["accuracy"] == 0.0
    assert {"F1", "F4"} <= set(by_sub) and by_sub["F1"]["n"] > 0
    assert not any(o.error or "scoring_error" in o.scores for o in outcomes)
    # the method that read each verdict is kept per row (results file: per_question[i].detail)
    scored = [o for o in outcomes if "detail" in o.scores]
    assert scored and all(o.scores["detail"]["method"] for o in scored)


def test_a_promoted_set_that_no_longer_matches_its_checksums_is_not_read(tmp_path: Path) -> None:
    promoted = tmp_path / "analyst_v2"
    promoted.mkdir()
    (promoted / "family_a.jsonl").write_text("{}\n")
    (promoted / "CHECKSUMS").write_text("0" * 64 + "  family_a.jsonl\n")
    with pytest.raises(SystemExit, match="CHECKSUMS"):
        run.analyst_dir(tmp_path)
    assert run.analyst_source(tmp_path) == "promoted"
    assert run.analyst_source(tmp_path / "elsewhere") == "drafts"
