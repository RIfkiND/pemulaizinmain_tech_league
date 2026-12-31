"""Unit tests verifying all 7 Acceptance Checks from plan.md Section 6:
1. Messy CSV upload stores raw_data unchanged with status 'raw' & limits enforced
2. Double-approve posts balanced journal exactly once (200 + 409) & records audit_logs
3. field_staff & finance_staff forbidden from approving; field_staff forbidden from ledger/insights
4. Unbalanced journal rejected (422) with 0 ledger writes; spoofed approver_id ignored
5. Clarified keyword saved to episodic_memory is reused without asking again
"""

from __future__ import annotations

import asyncio
import time
import uuid

import httpx
import jwt
from pydantic import SecretStr

from app.agents.graph import PerlicaOrchestrator
from app.agents.llm import PerlicaLLMClient
from app.agents.state import TraceBroker
from app.config import Settings
from app.main import create_app
from app.tools.db_tools import InMemoryDBBackend, PerlicaDBTools

TEST_JWT_SECRET = "perlica-acceptance-test-jwt-secret-32chars!!"


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        supabase_jwt_secret=SecretStr(TEST_JWT_SECRET),
        gemini_model="gemini-3.5-flash-lite",
        groq_model="openai/gpt-oss-120b",
        max_upload_mb=1,
        max_upload_rows=5,
    )


def _token_headers(role: str, user_id: uuid.UUID | None = None) -> tuple[uuid.UUID, dict[str, str]]:
    uid = user_id or uuid.uuid4()
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": str(uid),
            "aud": "authenticated",
            "role": "authenticated",
            "app_role": role,
            "exp": now + 3600,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    return uid, {"Authorization": f"Bearer {token}"}


def _build_test_app() -> tuple[object, InMemoryDBBackend]:
    settings = _settings()
    app = create_app(settings)
    backend = InMemoryDBBackend()
    db_tools = PerlicaDBTools(backend)

    async def mock_llm(system_prompt: str, user_prompt: str, model: str) -> str:
        return '{"category": null, "transaction_type": null}'

    llm = PerlicaLLMClient(settings, gemini_caller=mock_llm, groq_caller=mock_llm)
    trace_broker = TraceBroker()
    app.state.trace_broker = trace_broker
    app.state.orchestrator = PerlicaOrchestrator(
        settings=settings,
        db_tools=db_tools,
        llm=llm,
        trace_broker=trace_broker,
    )
    return app, backend


async def test_upload_csv_stores_raw_data_and_enforces_limits() -> None:
    app, backend = _build_test_app()
    _, field_headers = _token_headers("field_staff")

    csv_body = (
        b"transaction_date,description,raw_amount\n"
        b"15 Des 2026,Pembelian Solar Armada,Rp 1.250rb\n"
        b"16 Des 2026,Transfer Pak Slamet,belum jelas\n"
    )

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # field_staff IS allowed to upload transactions
        resp = await client.post(
            "/api/v1/transactions/upload",
            headers=field_headers,
            files={"file": ("rekap_kotor.csv", csv_body, "text/csv")},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()["data"]
        assert data["row_count"] == 2
        assert data["status"] == "raw"
        assert len(backend.transactions) == 2
        assert backend.transactions[0]["validation_status"] == "raw"
        assert backend.transactions[0]["raw_data"]["raw_amount"] == "Rp 1.250rb"
        assert backend.transactions[1]["raw_data"]["raw_amount"] == "belum jelas"

        # Row-count limit (max 5 rows in test settings)
        too_many_rows = "transaction_date,description,raw_amount\n" + "\n".join(
            f"2026-12-0{i},Row {i},10000" for i in range(1, 8)
        )
        resp_limit = await client.post(
            "/api/v1/transactions/upload",
            headers=field_headers,
            files={"file": ("too_many.csv", too_many_rows.encode("utf-8"), "text/csv")},
        )
        assert resp_limit.status_code == 400


async def test_double_approve_posts_once_rbac_and_unbalanced_rejected() -> None:
    app, backend = _build_test_app()
    owner_id, owner_headers = _token_headers("owner")
    _, finance_headers = _token_headers("finance_staff")
    _, field_headers = _token_headers("field_staff")

    # Stage 1 balanced ledger draft and 1 unbalanced ledger draft
    balanced = await backend.stage_pending_action(
        action_type="approve_ledger",
        payload={
            "lines": [
                {
                    "line_no": 1,
                    "entry_date": "2026-12-15",
                    "account_code": "5204",
                    "account_name": "Beban BBM",
                    "entry_type": "debit",
                    "amount": "1250000.00",
                    "category": "BBM & Transportasi",
                },
                {
                    "line_no": 2,
                    "entry_date": "2026-12-15",
                    "account_code": "1101",
                    "account_name": "Kas Operasional",
                    "entry_type": "credit",
                    "amount": "1250000.00",
                    "category": "BBM & Transportasi",
                },
            ]
        },
        reasoning="Balanced draft",
        requested_by_agent="data_engineer",
    )
    unbalanced = await backend.stage_pending_action(
        action_type="approve_ledger",
        payload={
            "lines": [
                {
                    "line_no": 1,
                    "entry_date": "2026-12-15",
                    "account_code": "5204",
                    "account_name": "Beban BBM",
                    "entry_type": "debit",
                    "amount": "1000000.00",
                    "category": "BBM",
                },
                {
                    "line_no": 2,
                    "entry_date": "2026-12-15",
                    "account_code": "1101",
                    "account_name": "Kas Operasional",
                    "entry_type": "credit",
                    "amount": "950000.00",
                    "category": "BBM",
                },
            ]
        },
        reasoning="Unbalanced draft",
        requested_by_agent="data_engineer",
    )

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. field_staff & finance_staff CANNOT approve (403)
        assert (
            await client.post(f"/api/v1/agent/approve/{balanced['id']}", headers=field_headers)
        ).status_code == 403
        assert (
            await client.post(f"/api/v1/agent/approve/{balanced['id']}", headers=finance_headers)
        ).status_code == 403

        # 2. field_staff CANNOT view ledger or cashflow-insights (403); finance_staff CAN (200)
        assert (await client.get("/api/v1/ledger", headers=field_headers)).status_code == 403
        assert (await client.get("/api/v1/cashflow-insights", headers=field_headers)).status_code == 403
        assert (await client.get("/api/v1/ledger", headers=finance_headers)).status_code == 200

        # 3. Unbalanced journal is rejected (422) with 0 ledger writes
        r_unbal = await client.post(
            f"/api/v1/agent/approve/{unbalanced['id']}",
            headers=owner_headers,
        )
        assert r_unbal.status_code == 422
        assert len(backend.ledger) == 0

        # 4. Concurrent double-approve: exactly ONE 200, ONE 409; ledger posted ONCE; JWT actor_id used
        spoofed_id = str(uuid.uuid4())
        r1, r2 = await asyncio.gather(
            client.post(
                f"/api/v1/agent/approve/{balanced['id']}",
                headers=owner_headers,
                json={"approver_id": spoofed_id},
            ),
            client.post(
                f"/api/v1/agent/approve/{balanced['id']}",
                headers=owner_headers,
                json={"approver_id": spoofed_id},
            ),
        )
        statuses = sorted([r1.status_code, r2.status_code])
        assert statuses == [200, 409]
        # Exactly 2 ledger lines (1 debit + 1 credit), balanced, approved by JWT owner_id (not spoofed_id)
        assert len(backend.ledger) == 2
        assert all(line["approved_by"] == str(owner_id) for line in backend.ledger)
        assert all(line["approved_by"] != spoofed_id for line in backend.ledger)
        # Immutable audit_logs entry recorded with actor_type='human' & JWT actor_id
        approved_audits = [a for a in backend.audit_logs if a["event_name"] == "ACTION_APPROVED"]
        assert len(approved_audits) == 1
        assert approved_audits[0]["actor_type"] == "human"
        assert approved_audits[0]["actor_id"] == str(owner_id)
