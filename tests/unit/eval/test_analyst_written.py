"""Person-written questions: the alias matcher, held-in-test, own row, and the unmapped list."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from eval.gen.analyst import book as bk
from eval.gen.analyst import written
from eval.gen.analyst.ctx import Ctx
from eval.schemas import load_analyst_set
from tests.unit.eval import analyst_stub as st
from tests.unit.eval.analyst_run import run


@pytest.fixture(scope="module")
def src():
    return st.build(n=100)


@pytest.fixture(scope="module")
def ctx(src):
    return Ctx(bk.build_book(src), src)


def unique_names(src, k: int) -> list[str]:
    counts = Counter(c.name for c in src.company_rows)
    return [c.name for c in src.company_rows if counts[c.name] == 1][:k]


def w(text: str, author: str = "analyst") -> written.WrittenQuestion:
    return written.WrittenQuestion(text, author, 1)


def test_a_lookup_maps_to_a1_with_the_authors_words(src, ctx) -> None:
    (n,) = unique_names(src, 1)
    q = f"What was {n}'s total assets in fiscal year 2023?"
    got = written.match(ctx, w(q))
    assert not isinstance(got, str)
    assert got.subtype == "A1" and got.question == q and got.author == "analyst"
    assert got.gold.values[0].unit == "USD" and got.template_id == "written_analyst"


def test_a_ratio_a_change_a_cagr_a_pair_and_a_rank(src, ctx) -> None:
    a, b, c = unique_names(src, 3)
    cases = {
        f"What was {a}'s current ratio in 2022?": "C1",
        f"How much did {a}'s net income change from 2021 to 2022?": "B1",
        f"What was {a}'s CAGR in total assets from 2020 to 2024?": "B3",
        f"Which was higher in 2023, {a}'s total assets or {b}'s?": "D1",
        f"Rank {a}, {b} and {c} by total assets in 2023, highest to lowest.": "D2",
    }
    for q, sub in cases.items():
        got = written.match(ctx, w(q))
        assert not isinstance(got, str), (q, got)
        assert got.subtype == sub and got.question == q


def test_ascending_rank_is_read_from_the_question(src, ctx) -> None:
    a, b, c = unique_names(src, 3)
    got = written.match(
        ctx, w(f"Rank {a}, {b} and {c} by total assets in 2023, lowest to highest.")
    )
    assert not isinstance(got, str) and got.gold.order == "ascending"


@pytest.mark.parametrize(
    ("template", "reason"),
    [
        ("What is the weather today?", "no_company"),
        ("What was {n}'s flux capacity in fiscal 2023?", "no_metric"),
        ("What was {n}'s total assets?", "no_fiscal_year"),
        ("what was {l}'s total assets in 2023", "no_company"),  # a lowercase name is not a name
        ("What was {n}'s revenue and net income in 2023?", "several_metrics"),
        ("What was {n}'s total assets in 2023 versus 2022 and 2021?", "no_supported_shape"),
        ("What was {n}'s current ratio in 2023 and 2022?", "no_gold_for_ratio"),
    ],
)
def test_unmappable_questions_are_reported_not_guessed(src, ctx, template, reason) -> None:
    (n,) = unique_names(src, 1)
    got = written.match(ctx, w(template.format(n=n, l=n.lower())))
    assert got == reason


def test_an_ambiguous_company_name_is_not_guessed() -> None:
    from dataclasses import replace

    two = st.build(n=12)
    twin = replace(two.company_rows[0], cik=9999, ticker="TWIN1")  # same name, another CIK
    two.company_rows.append(twin)
    c = Ctx(bk.build_book(two), two)
    q = f"What was {twin.name}'s total assets in 2023?"
    assert written.match(c, w(q)) == "ambiguous_company"


def test_read_lines_ignores_blanks_and_comments(tmp_path: Path) -> None:
    f = tmp_path / "x.txt"
    f.write_text("# header\n\nOne?\n  Two?  \n")
    assert [q.text for q in written.read_lines(f, "shekar")] == ["One?", "Two?"]
    assert written.read_lines(tmp_path / "missing.txt", "shekar") == []


def test_generate_keeps_them_in_test_as_their_own_row(src, tmp_path: Path) -> None:
    a, b = unique_names(src, 2)
    analyst = f"What was {a}'s total assets in fiscal year 2023?\nWhat is the weather today?\n"
    shekar = f"What was {b}'s current ratio in 2022?\nWhat was {b}'s flux in 2022?\n"
    res, drafts = run(
        tmp_path,
        src,
        with_text=False,
        written={"analyst_written.txt": analyst, "author_written.txt": shekar},
    )
    d = drafts / "analyst_v2"
    items = [i for rows in load_analyst_set(d).values() for i in rows]
    mine = {i.id: i for i in items if i.author != "generator"}
    assert sorted(i.author for i in mine.values()) == ["analyst", "shekar"]
    assert {i.question for i in mine.values()} == {
        f"What was {a}'s total assets in fiscal year 2023?",
        f"What was {b}'s current ratio in 2022?",
    }
    assert all("-W" in i for i in mine)  # their own id range
    splits = json.loads((d / "splits.json").read_text())
    test_ids = {i for s in splits["sets"].values() for i in s["test"]}
    assert set(mine) <= test_ids
    # the company of a written question never has an item in dev
    dev_ciks = {
        r.ciks[0]
        for r in items
        if r.ciks and r.id in {i for s in splits["sets"].values() for i in s["dev"]}
    }
    assert not ({r.ciks[0] for r in mine.values()} & dev_ciks)
    un = (d / "unmapped.txt").read_text()
    assert "no_company" in un and "no_metric" in un and "weather" in un
    assert res.summary["written"] == {"mapped": {"analyst": 1, "shekar": 1}, "unmapped": 2}
    assert res.summary["quotas"]["phrasing"]["by_author"]["analyst"] == 1
    counts = res.summary["counts"]
    assert counts["achieved"]["A1"] == counts["target"]["A1"]  # they count toward the family
    assert counts["achieved"]["C1"] == counts["target"]["C1"]
