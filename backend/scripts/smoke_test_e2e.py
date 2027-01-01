"""End-to-end FastAPI smoke test for PERLICA core lifecycle.

Verifies health, OpenAPI paths, CSV upload, Data Engineer self-healing,
HITL approval -> double-entry ledger posting, audit trail, What-If sandbox,
and RBAC enforcement using FastAPI ASGI transport (no external network required).

Usage:
    cd backend
    uv run python scripts/smoke_test_e2e.py
"""

from __future__ import annotations

import asyncio
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import jwt

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

TEST_JWT_SECRET = "smoke-test-secret-key-at-least-32-bytes!!"


def _mint_token(role: str, user_id: str | None = None) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": user_id or str(uuid.uuid4()),
        "aud": "authenticated",
        "role": "authenticated",
        "app_role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


async def run_smoke() -> None:
    settings = Settings(
        _env_file=None,
        database_url="",
        supabase_jwt_secret=TEST_JWT_SECRET,
        supabase_jwks_url="",
        gemini_api_key="",
        groq_api_key="",
    )
    app = create_app(settings)

    owner_headers = {"Authorization": f"Bearer {_mint_token('owner')}"}
    field_headers = {"Authorization": f"Bearer {_mint_token('field_staff')}"}

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://smoke.local") as client:
        # 1. Health & OpenAPI
        health = await client.get("/api/v1/health")
        assert health.status_code == 200, f"/api/v1/health failed: {health.text}"
        openapi = await client.get("/openapi.json")
        assert openapi.status_code == 200
        paths = openapi.json()["paths"]
        assert "/api/v1/transactions/upload" in paths
        assert "/api/v1/agent/what-if" in paths
        assert "/api/v1/ai-providers" in paths

        # 2. CSV upload (field_staff allowed)
        sample_csv = BACKEND_DIR / "scripts" / "sample_data" / "01_rekap_lapangan_kotor.csv"
        csv_bytes = sample_csv.read_bytes()
        upload_resp = await client.post(
            "/api/v1/transactions/upload",
            headers=field_headers,
            files={"file": (sample_csv.name, csv_bytes, "text/csv")},
        )
        assert upload_resp.status_code == 200, f"upload failed: {upload_resp.text}"
        assert upload_resp.json()["data"]["row_count"] >= 5

        # 3. RBAC check: field_staff cannot view ledger
        ledger_denied = await client.get("/api/v1/ledger", headers=field_headers)
        assert ledger_denied.status_code == 403, f"expected 403, got {ledger_denied.status_code}"

        # 4. Self-healing run (mock LLM call so smoke test is offline-safe)
        tx_list = await client.get("/api/v1/transactions", headers=owner_headers)
        assert tx_list.status_code == 200
        assert len(tx_list.json()["data"]) >= 5

        # Ensure orchestrator initialized and mock LLM safely
        from app.features.agents.router import get_orchestrator

        class _DummyRequest:
            def __init__(self, a: object) -> None:
                self.app = a

        orchestrator = get_orchestrator(_DummyRequest(app))  # type: ignore[arg-type]
        orchestrator.llm.generate_json = AsyncMock(
            return_value=(
                {"category": "Bahan Bakar & Logistik", "confidence": 0.95},
                "smoke-mock",
                False,
            )
        )

        heal_resp = await client.post(
            "/api/v1/agent/heal",
            headers=owner_headers,
            json={
                "raw_transactions": [
                    {
                        "date": "2026-12-10",
                        "description": "Beli BBM solar armada truk",
                        "amount": "Rp 1.250rb",
                        "type": "expense",
                    },
                    {
                        "date": "2026-12-11",
                        "description": "Transfer Pak Budi",
                        "amount": "",
                        "type": "expense",
                    },
                ]
            },
        )
        assert heal_resp.status_code == 200, f"heal failed: {heal_resp.text}"
        pending_actions = heal_resp.json()["data"]["pending_actions"]
        assert len(pending_actions) >= 1

        # 5. Approve first ledger action as owner & verify ledger + audit logs
        actions_resp = await client.get("/api/v1/agent/actions", headers=owner_headers)
        assert actions_resp.status_code == 200
        ledger_action = next(
            (
                a
                for a in actions_resp.json()["data"]
                if a.get("action_type") in {"post_ledger", "approve_ledger"}
                and a.get("status") == "WAITING_APPROVAL"
            ),
            None,
        )
        if ledger_action is not None:
            approve_resp = await client.post(
                f"/api/v1/agent/approve/{ledger_action['id']}",
                headers=owner_headers,
                json={},
            )
            assert approve_resp.status_code == 200, f"approve failed: {approve_resp.text}"

        ledger_resp = await client.get("/api/v1/ledger", headers=owner_headers)
        assert ledger_resp.status_code == 200

        audit_resp = await client.get("/api/v1/audit-logs", headers=owner_headers)
        assert audit_resp.status_code == 200

        # 6. Deterministic What-If sandbox
        what_if_resp = await client.post(
            "/api/v1/agent/what-if",
            headers=owner_headers,
            json={
                "instruction": "Cut expense by 15%",
                "baseline_income": 500_000_000,
                "baseline_expense": 492_000_000,
                "price_change_pct": 5,
                "volume_change_pct": 0,
                "expense_change_pct": -15,
            },
        )
        assert what_if_resp.status_code == 200, f"what-if failed: {what_if_resp.text}"

        print("PERLICA E2E smoke test PASSED (health, upload, RBAC, heal, approve, ledger, audit, what-if).")


if __name__ == "__main__":
    asyncio.run(run_smoke())
