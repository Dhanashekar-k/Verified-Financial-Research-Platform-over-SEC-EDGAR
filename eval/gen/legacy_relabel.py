"""Year labels in the legacy gold questions (ADR-087): a review sheet, and a promote path for it.

    uv run python -m eval.gen.legacy_relabel prepare   # writes drafts/legacy_fy_relabel_review.md
    uv run python -m eval.gen.legacy_relabel promote --verified-by "<name>"   # YOU run this

The legacy numeric and narrative questions name a fiscal year by the project key (the year of the
period's end, shifted by the company's FSDS offset). For companies that name a year differently
(ADR-087) the question then disagrees with the company's own label: "Salesforce fiscal year 2022"
asks for the year ended 2023-01-31, which Salesforce calls fiscal 2023. ``prepare`` reads the gold
files (never writes them) and writes a sheet with, for each of the 14 items, the current question,
the corrected question (only the year label changes, to the company's own), the gold period end,
the 10-K cover's "fiscal year ended" date, the gold value (unchanged), the filing link and
``Decision: pending``.

``promote`` rewrites ONLY the ``question`` text of items decided ``accept`` or ``edit`` (an edit is
the "Corrected question" line as you changed it), in ``numeric_auto.jsonl`` and ``narrative.jsonl``,
and re-checksums only those two files. It refuses while any decision is ``pending``, when any gold
file no longer matches ``eval/sets/CHECKSUMS``, when a gold question is no longer the one that was
reviewed, and when a row could not be rewritten byte for byte except its question. The gold values,
fact ids and every other field are untouched. Decisions: pending, accept, edit, reject.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from app.engine.plan.fiscal_labels import own_label

SHEET = Path("eval/sets/drafts/legacy_fy_relabel_review.md")
APPLIED = Path("eval/sets/drafts/legacy_fy_relabel_applied.json")
FILES = ("numeric_auto.jsonl", "narrative.jsonl")
DECISIONS = ("pending", "accept", "edit", "reject")


@dataclass(frozen=True)
class Spec:
    file: str
    slots: tuple[tuple[str, int], ...]  # (company "a" = the row's, "b" = compare_cik; key offset)
    subs: tuple[tuple[str, str], ...]  # (text in the gold question, replacement with {0}, {1}...)


def _s(file: str, slots: tuple[tuple[str, int], ...], old: str, new: str) -> Spec:
    return Spec(file, slots, ((old, new),))


NUM, NAR = "numeric_auto.jsonl", "narrative.jsonl"
A0 = (("a", 0),)
SPECS: dict[str, Spec] = {
    "num-0067": _s(NUM, A0, "fiscal year 2022", "fiscal year {0}"),
    "num-0202": _s(
        NUM,
        (("a", 0), ("b", 0)),
        "In fiscal year 2023, how much more",
        "In fiscal year {0} (McKesson Corp) and fiscal year {1} (TE Connectivity plc), "
        "how much more",
    ),  # fmt: skip
    "num-0206": _s(
        NUM, (("a", 0), ("b", 0)), "MCK vs CAH SG&A FY2023", "MCK FY{0} vs CAH FY{1} SG&A"
    ),
    "nar-033": _s(NAR, A0, "fiscal 2021 10-K", "fiscal {0} 10-K"),
    "num-0008": _s(NUM, A0, "fiscal year 2022", "fiscal year {0}"),
    "num-0016": _s(NUM, A0, "fiscal 2021", "fiscal {0}"),
    "num-0042": _s(NUM, A0, "fiscal year 2021", "fiscal year {0}"),
    "num-0074": _s(NUM, A0, "fiscal year 2021", "fiscal year {0}"),
    "num-0084": _s(NUM, A0, "Q2 FY2022", "Q2 FY{0}"),
    "num-0103": _s(NUM, A0, "Q2 2023", "Q2 {0}"),
    "num-0129": _s(NUM, (("a", -1), ("a", 0)), "Q1 FY2020 to Q1 FY2021", "Q1 FY{0} to Q1 FY{1}"),
    "num-0198": _s(
        NUM,
        (("a", -1), ("a", 0)),
        "between fiscal 2021 and fiscal 2022",
        "between fiscal {0} and fiscal {1}",
    ),  # fmt: skip
    "num-0209": _s(
        NUM,
        (("a", 0), ("b", 0)),
        "Flex vs Dover: noncurrent LT debt gap at FY2021 end",
        "Flex FY{0} vs Dover FY{1}: noncurrent LT debt gap at year end",
    ),  # fmt: skip
    "nar-030": _s(NAR, A0, "fiscal 2021 10-K", "fiscal {0} 10-K"),
}


def slot_pairs(row: dict[str, Any], spec: Spec) -> list[tuple[int, int]]:
    """The (cik, project key) behind each ``{n}`` of the spec."""
    ciks = {"a": row["cik"], "b": row.get("compare_cik")}
    return [(int(ciks[who]), int(row["fiscal_year"]) + d) for who, d in spec.slots]


def corrected_question(row: dict[str, Any]) -> str:
    """The gold question with its year label(s) replaced by the company's own."""
    spec = SPECS[row["id"]]
    labels = [own_label(cik, key) for cik, key in slot_pairs(row, spec)]
    q: str = row["question"]
    for old, new in spec.subs:
        if q.count(old) != 1:
            raise ValueError(f"{row['id']}: {old!r} does not occur exactly once in {q!r}")
        q = q.replace(old, new.format(*labels))
    return q


@dataclass(frozen=True)
class Item:
    id: str
    file: str
    split: str
    current: str
    corrected: str
    decision: str


def render_sheet(items: list[Item], details: dict[str, list[str]], header: str = "") -> str:
    out = [
        "# Legacy gold: year labels under ADR-087 (review)",
        "",
        "Only the year label of each question changes, to the company's own. Set each "
        "`Decision:` to `accept` (use the corrected question), `edit` (change the "
        "`Corrected question:` line first) or `reject` (leave the gold as it is). Then YOU run "
        '`uv run python -m eval.gen.legacy_relabel promote --verified-by "<your name>"` '
        '(or `make promote-legacy-relabel VERIFIED_BY="<your name>"`); it refuses while any '
        "decision is `pending`. The gold values, fact ids and every other field never change.",
        "",
    ]
    if header:
        out += [header, ""]
    for it in items:
        out += [
            f"### {it.id} ({it.file}, {it.split})",
            f"- Current question: {it.current}",
            f"- Corrected question: {it.corrected}",
            *details.get(it.id, []),
            f"- Decision: {it.decision}",
            "",
        ]
    return "\n".join(out)


_HEAD = re.compile(r"^### (\S+) \((\S+), (\w+)\)$")


def parse_sheet(text: str) -> list[Item]:
    items: list[Item] = []
    cur: dict[str, str] = {}

    def flush() -> None:
        if cur:
            absent = {"id", "file", "split", "current", "corrected", "decision"} - set(cur)
            if absent:
                raise ValueError(f"{cur['id']}: the sheet lost its {sorted(absent)} line(s)")
            items.append(
                Item(
                    cur["id"],
                    cur["file"],
                    cur["split"],
                    cur["current"],
                    cur["corrected"],
                    cur["decision"],
                )  # fmt: skip
            )

    for line in text.splitlines():
        if m := _HEAD.match(line):
            flush()
            cur = {"id": m[1], "file": m[2], "split": m[3]}
        elif cur and line.startswith("- Current question: "):
            cur["current"] = line.removeprefix("- Current question: ")
        elif cur and line.startswith("- Corrected question: "):
            cur["corrected"] = line.removeprefix("- Corrected question: ")
        elif cur and line.startswith("- Decision: "):
            cur["decision"] = line.removeprefix("- Decision: ").strip()
    flush()
    return items


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rewrite_line(line: str, new_question: str) -> str:
    """The row's JSON line with only ``question`` changed, or an error if the line is not the
    plain ``json.dumps`` of its row (so that nothing else could shift)."""
    row = json.loads(line)
    for ascii_only in (False, True):
        if json.dumps(row, ensure_ascii=ascii_only) == line:
            row["question"] = new_question
            return json.dumps(row, ensure_ascii=ascii_only)
    raise ValueError(f"{row.get('id')}: the line is not a plain json.dumps of its row")


def promote(
    root: Path,
    sheet: Path,
    *,
    verified_by: str,
    today: date | None = None,
    expected: frozenset[str] | None = None,
) -> list[str]:
    """Apply the accepted and edited questions to the gold files; returns the changed ids.

    The sheet must hold exactly the ``expected`` items (default: every id of ``SPECS``), each in
    the file ``SPECS`` names, so an edited or truncated sheet cannot reach another gold row. An
    ``accept`` must carry the generated corrected question; any other text is an ``edit``."""
    from eval.check_gold import _read_checksums

    if not verified_by or not verified_by.strip():
        raise ValueError("--verified-by is required: running this says you reviewed the sheet")
    items = parse_sheet(sheet.read_text(encoding="utf-8"))
    if not items:
        raise ValueError(f"{sheet} has no items")
    want = frozenset(SPECS) if expected is None else expected
    got = [i.id for i in items]
    if len(got) != len(set(got)) or set(got) != set(want):
        raise ValueError(
            f"the sheet must hold exactly its {len(want)} items; "
            f"missing {sorted(set(want) - set(got))}, unexpected {sorted(set(got) - set(want))}"
        )
    wrong_file = [i.id for i in items if i.file != SPECS[i.id].file]
    if wrong_file:
        raise ValueError(f"the file of {wrong_file} is not the one the sheet was made for")
    bad = [i.id for i in items if i.decision not in DECISIONS]
    if bad:
        raise ValueError(f"unknown decision for {bad}; use one of {', '.join(DECISIONS)}")
    pending = [i.id for i in items if i.decision == "pending"]
    if pending:
        raise ValueError(f"{len(pending)} decision(s) still pending: {', '.join(pending)}")
    sets = root / "eval" / "sets"
    checksums = sets / "CHECKSUMS"
    entries = _read_checksums(checksums)
    for name, digest in entries.items():
        if not (root / name).is_file() or _digest(root / name) != digest:
            raise ValueError(f"{name} no longer matches CHECKSUMS; fix that before promoting")
    todo = {i.id: i for i in items if i.decision in ("accept", "edit")}
    if any(not i.corrected.strip() for i in todo.values()):
        raise ValueError("a corrected question is empty")
    new_text: dict[str, str] = {}
    changed: list[str] = []
    for name in sorted({i.file for i in todo.values()}):
        original = (sets / name).read_text(encoding="utf-8")
        lines = original.splitlines()
        if "\n".join(lines) + "\n" != original:
            raise ValueError(f"{name} is not plain newline-terminated lines; refusing to rewrite")
        out: list[str] = []
        for ln in lines:
            rid = json.loads(ln)["id"] if ln.strip() else None
            item = todo.get(rid) if rid else None
            if item and item.file == name:
                if json.loads(ln)["question"] != item.current:
                    raise ValueError(f"{rid}: the gold text is no longer the question reviewed")
                if item.decision == "accept" and item.corrected != corrected_question(
                    json.loads(ln)
                ):
                    raise ValueError(f"{rid}: `accept` needs the generated text; use `edit`")
                if item.corrected != item.current:
                    ln = _rewrite_line(ln, item.corrected)
                    changed.append(item.id)
            out.append(ln)
        new_text[name] = "\n".join(out) + "\n"
    missing = (
        set(todo) - {i for i in changed} - {i.id for i in todo.values() if i.corrected == i.current}
    )
    if missing:
        raise ValueError(f"not found in their gold file: {sorted(missing)}")
    if not changed:
        return []
    tmps = {}
    try:
        for name, text in new_text.items():
            tmp = (sets / name).with_suffix(".jsonl.tmp")
            tmp.write_text(text, encoding="utf-8")
            tmps[name] = tmp
            entries[f"eval/sets/{name}"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        sums = checksums.with_suffix(".tmp")
        sums.write_text("".join(f"{entries[n]}  {n}\n" for n in sorted(entries)), encoding="utf-8")
        for name, tmp in tmps.items():
            tmp.replace(sets / name)
        sums.replace(checksums)
    finally:
        for tmp in (*tmps.values(), checksums.with_suffix(".tmp")):
            tmp.unlink(missing_ok=True)
    entry = {
        "verified_by": verified_by.strip(),
        "applied_at": (today or date.today()).isoformat(),
        "changed": {i: {"from": todo[i].current, "to": todo[i].corrected} for i in sorted(changed)},
    }
    log_path = root / APPLIED
    log_path.parent.mkdir(parents=True, exist_ok=True)
    runs = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
    log_path.write_text(json.dumps([*runs, entry], indent=2) + "\n", encoding="utf-8")
    return sorted(changed)


def _fmt_value(row: dict[str, Any]) -> str:
    return f"{row['gold_value']} {row['unit']}"


def prepare(root: Path, lookup: Any, out: Path) -> list[Item]:
    """Write the sheet (every decision pending). ``lookup(cik, key)`` is review_fy_lines'."""
    from eval.gen.review_fy_lines import year_lines

    splits = json.loads((root / "eval/sets/splits.json").read_text())["sets"]
    side = {i: s for st in splits.values() for s, ids in st.items() for i in ids}
    rows: dict[str, dict[str, Any]] = {}
    for name in FILES:
        for ln in (root / "eval/sets" / name).read_text(encoding="utf-8").splitlines():
            r = json.loads(ln)
            if r["id"] in SPECS:
                rows[r["id"]] = r
    missing = set(SPECS) - set(rows)
    if missing:
        raise ValueError(f"not in the gold files: {sorted(missing)}")
    items: list[Item] = []
    details: dict[str, list[str]] = {}
    for rid in SPECS:  # the order the review asked for
        r = rows[rid]
        pairs = list(dict.fromkeys(slot_pairs(r, SPECS[rid])))
        fiscal = r.get("fiscal_period")
        if r.get("period_end"):
            det = [f"- Period end (gold): {r['period_end']}" + (f" ({fiscal})" if fiscal else "")]
        else:
            det = [
                "- Period end (gold): not recorded (a narrative row; its gold is a 10-K passage)"
            ]
        det += [year_lines(c, k, lookup) for c, k in pairs]
        for c, k in pairs:
            _, accession, _ = lookup(c, k)
            if accession:
                det.append(
                    f"- Filing: https://www.sec.gov/Archives/edgar/data/{c}/"
                    f"{accession.replace('-', '')}/ ({accession})"
                )
        det.append(
            f"- Gold value (unchanged): {_fmt_value(r)}"
            if "gold_value" in r
            else "- Gold: gold points (unchanged)"
        )
        details[rid] = det
        items.append(
            Item(
                rid,
                SPECS[rid].file,
                side.get(rid, "unknown"),
                r["question"],
                corrected_question(r),
                "pending",
            )
        )
    digests = ", ".join(f"{n} {_digest(root / 'eval/sets' / n)[:12]}" for n in FILES)
    header = f"Gold files read (not changed): {digests}."
    out.write_text(render_sheet(items, details, header), encoding="utf-8")
    return items


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prepare")
    p = sub.add_parser("promote")
    p.add_argument("--verified-by", required=True)
    args = ap.parse_args(argv)
    root = Path.cwd()
    if args.cmd == "prepare":
        from eval.gen.review_fy_lines import DbLookup

        dsn = os.environ.get("EDGARQA_SERVING_DSN")
        if not dsn:
            ap.error("set EDGARQA_SERVING_DSN (read only)")
        items = prepare(root, DbLookup(dsn), root / SHEET)
        print(f"wrote {SHEET}: {len(items)} items, every decision pending")
        print("After you set the decisions, YOU run:")
        print('  uv run python -m eval.gen.legacy_relabel promote --verified-by "<your name>"')
        print("then:  make check-gold")
        return 0
    try:
        changed = promote(root, root / SHEET, verified_by=args.verified_by)
    except ValueError as e:
        print(f"refused: {e}")
        return 1
    print(f"rewrote the question of {len(changed)} item(s): {', '.join(changed) or 'none'}")
    print("Next: make check-gold")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
