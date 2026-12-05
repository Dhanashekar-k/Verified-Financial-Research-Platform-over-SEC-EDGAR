"""Promote a REVIEWED draft set to gold (Shekar runs this; it writes ``eval/sets/<set>.jsonl``).

    make promote-gold SET=narrative VERIFIED_BY=<your name>     # then: make gold-checksums
    make promote-gold SET=unanswerable

Running it is the statement "I reviewed these rows". The narrative draft carries review-only
fields (``_source_chunks``, the drafter's note, ...) and ``verified_by``/``verified_at`` of null;
this strips the ``_`` fields, stamps who verified and when, validates every row against the
set's schema (``eval/schemas.py``, ``extra="forbid"``), checks the row count and refuses to
overwrite an existing gold file. The unanswerable draft is validated and copied as is (the
schema has no reviewer field, so ``--verified-by`` is not recorded for it; your running this is
the review).
Claude does not run this: it writes gold (CLAUDE.md rule 2).

``adversarial_claims`` (the injected-error set, ADR-057 and ADR-076) is promoted as one file:

    make promote-gold SET=adversarial_claims VERIFIED_BY=<your name>

It refuses unless every one of the 20 rows of ``eval/sets/drafts/adversarial_review.md`` is decided
(``agree`` or ``disagree``), at least 18 agree, the sheet is the one the draft rows produce (a
sheet from an older build is refused), every row validates as an ``InjectedRow`` and
``eval/sets/adversarial_claims.jsonl`` does not exist. It copies the draft byte for byte, adds its
own line to ``eval/sets/CHECKSUMS`` (after checking the other entries still match) and writes
``eval/sets/adversarial_claims.summary.json`` with the review counts.

``analyst_v2`` (ADR-055) is promoted as a directory, ``eval/sets/analyst_v2/``:

    make promote-gold SET=analyst_v2 VERIFIED_BY=<your name>

It refuses unless the pre-registered design file still matches its pin, ``review_numeric.md``
has at least 28 ``agree`` verdicts among its 30 rows, every ``review_text.md`` item is decided
(rejected items are dropped, edited ones take the sheet's text), every row validates against
``eval/schemas.py``, and ``eval/sets/analyst_v2/`` does not exist yet. It writes the family files,
``splits.json``, a ``summary.json`` carrying the review counts, and ``CHECKSUMS``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

from eval.gen.analyst import checksums as analyst_checksums
from eval.gen.analyst import review as analyst_review
from eval.gen.analyst.guards import GitLastCommit, GuardError, check_prereg, git_last_commit
from eval.schemas import ANALYST_SET_FILES, ROW_MODELS, AnalystConversation, AnalystRow

EXPECTED_N = {"narrative": 50, "unanswerable": 50}
ADVERSARIAL_NAME = "adversarial_claims"
ADVERSARIAL_ROWS = Path("eval/sets/drafts/adversarial_claims.jsonl")
ADVERSARIAL_REVIEW = Path("eval/sets/drafts/adversarial_review.md")
ADVERSARIAL_MIN_AGREE = 18  # of the 20 sheet rows (about the 28 of 30 the numeric check asks)
ADVERSARIAL_SHEET_N = 20
_SHEET_ITEM = re.compile(r"^## \d+\. (inj-\d+) ", re.MULTILINE)
_SHEET_VERDICT = re.compile(r"^- Verdict: *(\S+)", re.MULTILINE)
DRAFTS = {
    "narrative": Path("eval/sets/drafts/narrative_selected.jsonl"),
    "unanswerable": Path("eval/sets/drafts/unanswerable.jsonl"),
}


def prepare(
    name: str, drafts: Path, verified_by: str | None, verified_on: date
) -> list[dict[str, Any]]:
    """Validated gold rows for ``name`` from its reviewed draft file."""
    if name not in DRAFTS:
        raise ValueError(f"unknown set {name!r}; choose one of {sorted(DRAFTS)}")
    rows = [json.loads(x) for x in drafts.read_text().splitlines() if x.strip()]
    if len(rows) != EXPECTED_N[name]:
        raise ValueError(f"{drafts}: {len(rows)} rows, expected {EXPECTED_N[name]}")
    model = ROW_MODELS[name]
    out: list[dict[str, Any]] = []
    for row in rows:
        row = {k: v for k, v in row.items() if not k.startswith("_")}
        if name == "narrative":
            if not verified_by or not verified_by.strip():
                raise ValueError("narrative rows need --verified-by (who reviewed them)")
            row["verified_by"] = verified_by.strip()
            row["verified_at"] = verified_on.isoformat()
        out.append(json.loads(model.model_validate(row).model_dump_json()))
    ids = [r["id"] for r in out]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate ids")
    return out


ANALYST_DRAFTS = Path("eval/sets/drafts/analyst_v2")
ANALYST_NAME = "analyst_v2"


def prepare_analyst(
    drafts_dir: Path,
    verified_by: str | None,
    verified_on: date,
    *,
    root: Path = Path("."),
    git_lookup: GitLastCommit = git_last_commit,
) -> dict[str, Any]:
    """Everything an analyst_v2 promotion would write, validated; nothing is written here.

    Returns ``{"files": {name: text}, "summary": {...}}`` (``files`` includes ``splits.json``).
    Raises ValueError (or GuardError) with the reason when the drafts may not be promoted."""
    try:
        check_prereg(root=root, git_lookup=git_lookup)
    except GuardError as err:
        raise ValueError(str(err)) from err
    if not verified_by or not verified_by.strip():
        raise ValueError("analyst_v2 needs --verified-by (who reviewed the text rows)")
    summary = json.loads((drafts_dir / "summary.json").read_text())

    sheet = (drafts_dir / "review_numeric.md").read_text()
    if analyst_review.parse_hashes(sheet) != analyst_review.compute_hashes(drafts_dir):
        raise ValueError(
            "the drafts changed after the sheet was written; regenerate the sheet and recheck "
            "(review_numeric.md is bound to the sha256 of every family file, splits.json and "
            "summary.json)"
        )
    if summary.get("second_source_enabled") is not True:
        raise ValueError(
            "the drafts were generated with the second-source check off (or the summary does not "
            "say); regenerate with --second-source companyfacts"
        )
    sampled = list(summary["review_numeric"].get("ids", []))
    if len(sampled) < analyst_review.NUMERIC_ROWS or len(set(sampled)) != len(sampled):
        raise ValueError(
            f"fewer than {analyst_review.NUMERIC_ROWS} rows were sampled for the numeric check "
            f"({len(set(sampled))} distinct); the check needs {analyst_review.NUMERIC_ROWS}"
        )
    numeric_rows: dict[str, dict[str, Any]] = {}
    for name, fname in ANALYST_SET_FILES.items():
        if name in ("analyst_a", "analyst_b", "analyst_c", "analyst_d"):
            for line in (drafts_dir / fname).read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    numeric_rows[r["id"]] = r
    numeric = analyst_review.parse_numeric_sheet((drafts_dir / "review_numeric.md").read_text())
    marked = [v.id for v in numeric]
    if len(set(marked)) != len(marked):
        raise ValueError("review_numeric.md lists an id twice")
    invented = sorted(set(marked) - set(sampled))
    if invented:
        raise ValueError(f"review_numeric.md marks ids that were not sampled: {invented[:3]}")
    if set(sampled) - set(marked):
        raise ValueError("review_numeric.md lacks some of the sampled rows")
    missing = sorted(i for i in sampled if i not in numeric_rows)
    if missing:
        raise ValueError(
            f"sampled ids that are not numeric rows (A to D) of the drafts: {missing[:3]}"
        )
    want_n = len(sampled)
    agree = sum(v.verdict == "agree" for v in numeric)
    disagree = sum(v.verdict == "disagree" for v in numeric)
    if agree < analyst_review.MIN_AGREE:
        raise ValueError(
            f"review_numeric.md: {agree} of {want_n} rows agree "
            f"({disagree} disagree, {want_n - agree - disagree} pending); at least "
            f"{analyst_review.MIN_AGREE} must agree. Send the disagreements back for a fix."
        )
    unchecked = sum(r.get("second_source_check") == "unchecked" for r in numeric_rows.values())

    text_path = drafts_dir / "review_text.md"
    decisions = (
        {d.id: d for d in analyst_review.parse_text_sheet(text_path.read_text())}
        if text_path.exists()
        else {}
    )
    pending = sorted(i for i, d in decisions.items() if d.decision == "pending")
    if pending:
        raise ValueError(f"review_text.md: {len(pending)} items undecided, first {pending[0]}")

    files: dict[str, str] = {}
    kept: set[str] = set()
    e_seen: set[str] = set()
    counts = {"accept": 0, "edit": 0, "reject": 0}
    for name, fname in ANALYST_SET_FILES.items():
        path = drafts_dir / fname
        model = AnalystConversation if name == "analyst_g" else AnalystRow
        out: list[str] = []
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            raw = {k: v for k, v in json.loads(line).items() if not k.startswith("_")}
            if raw.get("family") == "E":
                d = decisions.get(raw["id"])
                if d is None:
                    raise ValueError(f"{raw['id']}: a text row with no entry in review_text.md")
                e_seen.add(raw["id"])
                counts[d.decision] += 1
                if d.decision == "reject":
                    continue
                if d.decision == "edit":
                    if not d.question or not d.points:
                        raise ValueError(f"{raw['id']}: an edited item needs a question and points")
                    raw["question"] = d.question
                    raw["gold"]["gold_points"] = d.points
                raw["verified_by"] = verified_by.strip()
                raw["verified_at"] = verified_on.isoformat()
            valid = model.model_validate(raw)
            out.append(json.dumps(json.loads(valid.model_dump_json()), ensure_ascii=False))
            kept.add(valid.id)
        files[fname] = "".join(x + "\n" for x in out)
    unknown = set(decisions) - e_seen
    if unknown:
        raise ValueError(f"review_text.md names ids that are not in the drafts: {sorted(unknown)}")
    ids = [json.loads(x)["id"] for t in files.values() for x in t.splitlines()]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate ids")

    splits = json.loads((drafts_dir / "splits.json").read_text())
    for s in splits["sets"].values():
        s["dev"] = [i for i in s["dev"] if i in kept]
        s["test"] = [i for i in s["test"] if i in kept]
    files["splits.json"] = json.dumps(splits, indent=2, sort_keys=True) + "\n"
    summary["review_numeric"] = {
        "n": want_n,
        "ids": sampled,
        "agree": agree,
        "disagree": disagree,
        "pending": want_n - agree - disagree,
        "required_agree": analyst_review.MIN_AGREE,
    }
    summary["second_source_unchecked_numeric"] = {"unchecked": unchecked, "of": len(numeric_rows)}
    summary["review_text"] = {**counts, "verified_by": verified_by.strip()}
    summary["promoted_at"] = verified_on.isoformat()
    summary["n_rows"] = len(ids)
    files["summary.json"] = json.dumps(summary, indent=2, default=str) + "\n"
    return {"files": files, "summary": summary}


def unchecked_note(directory: Path) -> str:
    u = json.loads((directory / "summary.json").read_text())["second_source_unchecked_numeric"]
    return f"{u['unchecked']} of {u['of']} (A to D)"


def promote_analyst(
    sets_dir: Path,
    drafts_dir: Path,
    verified_by: str | None,
    verified_on: date,
    *,
    root: Path = Path("."),
    git_lookup: GitLastCommit = git_last_commit,
) -> Path:
    """Write ``<sets_dir>/analyst_v2/`` (never over an existing one) and its CHECKSUMS."""
    target = sets_dir / ANALYST_NAME
    if target.exists():
        raise ValueError(f"{target} already exists (gold is never overwritten)")
    plan = prepare_analyst(drafts_dir, verified_by, verified_on, root=root, git_lookup=git_lookup)
    tmp = sets_dir / f".{ANALYST_NAME}.tmp"
    if tmp.exists():
        raise ValueError(f"{tmp} is left over from an interrupted run; remove it by hand")
    tmp.mkdir(parents=True)
    try:
        for name, text in plan["files"].items():
            (tmp / name).write_text(text, encoding="utf-8")
        (tmp / "CHECKSUMS").write_text(analyst_checksums.compute(tmp), encoding="utf-8")
        tmp.replace(target)  # one rename: a truncated gold directory is never left behind
    except BaseException:
        for f in tmp.glob("*"):
            f.unlink()
        tmp.rmdir()
        raise
    return target


_SHEET_FIXED = (
    "## ",
    "- Base:",
    "- What changed:",
    "- Base claim:",
    "- Changed claim:",
    "- Provenance",
    "- Expected:",
)


def _sheet_content(sheet: str) -> list[str]:
    """What the reviewer was shown, without the verdict lines and any note they added."""
    return [ln.rstrip() for ln in sheet.splitlines() if ln.startswith(_SHEET_FIXED)]


def prepare_adversarial(rows_path: Path, review_path: Path) -> dict[str, Any]:
    """The checked plan to promote the injected-error set: the rows' bytes, the review counts."""
    from eval.verifier_inject import InjectedRow, review_sheet

    raw = rows_path.read_bytes()
    rows = [InjectedRow.model_validate_json(ln) for ln in raw.decode().splitlines() if ln.strip()]
    if not rows:
        raise ValueError(f"{rows_path} has no rows")
    sheet = review_path.read_text(encoding="utf-8")
    ids = _SHEET_ITEM.findall(sheet)
    verdicts = [v.lower() for v in _SHEET_VERDICT.findall(sheet)]
    if len(ids) != ADVERSARIAL_SHEET_N or len(verdicts) != len(ids):
        raise ValueError(
            f"{review_path}: {len(ids)} rows and {len(verdicts)} verdicts, expected "
            f"{ADVERSARIAL_SHEET_N} of each"
        )
    if _sheet_content(sheet) != _sheet_content(review_sheet(rows)):
        raise ValueError(
            f"{review_path} is not the sheet of {rows_path} (a row, its change or its expected "
            "outcome differs): rebuild both with `python -m eval.verifier_inject` and review again"
        )
    bad = [v for v in verdicts if v not in ("agree", "disagree")]
    if bad:
        raise ValueError(f"{len(bad)} sheet rows are still undecided (agree or disagree)")
    agree = verdicts.count("agree")
    if agree < ADVERSARIAL_MIN_AGREE:
        disagreed = [i for i, v in zip(ids, verdicts, strict=True) if v == "disagree"]
        raise ValueError(
            f"{agree} of {len(ids)} agree, at least {ADVERSARIAL_MIN_AGREE} are needed; "
            f"disagreements: {', '.join(disagreed)}"
        )
    return {
        "raw": raw,
        "summary": {
            "set": ADVERSARIAL_NAME,
            "n_rows": len(rows),
            "rows_sha256": hashlib.sha256(raw).hexdigest(),
            "review": {
                "n": len(ids),
                "agree": agree,
                "disagree": len(ids) - agree,
                "ids": ids,
                "required_agree": ADVERSARIAL_MIN_AGREE,
            },
        },
    }


def promote_adversarial(
    sets_dir: Path,
    rows_path: Path,
    review_path: Path,
    verified_by: str | None,
    verified_on: date,
) -> Path:
    """Write ``<sets_dir>/adversarial_claims.jsonl`` (never over one), its summary, and its line of
    ``<sets_dir>/CHECKSUMS`` (the other lines must still match first)."""
    from eval.check_gold import _digest, _read_checksums

    if not verified_by or not verified_by.strip():
        raise ValueError("--verified-by is required: running this says you reviewed the sheet")
    target = sets_dir / f"{ADVERSARIAL_NAME}.jsonl"
    if target.exists():
        raise ValueError(f"{target} already exists (gold is never overwritten)")
    checksums = sets_dir / "CHECKSUMS"
    root = sets_dir.parent.parent  # CHECKSUMS names paths from the repo root
    if not checksums.is_file() and any(sets_dir.glob("*.jsonl")):
        raise ValueError(f"{checksums} is missing but gold files exist; restore it first")
    entries = _read_checksums(checksums) if checksums.is_file() else {}
    for name, digest in entries.items():
        if not (root / name).is_file() or _digest(root / name) != digest:
            raise ValueError(f"{name} no longer matches CHECKSUMS; fix that before promoting")
    plan = prepare_adversarial(rows_path, review_path)
    tmp = target.with_suffix(".jsonl.tmp")  # never leave a truncated gold file behind
    tmp.write_bytes(plan["raw"])
    rel = target.relative_to(root).as_posix()
    entries[rel] = hashlib.sha256(plan["raw"]).hexdigest()
    new_sums = checksums.with_suffix(".tmp")
    try:
        new_sums.write_text(
            "".join(f"{entries[n]}  {n}\n" for n in sorted(entries)), encoding="utf-8"
        )
        tmp.replace(target)
        new_sums.replace(checksums)  # the gold file and its line land together or not at all
    except BaseException:
        tmp.unlink(missing_ok=True)
        new_sums.unlink(missing_ok=True)
        if not checksums.is_file() or rel not in _read_checksums(checksums):
            target.unlink(missing_ok=True)
        raise
    summary = {
        **plan["summary"],
        "verified_by": verified_by.strip(),
        "promoted_at": verified_on.isoformat(),
    }
    (sets_dir / f"{ADVERSARIAL_NAME}.summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return target


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("set", choices=[*sorted(DRAFTS), ANALYST_NAME, ADVERSARIAL_NAME])
    ap.add_argument("--verified-by", default=None)
    ap.add_argument("--drafts", type=Path, default=None)
    ap.add_argument("--sets-dir", type=Path, default=Path("eval/sets"))
    args = ap.parse_args(argv)
    if args.set == ADVERSARIAL_NAME:
        try:
            out = promote_adversarial(
                args.sets_dir,
                args.drafts or ADVERSARIAL_ROWS,
                ADVERSARIAL_REVIEW,
                args.verified_by,
                date.today(),
            )
        except (ValueError, OSError) as err:
            print(f"refusing: {err}", file=sys.stderr)
            return 2
        print(f"wrote {out} and its CHECKSUMS line. Next: make check-gold")
        return 0
    if args.set == ANALYST_NAME:
        try:
            out = promote_analyst(
                args.sets_dir, args.drafts or ANALYST_DRAFTS, args.verified_by, date.today()
            )
        except (ValueError, OSError, KeyError) as err:
            print(f"refusing: {err}", file=sys.stderr)
            return 2
        print(
            f"numeric rows with an unchecked second source: {unchecked_note(out)}\n"
            f"wrote {out}/ with CHECKSUMS. Verify with: "
            f"python -m eval.gen.analyst.checksums --verify {out}"
        )
        return 0
    target = args.sets_dir / f"{args.set}.jsonl"
    if target.exists():
        print(f"refusing: {target} already exists (gold is never overwritten)", file=sys.stderr)
        return 2
    try:
        rows = prepare(args.set, args.drafts or DRAFTS[args.set], args.verified_by, date.today())
    except (ValueError, OSError) as err:
        print(f"refusing: {err}", file=sys.stderr)
        return 2
    tmp = target.with_suffix(".jsonl.tmp")  # never leave a truncated gold file behind
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    tmp.replace(target)
    print(f"wrote {target} ({len(rows)} rows). Next: make gold-checksums && make check-gold")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
