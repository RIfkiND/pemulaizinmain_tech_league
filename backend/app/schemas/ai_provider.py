"""Form-ready Pydantic v2 schemas for multi-AI provider management.

SECURITY INVARIANT:
  `AIProviderOut` MUST NEVER expose `api_key`, `api_key_encrypted`, or `api_key_hash`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ProviderType = Literal["gemini", "groq", "openai_compatible"]
ProviderStatus = Literal[
    "AVAILABLE",
    "UNCONFIGURED",
    "RATE_LIMITED",
    "EXHAUSTED",
    "INVALID_KEY",
    "ERROR",
    "DISABLED",
]
KeySource = Literal["db", "env", "none"]


class AIProviderCreate(BaseModel):
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    display_name: str = Field(min_length=1, max_length=150)
    provider_type: ProviderType
    model_name: str = Field(min_length=1, max_length=150)
    base_url: str | None = Field(default=None, max_length=500)
    api_key: str | None = Field(default=None, max_length=2048)
    env_var_name: str | None = Field(default=None, max_length=100)
    priority: int = Field(default=100, ge=1, le=9999)
    is_enabled: bool = True


class AIProviderUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=150)
    provider_type: ProviderType | None = None
    model_name: str | None = Field(default=None, min_length=1, max_length=150)
    base_url: str | None = Field(default=None, max_length=500)
    api_key: str | None = Field(default=None, max_length=2048)
    env_var_name: str | None = Field(default=None, max_length=100)
    priority: int | None = Field(default=None, ge=1, le=9999)
    is_enabled: bool | None = None


class AIProviderOut(BaseModel):
    """Safe API response model — strictly omits raw, encrypted, and hashed API keys."""

    model_config = ConfigDict(extra="ignore")

    id: UUID
    slug: str
    display_name: str
    provider_type: ProviderType
    model_name: str
    base_url: str | None = None
    env_var_name: str | None = None
    priority: int
    is_enabled: bool
    has_api_key: bool
    key_source: KeySource
    api_key_hint: str | None = None
    status: ProviderStatus
    is_available: bool
    failure_count: int = 0
    cooldown_until: datetime | None = None
    last_error: str | None = None
    last_used_at: datetime | None = None
    last_verified_at: datetime | None = None
    updated_at: datetime


class AIProviderTestResult(BaseModel):
    provider_id: UUID
    slug: str
    ok: bool
    status: ProviderStatus
    latency_ms: int | None = None
    message: str
    verified_at: datetime
