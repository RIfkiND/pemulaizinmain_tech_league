# Product Requirements Document (PRD) & AI Execution Instructions
**Project Name:** PERLICA — AI Agent for Data Treatment, Bookkeeping, Causal Analysis, and Evaluation for MSMEs (UMKM)  
**Team:** `pemulaizintampil` (Telkom University Purwokerto — TECH LEAGUE 2026)  
**Target Deadline:** January 6, 2027  
**Team Size:** 4 Engineers (2 Backend/DB + 2 Frontend on Single Working Branch `development`)

---

## 0. AI EXECUTION RULES (MANDATORY FOR AI CODERS)
- **YOUR ROLE:** Act as a Senior Full-Stack / AI Systems Engineer & Principal Financial UI/UX Architect.
- **WORKFLOW:** This document is divided into **6 Phases**, from *Cleanup & Foundation* to *What-If Sandbox, SSE Trace, AI Provider Settings & Production Polish*, split across **4 Engineers** (`BE-LEAD`, `BE-DB`, `FE-1`, `FE-2`) working in parallel on the single `development` branch.
- **STOPPING RULE (CRITICAL):** Execute ONLY the Phase and Role requested by the user (e.g., `"Phase 2 - Role BE-DB"` or `"Phase 3 - Role FE-1"`). Upon completing that exact scope, you **MUST STOP** and wait for the next instruction. Never jump ahead to the next phase or edit files outside your Role's exclusive zone.
- **LANGUAGE STANDARD:** All source code, comments, SQL migrations, documentation, API error details, and commit messages MUST be written in **English** (while Indonesian MSME sample business data such as IDR amounts, store names, and demo descriptions remain authentic to Indonesian UMKM context).
- **PERLICA NON-NEGOTIABLE PRINCIPLES:**
  1. **Zero-Hallucination Math:** LLMs **MUST NOT** compute or invent financial numbers in plain text. Every aggregation, net profit, margin, growth/downturn rate, and what-if projection MUST be computed via tested Python functions (`Decimal` / `pandas`) or the restricted Python runner (5-second timeout).
  2. **Mandatory Human-in-the-Loop (HITL):** AI agents **MUST NOT** directly `INSERT` or `UPDATE` `ledger` or `cashflow_insights`. Every permanent financial mutation MUST enter `pending_actions` (`WAITING_APPROVAL`) and execute ONLY via atomic PostgreSQL functions upon explicit approval by `owner` or `ops_manager`.
- **VERIFICATION & SELF-AUDIT:**
  - **Backend / DB (`BE-LEAD`, `BE-DB`):** Run `ruff check .` and `pytest` inside `backend/`.
  - **Frontend (`FE-1`, `FE-2`):** Run `npm run lint` and `npm run build` (`tsc -b && vite build`) inside `frontend/`, and verify the **Pre-Flight Self-Audit Checklist (Section 5.8)**.

---

## 1. Project Overview & Vibe
- **Vision & Problem Background:**
  Growing MSMEs (UMKM) in Indonesia (distribution, wholesale trade, and field services with 10–50 employees) rely heavily on field staff for daily sales, collections, and expense logging. Field validation identified four core bottlenecks:
  1. **Manual Recapitulation & Messy Raw Data:** Field logs and CSV/Excel uploads have inconsistent currency strings (`"Rp 1.250rb"`, `"1,250,000"`, `"1.25 jt"`), mixed date formats, duplicate rows, and missing values (~45 min/day wasted).
  2. **Disconnected Bookkeeping & Zero Causal Reasoning:** Field transactions do not flow cleanly into a double-entry general ledger, and generic AI chatbots either reject dirty files or output numbers without explaining operational causes.
  3. **Delayed Visibility into Cashflow Growth & Downturns:** Owners often notice downturns only when cash runs low due to missing period-over-period income/expense comparisons.
  4. **Limits of Autonomous AI Policy:** AI lacks empathy and full field context; permanent journal postings and budget changes require explicit human approval.

- **5 Core MVP Features + AI Provider Control:**
  1. **Autonomous Self-Healing Data Treatment (`Data Engineer Agent`):** Normalizes messy CSV/Excel files via `pandas` in a bounded self-healing loop (max **3 retries**), flags duplicates, applies `episodic_memory`, and queues unclear rows as `ambiguous` without guessing values.
  2. **Double-Entry Bookkeeping, Causal Analysis & What-If Simulation (`Economist Agent`):** Drafts balanced journals (`debit == credit`), computes exact `Decimal` metrics and category-level causal drivers, and runs what-if simulations inside a restricted Python runner (5-second timeout).
  3. **Growth & Downturn Diagnostics (`Business Advisor Agent`):** Decomposes owner instructions into ordered sub-tasks and drafts efficiency/budget recommendations into `pending_actions`.
  4. **HITL Approval Gate & Episodic Memory:** Atomic approval/rejection flow (`WAITING_APPROVAL` -> `EXECUTED` / `REJECTED`) with persistent keyword-to-category learning.
  5. **Glass-Box Reasoning Trace (SSE), Immutable Audit Trail & AI Provider Settings:** Real-time SSE stream of agent steps and tool calls, append-only `audit_logs`, and an **AI Provider Settings** screen for configuring/monitoring Primary (Gemini) and Fallback (Groq) LLM behavior safely without exposing secrets.

- **Target Users (5 RBAC Roles — OAuth-Only Authentication):**
  - Authentication MUST be **OAuth-only** via Supabase Auth (Google OAuth PKCE). Email/password login, local signup, and password reset are explicitly removed / out of scope.
  1. **`owner` (Business Owner):** First authenticated OAuth user who creates the single workspace (`POST /api/v1/workspace`). Runs diagnostics & what-if simulations, approves/rejects `pending_actions`, manages workspace profile/members/invitations, configures AI Provider Settings (`/api/v1/ai-providers`), and views Ledger, Cashflow Insights, Episodic Memory, and Audit Logs.
  2. **`ops_manager` (Operations Manager):** Uploads transactions, clarifies ambiguous rows into `episodic_memory`, approves/rejects `pending_actions`, invites non-`owner` members (`ops_manager`, `finance_staff`, `field_staff`), and monitors trends.
  3. **`finance_staff` (Finance Staff):** Uploads CSV/Excel files and has read-only access to Ledger, Cashflow Insights, Approval Inbox, Episodic Memory, and Audit Logs (no approve/reject rights).
  4. **`field_staff` (Field Staff):** Uploads daily field transactions and monitors validation status of their own uploads only.
  5. **`user` (Authenticated User — Default Least-Privilege Role):** Auto-provisioned in `public.user_roles` when a workspace already exists and the OAuth user has no role yet. Can sign in, view workspace status, and accept/decline their own email invitation; MUST NOT upload transactions, view ledger/insights, approve/reject, manage AI providers, or invite members.

- **3-State First-Login & Workspace Onboarding Flow (Single-Business MVP):**
  1. **No workspace exists (`public.workspaces` empty):** The first authenticated OAuth user creates the single business workspace (`POST /api/v1/workspace`) and atomically becomes `'owner'`.
  2. **Workspace exists + unexpired `PENDING` invite matching verified email:** The user sees an Accept / Decline Invitation card and upgrades cleanly to the invited `role_code`.
  3. **Workspace exists + no invite:** The user is provisioned as `'user'` (no dead-end "no role assigned" error) and sees a pending-invitation screen with Refresh Status and Sign out.

- **Design Vibe:** **Modern Monochromatic & High-Precision Financial Ops UI** — Crisp `zinc`-based palette (Light mode default + full Dark mode), `bg-zinc-900` Primary CTA, `Inter` + `JetBrains Mono` (`tabular-nums` mandatory on all IDR figures, Debit/Credit columns, percentages, journal IDs, and timestamps), hairline borders (`border-zinc-200/80`), high information density.

---

## 2. Tech Stack & Core Tools (Aligned with Repo Foundation)
- **Frontend (`frontend/`):** **Vite 8 + React 19 + TypeScript** (already initialized in `frontend/package.json`), React Router v7 (`react-router-dom`), Tailwind CSS v4, Shadcn UI / Radix UI primitives, Lucide Icons (`lucide-react`), Recharts, React Hook Form + Zod, `@supabase/supabase-js` (Auth session only).
- **Backend & Multi-Agent Orchestrator (`backend/`):** Python 3.12+ (`uv`), FastAPI 0.115+, Uvicorn, Pydantic v2, `pydantic-settings`, LangGraph 1.x, `google-genai` (`gemini-3.5-flash-lite` / `gemini-2.5-flash`), `groq` (`openai/gpt-oss-120b` fallback), `asyncpg` (with RLS `user_tx` / `service_tx`), `pyjwt[crypto]`, `structlog`, `httpx`, `python-multipart`.
- **Quantitative & Sandbox Engine (`backend/`):** `pandas`, `numpy`, `scipy`, `openpyxl`, Python `decimal.Decimal`, and isolated `subprocess` runner (AST allowlist, empty env, 5-second hard timeout).
- **Database, Auth & Hosting:** Supabase PostgreSQL 15+ (Auth JWT, RLS, Atomic PL/pgSQL RPCs `approve_action` & `reject_action`), local Docker Postgres (`backend/docker-compose.local.yml`), Vercel Hobby (`frontend/`), Render Free Tier 512 MB RAM (`backend/`).

---

## 3. Global Architecture Standards
- **Separated Monorepo (`frontend/` <-> `backend/`):** Frontend authenticates via Supabase Auth and sends all domain requests to FastAPI (`Authorization: Bearer <access_token>`). Frontend **NEVER** queries or mutates financial tables directly in Supabase.
- **TypeScript (`frontend/`):** `any` is forbidden. All API and SSE contracts live in `frontend/src/types/contracts.ts`.
- **Backend Envelopes & Errors:**
  - Success responses use `ApiResponse[T]` (`{ "success": true, "data": ..., "meta": { "request_id": "..." } }`).
  - Errors use **RFC 7807 Problem Details (`application/problem+json`)**.
- **SSE Event Contract (`GET /api/v1/agent/runs/{run_id}/stream`):**
  ```json
  {
    "run_id": "uuid",
    "seq": 1,
    "timestamp": "2026-12-30T10:15:02Z",
    "agent": "data_engineer | economist | business_advisor | orchestrator",
    "event_type": "step_started | tool_called | tool_result | self_heal_retry | pending_action_created | fallback_triggered | run_completed | run_failed",
    "summary": "Safe human-readable summary without exposing API keys or raw prompts",
    "metadata": { "tool_name": "analyze_income_expense_trend", "retry": 1 }
  }
  ```
- **RBAC Permission Matrix (5 Roles):**

| Action / Endpoint | `owner` | `ops_manager` | `finance_staff` | `field_staff` | `user` |
| :--- | :-: | :-: | :-: | :-: | :-: |
| Sign in (OAuth), `GET /api/v1/auth/me`, accept/decline own invite | Yes | Yes | Yes | Yes | Yes |
| Create initial workspace (`POST /api/v1/workspace`, when none exists) | Yes *(first)* | — | — | — | Yes *(first)* |
| Upload transactions & view own uploads | Yes | Yes | Yes | Yes | **No (`403`)** |
| View all transactions, Ledger, Cashflow Insights | Yes | Yes | Yes | **No (`403`)** | **No (`403`)** |
| Run `/agent/plan` & `/agent/what-if` | Yes | Yes | Yes | **No (`403`)** | **No (`403`)** |
| View Approval Inbox, Episodic Memory, Audit Logs | Yes | Yes | Yes *(read-only)* | **No (`403`)** | **No (`403`)** |
| **Approve / Reject** `pending_actions` | **Yes** | **Yes** | **No (`403`)** | **No (`403`)** | **No (`403`)** |
| Manage workspace members & non-owner invitations (`/api/v1/workspace/*`) | **Yes** *(all)* | **Yes** *(non-owner invites)* | **No (`403`)** | **No (`403`)** | **No (`403`)** |
| **AI Provider Settings** (`/api/v1/ai-providers`) & update workspace / change roles | **Yes** | **No (`403`)** | **No (`403`)** | **No (`403`)** | **No (`403`)** |

---

## 4. Environment Variables

### A. Backend (`backend/.env`)
```env
APP_ENV=development
LOG_FORMAT=console
CORS_ORIGINS=http://localhost:5173,http://localhost:3000

DATABASE_URL=postgresql://postgres:postgres@localhost:54329/perlica
DB_STATEMENT_CACHE_SIZE=0

SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_ANON_KEY=[PUBLISHABLE_ANON_KEY]
SUPABASE_JWKS_URL=https://<project-ref>.supabase.co/auth/v1/.well-known/jwks.json
SUPABASE_JWT_SECRET=[LOCAL_DEV_SECRET_MIN_32_CHARS]
SUPABASE_JWT_AUDIENCE=authenticated
SUPABASE_JWT_ISSUER=

GEMINI_API_KEY=[PRIMARY_KEY]
GEMINI_MODEL=gemini-3.5-flash-lite
GROQ_API_KEY=[FALLBACK_KEY]
GROQ_MODEL=openai/gpt-oss-120b
LLM_TIMEOUT_SECONDS=20

MAX_UPLOAD_MB=5
MAX_UPLOAD_ROWS=2000
SELF_HEAL_MAX_RETRIES=3
SANDBOX_TIMEOUT_SECONDS=5
```

### B. Frontend (`frontend/.env`)
```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_SUPABASE_URL=https://<project-ref>.supabase.co
VITE_SUPABASE_ANON_KEY=[PUBLISHABLE_ANON_KEY]
VITE_DEMO_MODE=true
```

---

## 5. THE "ANTI-AI SLOP" UI/UX MANIFESTO (CRITICAL)

> [!IMPORTANT]
> **Single Source of Truth for Frontend Styling (`perlica_design.md`):**
> `perlica_design.md` ("Pixel Market" design system) is the **canonical single source of truth** for all frontend UI styling, layout, typography (`Plus Jakarta Sans` + `tabular-nums`, `IBM Plex Mono`, `Pixelify Sans`), spacing, color tokens, component states, and responsive layout rules, superseding earlier `zinc`/`Inter` palette notes below where they differ.
> - Legacy `frontend/src/App.css` MUST be deprecated and removed from `frontend/`.
> - Global styles MUST be configured in `frontend/src/index.css` (or `globals.css`) and Tailwind CSS theme tokens mapped directly to `perlica_design.md` rather than ad-hoc CSS files.
> - Every new UI view or component added in future tasks MUST reference `perlica_design.md` and MUST NOT reintroduce `App.css`.

> [!IMPORTANT]
> **Notice for `FE-1` & `FE-2` AI Coders:** This repo enforces `antislop` via `AGENTS.md`. Every Frontend prompt below begins with `"Use antislop during for this session."` so `antislop` activates cleanly in `during` mode. Follow every hard ban and financial UI standard below.

### 5.1. Color, Gradients & Atmospheric Restraint
- **DON'T (HARD BAN):** No `blue-600`, `indigo-600`, `purple-600`, `violet-600`, rainbow gradients, aurora blobs, `bg-gray-100`, or fake green-on-black hacker terminal boxes for Glass-Box Trace. Restrict `backdrop-blur` to sticky topbar and modal overlays only.
- **DO:** Monochromatic `zinc` hierarchy (`bg-white` cards/tables, `bg-zinc-50/80` canvas, `bg-zinc-100` active/hover, `bg-zinc-900` Primary CTA). Use semantic colors strictly for functional financial/governance states:
  - Verified / Executed / Balanced / Growth: `bg-emerald-50 text-emerald-700 border-emerald-200/60`
  - Waiting Approval / Ambiguous / Self-Heal Retry: `bg-amber-50 text-amber-700 border-amber-200/60`
  - Rejected / Downturn / Validation Error: `bg-red-50 text-red-700 border-red-200/60`

### 5.2. Layout, Spacing & Borders
- **DON'T:** No `shadow-lg`/`shadow-2xl`, no `rounded-3xl`, no nested bordered cards inside cards, no colored left-stripe cards (`border-l-4 border-indigo-500`), no generic AI 3-column feature grids.
- **DO:** `bg-white border border-zinc-200/80 shadow-xs rounded-xl`, concentric inner radius `rounded-lg`, hairline dividers `divide-y divide-zinc-200/60`, compact operational density (`p-4`/`p-5`/`p-6`, `gap-4`/`gap-6`).

### 5.3. Typography & Realistic Copywriting
- **DON'T:** Never use em dashes (`—`) in UI copy (Hard Gate R-02), never use emojis, never use `"Lorem Ipsum"` / `"John Doe"` / `"AI-Powered Revolutionary"` buzzwords or fabricated statistics.
- **DO:** All IDR amounts, Debit/Credit totals, percentages, journal codes, and timestamps MUST use `tabular-nums` (and `font-mono` for codes/IDs/financial table columns). Use realistic Indonesian MSME distribution examples (`UD Berkah Jaya Distribusi`, `1101 - Operational Cash`, `5204 - Fleet Fuel & Logistics`, `Banyumas North Route Collection`).

### 5.4. Iconography & Recharts
- Use literal, functional `lucide-react` icons (`size-4` in controls, `size-5` in navigation); ban `Sparkles`/`Wand`/`Robot` cliché icons.
- Recharts charts use disciplined monochromatic series (`#18181b`, `#71717a`, with `#dc2626` strictly for downturn/anomaly highlights), horizontal dashed gridlines (`#e4e4e7`), explicit container heights (no CLS), and high-contrast Light/Dark tooltips.

### 5.5. Micro-Interactions, UI States & Accessibility
- Ban `transition-all` and `hover:scale-105`. Use `transition-[color,background-color,border-color,transform,opacity] duration-150 ease-out`, `active:scale-[0.98]`, `cursor-pointer` on enabled controls, `focus-visible:ring-2 focus-visible:ring-zinc-900`, and **4 Mandatory UI States** (*Ideal, Skeleton Loading, Empty State, Error State with RFC 7807 `detail` & `request_id`*).

### 5.6. Component-Specific Standards
- **Ledger & Transaction Tables:** Text left-aligned; **Amount, Debit, Credit, Net Profit, and Growth % right-aligned (`text-right font-mono tabular-nums font-medium`)**.
- **Approval Inbox Cards:** Show action type, requesting agent, reasoning summary, before/after preview (balanced Debit/Credit lines or category clarification + *"Save keyword to Episodic Memory"* toggle), and Approve/Reject controls (read-only for `finance_staff`).
- **Glass-Box SSE Panel:** Clean chronological timeline on `bg-zinc-50/80` showing step sequence, agent badge, tool name (`font-mono text-xs`), retry/fallback indicators, and status.
- **AI Provider Settings Form:** Clean configuration form displaying Primary (Gemini) & Fallback (Groq) model selection, timeout/retry limits, active health/connection test status, and masked key indicators (never exposing raw secret values).

### 5.7. Code Cleanliness & Semantic HTML
- Use `<header>`, `<nav>`, `<main>`, `<section>`, `<aside>`, native `<button>`/`<a href>` (no clickable `<div>`), explicit `<label htmlFor>`, zero dead/placebo controls, zero AI-slop comments.

### 5.8. Pre-Flight Self-Audit Checklist (Mandatory Before Push)
- [ ] Zero `indigo-*`, `purple-*`, `violet-*`, `blue-600`, rainbow gradients, or aurora glows?
- [ ] Zero emojis, zero `Sparkles`/`Robot` icons, and zero em dashes (`—`) in UI copy?
- [ ] All currency figures, Debit/Credit columns, percentages, codes, and timestamps use `tabular-nums`?
- [ ] Zero dead/placebo controls; all data views implement Ideal, Loading, Empty, and Error states?
- [ ] Both Light and Dark modes work cleanly with WCAG AA contrast and full keyboard navigation (`Tab`/`Enter`/`Escape`)?
- [ ] Zero `transition-all`; `npm run lint` + `npm run build` / `ruff check .` + `pytest` pass cleanly?

---

## 6. GIT WORKFLOW & BRANCHING SOP (SINGLE WORKING BRANCH `development`)

> [!CAUTION]
> **REPOSITORY RULES:**
> 1. **NEVER** commit or push directly to `main`.
> 2. **SINGLE WORKING BRANCH (`development`):** Do NOT create per-feature branches (`feat/...`). All 4 engineers (`BE-LEAD`, `BE-DB`, `FE-1`, `FE-2`) work directly on `development` and rely on **Strict Role Boundaries (Section 7.2)** to avoid merge conflicts.
> 3. **MERGE TO `main` BY LEAD ONLY:** Only **Rifki (`BE-LEAD` / Repo Owner)** merges `development` into `main` for release/deployment.

### 6.1. Branch Structure (2 Branches Only)
- `main` — Stable production/demo branch deployed to Vercel & Render.
- `development` — The single shared active working branch for all 4 engineers.

### 6.2. Daily Git Commands
```bash
# 1. Always switch to development and pull latest before starting work
git checkout development
git pull origin development

# 2. Stage ONLY files inside your Role's exclusive zone and commit in English
git status
git add <your-role-paths>
git commit -m "feat(fe-2): implement approval inbox and double-entry ledger preview"

# 3. Always rebase-pull before pushing
git pull --rebase origin development
git push origin development
```

---

## 7. TEAM STRUCTURE, STRICT ROLE BOUNDARIES & PARALLEL WORKFLOW (2 BE/DB + 2 FE)

### 7.1. Team Composition (`pemulaizintampil`)

| Code | Team Member | Role | Dedicated Focus & Responsibilities |
| :--- | :--- | :--- | :--- |
| **`BE-LEAD`** | **Rifki Nauval Dzaki** | **Lead Backend & AI Engineer** | FastAPI app core, LangGraph Multi-Agent Orchestrator (`Data Engineer`, `Economist`, `Business Advisor`), LLM Client (Gemini + Groq fallback), **AI Provider Settings API**, Upload/Self-Healing API, Diagnostic Plan API, Dynamic Python Sandbox (`what-if`), Live Glass-Box SSE Trace, and release merge `development` -> `main`. |
| **`BE-DB`** | **Royhan Muhammad Sabila** | **Backend & Database Engineer** | All PostgreSQL migrations (`0001..0006`), local Postgres shim & docker-compose, RLS & RBAC helpers, Atomic PL/pgSQL RPCs (`approve_action`, `reject_action`), Auth/RBAC backend module, Governance/Approval/Ledger/Audit/Episodic-Memory backend endpoints, synthetic 6-month MSME seed data & messy CSVs, and backend test suite (`pytest`). |
| **`FE-1`** | **Muhammad Fabian Syauqi Mazaya** | **Frontend Engineer — Shell, Upload & AI Ops** | **Landing Page** (`/`), **App Shell & Router** (Sidebar, Topbar, Theme Toggle, Login, RoleGuard), shared UI primitives & API contracts (`contracts.ts`, `ui/`, `shared/`, `lib/`), **Upload & Self-Healing Preview** (`/transactions`), and **AI Ops Command Center + Live Glass-Box Trace (SSE)** (`/ai-ops`). |
| **`FE-2`** | **Ade Farhan Gunawan** | **Frontend Engineer — Governance, Analytics, What-If & Settings** | **Approval Inbox (HITL)** (`/approvals`), **Cashflow Insights (Growth/Downturn)** (`/overview`), **General Ledger** (`/ledger`), **What-If Simulator (Recharts)** (`/what-if`), **Audit Trail & Episodic Memory** (`/audit`), **AI Provider Settings Form** (`/settings`), and realistic MSME mock datasets (`frontend/src/mocks/`). |

### 7.2. Strict Role Boundaries (Zero-Conflict Folder Ownership)

| Role | Exclusive Zone (MAY Create/Edit) | Forbidden Zone (MUST NOT Touch) |
| :--- | :--- | :--- |
| **`BE-LEAD`** (Rifki) | `backend/app/main.py`<br>`backend/app/schemas.py`<br>`backend/app/config/**`<br>`backend/app/llm/**`<br>`backend/app/agents/**`<br>`backend/app/tools/**`<br>`backend/app/features/health/**`<br>`backend/app/features/transactions/**`<br>`backend/app/features/analytics/**`<br>`backend/app/features/trace/**`<br>`backend/app/features/settings/**`<br>`backend/pyproject.toml`, `Dockerfile`, `.env.example` | `frontend/**`<br>`backend/supabase/**`<br>`backend/app/features/auth/**`<br>`backend/app/features/governance/**`<br>`backend/app/features/ledger/**`<br>`backend/scripts/**` |
| **`BE-DB`** (Royhan) | `backend/supabase/**`<br>`backend/docker-compose.local.yml`<br>`docs/erd_notes.md`<br>`backend/app/deps/**`<br>`backend/app/features/auth/**`<br>`backend/app/features/governance/**`<br>`backend/app/features/ledger/**`<br>`backend/scripts/**`<br>`backend/tests/**` | `frontend/**`<br>`backend/app/llm/**`<br>`backend/app/agents/**`<br>`backend/app/tools/**`<br>`backend/app/features/transactions/**`<br>`backend/app/features/analytics/**`<br>`backend/app/features/trace/**`<br>`backend/app/features/settings/**` |
| **`FE-1`** (Fabian) | `frontend/package.json`, `vite.config.ts`, `src/index.css`, `src/App.tsx`<br>`frontend/src/types/contracts.ts`<br>`frontend/src/lib/**`<br>`frontend/src/hooks/useTheme.ts`, `useAuth.ts`, `useAgentTraceStream.ts`<br>`frontend/src/components/ui/**`, `src/components/shared/**`<br>`frontend/src/components/features/layout/**`, `auth/**`, `transactions/**`, `ai-ops/**`<br>`frontend/src/pages/LandingPage.tsx`, `LoginPage.tsx`, `TransactionsPage.tsx`, `AiOpsPage.tsx` | `backend/**`<br>`frontend/src/mocks/**`<br>`frontend/src/components/features/approvals/**`, `analytics/**`, `ledger/**`, `what-if/**`, `audit/**`, `settings/**`<br>`frontend/src/pages/OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, `SettingsPage.tsx` |
| **`FE-2`** (Ade) | `frontend/src/mocks/**`<br>`frontend/src/components/features/approvals/**`<br>`frontend/src/components/features/analytics/**`<br>`frontend/src/components/features/ledger/**`<br>`frontend/src/components/features/what-if/**`<br>`frontend/src/components/features/audit/**`<br>`frontend/src/components/features/settings/**`<br>`frontend/src/pages/OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, `SettingsPage.tsx` | `backend/**`<br>`frontend/src/App.tsx`<br>`frontend/src/components/ui/**`, `src/components/shared/**`<br>`frontend/src/components/features/layout/**`, `auth/**`, `transactions/**`, `ai-ops/**`<br>`frontend/src/pages/LandingPage.tsx`, `LoginPage.tsx`, `TransactionsPage.tsx`, `AiOpsPage.tsx` |

### 7.3. Parallel Non-Blocking Workflow on `development`

```mermaid
flowchart LR
    K["Phase Kickoff on development\n(contracts.ts by FE-1 + mocks by FE-2 + SQL by BE-DB)"] --> BL["BE-LEAD (Rifki)\nLangGraph, Sandbox, SSE, AI Settings"]
    K --> BD["BE-DB (Royhan)\nSQL/RLS/RPC, Auth, Governance, Seed & Tests"]
    K --> F1["FE-1 (Fabian)\nLanding, Shell, Upload/Heal, AI Ops SSE"]
    K --> F2["FE-2 (Ade)\nApprovals, Cashflow, Ledger, What-If, Audit, AI Settings"]
    BL --> D["git pull --rebase & push to development"]
    BD --> D
    F1 --> D
    F2 --> D
    D --> R["End-to-End Integration & Smoke Test\n-> Rifki merges development to main"]
```

---

## 8. Database Schema Blueprint (Supabase PostgreSQL 15+)
1. **`public.users`, `public.roles`, `public.user_roles`, `public.workspaces`, `public.workspace_invitations`:** Linked to `auth.users(id) ON DELETE CASCADE` via `on_auth_user_created` trigger (no auto-role in trigger; backend provisions `'user'` when a workspace already exists). Five seeded roles: `owner`, `ops_manager`, `finance_staff`, `field_staff`, `user`. Single-business MVP enforced via `public.workspaces.singleton_key BOOLEAN UNIQUE CHECK (singleton_key = TRUE)`; email-based invitations stored in `public.workspace_invitations` with atomic `create_initial_workspace` and `accept_workspace_invitation` RPCs (`service_role` only). No `social_account` table and no `workspace_id` column added to existing financial tables.
2. **`public.transactions`:** Stores raw rows verbatim in `raw_data jsonb`, with `upload_batch_id`, `row_number`, `raw_amount`, `duplicate_of`, `validation_status` (`raw | cleaned | ambiguous | duplicate | verified | rejected`), and `CHECK` constraint enforcing non-null `transaction_date`, `transaction_type`, and `amount > 0` once `cleaned` or `verified`.
3. **`public.ledger`:** True double-entry bookkeeping with `journal_id`, `line_no`, non-unique `transaction_id`, `account_code`, `account_name`, `entry_type` (`debit | credit`), `amount numeric(15,2) > 0`, `approved_by`, and `UNIQUE (journal_id, line_no)`.
4. **`public.cashflow_insights`:** Periodic summaries (`period_label UNIQUE`, `total_income`, `total_expense`, `net_profit`, `growth_rate_pct`, `trend_status`, `top_drivers jsonb`, `causal_summary`).
5. **`public.pending_actions`:** HITL approval queue (`action_type`: `approve_ledger | clarify_transaction | adjust_budget | policy_recommendation`, `payload jsonb`, `reasoning`, `status`: `WAITING_APPROVAL | EXECUTED | REJECTED`, `reviewed_by`, `review_notes`).
6. **`public.episodic_memory`:** Case-insensitive unique keyword mapping (`CREATE UNIQUE INDEX ON public.episodic_memory (lower(trim(keyword)))`).
7. **`public.audit_logs`:** Append-only immutable trail (`actor_type`: `human | ai_agent`, `actor_id`, `agent_name`, `event_name`, `details jsonb`).
8. **`public.ai_provider_settings` & `public.agent_runs`:** Persists non-secret runtime AI provider configuration (primary/fallback provider, model IDs, timeout, fallback enabled flag — API keys stay in server env vars) and stores `agent_runs` metadata + `trace_events` for SSE replay.
9. **Atomic PL/pgSQL Functions:** `public.approve_action(p_action_id, p_reviewer_id, p_resolution)` and `public.reject_action(p_action_id, p_reviewer_id, p_reason)` restricted to `service_role` only, using `FOR UPDATE` locking, role check (`owner`/`ops_manager`), exact `SUM(debit) = SUM(credit)` balance check, and atomic `audit_logs` write.

---

## 9. Execution Phases & Copy-Paste Ready AI Prompts (Phase 1 – Phase 6)

---

### Phase 1: Repo Cleanup, Core PostgreSQL Schema, Design System & Contracts
> **Status Note:** `BE-LEAD` (Rifki) and `BE-DB` (Royhan) have already completed Phase 1 on `development`. `FE-1` (Fabian) and `FE-2` (Ade) can execute their Phase 1 prompts immediately.

#### 1A. Deliverables per Role (branch `development`)
- **`BE-LEAD` (Rifki — Completed):** Cleaned legacy BERSAMA code, updated `pyproject.toml`, `Dockerfile`, `.env.example`, `app/main.py`, `app/schemas.py`, and `GET /api/v1/health`.
- **`BE-DB` (Royhan — Completed):** Created `0001_init_perlica_schema.sql` (PostgreSQL 15+ & RBAC), updated `docker-compose.local.yml`, `00_supabase_shim.sql`, and `docs/erd_notes.md` in English.
- **`FE-1` (Fabian):** Install Tailwind CSS v4, `lucide-react`, `recharts`, `react-router-dom`, `@supabase/supabase-js`, `zod`, `react-hook-form`, `@hookform/resolvers`; build `contracts.ts`, `apiClient.ts`, `formatters.ts`, UI primitives (`ui/`, `shared/`), **Landing Page (`/`)**, **App Shell (`AppSidebar`, `AppTopbar`, Theme Toggle)**, and full route skeleton in `App.tsx`.
- **`FE-2` (Ade):** Build comprehensive realistic Indonesian MSME mock dataset in `frontend/src/mocks/perlicaMocks.ts` (4 RBAC users, 6-month cashflow with Dec downturn, messy/ambiguous transactions, balanced ledger journals, pending approvals, episodic memory, audit logs, what-if baselines, SSE trace events, and AI provider settings) + initial functional scaffold pages for `/overview`, `/approvals`, `/ledger`, `/what-if`, `/audit`, and `/settings`.

#### 1B. Copy-Paste AI Prompts — Phase 1

##### Prompt Phase 1 — Role `FE-1` (Fabian: Landing Page, App Shell, Router & Contracts)
```text
Use antislop during for this session.

You are executing **Phase 1 - Role FE-1 (Frontend Engineer: Core Shell, Upload & AI Ops)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and identifiers MUST be in English.
3. EXCLUSIVE ZONE (MAY create/edit ONLY): `frontend/package.json`, `frontend/vite.config.ts`, `frontend/src/index.css`, `frontend/src/App.tsx`, `frontend/src/App.css`, `frontend/src/types/contracts.ts`, `frontend/src/lib/**`, `frontend/src/hooks/useTheme.ts`, `frontend/src/components/ui/**`, `frontend/src/components/shared/**`, `frontend/src/components/features/layout/**`, `frontend/src/pages/LandingPage.tsx`, `frontend/src/pages/TransactionsPage.tsx`, `frontend/src/pages/AiOpsPage.tsx`.
4. FORBIDDEN ZONE (DO NOT TOUCH): `backend/**`, `frontend/src/mocks/**`, `frontend/src/pages/OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, `SettingsPage.tsx`.
5. Complete ONLY Phase 1 Role FE-1, then STOP.

DESIGN READ:
Operational financial governance web app for growing Indonesian MSMEs, monochromatic high-precision `zinc` visual language (Light default + working Dark mode), dial ENERGY 1 / RHYTHM 2 / MOTION 1. Ban `indigo/purple/violet/blue-600`, rainbow gradients, emojis, `Sparkles`/`Robot` icons, `transition-all`, and em dashes in UI copy. Use `tabular-nums` on all numeric/financial/time values.

SPECIFIC TASKS:
1. Configure Tailwind CSS v4 and install `lucide-react`, `recharts`, `react-router-dom`, `@supabase/supabase-js`, `zod`, `react-hook-form`, `@hookform/resolvers`, `clsx`, `tailwind-merge` in `frontend/`. Configure `Inter` + `JetBrains Mono` and `zinc` Light/Dark CSS tokens in `frontend/src/index.css`. Clear Vite's default `App.css`.
2. Create strict TypeScript contracts (zero `any`) in `frontend/src/types/contracts.ts` covering: `UserRole`, `UserProfile`, `TransactionRow`, `UploadBatchSummary`, `LedgerLine`, `JournalEntryGroup`, `CashflowInsight`, `CategoryDriver`, `PendingAction`, `EpisodicRule`, `AuditLogEntry`, `AgentTraceEvent`, `AgentPlanRequest`, `WhatIfRequest`, `WhatIfSimulationResult`, `AiProviderSettings`, `ApiResponse<T>`, `ProblemDetail`.
3. Create `frontend/src/lib/formatters.ts` (IDR currency, signed percentage, WIB date/time) and `frontend/src/lib/apiClient.ts` (Bearer token fetch wrapper + RFC 7807 ProblemDetail parser).
4. Create clean reusable UI primitives in `frontend/src/components/ui/` (`Button`, `Card`, `Input`, `Select`, `Badge`, `Dialog`, `Tabs`, `Table`, `Skeleton`) and `frontend/src/components/shared/` (`PageHeader`, `StatusBadge`, `MoneyCell`, `EmptyState`, `ErrorBanner`).
5. Build `frontend/src/hooks/useTheme.ts` (working Light/Dark toggle persisted to `localStorage`) and the responsive Workspace App Shell in `frontend/src/components/features/layout/` (`AppSidebar.tsx`, `AppTopbar.tsx`, mobile drawer) with RBAC-aware links to `/overview`, `/transactions`, `/ai-ops`, `/what-if`, `/approvals`, `/ledger`, `/audit`, and `/settings`.
6. Build `frontend/src/pages/LandingPage.tsx` (`/`) with an asymmetric split-screen layout presenting PERLICA's 5 core capabilities (Self-Healing Data Treatment, Zero-Hallucination Math, Causal Diagnostics, HITL Approval Gate, Glass-Box Trace) without fake stats, emojis, or generic SaaS buzzwords, plus clear CTAs to `/login` and `/overview`.
7. Wire routes in `frontend/src/App.tsx` (lazy or direct imports with clean fallback placeholders for FE-2's pages until FE-2 merges Phase 1) so zero navigation links are dead.

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/` with 0 errors. Verify Light & Dark modes, keyboard focus rings, and mobile responsiveness. Report changed files and STOP.
```

##### Prompt Phase 1 — Role `FE-2` (Ade: Mock Datasets & Governance/Analytics Route Scaffolds)
```text
Use antislop during for this session.

You are executing **Phase 1 - Role FE-2 (Frontend Engineer: Governance, Analytics, What-If & Settings)** for **PERLICA** (run after `frontend/src/types/contracts.ts` and `ui/`/`shared/` from FE-1 are pulled from `development`).

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English (Indonesian business names/IDR figures are fine as realistic domain data).
3. EXCLUSIVE ZONE (MAY create/edit ONLY): `frontend/src/mocks/**`, `frontend/src/components/features/approvals/**`, `frontend/src/components/features/analytics/**`, `frontend/src/components/features/ledger/**`, `frontend/src/components/features/what-if/**`, `frontend/src/components/features/audit/**`, `frontend/src/components/features/settings/**`, `frontend/src/pages/OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, `SettingsPage.tsx`.
4. FORBIDDEN ZONE (DO NOT TOUCH): `backend/**`, `frontend/src/App.tsx`, `frontend/src/components/ui/**`, `frontend/src/components/shared/**`, `frontend/src/pages/LandingPage.tsx`, `LoginPage.tsx`, `TransactionsPage.tsx`, `AiOpsPage.tsx`.
5. Complete ONLY Phase 1 Role FE-2, then STOP.

SPECIFIC TASKS:
1. Create comprehensive, mathematically consistent mock datasets in `frontend/src/mocks/perlicaMocks.ts` conforming strictly to `frontend/src/types/contracts.ts`:
   - 4 RBAC demo users (`owner`, `ops_manager`, `finance_staff`, `field_staff`) for `UD Berkah Jaya Distribusi`.
   - 6 months of `CashflowInsight` (Jul–Dec 2026) where Jul–Nov show steady growth and Dec 2026 shows a clear downturn caused by fleet fuel cost spikes and warehouse overtime (with exact matching sums).
   - Sample messy, cleaned, duplicate, and ambiguous `TransactionRow` items.
   - Balanced double-entry `JournalEntryGroup` entries (`total_debit === total_credit`).
   - Realistic `PendingAction` queue (`approve_ledger`, `clarify_transaction`, `policy_recommendation`), `EpisodicRule` list, `AuditLogEntry` history, `WhatIfSimulationResult`, `AgentTraceEvent` sequence, and `AiProviderSettings` (Gemini primary + Groq fallback).
2. Create clean, structured initial page views (using FE-1's `PageHeader`, `Card`, `StatusBadge`, `MoneyCell`, and 4 Mandatory UI States) for:
   - `OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, and `SettingsPage.tsx` (each displaying real summary data from `perlicaMocks.ts` with zero placebo buttons).

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/` with 0 errors. Verify `tabular-nums`, Light/Dark contrast, zero emojis/em dashes. Report changed files and STOP.
```

---

### Phase 2: RLS Policies, Auth JWT/RBAC, AI Provider Settings Backend & Login/Settings UI
**Goal:** Enforce PostgreSQL Row Level Security (RLS), expose `/api/v1/auth/me` and `/api/v1/settings/ai-provider`, build `/login` + `RoleGuard` (`FE-1`), and build the complete **AI Provider Settings Form (`/settings`)** (`FE-2`).

#### 2A. Deliverables per Role (branch `development`)
- **`BE-DB` (Royhan):**
  - Migration `0002_rls_and_rbac_helpers.sql`: RLS enabled on all tables + `current_user_roles()` / `has_any_role()` + `public.ai_provider_settings` table (non-secret runtime config, RLS writable only by backend `service_role`).
  - Backend Auth/RBAC module (`backend/app/features/auth/`, `backend/app/deps/`): `get_current_user`, `require_roles(*roles)`, `GET /api/v1/auth/me`.
  - Seed script `backend/scripts/seed_users.py` (4 demo users + JWT tokens) and `backend/tests/unit/test_auth_jwt_rbac.py`.
- **`BE-LEAD` (Rifki):**
  - LLM Client wrapper (`backend/app/llm/client.py`): Gemini primary (`google-genai`) + Groq automatic fallback (`groq`) + offline test stub.
  - AI Provider Settings API (`backend/app/features/settings/`): `GET /api/v1/settings/ai-provider` & `PATCH /api/v1/settings/ai-provider` (`owner`/`ops_manager` only) + `POST /api/v1/settings/ai-provider/test` (connectivity check returning latency & active model, never leaking API keys). Register Auth & Settings routers in `app/main.py`.
- **`FE-1` (Fabian):**
  - `frontend/src/pages/LoginPage.tsx` (OAuth-only Google sign-in + 3-state workspace onboarding: Create Workspace as Owner, Accept/Decline Invitation, or Pending Access), `frontend/src/hooks/useAuth.ts`, and `frontend/src/components/features/auth/RoleGuard.tsx` wired into `App.tsx`.
- **`FE-2` (Ade):**
  - Complete **AI Provider Settings & Team Management Page (`/settings`)** (`frontend/src/pages/SettingsPage.tsx` & `frontend/src/components/features/settings/`): encrypted multi-AI provider routing (`owner` only) + Team & Invitations panel (`owner` & `ops_manager`).

#### 2B. Copy-Paste AI Prompts — Phase 2

##### Prompt Phase 2 — Role `BE-DB` (Royhan: RLS, Auth/RBAC API, User Seed & RBAC Tests)
```text
You are executing **Phase 2 - Role BE-DB (Backend & Database Engineer)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, SQL, comments, and tests MUST be in English.
3. EXCLUSIVE ZONE: `backend/supabase/**`, `docs/erd_notes.md`, `backend/app/deps/**`, `backend/app/features/auth/**`, `backend/scripts/**`, `backend/tests/**`.
4. FORBIDDEN ZONE: `frontend/**`, `backend/app/main.py`, `backend/app/llm/**`, `backend/app/agents/**`, `backend/app/tools/**`, `backend/app/features/settings/**`.
5. Complete ONLY Phase 2 Role BE-DB, then STOP.

SPECIFIC TASKS:
1. Create migration `backend/supabase/migrations/0002_rls_and_rbac_helpers.sql`:
   - Add table `public.ai_provider_settings` (single-row config `id smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1)`, `primary_provider varchar(30) DEFAULT 'gemini'`, `primary_model varchar(100) DEFAULT 'gemini-3.5-flash-lite'`, `fallback_provider varchar(30) DEFAULT 'groq'`, `fallback_model varchar(100) DEFAULT 'openai/gpt-oss-120b'`, `fallback_enabled boolean DEFAULT true`, `timeout_seconds integer DEFAULT 20 CHECK (timeout_seconds BETWEEN 5 AND 60)`, `self_heal_max_retries smallint DEFAULT 3 CHECK (self_heal_max_retries BETWEEN 1 AND 3)`, `updated_by uuid REFERENCES public.users(id)`, `updated_at timestamptz DEFAULT now()`) with initial default row seeded.
   - Add `SECURITY DEFINER` helpers with `SET search_path = public`: `public.current_user_roles() RETURNS text[]` and `public.has_any_role(allowed text[]) RETURNS boolean`.
   - Enable and force RLS across `users`, `roles`, `user_roles`, `transactions`, `ledger`, `cashflow_insights`, `pending_actions`, `episodic_memory`, `audit_logs`, and `ai_provider_settings`:
     * `transactions`: all 4 roles may `INSERT` own rows (`uploaded_by = auth.uid()`); `owner`/`ops_manager`/`finance_staff` may `SELECT` all rows; `field_staff` may `SELECT` ONLY own rows.
     * `ledger`, `cashflow_insights`, `pending_actions`, `episodic_memory`, `audit_logs`: `SELECT` restricted to `owner`/`ops_manager`/`finance_staff`; all writes blocked for `authenticated` (backend `service_role` / atomic RPC only).
     * `ai_provider_settings`: `SELECT` restricted to `owner`/`ops_manager`; writes via backend `service_role` only.
2. Build PERLICA Auth & RBAC in `backend/app/features/auth/` and `backend/app/deps/`:
   - Keep `jwt.py` Supabase JWT verification (JWKS + HS256). Remove unused legacy OAuth redirect code from BERSAMA if still present.
   - Add `schemas.py` (`RoleCode`, `AuthenticatedUser`, `PermissionsSummary`), `repository.py`, `service.py`, `get_current_user` and `require_roles(*allowed: RoleCode)` dependencies (returning RFC 7807 `401`/`403`), and `router.py` exposing `GET /api/v1/auth/me`.
3. Clean legacy BERSAMA scripts/tests and create:
   - `backend/scripts/seed_users.py`: idempotent seed of 4 demo users (`owner`, `ops_manager`, `finance_staff`, `field_staff`) for local Postgres printing HS256 JWT tokens.
   - `backend/tests/conftest.py` and `backend/tests/unit/test_auth_jwt_rbac.py`: test valid JWT, expired/invalid `401`, and RBAC `403` enforcement.
4. Update `docs/erd_notes.md` with the RLS matrix.

VERIFICATION BEFORE STOPPING:
- Run `ruff check app/features/auth app/deps scripts tests` and `pytest tests/unit` in `backend/`. Report results and STOP.
```

##### Prompt Phase 2 — Role `BE-LEAD` (Rifki: LLM Engine & AI Provider Settings API)
```text
You are executing **Phase 2 - Role BE-LEAD (Lead Backend & AI Engineer)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code and comments MUST be in English.
3. EXCLUSIVE ZONE: `backend/app/main.py`, `backend/app/config/**`, `backend/app/llm/**`, `backend/app/features/settings/**`.
4. FORBIDDEN ZONE: `frontend/**`, `backend/supabase/**`, `backend/app/features/auth/**`, `backend/scripts/**`, `backend/tests/**`.
5. Complete ONLY Phase 2 Role BE-LEAD, then STOP.

SPECIFIC TASKS:
1. Build the LLM Engine in `backend/app/llm/client.py`:
   - Primary provider: Google Gemini (`google-genai`) using configured `primary_model`.
   - Automatic Fallback provider: Groq (`groq`) using configured `fallback_model` whenever Gemini times out, rate-limits, or raises an upstream error (emitting `used_fallback=True` metadata).
   - Support an offline deterministic stub mode when API keys are unset during local unit tests.
   - Add `test_connection()` method to verify primary and fallback readiness and return latency in ms without ever returning raw API keys.
2. Build **AI Provider Settings API** in `backend/app/features/settings/`:
   - `GET /api/v1/settings/ai-provider` (`require_roles("owner", "ops_manager")`): returns active `primary_provider`, `primary_model`, `fallback_provider`, `fallback_model`, `fallback_enabled`, `timeout_seconds`, `self_heal_max_retries`, plus boolean key-configured flags (`gemini_key_configured`, `groq_key_configured`) — NEVER return raw API keys.
   - `PATCH /api/v1/settings/ai-provider` (`require_roles("owner", "ops_manager")`): validates and persists updates to `public.ai_provider_settings` and writes an `AI_SETTINGS_UPDATED` entry to `public.audit_logs`.
   - `POST /api/v1/settings/ai-provider/test` (`require_roles("owner", "ops_manager")`): tests primary/fallback provider reachability and returns structured latency/status.
3. Register the `auth` router (from `BE-DB`) and `settings` router in `backend/app/main.py`.

VERIFICATION BEFORE STOPPING:
- Run `ruff check app` and verify OpenAPI schema loads cleanly with `/api/v1/auth/me` and `/api/v1/settings/ai-provider`. Report results and STOP.
```

##### Prompt Phase 2 — Role `FE-1` (Fabian: Login Page, Auth Hook & RoleGuard)
```text
Use antislop during for this session.

You are executing **Phase 2 - Role FE-1 (Frontend Engineer: Core Shell, Upload & AI Ops)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English.
3. EXCLUSIVE ZONE: `frontend/src/App.tsx`, `frontend/src/lib/**`, `frontend/src/hooks/useAuth.ts`, `frontend/src/components/features/auth/**`, `frontend/src/components/features/layout/**`, `frontend/src/pages/LoginPage.tsx`.
4. FORBIDDEN ZONE: `backend/**`, `frontend/src/mocks/**`, `frontend/src/pages/OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, `SettingsPage.tsx`.
5. Complete ONLY Phase 2 Role FE-1, then STOP.

SPECIFIC TASKS:
1. Create `frontend/src/lib/supabaseClient.ts` to initialize `@supabase/supabase-js` safely (gracefully disabled when `VITE_DEMO_MODE=true` or env vars are empty).
2. Create `frontend/src/hooks/useAuth.ts` (`AuthProvider` + `useAuth`):
   - Supports real Supabase Auth + `GET /api/v1/auth/me` AND instant 4-role Demo Mode (`owner`, `ops_manager`, `finance_staff`, `field_staff`) for competition judging.
   - Exposes `user`, `isLoading`, `signIn`, `signOut`, `switchDemoRole`, and helper `hasRole(roles)`.
3. Build `frontend/src/pages/LoginPage.tsx` (`/login`):
   - Asymmetric split-screen (left: concise workflow overview of PERLICA governance; right: validated Email/Password form using `react-hook-form` + `zod` with explicit `<label>`s, inline errors, submit spinner, plus a clean **Quick Demo Role Access** section for the 4 roles).
4. Build `frontend/src/components/features/auth/RoleGuard.tsx` and wire route protection in `frontend/src/App.tsx`:
   - Redirect `field_staff` to `/transactions` after login; restrict `/approvals`, `/ledger`, `/overview`, `/ai-ops`, `/what-if`, `/audit`, and `/settings` strictly per the Section 3 RBAC matrix.

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/`. Verify keyboard navigation, Light/Dark contrast, zero emojis/em dashes. Report results and STOP.
```

##### Prompt Phase 2 — Role `FE-2` (Ade: AI Provider Settings Form UI)
```text
Use antislop during for this session.

You are executing **Phase 2 - Role FE-2 (Frontend Engineer: Governance, Analytics, What-If & Settings)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English.
3. EXCLUSIVE ZONE: `frontend/src/components/features/settings/**`, `frontend/src/pages/SettingsPage.tsx`, `frontend/src/mocks/**`.
4. FORBIDDEN ZONE: `backend/**`, `frontend/src/App.tsx`, `frontend/src/components/ui/**`, `frontend/src/components/shared/**`, `frontend/src/pages/LandingPage.tsx`, `LoginPage.tsx`, `TransactionsPage.tsx`, `AiOpsPage.tsx`.
5. Complete ONLY Phase 2 Role FE-2, then STOP.

SPECIFIC TASKS:
Build the complete **AI Provider Settings** feature at `frontend/src/pages/SettingsPage.tsx` and `frontend/src/components/features/settings/`:
1. **Provider Configuration Form (`AiProviderSettingsForm.tsx`, using `react-hook-form` + `zod`):**
   - **Primary LLM Provider:** Provider selector (`Google Gemini`), Model selector/input (`gemini-3.5-flash-lite`, `gemini-2.5-flash`), and read-only server key status badge (`Configured` emerald / `Not Configured` amber — never showing or storing raw API keys in browser state).
   - **Low-Latency Fallback Provider:** Enable/disable automatic fallback switch, Provider (`Groq`), Model selector/input (`openai/gpt-oss-120b`), and key status badge.
   - **Execution Guardrails:** Request timeout in seconds (`5–60`, `tabular-nums`) and Self-Healing max retries (`1–3`, `tabular-nums`) with clear helper text explaining Render 512 MB RAM safety.
   - **Actions:** `"Save Provider Settings"` (`PATCH /api/v1/settings/ai-provider`, with mock fallback in demo mode) and `"Test Provider Connection"` (`POST /api/v1/settings/ai-provider/test`) displaying measured latency (`ms`, `tabular-nums`) and reachable status for both Primary and Fallback models.
2. Implement all 4 Mandatory UI States (Ideal, Skeleton Loading, Empty/Unconfigured warning, RFC 7807 Error Banner) and restrict edit controls cleanly if a non-`owner`/`ops_manager` views it.

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/`. Verify form labels, focus rings, Light/Dark contrast, `tabular-nums`, zero emojis/em dashes. Report results and STOP.
```


---

### Phase 3: Messy Data Ingestion, Self-Healing Data Engineer Agent & Approval/Ledger UI Foundation
**Goal:** Ship CSV/Excel upload + bounded self-healing (`BE-LEAD` & `FE-1`), upload batch tracking + messy synthetic seed datasets (`BE-DB`), and the complete **Approval Inbox (HITL)** + **Audit Trail & Episodic Memory** UI (`FE-2`).

#### 3A. Deliverables per Role (branch `development`)
- **`BE-DB` (Royhan):** Migration `0003_upload_batches_and_memory_lookup.sql` (`upload_batches`, `match_episodic_category()`, deduplication index), 6-month synthetic MSME dataset (`backend/scripts/seed_demo.py`) + 3 test CSVs (`backend/scripts/sample_data/`), and `backend/tests/unit/test_data_engineer_cleaning.py`.
- **`BE-LEAD` (Rifki):** `POST /api/v1/transactions/upload`, `GET /api/v1/transactions`, `GET /api/v1/transactions/batches/{batch_id}`, and LangGraph **Data Engineer Agent** (`backend/app/agents/data_engineer.py`, `backend/app/tools/cleaning.py`) with max 3 self-healing retries, `Decimal` IDR parsing, `episodic_memory` lookup, duplicate detection, and `pending_actions` creation (`approve_ledger` / `clarify_transaction`).
- **`FE-1` (Fabian):** Complete **Upload & Self-Healing Preview (`/transactions`)** (`TransactionsPage.tsx` & `frontend/src/components/features/transactions/`): CSV/Excel dropzone, field-staff daily quick entry form, self-healing retry/summary metrics, and Before vs After comparison table with working filters.
- **`FE-2` (Ade):** Complete **Approval Inbox (HITL) (`/approvals`)** (`ApprovalsPage.tsx` & `frontend/src/components/features/approvals/`) and **Audit Trail & Episodic Memory (`/audit`)** (`AuditPage.tsx` & `frontend/src/components/features/audit/`).

#### 3B. Copy-Paste AI Prompts — Phase 3

##### Prompt Phase 3 — Role `BE-DB` (Royhan: Upload Batches Migration, 6-Month Seed & Cleaning Tests)
```text
You are executing **Phase 3 - Role BE-DB (Backend & Database Engineer)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, SQL, comments, and tests MUST be in English.
3. EXCLUSIVE ZONE: `backend/supabase/**`, `docs/erd_notes.md`, `backend/scripts/**`, `backend/tests/**`.
4. FORBIDDEN ZONE: `frontend/**`, `backend/app/agents/**`, `backend/app/tools/**`, `backend/app/features/transactions/**`.
5. Complete ONLY Phase 3 Role BE-DB, then STOP.

SPECIFIC TASKS:
1. Create migration `backend/supabase/migrations/0003_upload_batches_and_memory_lookup.sql`:
   - Add `public.upload_batches` (`id`, `uploaded_by`, `source_file`, `total_rows`, `cleaned_rows`, `ambiguous_rows`, `duplicate_rows`, `failed_rows`, `heal_retry_count CHECK (0..3)`, `status CHECK IN ('processing','completed','needs_clarification','failed')`, `error_summary`, `created_at`, `completed_at`) with RLS enabled (users see own batches; `owner`/`ops_manager`/`finance_staff` see all).
   - Link `public.transactions.upload_batch_id` to `public.upload_batches(id) ON DELETE CASCADE` and add composite index `(transaction_date, amount)` for fast duplicate detection.
   - Add helper function `public.match_episodic_category(p_description text)` matching `public.episodic_memory` case-insensitively, preferring the longest matching keyword.
2. Build `backend/scripts/seed_demo.py` generating 6 months (Jul–Dec 2026) of realistic MSME distribution data (`UD Berkah Jaya Distribusi`):
   - Jul–Nov 2026 show healthy growth; Dec 2026 shows a traceable net profit downturn driven by fleet fuel cost spikes, warehouse overtime, and one route drop.
   - Seed initial `episodic_memory` rules, balanced historical `ledger` journals (Jul–Nov), and active Dec `pending_actions`.
3. Create 3 test CSV files in `backend/scripts/sample_data/`: `01_messy_field_log.csv` (mixed IDR formats `"Rp 2.450.000"`, `"350rb"`, `"1,2 jt"`, mixed dates, 2 exact duplicates, 3 ambiguous rows including 1 missing amount), `02_clean_control_december.csv` (exact verified totals), and `03_invalid_corrupt.csv`.
4. Write `backend/tests/unit/test_data_engineer_cleaning.py` verifying IDR/date parsers, zero invented amounts for missing cells (`ambiguous` required), max 3 retry enforcement, and `episodic_memory` reuse.

VERIFICATION BEFORE STOPPING:
- Run `ruff check scripts tests` and `pytest tests/unit` in `backend/`. Report results and STOP.
```

##### Prompt Phase 3 — Role `BE-LEAD` (Rifki: Upload API & Self-Healing Data Engineer Agent)
```text
You are executing **Phase 3 - Role BE-LEAD (Lead Backend & AI Engineer)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code and comments MUST be in English.
3. EXCLUSIVE ZONE: `backend/app/main.py`, `backend/app/agents/**`, `backend/app/tools/**`, `backend/app/features/transactions/**`.
4. FORBIDDEN ZONE: `frontend/**`, `backend/supabase/**`, `backend/scripts/**`, `backend/tests/**`.
5. Complete ONLY Phase 3 Role BE-LEAD, then STOP.

NON-NEGOTIABLE PRINCIPLES:
- NEVER invent missing amounts or dates. Unclear rows MUST be marked `'ambiguous'` and queued as `pending_actions` (`clarify_transaction`).
- Cap self-healing retries at `settings.self_heal_max_retries` (max 3). Use `Decimal` for all currency arithmetic.

SPECIFIC TASKS:
1. Build `backend/app/tools/cleaning.py` and LangGraph **Data Engineer Agent** (`backend/app/agents/data_engineer.py`):
   - Normalize messy Indonesian currency strings (`"Rp 1.450.000,-"`, `"1.450rb"`, `"1,45 jt"`, `"IDR 1450000"`) to `Decimal(15,2)` and mixed date formats (`dd/mm/yyyy`, `dd-mm-yy`, `30 Des 2026`, ISO).
   - Detect in-batch and cross-batch duplicates (`validation_status = 'duplicate'`, set `duplicate_of`).
   - Query `episodic_memory` before asking for human clarification.
   - Implement LangGraph conditional edge self-healing loop (max 3 retries on validation errors).
   - For `'cleaned'` rows, create balanced double-entry draft (`debit == credit`) in `pending_actions` (`action_type = 'approve_ledger'`); for `'ambiguous'` rows, create `clarify_transaction` pending action. Log `SELF_HEALING_COMPLETED` to `audit_logs`.
2. Build `backend/app/features/transactions/` and register in `app/main.py`:
   - `POST /api/v1/transactions/upload` (all 4 roles): validates `.csv`/`.xlsx` size (`<= MAX_UPLOAD_MB`) and row count (`<= MAX_UPLOAD_ROWS`), stores untouched rows in `transactions.raw_data`, triggers Data Engineer Agent, returns batch summary.
   - `GET /api/v1/transactions` (RLS-enforced via `db.user_tx(user.claims)`): filter by `batch_id`, `validation_status`, date range.
   - `GET /api/v1/transactions/batches/{batch_id}`: batch detail & healing summary.

VERIFICATION BEFORE STOPPING:
- Run `ruff check app` and verify endpoints in OpenAPI schema. Report results and STOP.
```

##### Prompt Phase 3 — Role `FE-1` (Fabian: Upload & Self-Healing Preview UI)
```text
Use antislop during for this session.

You are executing **Phase 3 - Role FE-1 (Frontend Engineer: Core Shell, Upload & AI Ops)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English.
3. EXCLUSIVE ZONE: `frontend/src/pages/TransactionsPage.tsx`, `frontend/src/components/features/transactions/**`, `frontend/src/hooks/**`.
4. FORBIDDEN ZONE: `backend/**`, `frontend/src/mocks/**`, `frontend/src/pages/OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, `SettingsPage.tsx`.
5. Complete ONLY Phase 3 Role FE-1, then STOP.

SPECIFIC TASKS:
Build the full **Upload & Self-Healing Preview** page at `frontend/src/pages/TransactionsPage.tsx` and `frontend/src/components/features/transactions/`:
1. **Upload Dropzone & Field Quick-Entry Tab:**
   - `.csv` / `.xlsx` upload dropzone with client-side extension and 5 MB validation, a real working **"Download Sample Messy CSV"** button (generates and downloads a sample CSV blob in browser), plus a quick daily transaction entry form for `field_staff` on mobile.
   - Self-healing progress indicator during upload showing active pipeline step.
2. **Batch Healing Summary Strip (`tabular-nums`):**
   - Total Rows, Cleaned (`emerald`), Ambiguous (`amber`), Duplicates Skipped, and Self-Heal Retries (`0/3`..`3/3`), with a direct link to `/approvals` when ambiguous rows exist (for `owner`/`ops_manager`).
3. **Before vs After Comparison Table:**
   - Working status filter tabs (`All`, `Cleaned`, `Ambiguous`, `Duplicate`, `Verified`) and live description search filter.
   - Columns: Date, Description + `cleaning_notes`, Category, Raw Input (`raw_amount` in `font-mono text-xs text-zinc-500`), Normalized Amount (`text-right font-mono tabular-nums font-medium`), and `StatusBadge`.
   - Implement all 4 Mandatory UI States (Ideal, Skeleton Loading, Empty, Error).

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/`. Verify 360px mobile layout, `tabular-nums`, zero emojis/em dashes/indigo. Report results and STOP.
```

##### Prompt Phase 3 — Role `FE-2` (Ade: Approval Inbox HITL + Audit Trail & Episodic Memory UI)
```text
Use antislop during for this session.

You are executing **Phase 3 - Role FE-2 (Frontend Engineer: Governance, Analytics, What-If & Settings)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English.
3. EXCLUSIVE ZONE: `frontend/src/components/features/approvals/**`, `frontend/src/components/features/audit/**`, `frontend/src/pages/ApprovalsPage.tsx`, `frontend/src/pages/AuditPage.tsx`, `frontend/src/mocks/**`.
4. FORBIDDEN ZONE: `backend/**`, `frontend/src/App.tsx`, `frontend/src/components/ui/**`, `frontend/src/components/shared/**`, `frontend/src/pages/LandingPage.tsx`, `LoginPage.tsx`, `TransactionsPage.tsx`, `AiOpsPage.tsx`.
5. Complete ONLY Phase 3 Role FE-2, then STOP.

SPECIFIC TASKS:
1. Build **Approval Inbox (HITL) (`/approvals`)** in `frontend/src/pages/ApprovalsPage.tsx` and `frontend/src/components/features/approvals/`:
   - Working status tabs: `Waiting Approval`, `Executed`, `Rejected`, plus action-type filter (`All`, `Journal Approval`, `Ambiguous Clarification`, `Policy Recommendation`).
   - Each card displays: action badge, requesting agent, timestamp (`tabular-nums`), Glass-Box reasoning summary, and structured preview:
     * For `approve_ledger`: balanced Debit & Credit lines table (`text-right font-mono tabular-nums`) with explicit `Balanced (Debit = Credit)` verification indicator.
     * For `clarify_transaction`: category selector, transaction type (`income`/`expense`), keyword input, and checkbox `"Save keyword rule to Episodic Memory"`.
   - Primary `"Approve & Execute"` (`bg-zinc-900 text-white`) and `"Reject"` (opens Escape-closable rejection reason dialog). Show clear Read-Only mode for `finance_staff`.
2. Build **Audit Trail & Episodic Memory (`/audit`)** in `frontend/src/pages/AuditPage.tsx` and `frontend/src/components/features/audit/`:
   - Tab 1 (**Immutable Audit Trail**): clean `divide-y divide-zinc-200/60` rows distinguishing `Human` vs `AI Agent` actor, event name (`ACTION_APPROVED`, `SELF_HEALING_COMPLETED`, etc.), `font-mono tabular-nums` timestamp, actor filter, and expandable JSON details.
   - Tab 2 (**Episodic Memory Rules**): table/list of learned keyword -> assigned category mappings with source action reference and search filter.
3. Implement all 4 Mandatory UI States on both pages.

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/`. Verify keyboard accessibility, Light/Dark contrast, `tabular-nums`, zero emojis/em dashes. Report results and STOP.
```

---

### Phase 4: Atomic HITL Approval Gate, Governance/Ledger Backend & Cashflow/Ledger UI
**Goal:** Ship atomic PostgreSQL `approve_action`/`reject_action` RPCs + Governance/Ledger REST APIs (`BE-DB`), wire Economist & Business Advisor LangGraph nodes (`BE-LEAD`), and build **Cashflow Insights (Growth/Downturn)** + **General Ledger** UI (`FE-2`) while `FE-1` prepares SSE streaming hook & AI Ops shell.

#### 4A. Deliverables per Role (branch `development`)
- **`BE-DB` (Royhan):**
  - Migration `0004_atomic_approval_functions.sql` (`approve_action` & `reject_action` with `FOR UPDATE`, role check `owner`/`ops_manager`, exact `SUM(debit) = SUM(credit)` check, `episodic_memory` upsert, `audit_logs` write, restricted to `service_role` only).
  - Backend features `backend/app/features/governance/` (`GET /agent/actions`, `POST /agent/approve/{id}`, `POST /agent/reject/{id}`, `GET /episodic-memory`, `GET /audit-logs`) and `backend/app/features/ledger/` (`GET /ledger`).
  - Concurrency & security tests `backend/tests/unit/test_governance_endpoints.py` and `backend/tests/integration/test_atomic_approval_gate.py`.
- **`BE-LEAD` (Rifki):**
  - Register `governance` & `ledger` routers in `app/main.py`.
  - Build deterministic quantitative engine `backend/app/tools/finance_math.py` (`Decimal` aggregations, MoM growth/downturn, category-level causal drivers, safe zero-division handling) + LangGraph **Economist Agent**, **Business Advisor Agent**, and **Orchestrator** (`POST /api/v1/agent/plan`, `GET /api/v1/cashflow-insights`).
- **`FE-2` (Ade):**
  - Complete **Cashflow Insights (Growth/Downturn) (`/overview`)** (`OverviewPage.tsx` + Recharts 6-month trend chart + Causal Attribution Drivers panel) and **General Ledger (`/ledger`)** (`LedgerPage.tsx` with grouped double-entry journals, account summary, and real browser CSV export).
- **`FE-1` (Fabian):**
  - Build `frontend/src/hooks/useAgentTraceStream.ts` (real SSE subscriber + demo streaming playback) and the core **AI Ops Command Center** instruction/result split-pane in `frontend/src/pages/AiOpsPage.tsx` & `frontend/src/components/features/ai-ops/`.

#### 4B. Copy-Paste AI Prompts — Phase 4

##### Prompt Phase 4 — Role `BE-DB` (Royhan: Atomic Approval RPCs, Governance/Ledger API & Concurrency Tests)
```text
You are executing **Phase 4 - Role BE-DB (Backend & Database Engineer)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, SQL, comments, and tests MUST be in English.
3. EXCLUSIVE ZONE: `backend/supabase/**`, `docs/erd_notes.md`, `backend/app/features/governance/**`, `backend/app/features/ledger/**`, `backend/tests/**`.
4. FORBIDDEN ZONE: `frontend/**`, `backend/app/main.py`, `backend/app/agents/**`, `backend/app/tools/**`.
5. Complete ONLY Phase 4 Role BE-DB, then STOP.

SECURITY RULE:
NEVER trust `approver_id` or `reviewer_id` from request payloads. Always derive `reviewer_id` strictly from `current_user.user_id` (JWT) and protect approve/reject with `require_roles("owner", "ops_manager")`.

SPECIFIC TASKS:
1. Create migration `backend/supabase/migrations/0004_atomic_approval_functions.sql`:
   - `public.approve_action(p_action_id uuid, p_reviewer_id uuid, p_resolution jsonb DEFAULT NULL) RETURNS jsonb`:
     * Verify `p_reviewer_id` holds `'owner'` or `'ops_manager'` in `public.user_roles` (else raise `42501`).
     * Lock row with `SELECT ... FROM public.pending_actions WHERE id = p_action_id FOR UPDATE`. Reject if missing (`P0002`) or `status <> 'WAITING_APPROVAL'` (`23505`, `"Action already processed"`).
     * For `'approve_ledger'`: verify `lines` has >= 2 entries, all `amount > 0`, and exact `SUM(debit) = SUM(credit)` (`numeric(15,2)`); else raise `'Unbalanced journal entry'`. Insert into `public.ledger` with a new `journal_id` and mark target transaction `'verified'`.
     * For `'clarify_transaction'`: update transaction category/type/`validation_status`, upsert `public.episodic_memory` on `lower(trim(keyword))` when `save_to_memory = true`, and post balanced ledger lines if included.
     * Update `pending_actions` to `'EXECUTED'` and insert `'ACTION_APPROVED'` into `public.audit_logs` in the same transaction.
   - `public.reject_action(p_action_id uuid, p_reviewer_id uuid, p_reason text DEFAULT NULL) RETURNS jsonb` with `FOR UPDATE`, role check, `'REJECTED'` status, and `'ACTION_REJECTED'` audit log.
   - `REVOKE EXECUTE` from `PUBLIC, anon, authenticated`; `GRANT EXECUTE` ONLY to `service_role`.
2. Build `backend/app/features/governance/` (`GET /api/v1/agent/actions`, `POST /api/v1/agent/approve/{action_id}`, `POST /api/v1/agent/reject/{action_id}`, `GET /api/v1/episodic-memory`, `GET /api/v1/audit-logs`, mapping SQL errors to RFC 7807 `404`/`409`/`422`) and `backend/app/features/ledger/` (`GET /api/v1/ledger` grouped by `journal_id` with `Decimal` balance verification).
3. Write `backend/tests/unit/test_governance_endpoints.py` and `backend/tests/integration/test_atomic_approval_gate.py` testing: forbidden roles (`403`), ignored spoofed `approver_id`, concurrent double-approval (`200` + `409`, posted once), unbalanced journal rejection (`422`), and `episodic_memory` reuse.

VERIFICATION BEFORE STOPPING:
- Run `ruff check app/features/governance app/features/ledger tests` and `pytest tests/unit` in `backend/`. Report results and STOP.
```

##### Prompt Phase 4 — Role `BE-LEAD` (Rifki: Economist & Business Advisor Multi-Agent Orchestrator)
```text
You are executing **Phase 4 - Role BE-LEAD (Lead Backend & AI Engineer)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code and comments MUST be in English.
3. EXCLUSIVE ZONE: `backend/app/main.py`, `backend/app/tools/**`, `backend/app/agents/**`, `backend/app/features/analytics/**`.
4. FORBIDDEN ZONE: `frontend/**`, `backend/supabase/**`, `backend/app/features/governance/**`, `backend/app/features/ledger/**`, `backend/scripts/**`, `backend/tests/**`.
5. Complete ONLY Phase 4 Role BE-LEAD, then STOP.

NON-NEGOTIABLE PRINCIPLES:
- Zero-Hallucination Math: compute all totals, net profit, margin %, MoM growth/downturn %, and category-level causal drivers in `Decimal` inside tested Python functions. LLM only narrates computed figures. Handle zero previous-period denominators safely (`growth_rate_pct = None`).

SPECIFIC TASKS:
1. Register `governance` and `ledger` routers (from `BE-DB`) in `backend/app/main.py`.
2. Build deterministic financial math tools in `backend/app/tools/finance_math.py`: `get_cashflow_history`, `analyze_income_expense_trend` (classifying `growth` > +2%, `downturn` < -2%, else `stable`, and ranking top category-level causal drivers by IDR delta).
3. Build **Economist Agent** (`backend/app/agents/economist.py`), **Business Advisor Agent** (`backend/app/agents/advisor.py`), and **LangGraph Multi-Agent Orchestrator** (`backend/app/agents/orchestrator.py`):
   - Decomposes high-level owner instructions, executes `finance_math`, produces causal summary locked to computed numbers, drafts 1–3 efficiency recommendations into `pending_actions` (`policy_recommendation` / `adjust_budget`, `WAITING_APPROVAL`), and records model + `used_fallback` metadata.
4. Build `backend/app/features/analytics/` and register in `app/main.py`:
   - `POST /api/v1/agent/plan` (`require_roles("owner", "ops_manager", "finance_staff")`)
   - `GET /api/v1/cashflow-insights` (`require_roles("owner", "ops_manager", "finance_staff")`)

VERIFICATION BEFORE STOPPING:
- Run `ruff check app` and verify OpenAPI schema loads cleanly. Report results and STOP.
```

##### Prompt Phase 4 — Role `FE-2` (Ade: Cashflow Insights Recharts + Double-Entry Ledger UI)
```text
Use antislop during for this session.

You are executing **Phase 4 - Role FE-2 (Frontend Engineer: Governance, Analytics, What-If & Settings)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English.
3. EXCLUSIVE ZONE: `frontend/src/components/features/analytics/**`, `frontend/src/components/features/ledger/**`, `frontend/src/pages/OverviewPage.tsx`, `frontend/src/pages/LedgerPage.tsx`, `frontend/src/mocks/**`.
4. FORBIDDEN ZONE: `backend/**`, `frontend/src/App.tsx`, `frontend/src/components/ui/**`, `frontend/src/components/shared/**`, `frontend/src/pages/LandingPage.tsx`, `LoginPage.tsx`, `TransactionsPage.tsx`, `AiOpsPage.tsx`.
5. Complete ONLY Phase 4 Role FE-2, then STOP.

SPECIFIC TASKS:
1. Build **Cashflow Insights (Growth/Downturn) (`/overview`)** in `frontend/src/pages/OverviewPage.tsx` and `frontend/src/components/features/analytics/`:
   - Top KPI strip (`tabular-nums`): Current Month Income, Expense, Net Profit & Margin %, MoM Growth/Downturn badge, and Pending Approvals count.
   - **Recharts 6-Month Cashflow & Net Profit Chart (`CashflowTrendChart.tsx`):** Disciplined monochrome palette (`#18181b` Income, `#a1a1aa` Expense, Net Profit line, `#dc2626` highlight strictly on downturn period), working `3 Months` / `6 Months` toggle, explicit container height, Light/Dark accessible tooltip.
   - **Causal Attribution Drivers Panel (`CausalDriversPanel.tsx`):** Ranks top category delta drivers in IDR & % with Economist Agent causal summary and direct links to `/ai-ops` and `/approvals`.
2. Build **General Ledger (`/ledger`)** in `frontend/src/pages/LedgerPage.tsx` and `frontend/src/components/features/ledger/`:
   - Top summary metrics: Total Debit, Total Credit, Ledger Balance Verification (`Balanced`), Verified Journal Count (`tabular-nums`).
   - Double-Entry Journal Table grouped by `journal_id` (`font-mono`), Account Code & Name, right-aligned `Debit` and `Credit` columns (`font-mono tabular-nums`), Approver, and a real working **"Export Ledger CSV"** button that downloads a CSV generated from active rows.
3. Implement all 4 Mandatory UI States on both pages.

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/`. Verify Recharts responsive behavior, Light/Dark contrast, `tabular-nums`, zero emojis/em dashes. Report results and STOP.
```

##### Prompt Phase 4 — Role `FE-1` (Fabian: SSE Trace Hook & AI Ops Command Center Base)
```text
Use antislop during for this session.

You are executing **Phase 4 - Role FE-1 (Frontend Engineer: Core Shell, Upload & AI Ops)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English.
3. EXCLUSIVE ZONE: `frontend/src/hooks/useAgentTraceStream.ts`, `frontend/src/components/features/ai-ops/**`, `frontend/src/pages/AiOpsPage.tsx`.
4. FORBIDDEN ZONE: `backend/**`, `frontend/src/mocks/**`, `frontend/src/pages/OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, `SettingsPage.tsx`.
5. Complete ONLY Phase 4 Role FE-1, then STOP.

SPECIFIC TASKS:
Build the **AI Ops Command Center + Live Glass-Box Reasoning Trace (SSE)** at `frontend/src/pages/AiOpsPage.tsx`, `frontend/src/hooks/useAgentTraceStream.ts`, and `frontend/src/components/features/ai-ops/`:
1. **SSE Hook (`useAgentTraceStream.ts`):**
   - Connects to `GET /api/v1/agent/runs/{run_id}/stream` (handling reconnect/cleanup on unmount and graceful step-by-step replay when `VITE_DEMO_MODE=true`).
2. **Split-Pane AI Ops Workspace (`AiOpsPage.tsx`):**
   - **Left Pane (Owner Instruction & Structured Output):** Explicit `<label>` instruction textarea, 3 realistic MSME quick-prompt chips (clicking populates & runs), task decomposition steps, exact computed figures (`tabular-nums`), Economist causal narrative, and Business Advisor recommendation cards linked to `/approvals`.
   - **Right Pane (`GlassBoxTracePanel.tsx`):** Clean chronological timeline on `bg-zinc-50/80` (NO fake black hacker terminal) showing step sequence, agent badge (`data_engineer`, `economist`, `business_advisor`), tool name (`font-mono text-xs`), self-healing retry / Groq fallback badges, and completion status, respecting `prefers-reduced-motion`.
3. Implement all 4 Mandatory UI States.

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/`. Verify mobile stacking, Light/Dark contrast, keyboard accessibility, zero emojis/em dashes. Report results and STOP.
```

---

### Phase 5: Dynamic What-If Python Sandbox, Live SSE Backend, What-If Recharts UI & Math/Sandbox Tests
**Goal:** Ship restricted Python sandbox (`POST /api/v1/agent/what-if`) and live SSE broker (`GET /api/v1/agent/runs/{run_id}/stream`) (`BE-LEAD`), aggregation views + `agent_runs` migration + math/fallback/sandbox tests (`BE-DB`), and the complete **What-If Scenario Simulator (Recharts)** UI (`FE-2`), while `FE-1` wires live backend API + SSE across its pages.

#### 5A. Deliverables per Role (branch `development`)
- **`BE-DB` (Royhan):** Migration `0005_cashflow_views_and_agent_runs.sql` (`v_monthly_category_totals` with `security_invoker = true`, `public.agent_runs` with RLS) + `backend/tests/unit/test_economist_math_and_fallback.py` + `backend/tests/unit/test_sandbox_security.py`.
- **`BE-LEAD` (Rifki):** Restricted subprocess Python runner (`backend/app/tools/sandbox.py`, AST allowlist, empty env, 5-second hard timeout), `POST /api/v1/agent/what-if`, and SSE broker + `GET /api/v1/agent/runs/{run_id}/stream` (never leaking secrets or raw prompts).
- **`FE-2` (Ade):** Complete **What-If Scenario Simulator (`/what-if`)** (`WhatIfPage.tsx` & `frontend/src/components/features/what-if/`): interactive numeric/slider controls (Fuel/Logistics %, Wholesale Price %, Sales Volume %, custom scenario prompt), Baseline vs Projected cards (`tabular-nums`), Recharts comparison chart, and `"Queue as Policy Draft in Approval Inbox"` action.
- **`FE-1` (Fabian):** Wire `FE-1` pages (`/login`, `/transactions`, `/ai-ops`) cleanly to live FastAPI REST & SSE endpoints via `apiClient.ts` (keeping `VITE_DEMO_MODE` toggle functional for offline fallback) and polish responsive UX across `AppSidebar`/`AppTopbar`.

#### 5B. Copy-Paste AI Prompts — Phase 5

##### Prompt Phase 5 — Role `BE-DB` (Royhan: Aggregation Views, `agent_runs` & Math/Sandbox Tests)
```text
You are executing **Phase 5 - Role BE-DB (Backend & Database Engineer)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, SQL, comments, and tests MUST be in English.
3. EXCLUSIVE ZONE: `backend/supabase/**`, `docs/erd_notes.md`, `backend/tests/**`.
4. FORBIDDEN ZONE: `frontend/**`, `backend/app/tools/**`, `backend/app/agents/**`, `backend/app/features/trace/**`.
5. Complete ONLY Phase 5 Role BE-DB, then STOP.

SPECIFIC TASKS:
1. Create migration `backend/supabase/migrations/0005_cashflow_views_and_agent_runs.sql`:
   - Create `public.v_monthly_category_totals` with `WITH (security_invoker = true)` aggregating `cleaned`/`verified` transactions by `to_char(transaction_date, 'YYYY-MM')`, `transaction_type`, and `COALESCE(category, 'Uncategorized')`.
   - Create `public.agent_runs` (`id`, `requested_by`, `run_type CHECK IN ('upload_heal','diagnostic_plan','what_if')`, `instruction`, `status CHECK IN ('running','completed','failed')`, `model_used`, `used_fallback`, `result_summary jsonb`, `trace_events jsonb DEFAULT '[]'`, `created_at`, `completed_at`) with RLS enabled (`owner`/`ops_manager`/`finance_staff` SELECT; writes via `service_role` only).
2. Write `backend/tests/unit/test_economist_math_and_fallback.py`:
   - Verify `analyze_income_expense_trend` against independent exact `Decimal` spreadsheet calculations (down to Rp 0.01), test zero previous-period safety (`growth_rate_pct is None`), and verify automatic Gemini -> Groq fallback (`used_fallback == True`).
3. Write `backend/tests/unit/test_sandbox_security.py`:
   - Verify AST rejection of `import os`, `import subprocess`, `import socket`, `__import__('os')`, `open('/etc/passwd')`, `().__class__.__bases__`, and `eval('1+1')`.
   - Verify hard 5-second timeout terminates `while True: pass` cleanly in `<= 5.5s` without crashing the process.

VERIFICATION BEFORE STOPPING:
- Run `ruff check tests` and `pytest tests/unit` in `backend/`. Report results and STOP.
```

##### Prompt Phase 5 — Role `BE-LEAD` (Rifki: Restricted Python Sandbox, What-If API & Live SSE Trace)
```text
You are executing **Phase 5 - Role BE-LEAD (Lead Backend & AI Engineer)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code and comments MUST be in English.
3. EXCLUSIVE ZONE: `backend/app/main.py`, `backend/app/tools/sandbox.py`, `backend/app/features/analytics/**`, `backend/app/features/trace/**`.
4. FORBIDDEN ZONE: `frontend/**`, `backend/supabase/**`, `backend/scripts/**`, `backend/tests/**`.
5. Complete ONLY Phase 5 Role BE-LEAD, then STOP.

SECURITY RULES:
- NEVER run LLM-generated code with `exec()` in the main FastAPI process.
- NEVER emit API keys, `DATABASE_URL`, or raw system prompts into SSE trace events.

SPECIFIC TASKS:
1. Build `backend/app/tools/sandbox.py` (`execute_analysis_code`):
   - Validate AST before launch: allow imports ONLY from `{"math", "decimal", "statistics"}`; reject `open`, `eval`, `exec`, `compile`, `__import__`, `getattr`, `setattr`, `globals`, `locals`, `breakpoint`, `input`, and any dunder attribute access (`__*`).
   - Execute via `asyncio.create_subprocess_exec` with `python -I`, empty `env={}`, JSON data via `stdin`, structured JSON result via `stdout`, and hard timeout `settings.sandbox_timeout_seconds` (5.0s, killing process on timeout).
2. Add `POST /api/v1/agent/what-if` (`require_roles("owner", "ops_manager", "finance_staff")`):
   - Supports structured parameter adjustments (fuel/logistics %, wholesale price %, sales volume %) and optional natural-language scenario questions translated by the Economist Agent into sandboxed Python code.
   - Returns exact `baseline` vs `projected` figures (`income`, `expense`, `net_profit`, `delta_profit`, `delta_pct`), monthly series for Recharts, and causal explanation.
3. Build SSE trace broker and `GET /api/v1/agent/runs/{run_id}/stream` in `backend/app/features/trace/` (`StreamingResponse`, `text/event-stream`):
   - Streams live `AgentTraceEvent` messages as agents run and replays stored `agent_runs.trace_events` if the run already completed. Register router in `app/main.py`.

VERIFICATION BEFORE STOPPING:
- Run `ruff check app` and verify sandbox blocks `import os` and terminates `while True: pass` within 5 seconds. Report results and STOP.
```

##### Prompt Phase 5 — Role `FE-2` (Ade: What-If Scenario Simulator with Recharts)
```text
Use antislop during for this session.

You are executing **Phase 5 - Role FE-2 (Frontend Engineer: Governance, Analytics, What-If & Settings)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English.
3. EXCLUSIVE ZONE: `frontend/src/components/features/what-if/**`, `frontend/src/pages/WhatIfPage.tsx`, `frontend/src/mocks/**`.
4. FORBIDDEN ZONE: `backend/**`, `frontend/src/App.tsx`, `frontend/src/components/ui/**`, `frontend/src/components/shared/**`, `frontend/src/pages/LandingPage.tsx`, `LoginPage.tsx`, `TransactionsPage.tsx`, `AiOpsPage.tsx`.
5. Complete ONLY Phase 5 Role FE-2, then STOP.

SPECIFIC TASKS:
Build the complete **What-If Scenario Simulator (`/what-if`)** at `frontend/src/pages/WhatIfPage.tsx` and `frontend/src/components/features/what-if/`:
1. **Scenario Controls Panel:**
   - Synchronized range slider + numeric input controls (`tabular-nums`, explicit `<label>`s) for:
     * Fleet Fuel & Logistics Efficiency (`-30%` to `+30%`)
     * Wholesale Selling Price Adjustment (`-20%` to `+20%`)
     * Sales Volume Change (`-30%` to `+30%`)
   - Optional custom natural-language what-if prompt input, `"Run Python Simulation"` primary CTA (`POST /api/v1/agent/what-if`, with instant deterministic mock calculation in demo mode), and `"Reset Parameters"` button.
2. **Baseline vs Projected Comparison Cards (`tabular-nums`):**
   - Side-by-side Baseline Net Profit, Projected Net Profit, and Delta Impact (IDR & signed %) using semantic `emerald` / `red` status coloring.
3. **Recharts Comparison Chart (`WhatIfComparisonChart.tsx`):**
   - Grouped bar / line comparison of Baseline vs Projected Net Profit across periods using monochrome `#18181b` (Baseline) and `#71717a` (Projected), explicit container height, accessible Light/Dark tooltip, plus Economist Agent interpretation and `"Submit Scenario to Approval Inbox"` button.
4. Implement all 4 Mandatory UI States.

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/`. Verify keyboard slider operation, Light/Dark contrast, `tabular-nums`, zero emojis/em dashes. Report results and STOP.
```

##### Prompt Phase 5 — Role `FE-1` (Fabian: Live API/SSE Integration for FE-1 Pages & Shell Polish)
```text
Use antislop during for this session.

You are executing **Phase 5 - Role FE-1 (Frontend Engineer: Core Shell, Upload & AI Ops)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English.
3. EXCLUSIVE ZONE: `frontend/src/lib/**`, `frontend/src/hooks/**`, `frontend/src/components/features/layout/**`, `frontend/src/components/features/transactions/**`, `frontend/src/components/features/ai-ops/**`, `frontend/src/pages/LandingPage.tsx`, `LoginPage.tsx`, `TransactionsPage.tsx`, `AiOpsPage.tsx`.
4. FORBIDDEN ZONE: `backend/**`, `frontend/src/mocks/**`, `frontend/src/pages/OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, `SettingsPage.tsx`.
5. Complete ONLY Phase 5 Role FE-1, then STOP.

SPECIFIC TASKS:
1. Wire `TransactionsPage.tsx` (`POST /api/v1/transactions/upload`, `GET /api/v1/transactions`) and `AiOpsPage.tsx` (`POST /api/v1/agent/plan`, `GET /api/v1/agent/runs/{run_id}/stream`) to live FastAPI endpoints via `apiClient.ts` when `VITE_DEMO_MODE=false`, while preserving seamless demo fallback when `VITE_DEMO_MODE=true`.
2. Surface RFC 7807 `ProblemDetail` (`title`, `detail`, `request_id`) cleanly in `ErrorBanner` for `401`, `403`, `413`, `422`, and `500` responses.
3. Polish mobile navigation, pending-approval badge count synchronization in `AppSidebar`, and run full keyboard + Light/Dark audit on all FE-1 pages.

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/`. Report results and STOP.
```

---

### Phase 6: Final Database Hardening, E2E Smoke Testing, Full FE-2 Wiring & Deployment Readiness
**Goal:** Lock `audit_logs` and `ledger` as immutable in PostgreSQL (`BE-DB`), wire all `FE-2` pages to live FastAPI endpoints (`FE-2`), run full end-to-end smoke tests & Anti-AI Slop audits across both repos (`BE-DB`, `FE-1`, `FE-2`), and prepare Vercel + Render (512 MB RAM) deployment (`BE-LEAD`).

#### 6A. Deliverables per Role (branch `development`)
- **`BE-DB` (Royhan):** Migration `0006_final_indexes_and_immutability.sql` (append-only triggers blocking `UPDATE`/`DELETE` on `audit_logs` and `ledger`, remaining FK indexes), final Mermaid ERD in `docs/erd_notes.md`, `backend/tests/unit/test_sse_trace_safety.py`, and full end-to-end smoke test script `backend/scripts/smoke_test_e2e.py`.
- **`FE-2` (Ade):** Wire all 6 `FE-2` pages (`/overview`, `/approvals`, `/ledger`, `/what-if`, `/audit`, `/settings`) to live FastAPI endpoints via `apiClient.ts` (preserving `VITE_DEMO_MODE` fallback) and run Pre-Flight Self-Audit Checklist across all FE-2 components.
- **`FE-1` (Fabian):** Final cross-route E2E polish, responsive verification (360px mobile to 1440px desktop), Light/Dark verification, Vercel SPA rewrite config (`frontend/vercel.json`), and Pre-Flight Self-Audit Checklist on all FE-1 components.
- **`BE-LEAD` (Rifki):** Final memory/startup optimization for Render Free Tier (512 MB RAM), CORS & health check verification, full `ruff check .` + `pytest` pass, and final merge from `development` into `main`.

#### 6B. Copy-Paste AI Prompts — Phase 6

##### Prompt Phase 6 — Role `BE-DB` (Royhan: Immutability Triggers, Final ERD & E2E Smoke Test)
```text
You are executing **Phase 6 - Role BE-DB (Backend & Database Engineer)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, SQL, comments, and docs MUST be in English.
3. EXCLUSIVE ZONE: `backend/supabase/**`, `docs/erd_notes.md`, `backend/scripts/**`, `backend/tests/**`.
4. FORBIDDEN ZONE: `frontend/**`, `backend/app/main.py`, `backend/app/agents/**`, `backend/app/tools/**`.
5. Complete ONLY Phase 6 Role BE-DB, then STOP.

SPECIFIC TASKS:
1. Create migration `backend/supabase/migrations/0006_final_indexes_and_immutability.sql`:
   - Add `BEFORE UPDATE OR DELETE` triggers on `public.audit_logs` and `public.ledger` raising an explicit exception (`'Records in audit_logs/ledger are immutable (append-only)'`).
   - Audit and add any missing FK indexes (`pending_actions(target_transaction_id)`, `pending_actions(reviewed_by)`, `audit_logs(action_id)`, `agent_runs(requested_by, created_at DESC)`).
2. Update `docs/erd_notes.md` with the final complete Mermaid `erDiagram` ready for Proposal PDF export.
3. Write `backend/tests/unit/test_sse_trace_safety.py` (verifying zero leaked API keys or raw prompts in SSE payloads) and `backend/scripts/smoke_test_e2e.py` (end-to-end demo script: 4-role auth -> `field_staff` uploads messy CSV -> `field_staff` blocked on `/approve` -> `ops_manager` clarifies ambiguous row into `episodic_memory` -> `owner` runs `/agent/plan` & `/agent/what-if` -> `owner` approves journal -> verifies balanced `ledger` & `audit_logs`).

VERIFICATION BEFORE STOPPING:
- Run `ruff check scripts tests` and `pytest tests/unit` in `backend/`. Report results and STOP.
```

##### Prompt Phase 6 — Role `FE-2` (Ade: Live API Wiring & Anti-AI Slop Audit for FE-2 Pages)
```text
Use antislop during for this session.

You are executing **Phase 6 - Role FE-2 (Frontend Engineer: Governance, Analytics, What-If & Settings)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English.
3. EXCLUSIVE ZONE: `frontend/src/components/features/approvals/**`, `analytics/**`, `ledger/**`, `what-if/**`, `audit/**`, `settings/**`, `frontend/src/pages/OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, `SettingsPage.tsx`, `frontend/src/mocks/**`.
4. FORBIDDEN ZONE: `backend/**`, `frontend/src/App.tsx`, `frontend/src/components/ui/**`, `frontend/src/components/shared/**`, `frontend/src/pages/LandingPage.tsx`, `LoginPage.tsx`, `TransactionsPage.tsx`, `AiOpsPage.tsx`.
5. Complete ONLY Phase 6 Role FE-2, then STOP.

SPECIFIC TASKS:
1. Wire all 6 FE-2 pages to live FastAPI endpoints via `apiClient.ts` when `VITE_DEMO_MODE=false` (while keeping `VITE_DEMO_MODE=true` seamlessly functional):
   - `/overview` -> `GET /api/v1/cashflow-insights`
   - `/approvals` -> `GET /api/v1/agent/actions`, `POST /api/v1/agent/approve/{id}`, `POST /api/v1/agent/reject/{id}` (handling `409 Conflict` double-approval gracefully)
   - `/ledger` -> `GET /api/v1/ledger`
   - `/what-if` -> `POST /api/v1/agent/what-if`
   - `/audit` -> `GET /api/v1/audit-logs` & `GET /api/v1/episodic-memory`
   - `/settings` -> `GET/PATCH /api/v1/settings/ai-provider` & `POST /api/v1/settings/ai-provider/test`
2. Run the **Pre-Flight Self-Audit Checklist (Section 5.8)** across every FE-2 file: zero forbidden colors, zero emojis/em dashes, zero `transition-all`, zero `any`, all numbers `tabular-nums`, both Light & Dark verified.

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/`. Report audit findings and STOP.
```

##### Prompt Phase 6 — Role `FE-1` (Fabian: Vercel SPA Config, Final Polish & FE-1 Audit)
```text
Use antislop during for this session.

You are executing **Phase 6 - Role FE-1 (Frontend Engineer: Core Shell, Upload & AI Ops)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`). Never create feature branches or commit to `main`.
2. ALL code, comments, and UI copy MUST be in English.
3. EXCLUSIVE ZONE: `frontend/vercel.json`, `frontend/src/App.tsx`, `frontend/src/index.css`, `frontend/src/components/ui/**`, `frontend/src/components/shared/**`, `frontend/src/components/features/layout/**`, `auth/**`, `transactions/**`, `ai-ops/**`, `frontend/src/pages/LandingPage.tsx`, `LoginPage.tsx`, `TransactionsPage.tsx`, `AiOpsPage.tsx`.
4. FORBIDDEN ZONE: `backend/**`, `frontend/src/mocks/**`, `frontend/src/pages/OverviewPage.tsx`, `ApprovalsPage.tsx`, `LedgerPage.tsx`, `WhatIfPage.tsx`, `AuditPage.tsx`, `SettingsPage.tsx`.
5. Complete ONLY Phase 6 Role FE-1, then STOP.

SPECIFIC TASKS:
1. Add `frontend/vercel.json` with SPA fallback rewrites (`"/(.*)" -> "/index.html"`) so direct page reloads on `/approvals`, `/ai-ops`, `/what-if`, `/settings` never 404 on Vercel.
2. Verify all routes in `frontend/src/App.tsx` point to the final `FE-1` and `FE-2` pages with proper `RoleGuard` wrapping and zero dead links.
3. Run the **Pre-Flight Self-Audit Checklist (Section 5.8)** across all `FE-1` components, verify zero TypeScript/ESLint warnings, and confirm production build size & clean bundle output.

VERIFICATION BEFORE STOPPING:
- Run `npm run lint` and `npm run build` in `frontend/`. Report results and STOP.
```

##### Prompt Phase 6 — Role `BE-LEAD` (Rifki: Render 512 MB Readiness, Final Verification & Release)
```text
You are executing **Phase 6 - Role BE-LEAD (Lead Backend & AI Engineer)** for **PERLICA**.

STRICT RULES & FOLDER BOUNDARIES:
1. Work on branch `development` (`git checkout development && git pull origin development`).
2. ALL code and comments MUST be in English.
3. EXCLUSIVE ZONE: `backend/app/main.py`, `backend/app/config/**`, `backend/Dockerfile`, `backend/.env.example`, `backend/pyproject.toml`.
4. Complete ONLY Phase 6 Role BE-LEAD, then STOP.

SPECIFIC TASKS:
1. Audit `backend/Dockerfile`, `app/main.py`, and connection pool defaults (`db_pool_min=1`, `db_pool_max=5`, `db_statement_cache_size=0` for Supavisor transaction pooler) to ensure fast startup and safe RAM usage well under Render Free Tier's 512 MB ceiling.
2. Verify CORS origins support both local Vite (`http://localhost:5173`) and the production Vercel URL via `CORS_ORIGINS`, and ensure `/api/v1/health` responds fast for Render health probes.
3. Run full backend verification suite: `ruff check .` and `pytest` across all unit tests, confirm zero leaked secrets in repo or logs, and prepare final merge checklist for `development` -> `main`.

VERIFICATION BEFORE STOPPING:
- Report full `ruff` and `pytest` results plus deployment readiness summary, then STOP.
```

---

## 10. Competition Acceptance Checklist (Deadline: January 6, 2027)
- [ ] Messy field CSV is cleaned automatically (<= 3 retries) and missing/unclear rows are held as `ambiguous` with zero fabricated figures.
- [ ] Approving the same action twice posts to `ledger` exactly once (`200` + `409 Conflict`).
- [ ] `field_staff` and `finance_staff` are rejected (`403`) on `/approve`, `/reject`, and `/settings/ai-provider`; `field_staff` cannot view `ledger`.
- [ ] Every `journal_id` in `ledger` satisfies exact `SUM(debit) == SUM(credit)` and has an immutable `audit_logs` record.
- [ ] Cashflow & What-If figures match independent `Decimal` spreadsheet calculations 100%.
- [ ] Clarified keywords saved to `episodic_memory` auto-categorize on subsequent uploads without re-asking.
- [ ] AI Provider Settings form updates/tests Gemini primary and Groq fallback cleanly; demo succeeds even when Gemini fails.
- [ ] Live Vercel + Render URLs verified, Render woken before judging, ERD & screenshots inserted into Proposal PDF.
