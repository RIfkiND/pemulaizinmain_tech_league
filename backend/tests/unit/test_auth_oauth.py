"""Offline-safe unit tests for Supabase OAuth-only auth and DB-backed RBAC."""

from __future__ import annotations

import time
import uuid
from unittest.mock import AsyncMock, patch

import httpx
import jwt
from pydantic import SecretStr

from app.config import Settings
from app.features.auth.repository import InMemoryAuthRepository
from app.features.auth.schemas import RoleCode
from app.main import create_app

TEST_JWT_SECRET = "perlica-oauth-test-jwt-secret-min-32-chars!!"
TEST_STATE_SECRET = "perlica-oauth-state-secret-min-32-chars!!!!!"
TEST_REDIRECT_URL = "http://localhost:8000/api/v1/auth/callback"


def _oauth_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        database_url="",
        supabase_url="https://example-project.supabase.co",
        supabase_anon_key=SecretStr("sb_publishable_test_anon_key"),
        supabase_jwt_secret=SecretStr(TEST_JWT_SECRET),
        supabase_jwks_url="",
        supabase_oauth_redirect_url=TEST_REDIRECT_URL,
        supabase_oauth_state_secret=SecretStr(TEST_STATE_SECRET),
        supabase_oauth_providers="google,github",
        supabase_auth_timeout_seconds=5.0,
    )


def _mint_supabase_oauth_jwt(
    user_id: uuid.UUID,
    *,
    email: str = "oauth.user@example.com",
    full_name: str = "OAuth User",
    expired: bool = False,
) -> str:
    """Mint a realistic Supabase OAuth JWT WITHOUT any custom `app_role` claim."""
    now = int(time.time())
    return jwt.encode(
        {
            "sub": str(user_id),
            "aud": "authenticated",
            "role": "authenticated",
            "email": email,
            "user_metadata": {"full_name": full_name},
            "iat": now - 60,
            "exp": now - 10 if expired else now + 3600,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


async def test_missing_and_invalid_jwt_rejected_with_401() -> None:
    app = create_app(_oauth_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.get("/api/v1/auth/me")).status_code == 401
        assert (await client.get("/api/v1/ai-providers")).status_code == 401

        bad = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer not-a-real-jwt"},
        )
        assert bad.status_code == 401

        expired_token = _mint_supabase_oauth_jwt(uuid.uuid4(), expired=True)
        expired = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert expired.status_code == 401


async def test_first_login_oauth_user_has_no_auto_role_and_is_blocked_403() -> None:
    app = create_app(_oauth_settings())
    user_id = uuid.uuid4()
    token = _mint_supabase_oauth_jwt(user_id, email="newcomer@umkm.id", full_name="Newcomer")
    headers = {"Authorization": f"Bearer {token}"}

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        me = await client.get("/api/v1/auth/me", headers=headers)
        assert me.status_code == 200
        body = me.json()["data"]
        assert body["id"] == str(user_id)
        assert body["email"] == "newcomer@umkm.id"
        assert body["roles"] == []
        assert body["primary_role"] is None

        # Unassigned OAuth user MUST receive 403 on all protected domain routes
        assert (await client.get("/api/v1/ledger", headers=headers)).status_code == 403
        assert (await client.get("/api/v1/ai-providers", headers=headers)).status_code == 403


async def test_db_role_lookup_enforces_rbac_without_app_role_claim() -> None:
    app = create_app(_oauth_settings())
    repo = InMemoryAuthRepository()

    def _seed_user(role: RoleCode) -> tuple[uuid.UUID, dict[str, str]]:
        uid = uuid.uuid4()
        repo.seed_user(
            user_id=uid,
            email=f"{role}@umkm.id",
            full_name=role.title(),
            roles=[role],
        )
        tok = _mint_supabase_oauth_jwt(uid, email=f"{role}@umkm.id", full_name=role.title())
        return uid, {"Authorization": f"Bearer {tok}"}

    _, owner_headers = _seed_user("owner")
    _, ops_headers = _seed_user("ops_manager")
    _, field_headers = _seed_user("field_staff")
    app.state.auth_repo = repo

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Owner allowed on ledger and ai-providers
        assert (await client.get("/api/v1/ledger", headers=owner_headers)).status_code == 200
        assert (await client.get("/api/v1/ai-providers", headers=owner_headers)).status_code == 200

        # ops_manager allowed on ledger, forbidden on owner-only ai-providers
        assert (await client.get("/api/v1/ledger", headers=ops_headers)).status_code == 200
        assert (await client.get("/api/v1/ai-providers", headers=ops_headers)).status_code == 403

        # field_staff forbidden on ledger and ai-providers, allowed on own transactions
        assert (await client.get("/api/v1/ledger", headers=field_headers)).status_code == 403
        assert (await client.get("/api/v1/ai-providers", headers=field_headers)).status_code == 403
        assert (await client.get("/api/v1/transactions", headers=field_headers)).status_code == 200


async def test_backend_oauth_start_and_callback_validation() -> None:
    app = create_app(_oauth_settings())
    user_id = uuid.uuid4()
    valid_token = _mint_supabase_oauth_jwt(user_id, email="owner@berkah.id", full_name="Pak Owner")

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Disallowed provider -> 400
        bad_provider = await client.get("/api/v1/auth/oauth/facebook")
        assert bad_provider.status_code == 400

        # Allowed provider -> 200 with signed state + PKCE challenge
        start = await client.get("/api/v1/auth/oauth/google")
        assert start.status_code == 200
        start_data = start.json()["data"]
        assert "https://example-project.supabase.co/auth/v1/authorize?" in start_data["authorization_url"]
        assert "code_challenge=" in start_data["authorization_url"]
        state = start_data["state"]

        # Provider error or tampered state -> 400
        err_cb = await client.get("/api/v1/auth/callback", params={"error": "access_denied"})
        assert err_cb.status_code == 400
        bad_state = await client.get(
            "/api/v1/auth/callback",
            params={"code": "abc123", "state": "invalid.state.token"},
        )
        assert bad_state.status_code == 400

        # Valid code + state with mocked Supabase token exchange -> 200 + synced profile with no auto-role
        mock_response = httpx.Response(
            200,
            json={
                "access_token": valid_token,
                "refresh_token": "refresh-token-demo",
                "token_type": "bearer",
                "expires_in": 3600,
                "user": {
                    "id": str(user_id),
                    "email": "owner@berkah.id",
                    "user_metadata": {"full_name": "Pak Owner"},
                },
            },
        )
        with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=mock_response)):
            ok_cb = await client.get(
                "/api/v1/auth/callback",
                params={"code": "auth-code-123", "state": state},
            )
        assert ok_cb.status_code == 200
        cb_data = ok_cb.json()["data"]
        assert cb_data["access_token"] == valid_token
        assert cb_data["user"]["id"] == str(user_id)
        assert cb_data["user"]["roles"] == []
        assert cb_data["user"]["primary_role"] is None

        # Mismatched token sub vs user.id -> 401
        mismatch_response = httpx.Response(
            200,
            json={
                "access_token": valid_token,
                "refresh_token": "refresh-token-demo",
                "token_type": "bearer",
                "user": {"id": str(uuid.uuid4()), "email": "wrong@berkah.id"},
            },
        )
        with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=mismatch_response)):
            mismatch_cb = await client.get(
                "/api/v1/auth/callback",
                params={"code": "auth-code-123", "state": state},
            )
        assert mismatch_cb.status_code == 401
