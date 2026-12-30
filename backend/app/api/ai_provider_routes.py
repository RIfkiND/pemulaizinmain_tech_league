"""Owner-protected FastAPI routes for multi-AI provider management."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

import asyncpg
import structlog
from fastapi import APIRouter, Depends, Request, Response, status

from app.agents.llm import (
    AIProviderRepository,
    InMemoryAIProviderRepository,
    PostgresAIProviderRepository,
    determine_key_source,
    resolve_env_fallback_key,
    verify_provider_connection,
)
from app.config import Database
from app.core.crypto import KEY_VERSION, encrypt_secret, hash_secret, mask_secret
from app.errors import BadRequest, Conflict, NotFound, PolicyDenied
from app.features.auth.jwt import CurrentUser, Principal
from app.schemas.ai_provider import (
    AIProviderCreate,
    AIProviderOut,
    AIProviderTestResult,
    AIProviderUpdate,
    ProviderStatus,
)

log = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/v1/ai-providers", tags=["ai-providers"])


async def require_owner(user: CurrentUser) -> Principal:
    """Enforce owner-only RBAC for AI provider management."""
    app_role = user.claims.get("app_role") or user.claims.get("user_role")
    if str(app_role or "").lower() != "owner":
        raise PolicyDenied("Only 'owner' users may manage AI providers")
    return user


OwnerUser = Annotated[Principal, Depends(require_owner)]


def get_ai_provider_repo(request: Request) -> AIProviderRepository:
    existing: AIProviderRepository | None = getattr(request.app.state, "ai_provider_repo", None)
    if existing is not None:
        return existing

    db: Database | None = getattr(request.app.state, "db", None)
    if db is not None and db.pool is not None:
        repo: AIProviderRepository = PostgresAIProviderRepository(db)
    else:
        log.warning("ai_providers.using_in_memory_repo", reason="database_pool_not_connected")
        repo = InMemoryAIProviderRepository()

    request.app.state.ai_provider_repo = repo
    return repo


ProviderRepoDep = Annotated[AIProviderRepository, Depends(get_ai_provider_repo)]


def _compute_initial_status(
    *,
    is_enabled: bool,
    has_db_key: bool,
    env_var_name: str | None,
) -> ProviderStatus:
    if not is_enabled:
        return "DISABLED"
    if has_db_key or resolve_env_fallback_key(env_var_name):
        return "AVAILABLE"
    return "UNCONFIGURED"


def _row_to_out(row: dict[str, Any]) -> AIProviderOut:
    now = datetime.now(UTC)
    key_source = determine_key_source(row)
    has_api_key = key_source != "none"
    cooldown_until = row.get("cooldown_until")
    in_cooldown = isinstance(cooldown_until, datetime) and cooldown_until > now
    is_enabled = bool(row.get("is_enabled", True))
    curr_status: ProviderStatus = row.get("status", "UNCONFIGURED")
    is_available = is_enabled and has_api_key and curr_status == "AVAILABLE" and not in_cooldown

    return AIProviderOut(
        id=row["id"] if isinstance(row["id"], UUID) else UUID(str(row["id"])),
        slug=row["slug"],
        display_name=row["display_name"],
        provider_type=row["provider_type"],
        model_name=row["model_name"],
        base_url=row.get("base_url"),
        env_var_name=row.get("env_var_name"),
        priority=int(row.get("priority", 100)),
        is_enabled=is_enabled,
        has_api_key=has_api_key,
        key_source=key_source,
        api_key_hint=row.get("api_key_hint"),
        status=curr_status,
        is_available=is_available,
        failure_count=int(row.get("failure_count", 0)),
        cooldown_until=cooldown_until,
        last_error=row.get("last_error"),
        last_used_at=row.get("last_used_at"),
        last_verified_at=row.get("last_verified_at"),
        updated_at=row.get("updated_at") or now,
    )


def _audit_metadata(row: dict[str, Any]) -> dict[str, Any]:
    """Safe audit metadata — NEVER includes plaintext or encrypted API keys."""
    return {
        "provider_id": str(row["id"]),
        "slug": row["slug"],
        "status": row.get("status"),
        "api_key_hint": row.get("api_key_hint"),
        "api_key_hash": row.get("api_key_hash"),
    }


@router.get("", response_model=list[AIProviderOut])
async def list_ai_providers(
    user: OwnerUser,
    repo: ProviderRepoDep,
) -> list[AIProviderOut]:
    rows = await repo.list_providers(only_enabled=False)
    return [_row_to_out(row) for row in rows]


@router.post("", response_model=AIProviderOut, status_code=status.HTTP_201_CREATED)
async def create_ai_provider(
    payload: AIProviderCreate,
    user: OwnerUser,
    repo: ProviderRepoDep,
) -> AIProviderOut:
    cleaned_base_url = payload.base_url.strip() if payload.base_url else None
    if payload.provider_type == "openai_compatible" and not cleaned_base_url:
        raise BadRequest("base_url is required and must be non-blank for 'openai_compatible' providers")

    existing = await repo.get_by_slug(payload.slug)
    if existing is not None:
        raise Conflict(f"AI provider with slug '{payload.slug}' already exists")

    cleaned_key = payload.api_key.strip() if payload.api_key else ""
    api_key_encrypted: str | None = None
    api_key_hash: str | None = None
    api_key_hint: str | None = None
    if cleaned_key:
        api_key_encrypted = encrypt_secret(cleaned_key)
        api_key_hash = hash_secret(cleaned_key)
        api_key_hint = mask_secret(cleaned_key)

    cleaned_env = payload.env_var_name.strip() if payload.env_var_name else None
    initial_status = _compute_initial_status(
        is_enabled=payload.is_enabled,
        has_db_key=bool(api_key_encrypted),
        env_var_name=cleaned_env,
    )

    try:
        created = await repo.create_provider(
            {
                "slug": payload.slug,
                "display_name": payload.display_name.strip(),
                "provider_type": payload.provider_type,
                "model_name": payload.model_name.strip(),
                "base_url": cleaned_base_url,
                "api_key_encrypted": api_key_encrypted,
                "api_key_hash": api_key_hash,
                "api_key_hint": api_key_hint,
                "key_version": KEY_VERSION,
                "env_var_name": cleaned_env,
                "priority": payload.priority,
                "is_enabled": payload.is_enabled,
                "status": initial_status,
                "updated_by": user.user_id,
            }
        )
    except asyncpg.UniqueViolationError as exc:
        raise Conflict(f"AI provider with slug '{payload.slug}' already exists") from exc

    await repo.record_audit(
        actor_id=user.user_id,
        event_name="ai_provider.created",
        details=_audit_metadata(created),
    )
    return _row_to_out(created)


@router.patch("/{provider_id}", response_model=AIProviderOut)
async def update_ai_provider(
    provider_id: UUID,
    payload: AIProviderUpdate,
    user: OwnerUser,
    repo: ProviderRepoDep,
) -> AIProviderOut:
    existing = await repo.get_provider(provider_id)
    if existing is None:
        raise NotFound(f"AI provider '{provider_id}' not found")

    fields_set = payload.model_fields_set
    updates: dict[str, Any] = {"updated_by": user.user_id}

    next_type = (
        payload.provider_type
        if "provider_type" in fields_set and payload.provider_type
        else existing["provider_type"]
    )
    if "provider_type" in fields_set and payload.provider_type is not None:
        updates["provider_type"] = payload.provider_type

    if "base_url" in fields_set:
        cleaned_base_url = payload.base_url.strip() if payload.base_url else None
        updates["base_url"] = cleaned_base_url
    else:
        cleaned_base_url = existing.get("base_url")

    if next_type == "openai_compatible" and not (cleaned_base_url and str(cleaned_base_url).strip()):
        raise BadRequest("base_url is required and must be non-blank for 'openai_compatible' providers")

    if "display_name" in fields_set and payload.display_name is not None:
        updates["display_name"] = payload.display_name.strip()
    if "model_name" in fields_set and payload.model_name is not None:
        updates["model_name"] = payload.model_name.strip()
    if "priority" in fields_set and payload.priority is not None:
        updates["priority"] = payload.priority

    if "env_var_name" in fields_set:
        next_env = payload.env_var_name.strip() if payload.env_var_name else None
        updates["env_var_name"] = next_env
    else:
        next_env = existing.get("env_var_name")

    if "is_enabled" in fields_set and payload.is_enabled is not None:
        next_enabled = payload.is_enabled
        updates["is_enabled"] = next_enabled
    else:
        next_enabled = bool(existing.get("is_enabled", True))

    # Strict `api_key` semantics via `payload.model_fields_set`
    if "api_key" in fields_set:
        raw_key = payload.api_key.strip() if isinstance(payload.api_key, str) else ""
        if not raw_key:
            # Explicit clear ("" or null)
            updates["api_key_encrypted"] = None
            updates["api_key_hash"] = None
            updates["api_key_hint"] = None
            updates["status"] = _compute_initial_status(
                is_enabled=next_enabled,
                has_db_key=False,
                env_var_name=next_env,
            )
        else:
            # Replace key with new AES-256-GCM ciphertext + HMAC-SHA256 hash + masked hint
            updates["api_key_encrypted"] = encrypt_secret(raw_key)
            updates["api_key_hash"] = hash_secret(raw_key)
            updates["api_key_hint"] = mask_secret(raw_key)
            updates["key_version"] = KEY_VERSION
            updates["failure_count"] = 0
            updates["cooldown_until"] = None
            updates["last_error"] = None
            updates["last_error_at"] = None
            updates["status"] = "AVAILABLE" if next_enabled else "DISABLED"
    elif "is_enabled" in fields_set and payload.is_enabled is not None:
        # Toggling `is_enabled` without touching stored key
        has_db_key = bool(existing.get("api_key_encrypted"))
        if not next_enabled:
            updates["status"] = "DISABLED"
        else:
            if existing.get("status") in {"DISABLED", "UNCONFIGURED"}:
                updates["status"] = _compute_initial_status(
                    is_enabled=True,
                    has_db_key=has_db_key,
                    env_var_name=next_env,
                )

    updated = await repo.update_provider(provider_id, updates)
    assert updated is not None
    await repo.record_audit(
        actor_id=user.user_id,
        event_name="ai_provider.updated",
        details=_audit_metadata(updated),
    )
    return _row_to_out(updated)


@router.post("/{provider_id}/test", response_model=AIProviderTestResult)
async def test_ai_provider(
    provider_id: UUID,
    request: Request,
    user: OwnerUser,
    repo: ProviderRepoDep,
) -> AIProviderTestResult:
    row = await repo.get_provider(provider_id)
    if row is None:
        raise NotFound(f"AI provider '{provider_id}' not found")

    dispatcher = getattr(request.app.state, "ai_provider_dispatcher", None)
    return await verify_provider_connection(repo, row, dispatcher=dispatcher)


@router.delete("/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ai_provider(
    provider_id: UUID,
    user: OwnerUser,
    repo: ProviderRepoDep,
) -> Response:
    deleted = await repo.delete_provider(provider_id)
    if deleted is None:
        raise NotFound(f"AI provider '{provider_id}' not found")

    await repo.record_audit(
        actor_id=user.user_id,
        event_name="ai_provider.deleted",
        details=_audit_metadata(deleted),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
