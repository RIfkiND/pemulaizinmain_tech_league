# Implementation Plan: PERLICA Core Platform

**Branch**: `001-perlica-core-platform` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `specs/001-perlica-core-platform/spec.md`, grounded in `PRD_PERLICA.md`, `perlica_design.md` (frontend design system single source of truth), `plan.md`, `backend/be-plan.md`, `docs/init.sql`, and `.specify/memory/constitution.md` (v2.1.0).

## Summary

Build the PERLICA MVP inside the existing separated monorepo (`backend/` + `frontend/`) for Indonesian distribution MSMEs (UMKM): autonomous self-healing CSV/Excel transaction cleaning (capped at 3 retries, zero fabricated values), balanced double-entry ledger drafting, atomic Human-in-the-Loop (HITL) approval gates with case-insensitive Episodic Memory, deterministic `Decimal`/`pandas` 6-month growth/downturn causal diagnostics, an isolated 5-second Python subprocess What-If simulator, and real-time SSE Glass-Box Reasoning Traces with Gemini-primary / Groq-fallback resilience. All Indonesian literal sample inputs (`"Rp 1.250rb"`, `"28 Des 2026"`, `"Transfer Pak Slamet"`, `"UD Berkah Jaya Distribusi"`, etc.) remain intact for seed data, tests, and live competition demos.

## Technical Context

**Language/Version**: Backend Python `3.12+` (`uv`), Frontend TypeScript `~6.0` on Node `20+`  
**Primary Dependencies**:
- Backend: `fastapi>=0.115,<1`, `uvicorn[standard]>=0.30`, `pydantic>=2.8,<3`, `pydantic-settings>=2.4,<3`, `asyncpg>=0.29`, `pyjwt[crypto]>=2.9`, `structlog>=24.1`, `httpx>=0.27`, `python-multipart>=0.0.9`, `pandas>=2.2`, `numpy>=1.26`, `scipy>=1.13`, `openpyxl>=3.1`, `langgraph>=1.0`, `google-genai>=1.0`, `groq>=0.11`
- Frontend: `react@^19.3.1`, `react-dom@^19.3.1`, `vite@^8.4.5`, `react-router-dom` (v7), Tailwind CSS v4, Shadcn UI / Radix UI, `lucide-react`, `recharts`, `react-hook-form`, `zod`, `@hookform/resolvers`, `@supabase/supabase-js` (auth session only)  
**Storage**: Supabase PostgreSQL 15+ (local Docker port `54329` with `00_supabase_shim.sql` + Cloud Supabase), 11 tables + `v_monthly_category_totals` view + atomic PL/pgSQL RPCs (`approve_action`, `reject_action`) + full RLS  
**Testing**: Backend `pytest>=8`, `pytest-asyncio>=0.24`, `ruff>=0.6`, `scripts/smoke_test_e2e.py`, Apache JMeter; Frontend `eslint` (`npm run lint`) and `tsc -b && vite build` (`npm run build`) + Section 5.8 Anti-AI Slop Self-Audit  
**Target Platform**: Web SPA (Vercel Hobby) + Linux Container API (Render Free Tier, 512 MB RAM)  
**Project Type**: Separated Monorepo Web Application (`backend/` + `frontend/`)  
**Performance Goals**: End-to-end 25-row messy CSV reconciliation in < 3 minutes; sandbox execution hard-capped at `<= 5.0` seconds; live SSE trace streaming with zero dropped steps  
**Constraints**: Render Free Tier 512 MB RAM ceiling; `MAX_UPLOAD_MB=5`, `MAX_UPLOAD_ROWS=2000`, `SELF_HEAL_MAX_RETRIES=3`, `SANDBOX_TIMEOUT_SECONDS=5`, `LLM_TIMEOUT_SECONDS=20`; `DB_STATEMENT_CACHE_SIZE=0` for Supavisor pooler compatibility  
**Scale/Scope**: Single-company MSME workspace (`public.workspaces`), OAuth-only auth, 5 RBAC roles (`owner`, `ops_manager`, `finance_staff`, `field_staff`, `user`), email-based invitations (`public.workspace_invitations`), 6 months synthetic data (July–December 2026), core pages (`/login`, `/auth/callback`, `/overview`, `/transactions`, `/ai-ops`, `/what-if`, `/approvals`, `/ledger`, `/audit`, `/settings`)

## Constitution Check

*GATE: Evaluated against `.specify/memory/constitution.md` (v2.0.0) pre-design and re-verified post-design.*

| Principle | Gate Requirement | Pre-Design | Post-Design | Verification Evidence |
| :--- | :--- | :---: | :---: | :--- |
| **I. Zero-Hallucination Math** | No LLM arithmetic in text; `Decimal`/`numeric(15,2)` only; isolated 5s Python runner; Gemini primary + Groq fallback | PASS | PASS | `finance_math.py`, `cleaning.py`, `sandbox.py` (AST + `python -I` + 5s timeout), `llm/client.py` |
| **II. Mandatory HITL & Atomic Approval** | No direct agent writes to `ledger`/`cashflow_insights`; `pending_actions` (`WAITING_APPROVAL`); atomic `approve_action`/`reject_action` RPCs; JWT-only `reviewer_id`; immutable `audit_logs` | PASS | PASS | Migration `0004` (`FOR UPDATE`, `debit == credit`), `0006` (append-only triggers), `governance/router.py` |
| **III. Strict Role Boundaries & Phase-Stop** | 4-role Exclusive/Restricted folder ownership (`PRD_PERLICA.md` Section 7.2); stop after requested Phase/Role; PR-only merges to `main` | PASS | PASS | Project Structure below maps every file strictly to `BE`, `FE`, `DB`, or `QA` zones |
| **IV. Mandatory Verification & Design System (`perlica_design.md`)** | `ruff check .` + `pytest` (`backend/`); `npm run lint` + `npm run build` (`frontend/`); `perlica_design.md` single source of truth; `App.css` removed; `AGENTS.md` `antislop` rules | PASS | PASS | `perlica_design.md` tokens active in `frontend/src/index.css`, `frontend/src/App.css` removed, enforced per phase |
| **V. Bounded Self-Healing, SSE & MVP Scope** | Max 3 self-healing retries; zero fabrication on `ambiguous`; SSE trace with secret redaction; synthetic data only; 512 MB RAM safe | PASS | PASS | `upload_batches` (`CHECK 0..3`), `v_monthly_category_totals`, `trace/` broker + secret tests |

**Gate Result:** ALL PASS (zero violations; Complexity Tracking table empty).

## Project Structure

### Documentation (this feature)

```text
specs/001-perlica-core-platform/
├── plan.md              # This file (/speckit.plan output)
├── research.md          # Phase 0 architectural decisions & legacy fixes
├── data-model.md        # Phase 1 PostgreSQL 15+ schema, RLS matrix & RPCs
├── quickstart.md        # Phase 1 runnable end-to-end validation guide
├── contracts/
│   └── api-and-sse.md   # Phase 1 REST, RFC 7807, SSE & TypeScript contracts
├── checklists/
│   └── requirements.md  # Spec quality checklist (16/16 passed)
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root — aligned to Section 7.2 Strict Role Boundaries)

```text
backend/
├── pyproject.toml                   # [BE] perlica-backend deps (replaces bersama-backend-spike)
├── Dockerfile                       # [BE] 512 MB RAM-safe container image
├── .env.example                     # [BE] PERLICA env template
├── docker-compose.local.yml         # [DB] Local Postgres 15+ (perlica on port 54329)
├── app/                             # [BE] Exclusive Zone (remove legacy BERSAMA modules in Phase 1)
│   ├── main.py                      # FastAPI factory, CORS, x-request-id, RFC 7807, router mounts
│   ├── config/
│   │   ├── settings.py              # Pydantic Settings (Gemini/Groq, upload/retry/sandbox caps)
│   │   └── db.py                    # asyncpg pool (user_tx RLS + service_tx)
│   ├── deps/                        # get_current_user, require_roles(*allowed)
│   ├── errors/                      # RFC 7807 application/problem+json handlers
│   ├── log/                         # structlog structured logging
│   ├── llm/
│   │   └── client.py                # Google Gemini primary + Groq fallback + offline test mode
│   ├── tools/
│   │   ├── cleaning.py              # Indonesian Rupiah/date normalizer, duplicate & memory matcher
│   │   ├── finance_math.py          # Decimal cashflow history, MoM growth/downturn, causal drivers
│   │   └── sandbox.py               # Restricted subprocess Python runner (AST allowlist, 5s timeout)
│   ├── agents/
│   │   ├── data_engineer.py         # LangGraph self-healing cleaning loop (max 3 retries)
│   │   ├── economist.py             # Quantitative interpretation + what-if script synthesis
│   │   ├── advisor.py               # Task decomposition + policy recommendation staging
│   │   └── orchestrator.py          # Multi-agent LangGraph 1.x graph + trace emission
│   └── features/
│       ├── auth/                    # jwt.py, schemas.py, repository.py, service.py, router.py (/auth/me)
│       ├── transactions/            # /transactions/upload, /transactions, /transactions/batches/{id}
│       ├── governance/              # /agent/actions, /approve/{id}, /reject/{id}, /episodic-memory, /audit-logs
│       ├── ledger/                  # /ledger (grouped balanced journals + account summaries)
│       ├── analytics/               # /agent/plan, /agent/what-if, /cashflow-insights
│       └── trace/                   # In-memory pub/sub + DB replay SSE /agent/runs/{id}/stream
├── supabase/                        # [DB] Exclusive Zone
│   ├── local/00_supabase_shim.sql   # Local auth.users, auth.uid(), anon/authenticated/service_role
│   └── migrations/
│       ├── 0001_init_perlica_schema.sql
│       ├── 0002_rls_and_rbac_helpers.sql
│       ├── 0003_upload_batches_and_memory_lookup.sql
│       ├── 0004_atomic_approval_functions.sql
│       ├── 0005_cashflow_summary_functions.sql
│       └── 0006_final_indexes_and_grants_audit.sql
├── scripts/                         # [QA] Exclusive Zone
│   ├── seed_users.py                # Idempotent 4-role demo users + HS256 JWT printout
│   ├── seed_demo.py                 # 6-month synthetic dataset (UD Berkah Jaya Distribusi, Jul–Dec 2026)
│   ├── smoke_test_e2e.py            # Full 4-role end-to-end demo verification
│   └── sample_data/
│       ├── 01_rekap_lapangan_kotor.csv
│       ├── 02_transaksi_bersih_desember.csv
│       └── 03_oversized_or_corrupt.csv
└── tests/                           # [QA] Exclusive Zone
    ├── conftest.py
    ├── unit/
    │   ├── test_auth_jwt_rbac.py
    │   ├── test_data_engineer_cleaning.py
    │   ├── test_governance_endpoints.py
    │   ├── test_economist_math_and_fallback.py
    │   ├── test_sandbox_security.py
    │   └── test_sse_trace_safety.py
    └── integration/
        ├── test_rls_isolation.py
        └── test_atomic_approval_gate.py

frontend/
├── package.json                     # [QA kickoff] React 19, Vite 8, Tailwind v4, Recharts, Lucide, Router v7
├── public/
│   └── pixel-skyline.svg            # [QA] Repeatable pixel skyline tile from perlica_design.md Section 10
├── src/
│   ├── index.css                    # [QA] Global styles + Tailwind v4 theme tokens mapped directly to perlica_design.md (NO App.css or ad-hoc CSS files)
│   ├── App.tsx                      # [FE] Router v7 routes + RoleGuard (must NOT import App.css)
│   ├── types/contracts.ts           # [QA] Strict shared TS contracts (zero any)
│   ├── mocks/perlicaMocks.ts        # [QA] Realistic Indonesian MSME mock dataset
│   ├── lib/                         # [QA] apiClient.ts, supabaseClient.ts, formatters.ts
│   ├── components/
│   │   ├── ui/                      # [QA] Button, Card, Input, Select, Badge, Dialog, Tabs, Table, Skeleton
│   │   ├── shared/                  # [QA] PageHeader, StatusBadge, MoneyCell, EmptyState, ErrorBanner
│   │   └── features/                # [FE] layout/, auth/, transactions/, approvals/, analytics/, ai-ops/
│   ├── hooks/                       # [FE] useTheme, useDemoSession, useAuth, useAgentTraceStream
│   └── pages/                       # [FE] LoginPage, OverviewPage, TransactionsPage, AiOpsPage, ApprovalsPage, LedgerPage, AuditPage

docs/
├── erd_notes.md                     # [DB] Schema diff, RLS matrix & final Mermaid erDiagram
└── contracts/                       # [QA] api_contract_v1.md, release_readiness_report.md
```

**Structure Decision**: Preserve the existing separated monorepo (`backend/` + `frontend/`), strip legacy `BERSAMA` spike modules from `backend/app/` and `backend/tests/` in Phase 1, and enforce strict 4-role directory ownership (`BE`, `FE`, `DB`, `QA`) across the 6 execution phases defined in `PRD_PERLICA.md` Section 9.

## Execution Roadmap (6 Parallel Phases)

1. **Phase 1 — Cleanup, Foundation, Contracts & Design System:** `BE` strips legacy `BERSAMA` code and bootstraps FastAPI + `pyproject.toml`; `DB` replaces MySQL `init.sql` with `0001_init_perlica_schema.sql` + Docker Postgres; `QA` installs frontend packages, maps `frontend/src/index.css` & Tailwind v4 theme tokens directly to `perlica_design.md` (with `public/pixel-skyline.svg`), creates `contracts.ts`, `perlicaMocks.ts`, `apiClient.ts`, and `ui/`+`shared/` primitives; `FE` deprecates and removes `frontend/src/App.css`, builds the `perlica_design.md`-compliant App Shell, and wires the Router skeleton.
2. **Phase 2 — RLS, Supabase Auth JWT/RBAC & Login:** `DB` ships `0002_rls_and_rbac_helpers.sql`; `BE` implements `get_current_user`, `require_roles`, and `/api/v1/auth/me`; `FE` builds `/login` (with 1-click demo persona login) + `RoleGuard`; `QA` builds `seed_users.py` and JWT/RBAC/RLS tests.
3. **Phase 3 — Raw Ingestion & Autonomous Self-Healing Data Engineer:** `DB` ships `0003_upload_batches_and_memory_lookup.sql`; `BE` builds Gemini/Groq `llm/client.py`, `/transactions/upload`, and LangGraph `data_engineer.py` (3-retry cap, Indonesian Rupiah/date parser, duplicate & memory check); `FE` builds `/transactions` upload + Before/After preview; `QA` builds 6-month `seed_demo.py`, 3 messy CSVs, and cleaning unit tests.
4. **Phase 4 — Atomic HITL Approval Gate, Double-Entry Ledger & Episodic Memory:** `DB` ships `0004_atomic_approval_functions.sql`; `BE` builds `/agent/actions`, `/approve/{id}`, `/reject/{id}`, `/ledger`, `/episodic-memory`, `/audit-logs`; `FE` builds `/approvals`, `/ledger` (with real CSV export), and `/audit`; `QA` tests double-approval race conditions, unbalanced journal rejection, RBAC `403`, and Episodic Memory reuse.
5. **Phase 5 — Economist & Business Advisor Causal Diagnostics:** `DB` ships `0005_cashflow_summary_functions.sql`; `BE` builds `finance_math.py`, `economist.py`, `advisor.py`, `orchestrator.py`, `/agent/plan`, and `/cashflow-insights`; `FE` completes `/overview` Recharts trends & Causal Drivers panel; `QA` verifies spreadsheet-exact `Decimal` accuracy, zero-division safety, and Gemini->Groq fallback.
6. **Phase 6 — Restricted What-If Sandbox, Live SSE Trace & Production Wiring:** `BE` builds `sandbox.py`, `/agent/what-if`, and `/agent/runs/{id}/stream` SSE; `DB` ships `0006_final_indexes_and_grants_audit.sql` + final Mermaid ERD; `FE` builds `/ai-ops` Split-Pane Command Center, live SSE trace, and What-If Simulator; `QA` wires live API, tests sandbox security/timeout & SSE secret redaction, runs `smoke_test_e2e.py`, and executes Section 5.8 + deploy readiness audit.

## Complexity Tracking

> No Constitution Check violations. No justifications required.
