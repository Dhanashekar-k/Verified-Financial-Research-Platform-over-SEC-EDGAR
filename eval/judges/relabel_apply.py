"""Turn the hand-edited rubric-v3 relabel sheet into a DRAFT labeled file (Sprint B/C).

    make calibration-relabel

Input: ``eval/judges/drafts/calibration_v3_relabel.md``, where Shekar sets one ``- **New label:**``
line per flagged item (``correct`` / ``incorrect`` / ``refused``). The sheet lists only the flagged
items (12 of 46); its ``Current human label`` lines are checked against ``calibration.jsonl`` so a
stale sheet is refused.

Output: ``eval/judges/drafts/calibration_labeled.v3_relabel.jsonl``, the 46 rows of
``calibration.jsonl`` in the same format as ``calibration_labeled.jsonl`` (``human_label`` per
row), with the flagged items' labels replaced by their New label. Nothing else is written. This
module never writes ``eval/judges/calibration.jsonl`` (``check_out`` refuses it and any path
outside ``eval/judges/drafts/``); promoting the draft is Shekar's ``cp``, printed at the end.

Semantics (decided from the sheet's own instruction, "Leave ``New label`` as the current label if
it still holds"):
- Items not on the sheet (34 of 46) keep their existing label ("kept"). They are not in doubt.
- A flagged item whose New label equals its current label is "kept"; one that differs is "changed".
- A flagged item whose New label is absent, blank or not one of correct/incorrect/refused is
  "missing". It is never silently defaulted: the ids are printed and the command exits 1 WITHOUT
  writing the draft. ``--allow-missing`` writes the draft anyway, keeping the existing label for
  those items (still reported as missing, and the draft is then marked as incomplete in the output).
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from eval.judges.calibrate import KAPPA_PATH, LABELS, LABELS_PATH

DRAFTS_DIR = Path("eval/judges/drafts")
RELABEL_PATH = DRAFTS_DIR / "calibration_v3_relabel.md"
OUT_PATH = DRAFTS_DIR / "calibration_labeled.v3_relabel.jsonl"
V3_JUDGE_PATH = DRAFTS_DIR / "calibration_v3_judge.jsonl"
RESULTS_DIR = Path("eval/results")

_SECTION = re.compile(r"^## \d+\. (\S+)\s*$", re.M)
_CURRENT = re.compile(r"^- \*\*Current human label:\*\*[ \t]*(.*?)[ \t]*$", re.M)
_NEW = re.compile(r"^- \*\*New label:\*\*[ \t]*(.*?)[ \t]*$", re.M)


def check_out(out: Path) -> None:
    """``out`` must be a file under the drafts directory and never the promoted labels file."""
    resolved = out.resolve()
    if resolved == LABELS_PATH.resolve():
        raise ValueError(f"refusing to write {LABELS_PATH}: it is Shekar's to promote")
    if DRAFTS_DIR.resolve() not in resolved.parents:
        raise ValueError(f"output must be a file under {DRAFTS_DIR}/ (got {out})")


def _grab(rid: str, rx: re.Pattern[str], body: str) -> str | None:
    found = rx.findall(body)
    if len(found) > 1:
        raise ValueError(f"item {rid}: more than one line matching {rx.pattern[:30]}")
    return found[0].strip("`* \t").lower() if found else None


def parse_sheet(text: str) -> dict[str, dict[str, str | None]]:
    """id -> {"current": str | None, "new": str | None}; None when the line is absent.

    A value is returned as written (stripped, backticks/asterisks removed, lowercased); a blank
    line gives "". Validity is judged by the caller.
    """
    heads = list(_SECTION.finditer(text))
    out: dict[str, dict[str, str | None]] = {}
    for i, m in enumerate(heads):
        body = text[m.end() : heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        if m.group(1) in out:
            raise ValueError(f"item {m.group(1)} appears twice in the relabel sheet")

        out[m.group(1)] = {
            "current": _grab(m.group(1), _CURRENT, body),
            "new": _grab(m.group(1), _NEW, body),
        }
    return out


def read_rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text().splitlines() if ln.strip()]


def apply(
    rows: Sequence[dict[str, Any]], sheet: dict[str, dict[str, str | None]]
) -> tuple[list[dict[str, Any]], dict[str, list[str]]]:
    """(new rows, {"changed": ids, "kept": ids, "missing": ids}). Raises on a stale sheet."""
    by_id = {str(r["id"]): r for r in rows}
    unknown = sorted(set(sheet) - set(by_id))
    if unknown:
        raise ValueError(f"sheet ids not in the labels file: {unknown}")
    stats: dict[str, list[str]] = {"changed": [], "kept": [], "missing": []}
    new_rows: list[dict[str, Any]] = []
    for r in rows:
        rid = str(r["id"])
        old = str(r.get("human_label", ""))
        item = sheet.get(rid)
        label = old
        if item is None:
            stats["kept"].append(rid)
        else:
            if item["current"] != old:
                raise ValueError(
                    f"{rid}: sheet says current label {item['current']!r} but the labels file "
                    f"has {old!r}; the sheet is stale"
                )
            new = item["new"]
            if new not in LABELS:
                stats["missing"].append(rid)
            elif new == old:
                stats["kept"].append(rid)
            else:
                label = str(new)
                stats["changed"].append(rid)
        new_rows.append({**r, "human_label": label})
    return new_rows, stats


def write_draft(rows: Sequence[dict[str, Any]], out: Path) -> None:
    check_out(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    tmp.replace(out)


def previous_results_path(kappa_path: Path = KAPPA_PATH) -> str:
    """The results file the recorded kappa was computed on (kappa.json's results_run_id)."""
    run_id = json.loads(kappa_path.read_text()).get("results_run_id")
    if not run_id:
        return str(RESULTS_DIR / "<run>.json")
    return str(RESULTS_DIR / f"{run_id}.json")


def next_steps(out: Path, results: str) -> str:
    return (
        "Review the draft, then promote it (protected gold, so you run it):\n"
        f"  cp {out} {LABELS_PATH}\n"
        "then recompute the recorded kappa on the run the previous calibration used:\n"
        f"  make kappa RESULTS={results}\n"
        "and the rubric-v3 judge against the new labels (writes eval/judges/kappa.json):\n"
        f"  uv run python -m eval.judges.calibrate kappa --judge {V3_JUDGE_PATH} --allow-n"
    )


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m eval.judges.relabel_apply")
    ap.add_argument("--sheet", type=Path, default=RELABEL_PATH)
    ap.add_argument("--labels", type=Path, default=LABELS_PATH, help="current labels (read only)")
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    ap.add_argument("--allow-missing", action="store_true", help="keep the old label when absent")
    args = ap.parse_args(argv)
    try:
        check_out(args.out)
    except ValueError as err:
        print(f"refusing: {err}")
        return 2
    try:
        sheet = parse_sheet(args.sheet.read_text())
        rows, stats = apply(read_rows(args.labels), sheet)
    except (OSError, ValueError) as err:
        print(f"refusing: {err}")
        return 2
    n = len(rows)
    print(
        f"{n} rows: changed {len(stats['changed'])}, kept {len(stats['kept'])}, "
        f"missing {len(stats['missing'])}   (sheet items: {len(sheet)})"
    )
    for key in ("changed", "missing"):
        if stats[key]:
            print(f"  {key}: {', '.join(stats[key])}")
    if stats["missing"] and not args.allow_missing:
        print(
            "missing/blank/invalid 'New label' (must be one of "
            f"{', '.join(LABELS)}): draft NOT written. Fix the sheet, or pass --allow-missing "
            "to keep the existing label for those items."
        )
        return 1
    write_draft(rows, args.out)
    print(
        f"wrote {args.out}"
        + (" (INCOMPLETE: missing items kept their old label)" if stats["missing"] else "")
    )
    print("\n" + next_steps(args.out, previous_results_path()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
