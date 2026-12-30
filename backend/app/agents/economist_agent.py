"""Economist Agent: zero-hallucination cashflow causal analysis & sandboxed What-If simulation."""

from __future__ import annotations

import json
import uuid
from decimal import Decimal
from typing import Any

import structlog

from app.agents.llm import PerlicaLLMClient
from app.agents.state import PerlicaAgentState, TraceBroker
from app.tools.db_tools import PerlicaDBTools
from app.tools.sandbox import (
    analyze_income_expense_trend,
    parse_currency_idr,
    run_what_if_simulation,
)

log = structlog.get_logger(__name__)


def _deterministic_causal_fallback(analytics: dict[str, Any]) -> str:
    latest = analytics.get("latest_period")
    if not latest:
        return "Belum ada data transaksi terverifikasi yang cukup untuk analisis arus kas."

    growth = latest.get("growth_rate_pct")
    growth_text = f"{growth}%" if growth is not None else "N/A (periode sebelumnya nol atau tidak tersedia)"
    drivers = analytics.get("top_drivers") or []
    driver_note = ""
    if drivers:
        top = drivers[0]
        driver_note = (
            f" Pemicu utama adalah kategori '{top['category']}' ({top['transaction_type']}) "
            f"dengan perubahan Rp {top['delta_amount']} (dampak laba Rp {top['profit_impact']})."
        )
    return (
        f"Periode {latest['period_label']}: pemasukan Rp {latest['total_income']}, "
        f"pengeluaran Rp {latest['total_expense']}, laba bersih Rp {latest['net_profit']} "
        f"(status tren: {latest['trend_status']}, perubahan MoM: {growth_text}).{driver_note}"
    )


def _deterministic_what_if_fallback(sim_output: dict[str, Any]) -> str:
    base = sim_output.get("baseline", {})
    proj = sim_output.get("projected", {})
    delta = sim_output.get("delta_profit", "0.00")
    delta_pct = sim_output.get("delta_pct")
    pct_str = f" ({delta_pct}%)" if delta_pct is not None else ""
    return (
        f"Simulasi What-If: laba bersih baseline Rp {base.get('net_profit', '0.00')} "
        f"berubah menjadi Rp {proj.get('net_profit', '0.00')} "
        f"(selisih Rp {delta}{pct_str})."
    )


def make_economist_node(
    *,
    db_tools: PerlicaDBTools,
    llm: PerlicaLLMClient,
    trace_broker: TraceBroker,
    sandbox_timeout: float = 5.0,
):
    """Create the LangGraph Economist node enforcing deterministic Python math."""

    async def economist_node(state: PerlicaAgentState) -> dict[str, Any]:
        run_id = state["run_id"]
        run_type = state.get("run_type", "diagnostic_plan")
        model_used = state.get("model_used", llm.primary_model)
        used_fallback = bool(state.get("used_fallback", False))
        staged_actions = list(state.get("pending_actions") or [])

        trace_broker.emit(
            run_id=run_id,
            agent="economist",
            event_type="step_started",
            summary=f"Menjalankan analisis kuantitatif deterministik ({run_type})",
            metadata={"run_type": run_type},
        )

        # ── Mode 1: What-If Simulation via AST-validated Python Sandbox ──
        if run_type == "what_if":
            params = dict(state.get("what_if_params") or {})
            base_inc = parse_currency_idr(params.get("baseline_income")) or Decimal("0.00")
            base_exp = parse_currency_idr(params.get("baseline_expense")) or Decimal("0.00")

            # If baseline not provided directly, compute from historical transactions
            if base_inc == Decimal("0.00") and base_exp == Decimal("0.00"):
                history = list(state.get("historical_transactions") or [])
                if not history:
                    history = await db_tools.get_transactions(statuses=("cleaned", "verified"))
                trend = analyze_income_expense_trend(history)
                latest = trend.get("latest_period")
                if latest:
                    base_inc = Decimal(latest["total_income"])
                    base_exp = Decimal(latest["total_expense"])

            adjustments = {
                "price_change_pct": Decimal(str(params.get("price_change_pct", 0))),
                "volume_change_pct": Decimal(str(params.get("volume_change_pct", 0))),
                "expense_change_pct": Decimal(str(params.get("expense_change_pct", 0))),
            }

            trace_broker.emit(
                run_id=run_id,
                agent="economist",
                event_type="tool_called",
                summary="Menjalankan simulasi What-If di restricted Python sandbox (timeout 5 detik)",
                metadata={"tool_name": "run_what_if_simulation"},
            )
            sim = await run_what_if_simulation(
                baseline_income=base_inc,
                baseline_expense=base_exp,
                adjustments=adjustments,
                custom_code=params.get("custom_code"),
                timeout_seconds=sandbox_timeout,
            )

            if not sim.success:
                trace_broker.emit(
                    run_id=run_id,
                    agent="economist",
                    event_type="run_failed",
                    summary=f"Simulasi sandbox gagal: {sim.error}",
                    metadata={"timed_out": sim.timed_out},
                )
                return {
                    "what_if_result": {"success": False, "error": sim.error, "timed_out": sim.timed_out},
                    "error": sim.error,
                    "trace_events": [e.model_dump() for e in trace_broker.get_events(run_id)],
                }

            sim_output = sim.output
            explanation = _deterministic_what_if_fallback(sim_output)
            try:
                llm_res = await llm.generate(
                    system_prompt=(
                        "You are PERLICA Economist Agent. Explain the pre-computed What-If financial "
                        "simulation results in concise Indonesian for an MSME owner. "
                        "NEVER invent or alter any number; cite ONLY the exact figures provided."
                    ),
                    user_prompt=json.dumps(
                        {
                            "instruction": state.get("instruction", ""),
                            "adjustments": {k: str(v) for k, v in adjustments.items()},
                            "computed_result": sim_output,
                        },
                        ensure_ascii=False,
                    ),
                )
                explanation = llm_res.content
                model_used = llm_res.model
                if llm_res.used_fallback:
                    used_fallback = True
                    trace_broker.emit(
                        run_id=run_id,
                        agent="economist",
                        event_type="fallback_triggered",
                        summary=f"Fallback LLM aktif ke {llm_res.model} untuk narasi What-If",
                        metadata={
                            "model": llm_res.model,
                            "reason": llm_res.fallback_reason or "primary_failed",
                        },
                    )
            except Exception as exc:
                log.warning("economist.what_if_llm_narrative_fallback", error=str(exc))

            # Optionally stage budget adjustment draft into pending_actions (HITL)
            if params.get("stage_as_pending_action"):
                delta_profit = Decimal(str(sim_output.get("delta_profit", "0.00")))
                action = await db_tools.stage_policy_recommendation(
                    action_type="adjust_budget",
                    title="Usulan Penyesuaian Anggaran dari Simulasi What-If",
                    recommendation=explanation,
                    estimated_impact_idr=delta_profit,
                    metrics_snapshot=sim_output,
                    reasoning=(
                        f"Skenario What-If diproyeksikan mengubah laba sebesar Rp {delta_profit}. "
                        "Menunggu persetujuan owner/ops_manager."
                    ),
                    requested_by_agent="economist",
                    run_id=uuid.UUID(run_id),
                )
                staged_actions.append(action)
                trace_broker.emit(
                    run_id=run_id,
                    agent="economist",
                    event_type="pending_action_created",
                    summary=(
                        "Menyimpan draf penyesuaian anggaran ke Approval Inbox "
                        f"(action_id={action['id']})"
                    ),
                    metadata={"action_id": str(action["id"]), "action_type": "adjust_budget"},
                )

            trace_broker.emit(
                run_id=run_id,
                agent="economist",
                event_type="tool_result",
                summary="Simulasi What-If selesai dihitung secara deterministik.",
                metadata={"delta_profit": sim_output.get("delta_profit")},
            )
            return {
                "what_if_result": {"success": True, **sim_output, "explanation": explanation},
                "causal_summary": explanation,
                "pending_actions": staged_actions,
                "model_used": model_used,
                "used_fallback": used_fallback,
                "trace_events": [e.model_dump() for e in trace_broker.get_events(run_id)],
            }

        # ── Mode 2: Diagnostic Causal Analysis (Decimal + pandas) ──
        history = list(state.get("historical_transactions") or [])
        if not history:
            history = await db_tools.get_transactions(statuses=("cleaned", "verified"))

        trace_broker.emit(
            run_id=run_id,
            agent="economist",
            event_type="tool_called",
            summary=f"Menghitung tren arus kas & atribusi kausal pada {len(history)} transaksi",
            metadata={"tool_name": "analyze_income_expense_trend", "record_count": len(history)},
        )
        analytics = analyze_income_expense_trend(history)

        causal_summary = _deterministic_causal_fallback(analytics)
        try:
            llm_res = await llm.generate(
                system_prompt=(
                    "You are PERLICA Economist Agent. Write a concise Indonesian causal analysis "
                    "for an MSME owner strictly explaining the pre-computed Decimal metrics below. "
                    "DO NOT compute new numbers or change any figure."
                ),
                user_prompt=json.dumps(
                    {
                        "instruction": state.get("instruction", ""),
                        "latest_period": analytics.get("latest_period"),
                        "previous_period": analytics.get("previous_period"),
                        "top_drivers": analytics.get("top_drivers"),
                    },
                    ensure_ascii=False,
                ),
            )
            causal_summary = llm_res.content
            model_used = llm_res.model
            if llm_res.used_fallback:
                used_fallback = True
                trace_broker.emit(
                    run_id=run_id,
                    agent="economist",
                    event_type="fallback_triggered",
                    summary=f"Fallback LLM aktif ke {llm_res.model} untuk narasi kausal",
                    metadata={"model": llm_res.model, "reason": llm_res.fallback_reason or "primary_failed"},
                )
        except Exception as exc:
            log.warning("economist.causal_llm_narrative_fallback", error=str(exc))

        trace_broker.emit(
            run_id=run_id,
            agent="economist",
            event_type="tool_result",
            summary=(
                f"Analisis kausal selesai untuk {len(analytics.get('periods', []))} periode "
                f"dengan {len(analytics.get('top_drivers', []))} pemicu utama."
            ),
            metadata={"periods": len(analytics.get("periods", []))},
        )

        return {
            "analytics": analytics,
            "causal_summary": causal_summary,
            "model_used": model_used,
            "used_fallback": used_fallback,
            "trace_events": [e.model_dump() for e in trace_broker.get_events(run_id)],
        }

    return economist_node
