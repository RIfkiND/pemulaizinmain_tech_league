"""Workspace & email-based invitation schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.features.auth.schemas import RoleCode, WorkspaceSummaryOut

InvitableRoleCode = Literal["owner", "ops_manager", "finance_staff", "field_staff"]
InvitationStatus = Literal["PENDING", "ACCEPTED", "REVOKED", "EXPIRED"]


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    business_type: str | None = Field(default=None, max_length=120)
    currency_code: str = Field(default="IDR", min_length=3, max_length=10)


class WorkspaceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    business_type: str | None = Field(default=None, max_length=120)


class WorkspaceCreateResponse(BaseModel):
    workspace: WorkspaceSummaryOut
    role: RoleCode = "owner"


class WorkspaceMemberOut(BaseModel):
    user_id: UUID
    email: str
    full_name: str
    role_code: RoleCode
    assigned_at: datetime


class MemberRoleUpdateRequest(BaseModel):
    role_code: RoleCode


class WorkspaceInvitationCreateRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    role_code: InvitableRoleCode


class WorkspaceInvitationOut(BaseModel):
    id: UUID
    workspace_id: UUID
    workspace_name: str
    email: str
    role_code: RoleCode
    status: InvitationStatus
    invited_by: UUID
    accepted_by: UUID | None = None
    accepted_at: datetime | None = None
    expires_at: datetime
    created_at: datetime
    updated_at: datetime
    login_url: str | None = None


class InvitationDecisionResponse(BaseModel):
    invitation_id: UUID
    status: InvitationStatus
    role: RoleCode | None = None
    workspace: WorkspaceSummaryOut | None = None
