-- =============================================================================
-- PERLICA — Migration 0001: Core PostgreSQL 15+ Schema & RBAC
-- Compatible with Supabase Cloud (built-in auth.users) and local Postgres (00_supabase_shim.sql).
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Identity & RBAC (linked to Supabase auth.users; no social_account table)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.users (
  id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  full_name varchar(100) NOT NULL,
  email varchar(150) NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.roles (
  code varchar(30) PRIMARY KEY,
  description text NOT NULL
);

CREATE TABLE IF NOT EXISTS public.user_roles (
  user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  role_code varchar(30) NOT NULL REFERENCES public.roles(code) ON DELETE RESTRICT,
  assigned_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, role_code)
);

-- Seed the 4 standard PERLICA roles
INSERT INTO public.roles (code, description) VALUES
  ('owner', 'Business Owner: full access to analytics, ledger, audit logs, and approve/reject authorization.'),
  ('ops_manager', 'Operations Manager: transaction upload, ambiguous row clarification, analytics, and approve/reject authorization.'),
  ('finance_staff', 'Finance Staff: transaction upload and read access to ledger, cashflow insights, and audit logs (no approve/reject rights).'),
  ('field_staff', 'Field Staff: field transaction upload and status tracking for own uploads only.')
ON CONFLICT (code) DO UPDATE SET description = EXCLUDED.description;

-- Trigger to maintain updated_at on public.users
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_users_set_updated_at ON public.users;
CREATE TRIGGER trg_users_set_updated_at
  BEFORE UPDATE ON public.users
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

-- Trigger to automatically sync auth.users -> public.users with default role 'field_staff'
CREATE OR REPLACE FUNCTION public.handle_new_auth_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_full_name varchar(100);
  v_email varchar(150);
BEGIN
  v_email := COALESCE(NEW.email, NEW.id::text || '@unknown.local');
  v_full_name := LEFT(
    COALESCE(
      NULLIF(trim(NEW.raw_user_meta_data ->> 'full_name'), ''),
      NULLIF(trim(NEW.raw_user_meta_data ->> 'name'), ''),
      NULLIF(split_part(v_email, '@', 1), ''),
      'PERLICA User'
    ),
    100
  );

  INSERT INTO public.users (id, full_name, email)
  VALUES (NEW.id, v_full_name, LEFT(v_email, 150))
  ON CONFLICT (id) DO UPDATE SET
    full_name = CASE
      WHEN trim(public.users.full_name) = '' THEN EXCLUDED.full_name
      ELSE public.users.full_name
    END,
    email = EXCLUDED.email,
    updated_at = now();

  INSERT INTO public.user_roles (user_id, role_code)
  VALUES (NEW.id, 'field_staff')
  ON CONFLICT (user_id, role_code) DO NOTHING;

  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW
  EXECUTE FUNCTION public.handle_new_auth_user();

-- -----------------------------------------------------------------------------
-- 2. Field Transactions (supports incomplete/raw and ambiguous rows before self-healing)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.transactions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  uploaded_by uuid REFERENCES public.users(id) ON DELETE SET NULL,
  upload_batch_id uuid NOT NULL,
  source_file varchar(255),
  row_number integer CHECK (row_number IS NULL OR row_number > 0),
  raw_data jsonb NOT NULL,
  transaction_date date,
  transaction_type varchar(15) CHECK (transaction_type IS NULL OR transaction_type IN ('income', 'expense')),
  category varchar(100),
  description text NOT NULL DEFAULT '',
  raw_amount text,
  amount numeric(15,2) CHECK (amount IS NULL OR amount > 0),
  currency varchar(10) NOT NULL DEFAULT 'IDR',
  duplicate_of uuid REFERENCES public.transactions(id) ON DELETE SET NULL,
  validation_status varchar(30) NOT NULL DEFAULT 'raw'
    CHECK (validation_status IN ('raw', 'cleaned', 'ambiguous', 'duplicate', 'verified', 'rejected')),
  cleaning_notes text,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT transactions_clean_fields_chk CHECK (
    validation_status IN ('raw', 'ambiguous', 'duplicate', 'rejected')
    OR (
      transaction_date IS NOT NULL
      AND transaction_type IN ('income', 'expense')
      AND amount IS NOT NULL
      AND amount > 0
    )
  )
);

-- -----------------------------------------------------------------------------
-- 3. General Ledger (Double-Entry Bookkeeping: one transaction can have multiple lines)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.ledger (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  journal_id uuid NOT NULL,
  line_no smallint NOT NULL CHECK (line_no > 0),
  transaction_id uuid REFERENCES public.transactions(id) ON DELETE SET NULL,
  entry_date date NOT NULL,
  account_code varchar(20) NOT NULL,
  account_name varchar(100) NOT NULL,
  entry_type varchar(10) NOT NULL CHECK (entry_type IN ('debit', 'credit')),
  amount numeric(15,2) NOT NULL CHECK (amount > 0),
  category varchar(100) NOT NULL,
  notes text,
  approved_by uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  approved_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ledger_journal_line_uidx UNIQUE (journal_id, line_no)
);

-- -----------------------------------------------------------------------------
-- 4. Cashflow Insights (Growth / Downturn & Causal Diagnostics)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.cashflow_insights (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  period_label varchar(50) NOT NULL UNIQUE,
  start_date date NOT NULL,
  end_date date NOT NULL,
  total_income numeric(15,2) NOT NULL DEFAULT 0,
  total_expense numeric(15,2) NOT NULL DEFAULT 0,
  net_profit numeric(15,2) NOT NULL DEFAULT 0,
  growth_rate_pct numeric(8,2),
  trend_status varchar(20) NOT NULL CHECK (trend_status IN ('growth', 'downturn', 'stable')),
  top_drivers jsonb NOT NULL DEFAULT '[]'::jsonb,
  causal_summary text NOT NULL,
  generated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT cashflow_insights_period_range_chk CHECK (end_date >= start_date)
);

-- -----------------------------------------------------------------------------
-- 5. Pending Actions Queue (Human-in-the-Loop Approval Gate)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.pending_actions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id uuid,
  action_type varchar(50) NOT NULL
    CHECK (action_type IN ('approve_ledger', 'clarify_transaction', 'adjust_budget', 'policy_recommendation')),
  target_transaction_id uuid REFERENCES public.transactions(id) ON DELETE SET NULL,
  payload jsonb NOT NULL,
  reasoning text NOT NULL,
  status varchar(30) NOT NULL DEFAULT 'WAITING_APPROVAL'
    CHECK (status IN ('WAITING_APPROVAL', 'EXECUTED', 'REJECTED')),
  requested_by_agent varchar(50) NOT NULL,
  reviewed_by uuid REFERENCES public.users(id) ON DELETE SET NULL,
  review_notes text,
  created_at timestamptz NOT NULL DEFAULT now(),
  reviewed_at timestamptz
);

-- -----------------------------------------------------------------------------
-- 6. Episodic Memory (Keyword -> Category Rules, Case-Insensitive Unique)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.episodic_memory (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  keyword varchar(100) NOT NULL,
  assigned_category varchar(100) NOT NULL,
  default_account_code varchar(20),
  rule_description text,
  source_action_id uuid REFERENCES public.pending_actions(id) ON DELETE SET NULL,
  created_by uuid REFERENCES public.users(id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS episodic_memory_keyword_lower_uidx
  ON public.episodic_memory (lower(trim(keyword)));

-- -----------------------------------------------------------------------------
-- 7. Governance Audit Logs (Immutable Audit Trail)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.audit_logs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  action_id uuid REFERENCES public.pending_actions(id) ON DELETE SET NULL,
  actor_type varchar(20) NOT NULL CHECK (actor_type IN ('human', 'ai_agent')),
  actor_id uuid REFERENCES public.users(id) ON DELETE SET NULL,
  agent_name varchar(50),
  event_name varchar(100) NOT NULL,
  details jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT audit_logs_actor_consistency_chk CHECK (
    (actor_type = 'human' AND actor_id IS NOT NULL)
    OR (actor_type = 'ai_agent' AND agent_name IS NOT NULL)
  )
);

-- -----------------------------------------------------------------------------
-- 8. Core Query Indexes
-- -----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_user_roles_role_code
  ON public.user_roles (role_code);

CREATE INDEX IF NOT EXISTS idx_transactions_batch_status
  ON public.transactions (upload_batch_id, validation_status);

CREATE INDEX IF NOT EXISTS idx_transactions_date
  ON public.transactions (transaction_date);

CREATE INDEX IF NOT EXISTS idx_transactions_uploaded_by
  ON public.transactions (uploaded_by);

CREATE INDEX IF NOT EXISTS idx_ledger_entry_date
  ON public.ledger (entry_date);

CREATE INDEX IF NOT EXISTS idx_ledger_journal_id
  ON public.ledger (journal_id);

CREATE INDEX IF NOT EXISTS idx_ledger_transaction_id
  ON public.ledger (transaction_id);

CREATE INDEX IF NOT EXISTS idx_pending_actions_status_created
  ON public.pending_actions (status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at
  ON public.audit_logs (created_at DESC);

-- -----------------------------------------------------------------------------
-- 9. Schema Documentation Comments (Standard PostgreSQL)
-- -----------------------------------------------------------------------------
COMMENT ON TABLE public.users IS 'PERLICA user profiles synchronized with Supabase auth.users.';
COMMENT ON TABLE public.roles IS 'PERLICA RBAC role catalog (owner, ops_manager, finance_staff, field_staff).';
COMMENT ON TABLE public.user_roles IS 'Many-to-many mapping between users and RBAC roles.';
COMMENT ON TABLE public.transactions IS 'Raw field transaction rows and cleaned outputs from the Data Engineer Agent.';
COMMENT ON COLUMN public.transactions.raw_data IS 'Unmodified raw CSV/Excel row payload stored prior to self-healing.';
COMMENT ON COLUMN public.transactions.raw_amount IS 'Original messy currency string prior to numeric(15,2) normalization.';
COMMENT ON COLUMN public.transactions.validation_status IS 'Row lifecycle status: raw | cleaned | ambiguous | duplicate | verified | rejected.';
COMMENT ON COLUMN public.transactions.cleaning_notes IS 'Normalization notes or ambiguity reasons recorded by the Data Engineer Agent.';
COMMENT ON TABLE public.ledger IS 'Double-entry accounting ledger; each journal_id must satisfy total debit = total credit.';
COMMENT ON COLUMN public.ledger.journal_id IS 'Groups balanced debit and credit lines belonging to the same accounting journal entry.';
COMMENT ON TABLE public.cashflow_insights IS 'Periodic cashflow summaries, growth/downturn rates, and causal diagnostics from the Economist Agent.';
COMMENT ON TABLE public.pending_actions IS 'Human-in-the-Loop approval queue (WAITING_APPROVAL) gating permanent ledger or policy changes.';
COMMENT ON TABLE public.episodic_memory IS 'Human-confirmed keyword-to-category mapping rules (case-insensitive unique per keyword).';
COMMENT ON TABLE public.audit_logs IS 'Chronological governance audit trail of AI agent actions and human authorizations.';
