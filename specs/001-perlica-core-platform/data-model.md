# Data Model: PERLICA Core Platform

**Feature**: `001-perlica-core-platform` | **Target Engine**: Supabase PostgreSQL 15+  
**Migrations Directory**: `backend/supabase/migrations/` (`0001` through `0006`)  
**Owner Role**: `DB` (Exclusive Zone per `PRD_PERLICA.md` Section 7.2)

---

## 1. Entity Overview & Relationships

```mermaid
erDiagram
    AUTH_USERS ||--|| USERS : "id FK (CASCADE)"
    USERS ||--o{ USER_ROLES : "has"
    ROLES ||--o{ USER_ROLES : "assigned"
    USERS ||--o{ UPLOAD_BATCHES : "uploads"
    UPLOAD_BATCHES ||--o{ TRANSACTIONS : "contains"
    USERS ||--o{ TRANSACTIONS : "uploaded_by"
    TRANSACTIONS ||--o{ TRANSACTIONS : "duplicate_of"
    TRANSACTIONS ||--o{ LEDGER : "source (1:N debit+credit)"
    USERS ||--o{ LEDGER : "approved_by"
    TRANSACTIONS ||--o{ PENDING_ACTIONS : "target_transaction_id"
    AGENT_RUNS ||--o{ PENDING_ACTIONS : "run_id"
    USERS ||--o{ PENDING_ACTIONS : "reviewed_by"
    PENDING_ACTIONS ||--o{ EPISODIC_MEMORY : "source_action_id"
    USERS ||--o{ EPISODIC_MEMORY : "created_by"
    PENDING_ACTIONS ||--o{ AUDIT_LOGS : "action_id"
    USERS ||--o{ AUDIT_LOGS : "actor_id"
    USERS ||--o{ AGENT_RUNS : "requested_by"
```

---

## 2. Core Tables & Constraints

### 2.1. `public.users`, `public.roles`, `public.user_roles` (RBAC)
- **`public.users`**:
  - `id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE`
  - `full_name varchar(100) NOT NULL`
  - `email varchar(150) UNIQUE NOT NULL`
  - `created_at timestamptz NOT NULL DEFAULT now()`
  - `updated_at timestamptz NOT NULL DEFAULT now()`
  - *Note:* Legacy `social_account` table from `docs/init.sql` is permanently removed.
- **`public.roles`**:
  - `code varchar(30) PRIMARY KEY` — seeded with `'owner'`, `'ops_manager'`, `'finance_staff'`, `'field_staff'`, `'user'` (5th role added in `0008_workspaces_invitations_and_user_role.sql`)
  - `description text NOT NULL`
- **`public.user_roles`**:
  - `user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE`
  - `role_code varchar(30) NOT NULL REFERENCES public.roles(code) ON DELETE RESTRICT`
  - `assigned_at timestamptz NOT NULL DEFAULT now()`
  - `PRIMARY KEY (user_id, role_code)`
- **Trigger `on_auth_user_created`**: Synchronizes `public.users` ONLY (never auto-assigns a role in the trigger). On `GET /api/v1/auth/me`, if a workspace already exists and the user has no `user_roles` row, backend provisions `'user'`; if no workspace exists yet, the first authenticated OAuth user creates the workspace via `create_initial_workspace(...)` and atomically becomes `'owner'`.
- **`public.workspaces` & `public.workspace_invitations` (Migration `0008`)**:
  - `public.workspaces`: single-business MVP row enforced via `singleton_key boolean NOT NULL DEFAULT true UNIQUE CHECK (singleton_key = true)`, storing `name`, `business_type`, `currency_code`, `created_by`. Existing financial tables do NOT add `workspace_id`.
  - `public.workspace_invitations`: email-based invitations (`workspace_id`, lowercase trimmed `email`, `role_code`, `status` in `PENDING | ACCEPTED | REVOKED | EXPIRED`, `invited_by`, `accepted_by`, `accepted_at`, `expires_at`), with partial unique index on `(workspace_id, lower(btrim(email))) WHERE status = 'PENDING'` and atomic RPCs `create_initial_workspace` + `accept_workspace_invitation` (`service_role` only).

### 2.2. `public.upload_batches` (Migration `0003`)
- `id uuid PRIMARY KEY DEFAULT gen_random_uuid()`
- `uploaded_by uuid NOT NULL REFERENCES public.users(id)`
- `source_file varchar(255) NOT NULL`
- `total_rows integer NOT NULL DEFAULT 0 CHECK (total_rows >= 0)`
- `cleaned_rows integer NOT NULL DEFAULT 0`
- `ambiguous_rows integer NOT NULL DEFAULT 0`
- `duplicate_rows integer NOT NULL DEFAULT 0`
- `failed_rows integer NOT NULL DEFAULT 0`
- `heal_retry_count smallint NOT NULL DEFAULT 0 CHECK (heal_retry_count BETWEEN 0 AND 3)`
- `status varchar(30) NOT NULL DEFAULT 'processing' CHECK (status IN ('processing', 'completed', 'needs_clarification', 'failed'))`
- `error_summary text`
- `created_at timestamptz NOT NULL DEFAULT now()`
- `completed_at timestamptz`

### 2.3. `public.transactions`
- `id uuid PRIMARY KEY DEFAULT gen_random_uuid()`
- `uploaded_by uuid NOT NULL REFERENCES public.users(id)`
- `upload_batch_id uuid NOT NULL REFERENCES public.upload_batches(id) ON DELETE CASCADE` (FK added in `0003`)
- `source_file varchar(255)`
- `row_number integer`
- `raw_data jsonb NOT NULL` (verbatim source row)
- `transaction_date date NULL`
- `transaction_type varchar(15) NULL CHECK (transaction_type IS NULL OR transaction_type IN ('income', 'expense'))`
- `category varchar(100) NULL`
- `description text NOT NULL DEFAULT ''`
- `raw_amount text` (e.g., `"Rp 1.250rb"`, `"1,2 jt"`)
- `amount numeric(15,2) NULL`
- `currency varchar(10) NOT NULL DEFAULT 'IDR'`
- `duplicate_of uuid NULL REFERENCES public.transactions(id)`
- `validation_status varchar(30) NOT NULL DEFAULT 'raw' CHECK (validation_status IN ('raw', 'cleaned', 'ambiguous', 'duplicate', 'verified', 'rejected'))`
- `cleaning_notes text`
- `created_at timestamptz NOT NULL DEFAULT now()`
- **Critical Integrity Constraint**:
  ```sql
  CHECK (
    validation_status IN ('raw', 'ambiguous', 'duplicate', 'rejected')
    OR (transaction_date IS NOT NULL AND transaction_type IS NOT NULL AND amount IS NOT NULL AND amount > 0)
  )
  ```
- **State Transitions**: `raw` -> `cleaned` | `ambiguous` | `duplicate`; `ambiguous` -> `cleaned` (via HITL clarification) | `rejected`; `cleaned` -> `verified` (upon atomic ledger posting) | `rejected`.

### 2.4. `public.ledger` (True Double-Entry, Immutable)
- `id uuid PRIMARY KEY DEFAULT gen_random_uuid()`
- `journal_id uuid NOT NULL`
- `line_no smallint NOT NULL`
- `transaction_id uuid NULL REFERENCES public.transactions(id)` (**NOT UNIQUE** — 1 transaction produces Debit & Credit lines)
- `entry_date date NOT NULL`
- `account_code varchar(20) NOT NULL` (e.g., `"1101"`, `"4101"`, `"5204"`)
- `account_name varchar(100) NOT NULL`
- `entry_type varchar(10) NOT NULL CHECK (entry_type IN ('debit', 'credit'))`
- `amount numeric(15,2) NOT NULL CHECK (amount > 0)`
- `category varchar(100) NOT NULL`
- `notes text`
- `approved_by uuid NOT NULL REFERENCES public.users(id)`
- `approved_at timestamptz NOT NULL DEFAULT now()`
- `UNIQUE (journal_id, line_no)`
- **Immutability Trigger (`0006`)**: `BEFORE UPDATE OR DELETE ON public.ledger` raises an exception; accounting corrections MUST be posted as new reversing journals via HITL approval.

### 2.5. `public.cashflow_insights`
- `id uuid PRIMARY KEY DEFAULT gen_random_uuid()`
- `period_label varchar(50) UNIQUE NOT NULL` (e.g., `'2026-12'`)
- `start_date date NOT NULL`
- `end_date date NOT NULL`
- `total_income numeric(15,2) NOT NULL DEFAULT 0`
- `total_expense numeric(15,2) NOT NULL DEFAULT 0`
- `net_profit numeric(15,2) NOT NULL DEFAULT 0`
- `growth_rate_pct numeric(8,2) NULL` (`NULL` when prior period is `0` or absent)
- `trend_status varchar(20) NOT NULL CHECK (trend_status IN ('growth', 'downturn', 'stable'))`
- `top_drivers jsonb NOT NULL DEFAULT '[]'`
- `causal_summary text NOT NULL`
- `generated_at timestamptz NOT NULL DEFAULT now()`

### 2.6. `public.pending_actions` (HITL Approval Queue)
- `id uuid PRIMARY KEY DEFAULT gen_random_uuid()`
- `run_id uuid NULL`
- `action_type varchar(50) NOT NULL CHECK (action_type IN ('approve_ledger', 'clarify_transaction', 'adjust_budget', 'policy_recommendation'))`
- `target_transaction_id uuid NULL REFERENCES public.transactions(id)`
- `payload jsonb NOT NULL`
- `reasoning text NOT NULL`
- `status varchar(30) NOT NULL DEFAULT 'WAITING_APPROVAL' CHECK (status IN ('WAITING_APPROVAL', 'EXECUTED', 'REJECTED'))`
- `requested_by_agent varchar(50) NOT NULL`
- `reviewed_by uuid NULL REFERENCES public.users(id)`
- `review_notes text NULL`
- `created_at timestamptz NOT NULL DEFAULT now()`
- `reviewed_at timestamptz NULL`
- **State Transitions**: `WAITING_APPROVAL` -> `EXECUTED` (via `approve_action`) | `REJECTED` (via `reject_action`). Terminal states cannot transition again.

### 2.7. `public.episodic_memory`
- `id uuid PRIMARY KEY DEFAULT gen_random_uuid()`
- `keyword varchar(100) NOT NULL`
- `assigned_category varchar(100) NOT NULL`
- `default_account_code varchar(20) NULL`
- `rule_description text`
- `source_action_id uuid NULL REFERENCES public.pending_actions(id)`
- `created_by uuid NOT NULL REFERENCES public.users(id)`
- `created_at timestamptz NOT NULL DEFAULT now()`
- **Unique Index**: `CREATE UNIQUE INDEX episodic_memory_keyword_lower_uidx ON public.episodic_memory (lower(trim(keyword)));`

### 2.8. `public.audit_logs` (Immutable Append-Only)
- `id uuid PRIMARY KEY DEFAULT gen_random_uuid()`
- `action_id uuid NULL REFERENCES public.pending_actions(id)`
- `actor_type varchar(20) NOT NULL CHECK (actor_type IN ('human', 'ai_agent'))`
- `actor_id uuid NULL REFERENCES public.users(id)`
- `agent_name varchar(50) NULL`
- `event_name varchar(100) NOT NULL` (e.g., `'ACTION_APPROVED'`, `'ACTION_REJECTED'`, `'SELF_HEALING_COMPLETED'`)
- `details jsonb NOT NULL DEFAULT '{}'`
- `created_at timestamptz NOT NULL DEFAULT now()`
- **Immutability Trigger (`0006`)**: `BEFORE UPDATE OR DELETE ON public.audit_logs` unconditionally raises `'audit_logs bersifat immutable (append-only)'`.

### 2.9. `public.agent_runs` (Migration `0005`)
- `id uuid PRIMARY KEY DEFAULT gen_random_uuid()`
- `requested_by uuid NOT NULL REFERENCES public.users(id)`
- `run_type varchar(30) NOT NULL CHECK (run_type IN ('upload_heal', 'diagnostic_plan', 'what_if'))`
- `instruction text NOT NULL`
- `status varchar(20) NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'completed', 'failed'))`
- `model_used varchar(80)`
- `used_fallback boolean NOT NULL DEFAULT false`
- `result_summary jsonb`
- `trace_events jsonb NOT NULL DEFAULT '[]'`
- `created_at timestamptz NOT NULL DEFAULT now()`
- `completed_at timestamptz`

---

## 3. Views, SQL Functions & Atomic RPCs

| Object | Migration | Purpose & Security |
| :--- | :---: | :--- |
| `public.current_user_roles()` / `public.has_any_role(text[])` | `0002` | `SECURITY DEFINER`, `SET search_path = public`; resolves roles for `auth.uid()` inside RLS policies. |
| `public.match_episodic_category(p_description text)` | `0003` | Case-insensitive substring/word lookup against `episodic_memory`, ordered by `length(keyword) DESC`. |
| `public.approve_action(p_action_id, p_reviewer_id, p_resolution)` | `0004` | Atomic RPC (`GRANT EXECUTE` to `service_role` ONLY): verifies `'owner'`/`'ops_manager'`, locks `pending_actions FOR UPDATE`, rejects non-`WAITING_APPROVAL` (`23505`), enforces `SUM(debit) == SUM(credit)` on `approve_ledger`, updates `transactions`/`episodic_memory`/`ledger`, sets `'EXECUTED'`, writes `audit_logs`. |
| `public.reject_action(p_action_id, p_reviewer_id, p_reason)` | `0004` | Atomic RPC (`GRANT EXECUTE` to `service_role` ONLY): verifies role, locks `FOR UPDATE`, sets `'REJECTED'`, writes `audit_logs`. |
| `public.v_monthly_category_totals` | `0005` | `WITH (security_invoker = true)` view aggregating `'cleaned'`/`'verified'` transactions by `YYYY-MM`, `transaction_type`, and `category` to keep RAM well under 512 MB. |

---

## 4. Row Level Security (RLS) Policy Matrix

All tables enable `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY`. Direct `INSERT`/`UPDATE`/`DELETE` from `authenticated` is blocked on all financial/governance tables (only `transactions` and `upload_batches` allow self-owned `INSERT` where `uploaded_by = auth.uid()`).

| Table / View | `owner` | `ops_manager` | `finance_staff` | `field_staff` | Writes |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `users`, `user_roles` | `SELECT` all | `SELECT` all | `SELECT` own | `SELECT` own | `service_role` / auth trigger |
| `roles` | `SELECT` | `SELECT` | `SELECT` | `SELECT` | `service_role` |
| `transactions`, `upload_batches` | `SELECT` all | `SELECT` all | `SELECT` all | `SELECT`/`INSERT` own only | Backend `service_role` (mutations) |
| `ledger`, `cashflow_insights`, `pending_actions`, `episodic_memory`, `audit_logs`, `agent_runs` | `SELECT` all | `SELECT` all | `SELECT` all | **Denied** | Backend `service_role` / Atomic RPCs only |

---

## 5. Migration Sequence (`backend/supabase/migrations/`)

1. `0001_init_perlica_schema.sql` — Core tables, RBAC seed, `on_auth_user_created` trigger, base indexes (replaces legacy `init.sql`).
2. `0002_rls_and_rbac_helpers.sql` — Helper functions (`current_user_roles`, `has_any_role`) and full RLS policies.
3. `0003_upload_batches_and_memory_lookup.sql` — `upload_batches` table + FK + RLS, `match_episodic_category`, duplicate detection composite index.
4. `0004_atomic_approval_functions.sql` — `approve_action` & `reject_action` PL/pgSQL RPCs with `REVOKE`/`GRANT` to `service_role`.
5. `0005_cashflow_summary_functions.sql` — `v_monthly_category_totals` (`security_invoker = true`), `agent_runs` table + RLS, `cashflow_insights(period_label)` index.
6. `0006_final_indexes_and_grants_audit.sql` — Append-only immutability triggers on `audit_logs` and `ledger`, remaining FK indexes.
