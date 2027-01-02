"""Shared pytest fixtures for PERLICA backend unit and RBAC tests."""

from __future__ import annotations

import time
import uuid
from collections.abc import AsyncIterator, Callable
from typing import Annotated, Any

import httpx
import jwt
import pytest
from fastapi import Depends, FastAPI
from pydantic import SecretStr

from app.config import Settings
from app.deps.rbac import require_roles
from app.features.auth import AuthenticatedUser, RoleCode
from app.features.auth import router as auth_router
from app.features.auth.repository import InMemoryAuthRepository
from app.main import create_app

PHASE2_TEST_JWT_SECRET = "perlica-phase2-unit-test-jwt-secret-32chars!!"

UploadGuardDep = Annotated[
    AuthenticatedUser,
    Depends(require_roles("owner", "ops_manager", "finance_staff", "field_staff")),
]
LedgerGuardDep = Annotated[
    AuthenticatedUser,
    Depends(require_roles("owner", "ops_manager", "finance_staff")),
]
ApproveGuardDep = Annotated[
    AuthenticatedUser,
    Depends(require_roles("owner", "ops_manager")),
]
OwnerOnlyGuardDep = Annotated[
    AuthenticatedUser,
    Depends(require_roles("owner")),
]


@pytest.fixture
def auth_jwt_secret() -> str:
    return PHASE2_TEST_JWT_SECRET


@pytest.fixture
def auth_settings(auth_jwt_secret: str) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        log_format="console",
        supabase_jwt_secret=SecretStr(auth_jwt_secret),
        supabase_jwt_audience="authenticated",
    )


@pytest.fixture
def make_jwt_token(auth_jwt_secret: str) -> Callable[..., str]:
    """Mint signed HS256 test tokens with customizable claims, secret, and expiry."""

    def _mint(
        *,
        sub: str | None = None,
        email: str = "demo@berkahjaya.id",
        full_name: str = "Demo User",
        app_role: str | None = "field_staff",
        supabase_role: str | None = "authenticated",
        aud: str = "authenticated",
        exp_offset_seconds: int = 3600,
        secret: str | None = None,
        extra_claims: dict[str, Any] | None = None,
    ) -> str:
        now = int(time.time())
        payload: dict[str, Any] = {
            "sub": sub if sub is not None else str(uuid.uuid4()),
            "email": email,
            "full_name": full_name,
            "aud": aud,
            "iat": now,
            "exp": now + exp_offset_seconds,
        }
        if supabase_role is not None:
            payload["role"] = supabase_role
        if app_role is not None:
            payload["app_role"] = app_role
        if extra_claims:
            payload.update(extra_claims)
        return jwt.encode(payload, secret or auth_jwt_secret, algorithm="HS256")

    return _mint


@pytest.fixture
def in_memory_auth_repo() -> InMemoryAuthRepository:
    return InMemoryAuthRepository()


@pytest.fixture
def rbac_app(
    auth_settings: Settings,
    in_memory_auth_repo: InMemoryAuthRepository,
) -> FastAPI:
    """Create FastAPI app with auth router and representative RBAC-guarded probe routes."""
    application = create_app(auth_settings)
    application.state.auth_repo = in_memory_auth_repo

    existing_paths = {getattr(route, "path", None) for route in application.routes}
    if "/api/v1/auth/me" not in existing_paths:
        application.include_router(auth_router)

    @application.get("/api/v1/_rbac_probe/upload")
    async def probe_upload(user: UploadGuardDep) -> dict[str, Any]:
        return {"ok": True, "user_id": str(user.user_id), "roles": user.roles}

    @application.get("/api/v1/_rbac_probe/ledger")
    async def probe_ledger(user: LedgerGuardDep) -> dict[str, Any]:
        return {"ok": True, "primary_role": user.primary_role}

    @application.get("/api/v1/_rbac_probe/approve")
    async def probe_approve(user: ApproveGuardDep) -> dict[str, Any]:
        return {"ok": True, "can_approve": user.permissions.can_approve}

    @application.get("/api/v1/_rbac_probe/owner-only")
    async def probe_owner_only(user: OwnerOnlyGuardDep) -> dict[str, Any]:
        return {"ok": True, "primary_role": user.primary_role}

    return application


@pytest.fixture
async def rbac_client(rbac_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=rbac_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


def role_expected_permissions(role: RoleCode) -> dict[str, bool]:
    """Expected PermissionsSummary booleans per PERLICA RBAC specification."""
    return {
        "can_upload": role in {"owner", "ops_manager", "finance_staff", "field_staff"},
        "can_view_ledger": role in {"owner", "ops_manager", "finance_staff"},
        "can_run_agents": role in {"owner", "ops_manager", "finance_staff"},
        "can_approve": role in {"owner", "ops_manager"},
        "can_manage_team": role in {"owner", "ops_manager"},
        "can_manage_ai_providers": role == "owner",
    }
