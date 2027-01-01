"""FastAPI RBAC dependencies for PERLICA routes."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request

from app.config import Database, Settings
from app.errors import PolicyDenied
from app.features.auth.jwt import CurrentUser
from app.features.auth.repository import AuthRepository, InMemoryAuthRepository
from app.features.auth.schemas import VALID_ROLE_CODES, AuthenticatedUser, RoleCode
from app.features.auth.service import AuthService


def get_auth_service(request: Request) -> AuthService:
    """Build AuthService backed by PostgreSQL pool when connected, else a shared in-memory repo."""
    settings: Settings = request.app.state.settings
    database: Database | None = getattr(request.app.state, "db", None)

    override_repo: AuthRepository | None = getattr(request.app.state, "auth_repo", None)
    if override_repo is not None:
        return AuthService(database, settings, repository=override_repo)

    if database is not None and database.pool is not None:
        return AuthService(database, settings)

    fallback_repo: InMemoryAuthRepository | None = getattr(
        request.app.state,
        "_in_memory_auth_repo",
        None,
    )
    if fallback_repo is None:
        fallback_repo = InMemoryAuthRepository()
        request.app.state._in_memory_auth_repo = fallback_repo
    return AuthService(database, settings, repository=fallback_repo)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_user(
    principal: CurrentUser,
    service: AuthServiceDep,
) -> AuthenticatedUser:
    """Verify Bearer JWT and resolve the authenticated user's roles and permissions."""
    return await service.resolve_user(principal)


AuthenticatedUserDep = Annotated[AuthenticatedUser, Depends(get_current_user)]


def require_roles(
    *allowed: RoleCode,
) -> Callable[[AuthenticatedUser], Awaitable[AuthenticatedUser]]:
    """Create a FastAPI dependency requiring at least one of the specified RBAC roles."""
    if not allowed:
        raise ValueError("require_roles() requires at least one RoleCode")
    invalid = [role for role in allowed if role not in VALID_ROLE_CODES]
    if invalid:
        raise ValueError(f"Unknown RoleCode values: {invalid}")

    allowed_tuple: tuple[RoleCode, ...] = tuple(allowed)

    async def _enforce_role(
        user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    ) -> AuthenticatedUser:
        if not user.has_any_role(*allowed_tuple):
            required_list = ", ".join(allowed_tuple)
            raise PolicyDenied(
                f"Insufficient role permissions. Required one of: [{required_list}]"
            )
        return user

    return _enforce_role
