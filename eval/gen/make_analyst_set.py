"""Generate the ``analyst_v2`` eval set DRAFTS (docs/review/05_eval_design.md; ADR-055).

    EDGARQA_SERVING_DSN=... uv run python -m eval.gen.make_analyst_set \\
        --paraphrase batch --drafts batch --max-usd-paraphrase 1 --max-usd-drafts 2

Writes drafts only, under ``eval/sets/drafts/`` (every output path is resolved and confined
there): ``analyst_v2/family_a.jsonl`` ... ``family_g.jsonl``, ``splits.json``, ``summary.json``,
``review_text.md``, ``review_numeric.md``, ``unmapped.txt`` and a draft ``CHECKSUMS``, plus
``router_pool.jsonl``. Shekar reviews and promotes (``python -m eval.gen.promote_gold analyst_v2``).

Guards: it refuses to run unless ``05_eval_design.md`` still matches the pre-registered hash and
last commit; it never imports the engine's plan compiler (a test walks the import graph); gold
numbers come from ``FactSource`` queries only. Seeds are fixed, output is deterministic.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.llm.client import LLMClient
from app.llm.types import LLMMode
from eval.gen.analyst import (
    family_a,
    family_b,
    family_c,
    family_d,
    family_e,
    family_f,
    family_g,
    quotas,
    review,
    rows,
    split,
    written,
)
from eval.gen.analyst.audit import audit_book
from eval.gen.analyst.book import build_book
from eval.gen.analyst.checksums import compute as compute_checksums
from eval.gen.analyst.core import (
    SEED,
    Cand,
    Picked,
    SecondSourceChecker,
    Selector,
    build_paired,
    load_forbidden,
    normalize_question,
)
from eval.gen.analyst.ctx import Ctx
from eval.gen.analyst.exposure import stale_values, touches
from eval.gen.analyst.guards import (
    DRAFTS_ROOT,
    GitLastCommit,
    GuardError,
    check_prereg,
    confine_output,
    git_last_commit,
    safe_write_text,
)
from eval.gen.analyst.phrasing import (
    choose_for_paraphrase,
    drift_check_for,
    estimate_worst_usd,
    run_paraphrase,
)
from eval.gen.analyst.pool import (
    POOL_N,
    POOL_SEED,
    add_paraphrases,
    build_pool,
    pool_drift_check,
    pool_jsonl,
)
from eval.gen.analyst.rebuild import rebuild
from eval.gen.analyst.source import FactSource, TextSource
from eval.gen.draft_narrative import DRAFT_MODEL
from eval.gen.make_numeric_set import CompanyFacts
from eval.schemas import ANALYST_SET_FILES, AnalystConversation, AnalystRow

DEFAULT_OUT = DRAFTS_ROOT / "analyst_v2"
DEFAULT_POOL = DRAFTS_ROOT / "router_pool.jsonl"
DSN_ENV = "EDGARQA_SERVING_DSN"
PARAPHRASE_SHARE = 0.70
CASSETTES_DRAFTS = Path("eval/cassettes/analyst_v2_drafts")
CASSETTES_PARAPHRASE = Path("eval/cassettes/analyst_v2_paraphrase")
NUMERIC_TARGET = 505  # A to D plus F4 and F5 at their pre-registered counts, for the metric cap
MAIN_FAMILIES = (family_a, family_b, family_c, family_d)
# The subtypes ADR-092 audits, in the order they are processed: C and D first (their results do not
# depend on the others), then A, B, F and G. Family E (text rows) is not audited.
AUDIT_ORDER = (
    *sorted({s for fam in (family_c, family_d) for _, s, _ in fam.PLAN}),
    *sorted({s for fam in (family_a, family_b, family_f) for _, s, _ in fam.PLAN}),
    "G",
)


def subtype_quota() -> dict[str, int]:
    out: Counter[str] = Counter()
    for fam in (family_a, family_b, family_c, family_d, family_e, family_f, family_g):
        for _, subtype, n in fam.PLAN:
            out[subtype] += n
    return dict(out)


@dataclass
class Result:
    out_dir: Path
    summary: dict[str, Any]
    items: list[AnalystRow | AnalystConversation] = field(default_factory=list)
    pool: list[Any] = field(default_factory=list)


def _forbidden_all(base: set[str], items: Sequence[AnalystRow | AnalystConversation]) -> set[str]:
    out = set(base)
    for it in items:
        if isinstance(it, AnalystRow):
            out.add(normalize_question(it.question))
        else:
            out |= {normalize_question(t.question) for t in it.turns}
    return out


def generate(
    source: FactSource,
    *,
    out_dir: Path = DEFAULT_OUT,
    pool_out: Path = DEFAULT_POOL,
    drafts_root: Path = DRAFTS_ROOT,
    root: Path = Path("."),
    text: TextSource | None = None,
    companyfacts: CompanyFacts | None = None,
    paraphrase_client: LLMClient | None = None,
    draft_client: LLMClient | None = None,
    max_usd_paraphrase: Decimal = Decimal("1"),
    max_usd_drafts: Decimal = Decimal("2"),
    max_usd_pool: Decimal = Decimal("0.5"),
    pool_n: int = POOL_N,
    pool_paraphrase_share: float = 0.4,
    estimate_only: bool = False,
    git_lookup: GitLastCommit = git_last_commit,
    forbidden: set[str] | None = None,
    audit: bool = False,
) -> Result:
    """Run the whole generator; every guard runs before any data is read or file is written."""
    pin = check_prereg(root=root, git_lookup=git_lookup)  # guard 1
    out_dir = confine_output(out_dir, drafts_root=drafts_root)  # guard 3
    pool_out = confine_output(pool_out, drafts_root=drafts_root)

    book = build_book(source)
    ctx = Ctx(book, source, SEED)
    base_forbidden = load_forbidden(root) if forbidden is None else set(forbidden)
    checker = SecondSourceChecker(companyfacts)
    sel = Selector(
        seed=SEED,
        checker=checker,
        forbidden=base_forbidden,
        metric_cap=int(quotas.TARGETS["metric_share_max"] * NUMERIC_TARGET),
    )
    want = subtype_quota()
    picked: dict[str, list[Picked]] = {s: [] for s in want}  # by subtype, in pick order
    notes: dict[str, Any] = {}

    # -- person-written questions (held in test, reported as their own row and in their family)
    mapped_all: list[written.MappedWritten] = []
    unmapped: list[tuple[written.WrittenQuestion, str]] = []
    written_files = {n: out_dir / n for n in written.AUTHORS}
    for fname, author in written.AUTHORS.items():
        lines = written.read_lines(written_files[fname], author)
        m, u = written.map_all(ctx, lines)
        mapped_all += m
        unmapped += u
    for mw in mapped_all:
        status = checker.check(mw.cand.uid, mw.cand.facts)
        if status == "mismatch":
            unmapped.append((mw.written, "second_source_mismatch"))
            continue
        sel.reserve(mw.cand)
        picked[mw.cand.subtype].append(Picked(mw.cand, status))

    # a company with a person-written question (and every peer in that question) is held in test
    ctx.forced_test = {str(c) for mw in mapped_all for c in mw.cand.ciks}

    # -- families A to D and F: pools in plan order, then a fill round for any shortfall
    pools: dict[str, dict[str, list[Cand]]] = {}
    for fam in (*MAIN_FAMILIES, family_f):
        pools[fam.__name__] = build_paired(fam.build, ctx)
    for fam in (*MAIN_FAMILIES, family_f):
        for pool_key, subtype, n in fam.PLAN:
            room = want[subtype] - len(picked[subtype])
            check = family_f.absence_check(companyfacts) if subtype == "F1" else None
            picked[subtype] += _pick_sided(
                sel, ctx, pools[fam.__name__][pool_key], min(n, room), subtype, check
            )
        for subtype in {s for _, s, _ in fam.PLAN}:
            deficit = want[subtype] - len(picked[subtype])
            if deficit > 0:
                rest = [c for k, s, _ in fam.PLAN if s == subtype for c in pools[fam.__name__][k]]
                check = family_f.absence_check(companyfacts) if subtype == "F1" else None
                picked[subtype] += _pick_sided(sel, ctx, rest, deficit, subtype, check)

    # -- family E: pick, then draft through the LLM boundary
    e_cost = Decimal(0)
    drafts: family_e.DraftBatch | None = None
    if text is not None:
        e1_pool = family_e.build_e1(ctx, text)
        e2_pool = family_e.build_e2(ctx, text, want["E2"])
        picked["E1"] += _pick_sided(sel, ctx, e1_pool, want["E1"] - len(picked["E1"]), "E1")
        picked["E2"] += _pick_sided(sel, ctx, e2_pool, want["E2"] - len(picked["E2"]), "E2")
        e_cands = [p.cand for p in (*picked["E1"], *picked["E2"])]
        passages = text.passages([c.extra["text"] for c in e_cands])
        typ, worst = family_e.estimate(
            [p.cand for p in picked["E1"]],
            [p.cand for p in picked["E2"]],
            passages,
            batch=draft_client is not None and draft_client.mode is LLMMode.batch,
        )
        print(
            f"text drafts: estimated ${typ:.4f} typical, ${worst:.4f} worst (cap ${max_usd_drafts})"
        )
        notes["drafts_estimate_usd"] = {"typical": str(typ), "worst": str(worst)}
        if draft_client is not None and not estimate_only:
            if worst > max_usd_drafts:
                raise SystemExit(f"text drafts worst case ${worst:.4f} exceeds ${max_usd_drafts}")
            drafts = family_e.draft_all_e(
                [p.cand for p in picked["E1"]],
                [p.cand for p in picked["E2"]],
                passages,
                draft_client,
            )
            e_cost = drafts.cost_usd
    else:
        notes["family_e"] = "not generated: no text source"

    # -- family G: conversations from draws not used above
    g_used = set(sel.uids)  # the audited run builds its conversations against the same set
    g_pools = build_paired(family_g.build, ctx, sel.uids)
    for pool_key, _, n in family_g.PLAN:
        picked["G"] += _pick_sided(
            sel, ctx, g_pools[pool_key], min(n, want["G"] - len(picked["G"])), "G"
        )

    # -- a peer set whose companies name years differently has no single year label (ADR-087):
    # the draw above ran as it always did; only those slots change, same id and position
    replaced: dict[str, str] = {}
    for subtype, plist in picked.items():
        kept: list[Picked] = []
        for pk in plist:
            if not (pk.cand.mixed_naming or sel.clashes(pk.cand)):
                kept.append(pk)
                continue
            new = sel.replace(pk, _subtype_pool(subtype, pools, g_pools))
            replaced[pk.cand.uid] = new.cand.uid if new else "DROPPED"
            if new:
                kept.append(new)
        picked[subtype] = kept
    notes["year_naming_replaced"] = replaced

    # -- the total-for-the-concept rule (ADR-092): the draw above ran on the book as it was; only
    # the C and D picks whose content differs under the audited book are fixed or replaced, same
    # id and position. The paraphrase set below is still ranked over the pre-audit uids, so no
    # other row gains or loses a paraphrase.
    pre_audit_uids = sorted(
        p.cand.uid
        for s, ps in picked.items()
        if s not in ("G", "E1", "E2")
        for p in ps
        if p.cand.author == "generator"
    )
    if audit:
        audited, audit_log = audit_book(book, source)
        ctx_a = ctx.with_book(audited)
        fresh = {
            fam.__name__: build_paired(fam.build, ctx_a)
            for fam in (family_c, family_d, family_a, family_b, family_f)
        }
        g_fresh = build_paired(family_g.build, ctx_a, g_used)
        pools_a = {
            subtype: [c for k, s, _ in fam.PLAN if s == subtype for c in fresh[fam.__name__][k]]
            for fam in (family_c, family_d, family_a, family_b, family_f)
            for subtype in {s for _, s, _ in fam.PLAN}
        }
        pools_a["G"] = [c for k, _, _ in family_g.PLAN for c in g_fresh[k]]
        notes["audit"] = {
            "book": audit_log.count(),
            "slots": _apply_audit(
                picked, pools_a, sel, ctx, ctx_a, stale_values(book, audited, audit_log)
            ),
        }

    # -- phrasing: the share to paraphrase, with the drift check
    names = {c: x.name for c, x in book.companies.items()}
    tickers = {c: x.ticker for c, x in book.companies.items()}
    singles = [p for s, ps in picked.items() if s not in ("G", "E1", "E2") for p in ps]
    eligible = [p for p in singles if p.cand.author == "generator"]
    n_single = len(singles) + len(picked["E1"]) + len(picked["E2"])
    target_para = round(PARAPHRASE_SHARE * n_single)
    ids = {p.cand.uid: p for p in eligible}
    chosen = [
        u
        for u in choose_for_paraphrase(
            pre_audit_uids if audit else sorted(ids),
            min(1.0, target_para / len(eligible)) if eligible else 0.0,
            SEED,
        )
        if u in ids
    ]
    para: dict[str, str] = {}
    drift: dict[str, str] = {}
    para_cost = Decimal(0)
    if estimate_only and paraphrase_client is not None and chosen:
        worst = estimate_worst_usd(
            paraphrase_client,
            {u: ids[u].cand.question for u in chosen},
            batch=paraphrase_client.mode is LLMMode.batch,
        )
        print(f"paraphrase of the set: {len(chosen)} questions, worst case ${worst:.4f}")
    if paraphrase_client is not None and chosen and not estimate_only:
        items = {
            uid: (ids[uid].cand.question, drift_check_for(ids[uid].cand, names, tickers))
            for uid in chosen
        }
        para, drift, para_cost = run_paraphrase(
            paraphrase_client, items, seed=SEED, max_usd=max_usd_paraphrase
        )
    used = _used_questions(picked)
    for uid, t in list(para.items()):
        n = normalize_question(t)
        if n in base_forbidden or (n in used and n != normalize_question(ids[uid].cand.question)):
            drift[uid] = "equals_existing_question"
            del para[uid]
        used.add(n)

    # -- rows and ids
    items_out: list[AnalystRow | AnalystConversation] = []
    row_cands: list[tuple[AnalystRow, Cand]] = []
    draft_rows: list[tuple[AnalystRow, family_e.TextDraft]] = []
    e_review: dict[str, dict[str, Any]] = {}
    dropped_drafts: list[str] = []
    counters: Counter[str] = Counter()
    wcount: Counter[str] = Counter()
    for subtype in want:
        for p in picked[subtype]:
            c = p.cand
            is_w = c.author != "generator"
            if is_w:
                wcount[subtype] += 1
                rid = rows.row_id(subtype, wcount[subtype], written=True)
            else:
                counters[subtype] += 1
                rid = rows.row_id(subtype, counters[subtype])
            if subtype == "G":
                items_out.append(rows.to_conversation(c, rid, p.second_source))
                continue
            if subtype in ("E1", "E2"):
                d = drafts.drafts.get(c.uid) if drafts else None
                if d is None:
                    dropped_drafts.append(c.uid)
                    counters[subtype] -= 1
                    continue
                row = rows.to_row(c, rid, p.second_source, draft=d)
                e_review[rid] = {
                    "source_chunks": d.source_chunks,
                    "note": d.note,
                    "usable": d.usable,
                    "invalid_chunk_ids": d.invalid_chunk_ids,
                }
                draft_rows.append((row, d))
            else:
                q = para.get(c.uid)
                row = rows.to_row(c, rid, p.second_source, question=q, paraphrased=q is not None)
                row_cands.append((row, c))
            items_out.append(row)

    # -- splits, review sheets, summary
    split_items = [split.split_item(i) for i in items_out]
    splits = split.split(
        split_items, preassigned={k: ctx.side(k) for it in split_items for k in it.keys}
    )
    numeric_rows = review.pick_numeric_rows(row_cands, SEED)
    f1_rows = review.pick_f1_rows(row_cands, SEED)  # 5 missing-fact rows, checked by hand too
    summary = {
        "design": pin,
        "seed": SEED,
        "version_policy": "as_filed",
        "counts": {
            "target": want,
            "achieved": {s: len([i for i in items_out if i.subtype == s]) for s in want},
            "single_turn": len([i for i in items_out if isinstance(i, AnalystRow)]),
            "conversations": len([i for i in items_out if isinstance(i, AnalystConversation)]),
        },
        "quotas": quotas.achieved(items_out),
        "split": {
            "dev_fraction": split.DEV_FRACTION,
            "seed": split.SEED,
            "company_disjoint": split.company_disjoint(splits, split_items),
            "report": split.report(splits, split_items),
            "sizes": {
                k: {sp: len(v[sp]) for sp in ("dev", "test")} for k, v in splits["sets"].items()
            },
        },
        "book": {"values": len(book.values), "drops": dict(book.drops)},
        "selection_drops": dict(sel.drops),
        "second_source": dict(Counter(p.second_source for ps in picked.values() for p in ps)),
        "second_source_mismatches": checker.mismatches,
        "written": {
            "mapped": {
                a: sum(m.written.author == a for m in mapped_all) for a in ("analyst", "shekar")
            },
            "unmapped": len(unmapped),
        },
        "phrasing": {
            "paraphrase_target": target_para,
            "paraphrased": len(para),
            "drift_rejected": drift,
            "paraphrase_cost_usd": str(para_cost),
        },
        "text": {
            "model": DRAFT_MODEL,
            "drafted": 0 if drafts is None else len(drafts.drafts),
            "errors": {} if drafts is None else drafts.errors,
            "dropped_without_draft": dropped_drafts,
            "cost_usd": str(e_cost),
            **notes,
        },
        "second_source_enabled": companyfacts is not None,
        "family_drops": dict(ctx.drops),
        "notes": [
            "F1 absence is checked against the us-gaap probe tags AND the labels of the filing's "
            "face-statement lines (any tag, extension tags included): a candidate whose filing "
            "has a line labelled like the item is dropped. Five F1 rows go to the numeric review "
            "sheet for a hand check; they are not part of the 30-row A-D agree count.",
        ],
        "review_numeric": {
            "n": len(numeric_rows),
            "ids": [r.id for r, _ in numeric_rows],
            "agree": None,
            "required_agree": review.MIN_AGREE,
        },
        "review_f1": {"n": len(f1_rows), "ids": [r.id for r, _ in f1_rows]},
        "review_text": {"n": len(draft_rows)},
        "router_pool": {"path": pool_out.relative_to(drafts_root.resolve()).as_posix()},
    }

    # -- router pool (after the set, so it can be kept disjoint from every question in it)
    companies = source.companies()
    pool = build_pool(
        companies, _forbidden_all(base_forbidden, items_out), n=pool_n, seed=POOL_SEED
    )
    pool_cost = Decimal(0)
    if paraphrase_client is not None and pool_paraphrase_share > 0:
        sample = choose_for_paraphrase([r.id for r in pool], pool_paraphrase_share, POOL_SEED)
        by_id = {r.id: r for r in pool}
        if estimate_only:
            worst = estimate_worst_usd(
                paraphrase_client,
                {i: by_id[i].question for i in sample},
                batch=paraphrase_client.mode is LLMMode.batch,
            )
            print(
                f"paraphrase of the router pool: {len(sample)} questions, worst case ${worst:.4f}"
            )
        else:
            pitems = {
                i: (by_id[i].question, pool_drift_check(by_id[i].question, companies))
                for i in sample
            }
            pp, _, pool_cost = run_paraphrase(
                paraphrase_client, pitems, seed=POOL_SEED, max_usd=max_usd_pool
            )
            pool = add_paraphrases(pool, pp, _forbidden_all(base_forbidden, items_out))
    summary["router_pool"].update(
        {"seed": POOL_SEED, "rows": len(pool), "paraphrase_cost_usd": str(pool_cost),
         "by_source": dict(Counter(r.source for r in pool))}
    )  # fmt: skip
    res = Result(out_dir, summary, items_out, pool)
    if estimate_only:
        print(json.dumps({"estimate_only": True, "counts": summary["counts"]}, indent=2))
        return res

    # -- write (every path is confined to the drafts root again at write time)
    by_set: dict[str, list[str]] = {n: [] for n in ANALYST_SET_FILES}
    for it in items_out:
        by_set[rows.set_name(it.family)].append(rows.dump(it, e_review.get(it.id)))
    for name, fname in ANALYST_SET_FILES.items():
        safe_write_text(
            out_dir / fname, "".join(x + "\n" for x in by_set[name]), drafts_root=drafts_root
        )
    safe_write_text(
        out_dir / "splits.json",
        json.dumps(splits, indent=2, sort_keys=True) + "\n",
        drafts_root=drafts_root,
    )
    safe_write_text(
        out_dir / "summary.json",
        json.dumps(summary, indent=2, default=str) + "\n",
        drafts_root=drafts_root,
    )
    # the sheet is written last of the bound files and carries their hashes
    safe_write_text(
        out_dir / "review_numeric.md",
        review.numeric_sheet(numeric_rows, source, review.compute_hashes(out_dir), f1_rows=f1_rows),
        drafts_root=drafts_root,
    )
    if draft_rows:
        safe_write_text(
            out_dir / "review_text.md", review.text_sheet(draft_rows), drafts_root=drafts_root
        )
    if unmapped:
        safe_write_text(
            out_dir / "unmapped.txt", written.unmapped_text(unmapped), drafts_root=drafts_root
        )
    safe_write_text(out_dir / "CHECKSUMS", compute_checksums(out_dir), drafts_root=drafts_root)
    safe_write_text(pool_out, pool_jsonl(pool), drafts_root=drafts_root)
    return res


def _pick_sided(
    sel: Selector,
    ctx: Ctx,
    cands: Sequence[Cand],
    n: int,
    subtype: str,
    extra_check: Any = None,
) -> list[Picked]:
    """About 30% of ``n`` from dev-side companies, the rest from test-side ones; a shortage on
    either side is filled from the other (the split report then shows the deviation)."""
    n_dev = round(split.DEV_FRACTION * n)
    dev = [c for c in cands if ctx.side(c.company_key) == "dev"]
    test = [c for c in cands if ctx.side(c.company_key) != "dev"]
    got = sel.pick(dev, n_dev, counter_key=subtype, extra_check=extra_check)
    got += sel.pick(test, n - len(got), counter_key=subtype, extra_check=extra_check)
    if len(got) < n:
        got += sel.pick(list(cands), n - len(got), counter_key=subtype, extra_check=extra_check)
    return got


def _same_content(a: Cand, b: Cand) -> bool:
    if a.family == "G":  # a conversation: every turn's question, gold and facts
        return a.question == b.question and a.extra.get("turns") == b.extra.get("turns")
    return (
        a.question == b.question
        and a.ciks == b.ciks
        and a.fiscal_years == b.fiscal_years
        and a.metrics == b.metrics
        and sorted(a.fact_ids) == sorted(b.fact_ids)
        and a.gold.model_dump(mode="json") == b.gold.model_dump(mode="json")
    )


def _fresh_version(
    old: Cand,
    pool: list[Cand],
    ctx_a: Ctx,
    stale: dict[int, tuple[str, str, frozenset[int]]],
) -> Cand | None:
    """``old`` as the audited book gives it. C and D are rebuilt from their own companies (their
    peer-set draws shuffle when a company leaves a pool). Every other family (A, B, F, G) is left
    alone unless it cites a fact under a refused or corrected value (``exposure.touches``): then the
    same uid is looked up in the audited pool, and a uid that no longer exists means ``None``
    (replace). A pick whose own inputs are untouched is returned as it is."""
    if old.family in ("C", "D"):
        return rebuild(old, ctx_a)
    if not touches(set(old.fact_ids), stale):
        return old
    same = sorted(
        (c for c in pool if c.uid == old.uid), key=lambda c: c.template_id != old.template_id
    )
    return same[0] if same else None


def _apply_audit(
    picked: dict[str, list[Picked]],
    pools_a: dict[str, list[Cand]],
    sel: Selector,
    ctx: Ctx,
    ctx_a: Ctx,
    stale: dict[int, tuple[str, str, frozenset[int]]],
) -> dict[str, dict[str, str]]:
    """For every generator-drawn pick of the audited families, in ``AUDIT_ORDER``: the item as the
    audited book gives it (same companies, same year). Equal: keep it. Different: correct it in
    place, same id. Not buildable (an input is gone, peers no longer separated): replace it from the
    audited pool, same split side and stratum first. Family E is not audited (text rows).
    ``pools_a``: subtype -> every candidate of the audited book. Returns old uid -> what happened,
    for the picks that changed."""
    out: dict[str, dict[str, str]] = {}
    for subtype in AUDIT_ORDER:
        pool = pools_a[subtype]
        kept: list[Picked] = []
        for pk in picked[subtype]:
            if pk.cand.author != "generator":
                kept.append(pk)
                continue
            new = _fresh_version(pk.cand, pool, ctx_a, stale)
            if new is not None and _same_content(new, pk.cand):
                kept.append(pk)
                continue
            side = ctx.side(pk.cand.company_key)
            got = sel.replace(
                pk,
                pool,
                first=new,
                same_side=lambda c, side=side: ctx.side(c.company_key) == side,
                reason="total_rule",
            )
            if got is None:
                out[pk.cand.uid] = {"action": "dropped"}
                continue
            kept.append(got)
            out[pk.cand.uid] = {
                "action": "corrected_in_place" if got.cand.uid == pk.cand.uid else "replaced",
                "new_uid": got.cand.uid,
                "same_side": str(ctx.side(got.cand.company_key) == side),
            }
        picked[subtype] = kept
    return out


def _subtype_pool(
    subtype: str, pools: dict[str, dict[str, list[Cand]]], g_pools: dict[str, list[Cand]]
) -> list[Cand]:
    """Every candidate that was in play for a subtype (for replacing a slot afterwards)."""
    if subtype == "G":
        return [c for k, _, _ in family_g.PLAN for c in g_pools[k]]
    return [
        c
        for fam in (*MAIN_FAMILIES, family_f)
        for k, s, _ in fam.PLAN
        if s == subtype
        for c in pools[fam.__name__][k]
    ]


def _used_questions(picked: dict[str, list[Picked]]) -> set[str]:
    return {
        normalize_question(p.cand.question) for ps in picked.values() for p in ps if p.cand.question
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dsn", default=os.environ.get(DSN_ENV))
    ap.add_argument("--pre-table", type=Path, default=Path("warehouse/raw/fsds_pre"))
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--pool-out", type=Path, default=DEFAULT_POOL)
    ap.add_argument("--second-source", choices=["companyfacts", "off"], default="companyfacts")
    ap.add_argument("--paraphrase", choices=["off", "batch", "record", "replay"], default="off")
    ap.add_argument("--drafts", choices=["off", "batch", "record", "replay"], default="off")
    ap.add_argument("--max-usd-paraphrase", type=Decimal, default=Decimal("1"))
    ap.add_argument("--max-usd-drafts", type=Decimal, default=Decimal("2"))
    ap.add_argument("--max-usd-pool", type=Decimal, default=Decimal("0.5"))
    ap.add_argument("--pool-n", type=int, default=POOL_N)
    ap.add_argument("--pool-paraphrase-share", type=float, default=0.4)
    ap.add_argument(
        "--estimate-only",
        action="store_true",
        help="print counts and cost estimates; write nothing",
    )
    args = ap.parse_args(argv)
    if not args.dsn:
        ap.error(f"set ${DSN_ENV} or pass --dsn")
    try:
        # confine early so a bad --out fails before a database connection is opened
        confine_output(args.out)
        confine_output(args.pool_out)
        check_prereg()
    except GuardError as err:
        print(f"refusing: {err}")
        return 2

    from eval.gen.analyst.source import PostgresFactSource, PostgresTextSource
    from eval.gen.make_numeric_set import sec_companyfacts

    source = PostgresFactSource(args.dsn, args.pre_table)
    text = PostgresTextSource(args.dsn) if args.drafts != "off" else None
    cf = sec_companyfacts() if args.second_source == "companyfacts" else None
    pclient = (
        LLMClient(mode=LLMMode(args.paraphrase), cassette_dir=CASSETTES_PARAPHRASE)
        if args.paraphrase != "off"
        else None
    )
    dclient = (
        LLMClient(
            mode=LLMMode(args.drafts),
            cassette_dir=CASSETTES_DRAFTS,
            registry={"composer": DRAFT_MODEL},
        )
        if args.drafts != "off"
        else None
    )
    try:
        res = generate(
            source,
            out_dir=args.out,
            pool_out=args.pool_out,
            text=text,
            companyfacts=cf,
            paraphrase_client=pclient,
            draft_client=dclient,
            max_usd_paraphrase=args.max_usd_paraphrase,
            max_usd_drafts=args.max_usd_drafts,
            max_usd_pool=args.max_usd_pool,
            pool_n=args.pool_n,
            pool_paraphrase_share=args.pool_paraphrase_share,
            estimate_only=args.estimate_only,
        )
    except GuardError as err:
        print(f"refusing: {err}")
        return 2
    s = res.summary
    print(
        json.dumps(
            {k: s[k] for k in ("counts", "split", "second_source", "written")},
            indent=2,
            default=str,
        )
    )
    print(json.dumps(s["quotas"], indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
