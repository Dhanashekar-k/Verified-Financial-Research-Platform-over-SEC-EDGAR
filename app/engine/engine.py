"""The engine: question -> plan -> (numbers || passages) -> composed Answer (M05 section 3.8).

    plan (Haiku) -> attach CIKs by code
      out_of_scope / needs_clarification -> a templated refusal, no composer call
      periods: explicit ones as named; relative wording resolved by periods.py on filed periods
      numeric / hybrid  : compile_plan over `facts`   \\ run in parallel (asyncio.gather)
      narrative / hybrid: retrieve over `chunks`      /
      numeric / hybrid with no catalog metric: nothing to compile, so search the text (ADR-048)
      numeric / hybrid the compiler gave no number for: search the text and say so (ADR-052)
      a "calc" claim is evaluated by code from its named inputs (compose/calc.py)
    -> compose (Sonnet or Haiku) -> grounding check
    -> verify (deterministic, no LLM; only with ``cfg.verifier == "on"``, ADR-049)

The LLM never writes SQL here and never does arithmetic: numbers come from the compiler with
provenance, from a calc claim code evaluates, or from quoted text. Every collaborator is
injectable, so the orchestration is tested without a database or a model. Batch mode works because
``answer`` is re-entrant: a stage that needs a model call not yet in the cassettes raises
``BatchPending`` and the harness re-runs the question after the round (plan, then compose: two
rounds).
"""

from __future__ import annotations

import asyncio
import csv
import os
import re
import time
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from itertools import zip_longest
from pathlib import Path
from typing import Any

from app.engine.answer import Answer, Refusal
from app.engine.baseline import DEFAULT_MODEL_DIR, MODEL_DIR_ENV
from app.engine.compose.calc import provided_fact_values, resolve_calcs
from app.engine.compose.complete import (
    ASKS_END,
    ASKS_INPUTS,
    ASKS_RESTATED,
    calendar_caveat,
    different_calendars,
    input_metrics,
    never_empty,
    read_fact_ends,
    result_ends,
    state_ends,
    state_results,
)
from app.engine.compose.composer import citable_fact_ids, compose, growth_base
from app.engine.compose.difference import word_differences
from app.engine.compose.fill import copy_figures, fill_placeholders, result_aliases
from app.engine.compose.grounding import (
    Violation,
    allowed_numbers,
    check_grounding,
    check_markdown,
    numbers_in,
)
from app.engine.compose.movement import word_movements
from app.engine.compose.reader import END_DOUBT, PERIOD_DOUBT, drop_doubts, reader_text
from app.engine.entities.resolve_company import CompanyIndex, load_aliases
from app.engine.plan.catalog import load_catalog
from app.engine.plan.compiler import compile_plan
from app.engine.plan.fiscal_labels import label_shift, label_years, own_label
from app.engine.plan.periods import ASK_NO_QUARTER, LatestFiled, resolve_period
from app.engine.plan.planner import attach_ciks, build_system_prompt, plan_question
from app.engine.plan.schema import (
    CompanyRef,
    CompileOutcome,
    NotFound,
    NumericResult,
    PeriodRef,
    QueryPlan,
    UnsupportedPlan,
)
from app.engine.previous import PreviousTurn, in_own_labels, one_shift
from app.engine.retrieval.query import RetrievalConfig, RetrievalResult, retrieve
from app.engine.retrieval.rerank import CrossEncoderReranker, Reranker
from app.engine.router.cascade import Cascade, Route, parse_router_spec
from app.engine.router.rules import rule_plan
from app.engine.telemetry import record_usage, stage
from app.engine.verify.evidence import load_evidence
from app.engine.verify.models import (
    VerificationReport,
    VerifyContext,
    allowed_ciks,
    company_names,
)
from app.engine.verify.pipeline import DEFAULT_VERIFIER, Verifier, verify_answer

VERSION = "0.7.0"
MIN_COMPANIES_FOR_A_FISCAL_YEAR = 100
# the one company list, for the eval and the API; the image keeps its copy outside the mounted
# data/ directory and names it here (ADR-108)
TRACKED_CIKS_PATH = Path(
    os.environ.get("EDGARQA_TRACKED_CIKS_PATH", "data/targets/tracked_ciks.csv")
)
# On the list by ADR-108's gold rule but not index members, so a rank over "universe" (05 4.5: the
# tracked S&P 500 CIKs) leaves them out: Activision Blizzard and Foot Locker.
NOT_SP500_CIKS = frozenset({718877, 850209})
# The writer for a question the learned router sent down the numeric route (M07 section 1): the
# answer is a number the compiler already computed, so the cheaper model writes it.
NUMERIC_ROUTE_COMPOSER = "claude-haiku-5-5"

OUT_OF_SCOPE_REASON = (
    "This question is outside what SEC filings can answer (a forecast, a price or a topic that is "
    "not about a listed company's reported results)."
)

# The anchors for relative periods: the newest period in an annual and in a quarterly filing.
# `period_end <= filed` keeps out forward-looking amounts.
_LATEST_ANNUAL = (
    "SELECT fiscal_year, fiscal_period, period_end FROM facts "
    "WHERE cik = %s AND fiscal_period = 'FY' AND qtrs = 4 AND form LIKE '10-K%%' "
    "AND period_end <= filed ORDER BY period_end DESC, fiscal_year DESC LIMIT 1"
)
_LATEST_QUARTERLY = (
    "SELECT fiscal_year, fiscal_period, period_end FROM facts "
    "WHERE cik = %s AND fiscal_period IN ('Q1', 'Q2', 'Q3') AND qtrs = 1 AND form LIKE '10-Q%%' "
    "AND period_end <= filed ORDER BY period_end DESC, fiscal_year DESC LIMIT 1"
)
_PERIOD_ORDER = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4, "FY": 5}
# A year as users type one: 2023, FY23, fy 23, '23. Not part of an amount ($2000, 2,000, 2000.5).
_FULL_YEAR = re.compile(r"(?<![0-9$,.])(?:19|20)[0-9]{2}(?![0-9]|[,.][0-9])")
_SHORT_YEAR = re.compile(
    r"(?:\bfy ?['\u2019]?|(?<![a-z])['\u2019])([0-9]{2})(?![0-9])", re.IGNORECASE
)

CompileFn = Callable[..., CompileOutcome]
RetrieveFn = Callable[..., RetrievalResult]


@dataclass
class Diagnostics:
    """What happened to one question; the harness and the M6 verifier read it."""

    plan: QueryPlan | None = None
    assumed_period: str | None = None
    results: list[NumericResult] = field(default_factory=list)
    not_found: list[NotFound] = field(default_factory=list)
    unsupported: str | None = None
    text_only_fallback: bool = False  # no catalog metric, or the SQL path is off: filing text
    compiler_fallback: bool = False  # the compiler gave no number: answered from filing text
    calc_problems: list[str] = field(default_factory=list)  # calc claims that were removed
    fill_problems: list[str] = field(default_factory=list)  # {cN} that could not be filled
    caveats: list[str] = field(default_factory=list)  # what code added to the answer's caveats
    retrieval: RetrievalResult | None = None
    violations: list[Violation] = field(default_factory=list)
    verification: VerificationReport | None = None  # set only when the verifier ran
    composed: bool = False
    route: Route | None = None  # set only when a learned router ran (ADR-074)
    rule_planned: bool = False  # a narrative route planned by rules, with no planner call
    timings_ms: dict[str, float] = field(default_factory=dict)


def default_model_dir() -> Path:
    """Where the query embedder lives: the same place, and override, as the baseline's."""
    return Path(os.environ.get(MODEL_DIR_ENV, DEFAULT_MODEL_DIR))


def load_tracked_ciks(path: Path = TRACKED_CIKS_PATH) -> list[int]:
    with path.open(newline="") as fh:
        return sorted({int(r["cik"]) for r in csv.DictReader(fh)})


# The compiler refused these on principle (a base that is zero, negative or near zero makes the
# figure meaningless), so the text path does not get to answer them either (ADR-052).
PRINCIPLED_ABSTENTIONS = frozenset(
    {
        "growth_base_nonpositive",
        "nonpositive_denominator",
        "near_zero_denominator",
        "division_by_zero",
    }
)
TEXT_FALLBACK_CAVEAT = "Read from the filing text, not from the structured financial data."
# "the quarter ending November 2023", "the year ended January 31, 2024": a date that describes a
# named period, not another period
_MONTHS = (
    "january february march april may june july august september october november december".split()
)
_END_DATE = re.compile(
    r"\b(?:ending|ended|ends)\s+(?:in\s+|on\s+)?"
    r"(?P<month>jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*"
    r"(?:(?P<day>[0-9]{1,2})(?:st|nd|rd|th)?(?![0-9]))?\s*,?\s*(?P<year>(?:19|20)[0-9]{2})",
    re.IGNORECASE,
)
_PERIOD_END = (
    "SELECT max(period_end) FROM facts WHERE cik = %s AND fiscal_year = %s AND fiscal_period = %s "
    "AND qtrs = %s AND form LIKE '10-%%' AND period_end <= filed"
)
END_SLACK_DAYS = 7  # a 52 or 53 week year ends days from the month a user names


def read_period_end(conn: Any, cik: int, fiscal_year: int, fiscal_period: str) -> date | None:
    qtrs = 4 if fiscal_period == "FY" else 1
    row = conn.execute(_PERIOD_END, [cik, fiscal_year, fiscal_period, qtrs]).fetchone()
    return row[0] if row else None


def ends_near(end: date, month: int, day: int | None, year: int) -> bool:
    """Whether a period that ended on ``end`` is the one "ending <month> [day] <year>" means."""
    slack = timedelta(days=END_SLACK_DAYS)
    if day is not None:
        try:
            return abs(end - date(year, month, day)) <= slack
        except ValueError:  # "ending February 30"
            return False
    first = date(year, month, 1)
    last = date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
    return first - slack <= end <= last + slack


def localized(plan: QueryPlan, shift: int) -> QueryPlan:
    """The plan with the user's year labels turned into the project's keys (ADR-087)."""
    if not shift or not plan.periods:
        return plan
    periods = [p.model_copy(update={"fiscal_year": p.fiscal_year - shift}) for p in plan.periods]
    return plan.model_copy(update={"periods": periods})


def in_keys(plan: QueryPlan) -> QueryPlan:
    """The plan as it is kept for the next turn: year keys when the companies share a convention."""
    return localized(plan, one_shift(plan) or 0)


def by_calendar(plan: QueryPlan, label_shifts: Mapping[int, int]) -> list[QueryPlan]:
    """A plan whose years are labels, as one plan of year keys per naming convention."""
    groups: dict[int, list[CompanyRef]] = {}
    for company in plan.companies:
        if company.cik is not None:
            groups.setdefault(label_shifts.get(company.cik, 0), []).append(company)
    return [
        localized(plan.model_copy(update={"companies": companies}), shift)
        for shift, companies in sorted(groups.items())
    ]


def merged(found: Sequence[RetrievalResult]) -> RetrievalResult:
    """Several searches as one list, taking the best of each in turn."""
    chunks: dict[str, Any] = {}
    for rank in zip_longest(*(f.chunks for f in found)):
        for chunk in rank:
            if chunk is not None and chunk.chunk_id not in chunks:
                chunks[chunk.chunk_id] = replace(chunk, rank=len(chunks) + 1)
    timings: dict[str, float] = {}
    for f in found:
        for name, ms in f.timings_ms.items():
            timings[name] = timings.get(name, 0.0) + ms
    return replace(
        found[0],
        chunks=list(chunks.values()),
        wide=any(f.wide for f in found),
        n_candidates=sum(f.n_candidates for f in found),
        timings_ms=timings,
    )


def follow_up_note(plan: QueryPlan, shift: int) -> str:
    """Tell the writer what an elliptical follow-up asks for: it is shown neither turn."""
    periods = ", ".join(period_label(p, shift) for p in plan.periods)
    return (
        "This question follows an earlier one. Code has already applied its wording to the "
        f"earlier turn: the period it asks for is {periods} itself. Words in the question that "
        "point back or forward from the earlier turn are already used up, so do not count from "
        f"{periods} again, do not say another period is missing and do not question whether "
        f"{periods} is the one meant."
    )


def screen_caveats(caveats: Sequence[str], allowed: Collection[str]) -> list[str]:
    """Caveats that state no number code did not produce: one with a figure outside ``allowed``
    (the periods, the results, the claims) is dropped. A caveat is prose about limits, not a way
    to say a number the checks never saw."""
    return [c for c in caveats if numbers_in(c) <= set(allowed)]


def add_caveats(answer: Answer, caveats: Sequence[str]) -> Answer:
    """The caveats code adds (an assumed period, an assumption, the text fallback) beside the
    writer's own, without repeats. An answer with no claim keeps none: it is a refusal."""
    if not answer.claims or not caveats:
        return answer
    seen = {c.strip().lower() for c in answer.caveats}
    fresh = [c for c in dict.fromkeys(caveats) if c.strip().lower() not in seen]
    return answer.model_copy(update={"caveats": [*answer.caveats, *fresh]}) if fresh else answer


def refusal_answer(reason: str, found: Sequence[str] = (), missing: Sequence[str] = ()) -> Answer:
    return Answer(
        answer_markdown=reason,
        claims=[],
        refusal=Refusal(reason=reason, found=list(found), missing=list(missing)),
    )


def period_label(period: PeriodRef, shift: int = 0) -> str:
    """``shift`` is the company's own label minus the key (ADR-087): the label it would write."""
    year = period.fiscal_year + shift
    if period.fiscal_period == "FY":
        return f"FY{year}"
    return f"{period.fiscal_period} FY{year}"


@dataclass(frozen=True)
class PeriodDecision:
    """The periods to use, what the answer must say about them, or the question to ask."""

    plan: QueryPlan
    note: str | None = None
    clarification: str | None = None
    caveat: str | None = None  # the period note as a plain sentence for the answer's caveats
    # set when the companies name years differently: the plan's years are then labels (ADR-109)
    label_shifts: Mapping[int, int] | None = None


def _label_years(plan: QueryPlan) -> set[int]:
    """The plan's years as the question may write them: keys and the companies' own labels."""
    return label_years(
        [c.cik for c in plan.companies if c.cik is not None], {p.fiscal_year for p in plan.periods}
    )


_NAMES_A_YEAR = re.compile(r"\b(?:19|20)[0-9]{2}\b")


def years_named(text: str) -> set[int]:
    """The calendar-style years written in ``text``; two digits read as the planner reads them."""
    full = {int(y) for y in _FULL_YEAR.findall(text)}
    short = {int(y) for y in _SHORT_YEAR.findall(text)}
    return full | {1900 + y if y >= 93 else 2000 + y for y in short}


def uncovered_years(question: str, plan: QueryPlan) -> list[int]:
    """Years the question names that nothing in the plan accounts for: its periods, the implied
    base of a one-period growth rate, or a year inside ``period_text``. The planner's periods are
    the question's own year labels at this point (they become keys afterwards, ADR-087)."""
    covered = {p.fiscal_year for p in plan.periods}
    if plan.operation == "growth" and len(covered) == 1:
        covered |= {y - 1 for y in covered}
    covered |= years_named(plan.period_text or "")
    return sorted(years_named(question) - covered)


def said_names(plan: QueryPlan, names: Mapping[int, str]) -> dict[int, str]:
    """Company names for a sentence code writes: as the question wrote them, or the filer name
    when the question wrote one all in lower case."""
    said = dict(names)
    for company in plan.companies:
        if company.cik is not None and not company.mention.islower():
            said[company.cik] = company.mention
    return said


def describe_missing(not_found: Sequence[NotFound], names: Mapping[int, str]) -> list[str]:
    out = []
    for n in not_found:
        who = names.get(n.cik, f"CIK {n.cik}")
        year = own_label(n.cik, n.fiscal_year)
        when = f"FY{year}" if n.fiscal_period == "FY" else f"{n.fiscal_period} FY{year}"
        out.append(f"{n.metric} for {who}, {when} ({n.reason})")
    return out


class EngineSystem:
    """The `System` for the engine, as the harness and the API run it (`factory.py`)."""

    name = "engine"
    version = VERSION
    reads_corpus = True

    def __init__(
        self,
        *,
        index: CompanyIndex | None = None,
        embedder: Any = None,
        reranker: Reranker | None = None,
        retrieval_cfg: RetrievalConfig | None = None,
        compile_fn: CompileFn = compile_plan,
        retrieve_fn: RetrieveFn = retrieve,
        connect: Callable[[str], Any] | None = None,
        period_end_fn: Callable[[Any, int, int, str], date | None] = read_period_end,
        fact_ends_fn: Callable[[Any, Collection[int]], dict[int, date]] = read_fact_ends,
        tracked_ciks: Collection[int] | None = None,
        model_dir: Path | None = None,
        verifier: Verifier = DEFAULT_VERIFIER,
        use_sql: bool = True,
        use_calc: bool = True,
        router: Cascade | None = None,
    ) -> None:
        # The ablation arms of ADR-053: ``use_sql`` False sends numeric plans to the text path
        # (the calculator still works); ``use_calc`` False removes calc claims.
        self.use_sql = use_sql
        self.use_calc = use_calc
        self._router = router  # a cascade given here wins over ``cfg.extra['router']``
        self._router_built: tuple[str, Cascade] | None = None
        self._index = index
        self._embedder = embedder
        self._reranker = reranker
        self.retrieval_cfg = retrieval_cfg or RetrievalConfig()
        self._compile = compile_fn
        self._retrieve = retrieve_fn
        self._connect = connect or _default_connect
        self._period_end = period_end_fn
        self._fact_ends = fact_ends_fn
        self._tracked = tracked_ciks
        self._model_dir = model_dir
        self._verifier = verifier
        self._conns: dict[str, Any] = {}
        self._system: str | None = None
        self.diagnostics: dict[str, Diagnostics] = {}

    # --- collaborators -------------------------------------------------------------------

    def _conn(self, slot: str, dsn: str | None) -> Any:
        """One connection per slot ("numeric", "retrieval", "meta"): a psycopg connection is not
        shared across threads, and the two branches run in parallel."""
        if not dsn:
            raise RuntimeError("the engine needs the serving DSN (EDGARQA_SERVING_DSN / --dsn)")
        conn = self._conns.get(slot)
        if conn is None or getattr(conn, "closed", False):
            conn = self._connect(dsn)
            self._conns[slot] = conn
        return conn

    def close(self) -> None:
        for conn in self._conns.values():
            try:
                conn.close()
            except Exception:  # noqa: BLE001 - closing a dead tunnel must not mask a result
                pass
        self._conns.clear()

    def _company_index(self, dsn: str | None) -> CompanyIndex:
        if self._index is None:
            tracked = self._tracked if self._tracked is not None else load_tracked_ciks()
            self._index = CompanyIndex.from_connection(self._conn("meta", dsn), sorted(tracked))
        return self._index

    def _get_embedder(self) -> Any:
        if self._embedder is None:
            from pipelines.common.embedding import ARTIFACT_ONNX_SHA256, get_embedder

            model_dir = self._model_dir or default_model_dir()
            self._embedder = get_embedder(
                model_dir, threads=2, expected_onnx_sha256=ARTIFACT_ONNX_SHA256
            )
        return self._embedder

    def _get_reranker(self) -> Reranker:
        if self._reranker is None:
            self._reranker = CrossEncoderReranker()
        return self._reranker

    @property
    def embedder_name(self) -> str:
        from pipelines.common.embedding_artifact import ARTIFACT_HF_REPO, ARTIFACT_ONNX_FILE

        return f"{ARTIFACT_HF_REPO}/{ARTIFACT_ONNX_FILE} (quantized) + BGE query instruction"

    # --- the system ----------------------------------------------------------------------

    def answer(self, question: str, cfg: Any, previous: PreviousTurn | None = None) -> Answer:
        """Answer one question. ``previous`` (ADR-057) is the turn before, for a follow-up: the
        planner is shown it and fills what the question leaves out. The engine keeps no
        conversation state; the caller keeps ``plan_for(question)`` and passes it back."""
        return asyncio.run(self.aanswer(question, cfg, previous))

    def _cascade_for(self, cfg: Any) -> Cascade | None:
        """The router this call uses: the one given to the constructor, else the one named by
        ``cfg.extra['router']`` (``onnx+llm@<tau>``), loaded once from ``router_dir``."""
        if self._router is not None:
            return self._router
        extra = getattr(cfg, "extra", None) or {}
        spec = str(extra.get("router") or "planner")
        tau = parse_router_spec(spec)
        if tau is None:
            return None
        if self._router_built is None or self._router_built[0] != spec:
            from app.engine.router.classifier import DEFAULT_ARTIFACTS, OnnxClassifier

            directory = Path(extra.get("router_dir") or DEFAULT_ARTIFACTS)
            self._router_built = (spec, Cascade(OnnxClassifier.load(directory), tau))
        return self._router_built[1]

    def _route(
        self, question: str, cfg: Any, previous: PreviousTurn | None, diag: Diagnostics
    ) -> Route | None:
        """The learned router's decision (a span with no model call), or None: no router is
        configured, or the question is a follow-up (an elliptical turn means nothing alone)."""
        cascade = self._cascade_for(cfg)
        if cascade is None or previous is not None:
            return None
        with stage("route") as span:
            t0 = time.perf_counter()
            vector = self._get_embedder().embed_queries([question])[0]
            route = cascade.route(vector, question)
            span.set_attribute("model", "router-onnx")
            span.set_attribute("input_tokens", 0)
            span.set_attribute("output_tokens", 0)
            span.set_attribute("cost_usd", 0.0)
            span.set_attribute("route", route.label or route.top)
            span.set_attribute("route_source", route.source)
            span.set_attribute("route_conf", route.confidence)
            span.set_attribute("tau", cascade.tau)
            diag.timings_ms["route"] = (time.perf_counter() - t0) * 1000
        diag.route = route
        return route

    def plan_for(self, question: str) -> QueryPlan | None:
        """The plan built for ``question`` here: what a follow-up's ``previous`` carries."""
        diag = self.diagnostics.get(question)
        return diag.plan if diag is not None else None

    async def aanswer(
        self, question: str, cfg: Any, previous: PreviousTurn | None = None
    ) -> Answer:
        """``_aanswer`` plus the last guard: no ``{cN}`` or ``{rN}`` placeholder leaves the engine,
        whatever path produced the answer and whether the verifier ran."""
        answer = await self._aanswer(question, cfg, previous)
        diag = self.diagnostics.get(question)
        aliases = result_aliases(answer, diag.results) if diag is not None else None
        answer, problems = fill_placeholders(answer, aliases=aliases)
        if problems and diag is not None:
            diag.fill_problems.extend(problems)
        # a fall is said as a fall once the figures are in; then plain wording for the reader
        return reader_text(word_movements(answer))

    async def _aanswer(
        self, question: str, cfg: Any, previous: PreviousTurn | None = None
    ) -> Answer:
        from app.engine.factory import (
            record_compiled_facts,
            record_retrieval,
            record_route,
            record_verification,
        )

        diag = Diagnostics()
        self.diagnostics[question] = diag
        t_all = time.perf_counter()

        route = self._route(question, cfg, previous, diag)
        plan: QueryPlan | None = None
        if route is not None and route.source == "classifier":
            if route.label == "out_of_scope":  # no model call at all
                record_route("out_of_scope", "classifier", route.confidence)
                diag.timings_ms["total"] = (time.perf_counter() - t_all) * 1000
                return refusal_answer(OUT_OF_SCOPE_REASON)
            if route.label == "narrative":  # companies and years by rules; else the planner plans
                plan = rule_plan(question, self._company_index(cfg.dsn))
                diag.rule_planned = plan is not None
        if plan is None:
            with stage("plan") as span:
                if self._system is None:
                    self._system = build_system_prompt()
                t0 = time.perf_counter()
                plan, usage = plan_question(
                    question,
                    cfg.llm,
                    system=self._system,
                    previous=in_own_labels(previous) if previous is not None else None,
                )
                record_usage(span, usage)
                plan = attach_ciks(plan, self._company_index(cfg.dsn))
                diag.timings_ms["plan"] = (time.perf_counter() - t0) * 1000
        diag.plan = in_keys(plan)  # an early refusal keeps keys too, for the next turn
        # numeric route: the compiler's numbers are the answer; no passages unless it abstains
        numeric_route = (
            route is not None and route.source == "classifier" and route.label == "numeric"
        )
        # the route recorded is the one the engine runs: the plan's intent, except that a
        # confident numeric route over a hybrid plan runs as numeric (no passages)
        taken = "numeric" if numeric_route and plan.intent == "hybrid" else plan.intent
        if route is None:
            record_route(taken)
        else:
            record_route(taken, route.source, route.confidence)

        names = {cik: r.name for cik, r in self._company_index(cfg.dsn).records.items()}
        if plan.intent == "out_of_scope":
            return refusal_answer(OUT_OF_SCOPE_REASON)
        if plan.needs_clarification:
            return refusal_answer(
                plan.needs_clarification, missing=["a company, metric or period to answer for"]
            )

        asks_numbers = plan.intent in ("numeric", "hybrid")
        # No catalog key (or no SQL path in an ablation): nothing to compile, so read the filings.
        # A mapped metric the compiler abstains on falls back to the text below, labelled in the
        # answer's caveats (ADR-052, which amends ADR-048): never silently.
        want_numbers = asks_numbers and bool(plan.metrics) and self.use_sql
        diag.text_only_fallback = asks_numbers and not want_numbers
        want_text = plan.intent in ("narrative", "hybrid") or diag.text_only_fallback
        if numeric_route and want_numbers:
            want_text = False

        decision = self._resolve_periods(question, plan, cfg.dsn, want_numbers=want_numbers)
        if decision.clarification:
            return refusal_answer(decision.clarification, missing=["a fiscal period to answer for"])
        plan, diag.assumed_period = decision.plan, decision.note
        diag.plan = plan
        mixed = len({label_shift(c.cik) for c in plan.companies if c.cik is not None}) > 1
        keyed_mixed = mixed and decision.label_shifts is None
        if keyed_mixed:  # one key is a different label for each: keep no year, not a wrong one
            diag.plan = plan.model_copy(update={"periods": []})
        names_used = self._short_names(plan, cfg.dsn)
        label_ys = _label_years(plan)
        said = {str(y) for y in years_named(question)} | {str(y) for y in label_ys}
        said |= numbers_in(question)
        diag.caveats = [
            *screen_caveats(plan.assumptions, said),
            *([decision.caveat] if decision.caveat else []),
            *(f"Read '{m}' as {name.rstrip('.')}." for m, name in names_used.values()),
        ]

        options: dict[str, Any] = {}
        if decision.label_shifts is not None:
            options["label_shifts"] = decision.label_shifts
        if ASKS_RESTATED.search(question):
            options["every_restatement"] = True
        inputs = input_metrics(plan, load_catalog()) if ASKS_INPUTS.search(question) else []
        input_results: list[NumericResult] = []

        def compiled() -> CompileOutcome:
            conn = self._conn("numeric", cfg.dsn)
            out = self._compile(plan, conn, universe=self._universe_for(plan), **options)
            named = any(c.cik is not None for c in plan.companies)
            if inputs and named and out.results:  # "show what you used": the operands too
                values = plan.model_copy(update={"metrics": inputs, "operation": "value"})
                try:
                    extra = self._compile(values, conn, universe=None, **options)
                except UnsupportedPlan:  # the answer already computed stands without them
                    return out
                have = {(r.expr, r.cik) for r in out.results}
                input_results.extend(r for r in extra.results if (r.expr, r.cik) not in have)
                out = out.model_copy(update={"results": [*out.results, *input_results]})
            return out

        async def numbers() -> CompileOutcome | None:
            if not want_numbers:
                return None
            t = time.perf_counter()
            try:
                with stage("compile"):
                    return await asyncio.to_thread(compiled)
            except UnsupportedPlan as err:
                diag.unsupported = err.reason
                return None
            finally:
                diag.timings_ms["compile"] = (time.perf_counter() - t) * 1000

        async def passages(force: bool = False) -> RetrievalResult | None:
            if not want_text and not force:
                return None
            # filings are stored under year keys, so labels are searched one convention at a time
            labels = decision.label_shifts
            searches = by_calendar(plan, labels) if labels is not None else [plan]

            def search() -> RetrievalResult:
                found = [
                    self._retrieve(
                        self._conn("retrieval", cfg.dsn),
                        one,
                        question,
                        embedder=self._get_embedder() if self.retrieval_cfg.dense else None,
                        reranker=self._get_reranker() if self.retrieval_cfg.rerank else None,
                        cfg=replace(
                            self.retrieval_cfg,
                            top_k=-(-cfg.top_k // len(searches)),
                            ef_search=cfg.ef_search,
                            year_mode=cfg.extra.get("year_mode", self.retrieval_cfg.year_mode),
                        ),
                    )
                    for one in searches
                ]
                return found[0] if len(found) == 1 else merged(found)

            with stage("retrieve"):
                return await asyncio.to_thread(search)

        outcome, retrieved = await asyncio.gather(numbers(), passages())
        if (
            outcome is not None
            and not outcome.results
            and retrieved is None
            and not any(n.reason in PRINCIPLED_ABSTENTIONS for n in outcome.not_found)
        ):
            # The compiler abstained (unsupported plan, or every number not found): read the
            # filing text with the calculator instead, and say so (ADR-052).
            retrieved = await passages(force=True)
            diag.compiler_fallback = True
        diag.timings_ms["retrieve"] = sum(
            (retrieved.timings_ms.values() if retrieved else ()), start=0.0
        )
        if outcome is not None:
            diag.results, diag.not_found = list(outcome.results), list(outcome.not_found)
        diag.retrieval = retrieved
        record_compiled_facts(citable_fact_ids(diag.results))
        chunks = list(retrieved.chunks) if retrieved else []
        record_retrieval([c.chunk_id for c in chunks])

        if not diag.results and not chunks:
            diag.compiler_fallback = False
            missing = describe_missing(diag.not_found, names)
            if diag.unsupported:
                missing.append(f"a supported way to compute this ({diag.unsupported})")
            if want_text and not chunks:
                missing.append("passages in the filings that address the question")
            return refusal_answer(
                "The filings in the corpus do not support an answer to this question.",
                missing=missing or ["supporting data"],
            )

        ends, asks_end = {}, bool(ASKS_END.search(question))
        companies = {r.cik for r in diag.results}
        if diag.results and (asks_end or (len(companies) > 1 and plan.companies)):
            fact_ids = {i for r in diag.results for i in r.fact_ids}
            fact_ends = self._fact_ends(self._conn("meta", cfg.dsn), fact_ids)
            ends = result_ends(diag.results, fact_ends)
        note = diag.assumed_period
        if previous is not None and diag.results and plan.periods and not keyed_mixed:
            shift = one_shift(plan) or 0
            note = " ".join(t for t in (follow_up_note(plan, shift), note) if t)

        with stage("compose") as span:
            t0 = time.perf_counter()
            answer, usage = compose(
                question,
                plan,
                diag.results,
                diag.not_found,
                chunks,
                names,
                cfg.llm,
                assumed_period=note,
                period_ends=ends if asks_end else None,
                label_shifts=decision.label_shifts,
                unsupported=diag.unsupported,
                text_only=bool(chunks) and not diag.results and asks_numbers,
                role=NUMERIC_ROUTE_COMPOSER if numeric_route and diag.results else cfg.composer,
                calc=self.use_calc,
            )
            record_usage(span, usage)
            diag.timings_ms["compose"] = (time.perf_counter() - t0) * 1000
        diag.composed = True
        by_id = {c.chunk_id: c.text for c in chunks}
        answer, diag.calc_problems = resolve_calcs(
            answer, provided_fact_values(diag.results), by_id, enabled=self.use_calc
        )
        # a cited result's figure the writer left empty is copied from the compiler
        answer = copy_figures(answer, diag.results)
        # every other claim kind, as calcs; a display the grounding check found different from the
        # compiler's own result is never put into the text (the claim is removed instead)
        unsafe = {
            v.claim_id
            for v in check_grounding(answer, diag.results, by_id, label_ys)
            if v.rule in ("value_changed", "display_changed", "not_a_provided_result")
        }
        # a short name is not repeated back: code's sentences name the company actually read
        who = said_names(plan, names) | {cik: name for cik, (_, name) in names_used.items()}
        # a difference between two companies is said as "A was X higher/lower than B", by code
        answer = word_differences(answer, diag.results, who, unsafe)
        answer, diag.fill_problems = fill_placeholders(
            answer, unsafe, aliases=result_aliases(answer, diag.results)
        )
        answer = word_movements(answer)  # before the verifier, so it reads what a user reads

        def base_of(r: NumericResult) -> str | None:
            if r.operation in ("growth", "change"):
                return growth_base(r, plan, decision.label_shifts)
            if r.operation not in ("average", "cagr") or len(plan.periods) < 2:
                return None
            first = min(plan.periods, key=lambda p: (p.fiscal_year, p.fiscal_period))
            return period_label(first, 0 if decision.label_shifts else one_shift(plan) or 0)

        if previous is not None and diag.results:
            answer = drop_doubts(answer, PERIOD_DOUBT)
        if asks_end and ends:
            answer = drop_doubts(answer, END_DOUBT)
        # never only a caveat; then what the question asked to be shown
        answer = never_empty(answer, diag.results, who, base_of)
        if input_results and answer.refusal is None:
            answer = state_results(answer, input_results, who, base_of)
        if asks_end:
            answer = state_ends(answer, ends, who)
        elif plan.companies and different_calendars(ends):
            diag.caveats.append(calendar_caveat(ends, who))
        shown = {str(y) for y in years_named(question)} | {str(y) for y in label_ys}
        shown |= {str(y - 1) for y in label_ys}  # "the year before"
        for r in diag.results:
            shown |= allowed_numbers(r)
            for n in r.notes:  # the compiler's own wording of a restatement or a derived Q4
                shown |= numbers_in(n.text)
            if len(r.periods) > 1:  # "over 3 years"
                shown.add(str(r.periods[-1].fiscal_year - r.periods[0].fiscal_year))
                shown.add(str(len(r.periods)))
        for c in answer.claims:
            shown |= numbers_in(c.text) | numbers_in(c.display or "")
        answer = answer.model_copy(update={"caveats": screen_caveats(answer.caveats, shown)})
        if asks_numbers and not diag.results and chunks:
            diag.caveats.append(TEXT_FALLBACK_CAVEAT)
        answer = add_caveats(answer, diag.caveats)
        # a day is only written for an end that is not a month end (``end_words``)
        years = label_ys | {d.year for d in ends.values()}
        years |= {d.day for d in ends.values() if (d + timedelta(days=1)).day != 1}
        diag.violations = check_grounding(answer, diag.results, by_id, years) + check_markdown(
            answer, diag.results, by_id, years
        )
        with stage("verify") as span:  # no model call: nothing to account as LLM usage
            span.set_attribute("verifier", cfg.verifier)
            if cfg.verifier == "on":
                t0 = time.perf_counter()
                shown_ids = [c.chunk_id for c in chunks]
                answer, report = self._verify(
                    answer, plan, diag, shown_ids, cfg, decision.label_shifts
                )
                diag.verification = report
                record_verification(report.model_dump(mode="json"))
                span.set_attribute("status", report.status)
                span.set_attribute("claims_total", report.claims_total)
                span.set_attribute("claims_dropped", report.claims_dropped)
                diag.timings_ms["verify"] = (time.perf_counter() - t0) * 1000
        diag.timings_ms["total"] = (time.perf_counter() - t_all) * 1000
        return answer

    def _verify(
        self,
        answer: Answer,
        plan: QueryPlan,
        diag: Diagnostics,
        shown_chunk_ids: list[str],
        cfg: Any,
        label_shifts: Mapping[int, int] | None = None,
    ) -> tuple[Answer, VerificationReport]:
        """Check the composed claims against live rows (``app/engine/verify``)."""
        records = self._company_index(cfg.dsn).records
        ctx = VerifyContext(
            plan=plan,
            label_shifts=label_shifts,
            results=diag.results,
            not_found=diag.not_found,
            unsupported=diag.unsupported,
            text_only=diag.text_only_fallback,
            assumed_period=diag.assumed_period is not None,
            allowed_ciks=allowed_ciks(plan, self._universe_for(plan)),
            companies=company_names(records.values(), load_aliases()),
            catalog=load_catalog(),
        )
        evidence = load_evidence(self._conn("meta", cfg.dsn), answer, diag.results, shown_chunk_ids)
        return verify_answer(answer, evidence, ctx, verifier=self._verifier)

    def _universe_for(self, plan: QueryPlan) -> list[int] | None:
        """The tracked S&P 500 CIKs a ``rank`` ranges over (read once from the tracked-CIK file);
        every other operation ignores the universe."""
        if plan.operation != "rank":
            return None
        if self._tracked is None:
            self._tracked = load_tracked_ciks()
        return sorted(set(self._tracked) - NOT_SP500_CIKS)

    # --- periods -------------------------------------------------------------------------

    def _resolve_periods(
        self, question: str, plan: QueryPlan, dsn: str | None, *, want_numbers: bool
    ) -> PeriodDecision:
        """05 4.1 / ADR-048. Named periods stand. Relative wording is resolved by ``periods.py``
        against what each company has filed; numbers are never computed for a guessed period."""
        wording = (plan.period_text or "").strip()
        # A year in the question is the company's own label (ADR-087); the plan is localized to
        # the project's keys below, so a label is only turned into a key per company.
        by_cik = {c.cik: label_shift(c.cik) for c in plan.companies if c.cik is not None}
        shifts = set(by_cik.values())
        shift = next(iter(shifts)) if len(shifts) == 1 else 0
        if want_numbers:  # whatever the plan did, never answer for fewer or other years
            dropped = uncovered_years(question, plan)
            if dropped:  # a stated end date of a named period is that period, not another year
                rest = self._without_end_dates(question, plan, by_cik, dsn)
                dropped = uncovered_years(rest, plan)
            if dropped:
                named = ", ".join(str(y) for y in dropped)
                also = f" and also says '{wording}'" if wording else ""
                return PeriodDecision(
                    plan,
                    clarification=(
                        f"The question names {named}{also}, which I could not place in the "
                        "periods to compute. Which fiscal periods do you mean?"
                    ),
                )
        if len(shifts) > 1:
            by_label = self._by_label(plan, wording, by_cik, want_numbers=want_numbers)
            if by_label is not None:
                return by_label
        plan = localized(plan, shift)  # the named labels, as the project's keys
        if not wording and (plan.periods or not want_numbers):
            return PeriodDecision(plan)  # named periods, or a text search over all years
        anchors = self._anchors(plan, dsn)
        if not anchors:
            if wording and want_numbers:  # cannot check the wording, so do not compute
                return PeriodDecision(
                    plan,
                    clarification=(
                        f"I could not find the latest filings needed to read '{wording}'. Which "
                        "fiscal period do you mean (for example FY2023 or Q3 2022)?"
                    ),
                )
            return PeriodDecision(plan)  # nothing filed: the compiler reports what is missing
        resolutions = [resolve_period(wording or None, latest) for latest in anchors]
        questions = [r.clarification for r in resolutions if r.clarification]
        if questions:
            if not want_numbers:
                return PeriodDecision(plan)
            ask = questions[0]
            if ask == ASK_NO_QUARTER and not any(c.cik is not None for c in plan.companies):
                # the all-companies anchor looks up no quarter, so do not claim there is none
                ask = (
                    "A relative quarter cannot be dated when ranking all tracked companies. "
                    "Please name the quarter (for example Q3 2022)."
                )
            return PeriodDecision(plan, clarification=ask)
        spans = [r.periods for r in resolutions]
        # The earliest of them: the latest period every named company has filed. A window
        # ("historically", "last 5 years") is a list of periods ending there.
        span = min(spans, key=lambda ps: (ps[-1].fiscal_year, _PERIOD_ORDER[ps[-1].fiscal_period]))
        chosen = span[-1]
        found = [ps[-1] for ps in spans]
        shown = ", ".join(period_label(p, shift) for p in span)
        if plan.periods:
            # Beside named periods, wording is accepted only when it restates one of them
            # ("fiscal 2023"). "FY2023 and the year before" must not collapse into one year.
            restates = chosen in plan.periods and str(chosen.fiscal_year + shift) in wording
            if restates or not want_numbers:
                return PeriodDecision(plan)
            named = ", ".join(period_label(p, shift) for p in plan.periods)
            return PeriodDecision(
                plan,
                clarification=(
                    f"I read '{wording}' as {period_label(chosen, shift)}, but the question also "
                    f"names {named}. Which periods do you mean?"
                ),
            )
        differ = (
            " The companies' latest filed periods differ; this is the latest one all of them "
            "have filed."
            if any(p != found[0] for p in found)
            else ""
        )
        if wording:
            caveat = f"'{wording}' was read as {shown}."
            note = (
                f"'{wording}' was read as {shown}, from the latest filings on "
                f"record.{differ} Say which fiscal period the figures are for."
            )
        elif any(c.cik is not None for c in plan.companies):
            caveat = (
                "No period was named; the latest fiscal year filed by every company asked about "
                f"({period_label(chosen, shift)}) was used."
            )
            note = (
                "The question named no period; the latest fiscal year filed by every company "
                f"asked about ({period_label(chosen)}) is used. Say so in the answer."
            )
        else:
            caveat = (
                "No period was named; the latest fiscal year most companies have filed "
                f"({period_label(chosen, shift)}) was used."
            )
            note = (
                "The question named no period; the latest fiscal year most companies have filed "
                f"({period_label(chosen, shift)}) is used. Say so in the answer."
            )
        return PeriodDecision(plan.model_copy(update={"periods": list(span)}), note, caveat=caveat)

    def _short_names(self, plan: QueryPlan, dsn: str | None) -> dict[int, tuple[str, str]]:
        """Companies read from a short name or a lower-case ticker: what was written, and the
        company it was read as, so the reader can see it."""
        index = self._company_index(dsn)
        out: dict[int, tuple[str, str]] = {}
        for company in plan.companies:
            matches = index.resolve(company.mention) if company.cik is not None else []
            if len(matches) == 1 and matches[0].how == "short":
                out[matches[0].cik] = (company.mention, matches[0].name)
        return out

    def _by_label(
        self, plan: QueryPlan, wording: str, by_cik: Mapping[int, int], *, want_numbers: bool
    ) -> PeriodDecision | None:
        """Companies that name their years differently, asked about a named year: each is read by
        its own label, so the plan keeps the labels and the compiler turns each into that company's
        key (ADR-109). None when no year is named: relative wording is resolved from what each has
        filed, as before."""
        periods = list(plan.periods)
        years = years_named(wording)
        read = None
        if years:  # read the wording as if every named year had been filed
            newest = max(years | {p.fiscal_year for p in periods}) + 1
            latest = LatestFiled(fiscal_year=newest, latest=PeriodRef(fiscal_year=newest))
            read = resolve_period(wording, latest)
        if periods:
            # as for one calendar: wording beside named periods must restate one of them
            restates = read is not None and not read.clarification
            restates = restates and set(read.periods) <= set(periods) if read else False
            if wording and not restates and want_numbers:
                return PeriodDecision(
                    plan,
                    clarification=(
                        f"I could not place '{wording}' beside the years named. Which fiscal "
                        "periods do you mean?"
                    ),
                )
        elif read is not None:
            if read.clarification:
                return (
                    PeriodDecision(plan, clarification=read.clarification) if want_numbers else None
                )
            periods = list(read.periods)
        else:
            return None
        return PeriodDecision(plan.model_copy(update={"periods": periods}), label_shifts=by_cik)

    def _without_end_dates(
        self, question: str, plan: QueryPlan, by_cik: Mapping[int, int], dsn: str | None
    ) -> str:
        """``question`` without each "ending <month> <year>" that matches the end date of a period
        the plan names. A date that matches none stays, so the user is asked."""

        def matches(m: re.Match[str]) -> bool:
            month = next(i for i, n in enumerate(_MONTHS, 1) if n.startswith(m["month"].lower()))
            day = int(m["day"]) if m["day"] else None
            conn = self._conn("meta", dsn)
            for cik, shift in by_cik.items():
                for p in plan.periods:
                    end = self._period_end(conn, cik, p.fiscal_year - shift, p.fiscal_period)
                    if end is not None and ends_near(end, month, day, int(m["year"])):
                        return True
            return False

        return _END_DATE.sub(lambda m: " " if matches(m) else m[0], question)

    def _anchors(self, plan: QueryPlan, dsn: str | None) -> list[LatestFiled]:
        """One ``LatestFiled`` per named company; with none named (a rank over the tracked set),
        the latest fiscal year most companies have filed, not one early filer's. Empty when a
        company has no annual filing in the facts."""
        ciks = sorted({c.cik for c in plan.companies if c.cik is not None})
        conn = self._conn("meta", dsn)
        if not ciks:
            row = conn.execute(
                "SELECT fiscal_year FROM facts WHERE fiscal_period = 'FY' GROUP BY fiscal_year "
                "HAVING count(DISTINCT cik) >= %s ORDER BY fiscal_year DESC LIMIT 1",
                [MIN_COMPANIES_FOR_A_FISCAL_YEAR],
            ).fetchone()
            if row is None or row[0] is None:
                return []
            year = int(row[0])
            return [LatestFiled(fiscal_year=year, latest=PeriodRef(fiscal_year=year))]
        anchors = []
        for cik in ciks:
            annual = conn.execute(_LATEST_ANNUAL, [cik]).fetchone()
            if annual is None:
                return []
            quarter = conn.execute(_LATEST_QUARTERLY, [cik]).fetchone()
            newest = quarter if quarter is not None and quarter[2] > annual[2] else annual
            anchors.append(
                LatestFiled(
                    fiscal_year=int(annual[0]),
                    latest=PeriodRef(fiscal_year=int(newest[0]), fiscal_period=newest[1]),
                    label_shift=label_shift(cik),
                )
            )
        return anchors


def _default_connect(dsn: str) -> Any:
    import psycopg

    return psycopg.connect(dsn, autocommit=True)
