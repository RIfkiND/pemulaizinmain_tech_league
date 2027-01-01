"""Unit tests for LangGraph multi-agent workflow, self-healing retry cap (max 3),
LLM fallback (Gemini -> Groq), Mandatory HITL staging, episodic memory, and SSE streaming.
"""

from __future__ import annotations

import time
import uuid

import httpx
import jwt
import pytest
from pydantic import SecretStr

from app.agents.graph import PerlicaOrchestrator
from app.agents.llm import PerlicaLLMClient
from app.agents.state import TraceBroker
from app.config import Settings
from app.main import create_app
from app.tools.db_tools import HITLViolationError, InMemoryDBBackend, PerlicaDBTools

TEST_JWT_SECRET = "perlica-test-jwt-secret-min-32-characters!!"


def _test_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        supabase_jwt_secret=SecretStr(TEST_JWT_SECRET),
        gemini_api_key=SecretStr("SUPER_SECRET_GEMINI_KEY_12345"),
        groq_api_key=SecretStr("SUPER_SECRET_GROQ_KEY_67890"),
        gemini_model="gemini-3.5-flash-lite",
        groq_model="openai/gpt-oss-120b",
        self_heal_max_retries=3,
        sandbox_timeout_seconds=5.0,
    )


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


async def test_llm_fallback_gemini_to_groq_logs_warning() -> None:
    settings = _test_settings()

    async def failing_gemini(system_prompt: str, user_prompt: str, model: str) -> str:
        raise TimeoutError("Gemini 503 timeout")

    async def working_groq(system_prompt: str, user_prompt: str, model: str) -> str:
        assert model == "openai/gpt-oss-120b"
        return "Analisis fallback dari Groq berhasil."

    client = PerlicaLLMClient(
        settings,
        gemini_caller=failing_gemini,
        groq_caller=working_groq,
    )
    result = await client.generate(system_prompt="sys", user_prompt="usr")
    assert result.provider == "groq"
    assert result.model == "openai/gpt-oss-120b"
    assert result.used_fallback is True
    assert "TimeoutError" in (result.fallback_reason or "")


async def test_self_healing_retry_cap_max_3_and_hitl_staging() -> None:
    settings = _test_settings()
    backend = InMemoryDBBackend()
    db_tools = PerlicaDBTools(backend)

    async def mock_llm(system_prompt: str, user_prompt: str, model: str) -> str:
        # Simulate LLM unable to resolve an ambiguous row
        return '{"category": null, "transaction_type": null}'

    llm = PerlicaLLMClient(settings, gemini_caller=mock_llm, groq_caller=mock_llm)
    orchestrator = PerlicaOrchestrator(settings=settings, db_tools=db_tools, llm=llm)

    raw_rows = [
        # Clean Indonesian formatted row -> should stage approve_ledger
        {
            "transaction_date": "15 Des 2026",
            "transaction_type": "expense",
            "category": "BBM & Transportasi",
            "description": "Pembelian Solar Armada Box B-9412-KQA",
            "raw_amount": "Rp 1.250rb",
        },
        # Unparseable/missing amount row -> must retry max 3 times then stage clarify_transaction
        {
            "transaction_date": "16 Des 2026",
            "description": "Transfer masuk Pak Slamet (nominal belum jelas)",
            "raw_amount": "belum jelas",
        },
    ]

    state = await orchestrator.run(run_type="upload_heal", raw_transactions=raw_rows)

    # Strictly capped at max 3 retries
    assert state["retry_count"] == 3
    retry_events = [e for e in state["trace_events"] if e["event_type"] == "self_heal_retry"]
    assert len(retry_events) == 3

    # Clean row normalized with exact Decimal; ambiguous row NOT fabricated
    assert len(state["cleaned_transactions"]) == 1
    assert state["cleaned_transactions"][0]["amount"] == "1250000.00"
    assert len(state["ambiguous_transactions"]) == 1

    # Mandatory HITL: NOTHING written directly to ledger; staged into pending_actions
    assert backend.ledger == []
    assert len(backend.pending_actions) == 2
    action_types = {a["action_type"] for a in backend.pending_actions}
    assert action_types == {"approve_ledger", "clarify_transaction"}
    assert all(a["status"] == "WAITING_APPROVAL" for a in backend.pending_actions)

    # Verify ledger draft is balanced (Debit == Credit)
    ledger_action = next(a for a in backend.pending_actions if a["action_type"] == "approve_ledger")
    assert ledger_action["payload"]["total_debit"] == "1250000.00"
    assert ledger_action["payload"]["total_credit"] == "1250000.00"


async def test_episodic_memory_auto_classifies_without_clarification() -> None:
    settings = _test_settings()
    backend = InMemoryDBBackend()
    db_tools = PerlicaDBTools(backend)

    # Save confirmed user rule into episodic_memory
    await db_tools.save_confirmed_rule(
        keyword="Pak Slamet",
        assigned_category="Penjualan Grosir",
        rule_description="Setoran rutin pelanggan grosir Pak Slamet",
    )

    async def mock_llm(system_prompt: str, user_prompt: str, model: str) -> str:
        return '{"category": null, "transaction_type": null}'

    llm = PerlicaLLMClient(settings, gemini_caller=mock_llm, groq_caller=mock_llm)
    orchestrator = PerlicaOrchestrator(settings=settings, db_tools=db_tools, llm=llm)

    state = await orchestrator.run(
        run_type="upload_heal",
        raw_transactions=[
            {
                "transaction_date": "2026-12-20",
                "description": "Transfer Masuk Bpk. Pak Slamet minggu 4",
                "raw_amount": "Rp 3,5jt",
            }
        ],
    )
    assert state["retry_count"] == 0
    assert len(state["ambiguous_transactions"]) == 0
    assert len(state["cleaned_transactions"]) == 1
    assert state["cleaned_transactions"][0]["category"] == "Penjualan Grosir"
    assert state["cleaned_transactions"][0]["amount"] == "3500000.00"
    assert all(a["action_type"] == "approve_ledger" for a in backend.pending_actions)


def test_hitl_guard_blocks_direct_ledger_and_cashflow_writes() -> None:
    db_tools = PerlicaDBTools(InMemoryDBBackend())
    with pytest.raises(HITLViolationError):
        db_tools.assert_write_allowed("ledger")
    with pytest.raises(HITLViolationError):
        db_tools.assert_write_allowed("cashflow_insights")


async def test_fastapi_plan_what_if_and_sse_trace_without_secret_leaks() -> None:
    settings = _test_settings()
    app = create_app(settings)
    backend = InMemoryDBBackend()
    db_tools = PerlicaDBTools(backend)

    async def mock_gemini(system_prompt: str, user_prompt: str, model: str) -> str:
        return "Narasi kausal grounded berdasarkan angka Python."

    llm = PerlicaLLMClient(settings, gemini_caller=mock_gemini, groq_caller=mock_gemini)
    trace_broker = TraceBroker(secrets_to_scrub=PerlicaOrchestrator._collect_secrets(settings))
    app.state.trace_broker = trace_broker
    app.state.orchestrator = PerlicaOrchestrator(
        settings=settings,
        db_tools=db_tools,
        llm=llm,
        trace_broker=trace_broker,
    )

    headers = _auth_headers(role="owner")
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Run diagnostic plan
        plan_resp = await client.post(
            "/api/v1/agent/plan",
            headers=headers,
            json={
                "instruction": "Analisis penurunan laba Desember dan buat rekomendasi efisiensi",
                "transactions": [
                    {
                        "transaction_date": "2026-11-10",
                        "transaction_type": "income",
                        "category": "Penjualan Grosir",
                        "amount": "50000000.00",
                    },
                    {
                        "transaction_date": "2026-11-15",
                        "transaction_type": "expense",
                        "category": "BBM & Transportasi",
                        "amount": "10000000.00",
                    },
                    {
                        "transaction_date": "2026-12-10",
                        "transaction_type": "income",
                        "category": "Penjualan Grosir",
                        "amount": "50000000.00",
                    },
                    {
                        "transaction_date": "2026-12-15",
                        "transaction_type": "expense",
                        "category": "BBM & Transportasi",
                        "amount": "18000000.00",
                    },
                ],
            },
        )
        assert plan_resp.status_code == 200, plan_resp.text
        plan_data = plan_resp.json()["data"]
        run_id = plan_data["run_id"]
        assert plan_data["analytics"]["latest_period"]["net_profit"] == "32000000.00"
        assert len(plan_data["pending_actions"]) >= 1
        assert all(a["status"] == "WAITING_APPROVAL" for a in plan_data["pending_actions"])
        # Zero direct mutations to ledger or cashflow_insights
        assert backend.ledger == []
        assert backend.cashflow_insights == []

        # 2. Stream SSE Glass-Box Reasoning Trace
        sse_resp = await client.get(f"/api/v1/agent/runs/{run_id}/stream", headers=headers)
        assert sse_resp.status_code == 200
        assert sse_resp.headers["content-type"].startswith("text/event-stream")
        body = sse_resp.text
        assert "event: step_started" in body
        assert "event: run_completed" in body
        assert "SUPER_SECRET_GEMINI_KEY_12345" not in body
        assert "SUPER_SECRET_GROQ_KEY_67890" not in body

        # 3. RBAC check: field_staff cannot call /agent/plan
        field_resp = await client.post(
            "/api/v1/agent/plan",
            headers=_auth_headers(role="field_staff"),
            json={"instruction": "Cek laba"},
        )
        assert field_resp.status_code == 403
        assert field_resp.headers["content-type"].startswith("application/problem+json")
