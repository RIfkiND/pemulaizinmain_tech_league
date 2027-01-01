"""PERLICA Supabase JWT verification and RBAC authentication feature package."""

from app.features.auth.dependencies import (
    AuthenticatedUserDep,
    AuthServiceDep,
    get_auth_service,
    get_current_user,
    require_roles,
)
from app.features.auth.jwt import CurrentUser, Principal, TokenVerifier, current_principal
from app.features.auth.router import router
from app.features.auth.schemas import (
    AuthenticatedUser,
    PermissionsSummary,
    RoleCode,
    UserProfileOut,
)

__all__ = [
    "AuthServiceDep",
    "AuthenticatedUser",
    "AuthenticatedUserDep",
    "CurrentUser",
    "PermissionsSummary",
    "Principal",
    "RoleCode",
    "TokenVerifier",
    "UserProfileOut",
    "current_principal",
    "get_auth_service",
    "get_current_user",
    "require_roles",
    "router",
]
