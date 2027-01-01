-- =============================================================================
-- PERLICA — Migration 0003: Row Level Security (RLS) & RBAC Helper Functions
-- Enforces strict role-based isolation across all core tables.
-- Note: public.ai_providers RLS is already configured in 0002_ai_providers.sql.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. RBAC Helper Functions (SECURITY DEFINER with locked search_path)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.current_user_roles()
RETURNS text[]
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT COALESCE(array_agg(ur.role_code ORDER BY ur.role_code), ARRAY[]::text[])
  FROM public.user_roles ur
  WHERE ur.user_id = auth.uid();
$$;

CREATE OR REPLACE FUNCTION public.has_any_role(allowed text[])
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.user_roles ur
    WHERE ur.user_id = auth.uid()
      AND ur.role_code = ANY(allowed)
  );
$$;

REVOKE ALL ON FUNCTION public.current_user_roles() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.current_user_roles() TO authenticated, service_role;

REVOKE ALL ON FUNCTION public.has_any_role(text[]) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.has_any_role(text[]) TO authenticated, service_role;

COMMENT ON FUNCTION public.current_user_roles() IS
  'Returns all RBAC role codes assigned to the authenticated user (auth.uid()).';
COMMENT ON FUNCTION public.has_any_role(text[]) IS
  'Returns true when auth.uid() holds at least one role in the provided array.';

-- -----------------------------------------------------------------------------
-- 2. Enable & Force Row Level Security + Baseline Privilege Hardening
-- -----------------------------------------------------------------------------
-- Note: user_roles keeps ENABLE ROW LEVEL SECURITY without FORCE on the table
-- owner so SECURITY DEFINER helpers (current_user_roles / has_any_role) never
-- self-recurse under non-superuser table owners on Supabase Cloud.
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users FORCE ROW LEVEL SECURITY;

ALTER TABLE public.roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.roles FORCE ROW LEVEL SECURITY;

ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transactions FORCE ROW LEVEL SECURITY;

ALTER TABLE public.ledger ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ledger FORCE ROW LEVEL SECURITY;

ALTER TABLE public.cashflow_insights ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cashflow_insights FORCE ROW LEVEL SECURITY;

ALTER TABLE public.pending_actions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pending_actions FORCE ROW LEVEL SECURITY;

ALTER TABLE public.episodic_memory ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.episodic_memory FORCE ROW LEVEL SECURITY;

ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs FORCE ROW LEVEL SECURITY;

-- Revoke broad defaults from anon and authenticated; grant explicit least-privilege access
REVOKE ALL ON TABLE
  public.users,
  public.roles,
  public.user_roles,
  public.transactions,
  public.ledger,
  public.cashflow_insights,
  public.pending_actions,
  public.episodic_memory,
  public.audit_logs
FROM anon, authenticated;

GRANT SELECT ON TABLE
  public.users,
  public.roles,
  public.user_roles,
  public.ledger,
  public.cashflow_insights,
  public.pending_actions,
  public.episodic_memory,
  public.audit_logs
TO authenticated;

GRANT SELECT, INSERT ON TABLE public.transactions TO authenticated;

GRANT ALL ON TABLE
  public.users,
  public.roles,
  public.user_roles,
  public.transactions,
  public.ledger,
  public.cashflow_insights,
  public.pending_actions,
  public.episodic_memory,
  public.audit_logs
TO service_role;

-- -----------------------------------------------------------------------------
-- 3. Identity & RBAC Policies (users, roles, user_roles)
-- -----------------------------------------------------------------------------
DROP POLICY IF EXISTS users_select_self_or_managers ON public.users;
CREATE POLICY users_select_self_or_managers
  ON public.users
  FOR SELECT
  TO authenticated
  USING (
    id = auth.uid()
    OR public.has_any_role(ARRAY['owner', 'ops_manager'])
  );

DROP POLICY IF EXISTS roles_select_authenticated ON public.roles;
CREATE POLICY roles_select_authenticated
  ON public.roles
  FOR SELECT
  TO authenticated
  USING (true);

DROP POLICY IF EXISTS user_roles_select_self_or_managers ON public.user_roles;
CREATE POLICY user_roles_select_self_or_managers
  ON public.user_roles
  FOR SELECT
  TO authenticated
  USING (
    user_id = auth.uid()
    OR public.has_any_role(ARRAY['owner', 'ops_manager'])
  );

-- -----------------------------------------------------------------------------
-- 4. Field Transactions Policies (transactions)
--    - INSERT: all 4 roles may insert rows only as themselves (uploaded_by = auth.uid())
--    - SELECT: owner/ops_manager/finance_staff read all; field_staff reads own rows only
--    - UPDATE/DELETE: blocked for authenticated (backend service_role only)
-- -----------------------------------------------------------------------------
DROP POLICY IF EXISTS transactions_insert_own ON public.transactions;
CREATE POLICY transactions_insert_own
  ON public.transactions
  FOR INSERT
  TO authenticated
  WITH CHECK (
    uploaded_by = auth.uid()
    AND public.has_any_role(ARRAY['owner', 'ops_manager', 'finance_staff', 'field_staff'])
  );

DROP POLICY IF EXISTS transactions_select_by_role ON public.transactions;
CREATE POLICY transactions_select_by_role
  ON public.transactions
  FOR SELECT
  TO authenticated
  USING (
    public.has_any_role(ARRAY['owner', 'ops_manager', 'finance_staff'])
    OR (
      public.has_any_role(ARRAY['field_staff'])
      AND uploaded_by = auth.uid()
    )
  );

-- -----------------------------------------------------------------------------
-- 5. Financial & Governance Policies
--    (ledger, cashflow_insights, pending_actions, episodic_memory, audit_logs)
--    - SELECT: restricted to owner, ops_manager, finance_staff (field_staff denied)
--    - INSERT/UPDATE/DELETE: blocked for authenticated (service_role / atomic RPC only)
-- -----------------------------------------------------------------------------
DROP POLICY IF EXISTS ledger_select_authorized ON public.ledger;
CREATE POLICY ledger_select_authorized
  ON public.ledger
  FOR SELECT
  TO authenticated
  USING (public.has_any_role(ARRAY['owner', 'ops_manager', 'finance_staff']));

DROP POLICY IF EXISTS cashflow_insights_select_authorized ON public.cashflow_insights;
CREATE POLICY cashflow_insights_select_authorized
  ON public.cashflow_insights
  FOR SELECT
  TO authenticated
  USING (public.has_any_role(ARRAY['owner', 'ops_manager', 'finance_staff']));

DROP POLICY IF EXISTS pending_actions_select_authorized ON public.pending_actions;
CREATE POLICY pending_actions_select_authorized
  ON public.pending_actions
  FOR SELECT
  TO authenticated
  USING (public.has_any_role(ARRAY['owner', 'ops_manager', 'finance_staff']));

DROP POLICY IF EXISTS episodic_memory_select_authorized ON public.episodic_memory;
CREATE POLICY episodic_memory_select_authorized
  ON public.episodic_memory
  FOR SELECT
  TO authenticated
  USING (public.has_any_role(ARRAY['owner', 'ops_manager', 'finance_staff']));

DROP POLICY IF EXISTS audit_logs_select_authorized ON public.audit_logs;
CREATE POLICY audit_logs_select_authorized
  ON public.audit_logs
  FOR SELECT
  TO authenticated
  USING (public.has_any_role(ARRAY['owner', 'ops_manager', 'finance_staff']));
