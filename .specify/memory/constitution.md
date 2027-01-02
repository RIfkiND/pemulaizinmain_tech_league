<!--
Sync Impact Report
- Version change: 2.0.0 -> 2.1.0
- Modified principles:
  - IV. Mandatory Verification Gates & Anti-AI Slop UI Discipline (NON-NEGOTIABLE) -> enforced `perlica_design.md` as the single source of truth for all frontend UI styling, layout, typography, spacing, and color tokens; deprecated and banned `frontend/src/App.css` and ad-hoc CSS files in favor of `frontend/src/index.css` + Tailwind CSS theme tokens mapped directly to `perlica_design.md`.
- Added sections: None
- Removed sections: None
- Follow-up TODOs: None
-->

# PERLICA Constitution

## Core Principles

### I. Zero-Hallucination Math & Deterministic Execution (NON-NEGOTIABLE)

- LLMs MUST NEVER calculate, estimate, or fabricate financial figures, aggregations, net profit, profit margins, growth/downturn rates, causal deltas, or what-if outcomes in free-form text.
- All financial arithmetic, aggregations, causal attributions, and what-if simulations MUST execute via tested deterministic Python functions (`decimal.Decimal` / `pandas`) or the isolated restricted Python runner (`execute_analysis_code`) enforcing AST validation, strict import allowlists, and a hard 5-second timeout (`SANDBOX_TIMEOUT_SECONDS=5`).
- All monetary values MUST use `Decimal` (2 decimal places) in Python and `numeric(15,2)` in PostgreSQL; `float` MUST NOT be used for general ledger balances.
- Primary LLM MUST be Google Gemini (`GEMINI_MODEL`, default `gemini-3.5-flash-lite` or `gemini-2.5-flash` via `google-genai`) with Groq (`GROQ_MODEL`, default `openai/gpt-oss-120b`) configured as an automatic low-latency fallback using native tool calling.
- **Rationale**: MSME bookkeeping and financial diagnostics require 100% arithmetic precision; plain-text LLM calculation introduces hallucinations that invalidate business decisions.

### II. Mandatory Human-in-the-Loop (HITL) & Atomic Approval Governance (NON-NEGOTIABLE)

- AI agents MUST NEVER execute direct `INSERT` or `UPDATE` statements against `ledger` or `cashflow_insights`.
- All permanent mutations (double-entry journal postings, ambiguous transaction clarifications, budget adjustments, and policy recommendations) MUST be staged in `pending_actions` with status `WAITING_APPROVAL`.
- Staged actions MUST ONLY be executed via atomic PostgreSQL PL/pgSQL functions (`public.approve_action` and `public.reject_action`) using `SELECT ... FOR UPDATE` row locking and exact `SUM(debit) == SUM(credit)` validation upon explicit approval by an authenticated `owner` or `ops_manager`.
- Reviewer identity MUST be derived exclusively from verified JWT claims (`current_user.user_id`) and MUST NEVER be trusted from client request bodies or query parameters.
- Every approval, rejection, and automated agent action MUST write an immutable, append-only record to `audit_logs`.
- **Rationale**: AI lacks full operational context and human accountability; atomic database gating prevents double-approval race conditions, unbalanced journals, and unauthorized writes even across Render Free Tier restarts.

### III. Strict Role Boundaries & Phase-Scoped Execution (NON-NEGOTIABLE)

- Parallel engineering across the 4 team roles (`BE`, `FE`, `DB`, `QA`) MUST strictly obey the Exclusive Zone and Restricted Zone folder ownership defined in `PRD_PERLICA.md` Section 7.2:
  - **`BE`**: Exclusive `backend/app/**`, `backend/pyproject.toml`, `backend/Dockerfile`, `backend/.env.example`; MUST NOT touch `frontend/**`, `backend/supabase/migrations/**`, or `backend/scripts/**`.
  - **`FE`**: Exclusive `frontend/src/pages/**`, `frontend/src/components/features/**`, `frontend/src/hooks/**`, `frontend/src/App.tsx`; MUST NOT touch `backend/**`, `frontend/src/components/ui/**`, `frontend/src/mocks/**`, or `frontend/src/types/contracts.ts`.
  - **`DB`**: Exclusive `backend/supabase/migrations/**`, `backend/supabase/local/**`, `backend/docker-compose.local.yml`, `docs/erd_notes.md`; MUST NOT touch `frontend/**`, `backend/app/**`, or `backend/scripts/**`.
  - **`QA`**: Exclusive `docs/contracts/**`, `frontend/src/types/contracts.ts`, `frontend/src/mocks/**`, `frontend/src/lib/**`, `frontend/src/components/ui/**`, `frontend/src/components/shared/**`, `backend/scripts/**`, `backend/tests/**`; MUST NOT touch `backend/supabase/migrations/**` or internal logic of `backend/app/**`.
- AI coding agents MUST execute ONLY the specific Phase (or Role within a Phase) explicitly requested by the user (e.g., `"Phase 1 - Role BE"`). Upon completing and verifying that requested scope, the agent MUST STOP and wait for the next user instruction; advancing to subsequent phases or modifying another role's scope without explicit instruction is prohibited.
- Direct commits or pushes to `main` are prohibited; all work MUST use `<type>/<role>-<short-feature-name>` branches reviewed and merged exclusively by the Repo Owner.
- **Rationale**: Hard folder isolation and phase-stop discipline eliminate merge conflicts across four parallel engineers and prevent runaway AI edits outside authorized scope.

### IV. Mandatory Verification Gates & Anti-AI Slop UI Discipline (NON-NEGOTIABLE)

- After completing any **Backend, DB, or QA-Backend** task, agents and engineers MUST run `ruff check .` and `pytest` inside `backend/` and ensure 100% pass before stopping or opening a PR.
- After completing any **Frontend or QA-UI** task, agents and engineers MUST run `npm run lint` and `npm run build` (`tsc -b && vite build`) inside `frontend/` and verify every item in the **Pre-Flight Self-Audit Checklist (`PRD_PERLICA.md` Section 5.8)**.
- Any task touching UI, web pages, user-facing copy, or code comments MUST follow the `antislop` rules in `AGENTS.md` (loading `.agents/skills/antislop*/SKILL.md` and resolving `during`/`after` mode) AND MUST enforce **`perlica_design.md` as the single source of truth** for all frontend styling, layout, typography (`Plus Jakarta Sans` with `tabular-nums`, `IBM Plex Mono`, `Pixelify Sans`), spacing, color tokens, pixel-usage boundaries, component states, and responsive layout rules.
- Default/legacy `frontend/src/App.css` styles MUST be deprecated and removed from `frontend/`. Global styles MUST be configured in `frontend/src/index.css` (or `globals.css`) and Tailwind CSS theme tokens mapped directly to `perlica_design.md` rather than ad-hoc CSS files. Future UI views and components MUST reference `perlica_design.md` and MUST NOT reintroduce `App.css`.
- All frontend data screens MUST still implement the 4 Mandatory UI States (*Ideal, Skeleton Loading, Empty State, Error State*), `tabular-nums` on all financial/code values, visible focus outlines, zero emojis/em dashes in business UI copy, zero `any` types, and zero placebo controls.
- Tasks with no UI, copy, interface, or comment surface MUST NOT load `antislop` or ask the mode question.
- **Rationale**: Automated build/lint/test gates combined with strict UI hygiene guarantee production-ready, accessible, hallucination-free deliverables on every phase increment.

### V. Bounded Self-Healing, Glass-Box Observability & MVP Discipline

- The Data Engineer Agent's autonomous self-healing cleaning loop MUST be capped at a maximum of 3 retry iterations (`SELF_HEAL_MAX_RETRIES=3`). Rows lacking clear amounts or categories MUST be held as `'ambiguous'` and queued as `clarify_transaction` without fabricating values; confirmed categorization rules MUST persist to `episodic_memory`.
- Multi-agent orchestration MUST run on LangGraph `1.x` across three clearly separated specialist roles (Data Engineer Agent, Economist Agent, Business Advisor Agent) with real-time Glass-Box Reasoning Trace streamed via Server-Sent Events (SSE) conforming to the standard event schema and NEVER leaking API keys, database URLs, or raw system prompts.
- Strict separation of concerns MUST be maintained: `frontend/` MUST call Supabase strictly for browser auth sessions (`supabase.auth`) and MUST route all data and agent operations to `backend/` FastAPI using Bearer JWTs; `frontend/` MUST NOT query or mutate financial Supabase tables directly.
- All ingestion, analytics, and demonstration workflows MUST use synthetic datasets only and stay well within Vercel Hobby and Render Free Tier (512 MB RAM) budgets ahead of the January 6, 2027 competition deadline.
- **Rationale**: Bounded retries, real-time SSE transparency, and strict MVP scoping protect free-tier stability while building user trust in AI-assisted financial governance.

## Architecture & Technology Stack

`PRD_PERLICA.md` and `AGENTS.md` are the canonical execution and governance references for PERLICA. All implementations MUST conform to the following stack boundaries:

- **Architecture**: Separated Monorepo (`frontend/` + `backend/`) with OAuth-only Supabase authentication, single-workspace first-owner onboarding, and 5-role RBAC (`owner`, `ops_manager`, `finance_staff`, `field_staff`, `user`) enforced in both FastAPI dependencies (strictly from verified JWT + `public.user_roles`) and PostgreSQL Row Level Security (RLS). Email/password login and local registration are out of scope.
- **Backend (`backend/`)**: Python 3.12+ (`uv`), FastAPI 0.115+, Uvicorn, Pydantic v2, `pydantic-settings`, LangGraph `1.x`, `google-genai`, `groq`, `asyncpg` (`user_tx` for RLS reads, `service_tx` for authorized mutations), `pyjwt[crypto]`, `structlog`, RFC 7807 `application/problem+json` error handling, `pandas`, `numpy`, `scipy`, `openpyxl`, `decimal.Decimal`, and isolated `subprocess` Python sandbox.
- **Frontend (`frontend/`)**: Vite 8 + React 19 + TypeScript SPA, React Router v7 (`react-router-dom`), Tailwind CSS v4, Shadcn UI / Radix UI, Lucide Icons, Recharts, React Hook Form + Zod, `@supabase/supabase-js` (auth session only). Strict TypeScript with zero `any` and centralized contracts in `frontend/src/types/contracts.ts`.
- **Database**: Supabase PostgreSQL 15+ with UUID primary keys, RLS enabled across all tables (`users`, `roles`, `user_roles`, `workspaces`, `workspace_invitations`, `transactions`, `upload_batches`, `ledger`, `cashflow_insights`, `pending_actions`, `episodic_memory`, `audit_logs`, `agent_runs`, `ai_providers`), append-only triggers on `audit_logs` and `ledger`, and atomic PL/pgSQL RPCs (`approve_action`, `reject_action`, `create_initial_workspace`, `accept_workspace_invitation`) granted exclusively to `service_role`.
- **Deployment Targets**: Vercel Hobby (`frontend/`) and Render Free Tier 512 MB RAM (`backend/`).

## Development Workflow & Quality Gates

- **Execution Protocol**: All engineering work follows the 6-Phase parallel workflow in `PRD_PERLICA.md` Section 9. Agents MUST stop immediately after completing and verifying the single requested Phase/Role.
- **Mandatory Verification Commands**:
  - Backend / DB / QA-Backend: `ruff check .` and `pytest` in `backend/`.
  - Frontend / QA-UI: `npm run lint` and `npm run build` in `frontend/`, plus `PRD_PERLICA.md` Section 5.8 Pre-Flight Self-Audit Checklist.
- **Constitution Check Gate**: Every `/speckit.plan` and pull request MUST pass a Constitution Check verifying Zero-Hallucination Math, HITL Atomic Approval Gating, Strict Role Boundaries, Phase-Scoped Execution, Mandatory Verification Checks, Anti-AI Slop UI compliance (when applicable), and 512 MB RAM deployability.
- **Git Discipline**: Branch from latest `main` using `<type>/<role>-<short-feature-name>`, use Conventional Commits, sync with `main` before pushing, and merge only via Repo Owner PR approval.

## Governance

- **Supremacy**: This constitution supersedes ad-hoc coding or workflow practices across the PERLICA repository and is anchored to `PRD_PERLICA.md` (Section 0, Section 5.8, Section 7.2) and `AGENTS.md`.
- **Amendments**: Any modification to core principles, HITL controls, zero-hallucination math rules, role boundaries, or verification gates MUST be documented as a constitution amendment, reviewed by the Repo Owner / project leads, and recorded with an updated semantic version and ISO `Last Amended` date.
- **Versioning Policy**: Semantic versioning (`MAJOR.MINOR.PATCH`) applies:
  - `MAJOR`: Backward-incompatible governance changes, principle removals, or architectural redefinitions.
  - `MINOR`: New principles/sections added or materially expanded guidance.
  - `PATCH`: Clarifications, wording improvements, or non-semantic refinements.
- **Compliance Review**: All pull requests, specification plans, and phase completions MUST verify compliance with Principles I–V. Any temporary deviation MUST be explicitly justified in the feature plan's Complexity Tracking table.

**Version**: 2.1.0 | **Ratified**: 2026-12-29 | **Last Amended**: 2026-12-31
