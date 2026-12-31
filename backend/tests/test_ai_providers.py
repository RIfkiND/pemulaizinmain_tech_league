"""Unit tests for multi-AI provider management:
- AES-256-GCM encryption/decryption & master key validation
- Domain-separated HMAC-SHA256 hashing, masking, and error redaction
- Empty/unavailable token handling & multi-provider fallback routing
- Owner-protected CRUD & test endpoints with zero secret leakage
"""

from __future__ import annotations

import base64
import os
import re
import time
import uuid
from typing import Any

import httpx
import jwt
import pytest
from pydantic import SecretStr

from app.agents.llm import (
    AllProvidersUnavailableError,
    InMemoryAIProviderRepository,
    MultiProviderLLMRouter,
)
from app.config import Settings
from app.core.crypto import (
    decrypt_secret,
    encrypt_secret,
    hash_secret,
    mask_secret,
    sanitize_error_message,
)
from app.main import create_app

TEST_JWT_SECRET = "perlica-ai-provider-test-jwt-secret-32chars!!"


def _make_master_key() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")


def _auth_headers(role: str = "owner") -> dict[str, str]:
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "aud": "authenticated",
            "role": "authenticated",
            "app_role": role,
            "exp": now + 3600,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


class _FakeHTTPStatusError(Exception):
    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


@pytest.fixture
def master_key(monkeypatch: pytest.MonkeyPatch) -> str:
    key = _make_master_key()
    monkeypatch.setenv("ENCRYPTION_MASTER_KEY", key)
    return key


# ── 1. AES-256-GCM round-trip, empty-secret rejection, wrong-key/corrupted-token ──
def test_aes_256_gcm_round_trip_and_failure_modes(
    master_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plaintext = "AIzaSyTestGeminiKey1234567890abcd"
    token = encrypt_secret(plaintext)
    assert plaintext not in token
    assert decrypt_secret(token) == plaintext

    # Random nonce ensures different ciphertexts for the same plaintext
    assert encrypt_secret(plaintext) != token

    # Blank secret rejected
    with pytest.raises(ValueError):
        encrypt_secret("")
    with pytest.raises(ValueError):
        encrypt_secret("   ")

    # Corrupted token raises clean ValueError without leaking ciphertext
    with pytest.raises(ValueError):
        decrypt_secret("not-a-valid-token!!!")

    # Wrong master key raises clean ValueError
    monkeypatch.setenv("ENCRYPTION_MASTER_KEY", _make_master_key())
    with pytest.raises(ValueError):
        decrypt_secret(token)

    # Invalid length master key (not 32 bytes / 256-bit) fails explicitly
    short_key = base64.urlsafe_b64encode(os.urandom(16)).decode("ascii")
    monkeypatch.setenv("ENCRYPTION_MASTER_KEY", short_key)
    with pytest.raises(RuntimeError, match="32 bytes"):
        encrypt_secret(plaintext)


# ── 2. HMAC-SHA256 determinism, mask_secret, sanitize_error_message ──
def test_hash_mask_and_sanitize_helpers(master_key: str) -> None:
    secret = "AIzaSySecretKeyValue9xQp"
    h1 = hash_secret(secret)
    h2 = hash_secret(secret)
    assert h1 == h2
    assert re.fullmatch(r"[0-9a-f]{64}", h1)

    assert mask_secret("") == ""
    assert mask_secret("   ") == ""
    assert mask_secret("12345678") == "****"
    assert mask_secret(secret) == "AIza...9xQp"

    raw_err = f"401 Unauthorized for key {secret} with Bearer gsk_abcdefgh1234567890"
    sanitized = sanitize_error_message(raw_err, secret=secret, max_len=120)
    assert secret not in sanitized
    assert "gsk_abcdefgh1234567890" not in sanitized
    assert "[REDACTED]" in sanitized
    assert len(sanitized) <= 120


# ── 3. Empty DB token + empty env var -> UNCONFIGURED & skip to next provider ──
async def test_router_marks_empty_token_unconfigured_and_skips(
    master_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("EMPTY_PRIMARY_KEY", raising=False)
    secondary_key = "gsk_ValidGroqFallbackKey9999"

    repo = InMemoryAIProviderRepository(
        [
            {
                "slug": "gemini-primary",
                "display_name": "Gemini Primary",
                "provider_type": "gemini",
                "model_name": "gemini-2.5-flash",
                "api_key_encrypted": None,
                "env_var_name": "EMPTY_PRIMARY_KEY",
                "priority": 10,
                "is_enabled": True,
                "status": "AVAILABLE",  # Stale status with empty key
            },
            {
                "slug": "groq-fallback",
                "display_name": "Groq Fallback",
                "provider_type": "groq",
                "model_name": "llama-3.3-70b-versatile",
                "api_key_encrypted": encrypt_secret(secondary_key),
                "env_var_name": "GROQ_API_KEY",
                "priority": 20,
                "is_enabled": True,
                "status": "AVAILABLE",
            },
        ]
    )

    called_slugs: list[str] = []

    async def fake_dispatch(row: dict[str, Any], api_key: str, sys_p: str, usr_p: str) -> str:
        called_slugs.append(row["slug"])
        assert api_key == secondary_key
        return "Hello from Groq fallback"

    router = MultiProviderLLMRouter(repo, dispatcher=fake_dispatch)
    res = await router.generate(system_prompt="sys", user_prompt="hello")

    assert res.provider == "groq-fallback"
    assert res.content == "Hello from Groq fallback"
    assert called_slugs == ["groq-fallback"]

    primary = await repo.get_by_slug("gemini-primary")
    assert primary is not None
    assert primary["status"] == "UNCONFIGURED"
    assert primary["last_error"] == "API token is empty."


# ── 4. Fallback from EXHAUSTED, RATE_LIMITED, and INVALID_KEY primary to healthy secondary ──
@pytest.mark.parametrize(
    ("exc", "expected_status", "expect_cooldown"),
    [
        (_FakeHTTPStatusError("Insufficient quota / billing exhausted", 429), "EXHAUSTED", True),
        (_FakeHTTPStatusError("Too many requests (rate limit)", 429), "RATE_LIMITED", True),
        (_FakeHTTPStatusError("Invalid API key unauthorized", 401), "INVALID_KEY", False),
    ],
)
async def test_router_fallback_classification_and_recovery(
    master_key: str,
    exc: Exception,
    expected_status: str,
    expect_cooldown: bool,
) -> None:
    p1_key = "AIzaSyPrimaryKey1234567890"
    p2_key = "gsk_SecondaryKey1234567890"

    repo = InMemoryAIProviderRepository(
        [
            {
                "slug": "gemini-primary",
                "display_name": "Gemini Primary",
                "provider_type": "gemini",
                "model_name": "gemini-2.5-flash",
                "api_key_encrypted": encrypt_secret(p1_key),
                "priority": 10,
                "is_enabled": True,
                "status": "AVAILABLE",
            },
            {
                "slug": "groq-fallback",
                "display_name": "Groq Fallback",
                "provider_type": "groq",
                "model_name": "llama-3.3-70b-versatile",
                "api_key_encrypted": encrypt_secret(p2_key),
                "priority": 20,
                "is_enabled": True,
                "status": "ERROR",
                "failure_count": 2,
                "cooldown_until": None,
            },
        ]
    )

    async def fake_dispatch(row: dict[str, Any], api_key: str, sys_p: str, usr_p: str) -> str:
        if row["slug"] == "gemini-primary":
            raise exc
        return "Recovered via secondary"

    router = MultiProviderLLMRouter(repo, dispatcher=fake_dispatch)
    res = await router.generate(system_prompt="sys", user_prompt="hi")

    assert res.provider == "groq-fallback"
    assert res.used_fallback is True

    primary = await repo.get_by_slug("gemini-primary")
    secondary = await repo.get_by_slug("groq-fallback")
    assert primary is not None and secondary is not None

    assert primary["status"] == expected_status
    if expect_cooldown:
        assert primary["cooldown_until"] is not None
    else:
        assert primary["cooldown_until"] is None
    assert p1_key not in (primary["last_error"] or "")

    # Secondary failure_count reset on success
    assert secondary["status"] == "AVAILABLE"
    assert secondary["failure_count"] == 0
    assert secondary["cooldown_until"] is None
    assert secondary["last_used_at"] is not None


# ── 5. AllProvidersUnavailableError when every provider is unconfigured, disabled, or failing ──
async def test_router_raises_all_providers_unavailable(
    master_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("MISSING_KEY", raising=False)
    repo = InMemoryAIProviderRepository(
        [
            {
                "slug": "disabled-one",
                "display_name": "Disabled",
                "provider_type": "gemini",
                "model_name": "gemini-2.5-flash",
                "api_key_encrypted": encrypt_secret("AIzaSyDisabledKey1234567890"),
                "priority": 10,
                "is_enabled": False,
                "status": "DISABLED",
            },
            {
                "slug": "unconfigured-one",
                "display_name": "Unconfigured",
                "provider_type": "groq",
                "model_name": "llama-3.3-70b-versatile",
                "api_key_encrypted": None,
                "env_var_name": "MISSING_KEY",
                "priority": 20,
                "is_enabled": True,
                "status": "UNCONFIGURED",
            },
            {
                "slug": "failing-one",
                "display_name": "Failing",
                "provider_type": "openai_compatible",
                "model_name": "gpt-4o-mini",
                "base_url": "https://api.example.com/v1",
                "api_key_encrypted": encrypt_secret("sk-failingKey123456789012"),
                "priority": 30,
                "is_enabled": True,
                "status": "AVAILABLE",
            },
        ]
    )

    async def always_fail(row: dict[str, Any], api_key: str, sys_p: str, usr_p: str) -> str:
        raise TimeoutError("upstream timeout")

    router = MultiProviderLLMRouter(repo, dispatcher=always_fail)
    with pytest.raises(AllProvidersUnavailableError) as exc_info:
        await router.generate(system_prompt="sys", user_prompt="hi")
    assert exc_info.value.status == 503


# ── 6, 7, 8. FastAPI Routes: PATCH semantics, openai_compatible 400, zero secret leakage, RBAC ──
async def test_ai_provider_routes_crud_patch_semantics_and_redaction(
    master_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TEST_FALLBACK_ENV_KEY", raising=False)
    settings = Settings(
        _env_file=None,
        app_env="test",
        supabase_jwt_secret=SecretStr(TEST_JWT_SECRET),
    )
    app = create_app(settings)
    repo = InMemoryAIProviderRepository()
    app.state.ai_provider_repo = repo

    async def fake_ping(row: dict[str, Any], api_key: str, sys_p: str, usr_p: str) -> str:
        return "OK"

    app.state.ai_provider_dispatcher = fake_ping

    owner_headers = _auth_headers("owner")
    staff_headers = _auth_headers("finance_staff")
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Non-owner forbidden (403)
        r_forbid = await client.get("/api/v1/ai-providers", headers=staff_headers)
        assert r_forbid.status_code == 403

        # 7. POST openai_compatible with blank base_url -> 400
        r_bad = await client.post(
            "/api/v1/ai-providers",
            headers=owner_headers,
            json={
                "slug": "custom-openai",
                "display_name": "Custom OpenAI",
                "provider_type": "openai_compatible",
                "model_name": "gpt-4o-mini",
                "base_url": "   ",
            },
        )
        assert r_bad.status_code == 400

        # Create valid provider with secret key
        raw_secret = "AIzaSySuperSecretKey9xQp"
        r_create = await client.post(
            "/api/v1/ai-providers",
            headers=owner_headers,
            json={
                "slug": "gemini-primary",
                "display_name": "Google Gemini 2.5 Flash",
                "provider_type": "gemini",
                "model_name": "gemini-2.5-flash",
                "api_key": raw_secret,
                "env_var_name": "TEST_FALLBACK_ENV_KEY",
                "priority": 10,
                "is_enabled": True,
            },
        )
        assert r_create.status_code == 201, r_create.text
        created = r_create.json()
        provider_id = created["id"]

        # 8. AIProviderOut NEVER exposes api_key, api_key_encrypted, or api_key_hash
        for forbidden_field in ("api_key", "api_key_encrypted", "api_key_hash"):
            assert forbidden_field not in created
        assert raw_secret not in r_create.text
        assert created["has_api_key"] is True
        assert created["key_source"] == "db"
        assert created["api_key_hint"] == "AIza...9xQp"
        assert created["status"] == "AVAILABLE"
        assert created["is_available"] is True

        # Duplicate slug -> 409 Conflict
        r_dup = await client.post(
            "/api/v1/ai-providers",
            headers=owner_headers,
            json={
                "slug": "gemini-primary",
                "display_name": "Duplicate",
                "provider_type": "gemini",
                "model_name": "gemini-2.5-flash",
            },
        )
        assert r_dup.status_code == 409

        stored_before = await repo.get_provider(uuid.UUID(provider_id))
        assert stored_before is not None
        orig_encrypted = stored_before["api_key_encrypted"]
        orig_hash = stored_before["api_key_hash"]

        # 6a. PATCH omitting api_key keeps existing encrypted key, hash, and hint
        r_omit = await client.patch(
            f"/api/v1/ai-providers/{provider_id}",
            headers=owner_headers,
            json={"display_name": "Gemini Updated", "priority": 5},
        )
        assert r_omit.status_code == 200
        assert r_omit.json()["display_name"] == "Gemini Updated"
        assert r_omit.json()["api_key_hint"] == "AIza...9xQp"
        stored_after_omit = await repo.get_provider(uuid.UUID(provider_id))
        assert stored_after_omit is not None
        assert stored_after_omit["api_key_encrypted"] == orig_encrypted
        assert stored_after_omit["api_key_hash"] == orig_hash

        # Test connection endpoint
        r_test = await client.post(f"/api/v1/ai-providers/{provider_id}/test", headers=owner_headers)
        assert r_test.status_code == 200
        assert r_test.json()["ok"] is True
        assert r_test.json()["status"] == "AVAILABLE"
        assert r_test.json()["latency_ms"] is not None

        # 6b. PATCH with api_key="" clears key and marks UNCONFIGURED (no env fallback)
        r_clear = await client.patch(
            f"/api/v1/ai-providers/{provider_id}",
            headers=owner_headers,
            json={"api_key": ""},
        )
        assert r_clear.status_code == 200
        cleared = r_clear.json()
        assert cleared["has_api_key"] is False
        assert cleared["key_source"] == "none"
        assert cleared["api_key_hint"] is None
        assert cleared["status"] == "UNCONFIGURED"
        assert cleared["is_available"] is False

        # 6c. PATCH with api_key=null when env fallback exists -> AVAILABLE (key_source="env")
        monkeypatch.setenv("TEST_FALLBACK_ENV_KEY", "AIzaSyEnvFallbackKey12345")
        r_clear_env = await client.patch(
            f"/api/v1/ai-providers/{provider_id}",
            headers=owner_headers,
            json={"api_key": None},
        )
        assert r_clear_env.status_code == 200
        cleared_env = r_clear_env.json()
        assert cleared_env["has_api_key"] is True
        assert cleared_env["key_source"] == "env"
        assert cleared_env["status"] == "AVAILABLE"

        # DELETE -> 204
        r_del = await client.delete(f"/api/v1/ai-providers/{provider_id}", headers=owner_headers)
        assert r_del.status_code == 204

        # Verify audit logs recorded created/updated/deleted with zero plaintext or ciphertext
        events = [entry["event_name"] for entry in repo.audit_logs]
        assert "ai_provider.created" in events
        assert "ai_provider.updated" in events
        assert "ai_provider.deleted" in events
        for entry in repo.audit_logs:
            serialized = str(entry["details"])
            assert raw_secret not in serialized
            assert orig_encrypted not in serialized
