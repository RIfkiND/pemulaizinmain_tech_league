"""Multi-AI provider router with AES-256-GCM key decryption, cooldown/status management,
and automatic fallback across Gemini, Groq, and OpenAI-compatible providers.

Preserves compatibility with `PerlicaLLMClient` while adding full DB-backed multi-provider routing.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

import httpx
import structlog

from app.config import Database, Settings
from app.core.crypto import decrypt_secret, sanitize_error_message
from app.errors import AIUnavailable
from app.schemas.ai_provider import AIProviderTestResult, KeySource, ProviderStatus

log = structlog.get_logger(__name__)

ProviderCallable = Callable[[str, str, str], Awaitable[str]]
DynamicProviderCallable = Callable[[dict[str, Any], str, str, str], Awaitable[str]]


class AllProvidersUnavailableError(AIUnavailable):
    """Raised when every configured AI provider is unavailable, unconfigured, or failed (HTTP 503)."""

    title = "Semua penyedia AI tidak tersedia"
    type_ = "/problems/all-providers-unavailable"


@dataclass(frozen=True, slots=True)
class LLMResult:
    content: str
    provider: str
    model: str
    used_fallback: bool = False
    fallback_reason: str | None = None


class AIProviderRepository(Protocol):
    async def list_providers(self, *, only_enabled: bool = False) -> list[dict[str, Any]]: ...

    async def get_provider(self, provider_id: uuid.UUID) -> dict[str, Any] | None: ...

    async def get_by_slug(self, slug: str) -> dict[str, Any] | None: ...

    async def create_provider(self, data: dict[str, Any]) -> dict[str, Any]: ...

    async def update_provider(
        self, provider_id: uuid.UUID, updates: dict[str, Any]
    ) -> dict[str, Any] | None: ...

    async def delete_provider(self, provider_id: uuid.UUID) -> dict[str, Any] | None: ...

    async def record_audit(
        self,
        *,
        actor_id: uuid.UUID,
        event_name: str,
        details: dict[str, Any],
    ) -> None: ...


class PostgresAIProviderRepository:
    """Asyncpg service_role repository for `public.ai_providers` and `public.audit_logs`."""

    _COLUMNS = (
        "id, slug, display_name, provider_type, model_name, base_url, "
        "api_key_encrypted, api_key_hash, api_key_hint, key_version, env_var_name, "
        "priority, is_enabled, status, failure_count, cooldown_until, last_error, "
        "last_error_at, last_used_at, last_verified_at, updated_by, created_at, updated_at"
    )

    def __init__(self, database: Database) -> None:
        self._db = database

    async def list_providers(self, *, only_enabled: bool = False) -> list[dict[str, Any]]:
        where = "WHERE is_enabled = TRUE" if only_enabled else ""
        sql = (
            f"SELECT {self._COLUMNS} FROM public.ai_providers "
            f"{where} ORDER BY priority ASC, created_at ASC"
        )
        async with self._db.service_tx() as conn:
            rows = await conn.fetch(sql)
        return [dict(r) for r in rows]

    async def get_provider(self, provider_id: uuid.UUID) -> dict[str, Any] | None:
        sql = f"SELECT {self._COLUMNS} FROM public.ai_providers WHERE id = $1"
        async with self._db.service_tx() as conn:
            row = await conn.fetchrow(sql, provider_id)
        return dict(row) if row is not None else None

    async def get_by_slug(self, slug: str) -> dict[str, Any] | None:
        sql = f"SELECT {self._COLUMNS} FROM public.ai_providers WHERE slug = $1"
        async with self._db.service_tx() as conn:
            row = await conn.fetchrow(sql, slug)
        return dict(row) if row is not None else None

    async def create_provider(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = list(data.keys())
        placeholders = ", ".join(f"${i + 1}" for i in range(len(cols)))
        col_list = ", ".join(cols)
        sql = (
            f"INSERT INTO public.ai_providers ({col_list}) VALUES ({placeholders}) "
            f"RETURNING {self._COLUMNS}"
        )
        async with self._db.service_tx() as conn:
            row = await conn.fetchrow(sql, *[data[c] for c in cols])
        assert row is not None
        return dict(row)

    async def update_provider(
        self, provider_id: uuid.UUID, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        if not updates:
            return await self.get_provider(provider_id)
        cols = list(updates.keys())
        assignments = ", ".join(f"{col} = ${i + 2}" for i, col in enumerate(cols))
        sql = (
            f"UPDATE public.ai_providers SET {assignments} "
            f"WHERE id = $1 RETURNING {self._COLUMNS}"
        )
        async with self._db.service_tx() as conn:
            row = await conn.fetchrow(sql, provider_id, *[updates[c] for c in cols])
        return dict(row) if row is not None else None

    async def delete_provider(self, provider_id: uuid.UUID) -> dict[str, Any] | None:
        sql = f"DELETE FROM public.ai_providers WHERE id = $1 RETURNING {self._COLUMNS}"
        async with self._db.service_tx() as conn:
            row = await conn.fetchrow(sql, provider_id)
        return dict(row) if row is not None else None

    async def record_audit(
        self,
        *,
        actor_id: uuid.UUID,
        event_name: str,
        details: dict[str, Any],
    ) -> None:
        sql = (
            "INSERT INTO public.audit_logs "
            "(id, action_id, actor_type, actor_id, agent_name, event_name, details) "
            "VALUES ($1, NULL, 'human', $2, NULL, $3, $4::jsonb)"
        )
        try:
            async with self._db.service_tx() as conn:
                await conn.execute(sql, uuid.uuid4(), actor_id, event_name, json.dumps(details, default=str))
        except Exception as exc:
            log.warning("ai_provider.audit_log_failed", event_name=event_name, error=str(exc))


class InMemoryAIProviderRepository:
    """In-memory repository for unit tests and local runs without Postgres."""

    def __init__(self, providers: list[dict[str, Any]] | None = None) -> None:
        self.providers: dict[uuid.UUID, dict[str, Any]] = {}
        self.audit_logs: list[dict[str, Any]] = []
        for item in providers or []:
            row = dict(item)
            pid = row.get("id")
            if isinstance(pid, str):
                pid = uuid.UUID(pid)
            elif pid is None:
                pid = uuid.uuid4()
            row["id"] = pid
            now = datetime.now(UTC)
            row.setdefault("created_at", now)
            row.setdefault("updated_at", now)
            row.setdefault("failure_count", 0)
            row.setdefault("key_version", 1)
            row.setdefault("is_enabled", True)
            row.setdefault("status", "UNCONFIGURED")
            self.providers[pid] = row

    async def list_providers(self, *, only_enabled: bool = False) -> list[dict[str, Any]]:
        rows = list(self.providers.values())
        if only_enabled:
            rows = [r for r in rows if r.get("is_enabled", True)]
        epoch = datetime.min.replace(tzinfo=UTC)
        rows.sort(key=lambda r: (int(r.get("priority", 100)), r.get("created_at") or epoch))
        return [dict(r) for r in rows]

    async def get_provider(self, provider_id: uuid.UUID) -> dict[str, Any] | None:
        row = self.providers.get(provider_id)
        return dict(row) if row is not None else None

    async def get_by_slug(self, slug: str) -> dict[str, Any] | None:
        for row in self.providers.values():
            if row.get("slug") == slug:
                return dict(row)
        return None

    async def create_provider(self, data: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(UTC)
        pid = data.get("id") or uuid.uuid4()
        row = {
            "id": pid,
            "slug": data["slug"],
            "display_name": data["display_name"],
            "provider_type": data["provider_type"],
            "model_name": data["model_name"],
            "base_url": data.get("base_url"),
            "api_key_encrypted": data.get("api_key_encrypted"),
            "api_key_hash": data.get("api_key_hash"),
            "api_key_hint": data.get("api_key_hint"),
            "key_version": data.get("key_version", 1),
            "env_var_name": data.get("env_var_name"),
            "priority": data.get("priority", 100),
            "is_enabled": data.get("is_enabled", True),
            "status": data.get("status", "UNCONFIGURED"),
            "failure_count": data.get("failure_count", 0),
            "cooldown_until": data.get("cooldown_until"),
            "last_error": data.get("last_error"),
            "last_error_at": data.get("last_error_at"),
            "last_used_at": data.get("last_used_at"),
            "last_verified_at": data.get("last_verified_at"),
            "updated_by": data.get("updated_by"),
            "created_at": now,
            "updated_at": now,
        }
        self.providers[pid] = row
        return dict(row)

    async def update_provider(
        self, provider_id: uuid.UUID, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        row = self.providers.get(provider_id)
        if row is None:
            return None
        row.update(updates)
        row["updated_at"] = datetime.now(UTC)
        return dict(row)

    async def delete_provider(self, provider_id: uuid.UUID) -> dict[str, Any] | None:
        row = self.providers.pop(provider_id, None)
        return dict(row) if row is not None else None

    async def record_audit(
        self,
        *,
        actor_id: uuid.UUID,
        event_name: str,
        details: dict[str, Any],
    ) -> None:
        self.audit_logs.append(
            {
                "id": str(uuid.uuid4()),
                "actor_type": "human",
                "actor_id": str(actor_id),
                "event_name": event_name,
                "details": dict(details),
                "created_at": datetime.now(UTC).isoformat(),
            }
        )


def resolve_env_fallback_key(env_var_name: str | None) -> str | None:
    """Resolve optional non-blank fallback API key from environment variable."""
    if not env_var_name or not env_var_name.strip():
        return None
    val = os.environ.get(env_var_name.strip(), "").strip()
    if not val or (val.startswith("[") and val.endswith("]")):
        return None
    return val


def determine_key_source(row: dict[str, Any]) -> KeySource:
    if row.get("api_key_encrypted"):
        return "db"
    if resolve_env_fallback_key(row.get("env_var_name")):
        return "env"
    return "none"


def classify_provider_failure(
    exc: Exception,
    failure_count: int,
    *,
    now: datetime | None = None,
) -> tuple[ProviderStatus, datetime | None]:
    """Classify runtime failure into status + cooldown (quota/billing checked BEFORE generic 429)."""
    ts = now or datetime.now(UTC)
    status_code = getattr(exc, "status_code", None)
    if status_code is None:
        resp = getattr(exc, "response", None)
        status_code = getattr(resp, "status_code", None)

    msg = str(exc).lower()

    # 1. EXHAUSTED (HTTP 402 or quota/billing/credit exhausted) — checked BEFORE generic 429
    exhausted_markers = (
        "insufficient_quota",
        "quota exceeded",
        "quota exhausted",
        "billing",
        "credit exhausted",
        "out of credits",
        "payment required",
        "balance is insufficient",
    )
    if status_code == 402 or any(marker in msg for marker in exhausted_markers):
        return "EXHAUSTED", ts + timedelta(seconds=3600)

    # 2. INVALID_KEY (HTTP 401/403 or invalid key/unauthorized) — blocked until key replaced
    invalid_markers = (
        "invalid api key",
        "api key not valid",
        "api_key_invalid",
        "invalid_api_key",
        "unauthorized",
        "authentication failed",
        "forbidden",
    )
    if status_code in {401, 403} or any(marker in msg for marker in invalid_markers):
        return "INVALID_KEY", None

    # 3. RATE_LIMITED (HTTP 429 or rate limit / resource_exhausted)
    rate_markers = (
        "rate limit",
        "rate_limit",
        "resource_exhausted",
        "too many requests",
        "429",
    )
    if status_code == 429 or any(marker in msg for marker in rate_markers):
        return "RATE_LIMITED", ts + timedelta(seconds=60)

    # 4. Generic ERROR / timeout -> linear backoff min(30 * failure_count, 300)s
    backoff_seconds = min(30 * max(1, failure_count), 300)
    return "ERROR", ts + timedelta(seconds=backoff_seconds)


async def _invoke_gemini(api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response = await client.aio.models.generate_content(
        model=model,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.1,
        ),
    )
    text = getattr(response, "text", None)
    if not text:
        raise RuntimeError("Gemini returned an empty response")
    return str(text).strip()


async def _invoke_groq(api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    from groq import AsyncGroq

    client = AsyncGroq(api_key=api_key)
    response = await client.chat.completions.create(
        model=model,
        temperature=0.1,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    choices = getattr(response, "choices", None) or []
    if not choices or not getattr(choices[0].message, "content", None):
        raise RuntimeError("Groq returned an empty response")
    return str(choices[0].message.content).strip()


async def _invoke_openai_compatible(
    api_key: str,
    model: str,
    base_url: str,
    system_prompt: str,
    user_prompt: str,
    timeout: float,
) -> str:
    url = f"{base_url.rstrip('/')}/chat/completions"
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "temperature": 0.1,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
        )
        response.raise_for_status()
        data = response.json()
    choices = data.get("choices") or []
    if not choices or not choices[0].get("message", {}).get("content"):
        raise RuntimeError("OpenAI-compatible provider returned an empty response")
    return str(choices[0]["message"]["content"]).strip()


async def default_dispatch_provider(
    row: dict[str, Any],
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    *,
    timeout: float = 20.0,
) -> str:
    provider_type = row["provider_type"]
    model = row["model_name"]
    if provider_type == "gemini":
        return await asyncio.wait_for(
            _invoke_gemini(api_key, model, system_prompt, user_prompt),
            timeout=timeout,
        )
    if provider_type == "groq":
        return await asyncio.wait_for(
            _invoke_groq(api_key, model, system_prompt, user_prompt),
            timeout=timeout,
        )
    if provider_type == "openai_compatible":
        base_url = str(row.get("base_url") or "").strip()
        if not base_url:
            raise ValueError("openai_compatible provider requires a non-empty base_url")
        return await _invoke_openai_compatible(
            api_key, model, base_url, system_prompt, user_prompt, timeout=timeout
        )
    raise ValueError(f"Unsupported provider_type: {provider_type}")


class MultiProviderLLMRouter:
    """Routes LLM calls across enabled DB-managed providers ordered by priority ASC."""

    def __init__(
        self,
        repo: AIProviderRepository,
        *,
        timeout_seconds: float = 20.0,
        dispatcher: DynamicProviderCallable | None = None,
    ) -> None:
        self._repo = repo
        self._timeout = timeout_seconds
        self._dispatcher = dispatcher

    async def _call_provider(
        self,
        row: dict[str, Any],
        api_key: str,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        if self._dispatcher is not None:
            return await asyncio.wait_for(
                self._dispatcher(row, api_key, system_prompt, user_prompt),
                timeout=self._timeout,
            )
        return await default_dispatch_provider(
            row, api_key, system_prompt, user_prompt, timeout=self._timeout
        )

    async def generate(self, *, system_prompt: str, user_prompt: str) -> LLMResult:
        now = datetime.now(UTC)
        providers = await self._repo.list_providers(only_enabled=True)
        attempted_errors: list[str] = []
        first_failure_reason: str | None = None
        attempted_count = 0

        for row in providers:
            pid = row["id"]
            slug = row["slug"]
            status = row.get("status", "UNCONFIGURED")

            if not row.get("is_enabled", True):
                continue
            if status in {"INVALID_KEY", "DISABLED"}:
                continue

            cooldown_until = row.get("cooldown_until")
            if isinstance(cooldown_until, datetime) and cooldown_until > now:
                continue

            env_key = resolve_env_fallback_key(row.get("env_var_name"))
            encrypted_key = row.get("api_key_encrypted")

            # Skip UNCONFIGURED unless an env fallback or encrypted DB key is present
            if status == "UNCONFIGURED" and not encrypted_key and not env_key:
                continue

            # Resolve API key: DB encrypted -> env fallback -> empty
            api_key: str | None = None
            if encrypted_key:
                try:
                    api_key = decrypt_secret(encrypted_key)
                except (ValueError, RuntimeError) as exc:
                    sanitized = sanitize_error_message(str(exc))
                    await self._repo.update_provider(
                        pid,
                        {
                            "status": "INVALID_KEY",
                            "cooldown_until": None,
                            "last_error": sanitized,
                            "last_error_at": now,
                        },
                    )
                    log.warning("llm.provider_decrypt_failed", slug=slug, error=sanitized)
                    attempted_errors.append(f"{slug}: INVALID_KEY")
                    if first_failure_reason is None:
                        first_failure_reason = f"{slug}: {sanitized}"
                    continue
            elif env_key:
                api_key = env_key

            if not api_key or not api_key.strip():
                await self._repo.update_provider(
                    pid,
                    {
                        "status": "UNCONFIGURED",
                        "last_error": "API token is empty.",
                        "last_error_at": now,
                    },
                )
                log.warning("llm.provider_empty_token", slug=slug)
                attempted_errors.append(f"{slug}: UNCONFIGURED")
                continue

            attempted_count += 1
            try:
                content = await self._call_provider(row, api_key, system_prompt, user_prompt)
                await self._repo.update_provider(
                    pid,
                    {
                        "status": "AVAILABLE",
                        "failure_count": 0,
                        "cooldown_until": None,
                        "last_error": None,
                        "last_used_at": datetime.now(UTC),
                    },
                )
                return LLMResult(
                    content=content,
                    provider=slug,
                    model=row["model_name"],
                    used_fallback=attempted_count > 1 or first_failure_reason is not None,
                    fallback_reason=first_failure_reason,
                )
            except Exception as exc:
                next_failures = int(row.get("failure_count", 0)) + 1
                err_time = datetime.now(UTC)
                new_status, new_cooldown = classify_provider_failure(exc, next_failures, now=err_time)
                sanitized = sanitize_error_message(str(exc), secret=api_key)
                await self._repo.update_provider(
                    pid,
                    {
                        "status": new_status,
                        "failure_count": next_failures,
                        "cooldown_until": new_cooldown,
                        "last_error": sanitized,
                        "last_error_at": err_time,
                    },
                )
                log.warning(
                    "llm.provider_failed_falling_back",
                    slug=slug,
                    model=row["model_name"],
                    status=new_status,
                    failure_count=next_failures,
                    error=sanitized,
                )
                attempted_errors.append(f"{slug}: {new_status}")
                if first_failure_reason is None:
                    first_failure_reason = f"{slug} ({new_status}): {sanitized}"

        raise AllProvidersUnavailableError(
            "No available AI provider succeeded"
            + (f" ({'; '.join(attempted_errors)})" if attempted_errors else "")
        )


async def verify_provider_connection(
    repo: AIProviderRepository,
    row: dict[str, Any],
    *,
    timeout_seconds: float = 15.0,
    dispatcher: DynamicProviderCallable | None = None,
) -> AIProviderTestResult:
    """Execute a short connectivity ping against a single AI provider and persist verification status."""
    pid = row["id"]
    slug = row["slug"]
    now = datetime.now(UTC)

    encrypted_key = row.get("api_key_encrypted")
    env_key = resolve_env_fallback_key(row.get("env_var_name"))

    api_key: str | None = None
    if encrypted_key:
        try:
            api_key = decrypt_secret(encrypted_key)
        except (ValueError, RuntimeError) as exc:
            sanitized = sanitize_error_message(str(exc))
            await repo.update_provider(
                pid,
                {
                    "status": "INVALID_KEY",
                    "cooldown_until": None,
                    "last_error": sanitized,
                    "last_error_at": now,
                    "last_verified_at": now,
                },
            )
            return AIProviderTestResult(
                provider_id=pid,
                slug=slug,
                ok=False,
                status="INVALID_KEY",
                latency_ms=None,
                message=sanitized,
                verified_at=now,
            )
    elif env_key:
        api_key = env_key

    if not api_key:
        await repo.update_provider(
            pid,
            {
                "status": "UNCONFIGURED",
                "last_error": "API token is empty.",
                "last_error_at": now,
                "last_verified_at": now,
            },
        )
        return AIProviderTestResult(
            provider_id=pid,
            slug=slug,
            ok=False,
            status="UNCONFIGURED",
            latency_ms=None,
            message="API token is empty.",
            verified_at=now,
        )

    started = time.monotonic()
    try:
        if dispatcher is not None:
            await asyncio.wait_for(
                dispatcher(row, api_key, "Respond with OK.", "Ping"),
                timeout=timeout_seconds,
            )
        else:
            await default_dispatch_provider(
                row, api_key, "Respond with OK.", "Ping", timeout=timeout_seconds
            )
        latency_ms = int((time.monotonic() - started) * 1000)
        verified_at = datetime.now(UTC)
        next_status: ProviderStatus = "AVAILABLE" if row.get("is_enabled", True) else "DISABLED"
        await repo.update_provider(
            pid,
            {
                "status": next_status,
                "failure_count": 0,
                "cooldown_until": None,
                "last_error": None,
                "last_verified_at": verified_at,
            },
        )
        return AIProviderTestResult(
            provider_id=pid,
            slug=slug,
            ok=True,
            status=next_status,
            latency_ms=latency_ms,
            message="Connection verified successfully.",
            verified_at=verified_at,
        )
    except Exception as exc:
        latency_ms = int((time.monotonic() - started) * 1000)
        verified_at = datetime.now(UTC)
        next_failures = int(row.get("failure_count", 0)) + 1
        new_status, new_cooldown = classify_provider_failure(exc, next_failures, now=verified_at)
        sanitized = sanitize_error_message(str(exc), secret=api_key)
        await repo.update_provider(
            pid,
            {
                "status": new_status,
                "failure_count": next_failures,
                "cooldown_until": new_cooldown,
                "last_error": sanitized,
                "last_error_at": verified_at,
                "last_verified_at": verified_at,
            },
        )
        return AIProviderTestResult(
            provider_id=pid,
            slug=slug,
            ok=False,
            status=new_status,
            latency_ms=latency_ms,
            message=sanitized,
            verified_at=verified_at,
        )


class PerlicaLLMClient:
    """Resilient async LLM client supporting both DB-backed MultiProviderLLMRouter
    and direct Gemini primary + Groq fallback calls.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        gemini_caller: ProviderCallable | None = None,
        groq_caller: ProviderCallable | None = None,
        provider_repo: AIProviderRepository | None = None,
        dispatcher: DynamicProviderCallable | None = None,
    ) -> None:
        self._settings = settings
        self._gemini_caller = gemini_caller or self._call_gemini
        self._groq_caller = groq_caller or self._call_groq
        self._router = (
            MultiProviderLLMRouter(
                provider_repo,
                timeout_seconds=settings.llm_timeout_seconds,
                dispatcher=dispatcher,
            )
            if provider_repo is not None
            else None
        )

    @property
    def primary_model(self) -> str:
        return self._settings.gemini_model

    @property
    def fallback_model(self) -> str:
        return self._settings.groq_model

    async def _call_gemini(self, system_prompt: str, user_prompt: str, model: str) -> str:
        api_key = (
            self._settings.gemini_api_key.get_secret_value()
            if self._settings.gemini_api_key is not None
            else ""
        )
        if not api_key or api_key.startswith("["):
            raise RuntimeError("GEMINI_API_KEY is not configured")
        return await _invoke_gemini(api_key, model, system_prompt, user_prompt)

    async def _call_groq(self, system_prompt: str, user_prompt: str, model: str) -> str:
        api_key = (
            self._settings.groq_api_key.get_secret_value()
            if self._settings.groq_api_key is not None
            else ""
        )
        if not api_key or api_key.startswith("["):
            raise RuntimeError("GROQ_API_KEY is not configured")
        return await _invoke_groq(api_key, model, system_prompt, user_prompt)

    async def generate(self, *, system_prompt: str, user_prompt: str) -> LLMResult:
        if self._router is not None:
            return await self._router.generate(system_prompt=system_prompt, user_prompt=user_prompt)

        timeout = self._settings.llm_timeout_seconds
        primary_error: str | None = None

        try:
            content = await asyncio.wait_for(
                self._gemini_caller(system_prompt, user_prompt, self.primary_model),
                timeout=timeout,
            )
            return LLMResult(
                content=content,
                provider="gemini",
                model=self.primary_model,
                used_fallback=False,
            )
        except Exception as exc:
            primary_error = sanitize_error_message(f"{type(exc).__name__}: {exc}")
            log.warning(
                "llm.primary_failed_falling_back",
                primary_provider="gemini",
                primary_model=self.primary_model,
                fallback_provider="groq",
                fallback_model=self.fallback_model,
                reason=primary_error,
            )

        try:
            content = await asyncio.wait_for(
                self._groq_caller(system_prompt, user_prompt, self.fallback_model),
                timeout=timeout,
            )
            return LLMResult(
                content=content,
                provider="groq",
                model=self.fallback_model,
                used_fallback=True,
                fallback_reason=primary_error,
            )
        except Exception as exc:
            fallback_error = sanitize_error_message(f"{type(exc).__name__}: {exc}")
            log.error(
                "llm.all_providers_failed",
                primary_model=self.primary_model,
                fallback_model=self.fallback_model,
                primary_error=primary_error,
                fallback_error=fallback_error,
            )
            raise AllProvidersUnavailableError(
                f"Both primary ({self.primary_model}) and fallback ({self.fallback_model}) LLM calls failed"
            ) from exc
