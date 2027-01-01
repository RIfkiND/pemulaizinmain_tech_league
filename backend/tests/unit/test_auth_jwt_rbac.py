"""Unit tests for PERLICA Supabase JWT verification, /api/v1/auth/me, and RBAC dependencies."""

from __future__ import annotations

import uuid
from collections.abc import Callable

import httpx
import pytest

from app.config import Settings
from app.deps.rbac import require_roles
from app.features.auth import RoleCode
from app.features.auth import router as auth_router
from app.features.auth.repository import InMemoryAuthRepository
from app.main import create_app
from scripts.seed_users import DEMO_USERS, mint_demo_jwt
from tests.conftest import role_expected_permissions

PROBLEM_JSON = "application/problem+json"


@pytest.mark.parametrize(
    "role",
    ["owner", "ops_manager", "finance_staff", "field_staff"],
)
async def test_auth_me_returns_profile_and_computed_permissions(
    rbac_client: httpx.AsyncClient,
    make_jwt_token: Callable[..., str],
    role: RoleCode,
) -> None:
    user_id = str(uuid.uuid4())
    token = make_jwt_token(
        sub=user_id,
        email=f"{role}@berkahjaya.id",
        full_name=f"Persona {role}",
        app_role=role,
    )

    response = await rbac_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}", "x-request-id": "req-auth-me-01"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["meta"]["request_id"] == "req-auth-me-01"

    data = body["data"]
    assert data["id"] == user_id
    assert data["email"] == f"{role}@berkahjaya.id"
    assert data["full_name"] == f"Persona {role}"
    assert data["primary_role"] == role
    assert data["roles"] == [role]
    assert data["permissions"] == role_expected_permissions(role)


async def test_missing_or_malformed_authorization_header_returns_401_problem_json(
    rbac_client: httpx.AsyncClient,
) -> None:
    # Missing Authorization header
    missing_res = await rbac_client.get("/api/v1/auth/me")
    assert missing_res.status_code == 401
    assert missing_res.headers["content-type"].startswith(PROBLEM_JSON)
    assert missing_res.json()["status"] == 401

    # Non-Bearer scheme
    basic_res = await rbac_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Basic dXNlcjpwYXNz"},
    )
    assert basic_res.status_code == 401
    assert basic_res.headers["content-type"].startswith(PROBLEM_JSON)

    # Garbage token
    garbage_res = await rbac_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert garbage_res.status_code == 401
    assert garbage_res.headers["content-type"].startswith(PROBLEM_JSON)


async def test_expired_wrong_secret_wrong_audience_and_bad_claims_return_401(
    rbac_client: httpx.AsyncClient,
    make_jwt_token: Callable[..., str],
) -> None:
    invalid_tokens = [
        # Expired token
        make_jwt_token(exp_offset_seconds=-120),
        # Signed with wrong secret
        make_jwt_token(secret="completely-different-jwt-secret-key-32ch!"),
        # Wrong audience
        make_jwt_token(aud="wrong-audience"),
        # Supabase anon token (not authenticated user)
        make_jwt_token(supabase_role="anon"),
        # Non-UUID subject
        make_jwt_token(sub="not-a-uuid"),
    ]

    for bad_token in invalid_tokens:
        res = await rbac_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {bad_token}"},
        )
        assert res.status_code == 401
        assert res.headers["content-type"].startswith(PROBLEM_JSON)
        problem = res.json()
        assert problem["status"] == 401
        assert problem["type"] == "/problems/unauthorized"


async def test_unconfigured_verifier_returns_401_instead_of_500() -> None:
    unconfigured_settings = Settings(
        app_env="test",
        supabase_jwks_url=None,
        supabase_jwt_secret=None,
    )
    application = create_app(unconfigured_settings)
    application.include_router(auth_router)

    transport = httpx.ASGITransport(app=application)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        res = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer any.token.value"},
        )
    assert res.status_code == 401
    assert res.headers["content-type"].startswith(PROBLEM_JSON)


@pytest.mark.parametrize(
    ("role", "expected_statuses"),
    [
        (
            "owner",
            {
                "upload": 200,
                "ledger": 200,
                "approve": 200,
                "owner-only": 200,
            },
        ),
        (
            "ops_manager",
            {
                "upload": 200,
                "ledger": 200,
                "approve": 200,
                "owner-only": 403,
            },
        ),
        (
            "finance_staff",
            {
                "upload": 200,
                "ledger": 200,
                "approve": 403,
                "owner-only": 403,
            },
        ),
        (
            "field_staff",
            {
                "upload": 200,
                "ledger": 403,
                "approve": 403,
                "owner-only": 403,
            },
        ),
    ],
)
async def test_require_roles_enforces_full_4x4_rbac_matrix(
    rbac_client: httpx.AsyncClient,
    make_jwt_token: Callable[..., str],
    role: RoleCode,
    expected_statuses: dict[str, int],
) -> None:
    token = make_jwt_token(app_role=role)
    headers = {"Authorization": f"Bearer {token}"}

    for endpoint_suffix, expected_status in expected_statuses.items():
        res = await rbac_client.get(f"/api/v1/_rbac_probe/{endpoint_suffix}", headers=headers)
        assert res.status_code == expected_status, (
            f"Role '{role}' on '{endpoint_suffix}' expected {expected_status}, got {res.status_code}"
        )
        if expected_status == 403:
            assert res.headers["content-type"].startswith(PROBLEM_JSON)
            problem = res.json()
            assert problem["status"] == 403
            assert problem["type"] == "/problems/policy-denied"


async def test_persisted_repository_role_overrides_spoofed_jwt_claim(
    rbac_client: httpx.AsyncClient,
    in_memory_auth_repo: InMemoryAuthRepository,
    make_jwt_token: Callable[..., str],
) -> None:
    """Stored database roles must always win over client-supplied JWT app_role claims."""
    user_id = uuid.uuid4()
    in_memory_auth_repo.seed_user(
        user_id=user_id,
        email="dimas.field@berkahjaya.id",
        full_name="Dimas Pratama",
        roles=["field_staff"],
    )

    # Token attempts to spoof app_role='owner' for a stored field_staff user
    spoofed_token = make_jwt_token(
        sub=str(user_id),
        email="dimas.field@berkahjaya.id",
        app_role="owner",
    )

    approve_res = await rbac_client.get(
        "/api/v1/_rbac_probe/approve",
        headers={"Authorization": f"Bearer {spoofed_token}"},
    )
    assert approve_res.status_code == 403

    me_res = await rbac_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {spoofed_token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["data"]["roles"] == ["field_staff"]
    assert me_res.json()["data"]["permissions"]["can_approve"] is False


async def test_seed_users_minted_jwts_authenticate_all_four_demo_personas(
    rbac_client: httpx.AsyncClient,
    auth_jwt_secret: str,
) -> None:
    for spec in DEMO_USERS:
        token = mint_demo_jwt(spec, auth_jwt_secret)
        res = await rbac_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["id"] == str(spec.user_id)
        assert data["email"] == spec.email
        assert data["primary_role"] == spec.role


def test_require_roles_rejects_empty_or_invalid_role_definitions() -> None:
    with pytest.raises(ValueError, match="at least one RoleCode"):
        require_roles()

    with pytest.raises(ValueError, match="Unknown RoleCode"):
        require_roles("superadmin")  # type: ignore[arg-type]
