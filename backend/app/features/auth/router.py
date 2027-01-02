"""FastAPI router for PERLICA Supabase OAuth and RBAC profile retrieval."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from app.errors import BadRequest
from app.features.auth.dependencies import AuthServiceDep
from app.features.auth.jwt import CurrentUser, TokenVerifier
from app.features.auth.schemas import OAuthCallbackOut, OAuthStartOut, UserProfileOut
from app.features.workspace.router import WorkspaceRepoDep
from app.schemas import ApiResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class OAuthCallbackQuery(BaseModel):
    code: str | None = Field(default=None, min_length=1)
    state: str | None = None
    error: str | None = None


def _meta(request: Request) -> dict[str, str]:
    rid = getattr(request.state, "request_id", None)
    return {"request_id": rid} if rid else {}


@router.get("/oauth/{provider}", response_model=ApiResponse[OAuthStartOut])
async def start_oauth(
    provider: str,
    request: Request,
    service: AuthServiceDep,
) -> ApiResponse[OAuthStartOut]:
    """Start Supabase OAuth flow and return authorization URL with signed state."""
    authorization_url, state = service.authorization_url(provider)
    return ApiResponse(
        success=True,
        data=OAuthStartOut(authorization_url=authorization_url, state=state),
        meta=_meta(request),
    )


@router.get("/callback", response_model=ApiResponse[OAuthCallbackOut])
async def oauth_callback(
    query: Annotated[OAuthCallbackQuery, Query()],
    request: Request,
    service: AuthServiceDep,
) -> ApiResponse[OAuthCallbackOut]:
    """Exchange OAuth authorization code via Supabase Auth, verify JWT, and sync profile."""
    if query.error:
        raise BadRequest(f"OAuth rejected by provider: {query.error}")
    if query.code is None:
        raise BadRequest("OAuth authorization code is missing")
    verifier: TokenVerifier = request.app.state.verifier
    result = await service.exchange_code(query.code, query.state, verifier)
    return ApiResponse(
        success=True,
        data=result,
        meta=_meta(request),
    )


@router.get("/me", response_model=ApiResponse[UserProfileOut])
async def get_auth_me(
    request: Request,
    principal: CurrentUser,
    service: AuthServiceDep,
    workspace_repo: WorkspaceRepoDep,
) -> ApiResponse[UserProfileOut]:
    """Return authenticated user profile, workspace status, pending invites, and RBAC permissions."""
    profile = await service.current_profile(principal, workspace_repo=workspace_repo)
    return ApiResponse(
        success=True,
        data=profile,
        meta=_meta(request),
    )
