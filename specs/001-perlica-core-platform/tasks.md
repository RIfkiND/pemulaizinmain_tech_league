# Tasks: PERLICA Core Platform

**Input**: Design documents from `specs/001-perlica-core-platform/`  
**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/api-and-sse.md](./contracts/api-and-sse.md), [quickstart.md](./quickstart.md)  
**Governance**: `.specify/memory/constitution.md` (v2.1.0), `perlica_design.md` (single source of truth for all frontend UI styling, layout, typography, spacing, and color tokens), `PRD_PERLICA.md` (Section 0, Section 5.8, Section 7.2, Section 9), `AGENTS.md`

**Organization**: Tasks are organized strictly by the **6 Phases** and **4 Roles (`BE`, `FE`, `DB`, `QA`)** defined in `PRD_PERLICA.md` so all 4 engineers can execute in parallel with zero file conflicts. Each phase maps to prioritized user stories (`US1`–`US6`) and ends with mandatory verification commands.

## Format: `- [ ] [TaskID] [P?] [Story?] Description with exact file path`

- **`[P]`**: Parallelizable (touches an exclusive role folder / distinct file with no incomplete intra-role dependency).
- **`[US#]`**: Maps user-story phase tasks to `spec.md` (`US1`–`US6`). Setup tasks omit `[US#]`.
- **Phase-Stop Rule**: When assigned a specific Phase & Role (e.g., `"Phase 1 - Role BE"`), complete ONLY that role's tasks in that phase, run the verification commands, and **STOP**.

## Strict Role Boundaries (`PRD_PERLICA.md` Section 7.2)

| Role | Exclusive Zone (ALLOWED) | Restricted Zone (MUST NOT Touch) |
| :--- | :--- | :--- |
| **`BE`** | `backend/app/**`, `backend/pyproject.toml`, `backend/Dockerfile`, `backend/.env.example` | `frontend/**`, `backend/supabase/migrations/**`, `backend/scripts/**` |
| **`FE`** | `frontend/src/pages/**`, `frontend/src/components/features/**`, `frontend/src/hooks/**`, `frontend/src/App.tsx` *(legacy `frontend/src/App.css` is deprecated and MUST be removed, never reintroduced)* | `backend/**`, `frontend/src/components/ui/**`, `frontend/src/mocks/**`, `frontend/src/types/contracts.ts` |
| **`DB`** | `backend/supabase/migrations/**`, `backend/supabase/local/**`, `backend/docker-compose.local.yml`, `docs/erd_notes.md` | `frontend/**`, `backend/app/**`, `backend/scripts/**` |
| **`QA`** | `docs/contracts/**`, `frontend/package.json`, `frontend/vite.config.ts`, `frontend/src/index.css`, `frontend/src/types/contracts.ts`, `frontend/src/mocks/**`, `frontend/src/lib/**`, `frontend/src/components/ui/**`, `frontend/src/components/shared/**`, `backend/scripts/**`, `backend/tests/**` | `backend/supabase/migrations/**`, internal logic of `backend/app/**` |

---

## Phase 1: Cleanup Legacy Code, Monorepo Foundation, Contracts & Design System

**Purpose**: Strip legacy `BERSAMA` spike code from `backend/`, bootstrap pure PostgreSQL 15+ schema in `backend/supabase/`, install frontend packages & lock shared TypeScript contracts/UI primitives, and build the monochromatic `zinc` App Shell + routing skeleton.

### Role `BE` (`feat/be-clean-foundation`)
- [ ] T001 [P] Remove legacy `BERSAMA` domain modules (`backend/app/ai/`, `backend/app/features/agents/`, `backend/app/features/common/`, `backend/app/gateway/`, `backend/app/policy/`, `backend/app/retrieval/`, `backend/app/worker/`, `backend/app/billing.py`) while preserving `backend/app/config/db.py`, `backend/app/features/auth/jwt.py`, `backend/app/errors/`, and `backend/app/log/`
- [ ] T002 [P] Update `backend/pyproject.toml` (`name = "perlica-backend"`, Python `>=3.12`, FastAPI, `asyncpg`, `pandas`, `numpy`, `scipy`, `openpyxl`, `langgraph>=1.0`, `google-genai`, `groq`, `python-multipart`, `pytest`, `ruff`), `backend/.env.example`, and 512 MB-safe `backend/Dockerfile`
- [ ] T003 Update `backend/app/config/settings.py` with PERLICA settings (`DATABASE_URL`, `DB_STATEMENT_CACHE_SIZE=0`, Supabase JWT vars, `GEMINI_MODEL="gemini-3.5-flash-lite"`, `GROQ_MODEL="openai/gpt-oss-120b"`, `LLM_TIMEOUT_SECONDS=20`, `MAX_UPLOAD_MB=5`, `MAX_UPLOAD_ROWS=2000`, `SELF_HEAL_MAX_RETRIES=3`, `SANDBOX_TIMEOUT_SECONDS=5`)
- [ ] T004 Rebuild `backend/app/main.py` with `"PERLICA API"` factory, CORS & `x-request-id` middleware, RFC 7807 handlers, standard `ApiResponse[T]` envelope, and `GET /api/v1/health`

### Role `DB` (`feat/db-postgres-bootstrap`)
- [ ] T005 [P] Update `backend/docker-compose.local.yml` (`POSTGRES_DB: perlica` on port `54329:5432`) and align `backend/supabase/local/00_supabase_shim.sql` (`anon`, `authenticated`, `service_role`, `auth.users`, `auth.uid()`)
- [ ] T006 Delete legacy MySQL `backend/supabase/migrations/init.sql` and create `backend/supabase/migrations/0001_init_perlica_schema.sql` implementing core PostgreSQL 15+ tables per `data-model.md` (`users.id`, `users.email`, `roles.code` seeded with `'owner'`/`'ops_manager'`/`'finance_staff'`/`'field_staff'`, `user_roles`, `on_auth_user_created` trigger, `transactions.raw_data`/`transactions.transaction_type`/`transactions.amount`/`transactions.validation_status` CHECK constraint, double-entry `ledger.journal_id`/`ledger.line_no`/`ledger.entry_type`/`ledger.amount`, `cashflow_insights.period_label`/`cashflow_insights.trend_status`, `pending_actions.action_type`/`pending_actions.status`, `episodic_memory.keyword` case-insensitive unique index, `audit_logs.actor_type`, and primary indexes)
- [ ] T007 [P] Document ERD relationships and fixes from legacy `init.sql` in `docs/erd_notes.md`

### Role `QA` (`feat/qa-contracts-and-ui-primitives`) — *Use `antislop` during*
- [ ] T008 [P] Install Tailwind CSS v4, `lucide-react`, `recharts`, `react-router-dom`, `@supabase/supabase-js`, `zod`, `react-hook-form`, `@hookform/resolvers`, `clsx`, `tailwind-merge` in `frontend/package.json`; configure `frontend/vite.config.ts`, `frontend/public/pixel-skyline.svg`, and `frontend/src/index.css` mapping all CSS custom properties, utility classes (`.pixel-dither`, `.pixel-frame`, `.pixel-loader`, `.pixel-skyline`), typography (`Plus Jakarta Sans` + `tabular-nums`, `IBM Plex Mono`, `Pixelify Sans`), and Tailwind v4 `@theme` tokens directly to `perlica_design.md` (no ad-hoc CSS files)
- [ ] T009 [P] Define strict TypeScript domain, API envelope, RFC 7807, and SSE contracts (zero `any`) in `frontend/src/types/contracts.ts` and publish endpoint reference in `docs/contracts/api_contract_v1.md`
- [ ] T010 Create Indonesian currency/percentage/WIB date formatters in `frontend/src/lib/formatters.ts` and Bearer-authenticated fetch wrapper with `VITE_DEMO_MODE` toggle in `frontend/src/lib/apiClient.ts`
- [ ] T011 [P] Create realistic Indonesian distribution MSME mock data (`"UD Berkah Jaya Distribusi"`, 4 role profiles, 6-month insights with December downturn, raw/cleaned/ambiguous rows, balanced journals, pending actions, episodic rules, audit logs, SSE trace events) in `frontend/src/mocks/perlicaMocks.ts`
- [ ] T012 [P] Build UI primitives in `frontend/src/components/ui/` (`Button`, `Card`, `Input`, `Select`, `Badge`, `Dialog`, `Tabs`, `Table`, `Skeleton`) and shared components in `frontend/src/components/shared/` (`PageHeader`, `StatusBadge`, `MoneyCell`, `EmptyState`, `ErrorBanner`) strictly following `perlica_design.md` tokens, typography, component states, and responsive rules (no `App.css` or ad-hoc CSS files)

### Role `FE` (`feat/fe-app-shell-and-overview`) — *Reference `perlica_design.md` for all views/components; do NOT reintroduce `App.css`*
- [x] T013 [P] Deprecate and delete legacy `frontend/src/App.css`, remove its import from `frontend/src/App.tsx`, and implement `frontend/src/hooks/useTheme.ts` and `frontend/src/hooks/useDemoSession.ts` (4-role demo switcher backed by `perlicaMocks`) *(App.css removed and migrated to `perlica_design.md` tokens in `frontend/src/index.css`)*
- [ ] T014 Build responsive App Shell strictly following `perlica_design.md` in `frontend/src/components/features/layout/AppSidebar.tsx` (role-aware navigation + `tabular-nums` `WAITING_APPROVAL` counter) and `frontend/src/components/features/layout/AppTopbar.tsx` (`h-14`, `"UD Berkah Jaya Distribusi"`, role switcher, mobile drawer with zero overflow at 360px+)
- [ ] T015 Wire real `react-router-dom` routes in `frontend/src/App.tsx` (`/overview`, `/transactions`, `/ai-ops`, `/approvals`, `/ledger`, `/audit`) with role-based *Access Restricted* guard and initial `frontend/src/pages/OverviewPage.tsx` (KPIs + 4 Mandatory UI States) and structured placeholder pages for `/transactions`, `/ai-ops`, `/approvals`, `/ledger`, `/audit`

**Phase 1 Verification Commands**:
- `BE` / `DB`: `cd backend; ruff check .` and `python -c "from app.main import create_app; app = create_app(); print(app.title)"` (plus local Postgres startup check for `00_supabase_shim.sql` + `0001_init_perlica_schema.sql`)
- `FE` / `QA`: `cd frontend; npm run lint; npm run build` + `PRD_PERLICA.md` Section 5.8 Pre-Flight Self-Audit

**Checkpoint**: Monorepo foundation, PostgreSQL bootstrap schema, shared contracts, UI primitives, and App Shell are verified.

---

## Phase 2: Row Level Security (RLS), Supabase Auth JWT/RBAC & Login Page (`US6` — Priority: P3, Foundational Auth)

**Goal**: Enforce PostgreSQL Row Level Security across all tables, add FastAPI JWT + 4-role RBAC dependencies (`/api/v1/auth/me`), build `/login` with 1-click demo persona switching and `RoleGuard`, and seed 4 demo accounts with unit/integration RBAC tests.

**Independent Test**: Sign in as each of the 4 roles (`owner`, `ops_manager`, `finance_staff`, `field_staff`); verify `401` on invalid/expired JWTs, `403` on unauthorized endpoints, RLS isolation for `field_staff` in Postgres, and role-based redirects/guards in the browser.

### Role `DB` (`feat/db-rls-policies`)
- [ ] T016 [P] [US6] Create `backend/supabase/migrations/0002_rls_and_rbac_helpers.sql` implementing `SECURITY DEFINER` helpers (`public.current_user_roles()`, `public.has_any_role(text[])` with `SET search_path = public`), `ENABLE`/`FORCE ROW LEVEL SECURITY`, and per-role RLS policies on all core tables per `data-model.md` (`users`, `roles`, `user_roles`, `transactions`, `ledger`, `cashflow_insights`, `pending_actions`, `episodic_memory`, `audit_logs`)
- [ ] T017 [P] [US6] Update `docs/erd_notes.md` with the per-role RLS policy matrix

### Role `BE` (`feat/be-auth-rbac-guard`)
- [ ] T018 [P] [US6] Implement PERLICA auth schemas (`RoleCode`, `AuthenticatedUser`, `PermissionsSummary`) in `backend/app/features/auth/schemas.py` and user/role sync repository & service in `backend/app/features/auth/repository.py` and `backend/app/features/auth/service.py` (safe upsert with default `'field_staff'` per `data-model.md` `roles.code`)
- [ ] T019 [US6] Implement `get_current_user` and `require_roles(*allowed: RoleCode)` dependencies (RFC 7807 `401`/`403`) in `backend/app/deps/auth.py`
- [ ] T020 [US6] Implement `GET /api/v1/auth/me` in `backend/app/features/auth/router.py`, mount in `backend/app/main.py`, and remove any leftover unused BERSAMA OAuth redirect code

### Role `FE` (`feat/fe-login-and-rbac-guard`) — *Use `antislop` during*
- [ ] T021 [P] [US6] Implement `AuthProvider` and `useAuth` hook in `frontend/src/hooks/useAuth.ts` and `RoleGuard` component in `frontend/src/components/features/auth/RoleGuard.tsx` (redirects `field_staff` -> `/transactions`, others -> `/overview`; disables approvals for `finance_staff`)
- [ ] T022 [US6] Build asymmetric split-screen `frontend/src/pages/LoginPage.tsx` (`react-hook-form` + `zod`, Supabase `signInWithPassword` + `/api/v1/auth/me`, plus 1-click Competition Demo Quick Login for `"H. Budi Santoso - Owner"`, `"Rina Kartika - Manajer Operasional"`, `"Sari Rahmawati - Staf Keuangan"`, `"Dimas Pratama - Staf Lapangan"`) and integrate `RoleGuard` in `frontend/src/App.tsx`

### Role `QA` (`feat/qa-auth-seed-and-tests`)
- [ ] T023 [P] [US6] Create `frontend/src/lib/supabaseClient.ts` to supply browser Supabase access tokens to `frontend/src/lib/apiClient.ts`
- [ ] T024 [P] [US6] Replace legacy seed script and create idempotent `backend/scripts/seed_users.py` seeding all 4 demo accounts (`budi.owner@berkahjaya.id`, `rina.ops@berkahjaya.id`, `sari.finance@berkahjaya.id`, `dimas.field@berkahjaya.id`) and printing HS256 JWT tokens
- [ ] T025 [US6] Remove legacy BERSAMA tests in `backend/tests/`, build JWT/AsyncClient fixtures in `backend/tests/conftest.py`, write unit tests in `backend/tests/unit/test_auth_jwt_rbac.py`, and write RLS isolation tests in `backend/tests/integration/test_rls_isolation.py`

**Phase 2 Verification Commands**:
- `BE` / `DB` / `QA`: `cd backend; ruff check .; pytest tests/unit` (and `pytest tests/integration` when local Postgres is active)
- `FE`: `cd frontend; npm run lint; npm run build` + `PRD_PERLICA.md` Section 5.8 Pre-Flight Self-Audit

**Checkpoint**: Auth, 4-role RBAC, and PostgreSQL RLS isolation are verified — user story delivery phases can now proceed.

---

## Phase 3: Raw Transaction Ingestion (CSV/Excel) & Autonomous Self-Healing Data Engineer Agent (`US1` — Priority: P1) 🎯 MVP

**Goal**: Deliver lossless raw CSV/XLSX & daily field transaction ingestion, Gemini-primary / Groq-fallback LLM client, LangGraph Data Engineer Agent with bounded 3-retry self-healing, duplicate & `episodic_memory` matching, zero fabrication on `ambiguous` rows, and the `/transactions` Before/After preview UI.

**Independent Test**: Upload `backend/scripts/sample_data/01_rekap_lapangan_kotor.csv` containing mixed Indonesian currency (`"Rp 2.450.000"`, `"350rb"`, `"1,2 jt"`), mixed dates (`"28/12/2026"`, `"28 Des 2026"`), duplicates, `"Transfer Pak Slamet"`, and a blank-amount row; confirm valid rows normalize cleanly within <= 3 retries, duplicates flag accurately, blank/ambiguous rows queue `clarify_transaction` with zero guessed numbers, and cleaned rows queue balanced `approve_ledger` drafts.

### Role `DB` (`feat/db-ingestion-batch-tracking`)
- [ ] T026 [P] [US1] Create `backend/supabase/migrations/0003_upload_batches_and_memory_lookup.sql` defining `public.upload_batches` per `data-model.md` (`upload_batches.total_rows`, `upload_batches.heal_retry_count` CHECK 0..3, `upload_batches.status`), linking `transactions.upload_batch_id` FK with RLS, adding `public.match_episodic_category(p_description text)`, and creating duplicate-detection index `transactions(transaction_date, amount)`
- [ ] T027 [P] [US1] Update `docs/erd_notes.md` with `upload_batches` and `match_episodic_category` documentation

### Role `BE` (`feat/be-upload-and-data-engineer-agent`)
- [ ] T028 [P] [US1] Implement LLM Engine wrapper in `backend/app/llm/client.py` using `google-genai` (`settings.gemini_model`) as primary, automatic `groq` (`settings.groq_model`) fallback emitting `fallback_triggered`, and deterministic offline mode for unit tests
- [ ] T029 [P] [US1] Implement deterministic cleaning tools in `backend/app/tools/cleaning.py` (Indonesian Rupiah parser for `"Rp 1.450.000,-"`, `"1.450rb"`, `"1,45 jt"`, `"IDR 1450000"` -> `Decimal(15,2)` with checksum check; Indonesian date normalizer for `"30/12/2026"`, `"30-12-26"`, `"30 Des 2026"`, `"2026-12-30"`; intra-batch & DB duplicate detection; `episodic_memory` matcher)
- [ ] T030 [US1] Implement LangGraph Data Engineer Agent in `backend/app/agents/data_engineer.py` with conditional self-healing loop capped at `settings.self_heal_max_retries` (3), staging balanced `approve_ledger` drafts for `'cleaned'` rows and `clarify_transaction` actions for `'ambiguous'` rows per `data-model.md` (`transactions.validation_status`, `pending_actions.action_type`, `pending_actions.status`), and writing `SELF_HEALING_COMPLETED` to `audit_logs`
- [ ] T031 [US1] Implement `POST /api/v1/transactions/upload` (`.csv`/`.xlsx` or daily JSON, `<= MAX_UPLOAD_MB`, `<= MAX_UPLOAD_ROWS`, lossless `raw_data` persistence), `GET /api/v1/transactions` (RLS `user_tx`), and `GET /api/v1/transactions/batches/{batch_id}` in `backend/app/features/transactions/` and mount in `backend/app/main.py`

### Role `FE` (`feat/fe-upload-and-healing-preview`) — *Use `antislop` during*
- [ ] T032 [P] [US1] Build CSV/XLSX dropzone (5 MB client validation + real client-generated sample CSV download), mobile `"Input Catatan Transaksi Harian"` tab, and Self-Healing Status Bar in `frontend/src/components/features/transactions/UploadPanel.tsx`
- [ ] T033 [US1] Build batch summary cards (`tabular-nums`, retry count `0/3`–`3/3`, direct link to `/approvals` for `owner`/`ops_manager`), Before (`raw_amount`) vs After (`amount` + `cleaning_notes`) comparison table with working status filter tabs (`"Semua"`, `"Cleaned"`, `"Ambiguous"`, `"Duplicate"`, `"Verified"`) and search, and 4 Mandatory UI States in `frontend/src/pages/TransactionsPage.tsx` and `frontend/src/components/features/transactions/`

### Role `QA` (`feat/qa-messy-datasets-and-healing-tests`)
- [ ] T034 [P] [US1] Create 6-month synthetic MSME dataset generator (`"UD Berkah Jaya Distribusi"`, July–November 2026 growth + December 2026 traceable downturn, initial `episodic_memory`, balanced `ledger`, active `pending_actions`) in `backend/scripts/seed_demo.py`
- [ ] T035 [P] [US1] Create 3 sample upload files in `backend/scripts/sample_data/`: `01_rekap_lapangan_kotor.csv`, `02_transaksi_bersih_desember.csv`, and `03_oversized_or_corrupt.csv`
- [ ] T036 [US1] Write cleaning & self-healing unit tests (Indonesian Rupiah/date variations, zero fabrication on blank amounts, max 3 retries, `episodic_memory` auto-mapping) in `backend/tests/unit/test_data_engineer_cleaning.py`

**Phase 3 Verification Commands**:
- `BE` / `DB` / `QA`: `cd backend; ruff check .; pytest tests/unit`
- `FE`: `cd frontend; npm run lint; npm run build` + `PRD_PERLICA.md` Section 5.8 Pre-Flight Self-Audit

**Checkpoint**: User Story 1 (MVP ingestion & self-healing cleaning) is independently functional and tested.

---

## Phase 4: Human-in-the-Loop (HITL) Approval Gate, Double-Entry Ledger & Episodic Memory (`US2` — Priority: P1) 🎯 MVP

**Goal**: Deliver race-safe atomic approval/rejection PL/pgSQL functions (`approve_action`, `reject_action`), governance & ledger FastAPI endpoints, `/approvals`, `/ledger` (with real CSV export), and `/audit` UI pages, plus concurrency/RBAC/imbalance/memory tests.

**Independent Test**: Send 2 concurrent approvals for a balanced journal draft as `owner` (exactly 1 succeeds `200`, 1 returns `409 Conflict`, 1 journal posted + 1 `audit_logs` row); verify `422` + 0 rows on unbalanced journal; verify `403` for `field_staff`/`finance_staff`; verify clarifying `"Toko Makmur"` -> `"Penjualan Grosir"` with memory enabled auto-categorizes `"Setoran Toko Makmur Minggu 4"`.

### Role `DB` (`feat/db-atomic-approval-rpc`)
- [ ] T037 [P] [US2] Create `backend/supabase/migrations/0004_atomic_approval_functions.sql` implementing `public.approve_action(p_action_id, p_reviewer_id, p_resolution)` (`'owner'`/`'ops_manager'` check, `FOR UPDATE` row lock, `WAITING_APPROVAL` check -> `23505`, `SUM(debit) == SUM(credit)` check on `approve_ledger`, `clarify_transaction` + `episodic_memory` upsert, `audit_logs` insert) and `public.reject_action(p_action_id, p_reviewer_id, p_reason)` per `data-model.md` (`pending_actions.status`, `ledger.entry_type`, `ledger.amount`, `episodic_memory.keyword`, `audit_logs.actor_type`), revoking `PUBLIC`/`anon`/`authenticated` and granting `EXECUTE` exclusively to `service_role`

### Role `BE` (`feat/be-approval-ledger-audit-api`)
- [ ] T038 [P] [US2] Implement governance endpoints in `backend/app/features/governance/` (`GET /api/v1/agent/actions`, `POST /api/v1/agent/approve/{action_id}` taking `reviewer_id` strictly from JWT and mapping SQL errors to RFC 7807 `409`/`422`/`404`, `POST /api/v1/agent/reject/{action_id}`, `GET /api/v1/episodic-memory`, `GET /api/v1/audit-logs`) with `require_roles` enforcement
- [ ] T039 [P] [US2] Implement General Ledger endpoint `GET /api/v1/ledger` (grouped by `journal_id` with `Decimal` total debit/credit, `is_balanced`, and per-account balance summary) in `backend/app/features/ledger/` and mount governance + ledger routers in `backend/app/main.py`

### Role `FE` (`feat/fe-approval-inbox-ledger-audit`) — *Use `antislop` during*
- [ ] T040 [P] [US2] Build **Approval Inbox** in `frontend/src/pages/ApprovalsPage.tsx` and `frontend/src/components/features/approvals/` (status filter tabs, action type badges, Glass-Box reasoning box, Debit/Credit preview table with `"Seimbang (Debit = Kredit)"`, `clarify_transaction` category/type/keyword form + `"Simpan kata kunci ke Episodic Memory untuk unggahan berikutnya"`, `"Setujui & Eksekusi"` / `"Tolak"` dialog with Escape support, Read-Only mode for `finance_staff`, 4 Mandatory UI States)
- [ ] T041 [P] [US2] Build **General Ledger** in `frontend/src/pages/LedgerPage.tsx` (top `tabular-nums` metric cards, double-entry table grouped by `journal_id`, and working client-side `.csv` export button)
- [ ] T042 [P] [US2] Build **Audit Trail & Episodic Memory** in `frontend/src/pages/AuditPage.tsx` (Tab 1: divided-row immutable audit logs distinguishing `"Manusia"` vs `"Agen AI"` with expandable JSON; Tab 2: learned `episodic_memory` keyword -> category rules)

### Role `QA` (`feat/qa-approval-concurrency-tests`)
- [ ] T043 [P] [US2] Write governance RBAC & anti-spoofing unit tests (`403` for `field_staff`/`finance_staff`, ignored client `approver_id`) in `backend/tests/unit/test_governance_endpoints.py`
- [ ] T044 [US2] Write PostgreSQL integration tests (parallel `asyncio.gather` double-approval `200` + `409`, unbalanced journal `422` + 0 rows, `"Toko Makmur"` -> `"Penjualan Grosir"` Episodic Memory reuse on `"Setoran Toko Makmur Minggu 4"`) in `backend/tests/integration/test_atomic_approval_gate.py`

**Phase 4 Verification Commands**:
- `BE` / `DB` / `QA`: `cd backend; ruff check .; pytest tests/unit` (and `pytest tests/integration` when local Postgres is active)
- `FE`: `cd frontend; npm run lint; npm run build` + `PRD_PERLICA.md` Section 5.8 Pre-Flight Self-Audit

**Checkpoint**: User Stories 1 & 2 (complete core MVP bookkeeping + HITL governance loop) are independently functional and verified.

---

## Phase 5: Economist & Business Advisor Agents — Zero-Hallucination Growth/Downturn & Causal Analysis (`US3` — Priority: P2)

**Goal**: Deliver RAM-efficient SQL aggregation views + `agent_runs` tracking, deterministic `Decimal` trend & causal driver math, LangGraph Economist + Business Advisor orchestration (`/api/v1/agent/plan`, `/api/v1/cashflow-insights`), full `/overview` Recharts analytics UI, and spreadsheet-exact accuracy + Gemini->Groq fallback tests.

**Independent Test**: Run `POST /api/v1/agent/plan` on the 6-month seeded dataset; verify `total_income`, `total_expense`, `net_profit`, `growth_rate_pct`, and ranked `top_drivers` match independent manual `Decimal` calculations exact to Rp 0.01, zero-prior-period returns `growth_rate_pct = None`, policy drafts enter `pending_actions` (`WAITING_APPROVAL`), and simulated Gemini outage fails over seamlessly to Groq.

### Role `DB` (`feat/db-cashflow-aggregation-views`)
- [ ] T045 [P] [US3] Create `backend/supabase/migrations/0005_cashflow_summary_functions.sql` implementing `public.v_monthly_category_totals` (`security_invoker = true`), `public.agent_runs` per `data-model.md` (`agent_runs.run_type`, `agent_runs.status`, `agent_runs.used_fallback`, `agent_runs.trace_events`) with RLS, and `cashflow_insights(period_label)` upsert index; update `docs/erd_notes.md`

### Role `BE` (`feat/be-economist-advisor-orchestrator`)
- [ ] T046 [P] [US3] Implement deterministic financial math module in `backend/app/tools/finance_math.py` (`get_cashflow_history`, `analyze_income_expense_trend` using `Decimal` `ROUND_HALF_UP`, safe divide-by-zero returning `None`, `trend_status` per `data-model.md` `cashflow_insights.trend_status`, and ranked per-category `top_drivers`)
- [ ] T047 [US3] Implement **Economist Agent** (`backend/app/agents/economist.py`), **Business Advisor Agent** (`backend/app/agents/advisor.py`), and **LangGraph 1.x Multi-Agent Orchestrator** (`backend/app/agents/orchestrator.py`) decomposing instructions, citing only Python-computed figures, staging `policy_recommendation`/`adjust_budget` into `pending_actions`, and recording runs in `agent_runs`
- [ ] T048 [US3] Implement `POST /api/v1/agent/plan` and `GET /api/v1/cashflow-insights` in `backend/app/features/analytics/` (`require_roles("owner", "ops_manager", "finance_staff")`) and mount in `backend/app/main.py`

### Role `FE` (`feat/fe-overview-causal-analytics`) — *Use `antislop` during*
- [ ] T049 [P] [US3] Build 6-month Recharts visualization (`CashflowTrendChart.tsx` with monochromatic `#18181b`/`#a1a1aa` bars, `#dc2626` downturn highlight, fixed-height `ResponsiveContainer`, working `"3 Bulan"`/`"6 Bulan"` selector) and `CausalDriversPanel.tsx` (ranked drivers + `"Jalankan Diagnostik Ulang di AI Ops"` & `"Tinjau Rekomendasi Efisiensi"` CTAs) in `frontend/src/components/features/analytics/`
- [ ] T050 [US3] Assemble complete **Cashflow Overview & Causal Diagnostics** page in `frontend/src/pages/OverviewPage.tsx` with current-month `tabular-nums` KPI row, trend chart, causal drivers panel, and 4 Mandatory UI States

### Role `QA` (`feat/qa-financial-math-verification`)
- [ ] T051 [US3] Write spreadsheet-exact `Decimal` accuracy tests, divide-by-zero / single-period edge-case tests, and Gemini->Groq fallback (`used_fallback == True`, zero direct `ledger` writes) tests in `backend/tests/unit/test_economist_math_and_fallback.py`

**Phase 5 Verification Commands**:
- `BE` / `DB` / `QA`: `cd backend; ruff check .; pytest tests/unit`
- `FE`: `cd frontend; npm run lint; npm run build` + `PRD_PERLICA.md` Section 5.8 Pre-Flight Self-Audit

**Checkpoint**: User Story 3 (causal growth/downturn diagnostics & policy staging) is independently functional and verified.

---

## Phase 6: Dynamic What-If Python Sandbox, Live Glass-Box SSE Trace & Final Production Wiring (`US4` & `US5` — Priority: P2/P3 + Final Polish)

**Goal**: Deliver the isolated 5-second Python subprocess What-If simulator (`/api/v1/agent/what-if`), live SSE Glass-Box Reasoning Trace (`/api/v1/agent/runs/{run_id}/stream`), append-only immutability triggers on `audit_logs` & `ledger`, the `/ai-ops` Split-Pane Command Center + What-If Simulator UI, full `FE` ↔ `BE` live wiring, sandbox/SSE security tests, end-to-end smoke test, and production readiness audit.

**Independent Test**: Run `backend/scripts/smoke_test_e2e.py` end-to-end across all 4 roles; verify `import os`, `open('/etc/passwd')`, and `while True: pass` are blocked/killed within `<= 5.5s`; verify live SSE trace streams ordered events with zero leaked secrets; confirm 100% pass on all backend/frontend build, lint, test, and Section 5.8 checks.

### Role `BE` (`feat/be-whatif-sandbox-and-sse`)
- [ ] T052 [P] [US4] Implement Restricted Python Runner (`execute_analysis_code`) in `backend/app/tools/sandbox.py` (AST validation blocking disallowed imports, dangerous builtins, and `__*` attribute access; isolated `python -I` subprocess with empty `env={}`, JSON stdin/stdout, and hard `settings.sandbox_timeout_seconds` 5.0s `process.kill()`)
- [ ] T053 [US4] Implement `POST /api/v1/agent/what-if` (structured parameters & Economist-translated natural-language scenarios, returning `baseline` vs `projected` + optional `pending_actions` staging) in `backend/app/features/analytics/`
- [ ] T054 [P] [US5] Implement in-memory async pub/sub broker + `agent_runs.trace_events` replay and `GET /api/v1/agent/runs/{run_id}/stream` (`text/event-stream`, strict secret redaction) in `backend/app/features/trace/` and mount in `backend/app/main.py`

### Role `DB` (`feat/db-final-indexes-and-security-audit`)
- [ ] T055 [P] [US5] Create `backend/supabase/migrations/0006_final_indexes_and_grants_audit.sql` adding `BEFORE UPDATE OR DELETE` append-only immutability triggers on `public.audit_logs` (`'audit_logs bersifat immutable (append-only)'`) and `public.ledger`, plus remaining FK indexes (`transactions(uploaded_by)`, `pending_actions(target_transaction_id)`, `pending_actions(reviewed_by)`, `audit_logs(action_id)`, `agent_runs(requested_by, created_at DESC)`)
- [ ] T056 [P] [US5] Finalize `docs/erd_notes.md` with the complete publication-ready Mermaid `erDiagram` for the Technical Proposal Appendix

### Role `FE` (`feat/fe-ai-ops-sse-and-whatif-simulator`) — *Use `antislop` during*
- [ ] T057 [P] [US5] Implement `frontend/src/hooks/useAgentTraceStream.ts` (live SSE subscription to `/api/v1/agent/runs/{run_id}/stream` + offline demo playback) and `frontend/src/components/features/ai-ops/GlassBoxTracePanel.tsx` (clean `bg-zinc-50/80` chronological step timeline with retry/fallback badges, zero hacker-terminal styling)
- [ ] T058 [P] [US4] Build `frontend/src/components/features/ai-ops/WhatIfSimulatorPanel.tsx` (precision `-30%..+30%` / `-20%..+20%` `tabular-nums` controls, optional custom prompt, `"Hitung Simulasi Kode Python"` & `"Reset Parameter"` buttons, side-by-side Baseline vs Projected cards, Recharts comparison chart, and `"Ajukan Skenario sebagai Draf Kebijakan ke Approval Inbox"` CTA)
- [ ] T059 [US4] Assemble Split-Pane **AI Ops Command Center & What-If Simulator** in `frontend/src/pages/AiOpsPage.tsx` (Tab 1: diagnostic instruction input + 3 contextual Indonesian MSME quick prompts + Economist/Advisor results + live `GlassBoxTracePanel`; Tab 2: `WhatIfSimulatorPanel`; respecting `prefers-reduced-motion`)

### Role `QA` (`feat/qa-e2e-wiring-sandbox-and-prod-audit`) — *Use `antislop` during*
- [ ] T060 [P] [US4] Write sandbox security & timeout unit tests (`import os`, `subprocess`, `socket`, `__import__`, `open('/etc/passwd')`, `().__class__.__bases__`, `eval`, `while True: pass` killed `<= 5.5s`, valid `Decimal` simulation) in `backend/tests/unit/test_sandbox_security.py`
- [ ] T061 [P] [US5] Write SSE contract & secret redaction unit tests (verifying `AgentTraceEvent` schema and zero leakage of dummy `Settings` secrets) in `backend/tests/unit/test_sse_trace_safety.py`
- [ ] T062 Wire `frontend/src/lib/apiClient.ts` to live FastAPI REST + SSE endpoints (`VITE_DEMO_MODE=false` with graceful offline fallback) and implement full 4-role end-to-end smoke test in `backend/scripts/smoke_test_e2e.py`
- [ ] T063 Audit entire `frontend/src/` against `PRD_PERLICA.md` Section 5.8 Pre-Flight Self-Audit Checklist and write Vercel + Render 512 MB RAM deployment audit to `docs/contracts/release_readiness_report.md`

**Phase 6 Verification Commands**:
- `BE` / `DB` / `QA`: `cd backend; ruff check .; pytest tests/unit; pytest tests/integration; uv run python scripts/smoke_test_e2e.py`
- `FE` / `QA`: `cd frontend; npm run lint; npm run build` + `PRD_PERLICA.md` Section 5.8 Pre-Flight Self-Audit

**Checkpoint**: All 6 Phases, 6 User Stories, and competition acceptance checks pass 100%.

---

## Dependencies & Execution Order

### Phase Dependencies
- **Phase 1 (Setup)**: No dependencies — all 4 roles start in parallel (`FE` consumes `QA`'s `contracts.ts` & `ui/` once merged or against matching contract stubs).
- **Phase 2 (Auth / RLS / US6)**: Depends on Phase 1 completion — blocks user story phases requiring live JWT/RLS.
- **Phase 3 (US1 — Upload & Self-Healing)**: Depends on Phase 2.
- **Phase 4 (US2 — HITL Approval, Ledger & Episodic Memory)**: Depends on Phase 2 (and integrates with Phase 3 `pending_actions` payloads).
- **Phase 5 (US3 — Economist & Advisor Causal Diagnostics)**: Depends on Phase 2 + Phase 3/4 transaction & ledger schema.
- **Phase 6 (US4 & US5 — What-If Sandbox, Live SSE & Production Wiring)**: Depends on Phase 5 (`agent_runs` + orchestrator) and completes final cross-app integration.

### Parallel Execution Example (Within Any Phase)
```text
# All 4 engineers work concurrently on isolated branches with zero file conflicts:
DB Engineer -> feat/db-*  (backend/supabase/migrations/**, docs/erd_notes.md)
BE Engineer -> feat/be-*  (backend/app/**)
FE Engineer -> feat/fe-*  (frontend/src/pages/**, frontend/src/components/features/**, frontend/src/hooks/**)
QA Engineer -> feat/qa-*  (backend/scripts/**, backend/tests/**, frontend/src/mocks/**, frontend/src/lib/**)
```

### Implementation Strategy (MVP First)
1. **Core MVP (Phases 1–4 — Must Ship):** Cleanup & Foundation -> Auth/RLS (`US6`) -> Upload & Self-Healing (`US1`) -> Atomic HITL Approval, Balanced Ledger & Audit Trail (`US2`).
2. **Diagnostic Intelligence (Phase 5 — Must Ship):** Zero-Hallucination 6-Month Growth/Downturn & Causal Attribution (`US3`).
3. **Showcase & Hardening (Phase 6):** Restricted What-If Simulator (`US4`), Live Glass-Box SSE Trace (`US5`), E2E Wiring, and Competition Readiness Audit.
