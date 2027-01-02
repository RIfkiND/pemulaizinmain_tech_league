"""Unit tests for GET /api/v1/auth/me verifying Bearer JWT and zero auto-role assignment."""

from __future__ import annotations

import time
import uuid

import httpx
import jwt
from pydantic import SecretStr

from app.config import Settings
from app.features.auth.repository import InMemoryAuthRepository
from app.main import create_app

TEST_JWT_SECRET = "perlica-auth-me-unit-test-secret-32chars!!"


def _make_token(uid: uuid.UUID, email: str = "baru@berkahjaya.id") -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": str(uid),
            "email": email,
            "aud": "authenticated",
            "role": "authenticated",
            "exp": now + 3600,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


async def test_auth_me_requires_bearer_token() -> None:
    settings = Settings(_env_file=None, app_env="test", supabase_jwt_secret=SecretStr(TEST_JWT_SECRET))
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 401
        assert resp.headers["content-type"].startswith("application/problem+json")


async def test_auth_me_never_auto_assigns_role_to_new_user() -> None:
    settings = Settings(_env_file=None, app_env="test", supabase_jwt_secret=SecretStr(TEST_JWT_SECRET))
    app = create_app(settings)
    repo = InMemoryAuthRepository()
    app.state.auth_repo = repo

    new_uid = uuid.uuid4()
    token = _make_token(new_uid, email="newgoogleuser@gmail.com")

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["success"] is True
        data = body["data"]
        assert data["id"] == str(new_uid)
        assert data["email"] == "newgoogleuser@gmail.com"
        assert data["roles"] == []
        assert data["primary_role"] is None
        assert data["permissions"] == {
            "can_upload": False,
            "can_view_ledger": False,
            "can_run_agents": False,
            "can_approve": False,
            "can_manage_team": False,
            "can_manage_ai_providers": False,
        }


async def test_auth_me_returns_assigned_backend_roles() -> None:
    settings = Settings(_env_file=None, app_env="test", supabase_jwt_secret=SecretStr(TEST_JWT_SECRET))
    app = create_app(settings)
    repo = InMemoryAuthRepository()
    owner_uid = uuid.uuid4()
    repo.seed_user(
        user_id=owner_uid,
        email="budi.owner@berkahjaya.id",
        full_name="H. Budi Santoso",
        roles=["owner"],
    )
    app.state.auth_repo = repo

    token = _make_token(owner_uid, email="budi.owner@berkahjaya.id")
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()["data"]
        assert data["primary_role"] == "owner"
        assert data["roles"] == ["owner"]
        assert data["permissions"]["can_approve"] is True
        assert data["permissions"]["can_view_ledger"] is True
