-- =============================================================================
-- PERLICA — Migration 0004: Atomic Approval RPCs & No Auto-Role on Signup
-- Depends on:
--   0001_init_perlica_schema.sql
--   0002_ai_providers.sql
--   0003_rls_and_rbac_helpers.sql
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Update auth.users signup trigger: sync public.users ONLY (NEVER auto-assign role)
--    New OAuth users start with zero rows in public.user_roles and see
--    "Your account is waiting for access" until an owner/admin assigns a role.
-- -----------------------------------------------------------------------------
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

  RETURN NEW;
END;
$$;

-- -----------------------------------------------------------------------------
-- 2. Atomic Approval & Rejection Functions (service_role EXECUTE only)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.approve_action(
  p_action_id uuid,
  p_reviewer_id uuid,
  p_resolution jsonb DEFAULT NULL
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_action public.pending_actions%ROWTYPE;
  v_journal_id uuid;
  v_total_debit numeric(15,2) := 0;
  v_total_credit numeric(15,2) := 0;
  v_line_count integer := 0;
  v_line jsonb;
  v_line_no smallint := 0;
  v_res jsonb;
  v_keyword text;
  v_category text;
  v_tx_type text;
BEGIN
  -- 1. Verify reviewer holds owner or ops_manager role
  IF NOT EXISTS (
    SELECT 1 FROM public.user_roles
    WHERE user_id = p_reviewer_id
      AND role_code IN ('owner', 'ops_manager')
  ) THEN
    RAISE EXCEPTION 'Forbidden: reviewer lacks owner or ops_manager role'
      USING ERRCODE = '42501';
  END IF;

  -- 2. Lock pending_actions row to prevent double-approval race conditions
  SELECT * INTO v_action
  FROM public.pending_actions
  WHERE id = p_action_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Pending action % not found', p_action_id
      USING ERRCODE = 'P0002';
  END IF;

  IF v_action.status <> 'WAITING_APPROVAL' THEN
    RAISE EXCEPTION 'Action already processed (current status: %)', v_action.status
      USING ERRCODE = '23505';
  END IF;

  -- 3. Execute payload atomically by action_type
  IF v_action.action_type = 'approve_ledger' THEN
    v_journal_id := gen_random_uuid();

    FOR v_line IN SELECT * FROM jsonb_array_elements(COALESCE(v_action.payload -> 'lines', '[]'::jsonb))
    LOOP
      v_line_count := v_line_count + 1;
      IF (v_line ->> 'amount')::numeric(15,2) <= 0 THEN
        RAISE EXCEPTION 'Unbalanced journal entry: line amount must be positive'
          USING ERRCODE = '22023';
      END IF;
      IF lower(v_line ->> 'entry_type') = 'debit' THEN
        v_total_debit := v_total_debit + (v_line ->> 'amount')::numeric(15,2);
      ELSIF lower(v_line ->> 'entry_type') = 'credit' THEN
        v_total_credit := v_total_credit + (v_line ->> 'amount')::numeric(15,2);
      ELSE
        RAISE EXCEPTION 'Unbalanced journal entry: invalid entry_type %', v_line ->> 'entry_type'
          USING ERRCODE = '22023';
      END IF;
    END LOOP;

    IF v_line_count < 2 OR v_total_debit <> v_total_credit THEN
      RAISE EXCEPTION 'Unbalanced journal entry: debit (%) <> credit (%)', v_total_debit, v_total_credit
        USING ERRCODE = '22023';
    END IF;

    FOR v_line IN SELECT * FROM jsonb_array_elements(v_action.payload -> 'lines')
    LOOP
      v_line_no := v_line_no + 1;
      INSERT INTO public.ledger (
        journal_id,
        line_no,
        transaction_id,
        entry_date,
        account_code,
        account_name,
        entry_type,
        amount,
        category,
        notes,
        approved_by,
        approved_at
      ) VALUES (
        v_journal_id,
        COALESCE((v_line ->> 'line_no')::smallint, v_line_no),
        v_action.target_transaction_id,
        (v_line ->> 'entry_date')::date,
        COALESCE(NULLIF(trim(v_line ->> 'account_code'), ''), '1101'),
        COALESCE(NULLIF(trim(v_line ->> 'account_name'), ''), 'Kas Operasional'),
        lower(v_line ->> 'entry_type'),
        (v_line ->> 'amount')::numeric(15,2),
        COALESCE(NULLIF(trim(v_line ->> 'category'), ''), 'Uncategorized'),
        v_line ->> 'notes',
        p_reviewer_id,
        now()
      );
    END LOOP;

    IF v_action.target_transaction_id IS NOT NULL THEN
      UPDATE public.transactions
      SET validation_status = 'verified'
      WHERE id = v_action.target_transaction_id;
    END IF;

  ELSIF v_action.action_type = 'clarify_transaction' THEN
    v_res := COALESCE(p_resolution, v_action.payload);
    v_category := NULLIF(trim(v_res ->> 'assigned_category'), '');
    v_tx_type := NULLIF(lower(trim(v_res ->> 'transaction_type')), '');
    v_keyword := NULLIF(trim(v_res ->> 'keyword'), '');

    IF v_action.target_transaction_id IS NOT NULL AND v_category IS NOT NULL THEN
      UPDATE public.transactions
      SET
        category = v_category,
        transaction_type = COALESCE(v_tx_type, transaction_type),
        validation_status = CASE
          WHEN transaction_date IS NOT NULL
            AND COALESCE(v_tx_type, transaction_type) IN ('income', 'expense')
            AND amount IS NOT NULL AND amount > 0
          THEN 'cleaned'
          ELSE validation_status
        END
      WHERE id = v_action.target_transaction_id;
    END IF;

    IF COALESCE((v_res ->> 'save_to_memory')::boolean, false)
       AND v_keyword IS NOT NULL
       AND v_category IS NOT NULL THEN
      INSERT INTO public.episodic_memory (
        keyword,
        assigned_category,
        rule_description,
        source_action_id,
        created_by
      ) VALUES (
        v_keyword,
        v_category,
        v_res ->> 'rule_description',
        p_action_id,
        p_reviewer_id
      )
      ON CONFLICT ((lower(trim(keyword)))) DO UPDATE SET
        assigned_category = EXCLUDED.assigned_category,
        rule_description = COALESCE(EXCLUDED.rule_description, public.episodic_memory.rule_description),
        source_action_id = p_action_id,
        created_by = p_reviewer_id;
    END IF;
  END IF;

  -- 4. Transition pending_actions status to EXECUTED
  UPDATE public.pending_actions
  SET
    status = 'EXECUTED',
    reviewed_by = p_reviewer_id,
    reviewed_at = now()
  WHERE id = p_action_id;

  -- 5. Record immutable human approval entry in audit_logs (exact schema columns)
  INSERT INTO public.audit_logs (
    action_id,
    actor_type,
    actor_id,
    agent_name,
    event_name,
    details
  ) VALUES (
    p_action_id,
    'human',
    p_reviewer_id,
    NULL,
    'ACTION_APPROVED',
    jsonb_build_object(
      'action_type', v_action.action_type,
      'journal_id', v_journal_id,
      'total_debit', v_total_debit,
      'total_credit', v_total_credit
    )
  );

  RETURN jsonb_build_object(
    'action_id', p_action_id,
    'action_type', v_action.action_type,
    'status', 'EXECUTED',
    'journal_id', v_journal_id
  );
END;
$$;

CREATE OR REPLACE FUNCTION public.reject_action(
  p_action_id uuid,
  p_reviewer_id uuid,
  p_reason text DEFAULT NULL
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_action public.pending_actions%ROWTYPE;
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM public.user_roles
    WHERE user_id = p_reviewer_id
      AND role_code IN ('owner', 'ops_manager')
  ) THEN
    RAISE EXCEPTION 'Forbidden: reviewer lacks owner or ops_manager role'
      USING ERRCODE = '42501';
  END IF;

  SELECT * INTO v_action
  FROM public.pending_actions
  WHERE id = p_action_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Pending action % not found', p_action_id
      USING ERRCODE = 'P0002';
  END IF;

  IF v_action.status <> 'WAITING_APPROVAL' THEN
    RAISE EXCEPTION 'Action already processed (current status: %)', v_action.status
      USING ERRCODE = '23505';
  END IF;

  UPDATE public.pending_actions
  SET
    status = 'REJECTED',
    reviewed_by = p_reviewer_id,
    review_notes = p_reason,
    reviewed_at = now()
  WHERE id = p_action_id;

  INSERT INTO public.audit_logs (
    action_id,
    actor_type,
    actor_id,
    agent_name,
    event_name,
    details
  ) VALUES (
    p_action_id,
    'human',
    p_reviewer_id,
    NULL,
    'ACTION_REJECTED',
    jsonb_build_object(
      'action_type', v_action.action_type,
      'reason', p_reason
    )
  );

  RETURN jsonb_build_object(
    'action_id', p_action_id,
    'action_type', v_action.action_type,
    'status', 'REJECTED'
  );
END;
$$;

REVOKE ALL ON FUNCTION public.approve_action(uuid, uuid, jsonb) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.reject_action(uuid, uuid, text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.approve_action(uuid, uuid, jsonb) TO service_role;
GRANT EXECUTE ON FUNCTION public.reject_action(uuid, uuid, text) TO service_role;
