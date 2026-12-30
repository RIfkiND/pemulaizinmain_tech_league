"""Business Advisor Agent: task decomposition and HITL-staged efficiency recommendations."""

from __future__ import annotations

import json
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import structlog

from app.agents.llm import PerlicaLLMClient
from app.agents.state import PerlicaAgentState, TraceBroker
from app.tools.db_tools import PerlicaDBTools

log = structlog.get_logger(__name__)

TWO_PLACES = Decimal("0.01")


def _quantize(val: Decimal) -> Decimal:
    return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def make_advisor_decompose_node(*, trace_broker: TraceBroker):
    """Decompose high-level owner instructions into ordered diagnostic sub-tasks."""

    async def advisor_decompose_node(state: PerlicaAgentState) -> dict[str, Any]:
        run_id = state["run_id"]
        instruction = state.get("instruction") or "Analisis tren arus kas dan siapkan rekomendasi efisiensi"

        trace_broker.emit(
            run_id=run_id,
            agent="business_advisor",
            event_type="step_started",
            summary="Mendekomposisi instruksi pemilik usaha menjadi sub-tugas terstruktur",
            metadata={"instruction_length": len(instruction)},
        )

        subtasks = [
            "Ambil riwayat transaksi terverifikasi untuk periode analisis",
            (
                "Hitung total pemasukan, pengeluaran, laba bersih, "
                "dan persentase pertumbuhan MoM secara deterministik"
            ),
            "Telusuri kategori pemicu utama perubahan laba (atribusi kausal)",
            "Susun rekomendasi efisiensi anggaran dan tahan di Approval Inbox (WAITING_APPROVAL)",
        ]

        trace_broker.emit(
            run_id=run_id,
            agent="business_advisor",
            event_type="tool_result",
            summary=f"Berhasil menyusun {len(subtasks)} sub-tugas diagnostik.",
            metadata={"subtasks": subtasks},
        )
        return {
            "subtasks": subtasks,
            "trace_events": [e.model_dump() for e in trace_broker.get_events(run_id)],
        }

    return advisor_decompose_node


def make_advisor_recommend_node(
    *,
    db_tools: PerlicaDBTools,
    llm: PerlicaLLMClient,
    trace_broker: TraceBroker,
):
    """Draft concrete efficiency recommendations with Python-computed Rupiah impact and stage via HITL."""

    async def advisor_recommend_node(state: PerlicaAgentState) -> dict[str, Any]:
        run_id = state["run_id"]
        analytics = state.get("analytics") or {}
        top_drivers: list[dict[str, Any]] = list(analytics.get("top_drivers") or [])
        latest = analytics.get("latest_period")
        model_used = state.get("model_used", llm.primary_model)
        used_fallback = bool(state.get("used_fallback", False))

        trace_broker.emit(
            run_id=run_id,
            agent="business_advisor",
            event_type="step_started",
            summary="Menyusun rekomendasi efisiensi kebijakan berbasis pemicu kausal terhitung",
            metadata={"driver_count": len(top_drivers)},
        )

        recommendations: list[dict[str, Any]] = []
        staged_actions = list(state.get("pending_actions") or [])
        run_uuid = uuid.UUID(run_id)

        # Build deterministic candidate recommendations from top negative profit drivers (or top expense)
        candidates: list[dict[str, Any]] = []
        negative_drivers = [d for d in top_drivers if Decimal(d["profit_impact"]) < Decimal("0.00")]

        for drv in negative_drivers[:2]:
            curr_amt = Decimal(drv["current_amount"])
            if drv["transaction_type"] == "expense":
                # Propose a 10% cost-efficiency target computed deterministically
                impact = _quantize(curr_amt * Decimal("0.10"))
                candidates.append(
                    {
                        "action_type": "adjust_budget",
                        "title": f"Efisiensi 10% pada Pos {drv['category']}",
                        "default_text": (
                            f"Pos '{drv['category']}' naik sebesar Rp {drv['delta_amount']} "
                            f"dibanding bulan lalu. Menargetkan efisiensi 10% berpotensi "
                            f"menghemat Rp {impact} per bulan."
                        ),
                        "estimated_impact_idr": impact,
                        "driver": drv,
                    }
                )
            else:
                # Propose a 5% revenue recovery target
                impact = _quantize(abs(Decimal(drv["delta_amount"])) * Decimal("0.50"))
                candidates.append(
                    {
                        "action_type": "policy_recommendation",
                        "title": f"Pemulihan Pendapatan Kategori {drv['category']}",
                        "default_text": (
                            f"Pendapatan '{drv['category']}' turun Rp {abs(Decimal(drv['delta_amount']))}. "
                            f"Memulihkan 50% penurunan tersebut berpotensi menambah laba Rp {impact}."
                        ),
                        "estimated_impact_idr": impact,
                        "driver": drv,
                    }
                )

        if not candidates and latest is not None:
            expense = Decimal(latest["total_expense"])
            impact = _quantize(expense * Decimal("0.05"))
            candidates.append(
                {
                    "action_type": "policy_recommendation",
                    "title": "Optimalisasi Pengeluaran Operasional 5%",
                    "default_text": (
                        f"Total pengeluaran periode {latest['period_label']} sebesar Rp {expense}. "
                        f"Optimalisasi 5% berpotensi menambah cadangan kas Rp {impact}."
                    ),
                    "estimated_impact_idr": impact,
                    "driver": None,
                }
            )

        for cand in candidates:
            rec_text = cand["default_text"]
            try:
                llm_res = await llm.generate(
                    system_prompt=(
                        "You are PERLICA Business Advisor Agent. Rewrite the MSME efficiency "
                        "recommendation concisely in professional Indonesian. "
                        "NEVER alter any Rupiah figure or percentage."
                    ),
                    user_prompt=json.dumps(
                        {
                            "title": cand["title"],
                            "draft_recommendation": cand["default_text"],
                            "estimated_impact_idr": str(cand["estimated_impact_idr"]),
                        },
                        ensure_ascii=False,
                    ),
                )
                rec_text = llm_res.content
                model_used = llm_res.model
                if llm_res.used_fallback:
                    used_fallback = True
                    trace_broker.emit(
                        run_id=run_id,
                        agent="business_advisor",
                        event_type="fallback_triggered",
                        summary=f"Fallback LLM aktif ke {llm_res.model} saat menyusun rekomendasi",
                        metadata={
                            "model": llm_res.model,
                            "reason": llm_res.fallback_reason or "primary_failed",
                        },
                    )
            except Exception as exc:
                log.warning("advisor.llm_recommendation_fallback", error=str(exc))

            # Mandatory HITL staging: NEVER mutate ledger or cashflow_insights directly
            action = await db_tools.stage_policy_recommendation(
                action_type=cand["action_type"],
                title=cand["title"],
                recommendation=rec_text,
                estimated_impact_idr=cand["estimated_impact_idr"],
                metrics_snapshot={
                    "latest_period": latest,
                    "driver": cand["driver"],
                },
                reasoning=(
                    f"Rekomendasi kebijakan dengan estimasi dampak Rp {cand['estimated_impact_idr']}. "
                    "Ditahan pada status WAITING_APPROVAL untuk persetujuan pemilik usaha."
                ),
                requested_by_agent="business_advisor",
                run_id=run_uuid,
            )
            staged_actions.append(action)
            recommendations.append(
                {
                    "pending_action_id": str(action["id"]),
                    "action_type": cand["action_type"],
                    "title": cand["title"],
                    "recommendation": rec_text,
                    "estimated_impact_idr": str(cand["estimated_impact_idr"]),
                    "status": action["status"],
                }
            )
            trace_broker.emit(
                run_id=run_id,
                agent="business_advisor",
                event_type="pending_action_created",
                summary=f"Menyimpan rekomendasi '{cand['title']}' ke Approval Inbox",
                metadata={"action_id": str(action["id"]), "action_type": cand["action_type"]},
            )

        return {
            "recommendations": recommendations,
            "pending_actions": staged_actions,
            "model_used": model_used,
            "used_fallback": used_fallback,
            "trace_events": [e.model_dump() for e in trace_broker.get_events(run_id)],
        }

    return advisor_recommend_node
