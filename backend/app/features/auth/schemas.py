"""Pydantic v2 schemas for PERLICA authentication and 5-role RBAC."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

RoleCode = Literal["owner", "ops_manager", "finance_staff", "field_staff", "user"]

ROLE_PRIORITY: tuple[RoleCode, ...] = (
    "owner",
    "ops_manager",
    "finance_staff",
    "field_staff",
    "user",
)
VALID_ROLE_CODES: frozenset[str] = frozenset(ROLE_PRIORITY)
INVITABLE_ROLE_CODES: frozenset[str] = frozenset(
    {"owner", "ops_manager", "finance_staff", "field_staff"}
)

UPLOAD_ROLES: frozenset[RoleCode] = frozenset(
    {"owner", "ops_manager", "finance_staff", "field_staff"}
)
LEDGER_READ_ROLES: frozenset[RoleCode] = frozenset({"owner", "ops_manager", "finance_staff"})
AGENT_ANALYSIS_ROLES: frozenset[RoleCode] = frozenset({"owner", "ops_manager", "finance_staff"})
APPROVAL_ROLES: frozenset[RoleCode] = frozenset({"owner", "ops_manager"})
TEAM_MANAGE_ROLES: frozenset[RoleCode] = frozenset({"owner", "ops_manager"})
AI_PROVIDER_ROLES: frozenset[RoleCode] = frozenset({"owner"})


def sort_roles(roles: Sequence[RoleCode]) -> list[RoleCode]:
    """Deduplicate and order roles from highest privilege to lowest (empty if unassigned)."""
    unique = set(roles)
    return [role for role in ROLE_PRIORITY if role in unique]


class PermissionsSummary(BaseModel):
    """Computed capability flags derived from assigned RBAC roles."""

    can_upload: bool
    can_view_ledger: bool
    can_run_agents: bool
    can_approve: bool
    can_manage_team: bool = False
    can_manage_ai_providers: bool = False

    @classmethod
    def empty(cls) -> PermissionsSummary:
        return cls(
            can_upload=False,
            can_view_ledger=False,
            can_run_agents=False,
            can_approve=False,
            can_manage_team=False,
            can_manage_ai_providers=False,
        )

    @classmethod
    def from_roles(cls, roles: Sequence[RoleCode]) -> PermissionsSummary:
        role_set = set(roles)
        return cls(
            can_upload=bool(role_set & UPLOAD_ROLES),
            can_view_ledger=bool(role_set & LEDGER_READ_ROLES),
            can_run_agents=bool(role_set & AGENT_ANALYSIS_ROLES),
            can_approve=bool(role_set & APPROVAL_ROLES),
            can_manage_team=bool(role_set & TEAM_MANAGE_ROLES),
            can_manage_ai_providers=bool(role_set & AI_PROVIDER_ROLES),
        )


class WorkspaceSummaryOut(BaseModel):
    """Single-business workspace summary returned in /auth/me and /workspace."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    business_type: str | None = None
    currency_code: str = "IDR"
    created_at: datetime
    updated_at: datetime


class PendingInvitationOut(BaseModel):
    """Pending workspace invitation summary for the signed-in user's verified email."""

    id: UUID
    workspace_id: UUID
    workspace_name: str
    email: str
    role_code: RoleCode
    status: str
    expires_at: datetime
    created_at: datetime


class AuthenticatedUser(BaseModel):
    """Verified user context resolved from Supabase JWT and application RBAC."""

    user_id: UUID
    email: str
    full_name: str = Field(max_length=100)
    roles: list[RoleCode]
    permissions: PermissionsSummary
    claims: dict[str, Any] = Field(default_factory=dict)

    @property
    def primary_role(self) -> RoleCode | None:
        ordered = sort_roles(self.roles)
        return ordered[0] if ordered else None

    def has_any_role(self, *allowed: RoleCode) -> bool:
        allowed_set = set(allowed)
        return any(role in allowed_set for role in self.roles)


class UserProfileOut(BaseModel):
    """Serialized user profile returned by GET /api/v1/auth/me."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str = Field(max_length=100)
    role: RoleCode | None = None
    primary_role: RoleCode | None = None
    roles: list[RoleCode]
    permissions: PermissionsSummary
    workspace: WorkspaceSummaryOut | None = None
    needs_workspace_setup: bool = False
    can_create_workspace: bool = False
    pending_invitations: list[PendingInvitationOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class OAuthStartOut(BaseModel):
    """Response payload for GET /api/v1/auth/oauth/{provider}."""

    authorization_url: str
    state: str


class OAuthCallbackOut(BaseModel):
    """Response payload for GET /api/v1/auth/callback."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int | None = None
    user: UserProfileOut


class SupabaseOAuthUser(BaseModel):
    """User object returned by Supabase Auth /auth/v1/token."""

    id: UUID
    email: str | None = None
    user_metadata: dict[str, Any] = Field(default_factory=dict)
    raw_user_meta_data: dict[str, Any] = Field(default_factory=dict)

    @property
    def metadata(self) -> dict[str, Any]:
        return self.user_metadata or self.raw_user_meta_data


class SupabaseTokenResponse(BaseModel):
    """Token exchange payload returned by Supabase Auth /auth/v1/token."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int | None = None
    user: SupabaseOAuthUser
