"""Router data: groups, the split, leakage controls, the out-of-scope draws, the stub set."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from eval.gen.analyst.core import normalize_question
from ml.router import data as D
from ml.router.oos import build_oos
from ml.router.schemas import CLASSES, LabeledQuestion, PoolQuestion
from ml.router.stub_data import stub_labeled


def test_a_question_is_grouped_with_the_template_it_fits_best() -> None:
    # "{co} {m} {fy}" fits nearly any question; the narrower template must win
    q = "What did Alpha Corp say about inflation in its fiscal year 2022 10-K?"
    assert D.group_of(q, "template_narrative", "narrative").startswith("narrative:")
    assert D.group_of("Alpha Corp revenue 2022", "template_numeric", "numeric").startswith(
        "numeric:"
    )
    assert D.group_of("whatever", "paraphrase", "hybrid") == "paraphrase:hybrid"
    assert D.group_of(
        "Should I buy Apple stock?", "template_out_of_scope", "out_of_scope"
    ).startswith("oos:")


def test_the_split_keeps_every_group_whole_and_every_class_in_every_part() -> None:
    rows = stub_labeled(13)
    s = D.split_by_group(rows, 13)
    parts = {"train": s.train, "val": s.val, "test": s.test}
    owner: dict[str, str] = {}
    for name, part in parts.items():
        assert {r.label for r in part} == set(CLASSES)
        for r in part:
            assert owner.setdefault(r.group, name) == name, f"group {r.group} split across parts"
    assert sum(len(p) for p in parts.values()) == len(rows)
    shares = [len(p) / len(rows) for p in parts.values()]
    assert all(abs(a - b) <= 0.08 for a, b in zip(shares, (0.6, 0.2, 0.2), strict=True))


def test_the_split_is_deterministic_in_the_seed() -> None:
    rows = stub_labeled(13)
    a, b = D.split_by_group(rows, 13), D.split_by_group(rows, 13)
    assert [r.id for r in a.test] == [r.id for r in b.test]
    assert [r.id for r in D.split_by_group(rows, 14).test] != [r.id for r in a.test]


def test_a_split_that_cannot_hold_every_class_is_refused() -> None:
    rows = [r for r in stub_labeled(13) if r.label != "hybrid"] + [
        r for r in stub_labeled(13) if r.label == "hybrid"
    ][:2]
    with pytest.raises(ValueError, match="more labelled data"):
        D.split_by_group(rows, 13, attempts=20)


def test_near_duplicates_of_val_or_test_rows_are_dropped_from_train() -> None:
    train = np.eye(4, 384, dtype=np.float32)
    other = np.array([train[1], np.ones(384, dtype=np.float32) / np.sqrt(384)])
    keep = D.drop_near_duplicates(train, other)
    assert keep.tolist() == [True, False, True, True]
    assert D.drop_near_duplicates(train, np.zeros((0, 384), dtype=np.float32)).all()


def test_an_overlap_with_an_eval_question_is_a_stop() -> None:
    forbidden = {normalize_question("What was Apple's revenue in 2023?")}
    ok = PoolQuestion(id="a", question="Apple revenue FY23?", source="template_numeric")
    bad = PoolQuestion(
        id="b", question="what was apple's revenue in 2023", source="template_numeric"
    )
    D.assert_disjoint([ok], forbidden)
    with pytest.raises(ValueError, match="equal an eval question"):
        D.assert_disjoint([ok, bad], forbidden)


def test_forbidden_questions_reach_into_analyst_v2_and_conversations(tmp_path: Path) -> None:
    sub = tmp_path / "eval" / "sets" / "analyst_v2"
    sub.mkdir(parents=True)
    (sub / "a.jsonl").write_text(
        json.dumps({"id": "x", "question": "Single Turn Question?"})
        + "\n"
        + json.dumps({"id": "g", "turns": [{"question": "Turn One?"}, {"question": "Turn Two?"}]})
        + "\n"
    )
    out = D.forbidden_questions(tmp_path)
    assert {"single turn question", "turn one", "turn two"} <= out


def test_the_real_forbidden_set_holds_the_legacy_questions() -> None:
    assert len(D.forbidden_questions()) > 100


def test_the_out_of_scope_draws_are_distinct_deterministic_and_clear_of_the_forbidden_set() -> None:
    forbidden = D.forbidden_questions()
    a, b = build_oos(forbidden, n=120), build_oos(forbidden, n=120)
    assert [r.question for r in a] == [r.question for r in b] and len(a) == 120
    norms = [normalize_question(r.question) for r in a]
    assert len(set(norms)) == len(norms) and not set(norms) & forbidden
    assert {r.source for r in a} == {"template_out_of_scope"}
    # a different seed gives different questions
    assert [r.question for r in build_oos(forbidden, n=120, seed=99)] != [r.question for r in a]


def test_the_label_file_must_exist_and_round_trips(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="label job"):
        D.load_labeled(tmp_path / "nope.jsonl")
    rows = stub_labeled(13)[:5]
    p = tmp_path / "labels.jsonl"
    p.write_text("".join(r.model_dump_json() + "\n" for r in rows))
    assert D.load_labeled(p) == rows
    assert D.data_sha256(rows) == D.data_sha256(list(reversed(rows)))
    assert LabeledQuestion.model_validate_json(rows[0].model_dump_json()) == rows[0]


def test_rebalancing_keeps_the_test_groups_and_spreads_each_class_over_train_and_val() -> None:
    rows = stub_labeled(13)
    legacy = D.split_by_group(rows, 13)
    frozen = {r.group for r in legacy.test}
    s = D.rebalance_train_val(rows, 13, frozen)
    assert {r.id for r in s.test} == {r.id for r in legacy.test}  # the test set did not move
    assert sorted(r.id for r in s.train + s.val) == sorted(r.id for r in legacy.train + legacy.val)
    owner: dict[str, str] = {}
    for name, part in (("train", s.train), ("val", s.val)):
        for r in part:
            assert owner.setdefault(r.group, name) == name, "a group was split"
    for label in CLASSES:  # train holds about three times what val holds, in every class
        tr = sum(r.label == label for r in s.train)
        va = sum(r.label == label for r in s.val)
        assert tr > va > 0, (label, tr, va)
    again = D.rebalance_train_val(rows, 13, frozen)
    assert [r.id for r in again.train] == [r.id for r in s.train]
