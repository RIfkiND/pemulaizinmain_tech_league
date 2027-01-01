"""Persistence adapters for PERLICA user profiles and RBAC role assignments."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol, cast
from uuid import UUID

from app.config import Database
from app.features.auth.schemas import (
    VALID_ROLE_CODES,
    RoleCode,
    sort_roles,
)


@dataclass(frozen=True, slots=True)
class StoredUserRecord:
    user_id: UUID
    email: str
    full_name: str
    roles: list[RoleCode]
    created_at: datetime
    updated_at: datetime


def _extract_email(user_id: UUID, claims: dict[str, Any]) -> str:
    raw = str(claims.get("email") or "").strip()
    if raw:
        return raw[:150]
    return f"{user_id}@perlica.local"[:150]


def _extract_full_name(email: str, claims: dict[str, Any]) -> str:
    meta = claims.get("user_metadata") or claims.get("raw_user_meta_data") or {}
    if not isinstance(meta, dict):
        meta = {}
    candidate = (
        claims.get("full_name")
        or meta.get("full_name")
        or meta.get("name")
        or email.split("@", 1)[0]
        or "PERLICA User"
    )
    cleaned = str(candidate).strip() or "PERLICA User"
    return cleaned[:100]


def _extract_claim_roles(claims: dict[str, Any]) -> list[RoleCode]:
    """Extract valid PERLICA RoleCode values from JWT claims for offline/test fallback."""
    found: list[RoleCode] = []
    raw_roles = claims.get("roles")
    if isinstance(raw_roles, list):
        for item in raw_roles:
            val = str(item).strip().lower()
            if val in VALID_ROLE_CODES:
                found.append(cast(RoleCode, val))

    for key in ("app_role", "user_role"):
        single = claims.get(key)
        if single is not None:
            val = str(single).strip().lower()
            if val in VALID_ROLE_CODES:
                found.append(cast(RoleCode, val))

    return sort_roles(found) if found else ["field_staff"]


class AuthRepository(Protocol):
    async def get_or_sync_user(
        self,
        user_id: UUID,
        claims: dict[str, Any],
    ) -> StoredUserRecord: ...


class PostgresAuthRepository:
    """PostgreSQL persistence adapter querying public.users and public.user_roles."""

    def __init__(self, database: Database) -> None:
        self._db = database

    async def get_or_sync_user(
        self,
        user_id: UUID,
        claims: dict[str, Any],
    ) -> StoredUserRecord:
        async with self._db.user_tx(claims) as conn:
            user_row = await conn.fetchrow(
                """
                SELECT id, full_name, email, created_at, updated_at
                FROM public.users
                WHERE id = $1
                """,
                user_id,
            )
            role_rows = await conn.fetch(
                """
                SELECT role_code
                FROM public.user_roles
                WHERE user_id = $1
                ORDER BY role_code
                """,
                user_id,
            )

        roles = [
            cast(RoleCode, r["role_code"])
            for r in role_rows
            if r["role_code"] in VALID_ROLE_CODES
        ]

        if user_row is not None and roles:
            return StoredUserRecord(
                user_id=user_row["id"],
                email=user_row["email"],
                full_name=user_row["full_name"],
                roles=sort_roles(roles),
                created_at=user_row["created_at"],
                updated_at=user_row["updated_at"],
            )

        # Idempotent fallback sync when auth trigger has not run yet
        email = _extract_email(user_id, claims)
        full_name = _extract_full_name(email, claims)

        async with self._db.service_tx() as conn:
            synced_row = await conn.fetchrow(
                """
                INSERT INTO public.users (id, full_name, email)
                VALUES ($1, $2, $3)
                ON CONFLICT (id) DO UPDATE SET
                  full_name = CASE
                    WHEN btrim(public.users.full_name) = '' THEN EXCLUDED.full_name
                    ELSE public.users.full_name
                  END,
                  email = EXCLUDED.email,
                  updated_at = now()
                RETURNING id, full_name, email, created_at, updated_at
                """,
                user_id,
                full_name,
                email,
            )
            await conn.execute(
                """
                INSERT INTO public.user_roles (user_id, role_code)
                VALUES ($1, 'field_staff')
                ON CONFLICT (user_id, role_code) DO NOTHING
                """,
                user_id,
            )
            synced_role_rows = await conn.fetch(
                """
                SELECT role_code
                FROM public.user_roles
                WHERE user_id = $1
                ORDER BY role_code
                """,
                user_id,
            )

        if synced_row is None:
            raise RuntimeError("Failed to synchronize user profile in public.users")

        synced_roles = [
            cast(RoleCode, r["role_code"])
            for r in synced_role_rows
            if r["role_code"] in VALID_ROLE_CODES
        ]
        return StoredUserRecord(
            user_id=synced_row["id"],
            email=synced_row["email"],
            full_name=synced_row["full_name"],
            roles=sort_roles(synced_roles),
            created_at=synced_row["created_at"],
            updated_at=synced_row["updated_at"],
        )


class InMemoryAuthRepository:
    """In-memory repository used when PostgreSQL pool is not connected (unit tests)."""

    def __init__(self) -> None:
        self._records: dict[UUID, StoredUserRecord] = {}

    def seed_user(
        self,
        *,
        user_id: UUID,
        email: str,
        full_name: str,
        roles: list[RoleCode],
    ) -> StoredUserRecord:
        now = datetime.now(UTC)
        record = StoredUserRecord(
            user_id=user_id,
            email=email[:150],
            full_name=full_name[:100],
            roles=sort_roles(roles),
            created_at=now,
            updated_at=now,
        )
        self._records[user_id] = record
        return record

    async def get_or_sync_user(
        self,
        user_id: UUID,
        claims: dict[str, Any],
    ) -> StoredUserRecord:
        existing = self._records.get(user_id)
        if existing is not None:
            return existing

        now = datetime.now(UTC)
        email = _extract_email(user_id, claims)
        full_name = _extract_full_name(email, claims)
        roles = _extract_claim_roles(claims)
        record = StoredUserRecord(
            user_id=user_id,
            email=email,
            full_name=full_name,
            roles=roles,
            created_at=now,
            updated_at=now,
        )
        self._records[user_id] = record
        return record
