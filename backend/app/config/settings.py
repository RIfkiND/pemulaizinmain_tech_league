"""Environment-backed application configuration for PERLICA. No secrets in source."""

from __future__ import annotations

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_format: str = "console"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # PostgreSQL (Render 512 MB RAM safe pool sizing; cache=0 for Supavisor transaction pooler)
    database_url: str = "postgresql://postgres:postgres@localhost:54329/perlica"
    db_pool_min: int = 1
    db_pool_max: int = 5
    db_statement_cache_size: int = 0

    # Supabase Auth & JWT Verification (JWKS preferred in cloud; HS256 secret for local dev)
    supabase_url: str = ""
    supabase_anon_key: SecretStr = SecretStr("")
    supabase_jwks_url: str | None = None
    supabase_jwt_secret: SecretStr | None = None
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_issuer: str | None = None
    supabase_oauth_redirect_url: str | None = None
    supabase_oauth_state_secret: SecretStr | None = None
    supabase_oauth_providers: str = "google"
    supabase_auth_timeout_seconds: float = 10.0

    # App-layer AES-256-GCM master key (32-byte urlsafe base64)
    encryption_master_key: SecretStr | None = None

    # LLM Engine (Primary: Google Gemini, Fallback: Groq; optional fallbacks when DB key is NULL)
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-120b"
    llm_timeout_seconds: float = 20.0

    # Guardrails & Sandbox Limits (Render 512 MB Safe)
    max_upload_mb: int = 5
    max_upload_rows: int = 2000
    self_heal_max_retries: int = 3
    sandbox_timeout_seconds: float = 5.0

    @property
    def cors_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def supabase_oauth_providers_list(self) -> list[str]:
        return [
            p.strip().lower()
            for p in self.supabase_oauth_providers.split(",")
            if p.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
