"""The FastAPI app (M8 + M9): ``create_app()`` is the factory the container runs
(``gunicorn -k uvicorn.workers.UvicornWorker 'app.api.main:create_app()'``).

Routes: ``POST /v1/ask``, ``POST /v1/feedback``, ``POST /v1/keys/redeem``, ``GET /v1/health``,
``GET /v1/chunks/{chunk_id}``, ``GET /v1/facts/{fact_id}`` (the citation drawer), and the one-page
UI at ``/`` and ``/static/*``.
"""

from __future__ import annotations

import os
import secrets
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import BackgroundTasks, Depends, FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api import auth, limits
from app.api.config import Settings, dsn_from_env
from app.api.db import Database
from app.api.engines import MOCK_EVIDENCE, AnswerEngine, MockEngine, RealEngine
from app.api.errors import PROBLEM, ApiError, install_error_handlers, problem
from app.api.evidence import Evidence, PgEvidence, filing_url
from app.api.schemas import (
    AskRequest,
    AskResponse,
    ChunkOut,
    FactOut,
    FeedbackRequest,
    HealthOut,
    RedeemRequest,
    RedeemResponse,
)
from app.api.service import AskService, _WithRecord, write_usage
from app.api.telemetry import api_span, setup_tracing

UI_DIR = Path(__file__).resolve().parents[1] / "ui"
API_VERSION = "0.4.0"
_LOCAL = {"127.0.0.1", "::1", "localhost"}


def new_request_id() -> str:
    return f"req_{int(time.time() * 1000):011x}{secrets.token_hex(8)}"


class EdgeMiddleware:
    """Pure ASGI (no buffering): request id, the body limit, the origin check, response headers.

    ``X-Origin-Verify`` is the secret CloudFront adds to every origin request. Without it a request
    is refused, except ``/v1/health`` from the box itself (the deploy script's health check).
    """

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app, self.s = app, settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        scope.setdefault("state", {})["request_id"] = rid = new_request_id()
        headers = {k.decode().lower(): v.decode("latin-1") for k, v in scope["headers"]}
        request = Request(scope)

        async def refuse(status: int, code: str, detail: str) -> None:
            body = problem(request, status, code, detail)
            resp = JSONResponse(body, status_code=status, media_type=PROBLEM)
            await resp(scope, receive, send)

        if self.s.origin_verify:
            given = headers.get("x-origin-verify", "")
            ok = secrets.compare_digest(given.encode(), self.s.origin_verify.encode())
            client = (scope.get("client") or ("", 0))[0]
            if not ok and not (scope["path"] == "/v1/health" and client in _LOCAL):
                await refuse(403, "forbidden", "This service is reached through its public URL.")
                return
        declared = headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > self.s.max_body_bytes:
            await refuse(413, "invalid_question", "The request body is too large.")
            return

        seen = 0

        async def limited_receive() -> Message:
            nonlocal seen
            msg = await receive()
            if msg["type"] == "http.request":
                seen += len(msg.get("body", b""))
                if seen > self.s.max_body_bytes:
                    return {"type": "http.request", "body": b"", "more_body": False}
            return msg

        async def send_with_headers(msg: Message) -> None:
            if msg["type"] == "http.response.start":
                hdrs = list(msg.get("headers", []))
                hdrs += [
                    (b"x-request-id", rid.encode()),
                    (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"x-frame-options", b"DENY"),
                ]
                msg = {**msg, "headers": hdrs}
            await send(msg)

        await self.app(scope, limited_receive, send_with_headers)


def principal(request: Request, authorization: str | None = Header(default=None)) -> auth.Principal:
    st = request.app.state
    with api_span("api.auth"):
        return auth.authenticate(st.db, st.settings.pepper, authorization)


Who = Annotated[auth.Principal, Depends(principal)]


def client_ip(request: Request, settings: Settings) -> str:
    """Behind CloudFront the viewer is the rightmost X-Forwarded-For entry (the one CloudFront
    appends; the origin is reachable only from CloudFront). Locally it is the socket peer."""
    if settings.origin_verify:
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            return xff.split(",")[-1].strip()[:64]
    return request.client.host if request.client else "unknown"


def create_app(
    settings: Settings | None = None,
    *,
    db: Database | None = None,
    engine: AnswerEngine | None = None,
    evidence: Evidence | None = None,
) -> FastAPI:
    s = settings or Settings()
    if s.bad_deploy:  # the intentional bad deploy (docs/runbook.md): fail at start, so the
        raise RuntimeError("intentional bad deploy: refusing to start")  # health check fails
    if not s.pepper:
        raise RuntimeError("EDGARQA_API_PEPPER is not set")
    if s.engine == "real" and not s.origin_verify and not s.allow_open_origin:
        # Fail closed: without the secret the box would serve anyone who can reach it, and the
        # redeem throttle would key on the wrong address (docs/runbook.md).
        raise RuntimeError("EDGARQA_API_ORIGIN_VERIFY is not set (or set ALLOW_OPEN_ORIGIN=1)")
    collector = setup_tracing(s.otlp_endpoint)
    database = db or Database(dsn_from_env(s, os.environ), max_size=s.pool_max)
    database.migrate()

    corpus_cache: dict[str, Any] = {"at": 0.0, "v": None}

    def corpus_version() -> int | None:
        if time.monotonic() - corpus_cache["at"] > 30:
            try:
                with database.conn() as c:
                    row = c.execute("SELECT live_version FROM corpus_state WHERE id = 1").fetchone()
                corpus_cache["v"] = row[0] if row else None
            except Exception:  # noqa: BLE001 - a missing table (mock/dev) is "no corpus"
                corpus_cache["v"] = None
            corpus_cache["at"] = time.monotonic()
        return corpus_cache["v"]  # type: ignore[no-any-return]

    if engine is None:
        engine = (
            MockEngine()
            if s.engine == "mock"
            else RealEngine(
                dsn_from_env(s, os.environ),
                size=s.engine_pool,
                verifier=s.verifier,
                corpus_version=corpus_version,
            )
        )
    evid: Evidence = evidence or (MOCK_EVIDENCE if s.engine == "mock" else PgEvidence(database))
    stub_engine: AnswerEngine | None = None
    if s.engine == "real" and not isinstance(engine, MockEngine):
        from app.api.stubs import StubLLM, StubReranker

        def stub_system(tracked: list[int]) -> Any:
            from app.engine.engine import EngineSystem

            return EngineSystem(tracked_ciks=tracked, reranker=StubReranker())

        # The admin load path: the real pipeline with the model calls and the reranker stubbed.
        stub_engine = RealEngine(
            dsn_from_env(s, os.environ),
            size=s.engine_pool,
            verifier="off",
            corpus_version=corpus_version,
            llm_client=StubLLM(),
            system_factory=stub_system,
        )
        stub_engine.version = "stub"
    svc = AskService(s, database, engine, evid, collector, corpus_version, stub_engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.close()
        if stub_engine is not None:
            stub_engine.close()
        database.close()

    app = FastAPI(
        title="edgar-verified-qa",
        version=API_VERSION,
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings, app.state.db, app.state.svc = s, database, svc
    install_error_handlers(app)
    if s.cors_origin:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[s.cors_origin],
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
            max_age=600,
        )
    app.add_middleware(EdgeMiddleware, settings=s)  # outermost: sees every request first
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app, excluded_urls="/v1/health,/static")
    except Exception:  # noqa: BLE001 - tracing is optional at runtime
        pass

    def drawer_limit(who: auth.Principal) -> None:
        """The citation drawer reads one row per click; 60 in a burst, 600 an hour per key."""
        ok, retry = limits.take_token(
            database, f"drawer:{who.key_id}", capacity=60, refill_per_hour=600
        )
        if not ok:
            raise ApiError(
                429, "rate_limited", "Too many lookups.", headers={"Retry-After": str(retry)}
            )

    # --- routes -----------------------------------------------------------------------------

    @app.post("/v1/ask", response_model=AskResponse)
    def ask(
        body: AskRequest,
        request: Request,
        background: BackgroundTasks,
        who: Who,
        x_stub_llm: str | None = Header(default=None),
        x_admin_token: str | None = Header(default=None),
    ) -> AskResponse:
        stub = x_stub_llm == "1"
        if stub and not svc.is_admin(x_admin_token):
            raise ApiError(403, "forbidden", "The stub path needs the admin token.")
        with api_span("api.ask"):
            try:
                resp, record = svc.ask(who, body, request.state.request_id, stub=stub)
            except _WithRecord as failed:
                # Background tasks do not run once a route raises, so a failed request is logged
                # here (a short insert; failures are the rare path).
                try:
                    write_usage(database, failed.record)
                except Exception:  # noqa: BLE001 - logging must not mask the real error
                    pass
                raise failed.original from None
        background.add_task(write_usage, database, record)
        return resp

    @app.post("/v1/feedback", status_code=204)
    def feedback(body: FeedbackRequest, who: Who) -> Response:
        ok, retry = limits.take_token(
            database, f"fb:{who.key_id}", capacity=30, refill_per_hour=120
        )
        if not ok:
            raise ApiError(
                429,
                "rate_limited",
                "Too much feedback too fast.",
                headers={"Retry-After": str(retry)},
            )
        with database.conn() as c, c.transaction():
            # The row must exist and belong to this tenant: nobody rates another tester's answer.
            # FOR UPDATE: a click and a comment for one request cannot both insert.
            row = c.execute(
                "SELECT 1 FROM usage_log WHERE request_id = %s AND tenant_id = %s FOR UPDATE",
                (body.request_id, who.tenant_id),
            ).fetchone()
            if row is None:
                raise ApiError(404, "not_found", "No such request for this key.")
            # one row per request: the click saves the rating, a later comment updates it
            updated = c.execute(
                "UPDATE feedback SET rating = %s, comment = COALESCE(%s, comment) "
                "WHERE request_id = %s",
                (body.rating, body.comment, body.request_id),
            )
            if updated.rowcount == 0:
                c.execute(
                    "INSERT INTO feedback (request_id, rating, comment) VALUES (%s, %s, %s)",
                    (body.request_id, body.rating, body.comment),
                )
        return Response(status_code=204)

    @app.post("/v1/keys/redeem", response_model=RedeemResponse)
    def redeem(body: RedeemRequest, request: Request) -> RedeemResponse:
        ok, retry = limits.take_token(
            database,
            f"redeem:{client_ip(request, s)}",
            capacity=s.redeem_capacity,
            refill_per_hour=s.redeem_refill_per_hour,
        )
        if not ok:
            raise ApiError(
                429, "rate_limited", "Too many attempts.", headers={"Retry-After": str(retry)}
            )
        key = auth.redeem(database, s.pepper, body.invite_code)
        if key is None:  # one message for unknown, used and expired: no oracle for guessing
            raise ApiError(400, "invalid_invite", "That invite code is not valid.")
        return RedeemResponse(api_key=key)

    @app.get("/v1/health", response_model=HealthOut)
    def health(response: Response) -> HealthOut:
        pg = database.ping()
        out = HealthOut(
            status="ok" if pg else "degraded",
            postgres=pg,
            corpus_version=corpus_version() if pg else None,
            engine=s.engine,
            version=API_VERSION,
        )
        if not pg:
            response.status_code = 503
        return out

    @app.get("/v1/chunks/{chunk_id:path}", response_model=ChunkOut)
    def get_chunk(chunk_id: str, who: Who) -> ChunkOut:
        drawer_limit(who)
        info = evid.chunks([chunk_id]).get(chunk_id)
        if info is None:
            raise ApiError(404, "not_found", "No such chunk.")
        from app.api.evidence import chunk_url

        return ChunkOut(
            chunk_id=info.chunk_id, company=info.company, cik=info.cik, form=info.form,
            fiscal_year=info.fiscal_year, section=info.section, section_title=info.section_title,
            text=info.text, source_url=chunk_url(info),
        )  # fmt: skip

    @app.get("/v1/facts/{fact_id}", response_model=FactOut)
    def get_fact(fact_id: int, who: Who) -> FactOut:
        drawer_limit(who)
        f = evid.facts([fact_id]).get(fact_id)
        if f is None:
            raise ApiError(404, "not_found", "No such fact.")
        return FactOut(
            fact_id=f.fact_id, company=f.company, cik=f.cik, tag=f.tag, uom=f.uom, value=f.value,
            fiscal_year=f.fiscal_year, fiscal_period=f.fiscal_period, period_start=f.period_start,
            period_end=f.period_end, form=f.form, filed=f.filed, accession=f.accession,
            source_url=filing_url(f.cik, f.accession),
        )  # fmt: skip

    # --- the UI -------------------------------------------------------------------------------

    static = UI_DIR / "static"
    if static.is_dir():
        app.mount("/static", StaticFiles(directory=static), name="static")

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(
                static / "index.html", headers={"Cache-Control": "no-cache"}, media_type="text/html"
            )

    return app
