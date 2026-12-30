"""Database tool layer enforcing PERLICA Mandatory HITL governance.

HARD INVARIANT:
  AI agents MUST NEVER directly INSERT or UPDATE `public.ledger` or `public.cashflow_insights`.
  All ledger postings, ambiguous transaction clarifications, and budget/policy recommendations
  MUST be staged into `public.pending_actions` with `status = 'WAITING_APPROVAL'`.
  Confirmed user category rules are saved into `public.episodic_memory`.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Protocol

import asyncpg
import structlog

log = structlog.get_logger(__name__)

VALID_ACTION_TYPES: frozenset[str] = frozenset(
    {
        "approve_ledger",
        "clarify_transaction",
        "adjust_budget",
        "policy_recommendation",
    }
)

FORBIDDEN_AGENT_WRITE_TABLES: frozenset[str] = frozenset({"ledger", "cashflow_insights"})


class HITLViolationError(PermissionError):
    """Raised if any agent code attempts to bypass HITL and mutate protected tables directly."""


class DBBackend(Protocol):
    async def fetch_transactions(
        self,
        *,
        upload_batch_id: uuid.UUID | None = None,
        statuses: tuple[str, ...] | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[dict[str, Any]]: ...

    async def fetch_episodic_memory(self) -> list[dict[str, Any]]: ...

    async def fetch_cashflow_insights(self, limit: int = 6) -> list[dict[str, Any]]: ...

    async def stage_pending_action(
        self,
        *,
        action_type: str,
        payload: dict[str, Any],
        reasoning: str,
        requested_by_agent: str,
        target_transaction_id: uuid.UUID | None = None,
        run_id: uuid.UUID | None = None,
    ) -> dict[str, Any]: ...

    async def save_episodic_memory_rule(
        self,
        *,
        keyword: str,
        assigned_category: str,
        created_by: uuid.UUID | None = None,
        default_account_code: str | None = None,
        rule_description: str | None = None,
        source_action_id: uuid.UUID | None = None,
    ) -> dict[str, Any]: ...

    async def record_agent_audit_log(
        self,
        *,
        agent_name: str,
        event_name: str,
        details: dict[str, Any],
        action_id: uuid.UUID | None = None,
    ) -> dict[str, Any]: ...


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, (uuid.UUID, date, datetime)):
        return str(obj)
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(v) for v in obj]
    return obj


class PostgresDBBackend:
    """Asyncpg-backed DB tools matching PERLICA PostgreSQL schema (PRD Section 8 + init.sql)."""

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def fetch_transactions(
        self,
        *,
        upload_batch_id: uuid.UUID | None = None,
        statuses: tuple[str, ...] | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if upload_batch_id is not None:
            params.append(upload_batch_id)
            clauses.append(f"upload_batch_id = ${len(params)}")
        if statuses:
            params.append(list(statuses))
            clauses.append(f"validation_status = ANY(${len(params)}::text[])")
        if start_date is not None:
            params.append(start_date)
            clauses.append(f"transaction_date >= ${len(params)}")
        if end_date is not None:
            params.append(end_date)
            clauses.append(f"transaction_date <= ${len(params)}")

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = (
            "SELECT id, uploaded_by, transaction_date, transaction_type, category, "
            "description, raw_amount, amount, currency, source_file, validation_status, "
            "cleaning_notes, created_at "
            f"FROM public.transactions {where} ORDER BY transaction_date ASC NULLS LAST, created_at ASC"
        )
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)
        return [dict(r) for r in rows]

    async def fetch_episodic_memory(self) -> list[dict[str, Any]]:
        sql = (
            "SELECT id, keyword, assigned_category, rule_description, source_action_id, "
            "created_by, created_at FROM public.episodic_memory ORDER BY created_at DESC"
        )
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(sql)
        return [dict(r) for r in rows]

    async def fetch_cashflow_insights(self, limit: int = 6) -> list[dict[str, Any]]:
        sql = (
            "SELECT id, period_label, start_date, end_date, total_income, total_expense, "
            "net_profit, growth_rate_pct, trend_status, causal_summary, generated_at "
            "FROM public.cashflow_insights ORDER BY start_date DESC LIMIT $1"
        )
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(sql, limit)
        return [dict(r) for r in rows]

    async def stage_pending_action(
        self,
        *,
        action_type: str,
        payload: dict[str, Any],
        reasoning: str,
        requested_by_agent: str,
        target_transaction_id: uuid.UUID | None = None,
        run_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        if action_type not in VALID_ACTION_TYPES:
            raise ValueError(f"Unsupported pending_actions.action_type: {action_type}")

        action_id = uuid.uuid4()
        safe_payload = _json_safe(payload)
        sql = (
            "INSERT INTO public.pending_actions "
            "(id, action_type, target_transaction_id, payload, reasoning, status, requested_by_agent) "
            "VALUES ($1, $2, $3, $4::jsonb, $5, 'WAITING_APPROVAL', $6) "
            "RETURNING id, action_type, target_transaction_id, payload, reasoning, status, "
            "requested_by_agent, created_at"
        )
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute("SET LOCAL ROLE service_role")
                row = await conn.fetchrow(
                    sql,
                    action_id,
                    action_type,
                    target_transaction_id,
                    json.dumps(safe_payload),
                    reasoning,
                    requested_by_agent,
                )
        result = dict(row)
        if run_id is not None:
            result["run_id"] = str(run_id)
        return result

    async def save_episodic_memory_rule(
        self,
        *,
        keyword: str,
        assigned_category: str,
        created_by: uuid.UUID | None = None,
        default_account_code: str | None = None,
        rule_description: str | None = None,
        source_action_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        cleaned_keyword = keyword.strip()
        cleaned_category = assigned_category.strip()
        if not cleaned_keyword or not cleaned_category:
            raise ValueError("keyword and assigned_category must be non-empty")

        rule_id = uuid.uuid4()
        sql = (
            "INSERT INTO public.episodic_memory "
            "(id, keyword, assigned_category, rule_description, source_action_id, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6) "
            "ON CONFLICT (lower(trim(keyword))) DO UPDATE SET "
            "assigned_category = EXCLUDED.assigned_category, "
            "rule_description = COALESCE("
            "EXCLUDED.rule_description, public.episodic_memory.rule_description), "
            "source_action_id = COALESCE("
            "EXCLUDED.source_action_id, public.episodic_memory.source_action_id) "
            "RETURNING id, keyword, assigned_category, rule_description, "
            "source_action_id, created_by, created_at"
        )
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute("SET LOCAL ROLE service_role")
                row = await conn.fetchrow(
                    sql,
                    rule_id,
                    cleaned_keyword,
                    cleaned_category,
                    rule_description,
                    source_action_id,
                    created_by,
                )
        return dict(row)

    async def record_agent_audit_log(
        self,
        *,
        agent_name: str,
        event_name: str,
        details: dict[str, Any],
        action_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        log_id = uuid.uuid4()
        sql = (
            "INSERT INTO public.audit_logs "
            "(id, action_id, actor_type, actor_id, agent_name, event_name, details) "
            "VALUES ($1, $2, 'ai_agent', NULL, $3, $4, $5::jsonb) "
            "RETURNING id, action_id, actor_type, agent_name, event_name, details, created_at"
        )
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute("SET LOCAL ROLE service_role")
                row = await conn.fetchrow(
                    sql,
                    log_id,
                    action_id,
                    agent_name,
                    event_name,
                    json.dumps(_json_safe(details)),
                )
        return dict(row)


class InMemoryDBBackend:
    """In-memory DB backend for deterministic unit testing and offline/fallback execution.

    Strictly enforces the same HITL invariant: exposes no write methods for `ledger`
    or `cashflow_insights`, and stages everything in `pending_actions`.
    """

    def __init__(
        self,
        *,
        transactions: list[dict[str, Any]] | None = None,
        episodic_memory: list[dict[str, Any]] | None = None,
        cashflow_insights: list[dict[str, Any]] | None = None,
    ) -> None:
        self.transactions: list[dict[str, Any]] = list(transactions or [])
        self.episodic_memory: list[dict[str, Any]] = list(episodic_memory or [])
        self.cashflow_insights: list[dict[str, Any]] = list(cashflow_insights or [])
        self.pending_actions: list[dict[str, Any]] = []
        self.audit_logs: list[dict[str, Any]] = []
        # Read-only tracking lists to assert zero direct mutations in tests
        self.ledger: list[dict[str, Any]] = []

    async def fetch_transactions(
        self,
        *,
        upload_batch_id: uuid.UUID | None = None,
        statuses: tuple[str, ...] | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[dict[str, Any]]:
        results = list(self.transactions)
        if upload_batch_id is not None:
            results = [r for r in results if str(r.get("upload_batch_id")) == str(upload_batch_id)]
        if statuses:
            results = [r for r in results if r.get("validation_status") in statuses]
        if start_date is not None:
            start_iso = start_date.isoformat()
            results = [
                r
                for r in results
                if r.get("transaction_date") and str(r["transaction_date"]) >= start_iso
            ]
        if end_date is not None:
            end_iso = end_date.isoformat()
            results = [
                r
                for r in results
                if r.get("transaction_date") and str(r["transaction_date"]) <= end_iso
            ]
        return results

    async def fetch_episodic_memory(self) -> list[dict[str, Any]]:
        return list(self.episodic_memory)

    async def fetch_cashflow_insights(self, limit: int = 6) -> list[dict[str, Any]]:
        return list(self.cashflow_insights)[:limit]

    async def stage_pending_action(
        self,
        *,
        action_type: str,
        payload: dict[str, Any],
        reasoning: str,
        requested_by_agent: str,
        target_transaction_id: uuid.UUID | None = None,
        run_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        if action_type not in VALID_ACTION_TYPES:
            raise ValueError(f"Unsupported pending_actions.action_type: {action_type}")

        record = {
            "id": str(uuid.uuid4()),
            "run_id": str(run_id) if run_id else None,
            "action_type": action_type,
            "target_transaction_id": str(target_transaction_id) if target_transaction_id else None,
            "payload": _json_safe(payload),
            "reasoning": reasoning,
            "status": "WAITING_APPROVAL",
            "requested_by_agent": requested_by_agent,
            "reviewed_by": None,
            "created_at": datetime.now(UTC).isoformat(),
            "reviewed_at": None,
        }
        self.pending_actions.append(record)
        return record

    async def save_episodic_memory_rule(
        self,
        *,
        keyword: str,
        assigned_category: str,
        created_by: uuid.UUID | None = None,
        default_account_code: str | None = None,
        rule_description: str | None = None,
        source_action_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        cleaned_keyword = keyword.strip()
        cleaned_category = assigned_category.strip()
        if not cleaned_keyword or not cleaned_category:
            raise ValueError("keyword and assigned_category must be non-empty")

        key_lower = cleaned_keyword.lower()
        for existing in self.episodic_memory:
            if str(existing.get("keyword", "")).strip().lower() == key_lower:
                existing["assigned_category"] = cleaned_category
                if default_account_code is not None:
                    existing["default_account_code"] = default_account_code
                if rule_description is not None:
                    existing["rule_description"] = rule_description
                if source_action_id is not None:
                    existing["source_action_id"] = str(source_action_id)
                return existing

        rule = {
            "id": str(uuid.uuid4()),
            "keyword": cleaned_keyword,
            "assigned_category": cleaned_category,
            "default_account_code": default_account_code,
            "rule_description": rule_description,
            "source_action_id": str(source_action_id) if source_action_id else None,
            "created_by": str(created_by) if created_by else None,
            "created_at": datetime.now(UTC).isoformat(),
        }
        self.episodic_memory.append(rule)
        return rule

    async def record_agent_audit_log(
        self,
        *,
        agent_name: str,
        event_name: str,
        details: dict[str, Any],
        action_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        entry = {
            "id": str(uuid.uuid4()),
            "action_id": str(action_id) if action_id else None,
            "actor_type": "ai_agent",
            "actor_id": None,
            "agent_name": agent_name,
            "event_name": event_name,
            "details": _json_safe(details),
            "created_at": datetime.now(UTC).isoformat(),
        }
        self.audit_logs.append(entry)
        return entry


class PerlicaDBTools:
    """High-level facade used by PERLICA agents with explicit HITL guardrails."""

    def __init__(self, backend: DBBackend) -> None:
        self.backend = backend

    def assert_write_allowed(self, table_name: str) -> None:
        if table_name.strip().lower() in FORBIDDEN_AGENT_WRITE_TABLES:
            raise HITLViolationError(
                f"Direct agent write to '{table_name}' is forbidden by PERLICA HITL policy. "
                "Stage changes in 'pending_actions' with status 'WAITING_APPROVAL' instead."
            )

    async def get_transactions(
        self,
        *,
        upload_batch_id: uuid.UUID | None = None,
        statuses: tuple[str, ...] | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[dict[str, Any]]:
        return await self.backend.fetch_transactions(
            upload_batch_id=upload_batch_id,
            statuses=statuses,
            start_date=start_date,
            end_date=end_date,
        )

    async def get_episodic_memory_rules(self) -> list[dict[str, Any]]:
        return await self.backend.fetch_episodic_memory()

    async def stage_ledger_approval(
        self,
        *,
        lines: list[dict[str, Any]],
        reasoning: str,
        requested_by_agent: str,
        target_transaction_id: uuid.UUID | None = None,
        run_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        """Validate double-entry balance (SUM(debit) == SUM(credit)) before staging into pending_actions."""
        if len(lines) < 2:
            raise ValueError("Double-entry journal draft requires at least 2 lines")

        total_debit = Decimal("0.00")
        total_credit = Decimal("0.00")
        for line in lines:
            amt = Decimal(str(line["amount"]))
            if amt <= Decimal("0.00"):
                raise ValueError("All journal line amounts must be > 0")
            entry_type = str(line["entry_type"]).lower()
            if entry_type == "debit":
                total_debit += amt
            elif entry_type == "credit":
                total_credit += amt
            else:
                raise ValueError(f"Invalid entry_type: {entry_type}")

        if total_debit != total_credit:
            raise ValueError(
                f"Unbalanced journal draft: debit={total_debit} != credit={total_credit}"
            )

        action = await self.backend.stage_pending_action(
            action_type="approve_ledger",
            payload={
                "lines": _json_safe(lines),
                "total_debit": str(total_debit),
                "total_credit": str(total_credit),
            },
            reasoning=reasoning,
            requested_by_agent=requested_by_agent,
            target_transaction_id=target_transaction_id,
            run_id=run_id,
        )
        await self.backend.record_agent_audit_log(
            agent_name=requested_by_agent,
            event_name="LEDGER_DRAFT_STAGED",
            details={"action_id": action["id"], "total_debit": str(total_debit)},
            action_id=uuid.UUID(str(action["id"])),
        )
        return action

    async def stage_clarification(
        self,
        *,
        raw_row: dict[str, Any],
        missing_fields: list[str],
        reasoning: str,
        requested_by_agent: str = "data_engineer",
        target_transaction_id: uuid.UUID | None = None,
        run_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        action = await self.backend.stage_pending_action(
            action_type="clarify_transaction",
            payload={
                "raw_row": _json_safe(raw_row),
                "missing_fields": missing_fields,
                "suggested_question": (
                    f"Mohon klarifikasi field {', '.join(missing_fields)} untuk transaksi: "
                    f"'{raw_row.get('description') or raw_row.get('raw_amount') or 'Tanpa keterangan'}'."
                ),
            },
            reasoning=reasoning,
            requested_by_agent=requested_by_agent,
            target_transaction_id=target_transaction_id,
            run_id=run_id,
        )
        await self.backend.record_agent_audit_log(
            agent_name=requested_by_agent,
            event_name="CLARIFICATION_STAGED",
            details={"action_id": action["id"], "missing_fields": missing_fields},
            action_id=uuid.UUID(str(action["id"])),
        )
        return action

    async def stage_policy_recommendation(
        self,
        *,
        action_type: str,
        title: str,
        recommendation: str,
        estimated_impact_idr: Decimal,
        metrics_snapshot: dict[str, Any],
        reasoning: str,
        requested_by_agent: str = "business_advisor",
        run_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        if action_type not in {"policy_recommendation", "adjust_budget"}:
            raise ValueError("Policy staging requires 'policy_recommendation' or 'adjust_budget'")

        action = await self.backend.stage_pending_action(
            action_type=action_type,
            payload={
                "title": title,
                "recommendation": recommendation,
                "estimated_impact_idr": str(estimated_impact_idr),
                "metrics_snapshot": _json_safe(metrics_snapshot),
            },
            reasoning=reasoning,
            requested_by_agent=requested_by_agent,
            run_id=run_id,
        )
        await self.backend.record_agent_audit_log(
            agent_name=requested_by_agent,
            event_name="POLICY_RECOMMENDATION_STAGED",
            details={"action_id": action["id"], "title": title},
            action_id=uuid.UUID(str(action["id"])),
        )
        return action

    async def save_confirmed_rule(
        self,
        *,
        keyword: str,
        assigned_category: str,
        created_by: uuid.UUID | None = None,
        default_account_code: str | None = None,
        rule_description: str | None = None,
        source_action_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        rule = await self.backend.save_episodic_memory_rule(
            keyword=keyword,
            assigned_category=assigned_category,
            created_by=created_by,
            default_account_code=default_account_code,
            rule_description=rule_description,
            source_action_id=source_action_id,
        )
        log.info(
            "episodic_memory.rule_saved",
            keyword=keyword,
            assigned_category=assigned_category,
        )
        return rule
