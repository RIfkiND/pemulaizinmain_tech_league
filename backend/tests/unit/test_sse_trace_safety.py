"""Unit tests for Glass-Box SSE trace secret scrubbing, streaming endpoint safety,
and sequential PostgreSQL migration / docker-compose hygiene (`0001`..`0007`).
"""

from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path

import httpx
import jwt
from pydantic import SecretStr

from app.agents.state import TraceBroker
from app.config import Settings
from app.main import create_app

BACKEND_ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = BACKEND_ROOT / "supabase" / "migrations"
LOCAL_SHIM_FILE = BACKEND_ROOT / "supabase" / "local" / "00_supabase_shim.sql"
DOCKER_COMPOSE_FILE = BACKEND_ROOT / "docker-compose.local.yml"

SSE_TEST_JWT_SECRET = "perlica-sse-secret-jwt-key-minimum-32-chars!!"
SSE_GEMINI_SECRET = "AIzaSyPerlicaSecretGeminiKey99887766"
SSE_GROQ_SECRET = "gsk_PerlicaSecretGroqFallbackKey55443322"
SSE_ANON_SECRET = "sb_publishable_PerlicaAnonSecretKey112233"
SSE_MASTER_KEY = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
SSE_DB_URL = "postgresql://perlica_admin:UltraSecretDbPass99@db.internal:5432/perlica"


def _make_sse_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=SSE_DB_URL,
        supabase_jwt_secret=SecretStr(SSE_TEST_JWT_SECRET),
        supabase_anon_key=SecretStr(SSE_ANON_SECRET),
        encryption_master_key=SecretStr(SSE_MASTER_KEY),
        gemini_api_key=SecretStr(SSE_GEMINI_SECRET),
        groq_api_key=SecretStr(SSE_GROQ_SECRET),
    )


def _mint_sse_jwt() -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "aud": "authenticated",
            "role": "authenticated",
            "app_role": "owner",
            "iat": now,
            "exp": now + 3600,
        },
        SSE_TEST_JWT_SECRET,
        algorithm="HS256",
    )


def test_trace_broker_scrubs_secrets_across_summaries_and_nested_metadata() -> None:
    all_secrets = [
        SSE_DB_URL,
        SSE_TEST_JWT_SECRET,
        SSE_GEMINI_SECRET,
        SSE_GROQ_SECRET,
        SSE_ANON_SECRET,
        SSE_MASTER_KEY,
    ]
    broker = TraceBroker(secrets_to_scrub=all_secrets)
    run_id = str(uuid.uuid4())

    event = broker.emit(
        run_id=run_id,
        agent="orchestrator",
        event_type="tool_called",
        summary=(
            f"Calling provider with key={SSE_GEMINI_SECRET} fallback={SSE_GROQ_SECRET} "
            f"on dsn={SSE_DB_URL}"
        ),
        metadata={
            "jwt_secret": SSE_TEST_JWT_SECRET,
            "nested": {
                "anon": SSE_ANON_SECRET,
                "list_payload": [f"master={SSE_MASTER_KEY}", "safe_token"],
            },
            "retry": 1,
        },
    )

    serialized = json.dumps(event.model_dump())
    for secret_value in all_secrets:
        assert secret_value not in serialized, f"Leaked secret in TraceEvent: {secret_value}"
    assert "[REDACTED]" in event.summary
    assert event.metadata["jwt_secret"] == "[REDACTED]"
    assert event.metadata["nested"]["anon"] == "[REDACTED]"
    assert event.metadata["nested"]["list_payload"] == ["master=[REDACTED]", "safe_token"]


async def test_sse_stream_endpoint_enforces_auth_and_never_leaks_configured_secrets() -> None:
    settings = _make_sse_settings()
    app = create_app(settings)
    broker: TraceBroker = app.state.trace_broker

    run_id = str(uuid.uuid4())
    broker.emit(
        run_id=run_id,
        agent="data_engineer",
        event_type="step_started",
        summary=f"Starting healing pass (gemini={SSE_GEMINI_SECRET}, db={SSE_DB_URL})",
        metadata={"groq": SSE_GROQ_SECRET, "jwt": SSE_TEST_JWT_SECRET, "anon": SSE_ANON_SECRET},
    )
    broker.emit(
        run_id=run_id,
        agent="orchestrator",
        event_type="run_completed",
        summary="Completed multi-agent run safely.",
        metadata={"cleaned_rows": 10},
    )

    token = _mint_sse_jwt()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Missing token rejected with 401 RFC 7807
        unauth_res = await client.get(f"/api/v1/agent/runs/{run_id}/stream")
        assert unauth_res.status_code == 401

        # 2. Unknown run_id rejected with 404 RFC 7807
        missing_res = await client.get(
            f"/api/v1/agent/runs/{uuid.uuid4()}/stream",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert missing_res.status_code == 404

        # 3. Authenticated SSE stream via query token (?token=...) for browser EventSource
        stream_res = await client.get(
            f"/api/v1/agent/runs/{run_id}/stream",
            params={"token": token},
        )
        assert stream_res.status_code == 200
        assert stream_res.headers["content-type"].startswith("text/event-stream")
        raw_stream = stream_res.text

    for secret_value in (
        SSE_DB_URL,
        SSE_TEST_JWT_SECRET,
        SSE_GEMINI_SECRET,
        SSE_GROQ_SECRET,
        SSE_ANON_SECRET,
    ):
        assert secret_value not in raw_stream

    # Verify standard SSE wire format (`id:`, `event:`, `data:` JSON)
    frames = [block.strip() for block in raw_stream.strip().split("\n\n") if block.strip()]
    assert len(frames) == 2
    parsed_events = []
    for frame in frames:
        lines = frame.splitlines()
        assert lines[0].startswith("id: ")
        assert lines[1].startswith("event: ")
        assert lines[2].startswith("data: ")
        parsed_events.append(json.loads(lines[2].removeprefix("data: ")))

    assert [e["seq"] for e in parsed_events] == [1, 2]
    assert [e["event_type"] for e in parsed_events] == ["step_started", "run_completed"]


def test_migration_chain_has_unique_sequential_prefixes_valid_sql_and_docker_mounts() -> None:
    sql_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    filenames = [f.name for f in sql_files]

    expected_filenames = [
        "0001_init_perlica_schema.sql",
        "0002_ai_providers.sql",
        "0003_rls_and_rbac_helpers.sql",
        "0004_upload_batches_and_memory_lookup.sql",
        "0005_atomic_approval_and_no_auto_role.sql",
        "0006_cashflow_summary_and_agent_runs.sql",
        "0007_immutable_audit_and_ledger_triggers.sql",
        "0008_workspaces_invitations_and_user_role.sql",
    ]
    assert filenames == expected_filenames

    # Verify unique sequential numeric prefixes 0001..0008
    prefixes = [name.split("_", 1)[0] for name in filenames]
    assert len(prefixes) == len(set(prefixes))
    assert prefixes == [f"{i:04d}" for i in range(1, 9)]

    # Verify SQL hygiene across local shim + all 7 migrations
    for sql_path in [LOCAL_SHIM_FILE, *sql_files]:
        content = sql_path.read_text(encoding="utf-8")
        assert "`" not in content, f"MySQL backtick found in {sql_path.name}"
        assert not re.search(r"\bAUTO_INCREMENT\b", content, re.IGNORECASE)
        dollar_quote_count = len(re.findall(r"\$\$", content))
        assert dollar_quote_count % 2 == 0, f"Unbalanced $$ in {sql_path.name}"
        assert content.count("(") == content.count(")"), f"Unbalanced parens in {sql_path.name}"

    # Verify docker-compose.local.yml mounts local shim + every migration in order
    compose_text = DOCKER_COMPOSE_FILE.read_text(encoding="utf-8")
    assert "./supabase/local/00_supabase_shim.sql:" in compose_text
    last_pos = -1
    for name in expected_filenames:
        marker = f"./supabase/migrations/{name}:"
        pos = compose_text.find(marker)
        assert pos > last_pos, f"Migration {name} missing or out of order in docker-compose.local.yml"
        last_pos = pos
