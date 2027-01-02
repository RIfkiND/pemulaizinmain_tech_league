"""Offline-safe unit tests for First-Owner Workspace Creation, Invitations & 5-Role RBAC."""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import jwt
from pydantic import SecretStr

from app.config import Settings
from app.main import create_app

TEST_JWT_SECRET = "perlica-workspace-test-jwt-secret-32-chars!!"


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        database_url="",
        supabase_jwt_secret=SecretStr(TEST_JWT_SECRET),
        supabase_jwks_url="",
        cors_origins="http://localhost:5173",
    )


def _headers(
    user_id: uuid.UUID,
    email: str,
    *,
    full_name: str = "Test User",
    email_verified: bool = True,
) -> dict[str, str]:
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": str(user_id),
            "aud": "authenticated",
            "role": "authenticated",
            "email": email,
            "email_verified": email_verified,
            "user_metadata": {"full_name": full_name, "email_verified": email_verified},
            "iat": now - 10,
            "exp": now + 3600,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


async def test_first_owner_workspace_creation_and_second_409() -> None:
    app = create_app(_settings())
    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()
    owner_headers = _headers(owner_id, "owner@berkah.id", full_name="Pak Owner")
    other_headers = _headers(other_id, "second@berkah.id", full_name="Second User")

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Before any workspace exists: needs_workspace_setup=True, permissions all False
        me_before = await client.get("/api/v1/auth/me", headers=owner_headers)
        assert me_before.status_code == 200
        d = me_before.json()["data"]
        assert d["workspace"] is None
        assert d["needs_workspace_setup"] is True
        assert d["can_create_workspace"] is True
        assert d["permissions"]["can_upload"] is False
        assert d["permissions"]["can_view_ledger"] is False

        # 2. First user creates workspace -> 201 and becomes 'owner'
        created = await client.post(
            "/api/v1/workspace",
            headers=owner_headers,
            json={
                "name": "UD Berkah Jaya Distribusi",
                "business_type": "Wholesale Distribution",
                "currency_code": "IDR",
            },
        )
        assert created.status_code == 201
        assert created.json()["data"]["role"] == "owner"
        assert created.json()["data"]["workspace"]["name"] == "UD Berkah Jaya Distribusi"

        # 3. Second attempt to create workspace -> 409 Conflict
        duplicate = await client.post(
            "/api/v1/workspace",
            headers=other_headers,
            json={"name": "Competing Workspace"},
        )
        assert duplicate.status_code == 409

        # 4. Subsequent uninvited user calls /auth/me -> auto-provisioned as 'user' + 403 on financial routes
        me_other = await client.get("/api/v1/auth/me", headers=other_headers)
        assert me_other.status_code == 200
        od = me_other.json()["data"]
        assert od["needs_workspace_setup"] is False
        assert od["role"] == "user"
        assert od["roles"] == ["user"]
        assert od["workspace"]["name"] == "UD Berkah Jaya Distribusi"
        assert od["permissions"]["can_upload"] is False
        assert od["permissions"]["can_view_ledger"] is False

        assert (await client.get("/api/v1/transactions", headers=other_headers)).status_code == 403
        assert (await client.get("/api/v1/ledger", headers=other_headers)).status_code == 403
        assert (await client.get("/api/v1/cashflow-insights", headers=other_headers)).status_code == 403
        assert (await client.get("/api/v1/ai-providers", headers=other_headers)).status_code == 403
        assert (await client.get("/api/v1/workspace/members", headers=other_headers)).status_code == 403


async def test_invitation_lifecycle_accept_decline_revoke_and_guardrails() -> None:
    app = create_app(_settings())
    owner_id = uuid.uuid4()
    ops_id = uuid.uuid4()
    finance_id = uuid.uuid4()
    wrong_id = uuid.uuid4()
    unverified_id = uuid.uuid4()

    owner_h = _headers(owner_id, "owner@berkah.id", full_name="Owner")
    ops_h = _headers(ops_id, "ops@berkah.id", full_name="Ops Manager")
    finance_h = _headers(finance_id, "finance@berkah.id", full_name="Finance Staff")
    wrong_h = _headers(wrong_id, "stranger@other.id", full_name="Stranger")
    unverified_h = _headers(
        unverified_id,
        "finance@berkah.id",
        full_name="Unverified",
        email_verified=False,
    )

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Setup workspace as owner
        assert (
            await client.post(
                "/api/v1/workspace",
                headers=owner_h,
                json={"name": "UD Berkah Jaya Distribusi"},
            )
        ).status_code == 201

        # Ops user logs in first -> gets default 'user' role
        assert (await client.get("/api/v1/auth/me", headers=ops_h)).json()["data"]["role"] == "user"

        # Owner invites ops@berkah.id (mixed case -> normalized lowercase)
        inv_ops = await client.post(
            "/api/v1/workspace/invitations",
            headers=owner_h,
            json={"email": "  OPS@Berkah.ID ", "role_code": "ops_manager"},
        )
        assert inv_ops.status_code == 201
        inv_ops_data = inv_ops.json()["data"]
        assert inv_ops_data["email"] == "ops@berkah.id"
        assert inv_ops_data["login_url"] == "http://localhost:5173/login"

        # Duplicate pending invite -> 409
        dup_inv = await client.post(
            "/api/v1/workspace/invitations",
            headers=owner_h,
            json={"email": "ops@berkah.id", "role_code": "finance_staff"},
        )
        assert dup_inv.status_code == 409

        # Wrong email cannot accept -> 403
        assert (
            await client.post(
                f"/api/v1/workspace/invitations/{inv_ops_data['id']}/accept",
                headers=wrong_h,
            )
        ).status_code == 403

        # Ops user sees pending invite in /auth/me and accepts it
        me_ops = await client.get("/api/v1/auth/me", headers=ops_h)
        assert len(me_ops.json()["data"]["pending_invitations"]) == 1

        acc = await client.post(
            f"/api/v1/workspace/invitations/{inv_ops_data['id']}/accept",
            headers=ops_h,
        )
        assert acc.status_code == 200
        assert acc.json()["data"]["role"] == "ops_manager"

        # Double-accept -> 409
        assert (
            await client.post(
                f"/api/v1/workspace/invitations/{inv_ops_data['id']}/accept",
                headers=ops_h,
            )
        ).status_code == 409

        # Ops now has single active role 'ops_manager' (replaced 'user', no duplicate)
        me_ops_after = (await client.get("/api/v1/auth/me", headers=ops_h)).json()["data"]
        assert me_ops_after["roles"] == ["ops_manager"]
        assert me_ops_after["role"] == "ops_manager"

        # ops_manager CANNOT invite 'owner' -> 403
        assert (
            await client.post(
                "/api/v1/workspace/invitations",
                headers=ops_h,
                json={"email": "coowner@berkah.id", "role_code": "owner"},
            )
        ).status_code == 403

        # ops_manager CAN invite 'finance_staff' -> 201
        inv_fin = await client.post(
            "/api/v1/workspace/invitations",
            headers=ops_h,
            json={"email": "finance@berkah.id", "role_code": "finance_staff"},
        )
        assert inv_fin.status_code == 201
        fin_inv_id = inv_fin.json()["data"]["id"]

        # Unverified email cannot accept -> 403
        assert (
            await client.post(
                f"/api/v1/workspace/invitations/{fin_inv_id}/accept",
                headers=unverified_h,
            )
        ).status_code == 403

        # Decline invite works cleanly
        dec = await client.post(
            f"/api/v1/workspace/invitations/{fin_inv_id}/decline",
            headers=finance_h,
        )
        assert dec.status_code == 200
        assert dec.json()["data"]["status"] == "REVOKED"

        # Create another invite and expire it -> accept returns 400
        inv_exp = await client.post(
            "/api/v1/workspace/invitations",
            headers=owner_h,
            json={"email": "finance@berkah.id", "role_code": "finance_staff"},
        )
        assert inv_exp.status_code == 201
        exp_id = uuid.UUID(inv_exp.json()["data"]["id"])
        ws_repo = app.state._in_memory_workspace_repo
        ws_repo.invitations[exp_id] = ws_repo.invitations[exp_id].model_copy(
            update={"expires_at": datetime.now(UTC) - timedelta(minutes=5)}
        )
        assert (
            await client.post(
                f"/api/v1/workspace/invitations/{exp_id}/accept",
                headers=finance_h,
            )
        ).status_code == 400

        # Owner revokes a pending invite -> 200, then cannot accept -> 409
        inv_rev = await client.post(
            "/api/v1/workspace/invitations",
            headers=owner_h,
            json={"email": "revoked@berkah.id", "role_code": "field_staff"},
        )
        rev_id = inv_rev.json()["data"]["id"]
        assert (
            await client.delete(
                f"/api/v1/workspace/invitations/{rev_id}",
                headers=owner_h,
            )
        ).status_code == 200
        rev_user_h = _headers(uuid.uuid4(), "revoked@berkah.id")
        assert (
            await client.post(
                f"/api/v1/workspace/invitations/{rev_id}/accept",
                headers=rev_user_h,
            )
        ).status_code == 409

        # Owner cannot demote the last remaining owner -> 409
        assert (
            await client.patch(
                f"/api/v1/workspace/members/{owner_id}/role",
                headers=owner_h,
                json={"role_code": "ops_manager"},
            )
        ).status_code == 409

        # Owner CAN update ops_manager to finance_staff -> 200
        role_upd = await client.patch(
            f"/api/v1/workspace/members/{ops_id}/role",
            headers=owner_h,
            json={"role_code": "finance_staff"},
        )
        assert role_upd.status_code == 200
        assert role_upd.json()["data"]["role_code"] == "finance_staff"
