"""FastAPI routes for PERLICA single-workspace onboarding, members & email invitations."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status

from app.config import Database, Settings
from app.errors import BadRequest, NotFound, PolicyDenied
from app.features.auth.dependencies import (
    AuthenticatedUserDep,
    get_auth_service,
    require_roles,
)
from app.features.auth.schemas import AuthenticatedUser, WorkspaceSummaryOut
from app.features.workspace.repository import (
    InMemoryWorkspaceRepository,
    PostgresWorkspaceRepository,
    WorkspaceRepository,
)
from app.features.workspace.schemas import (
    InvitationDecisionResponse,
    MemberRoleUpdateRequest,
    WorkspaceCreateRequest,
    WorkspaceCreateResponse,
    WorkspaceInvitationCreateRequest,
    WorkspaceInvitationOut,
    WorkspaceMemberOut,
    WorkspaceUpdateRequest,
)
from app.schemas import ApiResponse

router = APIRouter(prefix="/api/v1/workspace", tags=["workspace"])

OwnerOnlyDep = Annotated[AuthenticatedUser, Depends(require_roles("owner"))]
TeamManagerDep = Annotated[AuthenticatedUser, Depends(require_roles("owner", "ops_manager"))]


def get_workspace_repo(request: Request) -> WorkspaceRepository:
    override: WorkspaceRepository | None = getattr(request.app.state, "workspace_repo", None)
    if override is not None:
        return override

    db: Database | None = getattr(request.app.state, "db", None)
    if db is not None and db.pool is not None:
        return PostgresWorkspaceRepository(db)

    fallback: InMemoryWorkspaceRepository | None = getattr(
        request.app.state,
        "_in_memory_workspace_repo",
        None,
    )
    if fallback is None:
        auth_service = get_auth_service(request)
        fallback = InMemoryWorkspaceRepository(auth_repo=auth_service.repository)
        request.app.state._in_memory_workspace_repo = fallback
    return fallback


WorkspaceRepoDep = Annotated[WorkspaceRepository, Depends(get_workspace_repo)]


def _meta(request: Request) -> dict[str, str]:
    rid = getattr(request.state, "request_id", None)
    return {"request_id": rid} if rid else {}


def _require_verified_jwt_email(user: AuthenticatedUser) -> str:
    claims = user.claims
    raw_email = str(claims.get("email") or "").strip().lower()
    if not raw_email or "@" not in raw_email:
        raise BadRequest("Verified email address is required in authentication token")
    if claims.get("email_verified") is False:
        raise PolicyDenied("Your OAuth email address must be verified before accepting invitations")
    meta = claims.get("user_metadata")
    if isinstance(meta, dict) and meta.get("email_verified") is False:
        raise PolicyDenied("Your OAuth email address must be verified before accepting invitations")
    return raw_email


def _login_url_hint(settings: Settings) -> str:
    origin = settings.cors_list[0] if settings.cors_list else "http://localhost:5173"
    return f"{origin.rstrip('/')}/login"


@router.post(
    "",
    response_model=ApiResponse[WorkspaceCreateResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_workspace(
    body: WorkspaceCreateRequest,
    request: Request,
    user: AuthenticatedUserDep,
    repo: WorkspaceRepoDep,
) -> ApiResponse[WorkspaceCreateResponse]:
    """Create the initial single business workspace and atomically promote creator to 'owner'."""
    workspace = await repo.create_initial_workspace(
        user_id=user.user_id,
        name=body.name,
        business_type=body.business_type,
        currency_code=body.currency_code,
    )
    return ApiResponse(
        success=True,
        data=WorkspaceCreateResponse(workspace=workspace, role="owner"),
        meta=_meta(request),
    )


@router.get("", response_model=ApiResponse[WorkspaceSummaryOut])
async def get_workspace(
    request: Request,
    user: AuthenticatedUserDep,
    repo: WorkspaceRepoDep,
) -> ApiResponse[WorkspaceSummaryOut]:
    """Return current single-business workspace metadata."""
    workspace = await repo.get_workspace()
    if workspace is None:
        raise NotFound("Workspace has not been created yet")
    return ApiResponse(success=True, data=workspace, meta=_meta(request))


@router.patch("", response_model=ApiResponse[WorkspaceSummaryOut])
async def update_workspace(
    body: WorkspaceUpdateRequest,
    request: Request,
    user: OwnerOnlyDep,
    repo: WorkspaceRepoDep,
) -> ApiResponse[WorkspaceSummaryOut]:
    """Update workspace name or business type (owner only)."""
    updated = await repo.update_workspace(
        actor_id=user.user_id,
        name=body.name,
        business_type=body.business_type,
    )
    return ApiResponse(success=True, data=updated, meta=_meta(request))


@router.get("/members", response_model=ApiResponse[list[WorkspaceMemberOut]])
async def list_workspace_members(
    request: Request,
    user: TeamManagerDep,
    repo: WorkspaceRepoDep,
) -> ApiResponse[list[WorkspaceMemberOut]]:
    """List workspace members and their active role_code (owner, ops_manager)."""
    members = await repo.list_members()
    return ApiResponse(success=True, data=members, meta=_meta(request))


@router.patch(
    "/members/{user_id}/role",
    response_model=ApiResponse[WorkspaceMemberOut],
)
async def update_workspace_member_role(
    user_id: UUID,
    body: MemberRoleUpdateRequest,
    request: Request,
    actor: OwnerOnlyDep,
    repo: WorkspaceRepoDep,
) -> ApiResponse[WorkspaceMemberOut]:
    """Replace target member's role in public.user_roles (owner only; blocks demoting last owner)."""
    updated = await repo.update_member_role(
        actor_id=actor.user_id,
        target_user_id=user_id,
        new_role=body.role_code,
    )
    return ApiResponse(success=True, data=updated, meta=_meta(request))


@router.get("/invitations", response_model=ApiResponse[list[WorkspaceInvitationOut]])
async def list_workspace_invitations(
    request: Request,
    user: TeamManagerDep,
    repo: WorkspaceRepoDep,
) -> ApiResponse[list[WorkspaceInvitationOut]]:
    """List workspace invitations (owner, ops_manager)."""
    settings: Settings = request.app.state.settings
    login_url = _login_url_hint(settings)
    items = await repo.list_invitations()
    enriched = [item.model_copy(update={"login_url": login_url}) for item in items]
    return ApiResponse(success=True, data=enriched, meta=_meta(request))


@router.post(
    "/invitations",
    response_model=ApiResponse[WorkspaceInvitationOut],
    status_code=status.HTTP_201_CREATED,
)
async def create_workspace_invitation(
    body: WorkspaceInvitationCreateRequest,
    request: Request,
    actor: TeamManagerDep,
    repo: WorkspaceRepoDep,
) -> ApiResponse[WorkspaceInvitationOut]:
    """Create email invitation (owner: any non-'user' role; ops_manager: non-'owner' roles only)."""
    if body.role_code == "owner" and not actor.has_any_role("owner"):
        raise PolicyDenied("Operations Managers cannot invite users with the 'owner' role")

    created = await repo.create_invitation(
        invited_by=actor.user_id,
        email=body.email,
        role_code=body.role_code,
    )
    settings: Settings = request.app.state.settings
    created = created.model_copy(update={"login_url": _login_url_hint(settings)})
    return ApiResponse(success=True, data=created, meta=_meta(request))


@router.delete(
    "/invitations/{invitation_id}",
    response_model=ApiResponse[InvitationDecisionResponse],
)
async def revoke_workspace_invitation(
    invitation_id: UUID,
    request: Request,
    actor: TeamManagerDep,
    repo: WorkspaceRepoDep,
) -> ApiResponse[InvitationDecisionResponse]:
    """Revoke a PENDING invitation (owner, or ops_manager for non-owner invites)."""
    revoked = await repo.revoke_invitation(
        invitation_id=invitation_id,
        actor_id=actor.user_id,
        actor_roles=actor.roles,
    )
    return ApiResponse(
        success=True,
        data=InvitationDecisionResponse(
            invitation_id=revoked.id,
            status=revoked.status,
            role=revoked.role_code,
        ),
        meta=_meta(request),
    )


@router.post(
    "/invitations/{invitation_id}/accept",
    response_model=ApiResponse[InvitationDecisionResponse],
)
async def accept_workspace_invitation(
    invitation_id: UUID,
    request: Request,
    user: AuthenticatedUserDep,
    repo: WorkspaceRepoDep,
) -> ApiResponse[InvitationDecisionResponse]:
    """Accept a PENDING unexpired invitation matching the authenticated user's verified email."""
    verified_email = _require_verified_jwt_email(user)
    accepted, workspace = await repo.accept_invitation(
        invitation_id=invitation_id,
        user_id=user.user_id,
        user_email=verified_email,
    )
    return ApiResponse(
        success=True,
        data=InvitationDecisionResponse(
            invitation_id=accepted.id,
            status=accepted.status,
            role=accepted.role_code,
            workspace=workspace,
        ),
        meta=_meta(request),
    )


@router.post(
    "/invitations/{invitation_id}/decline",
    response_model=ApiResponse[InvitationDecisionResponse],
)
async def decline_workspace_invitation(
    invitation_id: UUID,
    request: Request,
    user: AuthenticatedUserDep,
    repo: WorkspaceRepoDep,
) -> ApiResponse[InvitationDecisionResponse]:
    """Decline a PENDING invitation matching the authenticated user's verified email."""
    verified_email = _require_verified_jwt_email(user)
    declined = await repo.decline_invitation(
        invitation_id=invitation_id,
        user_id=user.user_id,
        user_email=verified_email,
    )
    return ApiResponse(
        success=True,
        data=InvitationDecisionResponse(
            invitation_id=declined.id,
            status=declined.status,
            role=declined.role_code,
        ),
        meta=_meta(request),
    )
