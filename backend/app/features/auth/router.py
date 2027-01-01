"""FastAPI router for PERLICA session verification and RBAC profile retrieval."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.features.auth.dependencies import AuthServiceDep
from app.features.auth.jwt import CurrentUser
from app.features.auth.schemas import UserProfileOut
from app.schemas import ApiResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _meta(request: Request) -> dict[str, str]:
    rid = getattr(request.state, "request_id", None)
    return {"request_id": rid} if rid else {}


@router.get("/me", response_model=ApiResponse[UserProfileOut])
async def get_auth_me(
    request: Request,
    principal: CurrentUser,
    service: AuthServiceDep,
) -> ApiResponse[UserProfileOut]:
    """Return the authenticated user's profile, assigned RBAC roles, and permission flags."""
    profile = await service.current_profile(principal)
    return ApiResponse(
        success=True,
        data=profile,
        meta=_meta(request),
    )
