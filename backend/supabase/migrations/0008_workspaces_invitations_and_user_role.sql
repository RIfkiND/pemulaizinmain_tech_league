-- =============================================================================
-- PERLICA — Migration 0008: Single-Workspace Onboarding, Email Invitations &
-- Default Least-Privilege 'user' Role
-- Depends on: 0001..0007
-- Note: Existing financial tables remain single-business MVP (no workspace_id).
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Seed 5th Least-Privilege Role ('user') in public.roles
-- -----------------------------------------------------------------------------
INSERT INTO public.roles (code, description)
VALUES (
  'user',
  'Authenticated User: basic access, pending workspace invitation or role upgrade'
)
ON CONFLICT (code) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 2. Single-Business Workspaces Table (concurrency-safe singleton_key = TRUE)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.workspaces (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  singleton_key boolean NOT NULL DEFAULT true UNIQUE CHECK (singleton_key = true),
  name text NOT NULL CHECK (btrim(name) <> ''),
  business_type text,
  currency_code varchar(10) NOT NULL DEFAULT 'IDR',
  created_by uuid NOT NULL REFERENCES public.users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION public.set_workspaces_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_workspaces_updated_at ON public.workspaces;
CREATE TRIGGER trg_workspaces_updated_at
  BEFORE UPDATE ON public.workspaces
  FOR EACH ROW
  EXECUTE FUNCTION public.set_workspaces_updated_at();

COMMENT ON TABLE public.workspaces IS
  'Single-business MVP workspace metadata; singleton_key guarantees only one workspace row exists.';

-- -----------------------------------------------------------------------------
-- 3. Email-Based Workspace Invitations Table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.workspace_invitations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id uuid NOT NULL REFERENCES public.workspaces(id) ON DELETE CASCADE,
  email text NOT NULL CHECK (btrim(email) <> ''),
  role_code varchar(30) NOT NULL REFERENCES public.roles(code),
  status text NOT NULL DEFAULT 'PENDING'
    CHECK (status IN ('PENDING', 'ACCEPTED', 'REVOKED', 'EXPIRED')),
  invited_by uuid NOT NULL REFERENCES public.users(id),
  accepted_by uuid REFERENCES public.users(id),
  accepted_at timestamptz,
  expires_at timestamptz NOT NULL DEFAULT (now() + interval '7 days'),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_workspace_invitations_pending_email
  ON public.workspace_invitations (workspace_id, lower(btrim(email)))
  WHERE status = 'PENDING';

CREATE INDEX IF NOT EXISTS idx_workspace_invitations_email_status
  ON public.workspace_invitations (lower(btrim(email)), status);

CREATE OR REPLACE FUNCTION public.set_workspace_invitations_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_workspace_invitations_updated_at ON public.workspace_invitations;
CREATE TRIGGER trg_workspace_invitations_updated_at
  BEFORE UPDATE ON public.workspace_invitations
  FOR EACH ROW
  EXECUTE FUNCTION public.set_workspace_invitations_updated_at();

COMMENT ON TABLE public.workspace_invitations IS
  'Email-based invitations granting a PERLICA RBAC role upon acceptance by a verified OAuth user.';

-- -----------------------------------------------------------------------------
-- 4. Atomic Workspace Creation & Invitation Acceptance RPCs (service_role only)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.create_initial_workspace(
  p_user_id uuid,
  p_name text,
  p_business_type text DEFAULT NULL,
  p_currency_code varchar DEFAULT 'IDR'
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_workspace public.workspaces%ROWTYPE;
  v_clean_name text := btrim(COALESCE(p_name, ''));
  v_clean_currency varchar(10) := COALESCE(NULLIF(upper(btrim(p_currency_code)), ''), 'IDR');
BEGIN
  IF v_clean_name = '' THEN
    RAISE EXCEPTION 'Workspace name must not be blank'
      USING ERRCODE = '22023';
  END IF;

  -- Insert single workspace row; unique singleton_key prevents race-condition duplicates
  INSERT INTO public.workspaces (
    singleton_key,
    name,
    business_type,
    currency_code,
    created_by
  ) VALUES (
    true,
    v_clean_name,
    NULLIF(btrim(COALESCE(p_business_type, '')), ''),
    v_clean_currency,
    p_user_id
  )
  RETURNING * INTO v_workspace;

  -- Replace any prior role rows for p_user_id so the creator cleanly holds 'owner'
  DELETE FROM public.user_roles WHERE user_id = p_user_id;
  INSERT INTO public.user_roles (user_id, role_code)
  VALUES (p_user_id, 'owner');

  INSERT INTO public.audit_logs (
    action_id,
    actor_type,
    actor_id,
    agent_name,
    event_name,
    details
  ) VALUES (
    NULL,
    'human',
    p_user_id,
    NULL,
    'WORKSPACE_CREATED',
    jsonb_build_object(
      'workspace_id', v_workspace.id,
      'name', v_workspace.name,
      'business_type', v_workspace.business_type,
      'currency_code', v_workspace.currency_code
    )
  );

  RETURN jsonb_build_object(
    'id', v_workspace.id,
    'name', v_workspace.name,
    'business_type', v_workspace.business_type,
    'currency_code', v_workspace.currency_code,
    'created_by', v_workspace.created_by,
    'created_at', v_workspace.created_at,
    'updated_at', v_workspace.updated_at,
    'role', 'owner'
  );
EXCEPTION
  WHEN unique_violation THEN
    RAISE EXCEPTION 'Workspace already exists'
      USING ERRCODE = '23505';
END;
$$;

CREATE OR REPLACE FUNCTION public.accept_workspace_invitation(
  p_invitation_id uuid,
  p_user_id uuid,
  p_user_email text
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_invite public.workspace_invitations%ROWTYPE;
  v_workspace public.workspaces%ROWTYPE;
  v_clean_email text := lower(btrim(COALESCE(p_user_email, '')));
  v_is_owner boolean := false;
BEGIN
  IF v_clean_email = '' THEN
    RAISE EXCEPTION 'Verified user email is required to accept an invitation'
      USING ERRCODE = '22023';
  END IF;

  SELECT * INTO v_invite
  FROM public.workspace_invitations
  WHERE id = p_invitation_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Workspace invitation % not found', p_invitation_id
      USING ERRCODE = 'P0002';
  END IF;

  IF v_invite.status <> 'PENDING' THEN
    RAISE EXCEPTION 'Invitation is no longer pending (current status: %)', v_invite.status
      USING ERRCODE = '23505';
  END IF;

  IF v_invite.expires_at <= now() THEN
    UPDATE public.workspace_invitations
    SET status = 'EXPIRED'
    WHERE id = v_invite.id;
    RAISE EXCEPTION 'Invitation has expired'
      USING ERRCODE = '22023';
  END IF;

  IF lower(btrim(v_invite.email)) <> v_clean_email THEN
    RAISE EXCEPTION 'Invitation email does not match authenticated user'
      USING ERRCODE = '42501';
  END IF;

  SELECT EXISTS (
    SELECT 1 FROM public.user_roles
    WHERE user_id = p_user_id AND role_code = 'owner'
  ) INTO v_is_owner;

  IF v_is_owner AND v_invite.role_code <> 'owner' THEN
    RAISE EXCEPTION 'Cannot downgrade an existing owner via invitation'
      USING ERRCODE = '23505';
  END IF;

  DELETE FROM public.user_roles WHERE user_id = p_user_id;
  INSERT INTO public.user_roles (user_id, role_code)
  VALUES (p_user_id, v_invite.role_code);

  UPDATE public.workspace_invitations
  SET
    status = 'ACCEPTED',
    accepted_by = p_user_id,
    accepted_at = now()
  WHERE id = v_invite.id
  RETURNING * INTO v_invite;

  SELECT * INTO v_workspace
  FROM public.workspaces
  WHERE id = v_invite.workspace_id;

  INSERT INTO public.audit_logs (
    action_id,
    actor_type,
    actor_id,
    agent_name,
    event_name,
    details
  ) VALUES (
    NULL,
    'human',
    p_user_id,
    NULL,
    'WORKSPACE_INVITATION_ACCEPTED',
    jsonb_build_object(
      'invitation_id', v_invite.id,
      'workspace_id', v_invite.workspace_id,
      'email', v_invite.email,
      'role_code', v_invite.role_code
    )
  );

  RETURN jsonb_build_object(
    'invitation_id', v_invite.id,
    'role', v_invite.role_code,
    'status', v_invite.status,
    'workspace', jsonb_build_object(
      'id', v_workspace.id,
      'name', v_workspace.name,
      'business_type', v_workspace.business_type,
      'currency_code', v_workspace.currency_code,
      'created_at', v_workspace.created_at,
      'updated_at', v_workspace.updated_at
    )
  );
END;
$$;

REVOKE ALL ON FUNCTION public.create_initial_workspace(uuid, text, text, varchar) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.create_initial_workspace(uuid, text, text, varchar) TO service_role;

REVOKE ALL ON FUNCTION public.accept_workspace_invitation(uuid, uuid, text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.accept_workspace_invitation(uuid, uuid, text) TO service_role;

-- -----------------------------------------------------------------------------
-- 5. Row Level Security & Least-Privilege Grants
-- -----------------------------------------------------------------------------
ALTER TABLE public.workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspaces FORCE ROW LEVEL SECURITY;

ALTER TABLE public.workspace_invitations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_invitations FORCE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.workspaces, public.workspace_invitations FROM anon, authenticated;
GRANT SELECT ON TABLE public.workspaces, public.workspace_invitations TO authenticated;
GRANT ALL ON TABLE public.workspaces, public.workspace_invitations TO service_role;

DROP POLICY IF EXISTS workspaces_select_authenticated ON public.workspaces;
CREATE POLICY workspaces_select_authenticated
  ON public.workspaces
  FOR SELECT
  TO authenticated
  USING (true);

DROP POLICY IF EXISTS workspace_invitations_select_authorized ON public.workspace_invitations;
CREATE POLICY workspace_invitations_select_authorized
  ON public.workspace_invitations
  FOR SELECT
  TO authenticated
  USING (
    public.has_any_role(ARRAY['owner', 'ops_manager'])
    OR lower(btrim(email)) = lower(btrim(COALESCE(auth.jwt() ->> 'email', '')))
  );
