"""FastAPI routes for PERLICA multi-agent workflows and SSE Glass-Box reasoning trace."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.agents.graph import PerlicaOrchestrator
from app.agents.state import TraceBroker
from app.config import Database, Settings
from app.errors import BadRequest, NotFound, PolicyDenied, Unauthorized
from app.features.agents.schemas import (
    EpisodicMemoryRuleRequest,
    EpisodicMemoryRuleResponse,
    HealRequest,
    HealResponse,
    PlanRequest,
    PlanResponse,
    WhatIfRequest,
    WhatIfResponse,
)
from app.features.auth.jwt import CurrentUser, Principal, TokenVerifier, bearer_scheme
from app.schemas import ApiResponse
from app.tools.db_tools import InMemoryDBBackend, PerlicaDBTools, PostgresDBBackend

log = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["agents"])

ANALYSIS_ALLOWED_ROLES: frozenset[str] = frozenset({"owner", "ops_manager", "finance_staff"})
APPROVAL_ALLOWED_ROLES: frozenset[str] = frozenset({"owner", "ops_manager"})


def _check_role(user: Principal, allowed: frozenset[str]) -> None:
    """Enforce RBAC when role claim is present on JWT (owner, ops_manager, finance_staff, field_staff)."""
    app_role = user.claims.get("app_role") or user.claims.get("user_role")
    if app_role is not None and str(app_role) not in allowed:
        raise PolicyDenied(f"Role '{app_role}' is not permitted to perform this action")


def get_orchestrator(request: Request) -> PerlicaOrchestrator:
    """Resolve PerlicaOrchestrator from app state (using Postgres pool if connected, else in-memory)."""
    existing: PerlicaOrchestrator | None = getattr(request.app.state, "orchestrator", None)
    if existing is not None:
        return existing

    settings: Settings = request.app.state.settings
    db: Database | None = getattr(request.app.state, "db", None)
    trace_broker: TraceBroker = request.app.state.trace_broker

    if db is not None and db.pool is not None:
        db_tools = PerlicaDBTools(PostgresDBBackend(db.pool))
    else:
        log.warning("agents.using_in_memory_db_backend", reason="database_pool_not_connected")
        db_tools = PerlicaDBTools(InMemoryDBBackend())

    orchestrator = PerlicaOrchestrator(
        settings=settings,
        db_tools=db_tools,
        trace_broker=trace_broker,
    )
    request.app.state.orchestrator = orchestrator
    return orchestrator


OrchestratorDep = Annotated[PerlicaOrchestrator, Depends(get_orchestrator)]


def _meta(request: Request) -> dict[str, str]:
    rid = getattr(request.state, "request_id", None)
    return {"request_id": rid} if rid else {}


@router.post("/agent/heal", response_model=ApiResponse[HealResponse])
async def run_self_healing(
    body: HealRequest,
    request: Request,
    user: CurrentUser,
    orchestrator: OrchestratorDep,
) -> ApiResponse[HealResponse]:
    """Run Data Engineer self-healing workflow on raw transactions (all authenticated roles)."""
    final_state = await orchestrator.run(
        run_type="upload_heal",
        raw_transactions=body.raw_transactions,
        max_retries=body.max_retries,
    )
    return ApiResponse(
        success=True,
        data=HealResponse(
            run_id=final_state["run_id"],
            cleaned_transactions=final_state.get("cleaned_transactions", []),
            ambiguous_transactions=final_state.get("ambiguous_transactions", []),
            duplicate_transactions=final_state.get("duplicate_transactions", []),
            pending_actions=final_state.get("pending_actions", []),
            retry_count=int(final_state.get("retry_count", 0)),
            model_used=final_state.get("model_used", orchestrator.llm.primary_model),
            used_fallback=bool(final_state.get("used_fallback", False)),
            trace_events=final_state.get("trace_events", []),
        ),
        meta=_meta(request),
    )


@router.post("/agent/plan", response_model=ApiResponse[PlanResponse])
async def run_diagnostic_plan(
    body: PlanRequest,
    request: Request,
    user: CurrentUser,
    orchestrator: OrchestratorDep,
) -> ApiResponse[PlanResponse]:
    """Run multi-agent diagnostic plan (Business Advisor -> Economist -> Business Advisor HITL)."""
    _check_role(user, ANALYSIS_ALLOWED_ROLES)
    final_state = await orchestrator.run(
        run_type="diagnostic_plan",
        instruction=body.instruction,
        historical_transactions=body.transactions or [],
    )
    return ApiResponse(
        success=True,
        data=PlanResponse(
            run_id=final_state["run_id"],
            subtasks=final_state.get("subtasks", []),
            analytics=final_state.get("analytics", {}),
            causal_summary=final_state.get("causal_summary", ""),
            recommendations=final_state.get("recommendations", []),
            pending_actions=final_state.get("pending_actions", []),
            model_used=final_state.get("model_used", orchestrator.llm.primary_model),
            used_fallback=bool(final_state.get("used_fallback", False)),
            trace_events=final_state.get("trace_events", []),
        ),
        meta=_meta(request),
    )


@router.post("/agent/what-if", response_model=ApiResponse[WhatIfResponse])
async def run_what_if(
    body: WhatIfRequest,
    request: Request,
    user: CurrentUser,
    orchestrator: OrchestratorDep,
) -> ApiResponse[WhatIfResponse]:
    """Run What-If simulation in the AST-validated restricted Python sandbox (5s timeout)."""
    _check_role(user, ANALYSIS_ALLOWED_ROLES)
    final_state = await orchestrator.run(
        run_type="what_if",
        instruction=body.instruction,
        historical_transactions=body.transactions or [],
        what_if_params={
            "baseline_income": body.baseline_income,
            "baseline_expense": body.baseline_expense,
            "price_change_pct": body.price_change_pct,
            "volume_change_pct": body.volume_change_pct,
            "expense_change_pct": body.expense_change_pct,
            "custom_code": body.custom_code,
            "stage_as_pending_action": body.stage_as_pending_action,
        },
    )
    if final_state.get("error"):
        raise BadRequest(str(final_state["error"]))

    return ApiResponse(
        success=True,
        data=WhatIfResponse(
            run_id=final_state["run_id"],
            what_if_result=final_state.get("what_if_result", {}),
            pending_actions=final_state.get("pending_actions", []),
            model_used=final_state.get("model_used", orchestrator.llm.primary_model),
            used_fallback=bool(final_state.get("used_fallback", False)),
            trace_events=final_state.get("trace_events", []),
        ),
        meta=_meta(request),
    )


@router.post("/episodic-memory/rules", response_model=ApiResponse[EpisodicMemoryRuleResponse])
async def save_episodic_memory_rule(
    body: EpisodicMemoryRuleRequest,
    request: Request,
    user: CurrentUser,
    orchestrator: OrchestratorDep,
) -> ApiResponse[EpisodicMemoryRuleResponse]:
    """Save a confirmed user category rule into `episodic_memory` (owner/ops_manager)."""
    _check_role(user, APPROVAL_ALLOWED_ROLES)
    rule = await orchestrator.db_tools.save_confirmed_rule(
        keyword=body.keyword,
        assigned_category=body.assigned_category,
        created_by=user.user_id,
        default_account_code=body.default_account_code,
        rule_description=body.rule_description,
        source_action_id=body.source_action_id,
    )
    return ApiResponse(
        success=True,
        data=EpisodicMemoryRuleResponse(
            id=str(rule["id"]),
            keyword=str(rule["keyword"]),
            assigned_category=str(rule["assigned_category"]),
            rule_description=rule.get("rule_description"),
            source_action_id=str(rule["source_action_id"]) if rule.get("source_action_id") else None,
            created_by=str(rule["created_by"]) if rule.get("created_by") else None,
            created_at=str(rule["created_at"]) if rule.get("created_at") else None,
        ),
        meta=_meta(request),
    )


@router.get("/agent/runs/{run_id}/stream")
async def stream_agent_trace(
    run_id: str,
    request: Request,
    token: Annotated[str | None, Query()] = None,
) -> StreamingResponse:
    """Server-Sent Events (SSE) endpoint streaming Glass-Box reasoning trace events.

    Accepts either `Authorization: Bearer <jwt>` or `?token=<jwt>` for browser EventSource.
    Never leaks API keys, DB credentials, or raw system prompts.
    """
    creds = await bearer_scheme(request)
    raw_token = creds.credentials if creds and creds.scheme.lower() == "bearer" else token
    if not raw_token:
        raise Unauthorized("Authorization: Bearer <token> header or token query parameter is required")
    verifier: TokenVerifier = request.app.state.verifier
    verifier.verify(raw_token)

    trace_broker: TraceBroker = request.app.state.trace_broker
    if not trace_broker.has_run(run_id):
        raise NotFound(f"Agent run '{run_id}' not found")

    async def event_generator() -> AsyncIterator[str]:
        async for event in trace_broker.subscribe(run_id):
            payload = json.dumps(event.model_dump(), ensure_ascii=False)
            yield f"id: {event.seq}\nevent: {event.event_type}\ndata: {payload}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
