"""F1 (missing fact) gold must not leak: a face-statement line of the filing labelled like the
item, under ANY tag (a company's own extension tag included), removes the candidate; and the
numeric review sheet carries five F1 rows beside the 30 A to D rows."""

from __future__ import annotations

from collections import Counter

from eval.gen.analyst import book as bk
from eval.gen.analyst import family_f, review
from eval.gen.analyst.ctx import Ctx
from eval.gen.analyst.metrics import ABSENCE_PROBES
from eval.gen.analyst.rows import to_row
from eval.gen.analyst.source import InMemoryFactSource, StatementLine
from tests.unit.eval import analyst_stub as st


def _present(src: InMemoryFactSource) -> set[tuple[int, str]]:
    tag_metric = {t: m for m, (tags, _) in ABSENCE_PROBES.items() for t in tags}
    return {(f.cik, tag_metric[f.tag]) for f in src.facts(family_f.absence_probe_tags(), 0)}


def _world(n: int = 60) -> tuple[InMemoryFactSource, Ctx, list]:
    src = st.build(n=n)
    ctx = Ctx(bk.build_book(src), src)
    return src, ctx, family_f._f1(ctx, _present(src))


def _filing(ctx: Ctx, cand) -> str:  # type: ignore[no-untyped-def]
    (acc,) = family_f.filing_accessions(ctx)[(cand.cik, cand.primary_fy)]
    return acc


def test_a_plain_company_keeps_its_f1_candidates() -> None:
    _, ctx, cands = _world()
    assert cands
    assert all(c.extra["accessions"] and c.extra["label_terms"] for c in cands)
    assert not any(k.startswith("f1_") for k in ctx.drops)


def test_an_extension_tag_line_labelled_like_the_item_drops_the_candidate() -> None:
    src, ctx, cands = _world()
    victim = next(c for c in cands if c.metrics == ("inventory",))
    acc = _filing(ctx, victim)
    src.pre_labels[acc] = {"BS": [("fk:MerchandiseHeldForResale", "Merchandise held for resale")]}
    ctx2 = Ctx(bk.build_book(src), src)
    after = family_f._f1(ctx2, _present(src))
    assert victim.uid not in {c.uid for c in after}
    assert ctx2.drops["f1_face_statement_label_matches"] >= 1
    assert len(after) == len(cands) - ctx2.drops["f1_face_statement_label_matches"]


def test_a_us_gaap_tag_outside_the_probe_list_is_caught_by_its_label_too() -> None:
    src, ctx, cands = _world()
    victim = cands[0]
    word = family_f.label_terms(victim.metrics[0])[0]
    src.pre_labels[_filing(ctx, victim)] = {"IS": [("CostsAndExpenses", f"Total {word}, net")]}
    ctx2 = Ctx(bk.build_book(src), src)
    assert victim.uid not in {c.uid for c in family_f._f1(ctx2, _present(src))}


def test_a_filing_whose_statements_are_unknown_fails_closed() -> None:
    src, ctx, cands = _world()
    victim = cands[0]
    acc = _filing(ctx, victim)
    del src.pre[acc]
    ctx2 = Ctx(bk.build_book(src), src)  # the book drops values of a filing without pre as well
    after = {c.uid for c in family_f._f1(ctx2, _present(src))}
    assert victim.uid not in after


def test_a_candidate_for_a_year_with_no_known_filing_is_dropped() -> None:
    src, ctx, cands = _world()
    ctx.book.values = {k: v for k, v in ctx.book.values.items() if k[2] != cands[0].primary_fy}
    after = family_f._f1(ctx, _present(src))
    assert ctx.drops["f1_filing_statements_unknown"] >= 1
    assert all(c.primary_fy != cands[0].primary_fy for c in after)


def test_label_matching_is_by_whole_words() -> None:
    terms = family_f.label_terms("inventory")
    line = lambda label: (StatementLine("t", label, "BS"),)  # noqa: E731
    assert family_f.face_line_matching(line("Total inventories, net"), terms)
    assert family_f.face_line_matching(line("Inventory"), terms)
    assert family_f.face_line_matching(line("Accounts receivable"), terms) is None
    assert family_f.face_line_matching(line("Inventoryless growth"), terms) is None
    assert family_f.face_line_matching(line("Research and development"), terms) is None
    assert family_f.face_line_matching(
        line("Research & Development expense"), family_f.label_terms("r_and_d")
    )


def test_the_drop_reasons_are_counted_per_reason() -> None:
    src, ctx, cands = _world()
    for c in cands[:3]:
        src.pre_labels[_filing(ctx, c)] = {
            "IS": [("x:Ext", f"{c.metrics[0]} line".replace("_", " "))]
        }
    ctx2 = Ctx(bk.build_book(src), src)
    family_f._f1(ctx2, _present(src))
    assert isinstance(ctx2.drops, Counter)


# --- the review sheet ---


def _f1_rows(cands: list) -> list:  # type: ignore[type-arg]
    return [(to_row(c, f"analyst-f-{i:04d}", "match"), c) for i, c in enumerate(cands)]


def test_five_f1_rows_are_picked_over_distinct_items_first() -> None:
    _, _, cands = _world(120)
    rows = _f1_rows(cands)
    picked = review.pick_f1_rows(rows, seed=13)
    assert len(picked) == review.F1_ROWS == 5
    assert len({c.metrics[0] for _, c in picked}) == min(5, len({c.metrics[0] for c in cands}))
    assert picked == review.pick_f1_rows(list(reversed(rows)), seed=13)  # order-independent


def test_the_numeric_sheet_carries_the_f1_section_and_promotion_does_not_read_it() -> None:
    src, _, cands = _world(120)
    rows = _f1_rows(cands)
    f1 = review.pick_f1_rows(rows, seed=13)
    sheet = review.numeric_sheet([], src, {}, f1)
    assert "## F1 missing-fact check (5 rows)" in sheet
    assert sheet.count("### F1-") == 5
    for row, c in f1:
        assert row.id in sheet and src.filing_url(c.cik, c.extra["accessions"][0]) in sheet
    assert review.parse_numeric_sheet(sheet) == []  # the A to D count promotion reads
    verdicts = review.parse_f1_sheet(sheet)
    assert [v.verdict for v in verdicts] == ["pending"] * 5
    assert [v.id for v in verdicts] == [r.id for r, _ in f1]
    marked = sheet.replace("- Verdict: pending", "- Verdict: agree", 1)
    assert [v.verdict for v in review.parse_f1_sheet(marked)][0] == "agree"


def test_a_sheet_without_f1_rows_is_unchanged() -> None:
    src, _, _ = _world(20)
    assert "F1" not in review.numeric_sheet([], src, {})
