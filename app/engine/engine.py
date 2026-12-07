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
from pathlib import Path
from typing import Any

from app.engine.answer import Answer, Refusal
from app.engine.baseline import DEFAULT_MODEL_DIR, MODEL_DIR_ENV
from app.engine.compose.calc import provided_fact_values, resolve_calcs
from app.engine.compose.composer import citable_fact_ids, compose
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
from app.engine.entities.resolve_company import CompanyIndex, load_aliases
from app.engine.plan.catalog import load_catalog
from app.engine.plan.compiler import compile_plan
from app.engine.plan.fiscal_labels import label_shift, label_years, own_label
from app.engine.plan.periods import ASK_NO_QUARTER, LatestFiled, resolve_period
from app.engine.plan.planner import attach_ciks, build_system_prompt, plan_question
from app.engine.plan.schema import (
    CompileOutcome,
    NotFound,
    NumericResult,
    PeriodRef,
    QueryPlan,
    UnsupportedPlan,
)
from app.engine.previous import PreviousTurn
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
TEXT_FALLBACK_CAVEAT = "Read from the filing text, not from XBRL financial data."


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


def _label_years(plan: QueryPlan) -> set[int]:
    """The plan's years as the question may write them: keys and the companies' own labels."""
    return label_years(
        [c.cik for c in plan.companies if c.cik is not None], {p.fiscal_year for p in plan.periods}
    )


def mixed_naming_ask(plan: QueryPlan) -> str:
    """Ask which period is meant when the companies in the question name years differently
    (ADR-087): says which company does which, so the reader can answer with dates."""
    ends = [c.mention for c in plan.companies if c.cik is not None and label_shift(c.cik)]
    starts = [c.mention for c in plan.companies if c.cik is not None and not label_shift(c.cik)]
    return (
        f"A fiscal-year label does not mean the same period for {' and '.join(ends + starts)}: "
        f"for a year that ends early in the calendar year, {' and '.join(ends)} use the year it "
        "ends in, and the others may use the year it begins in. Which period do you mean for "
        "each company, for example 'the year ended January 31, 2022'?"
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
        return word_movements(answer)  # a fall is said as a fall, once the figures are in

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
                    question, cfg.llm, system=self._system, previous=previous
                )
                record_usage(span, usage)
                plan = attach_ciks(plan, self._company_index(cfg.dsn))
                diag.timings_ms["plan"] = (time.perf_counter() - t0) * 1000
        diag.plan = plan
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
        label_ys = _label_years(plan)
        said = {str(y) for y in years_named(question)} | {str(y) for y in label_ys}
        said |= numbers_in(question)
        diag.caveats = [
            *screen_caveats(plan.assumptions, said),
            *([decision.caveat] if decision.caveat else []),
        ]

        async def numbers() -> CompileOutcome | None:
            if not want_numbers:
                return None
            t = time.perf_counter()
            try:
                with stage("compile"):
                    return await asyncio.to_thread(
                        self._compile,
                        plan,
                        self._conn("numeric", cfg.dsn),
                        universe=self._universe_for(plan),
                    )
            except UnsupportedPlan as err:
                diag.unsupported = err.reason
                return None
            finally:
                diag.timings_ms["compile"] = (time.perf_counter() - t) * 1000

        async def passages(force: bool = False) -> RetrievalResult | None:
            if not want_text and not force:
                return None
            with stage("retrieve"):
                return await asyncio.to_thread(
                    self._retrieve,
                    self._conn("retrieval", cfg.dsn),
                    plan,
                    question,
                    embedder=self._get_embedder() if self.retrieval_cfg.dense else None,
                    reranker=self._get_reranker() if self.retrieval_cfg.rerank else None,
                    cfg=replace(
                        self.retrieval_cfg,
                        top_k=cfg.top_k,
                        ef_search=cfg.ef_search,
                        year_mode=cfg.extra.get("year_mode", self.retrieval_cfg.year_mode),
                    ),
                )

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
                assumed_period=diag.assumed_period,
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
        # a difference between two companies is said as "A was X higher/lower than B", by code
        answer = word_differences(answer, diag.results, said_names(plan, names), unsafe)
        answer, diag.fill_problems = fill_placeholders(
            answer, unsafe, aliases=result_aliases(answer, diag.results)
        )
        answer = word_movements(answer)  # before the verifier, so it reads what a user reads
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
        years = label_ys
        diag.violations = check_grounding(answer, diag.results, by_id, years) + check_markdown(
            answer, diag.results, by_id, years
        )
        with stage("verify") as span:  # no model call: nothing to account as LLM usage
            span.set_attribute("verifier", cfg.verifier)
            if cfg.verifier == "on":
                t0 = time.perf_counter()
                answer, report = self._verify(answer, plan, diag, [c.chunk_id for c in chunks], cfg)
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
    ) -> tuple[Answer, VerificationReport]:
        """Check the composed claims against live rows (``app/engine/verify``)."""
        records = self._company_index(cfg.dsn).records
        ctx = VerifyContext(
            plan=plan,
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
        shifts = {label_shift(c.cik) for c in plan.companies if c.cik is not None}
        if len(shifts) > 1 and (plan.periods or _NAMES_A_YEAR.search(wording)) and want_numbers:
            return PeriodDecision(plan, clarification=mixed_naming_ask(plan))
        shift = next(iter(shifts)) if len(shifts) == 1 else 0
        if want_numbers:  # whatever the plan did, never answer for fewer or other years
            dropped = uncovered_years(question, plan)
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
        if shift and plan.periods:  # the named labels, as the project's keys
            plan = plan.model_copy(
                update={
                    "periods": [
                        p.model_copy(update={"fiscal_year": p.fiscal_year - shift})
                        for p in plan.periods
                    ]
                }
            )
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
