"""LangGraph shared state definitions and Glass-Box SSE trace broker."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field

AgentName = Literal["data_engineer", "economist", "business_advisor", "orchestrator"]
TraceEventType = Literal[
    "step_started",
    "tool_called",
    "tool_result",
    "self_heal_retry",
    "pending_action_created",
    "fallback_triggered",
    "run_completed",
    "run_failed",
]
RunType = Literal["upload_heal", "diagnostic_plan", "what_if"]


class TraceEvent(BaseModel):
    """Standard Glass-Box Reasoning Trace SSE event (PRD Section 3)."""

    run_id: str
    seq: int
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    agent: AgentName
    event_type: TraceEventType
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class PerlicaAgentState(TypedDict, total=False):
    """Shared state flowing through the PERLICA LangGraph StateGraph."""

    run_id: str
    run_type: RunType
    instruction: str
    raw_transactions: list[dict[str, Any]]
    historical_transactions: list[dict[str, Any]]
    episodic_memory_rules: list[dict[str, Any]]

    # Data Engineer outputs & self-healing loop state
    cleaned_transactions: list[dict[str, Any]]
    ambiguous_transactions: list[dict[str, Any]]
    duplicate_transactions: list[dict[str, Any]]
    retry_count: int
    max_retries: int
    needs_retry: bool

    # Advisor decomposition & Economist outputs
    subtasks: list[str]
    analytics: dict[str, Any]
    what_if_params: dict[str, Any]
    what_if_result: dict[str, Any]
    causal_summary: str

    # Staged HITL outputs (NEVER written directly to ledger or cashflow_insights)
    recommendations: list[dict[str, Any]]
    pending_actions: list[dict[str, Any]]

    # Observability & resilience metadata
    trace_events: list[dict[str, Any]]
    model_used: str
    used_fallback: bool
    error: str | None


class TraceBroker:
    """In-memory async pub/sub broker for Glass-Box SSE trace streaming with secret scrubbing."""

    def __init__(self, secrets_to_scrub: list[str] | None = None) -> None:
        self._history: dict[str, list[TraceEvent]] = {}
        self._queues: dict[str, list[asyncio.Queue[TraceEvent | None]]] = {}
        self._completed: set[str] = set()
        self._secrets: list[str] = [s for s in (secrets_to_scrub or []) if s and len(s) >= 6]

    def _scrub_text(self, value: str) -> str:
        cleaned = value
        for secret in self._secrets:
            if secret in cleaned:
                cleaned = cleaned.replace(secret, "[REDACTED]")
        return cleaned

    def _scrub_obj(self, obj: Any) -> Any:
        if isinstance(obj, str):
            return self._scrub_text(obj)
        if isinstance(obj, dict):
            return {str(k): self._scrub_obj(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._scrub_obj(v) for v in obj]
        return obj

    def emit(
        self,
        *,
        run_id: str,
        agent: AgentName,
        event_type: TraceEventType,
        summary: str,
        metadata: dict[str, Any] | None = None,
    ) -> TraceEvent:
        events = self._history.setdefault(run_id, [])
        event = TraceEvent(
            run_id=run_id,
            seq=len(events) + 1,
            agent=agent,
            event_type=event_type,
            summary=self._scrub_text(summary),
            metadata=self._scrub_obj(metadata or {}),
        )
        events.append(event)

        for q in self._queues.get(run_id, []):
            q.put_nowait(event)

        if event_type in {"run_completed", "run_failed"}:
            self._completed.add(run_id)
            for q in self._queues.get(run_id, []):
                q.put_nowait(None)

        return event

    def get_events(self, run_id: str) -> list[TraceEvent]:
        return list(self._history.get(run_id, []))

    def has_run(self, run_id: str) -> bool:
        return run_id in self._history

    def is_completed(self, run_id: str) -> bool:
        return run_id in self._completed

    async def subscribe(self, run_id: str):
        """Yield historical events first, then live events until run completion."""
        queue: asyncio.Queue[TraceEvent | None] = asyncio.Queue()
        self._queues.setdefault(run_id, []).append(queue)
        try:
            sent_seq = 0
            for existing in self.get_events(run_id):
                sent_seq = existing.seq
                yield existing

            if self.is_completed(run_id):
                return

            while True:
                event = await queue.get()
                if event is None:
                    break
                if event.seq <= sent_seq:
                    continue
                sent_seq = event.seq
                yield event
                if event.event_type in {"run_completed", "run_failed"}:
                    break
        finally:
            subs = self._queues.get(run_id, [])
            if queue in subs:
                subs.remove(queue)
