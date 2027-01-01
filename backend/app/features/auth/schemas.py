"""Pydantic v2 schemas for PERLICA authentication and Role-Based Access Control (RBAC)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

RoleCode = Literal["owner", "ops_manager", "finance_staff", "field_staff"]

ROLE_PRIORITY: tuple[RoleCode, ...] = (
    "owner",
    "ops_manager",
    "finance_staff",
    "field_staff",
)
VALID_ROLE_CODES: frozenset[str] = frozenset(ROLE_PRIORITY)

LEDGER_READ_ROLES: frozenset[RoleCode] = frozenset({"owner", "ops_manager", "finance_staff"})
AGENT_ANALYSIS_ROLES: frozenset[RoleCode] = frozenset({"owner", "ops_manager", "finance_staff"})
APPROVAL_ROLES: frozenset[RoleCode] = frozenset({"owner", "ops_manager"})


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

    @classmethod
    def from_roles(cls, roles: Sequence[RoleCode]) -> PermissionsSummary:
        role_set = set(roles)
        return cls(
            can_upload=bool(role_set),
            can_view_ledger=bool(role_set & LEDGER_READ_ROLES),
            can_run_agents=bool(role_set & AGENT_ANALYSIS_ROLES),
            can_approve=bool(role_set & APPROVAL_ROLES),
        )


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
    primary_role: RoleCode | None = None
    roles: list[RoleCode]
    permissions: PermissionsSummary
    created_at: datetime
    updated_at: datetime
