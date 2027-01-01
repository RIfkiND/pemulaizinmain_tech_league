"""Authentication and RBAC resolution service for PERLICA."""

from __future__ import annotations

from app.config import Database, Settings
from app.features.auth.jwt import Principal
from app.features.auth.repository import (
    AuthRepository,
    InMemoryAuthRepository,
    PostgresAuthRepository,
    StoredUserRecord,
)
from app.features.auth.schemas import (
    AuthenticatedUser,
    PermissionsSummary,
    UserProfileOut,
)


class AuthService:
    """Resolves verified JWT principals into RBAC-aware user profiles."""

    def __init__(
        self,
        database: Database | None,
        settings: Settings,
        repository: AuthRepository | None = None,
    ) -> None:
        self.database = database
        self.settings = settings
        if repository is not None:
            self.repository = repository
        elif database is not None and database.pool is not None:
            self.repository = PostgresAuthRepository(database)
        else:
            self.repository = InMemoryAuthRepository()

    async def resolve_user(self, principal: Principal) -> AuthenticatedUser:
        record = await self.repository.get_or_sync_user(principal.user_id, principal.claims)
        permissions = PermissionsSummary.from_roles(record.roles)
        return AuthenticatedUser(
            user_id=record.user_id,
            email=record.email,
            full_name=record.full_name,
            roles=record.roles,
            permissions=permissions,
            claims=principal.claims,
        )

    async def current_profile(self, principal: Principal) -> UserProfileOut:
        record: StoredUserRecord = await self.repository.get_or_sync_user(
            principal.user_id,
            principal.claims,
        )
        permissions = PermissionsSummary.from_roles(record.roles)
        return UserProfileOut(
            id=record.user_id,
            email=record.email,
            full_name=record.full_name,
            primary_role=record.roles[0] if record.roles else None,
            roles=record.roles,
            permissions=permissions,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
