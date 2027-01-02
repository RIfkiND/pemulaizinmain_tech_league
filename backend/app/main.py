"""PERLICA FastAPI application entrypoint.

Run via:
  uvicorn app.main:app --reload
  uvicorn app.main:create_app --factory
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.agents.graph import PerlicaOrchestrator
from app.agents.state import TraceBroker
from app.api.ai_provider_routes import router as ai_provider_router
from app.config import Database, Settings, get_settings
from app.errors import AppError, problem
from app.features.agents import router as agents_router
from app.features.auth.jwt import TokenVerifier
from app.features.auth.router import router as auth_router
from app.features.health import router as health_router
from app.features.workspace import router as workspace_router
from app.log import configure_logging

log = structlog.get_logger(__name__)
PROBLEM_MEDIA_TYPE = "application/problem+json"


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_format)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        database = Database(
            resolved_settings.database_url,
            min_size=resolved_settings.db_pool_min,
            max_size=resolved_settings.db_pool_max,
            statement_cache_size=resolved_settings.db_statement_cache_size,
        )
        try:
            await asyncio.wait_for(database.connect(), timeout=15.0)
            log.info("database.connected")
        except Exception as exc:
            log.warning(
                "database.connect_failed",
                error_type=type(exc).__name__,
                error=str(exc) or repr(exc),
            )
        application.state.db = database
        try:
            yield
        finally:
            await database.close()

    application = FastAPI(
        title="PERLICA API",
        version="0.1.0",
        description="PERLICA MSME Data Treatment, Bookkeeping, Causal Analysis, and HITL Governance API",
        lifespan=lifespan,
    )
    application.state.settings = resolved_settings
    application.state.verifier = TokenVerifier(resolved_settings)
    application.state.trace_broker = TraceBroker(
        secrets_to_scrub=PerlicaOrchestrator._collect_secrets(resolved_settings)
    )
    application.state.db = Database(
        resolved_settings.database_url,
        min_size=resolved_settings.db_pool_min,
        max_size=resolved_settings.db_pool_max,
        statement_cache_size=resolved_settings.db_statement_cache_size,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        rid = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = rid
        structlog.contextvars.bind_contextvars(request_id=rid, path=request.url.path)
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.clear_contextvars()
        response.headers["x-request-id"] = rid
        return response

    @application.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        rid = getattr(request.state, "request_id", None)
        if exc.status >= 500:
            log.error("app.error", status=exc.status, detail=exc.detail)
        return JSONResponse(
            problem(exc.status, exc.title, exc.detail, exc.type_, rid, **exc.extra),
            status_code=exc.status,
            media_type=PROBLEM_MEDIA_TYPE,
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        rid = getattr(request.state, "request_id", None)
        errors = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
        return JSONResponse(
            problem(
                422,
                "Unprocessable Entity",
                "Request validation failed",
                "/problems/validation-error",
                rid,
                errors=errors,
            ),
            status_code=422,
            media_type=PROBLEM_MEDIA_TYPE,
        )

    @application.exception_handler(Exception)
    async def handle_unhandled_error(request: Request, exc: Exception) -> JSONResponse:
        rid = getattr(request.state, "request_id", None)
        log.exception("unhandled.error", error=str(exc))
        return JSONResponse(
            problem(500, "Internal Server Error", "An unexpected error occurred", "about:blank", rid),
            status_code=500,
            media_type=PROBLEM_MEDIA_TYPE,
        )

    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(workspace_router)
    application.include_router(agents_router)
    application.include_router(ai_provider_router)
    return application


def _default_app() -> FastAPI:
    return create_app()


app = create_app()
