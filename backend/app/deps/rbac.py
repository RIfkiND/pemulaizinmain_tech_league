"""FastAPI RBAC dependencies re-exported under app.deps."""

from app.features.auth.dependencies import (
    AuthenticatedUserDep,
    AuthServiceDep,
    get_auth_service,
    get_current_user,
    require_roles,
)

__all__ = [
    "AuthServiceDep",
    "AuthenticatedUserDep",
    "get_auth_service",
    "get_current_user",
    "require_roles",
]
