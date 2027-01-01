"""FastAPI dependency providers for application state and RBAC."""

from app.deps.providers import db, settings
from app.deps.rbac import (
    AuthenticatedUserDep,
    AuthServiceDep,
    get_auth_service,
    get_current_user,
    require_roles,
)

__all__ = [
    "AuthServiceDep",
    "AuthenticatedUserDep",
    "db",
    "get_auth_service",
    "get_current_user",
    "require_roles",
    "settings",
]
