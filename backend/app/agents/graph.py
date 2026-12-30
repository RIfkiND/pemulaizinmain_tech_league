"""LangGraph multi-agent orchestrator wiring Data Engineer, Economist, and Business Advisor."""

from __future__ import annotations

import uuid
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents.advisor_agent import make_advisor_decompose_node, make_advisor_recommend_node
from app.agents.data_agent import make_data_engineer_node
from app.agents.economist_agent import make_economist_node
from app.agents.llm import PerlicaLLMClient
from app.agents.state import PerlicaAgentState, RunType, TraceBroker
from app.config import Settings
from app.tools.db_tools import PerlicaDBTools


def build_perlica_graph(
    *,
    db_tools: PerlicaDBTools,
    llm: PerlicaLLMClient,
    trace_broker: TraceBroker,
    sandbox_timeout: float = 5.0,
):
    """Compile the PERLICA LangGraph StateGraph with bounded self-healing retry loop."""
    graph = StateGraph(PerlicaAgentState)

    data_node = make_data_engineer_node(db_tools=db_tools, llm=llm, trace_broker=trace_broker)
    decompose_node = make_advisor_decompose_node(trace_broker=trace_broker)
    economist_node = make_economist_node(
        db_tools=db_tools,
        llm=llm,
        trace_broker=trace_broker,
        sandbox_timeout=sandbox_timeout,
    )
    advisor_node = make_advisor_recommend_node(
        db_tools=db_tools,
        llm=llm,
        trace_broker=trace_broker,
    )

    graph.add_node("data_engineer", data_node)
    graph.add_node("advisor_decompose", decompose_node)
    graph.add_node("economist", economist_node)
    graph.add_node("business_advisor", advisor_node)

    def _route_entry(state: PerlicaAgentState) -> str:
        run_type = state.get("run_type", "diagnostic_plan")
        if run_type == "upload_heal":
            return "data_engineer"
        if run_type == "what_if":
            return "economist"
        return "advisor_decompose"

    def _route_data_retry(state: PerlicaAgentState) -> str:
        if state.get("needs_retry") and int(state.get("retry_count", 0)) <= int(state.get("max_retries", 3)):
            return "data_engineer"
        return END

    def _route_after_economist(state: PerlicaAgentState) -> str:
        if state.get("run_type") == "diagnostic_plan":
            return "business_advisor"
        return END

    graph.add_conditional_edges(
        START,
        _route_entry,
        {
            "data_engineer": "data_engineer",
            "advisor_decompose": "advisor_decompose",
            "economist": "economist",
        },
    )
    graph.add_conditional_edges(
        "data_engineer",
        _route_data_retry,
        {
            "data_engineer": "data_engineer",
            END: END,
        },
    )
    graph.add_edge("advisor_decompose", "economist")
    graph.add_conditional_edges(
        "economist",
        _route_after_economist,
        {
            "business_advisor": "business_advisor",
            END: END,
        },
    )
    graph.add_edge("business_advisor", END)

    return graph.compile()


class PerlicaOrchestrator:
    """High-level entry point to invoke PERLICA LangGraph runs and stream Glass-Box traces."""

    def __init__(
        self,
        *,
        settings: Settings,
        db_tools: PerlicaDBTools,
        llm: PerlicaLLMClient | None = None,
        trace_broker: TraceBroker | None = None,
    ) -> None:
        self.settings = settings
        self.db_tools = db_tools
        self.llm = llm or PerlicaLLMClient(settings)
        self.trace_broker = trace_broker or TraceBroker(secrets_to_scrub=self._collect_secrets(settings))
        self._graph = build_perlica_graph(
            db_tools=self.db_tools,
            llm=self.llm,
            trace_broker=self.trace_broker,
            sandbox_timeout=settings.sandbox_timeout_seconds,
        )

    @staticmethod
    def _collect_secrets(settings: Settings) -> list[str]:
        secrets: list[str] = [settings.database_url]
        for secret_field in (
            settings.gemini_api_key,
            settings.groq_api_key,
            settings.supabase_jwt_secret,
            settings.supabase_anon_key,
        ):
            if secret_field is not None:
                val = secret_field.get_secret_value()
                if val:
                    secrets.append(val)
        return secrets

    async def run(
        self,
        *,
        run_type: RunType,
        instruction: str = "",
        raw_transactions: list[dict[str, Any]] | None = None,
        historical_transactions: list[dict[str, Any]] | None = None,
        episodic_memory_rules: list[dict[str, Any]] | None = None,
        what_if_params: dict[str, Any] | None = None,
        max_retries: int | None = None,
        run_id: str | None = None,
    ) -> PerlicaAgentState:
        resolved_run_id = run_id or str(uuid.uuid4())
        retry_cap = self.settings.self_heal_max_retries if max_retries is None else max_retries

        self.trace_broker.emit(
            run_id=resolved_run_id,
            agent="orchestrator",
            event_type="step_started",
            summary=f"Memulai orkestrasi multi-agen PERLICA ({run_type})",
            metadata={"run_type": run_type, "max_retries": retry_cap},
        )

        initial_state: PerlicaAgentState = {
            "run_id": resolved_run_id,
            "run_type": run_type,
            "instruction": instruction,
            "raw_transactions": list(raw_transactions or []),
            "historical_transactions": list(historical_transactions or []),
            "episodic_memory_rules": list(episodic_memory_rules or []),
            "cleaned_transactions": [],
            "ambiguous_transactions": [],
            "duplicate_transactions": [],
            "retry_count": 0,
            "max_retries": retry_cap,
            "needs_retry": False,
            "subtasks": [],
            "analytics": {},
            "what_if_params": dict(what_if_params or {}),
            "what_if_result": {},
            "causal_summary": "",
            "recommendations": [],
            "pending_actions": [],
            "trace_events": [],
            "model_used": self.llm.primary_model,
            "used_fallback": False,
            "error": None,
        }

        try:
            final_state: PerlicaAgentState = await self._graph.ainvoke(initial_state)
        except Exception as exc:
            self.trace_broker.emit(
                run_id=resolved_run_id,
                agent="orchestrator",
                event_type="run_failed",
                summary=f"Orkestrasi gagal: {exc}",
                metadata={"error_type": type(exc).__name__},
            )
            raise

        if final_state.get("error"):
            if not self.trace_broker.is_completed(resolved_run_id):
                self.trace_broker.emit(
                    run_id=resolved_run_id,
                    agent="orchestrator",
                    event_type="run_failed",
                    summary=f"Orkestrasi berhenti dengan kesalahan: {final_state['error']}",
                    metadata={},
                )
        else:
            self.trace_broker.emit(
                run_id=resolved_run_id,
                agent="orchestrator",
                event_type="run_completed",
                summary="Orkestrasi multi-agen PERLICA selesai.",
                metadata={
                    "model_used": final_state.get("model_used"),
                    "used_fallback": final_state.get("used_fallback", False),
                    "pending_actions_count": len(final_state.get("pending_actions") or []),
                },
            )

        final_state["trace_events"] = [e.model_dump() for e in self.trace_broker.get_events(resolved_run_id)]
        return final_state
