"""Persistence adapters for PERLICA single-workspace onboarding & invitations."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

import asyncpg

from app.config import Database
from app.errors import BadRequest, Conflict, NotFound, PolicyDenied
from app.features.auth.repository import AuthRepository, InMemoryAuthRepository
from app.features.auth.schemas import PendingInvitationOut, RoleCode, WorkspaceSummaryOut
from app.features.workspace.schemas import (
    InvitationStatus,
    WorkspaceInvitationOut,
    WorkspaceMemberOut,
)


def normalize_email(raw: str) -> str:
    return raw.strip().lower()


class WorkspaceRepository(Protocol):
    async def get_workspace(self) -> WorkspaceSummaryOut | None: ...

    async def create_initial_workspace(
        self,
        *,
        user_id: UUID,
        name: str,
        business_type: str | None,
        currency_code: str,
    ) -> WorkspaceSummaryOut: ...

    async def update_workspace(
        self,
        *,
        actor_id: UUID,
        name: str | None,
        business_type: str | None,
    ) -> WorkspaceSummaryOut: ...

    async def ensure_default_user_role(self, user_id: UUID) -> list[RoleCode]: ...

    async def list_members(self) -> list[WorkspaceMemberOut]: ...

    async def update_member_role(
        self,
        *,
        actor_id: UUID,
        target_user_id: UUID,
        new_role: RoleCode,
    ) -> WorkspaceMemberOut: ...

    async def list_invitations(self) -> list[WorkspaceInvitationOut]: ...

    async def list_pending_invitations_for_email(
        self,
        email: str,
    ) -> list[PendingInvitationOut]: ...

    async def create_invitation(
        self,
        *,
        invited_by: UUID,
        email: str,
        role_code: RoleCode,
        expires_in_days: int = 7,
    ) -> WorkspaceInvitationOut: ...

    async def revoke_invitation(
        self,
        *,
        invitation_id: UUID,
        actor_id: UUID,
        actor_roles: list[RoleCode],
    ) -> WorkspaceInvitationOut: ...

    async def accept_invitation(
        self,
        *,
        invitation_id: UUID,
        user_id: UUID,
        user_email: str,
    ) -> tuple[WorkspaceInvitationOut, WorkspaceSummaryOut]: ...

    async def decline_invitation(
        self,
        *,
        invitation_id: UUID,
        user_id: UUID,
        user_email: str,
    ) -> WorkspaceInvitationOut: ...


class PostgresWorkspaceRepository:
    """Asyncpg repository backed by public.workspaces & public.workspace_invitations."""

    def __init__(self, database: Database) -> None:
        self._db = database

    async def get_workspace(self) -> WorkspaceSummaryOut | None:
        async with self._db.service_tx() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, name, business_type, currency_code, created_at, updated_at
                FROM public.workspaces
                LIMIT 1
                """
            )
        return WorkspaceSummaryOut.model_validate(dict(row)) if row else None

    async def create_initial_workspace(
        self,
        *,
        user_id: UUID,
        name: str,
        business_type: str | None,
        currency_code: str,
    ) -> WorkspaceSummaryOut:
        try:
            async with self._db.service_tx() as conn:
                res = await conn.fetchval(
                    "SELECT public.create_initial_workspace($1, $2, $3, $4)",
                    user_id,
                    name,
                    business_type,
                    currency_code,
                )
        except asyncpg.PostgresError as exc:
            code = getattr(exc, "sqlstate", "")
            msg = str(exc)
            if code == "23505" or "already exists" in msg.lower():
                raise Conflict("Workspace already exists") from exc
            if code == "22023":
                raise BadRequest(msg) from exc
            raise

        data = dict(res) if isinstance(res, dict) else json.loads(str(res))
        return WorkspaceSummaryOut(
            id=UUID(str(data["id"])),
            name=str(data["name"]),
            business_type=data.get("business_type"),
            currency_code=str(data.get("currency_code") or "IDR"),
            created_at=data["created_at"],
            updated_at=data["updated_at"],
        )

    async def update_workspace(
        self,
        *,
        actor_id: UUID,
        name: str | None,
        business_type: str | None,
    ) -> WorkspaceSummaryOut:
        async with self._db.service_tx() as conn:
            existing = await conn.fetchrow(
                "SELECT id, name, business_type, currency_code, created_at, updated_at "
                "FROM public.workspaces LIMIT 1"
            )
            if existing is None:
                raise NotFound("Workspace has not been created yet")

            next_name = name.strip() if name is not None else existing["name"]
            if not next_name:
                raise BadRequest("Workspace name must not be blank")
            next_btype = (
                (business_type.strip() or None)
                if business_type is not None
                else existing["business_type"]
            )
            updated = await conn.fetchrow(
                """
                UPDATE public.workspaces
                SET name = $2, business_type = $3
                WHERE id = $1
                RETURNING id, name, business_type, currency_code, created_at, updated_at
                """,
                existing["id"],
                next_name,
                next_btype,
            )
            await conn.execute(
                """
                INSERT INTO public.audit_logs (
                  action_id, actor_type, actor_id, agent_name, event_name, details
                ) VALUES (NULL, 'human', $1, NULL, 'WORKSPACE_UPDATED', $2::jsonb)
                """,
                actor_id,
                json.dumps({"workspace_id": str(existing["id"]), "name": next_name}),
            )
        assert updated is not None
        return WorkspaceSummaryOut.model_validate(dict(updated))

    async def ensure_default_user_role(self, user_id: UUID) -> list[RoleCode]:
        async with self._db.service_tx() as conn:
            existing = await conn.fetch(
                "SELECT role_code FROM public.user_roles WHERE user_id = $1",
                user_id,
            )
            if existing:
                return [cast(RoleCode, r["role_code"]) for r in existing]
            await conn.execute(
                """
                INSERT INTO public.user_roles (user_id, role_code)
                VALUES ($1, 'user')
                ON CONFLICT (user_id, role_code) DO NOTHING
                """,
                user_id,
            )
        return ["user"]

    async def list_members(self) -> list[WorkspaceMemberOut]:
        async with self._db.service_tx() as conn:
            rows = await conn.fetch(
                """
                SELECT u.id AS user_id, u.email, u.full_name, ur.role_code, ur.assigned_at
                FROM public.user_roles ur
                JOIN public.users u ON u.id = ur.user_id
                ORDER BY ur.assigned_at ASC
                """
            )
        return [WorkspaceMemberOut.model_validate(dict(r)) for r in rows]

    async def update_member_role(
        self,
        *,
        actor_id: UUID,
        target_user_id: UUID,
        new_role: RoleCode,
    ) -> WorkspaceMemberOut:
        async with self._db.service_tx() as conn:
            user_row = await conn.fetchrow(
                "SELECT id, email, full_name FROM public.users WHERE id = $1",
                target_user_id,
            )
            if user_row is None:
                raise NotFound(f"User '{target_user_id}' not found")

            target_roles = [
                r["role_code"]
                for r in await conn.fetch(
                    "SELECT role_code FROM public.user_roles WHERE user_id = $1",
                    target_user_id,
                )
            ]
            if "owner" in target_roles and new_role != "owner":
                owner_count = await conn.fetchval(
                    "SELECT COUNT(DISTINCT user_id) FROM public.user_roles WHERE role_code = 'owner'"
                )
                if int(owner_count or 0) <= 1:
                    raise Conflict("Cannot demote the last remaining workspace owner")

            await conn.execute(
                "DELETE FROM public.user_roles WHERE user_id = $1",
                target_user_id,
            )
            assigned_row = await conn.fetchrow(
                """
                INSERT INTO public.user_roles (user_id, role_code)
                VALUES ($1, $2)
                RETURNING assigned_at
                """,
                target_user_id,
                new_role,
            )
            await conn.execute(
                """
                INSERT INTO public.audit_logs (
                  action_id, actor_type, actor_id, agent_name, event_name, details
                ) VALUES (NULL, 'human', $1, NULL, 'WORKSPACE_MEMBER_ROLE_UPDATED', $2::jsonb)
                """,
                actor_id,
                json.dumps(
                    {
                        "target_user_id": str(target_user_id),
                        "previous_roles": target_roles,
                        "new_role": new_role,
                    }
                ),
            )
        assert assigned_row is not None
        return WorkspaceMemberOut(
            user_id=user_row["id"],
            email=user_row["email"],
            full_name=user_row["full_name"],
            role_code=new_role,
            assigned_at=assigned_row["assigned_at"],
        )

    async def list_invitations(self) -> list[WorkspaceInvitationOut]:
        async with self._db.service_tx() as conn:
            rows = await conn.fetch(
                """
                SELECT i.id, i.workspace_id, w.name AS workspace_name, i.email, i.role_code,
                       i.status, i.invited_by, i.accepted_by, i.accepted_at, i.expires_at,
                       i.created_at, i.updated_at
                FROM public.workspace_invitations i
                JOIN public.workspaces w ON w.id = i.workspace_id
                ORDER BY i.created_at DESC
                """
            )
        return [WorkspaceInvitationOut.model_validate(dict(r)) for r in rows]

    async def list_pending_invitations_for_email(
        self,
        email: str,
    ) -> list[PendingInvitationOut]:
        clean = normalize_email(email)
        if not clean:
            return []
        async with self._db.service_tx() as conn:
            rows = await conn.fetch(
                """
                SELECT i.id, i.workspace_id, w.name AS workspace_name, i.email,
                       i.role_code, i.status, i.expires_at, i.created_at
                FROM public.workspace_invitations i
                JOIN public.workspaces w ON w.id = i.workspace_id
                WHERE lower(btrim(i.email)) = $1
                  AND i.status = 'PENDING'
                  AND i.expires_at > now()
                ORDER BY i.created_at DESC
                """,
                clean,
            )
        return [PendingInvitationOut.model_validate(dict(r)) for r in rows]

    async def create_invitation(
        self,
        *,
        invited_by: UUID,
        email: str,
        role_code: RoleCode,
        expires_in_days: int = 7,
    ) -> WorkspaceInvitationOut:
        clean_email = normalize_email(email)
        if "@" not in clean_email or "." not in clean_email.split("@", 1)[-1]:
            raise BadRequest("A valid email address is required")

        try:
            async with self._db.service_tx() as conn:
                ws = await conn.fetchrow("SELECT id, name FROM public.workspaces LIMIT 1")
                if ws is None:
                    raise NotFound("Workspace must be created before inviting members")

                expires_at = datetime.now(UTC) + timedelta(days=expires_in_days)
                row = await conn.fetchrow(
                    """
                    INSERT INTO public.workspace_invitations (
                      workspace_id, email, role_code, status, invited_by, expires_at
                    ) VALUES ($1, $2, $3, 'PENDING', $4, $5)
                    RETURNING id, workspace_id, email, role_code, status, invited_by,
                              accepted_by, accepted_at, expires_at, created_at, updated_at
                    """,
                    ws["id"],
                    clean_email,
                    role_code,
                    invited_by,
                    expires_at,
                )
                assert row is not None
                await conn.execute(
                    """
                    INSERT INTO public.audit_logs (
                      action_id, actor_type, actor_id, agent_name, event_name, details
                    ) VALUES (NULL, 'human', $1, NULL, 'WORKSPACE_INVITATION_CREATED', $2::jsonb)
                    """,
                    invited_by,
                    json.dumps(
                        {
                            "invitation_id": str(row["id"]),
                            "email": clean_email,
                            "role_code": role_code,
                        }
                    ),
                )
        except asyncpg.UniqueViolationError as exc:
            raise Conflict(f"A pending invitation already exists for '{clean_email}'") from exc

        return WorkspaceInvitationOut(
            **dict(row),
            workspace_name=ws["name"],
        )

    async def revoke_invitation(
        self,
        *,
        invitation_id: UUID,
        actor_id: UUID,
        actor_roles: list[RoleCode],
    ) -> WorkspaceInvitationOut:
        async with self._db.service_tx() as conn:
            row = await conn.fetchrow(
                """
                SELECT i.*, w.name AS workspace_name
                FROM public.workspace_invitations i
                JOIN public.workspaces w ON w.id = i.workspace_id
                WHERE i.id = $1
                FOR UPDATE OF i
                """,
                invitation_id,
            )
            if row is None:
                raise NotFound(f"Invitation '{invitation_id}' not found")
            if row["role_code"] == "owner" and "owner" not in actor_roles:
                raise PolicyDenied("Only an owner may revoke an owner invitation")
            if row["status"] != "PENDING":
                raise Conflict(f"Invitation cannot be revoked (status: {row['status']})")

            updated = await conn.fetchrow(
                """
                UPDATE public.workspace_invitations
                SET status = 'REVOKED'
                WHERE id = $1
                RETURNING id, workspace_id, email, role_code, status, invited_by,
                          accepted_by, accepted_at, expires_at, created_at, updated_at
                """,
                invitation_id,
            )
            await conn.execute(
                """
                INSERT INTO public.audit_logs (
                  action_id, actor_type, actor_id, agent_name, event_name, details
                ) VALUES (NULL, 'human', $1, NULL, 'WORKSPACE_INVITATION_REVOKED', $2::jsonb)
                """,
                actor_id,
                json.dumps({"invitation_id": str(invitation_id), "email": row["email"]}),
            )
        assert updated is not None
        return WorkspaceInvitationOut(**dict(updated), workspace_name=row["workspace_name"])

    async def accept_invitation(
        self,
        *,
        invitation_id: UUID,
        user_id: UUID,
        user_email: str,
    ) -> tuple[WorkspaceInvitationOut, WorkspaceSummaryOut]:
        try:
            async with self._db.service_tx() as conn:
                res = await conn.fetchval(
                    "SELECT public.accept_workspace_invitation($1, $2, $3)",
                    invitation_id,
                    user_id,
                    user_email,
                )
                row = await conn.fetchrow(
                    """
                    SELECT i.*, w.name AS workspace_name
                    FROM public.workspace_invitations i
                    JOIN public.workspaces w ON w.id = i.workspace_id
                    WHERE i.id = $1
                    """,
                    invitation_id,
                )
        except asyncpg.PostgresError as exc:
            code = getattr(exc, "sqlstate", "")
            msg = str(exc)
            if code == "P0002":
                raise NotFound(msg) from exc
            if code == "42501":
                raise PolicyDenied(msg) from exc
            if code == "23505":
                raise Conflict(msg) from exc
            if code == "22023":
                raise BadRequest(msg) from exc
            raise

        data = dict(res) if isinstance(res, dict) else json.loads(str(res))
        ws_data = data["workspace"]
        ws = WorkspaceSummaryOut(
            id=UUID(str(ws_data["id"])),
            name=str(ws_data["name"]),
            business_type=ws_data.get("business_type"),
            currency_code=str(ws_data.get("currency_code") or "IDR"),
            created_at=ws_data["created_at"],
            updated_at=ws_data["updated_at"],
        )
        assert row is not None
        return WorkspaceInvitationOut.model_validate(dict(row)), ws

    async def decline_invitation(
        self,
        *,
        invitation_id: UUID,
        user_id: UUID,
        user_email: str,
    ) -> WorkspaceInvitationOut:
        clean = normalize_email(user_email)
        async with self._db.service_tx() as conn:
            row = await conn.fetchrow(
                """
                SELECT i.*, w.name AS workspace_name
                FROM public.workspace_invitations i
                JOIN public.workspaces w ON w.id = i.workspace_id
                WHERE i.id = $1
                FOR UPDATE OF i
                """,
                invitation_id,
            )
            if row is None:
                raise NotFound(f"Invitation '{invitation_id}' not found")
            if normalize_email(row["email"]) != clean:
                raise PolicyDenied("Invitation email does not match authenticated user")
            if row["status"] != "PENDING":
                raise Conflict(f"Invitation is no longer pending (status: {row['status']})")

            updated = await conn.fetchrow(
                """
                UPDATE public.workspace_invitations
                SET status = 'REVOKED'
                WHERE id = $1
                RETURNING id, workspace_id, email, role_code, status, invited_by,
                          accepted_by, accepted_at, expires_at, created_at, updated_at
                """,
                invitation_id,
            )
            await conn.execute(
                """
                INSERT INTO public.audit_logs (
                  action_id, actor_type, actor_id, agent_name, event_name, details
                ) VALUES (NULL, 'human', $1, NULL, 'WORKSPACE_INVITATION_DECLINED', $2::jsonb)
                """,
                user_id,
                json.dumps({"invitation_id": str(invitation_id), "email": row["email"]}),
            )
        assert updated is not None
        return WorkspaceInvitationOut(**dict(updated), workspace_name=row["workspace_name"])


class InMemoryWorkspaceRepository:
    """In-memory workspace & invitation repository for offline unit tests."""

    def __init__(self, auth_repo: AuthRepository | None = None) -> None:
        self._auth_repo = auth_repo if isinstance(auth_repo, InMemoryAuthRepository) else None
        self.workspace: WorkspaceSummaryOut | None = None
        self.invitations: dict[UUID, WorkspaceInvitationOut] = {}
        self.audit_logs: list[dict[str, Any]] = []

    def _record_audit(self, actor_id: UUID, event_name: str, details: dict[str, Any]) -> None:
        self.audit_logs.append(
            {
                "id": str(uuid4()),
                "actor_type": "human",
                "actor_id": str(actor_id),
                "event_name": event_name,
                "details": details,
                "created_at": datetime.now(UTC).isoformat(),
            }
        )

    def _set_user_role(self, user_id: UUID, role: RoleCode) -> None:
        if self._auth_repo is None:
            return
        existing = self._auth_repo._records.get(user_id)
        if existing is not None:
            self._auth_repo.seed_user(
                user_id=existing.user_id,
                email=existing.email,
                full_name=existing.full_name,
                roles=[role],
            )
        else:
            self._auth_repo.seed_user(
                user_id=user_id,
                email=f"{user_id}@perlica.local",
                full_name="PERLICA User",
                roles=[role],
            )

    async def get_workspace(self) -> WorkspaceSummaryOut | None:
        return self.workspace

    async def create_initial_workspace(
        self,
        *,
        user_id: UUID,
        name: str,
        business_type: str | None,
        currency_code: str,
    ) -> WorkspaceSummaryOut:
        clean_name = name.strip()
        if not clean_name:
            raise BadRequest("Workspace name must not be blank")
        if self.workspace is not None:
            raise Conflict("Workspace already exists")

        now = datetime.now(UTC)
        self.workspace = WorkspaceSummaryOut(
            id=uuid4(),
            name=clean_name,
            business_type=(business_type.strip() or None) if business_type else None,
            currency_code=(currency_code.strip().upper() or "IDR"),
            created_at=now,
            updated_at=now,
        )
        self._set_user_role(user_id, "owner")
        self._record_audit(
            user_id,
            "WORKSPACE_CREATED",
            {"workspace_id": str(self.workspace.id), "name": clean_name},
        )
        return self.workspace

    async def update_workspace(
        self,
        *,
        actor_id: UUID,
        name: str | None,
        business_type: str | None,
    ) -> WorkspaceSummaryOut:
        if self.workspace is None:
            raise NotFound("Workspace has not been created yet")
        next_name = name.strip() if name is not None else self.workspace.name
        if not next_name:
            raise BadRequest("Workspace name must not be blank")
        next_btype = (
            (business_type.strip() or None)
            if business_type is not None
            else self.workspace.business_type
        )
        self.workspace = self.workspace.model_copy(
            update={"name": next_name, "business_type": next_btype, "updated_at": datetime.now(UTC)}
        )
        self._record_audit(
            actor_id,
            "WORKSPACE_UPDATED",
            {"workspace_id": str(self.workspace.id), "name": next_name},
        )
        return self.workspace

    async def ensure_default_user_role(self, user_id: UUID) -> list[RoleCode]:
        if self._auth_repo is None:
            return ["user"]
        existing = self._auth_repo._records.get(user_id)
        if existing is not None and existing.roles:
            return existing.roles
        self._set_user_role(user_id, "user")
        return ["user"]

    async def list_members(self) -> list[WorkspaceMemberOut]:
        if self._auth_repo is None:
            return []
        members: list[WorkspaceMemberOut] = []
        for rec in self._auth_repo._records.values():
            if not rec.roles:
                continue
            members.append(
                WorkspaceMemberOut(
                    user_id=rec.user_id,
                    email=rec.email,
                    full_name=rec.full_name,
                    role_code=rec.roles[0],
                    assigned_at=rec.updated_at,
                )
            )
        return members

    async def update_member_role(
        self,
        *,
        actor_id: UUID,
        target_user_id: UUID,
        new_role: RoleCode,
    ) -> WorkspaceMemberOut:
        if self._auth_repo is None or target_user_id not in self._auth_repo._records:
            raise NotFound(f"User '{target_user_id}' not found")
        target = self._auth_repo._records[target_user_id]
        if "owner" in target.roles and new_role != "owner":
            owners = [r for r in self._auth_repo._records.values() if "owner" in r.roles]
            if len(owners) <= 1:
                raise Conflict("Cannot demote the last remaining workspace owner")
        updated = self._auth_repo.seed_user(
            user_id=target.user_id,
            email=target.email,
            full_name=target.full_name,
            roles=[new_role],
        )
        self._record_audit(
            actor_id,
            "WORKSPACE_MEMBER_ROLE_UPDATED",
            {"target_user_id": str(target_user_id), "new_role": new_role},
        )
        return WorkspaceMemberOut(
            user_id=updated.user_id,
            email=updated.email,
            full_name=updated.full_name,
            role_code=new_role,
            assigned_at=updated.updated_at,
        )

    async def list_invitations(self) -> list[WorkspaceInvitationOut]:
        return sorted(self.invitations.values(), key=lambda i: i.created_at, reverse=True)

    async def list_pending_invitations_for_email(
        self,
        email: str,
    ) -> list[PendingInvitationOut]:
        clean = normalize_email(email)
        now = datetime.now(UTC)
        return [
            PendingInvitationOut(
                id=inv.id,
                workspace_id=inv.workspace_id,
                workspace_name=inv.workspace_name,
                email=inv.email,
                role_code=inv.role_code,
                status=inv.status,
                expires_at=inv.expires_at,
                created_at=inv.created_at,
            )
            for inv in self.invitations.values()
            if inv.status == "PENDING"
            and inv.expires_at > now
            and normalize_email(inv.email) == clean
        ]

    async def create_invitation(
        self,
        *,
        invited_by: UUID,
        email: str,
        role_code: RoleCode,
        expires_in_days: int = 7,
    ) -> WorkspaceInvitationOut:
        if self.workspace is None:
            raise NotFound("Workspace must be created before inviting members")
        clean = normalize_email(email)
        if "@" not in clean or "." not in clean.split("@", 1)[-1]:
            raise BadRequest("A valid email address is required")
        for existing in self.invitations.values():
            if existing.status == "PENDING" and normalize_email(existing.email) == clean:
                raise Conflict(f"A pending invitation already exists for '{clean}'")

        now = datetime.now(UTC)
        inv = WorkspaceInvitationOut(
            id=uuid4(),
            workspace_id=self.workspace.id,
            workspace_name=self.workspace.name,
            email=clean,
            role_code=role_code,
            status="PENDING",
            invited_by=invited_by,
            expires_at=now + timedelta(days=expires_in_days),
            created_at=now,
            updated_at=now,
        )
        self.invitations[inv.id] = inv
        self._record_audit(
            invited_by,
            "WORKSPACE_INVITATION_CREATED",
            {"invitation_id": str(inv.id), "email": clean, "role_code": role_code},
        )
        return inv

    async def revoke_invitation(
        self,
        *,
        invitation_id: UUID,
        actor_id: UUID,
        actor_roles: list[RoleCode],
    ) -> WorkspaceInvitationOut:
        inv = self.invitations.get(invitation_id)
        if inv is None:
            raise NotFound(f"Invitation '{invitation_id}' not found")
        if inv.role_code == "owner" and "owner" not in actor_roles:
            raise PolicyDenied("Only an owner may revoke an owner invitation")
        if inv.status != "PENDING":
            raise Conflict(f"Invitation cannot be revoked (status: {inv.status})")

        updated = inv.model_copy(
            update={"status": cast(InvitationStatus, "REVOKED"), "updated_at": datetime.now(UTC)}
        )
        self.invitations[invitation_id] = updated
        self._record_audit(
            actor_id,
            "WORKSPACE_INVITATION_REVOKED",
            {"invitation_id": str(invitation_id), "email": inv.email},
        )
        return updated

    async def accept_invitation(
        self,
        *,
        invitation_id: UUID,
        user_id: UUID,
        user_email: str,
    ) -> tuple[WorkspaceInvitationOut, WorkspaceSummaryOut]:
        inv = self.invitations.get(invitation_id)
        if inv is None:
            raise NotFound(f"Invitation '{invitation_id}' not found")
        if inv.status != "PENDING":
            raise Conflict(f"Invitation is no longer pending (current status: {inv.status})")
        now = datetime.now(UTC)
        if inv.expires_at <= now:
            self.invitations[invitation_id] = inv.model_copy(
                update={"status": "EXPIRED", "updated_at": now}
            )
            raise BadRequest("Invitation has expired")
        if normalize_email(inv.email) != normalize_email(user_email):
            raise PolicyDenied("Invitation email does not match authenticated user")

        if self._auth_repo is not None:
            existing = self._auth_repo._records.get(user_id)
            if existing is not None and "owner" in existing.roles and inv.role_code != "owner":
                raise Conflict("Cannot downgrade an existing owner via invitation")

        self._set_user_role(user_id, inv.role_code)
        updated = inv.model_copy(
            update={
                "status": cast(InvitationStatus, "ACCEPTED"),
                "accepted_by": user_id,
                "accepted_at": now,
                "updated_at": now,
            }
        )
        self.invitations[invitation_id] = updated
        assert self.workspace is not None
        self._record_audit(
            user_id,
            "WORKSPACE_INVITATION_ACCEPTED",
            {"invitation_id": str(invitation_id), "role_code": inv.role_code},
        )
        return updated, self.workspace

    async def decline_invitation(
        self,
        *,
        invitation_id: UUID,
        user_id: UUID,
        user_email: str,
    ) -> WorkspaceInvitationOut:
        inv = self.invitations.get(invitation_id)
        if inv is None:
            raise NotFound(f"Invitation '{invitation_id}' not found")
        if normalize_email(inv.email) != normalize_email(user_email):
            raise PolicyDenied("Invitation email does not match authenticated user")
        if inv.status != "PENDING":
            raise Conflict(f"Invitation is no longer pending (status: {inv.status})")

        updated = inv.model_copy(
            update={"status": cast(InvitationStatus, "REVOKED"), "updated_at": datetime.now(UTC)}
        )
        self.invitations[invitation_id] = updated
        self._record_audit(
            user_id,
            "WORKSPACE_INVITATION_DECLINED",
            {"invitation_id": str(invitation_id), "email": inv.email},
        )
        return updated
