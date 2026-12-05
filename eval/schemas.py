"""Pydantic models for eval set rows and the results file (05_data_contracts.md section 6).

Set rows are read from ``eval/sets/*.jsonl`` (gold, Shekar-curated) or ``eval/sets/drafts/``.
The results file is the only source for ``docs/results.md``. Its listed keys follow section 6
exactly; a set may carry extra metrics as ``<metric>`` plus ``<metric>_ci95`` keys (for example
``recall_at_10`` / ``recall_at_10_ci95``), which keeps section 6's shape while letting the
narrative and retrieval metrics ride along.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, model_validator

# Money is Decimal in code and a JSON number in the results file (section 6 shows numbers).
# Costs are sums of per-token prices with at most ~10 significant digits, which float holds.
MoneyJSON = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]

SetName = Literal["numeric", "financebench", "narrative", "unanswerable"]
SET_FILES: dict[str, str] = {
    "numeric": "numeric_auto.jsonl",
    "financebench": "financebench.jsonl",
    "narrative": "narrative.jsonl",
    "unanswerable": "unanswerable.jsonl",
}

# --- set rows -------------------------------------------------------------------------------


class NumericRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    qtype: Literal["single_value", "growth", "ratio", "compare"]
    cik: int
    metric: str
    fiscal_year: int
    fiscal_period: str
    gold_value: Decimal
    unit: str
    tolerance_rel: Decimal = Decimal("0.01")
    gold_fact_ids: list[int]
    template_id: str
    paraphrased: bool
    second_source_check: Literal["match", "mismatch", "unchecked"]
    # ADR-044 (section 6 notes): metric-aware tolerance, version policy, provenance.
    # Correct when |v - gold| <= max(tolerance_abs, tolerance_rel * |gold|).
    tolerance_abs: Decimal = Decimal(0)
    tolerance_basis: str | None = None
    value_basis: Literal["as_filed", "latest_restated"] = "as_filed"
    latest_value: Decimal | None = None
    is_restated: bool = False
    value_kind: Literal["reported", "derived"] = "reported"
    source_tags: list[str] = []
    resolution: str | None = None
    compare_cik: int | None = None
    period_end: date | None = None


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int  # 1-based PDF page (FinanceBench's 0-based evidence_page_num + 1, section 1.6)
    text: str


class FinanceBenchRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    gold_answer: str
    company: str
    doc_name: str
    evidence: list[Evidence]
    question_type: str
    reasoning: str


class NarrativeRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    cik: int
    fiscal_year: int
    gold_chunk_ids: list[str]
    gold_points: list[str]
    drafted_by: str
    verified_by: str
    verified_at: date


class UnanswerableRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    reason: str
    expected: Literal["refuse"] = "refuse"


SetRow = NumericRow | FinanceBenchRow | NarrativeRow | UnanswerableRow
ROW_MODELS: dict[str, type[BaseModel]] = {
    "numeric": NumericRow,
    "financebench": FinanceBenchRow,
    "narrative": NarrativeRow,
    "unanswerable": UnanswerableRow,
}


def load_set(name: str, sets_dir: Path = Path("eval/sets")) -> list[BaseModel]:
    """Read and validate one set file; a malformed row fails loudly with its line number."""
    model = ROW_MODELS[name]
    path = sets_dir / SET_FILES[name]
    rows: list[BaseModel] = []
    for lineno, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rows.append(model.model_validate_json(line))
        except ValueError as err:
            raise ValueError(f"{path}:{lineno}: {err}") from err
    return rows


# --- analyst_v2 rows (05_data_contracts.md section 6, ADR-055) -----------------------------------

ANALYST_DIR = "analyst_v2"
ANALYST_FAMILIES = ("A", "B", "C", "D", "E", "F", "G")
ANALYST_SET_FILES: dict[str, str] = {
    f"analyst_{f.lower()}": f"family_{f.lower()}.jsonl" for f in ANALYST_FAMILIES
}
AnalystUnit = Literal["USD", "shares", "USD/shares", "ratio", "multiple", "days"]
AnalystSubtype = Literal[
    "A1", "A2", "A3", "A4", "B1", "B2", "B3", "C1", "C2", "C3", "C4", "C5",
    "D1", "D2", "D3", "E1", "E2", "F1", "F2", "F3", "F4", "F5",
]  # fmt: skip
ANALYST_SUBTYPES: tuple[str, ...] = AnalystSubtype.__args__  # type: ignore[attr-defined]
Author = Literal["generator", "analyst", "shekar"]
SecondSourceStatus = Literal["match", "unchecked", "n/a"]


class AnalystNumber(BaseModel):
    """One gold number. Correct when |v - value| <= max(tolerance_abs, tolerance_rel * |value|)
    after the claim is normalised to ``unit``."""

    model_config = ConfigDict(extra="forbid")

    label: str
    value: Decimal
    unit: AnalystUnit
    tolerance_rel: Decimal
    tolerance_abs: Decimal
    tolerance_basis: str


class Entity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cik: int
    name: str
    aliases: list[str] = []


class RankEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity: Entity
    value: Decimal
    unit: AnalystUnit


class TrendPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fiscal_year: int
    value: Decimal


class Variant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    formula: str
    keywords: list[str]
    is_default: bool
    number: AnalystNumber


class NumbersGold(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["numbers"] = "numbers"
    values: list[AnalystNumber] = Field(min_length=1)
    assumption: str | None = None


class TrendGold(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["trend"] = "trend"
    metric: str
    unit: AnalystUnit
    series: list[TrendPoint] = Field(min_length=3, max_length=5)
    direction: Literal["increasing", "decreasing", "mixed"]
    peak_year: int
    n_increases: int


class VariantGold(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["variants"] = "variants"
    ratio: str
    formula_stated: bool
    variants: list[Variant] = Field(min_length=1, max_length=2)

    @model_validator(mode="after")
    def _one_default(self) -> VariantGold:
        if sum(v.is_default for v in self.variants) != 1:
            raise ValueError("exactly one variant must be the default")
        return self


class RankGold(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["rank"] = "rank"
    metric: str
    order: Literal["descending", "ascending"]
    ranking: list[RankEntry] = Field(min_length=3, max_length=5)


class ChoiceGold(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["choice"] = "choice"
    criterion_metric: str
    extreme: Literal["highest", "lowest"]
    chosen: Entity
    candidates: list[RankEntry] = Field(min_length=2)
    answer_metric: str
    answer: AnalystNumber


class MissingGold(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["missing"] = "missing"
    reason: Literal["not_reported", "outside_corpus", "future_period"]
    item: str
    subject: str = ""  # the company (or name) the question asks about
    detail: str


class PremiseGold(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["premise"] = "premise"
    metric: str
    premise_direction: Literal["fell", "rose"]
    true_direction: Literal["fell", "rose"]
    change_pct: AnalystNumber
    correction: str


class NarrativeGold(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["narrative"] = "narrative"
    gold_points: list[str] = Field(min_length=1)
    gold_chunk_ids: list[str] = []
    change: AnalystNumber | None = None


AnalystGold = Annotated[
    NumbersGold | TrendGold | VariantGold | RankGold | ChoiceGold | MissingGold | PremiseGold
    | NarrativeGold,
    Field(discriminator="kind"),
]  # fmt: skip
GOLD_KIND_OF: dict[str, str] = {
    **dict.fromkeys(("A1", "A2", "A3", "A4", "B1", "B3", "F5"), "numbers"),
    "B2": "trend",
    **dict.fromkeys(("C1", "C2", "C3", "C4", "C5"), "variants"),
    "D1": "choice",
    "D2": "rank",
    "D3": "choice",
    "E1": "narrative",
    "E2": "narrative",
    **dict.fromkeys(("F1", "F2", "F3"), "missing"),
    "F4": "premise",
}


class AnalystRow(BaseModel):
    """One single-turn question of families A to F."""

    model_config = ConfigDict(extra="forbid")

    id: str
    family: Literal["A", "B", "C", "D", "E", "F"]
    subtype: AnalystSubtype
    question: str
    author: Author = "generator"
    template_id: str
    paraphrased: bool = False
    ciks: list[int] = []  # empty only for F2 (a company outside the corpus has no cik)
    fiscal_years: list[int] = []
    primary_fiscal_year: int | None = None
    fiscal_period: str = "FY"
    sic_division: str
    metrics: list[str] = []
    gold: AnalystGold
    gold_fact_ids: list[int] = []
    source_tags: list[str] = []
    value_basis: Literal["as_filed", "latest_restated"] = "as_filed"
    second_source_check: SecondSourceStatus = "n/a"
    period_end: date | None = None
    drafted_by: str | None = None  # family E only
    verified_by: str | None = None
    verified_at: date | None = None

    @model_validator(mode="after")
    def _subtype_matches(self) -> AnalystRow:
        if self.subtype[0] != self.family:
            raise ValueError(f"subtype {self.subtype} does not belong to family {self.family}")
        if self.gold.kind != GOLD_KIND_OF[self.subtype]:
            raise ValueError(f"{self.subtype} needs gold kind {GOLD_KIND_OF[self.subtype]!r}")
        return self


class AnalystTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str
    subtype: Literal["B3", "D2", "D3", "A1"]
    template_id: str
    metrics: list[str] = []
    gold: AnalystGold
    gold_fact_ids: list[int] = []
    source_tags: list[str] = []
    second_source_check: SecondSourceStatus = "n/a"

    @model_validator(mode="after")
    def _kind(self) -> AnalystTurn:
        if self.gold.kind != GOLD_KIND_OF[self.subtype]:
            raise ValueError(f"turn {self.subtype} needs gold kind {GOLD_KIND_OF[self.subtype]!r}")
        return self


class AnalystConversation(BaseModel):
    """Family G: 2 or 3 turns, each with its own gold. Later turns are elliptical."""

    model_config = ConfigDict(extra="forbid")

    id: str
    family: Literal["G"] = "G"
    subtype: Literal["G"] = "G"
    author: Author = "generator"
    source_subtype: Literal["B3", "D2", "D3"]
    ciks: list[int] = Field(min_length=1)
    primary_fiscal_year: int | None = None
    sic_division: str
    turns: list[AnalystTurn] = Field(min_length=2, max_length=3)


class AnalystTurnRow(BaseModel):
    """One turn of a family G conversation as the harness runs it (ADR-057): a question with its
    own gold, and the id of the turn it follows. The harness asks turn k with the question and
    plan of turn k-1 as ``previous``."""

    model_config = ConfigDict(extra="forbid")

    id: str  # "<conversation id>#t<k>"
    conversation_id: str
    turn: int  # 1-based
    n_turns: int
    family: Literal["G"] = "G"
    subtype: Literal["B3", "D2", "D3", "A1"]
    question: str
    gold: AnalystGold
    previous_id: str | None = None
    source_subtype: Literal["B3", "D2", "D3"]


def conversation_turns(conversation: AnalystConversation) -> list[AnalystTurnRow]:
    """The conversation's turns in order, each pointing at the one before it."""
    rows: list[AnalystTurnRow] = []
    for k, t in enumerate(conversation.turns, start=1):
        rows.append(
            AnalystTurnRow(
                id=f"{conversation.id}#t{k}",
                conversation_id=conversation.id,
                turn=k,
                n_turns=len(conversation.turns),
                subtype=t.subtype,
                question=t.question,
                gold=t.gold,
                previous_id=rows[-1].id if rows else None,
                source_subtype=conversation.source_subtype,
            )
        )
    return rows


AnalystItem = AnalystRow | AnalystConversation


def _analyst_item(family: str) -> type[BaseModel]:
    return AnalystConversation if family == "G" else AnalystRow


def load_analyst_family(
    set_name: str, directory: Path = Path("eval/sets") / ANALYST_DIR
) -> list[AnalystRow | AnalystConversation]:
    """Read and validate one analyst_v2 family file. Review-only fields (``_...``) are dropped;
    a malformed row fails loudly with its line number."""
    path = directory / ANALYST_SET_FILES[set_name]
    model = _analyst_item(set_name.rsplit("_", 1)[1].upper())
    rows: list[AnalystRow | AnalystConversation] = []
    for lineno, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
            raw = {k: v for k, v in raw.items() if not k.startswith("_")}
            rows.append(model.model_validate(raw))  # type: ignore[arg-type]
        except ValueError as err:
            raise ValueError(f"{path}:{lineno}: {err}") from err
    return rows


def load_analyst_set(
    directory: Path = Path("eval/sets") / ANALYST_DIR,
) -> dict[str, list[AnalystRow | AnalystConversation]]:
    """Every analyst_v2 family file present in ``directory``, by set name (``analyst_a`` ...)."""
    return {
        name: load_analyst_family(name, directory)
        for name, file in ANALYST_SET_FILES.items()
        if (directory / file).exists()
    }


# --- results file ---------------------------------------------------------------------------


class SetResult(BaseModel):
    """Per-set metrics. Section 6 names n, accuracy, ci95, judge_kappa, refusal_rate; extra
    metrics are allowed as <metric> and <metric>_ci95."""

    model_config = ConfigDict(extra="allow")

    n: int


class ClaimsResult(BaseModel):
    n: int
    unsupported_rate_pre: float | None = None
    unsupported_rate_post: float | None = None


class LatencySummary(BaseModel):
    """None when latency wasn't measured (replay, batch, stub): printed as NOT MEASURED."""

    p50: float | None
    p95: float | None


class CostSummary(BaseModel):
    total_usd: MoneyJSON
    per_question_usd: MoneyJSON


class PerQuestion(BaseModel):
    """One row per question. Section 6 keys plus set, split, refused, error and usage counts."""

    model_config = ConfigDict(extra="allow")

    id: str
    set: str
    correct: bool | None
    route: str
    cost_usd: MoneyJSON
    latency_ms: int
    trace_id: str | None = None


class RunConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    system: str
    system_version: str = "0"
    composer: str
    mode: str
    split: str
    sets: list[str]
    embedder: str | None = None
    ef_search: int | None = None
    top_k: int | None = None
    judge: str | None = None
    judge_rubrics: dict[str, str] = {}
    batches: list[dict[str, Any]] = []
    failed_usage_usd: str = "0"  # billed batch results that came back unusable
    latency_note: str | None = None
    sample: int | None = None  # --sample N: a seeded sample of N questions per set (None: all)
    sample_seed: int | None = None
    request_timeout_s: float | None = None  # raised from the 120 s default for long prompts
    verifier: str | None = None  # engine runs from M6: "on" | "off"
    router: str | None = None  # engine runs from M7: "planner" | "onnx+llm@<tau>" (ADR-074)


class ResultsFile(BaseModel):
    run_id: str
    git_sha: str
    corpus_version: int | None
    config: RunConfig
    sets: dict[str, SetResult | ClaimsResult | float | None]
    latency_ms: LatencySummary
    cost: CostSummary
    per_question: list[PerQuestion]
