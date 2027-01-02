  -- =============================================================================
  -- PERLICA — Migration 0007: Immutable Audit & Ledger Triggers + FK Index Audit
  -- Enforces append-only governance on public.audit_logs and public.ledger.
  -- Accounting corrections must occur via new reversing journal entries through HITL.
  -- Note: (transaction_date, amount) deduplication index is already created by
  -- 0004_upload_batches_and_memory_lookup.sql (idx_transactions_dedup_lookup).
  -- =============================================================================

  -- 1. Append-only protection trigger for public.audit_logs
  CREATE OR REPLACE FUNCTION public.prevent_audit_log_mutation()
  RETURNS trigger
  LANGUAGE plpgsql
  AS $$
  BEGIN
    RAISE EXCEPTION 'public.audit_logs is immutable (append-only); UPDATE and DELETE are forbidden'
      USING ERRCODE = '42501';
  END;
  $$;

  DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON public.audit_logs;
  CREATE TRIGGER trg_audit_logs_immutable
    BEFORE UPDATE OR DELETE ON public.audit_logs
    FOR EACH ROW
    EXECUTE FUNCTION public.prevent_audit_log_mutation();

  -- 2. Append-only protection trigger for public.ledger
  CREATE OR REPLACE FUNCTION public.prevent_ledger_mutation()
  RETURNS trigger
  LANGUAGE plpgsql
  AS $$
  BEGIN
    RAISE EXCEPTION 'public.ledger is immutable once approved; post a reversing journal via pending_actions'
      USING ERRCODE = '42501';
  END;
  $$;

  DROP TRIGGER IF EXISTS trg_ledger_immutable ON public.ledger;
  CREATE TRIGGER trg_ledger_immutable
    BEFORE UPDATE OR DELETE ON public.ledger
    FOR EACH ROW
    EXECUTE FUNCTION public.prevent_ledger_mutation();

  -- 3. Supporting FK & query indexes for Supabase Free Tier performance
  CREATE INDEX IF NOT EXISTS idx_pending_actions_target_tx
    ON public.pending_actions (target_transaction_id);

  CREATE INDEX IF NOT EXISTS idx_pending_actions_reviewed_by
    ON public.pending_actions (reviewed_by);

  CREATE INDEX IF NOT EXISTS idx_audit_logs_action_id
    ON public.audit_logs (action_id);
