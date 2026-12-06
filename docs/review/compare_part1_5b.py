"""Sprint C part 1.5b: one comparison table from result files only (no model calls).

    uv run python docs/review/compare_part1_5b.py --out eval/results/sprint_c_part1_5b/compare.json

Rows: B0 and B1 (existing cassettes), the engine in part 1, part 1.5 and part 1.5b, the verifier arm
in the same three states. Columns: correct, wrong, abstained, coverage (answered of 45), precision
(correct of answered) and the gold page reaching the writer (of the rows that reached retrieval).
Paired bootstrap: 10,000 resamples, seed 13, on the per-row 0/1 indicator, for the differences the
pre-registered rule needs ("more correct and no more wrong than the baseline").
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

R = Path("eval/results")
GOLD = json.loads(Path("eval/sets/drafts/financebench_evidence_chunks.json").read_text())[
    "gold_chunk_ids"
]
FILES = {
    "B0 naive RAG": "2026-12-05T21-24-31Z_b0-0.2.0_haiku.json",
    "B1 long context": "2026-12-05T21-22-12Z_longctx-0.1.0_haiku.json",
    "engine, part 1": "2026-12-05T23-20-19Z_engine-0.7.0_haiku.json",
    "engine, part 1.5": "2026-12-06T01-05-34Z_engine-0.7.0_haiku.json",
    "engine, part 1.5b": "2026-12-06T03-17-59Z_engine-0.7.0_haiku.json",
    "engine+verifier, part 1": "2026-12-05T23-26-42Z_engine-0.7.0_haiku_verifier.json",
    "engine+verifier, part 1.5": "2026-12-06T02-21-53Z_engine-0.7.0_haiku_verifier.json",
    "engine+verifier, part 1.5b": "2026-12-06T03-22-30Z_engine-0.7.0_haiku_verifier.json",
}


def rows(name: str) -> dict[str, dict[str, Any]]:
    run = json.loads((R / FILES[name]).read_text())
    return {q["id"]: q for q in run["per_question"] if q["set"] == "financebench"}


def gold_in_context(q: dict[str, Any]) -> bool | None:
    shown = q.get("shown_chunk_ids")
    if not shown:
        return None  # did not reach retrieval (B0/B1 do not report it the same way)
    return bool(set(GOLD[q["id"]]) & set(shown))


def single_ci(name: str, resamples: int = 10_000, seed: int = 13) -> dict[str, list[float | None]]:
    """95% bootstrap CIs (rows resampled) for coverage and precision of one system."""
    states = [q["state"] for q in rows(name).values()]
    rng = random.Random(seed)
    cov: list[float] = []
    prec: list[float] = []
    for _ in range(resamples):
        draw = [rng.choice(states) for _ in states]
        c, w = draw.count("correct"), draw.count("wrong")
        cov.append((c + w) / len(draw))
        if c + w:
            prec.append(c / (c + w))
    cov.sort()
    prec.sort()

    def ci(v: list[float]) -> list[float | None]:
        return (
            [round(v[int(0.025 * len(v))], 3), round(v[int(0.975 * len(v))], 3)]
            if v
            else [None, None]
        )

    return {"coverage_ci95": ci(cov), "precision_ci95": ci(prec)}


def summary(name: str) -> dict[str, Any]:
    rs = rows(name)
    n = len(rs)
    c = sum(q["state"] == "correct" for q in rs.values())
    w = sum(q["state"] == "wrong" for q in rs.values())
    a = n - c - w
    ctx = [gold_in_context(q) for q in rs.values()]
    reached = [x for x in ctx if x is not None]
    return {
        "n": n, "correct": c, "wrong": w, "abstained": a, "answered": c + w,
        "coverage": round((c + w) / n, 3), "precision": round(c / (c + w), 3) if c + w else None,
        "gold_page_in_context": sum(reached) if name.startswith("engine") else None,
        "reached_retrieval": len(reached) if name.startswith("engine") else None,
        "file": FILES[name], **single_ci(name),
    }  # fmt: skip


def paired(a: str, b: str, state: str, resamples: int = 10_000, seed: int = 13) -> dict[str, Any]:
    ra, rb = rows(a), rows(b)
    ids = sorted(ra)
    d = [int(ra[i]["state"] == state) - int(rb[i]["state"] == state) for i in ids]
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(d) for _ in d) / len(d) for _ in range(resamples))
    return {
        "diff": round(sum(d) / len(d), 4),
        "ci95": [round(means[int(0.025 * resamples)], 4), round(means[int(0.975 * resamples)], 4)],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    table = {name: summary(name) for name in FILES}
    pairs = {}
    for new, base in [
        ("engine, part 1.5b", "B0 naive RAG"),
        ("engine+verifier, part 1.5b", "B0 naive RAG"),
        ("engine, part 1.5b", "engine, part 1.5"),
        ("engine, part 1.5b", "engine, part 1"),
        ("engine+verifier, part 1.5b", "engine+verifier, part 1.5"),
    ]:
        for state in ("correct", "wrong"):
            pairs[f"{new} minus {base}, {state}"] = paired(new, base, state)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"n": 45, "seed": 13, "resamples": 10000, "table": table,
                               "paired": pairs}, indent=1) + "\n")  # fmt: skip
    for name, t in table.items():
        gold = f"{t['gold_page_in_context']}/{t['reached_retrieval']}"
        print(
            f"{name:30} {t['correct']:3} {t['wrong']:3} {t['abstained']:3}  "
            f"cov {t['coverage']:.3f} {t['coverage_ci95']}  "
            f"prec {t['precision']} {t['precision_ci95']}  gold-in-ctx {gold}"
        )
    for k, v in pairs.items():
        print(k, v)


if __name__ == "__main__":
    main()
