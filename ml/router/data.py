"""Router data: the pool and out-of-scope draws, their planner labels, leakage controls, the
group split (M07 section 3.1).

A question's **group** is the template it was drawn from (a paraphrase's group is
``paraphrase:<label>``); a split never separates a group, so a val or test row is never a
re-wording of a train row's template. Every group goes wholly to train, val or test.
"""

from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from eval.gen.analyst.core import load_forbidden, normalize_question
from eval.gen.analyst.pool import HYBRID, NARRATIVE, NUMERIC
from ml.router.schemas import CLASSES, LabeledQuestion, PoolQuestion

POOL_PATH = Path("eval/sets/drafts/router_pool.jsonl")
OOS_PATH = Path("eval/sets/drafts/router_oos.jsonl")
LABELS_PATH = Path("data/router/labels.jsonl")
SIM_THRESHOLD = 0.92  # a train item this close (cosine) to a val or test item is dropped


# --- the forbidden set ---------------------------------------------------------------------------


def _questions_in(obj: Any) -> Iterable[str]:
    """Every ``question`` string in a nested JSON value (a conversation's turns included)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "question" and isinstance(v, str):
                yield v
            else:
                yield from _questions_in(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _questions_in(v)


def forbidden_questions(root: Path = Path(".")) -> set[str]:
    """Normalised questions no router training row may equal: the planner few-shots, every legacy
    set, and every ``analyst_v2`` question (promoted or draft, conversations included).
    Read-only."""
    out = set(load_forbidden(root))
    for sub in ("eval/sets/analyst_v2", "eval/sets/drafts/analyst_v2"):
        base = root / sub
        if not base.exists():
            continue
        for f in sorted(base.rglob("*.jsonl")):
            for line in f.read_text().splitlines():
                if line.strip():
                    out.update(normalize_question(q) for q in _questions_in(json.loads(line)))
    return out


def load_pool(path: Path = POOL_PATH) -> list[PoolQuestion]:
    return [PoolQuestion.model_validate_json(ln) for ln in path.read_text().splitlines() if ln]


def assert_disjoint(rows: Iterable[PoolQuestion | LabeledQuestion], forbidden: set[str]) -> None:
    """The pool must be disjoint from every eval item; one overlap is a stop, not a warning."""
    bad = [r.id for r in rows if normalize_question(r.question) in forbidden]
    if bad:
        raise ValueError(f"{len(bad)} router training questions equal an eval question: {bad[:5]}")


# --- groups --------------------------------------------------------------------------------------


def _template_regex(tpl: str) -> re.Pattern[str]:
    parts = re.split(r"\{[a-z0-9]+\}", tpl)
    return re.compile("^" + ".+?".join(re.escape(p) for p in parts) + "$", re.IGNORECASE)


def _literal_len(tpl: str) -> int:
    return len(re.sub(r"\{[a-z0-9]+\}", "", tpl).strip())


def _templates() -> tuple[tuple[str, re.Pattern[str], int], ...]:
    from ml.router.oos import TEMPLATES as OOS

    pool = [
        (f"{kind}:{i}", t)
        for kind, bank in (("numeric", NUMERIC), ("narrative", NARRATIVE), ("hybrid", HYBRID))
        for i, t in enumerate(bank)
    ]
    oos = [(f"oos:{i}", t) for i, (_, t) in enumerate(OOS)]
    return tuple((name, _template_regex(t), _literal_len(t)) for name, t in [*pool, *oos])


_ALL_TEMPLATES = _templates()


def group_of(question: str, source: str, label: str) -> str:
    """The template a pool question was drawn from (the matching template with the most literal
    text: "{co} {m} {fy}" matches nearly any question, so a longer fit wins), or
    ``paraphrase:<label>`` for a paraphrase."""
    if source == "paraphrase":
        return f"paraphrase:{label}"
    best: tuple[int, str] | None = None
    # an out-of-scope draw is grouped among the out-of-scope templates only (its "What was {pr}'s
    # revenue in {fy}?" has the same shape as a numeric template), a pool row among the pool's
    wanted = "oos:" if source == "template_out_of_scope" else None
    for name, rx, literal in _ALL_TEMPLATES:
        if (name.startswith("oos:")) != (wanted is not None):
            continue
        if rx.match(question) and (best is None or literal > best[0]):
            best = (literal, name)
    return best[1] if best else f"other:{source}"


# --- labels --------------------------------------------------------------------------------------


def load_labeled(path: Path = LABELS_PATH) -> list[LabeledQuestion]:
    if not path.exists():
        raise FileNotFoundError(
            f"{path} does not exist: run the label job first (`make router-label`, Sprint B, "
            "batch mode); `make router-train SEED=13 STUB=1` trains on stub data to check the code"
        )
    return [LabeledQuestion.model_validate_json(ln) for ln in path.read_text().splitlines() if ln]


def data_sha256(rows: Sequence[LabeledQuestion]) -> str:
    h = hashlib.sha256()
    for r in sorted(rows, key=lambda r: r.id):
        h.update(f"{r.id}\t{r.question}\t{r.label}\n".encode())
    return h.hexdigest()


# --- split ---------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Split:
    train: list[LabeledQuestion]
    val: list[LabeledQuestion]
    test: list[LabeledQuestion]

    def sizes(self) -> dict[str, int]:
        return {"train": len(self.train), "val": len(self.val), "test": len(self.test)}

    def class_counts(self) -> dict[str, dict[str, int]]:
        return {
            name: {c: Counter(r.label for r in rows)[c] for c in CLASSES}
            for name, rows in (("train", self.train), ("val", self.val), ("test", self.test))
        }


def split_by_group(
    rows: Sequence[LabeledQuestion],
    seed: int,
    fractions: tuple[float, float, float] = (0.6, 0.2, 0.2),
    *,
    attempts: int = 500,
    tolerance: float = 0.08,
) -> Split:
    """Whole groups to train, val or test. A seeded shuffle of the groups, each placed in the split
    furthest below its target share; the first shuffle (seed, seed + 1, ...) in which every split
    holds all four classes and no share is more than ``tolerance`` off its target is used.
    Deterministic in ``seed``. Raises when no shuffle in ``attempts`` does (the data, not the code,
    is the problem: label more, or merge groups)."""
    by_group: dict[str, list[LabeledQuestion]] = defaultdict(list)
    for r in rows:
        by_group[r.group].append(r)
    groups = sorted(by_group)
    total = len(rows)
    last: Split | None = None
    for attempt in range(attempts):
        order = list(groups)
        random.Random(seed + attempt).shuffle(order)
        parts: list[list[LabeledQuestion]] = [[], [], []]
        for g in order:
            deficits = [fractions[i] * total - len(parts[i]) for i in range(3)]
            parts[max(range(3), key=lambda i: (deficits[i], -i))].extend(by_group[g])
        split = Split(*parts)
        last = split
        has_all = all(
            set(CLASSES) <= {r.label for r in part} for part in (split.train, split.val, split.test)
        )
        close = all(abs(len(parts[i]) / total - fractions[i]) <= tolerance for i in range(3))
        if has_all and close:
            return split
    assert last is not None
    raise ValueError(
        f"no group split in {attempts} shuffles gives every split all four classes within "
        f"{tolerance:.0%} of its share (last: {last.class_counts()}): more labelled data is needed"
    )


# --- leakage -------------------------------------------------------------------------------------


def drop_near_duplicates(
    train_x: np.ndarray, others: np.ndarray, threshold: float = SIM_THRESHOLD
) -> np.ndarray:
    """A boolean keep-mask over ``train_x``: False where a row's cosine similarity to any row of
    ``others`` (unit-norm vectors) exceeds ``threshold``."""
    if len(others) == 0 or len(train_x) == 0:
        return np.ones(len(train_x), dtype=bool)
    sims = train_x @ others.T
    return ~(sims.max(axis=1) > threshold)
