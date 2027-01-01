-- =============================================================================
-- PERLICA — Migration 0005: Cashflow Summary View & Agent Runs Trace Table
-- Keeps Render 512 MB RAM usage low by aggregating monthly category totals in Postgres
-- and persists Glass-Box SSE trace events across container restarts.
-- =============================================================================

-- 1. Monthly category aggregation view (security_invoker = true enforces caller RLS)
CREATE OR REPLACE VIEW public.v_monthly_category_totals
WITH (security_invoker = true) AS
SELECT
  to_char(transaction_date, 'YYYY-MM') AS period_label,
  transaction_type,
  COALESCE(NULLIF(trim(category), ''), 'Uncategorized') AS category,
  COUNT(*)::integer AS tx_count,
  SUM(amount)::numeric(15,2) AS total_amount,
  MIN(transaction_date) AS min_date,
  MAX(transaction_date) AS max_date
FROM public.transactions
WHERE validation_status IN ('cleaned', 'verified')
  AND transaction_date IS NOT NULL
  AND transaction_type IN ('income', 'expense')
  AND amount IS NOT NULL
GROUP BY 1, 2, 3;

GRANT SELECT ON public.v_monthly_category_totals TO authenticated, service_role;

-- 2. Durable Agent Runs & Glass-Box Trace table
CREATE TABLE IF NOT EXISTS public.agent_runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  requested_by uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  run_type varchar(30) NOT NULL CHECK (run_type IN ('upload_heal', 'diagnostic_plan', 'what_if')),
  instruction text NOT NULL DEFAULT '',
  status varchar(20) NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'completed', 'failed')),
  model_used varchar(80),
  used_fallback boolean NOT NULL DEFAULT false,
  result_summary jsonb,
  trace_events jsonb NOT NULL DEFAULT '[]'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz
);

CREATE INDEX IF NOT EXISTS idx_agent_runs_requested_by_created
  ON public.agent_runs (requested_by, created_at DESC);

ALTER TABLE public.agent_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_runs FORCE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.agent_runs FROM anon, authenticated;
GRANT SELECT ON TABLE public.agent_runs TO authenticated;
GRANT ALL ON TABLE public.agent_runs TO service_role;

DROP POLICY IF EXISTS agent_runs_select_authorized ON public.agent_runs;
CREATE POLICY agent_runs_select_authorized
  ON public.agent_runs
  FOR SELECT
  TO authenticated
  USING (
    requested_by = auth.uid()
    OR public.has_any_role(ARRAY['owner', 'ops_manager', 'finance_staff'])
  );
