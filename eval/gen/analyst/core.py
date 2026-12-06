"""Shared machinery: candidates, question text helpers, the second-source checker and the picker.

A family module builds ``Cand`` objects (a fully typed gold plus its question and input facts).
``Selector.pick`` then walks them in ``stratified_pick`` order (division x year x metric x
cadence, seeded) and applies the quotas: at most 5 items per primary company, a soft cap per
metric, no near-duplicate question inside a subtype (token Jaccard above 0.8), no question equal
to a planner few-shot or a legacy eval question, and the second-source check on every input fact
(a mismatch drops the item and is logged).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, OrderedDict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from app.engine.plan.fiscal_labels import own_label
from eval.gen.make_numeric_set import CompanyFacts, period_phrase, second_source, stratified_pick
from eval.gen.numeric_policy import Fact

SEED = 13
COMPANY_CAP = 5
JACCARD_MAX = 0.8

# --- text helpers -------------------------------------------------------------------------------


def normalize_question(text: str) -> str:
    """Case and punctuation removed, spaces collapsed: the equality used by every leakage test."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def tokens(text: str) -> set[str]:
    return set(normalize_question(text).split())


def jaccard(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    return len(ta & tb) / len(ta | tb) if ta | tb else 1.0


def stable_int(*parts: object) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def choose(options: Sequence[Any], *parts: object) -> Any:
    """Deterministic pick from ``options`` keyed by ``parts`` (no shared RNG state)."""
    return options[stable_int(*parts) % len(options)]


def per(fy: int, fp: str = "FY", instant: bool = False, cik: int | None = None) -> str:
    """ "fiscal year 2023" / "the end of fiscal year 2023" / "Q2 of fiscal year 2023".

    ``fy`` is the project's key; the text carries the company's own label (ADR-087)."""
    p = period_phrase(own_label(cik, fy), fp)
    return f"the end of {p}" if instant else p


def month_year(d: date) -> str:
    return d.strftime("%B %Y")


def fmt_money(v: Any) -> str:
    n = float(v)
    for div, unit in ((1e9, "billion"), (1e6, "million")):
        if abs(n) >= div:
            return f"${n / div:,.2f} {unit}"
    return f"${n:,.0f}"


# --- candidates ---------------------------------------------------------------------------------


@dataclass(frozen=True, eq=False)
class Cand:
    family: str
    subtype: str
    uid: str
    template_id: str
    question: str
    ciks: tuple[int, ...]
    division: str
    primary_fy: int | None
    fiscal_years: tuple[int, ...]
    fiscal_period: str
    metrics: tuple[str, ...]
    gold: Any  # one of eval.schemas gold models
    facts: tuple[Fact, ...] = ()
    period_end: date | None = None
    # alternatives a paraphrase must keep (any one of each inner tuple, lower case substrings)
    must_keep: tuple[tuple[str, ...], ...] = ()
    author: str = "generator"
    extra: dict[str, Any] = field(default_factory=dict)
    # the years the question text writes (the companies' own labels); empty: same as fiscal_years
    label_years: tuple[int, ...] = ()

    # --- the attributes stratified_pick reads
    @property
    def cik(self) -> int:
        return self.ciks[0] if self.ciks else 0

    @property
    def company_key(self) -> str:
        """What the per-company cap and the company-disjoint split group on."""
        return str(self.extra.get("company_key", self.cik))

    @property
    def metric(self) -> str:
        return self.metrics[0] if self.metrics else self.subtype

    @property
    def qtype(self) -> str:
        return self.subtype

    @property
    def fiscal_year(self) -> int:
        return self.primary_fy or 0

    @property
    def stratum(self) -> tuple[str, int, str, str]:
        return (
            self.division,
            self.fiscal_year,
            self.metric,
            "annual" if self.fiscal_period == "FY" else "quarterly",
        )

    @property
    def fact_ids(self) -> list[int]:
        return [f.fact_id for f in self.facts]

    @property
    def source_tags(self) -> list[str]:
        return [f.tag for f in self.facts]


# --- second source ------------------------------------------------------------------------------


class _Memo:
    """Keeps the last few companyfacts documents (each is tens of MB once parsed)."""

    def __init__(self, fn: CompanyFacts, keep: int = 4) -> None:
        self._fn, self._keep = fn, keep
        self._cache: OrderedDict[int, dict[str, Any] | None] = OrderedDict()

    def __call__(self, cik: int) -> dict[str, Any] | None:
        if cik in self._cache:
            self._cache.move_to_end(cik)
            return self._cache[cik]
        doc = self._fn(cik)
        self._cache[cik] = doc
        while len(self._cache) > self._keep:
            self._cache.popitem(last=False)
        return doc


class SecondSourceChecker:
    """``make_numeric_set.second_source`` over one item's facts. No source: everything unchecked."""

    def __init__(self, companyfacts: CompanyFacts | None) -> None:
        self._cf = _Memo(companyfacts) if companyfacts is not None else None
        self.mismatches: list[dict[str, Any]] = []

    def check(self, row_id: str, facts: Sequence[Fact]) -> str:
        if not facts:
            return "n/a"
        if self._cf is None:
            return "unchecked"
        status, bad = second_source({row_id: list(facts)}, self._cf)
        self.mismatches += bad
        return status[row_id]


# --- selection ----------------------------------------------------------------------------------


@dataclass
class Picked:
    cand: Cand
    second_source: str


@dataclass
class Selector:
    seed: int = SEED
    checker: SecondSourceChecker = field(default_factory=lambda: SecondSourceChecker(None))
    forbidden: set[str] = field(default_factory=set)  # normalised questions never to emit
    metric_cap: int = 10_000
    company_cap: int = COMPANY_CAP
    per_company: Counter[str] = field(default_factory=Counter)
    per_metric: Counter[str] = field(default_factory=Counter)
    questions: set[str] = field(default_factory=set)
    by_subtype: dict[str, list[str]] = field(default_factory=dict)
    taken: set[str] = field(default_factory=set)  # fact keys already used by a picked item
    uids: set[str] = field(default_factory=set)  # uids of every picked item
    drops: Counter[str] = field(default_factory=Counter)

    def reserve(self, cand: Cand) -> None:
        """Count an item that is already decided (written questions) against the caps."""
        self.per_company[cand.company_key] += 1
        self.uids.add(cand.uid)
        self.per_metric[cand.metric] += 1
        if cand.question:  # an E2 question is written later, by the drafter
            self.questions.add(normalize_question(cand.question))
            self.by_subtype.setdefault(cand.subtype, []).append(cand.question)

    def _gate(self, c: Cand, *, relaxed: bool) -> str | None:
        if self.per_company[c.company_key] >= self.company_cap:
            return "company_cap"
        if not relaxed and self.per_metric[c.metric] >= self.metric_cap:
            return "metric_cap"
        if not c.question:
            return None
        norm = normalize_question(c.question)
        if norm in self.forbidden:
            return "equals_fewshot_or_legacy"
        if norm in self.questions:
            return "duplicate_question"
        if any(jaccard(c.question, q) > JACCARD_MAX for q in self.by_subtype.get(c.subtype, [])):
            return "near_duplicate"
        return None

    def pick(
        self,
        cands: Sequence[Cand],
        n: int,
        *,
        counter_key: str = "",
        extra_check: Callable[[Cand], str | None] | None = None,
    ) -> list[Picked]:
        """Up to ``n`` items: a first pass under the metric cap, then a relaxed pass (reported)."""
        if n <= 0 or not cands:
            return []
        ordered = stratified_pick(cands, len(cands), self.seed, set())  # type: ignore[arg-type]
        out: list[Picked] = []
        rejected: set[int] = set()
        for relaxed in (False, True):
            for c in ordered:
                if len(out) >= n:
                    return out
                if id(c) in rejected or any(p.cand is c for p in out):
                    continue
                key = f"{c.subtype}|{c.metric}|{c.cik}|{c.fiscal_year}|{c.fiscal_period}"
                if key in self.taken:
                    continue
                why = self._gate(c, relaxed=relaxed)
                if why:
                    if relaxed or why != "metric_cap":
                        self.drops[why] += 1
                        if why != "company_cap":
                            rejected.add(id(c))
                    continue
                if extra_check is not None:
                    bad = extra_check(c)
                    if bad:
                        self.drops[bad] += 1
                        rejected.add(id(c))
                        continue
                status = self.checker.check(f"{c.uid}", c.facts)
                if status == "mismatch":
                    self.drops["second_source_mismatch"] += 1
                    rejected.add(id(c))
                    continue
                if relaxed:
                    self.drops[f"metric_cap_relaxed:{counter_key or c.subtype}"] += 1
                self.taken.add(key)
                self.reserve(c)
                out.append(Picked(c, status))
        return out


# --- forbidden questions (planner few-shots and legacy sets) -------------------------------------


def load_forbidden(root: Path = Path(".")) -> set[str]:
    """Normalised questions of the planner few-shots and every legacy gold set (read-only)."""
    out: set[str] = set()
    fewshots = root / "app/engine/plan/planner_fewshots.yaml"
    if fewshots.exists():
        for ex in yaml.safe_load(fewshots.read_text()) or []:
            if isinstance(ex, dict) and "question" in ex:
                out.add(normalize_question(str(ex["question"])))
    sets = root / "eval/sets"
    if sets.exists():
        for f in sorted(sets.glob("*.jsonl")):
            for line in f.read_text().splitlines():
                if line.strip():
                    q = json.loads(line).get("question")
                    if isinstance(q, str) and q:
                        out.add(normalize_question(q))
    return out


def dedupe_keep_order(items: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(items))


Builder = Callable[..., dict[str, list[Cand]]]
