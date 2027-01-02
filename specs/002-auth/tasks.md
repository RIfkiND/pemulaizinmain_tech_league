# Tasks: Supabase OAuth Authentication & 4-Role RBAC Governance

**Input**: `specs/002-auth/spec.md`, `specs/002-auth/plan.md`  
**Boundaries**: Strictly split between `backend/` and `frontend/`. Do NOT import from `auth_codes_template/` (reference only). Do NOT commit real secrets.

---

## Phase 1: Backend Settings & OAuth Schemas (`backend/` only)

- [ ] T001 Add optional OAuth settings (`supabase_oauth_redirect_url`, `supabase_oauth_state_secret`, `supabase_oauth_providers`, `supabase_auth_timeout_seconds`, and `supabase_oauth_providers_list` property) to `backend/app/config/settings.py`.
- [ ] T002 Document the optional `SUPABASE_OAUTH_*` and `SUPABASE_AUTH_TIMEOUT_SECONDS` placeholder env vars (no real values) in `backend/.env.example`.
- [ ] T003 Add `OAuthStartOut`, `OAuthCallbackOut`, `SupabaseOAuthUser`, and `SupabaseTokenResponse` Pydantic v2 models to `backend/app/features/auth/schemas.py` (preserving existing `UserProfileOut`, `RoleCode`, and `PermissionsSummary`).

---

## Phase 2: Backend OAuth Service, Routes & RBAC Unification (`backend/` only)

- [ ] T004 Implement `authorization_url(provider)` (allowlist check, PKCE `code_challenge`/`code_verifier`, 600s HS256 signed `state` JWT bound to `provider` + `redirect_uri`) and `exchange_code(code, state, verifier)` (httpx POST to `/auth/v1/token` with `SUPABASE_ANON_KEY`, JWT verification via singleton `TokenVerifier`, `sub == user.id` check, idempotent `public.users` sync with zero auto-role) in `backend/app/features/auth/service.py` using English RFC 7807 error details.
- [ ] T005 Expose `GET /api/v1/auth/oauth/{provider}` and `GET /api/v1/auth/callback` wrapped in `ApiResponse[T]` in `backend/app/features/auth/router.py` alongside `GET /api/v1/auth/me`.
- [ ] T006 Refactor `backend/app/api/ai_provider_routes.py` (`require_owner`) to use `require_roles("owner")` from `backend/app/features/auth/dependencies.py` so real Supabase Cloud OAuth JWTs (without custom `app_role` claims) resolve roles from `public.user_roles`.
- [ ] T007 Refactor `backend/app/features/agents/router.py` (`_check_role`) to use `require_roles(...)` from `backend/app/features/auth/dependencies.py` for upload (all 4 roles), ledger/insights/analysis (`owner`, `ops_manager`, `finance_staff`), and approve/reject/memory (`owner`, `ops_manager`).
- [ ] T008 Re-export updated OpenAPI contract to `backend/docs/openapi.json`.

---

## Phase 3: Backend Auth & RBAC Unit Tests (`backend/` only)

- [ ] T009 Add unit tests in `backend/tests/unit/test_auth_oauth.py` (mocking all external Supabase HTTP calls) covering:
  - `GET /api/v1/auth/oauth/google` returns signed `state` and valid Supabase `/auth/v1/authorize` URL.
  - Disallowed provider returns `400`.
  - Callback with provider `error`, missing `code`, tampered/expired `state`, or mismatched `redirect_uri` returns `400`.
  - Callback with valid `code` + `state` verifies JWT, syncs `public.users` with `roles: []` (never auto-assigns a role), and returns `ApiResponse[OAuthCallbackOut]`.
  - Callback with `sub != user.id` or upstream `500` returns `401`.
- [ ] T010 Extend `backend/tests/unit/test_auth_me.py` and `backend/tests/test_ai_providers.py` to verify that a real-style Supabase JWT **without** `app_role` in claims succeeds when `public.user_roles` grants the required role and returns `403` when `public.user_roles` is empty or insufficient.

### Backend Verification Gate
```powershell
Set-Location backend
uv run ruff check .
uv run pytest -v
```

---

## Phase 4: Frontend Auth Alignment & Verification (`frontend/` only)

- [ ] T011 Audit `frontend/src/pages/LoginPage.tsx`, `frontend/src/pages/AuthCallbackPage.tsx`, `frontend/src/hooks/useAuth.tsx`, and `frontend/src/lib/authRedirect.ts` against `specs/002-auth/spec.md` and `perlica_design.md`:
  - Confirm Google OAuth PKCE flow, session restore on refresh, logout, open-redirect sanitization, and states (loading, cancelled, failed, `"Your account is waiting for access"`).
  - Confirm zero `service_role` keys or Google client secrets in `frontend/`.
  - Confirm `frontend/src/App.tsx` `<RoleGuard>` matches the 4-role RBAC matrix (`owner` only on `/settings`; `field_staff` restricted to `/transactions`).
- [ ] T012 Confirm `frontend/vercel.json` contains SPA fallback rewrites (`"/(.*)" -> "/index.html"`) so `/auth/callback` and protected routes never 404 on reload in production.

### Frontend Verification Gate
```powershell
Set-Location frontend
npm run lint
npm run build
```

---

## Phase 5: Manual Cloud Setup & End-to-End Verification (Operator)

- [ ] T013 Configure Google OAuth provider in Google Cloud Console and Supabase Dashboard (`Authentication -> Providers -> Google`).
- [ ] T014 Set `Site URL` and `Redirect URLs` (`/auth/callback`) in Supabase Dashboard (`Authentication -> URL Configuration`) for local Vite and production Vercel URLs.
## Phase 6: Single-Workspace Creation, Email Invitations & 5th `user` Role

- [ ] T016 Create idempotent migration `backend/supabase/migrations/0008_workspaces_invitations_and_user_role.sql` (seed `'user'` role, `public.workspaces` with `singleton_key`, `public.workspace_invitations`, atomic `create_initial_workspace` & `accept_workspace_invitation` RPCs, RLS).
- [ ] T017 Update `GET /api/v1/auth/me` and add `/api/v1/workspace*` endpoints (`POST/GET/PATCH /workspace`, `GET /members`, `PATCH /members/{user_id}/role`, `GET/POST/DELETE /invitations`, `POST /invitations/{id}/accept|decline`) with strict JWT identity and 5-role RBAC.
- [ ] T018 Add offline-safe unit tests in `backend/tests/unit/test_workspace_onboarding.py` and re-export `backend/docs/openapi.json`.
- [ ] T019 Update `frontend/` onboarding (`Create Your PERLICA Workspace` + `Accept / Decline Invitation` + `'user'` pending state), workspace name in sidebar/topbar, and Team & Invitations panel in `/settings`.
- [ ] T020 Run `uv run ruff check .` + `uv run pytest` in `backend/` and `npm run lint` + `npm run build` in `frontend/`.
