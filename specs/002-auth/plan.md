# Implementation Plan: Supabase OAuth Authentication & 4-Role RBAC Governance

**Branch**: `002-auth` | **Date**: 2027-01-02 | **Spec**: `specs/002-auth/spec.md`  
**Reference Sources**: `backend/docs/auth.md`, `auth_codes_template/*` (read-only reference — MUST NOT be imported at runtime)

## Summary

Adapt the Supabase OAuth + JWT verification patterns from `backend/docs/auth.md` and `auth_codes_template/` into PERLICA's existing monorepo (`backend/` FastAPI + asyncpg + Supabase PostgreSQL 15+, `frontend/` React 19 + Vite 8 + TypeScript). Preserve the browser PKCE Google OAuth flow already wired in `frontend/`, optionally expose `/api/v1/auth/oauth/{provider}` and `/api/v1/auth/callback` on FastAPI for server-mediated OAuth clients, and unify all backend RBAC checks onto `require_roles(...)` backed by `public.user_roles`.

---

## Technical Context

- **Backend**: Python 3.12+ (`uv`), FastAPI 0.115+, Pydantic v2, `pydantic-settings`, `pyjwt[crypto]`, `httpx`, `asyncpg` (`user_tx` / `service_tx`), `structlog`, RFC 7807 `application/problem+json`.
- **Frontend**: Vite 8 + React 19 + TypeScript (strict, zero `any`), React Router v7, `@supabase/supabase-js` (Auth session only), `perlica_design.md` styling tokens (`frontend/src/index.css`).
- **Database**: Supabase PostgreSQL 15+ (`backend/supabase/migrations/0001`–`0007`), RLS enabled on every table, `public.users.id REFERENCES auth.users(id) ON DELETE CASCADE`, 4 seeded roles in `public.roles` + `public.user_roles`, no `social_account` table.
- **Verification**: `uv run ruff check .` and `uv run pytest` in `backend/`; `npm run lint` and `npm run build` in `frontend/`.

---

## Constitution Check

| Principle | Status | Verification Notes |
| :--- | :---: | :--- |
| **I. Zero-Hallucination Math** | PASS | Auth/RBAC touches no financial calculations. |
| **II. Mandatory HITL & Atomic Approval** | PASS | Actor/reviewer IDs come strictly from verified JWT `sub`; `approve_action`/`reject_action` stay gated to `owner`/`ops_manager`. |
| **III. Strict Role Boundaries** | PASS | Tasks are strictly partitioned between `backend/` and `frontend/`; zero imports from `auth_codes_template/`. |
| **IV. Verification Gates & `perlica_design.md`** | PASS | Auth UI uses `perlica_design.md` tokens (`index.css`), zero `App.css`, and passes lint/build/test gates. |
| **V. Separation of Concerns** | PASS | `frontend/` uses Supabase strictly for `supabase.auth`; all profile/RBAC/domain calls go to FastAPI via Bearer JWT. |

---

## Conflicts & Alignment (`auth.md` & `auth_codes_template/` vs. Constitution / `plan.md` / Repo)

Every conflict between the reference material and PERLICA's canonical architecture MUST be resolved explicitly as follows:

| # | Conflict Area | Reference (`auth.md` / `auth_codes_template/`) | PERLICA Canonical Rule (`constitution.md`, `plan.md`, `PRD_PERLICA.md`) | Resolution / Required Adaptation |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Users Schema & Consent Columns** | `auth_codes_template/repository.py` & `schemas.py` expect `display_name`, `is_active`, `consent_explainback`, `consent_voice`, `consent_at` and omit `email` and RBAC roles. | `0001_init_perlica_schema.sql` defines `public.users(id, full_name, email, created_at, updated_at)` referencing `auth.users(id)`, plus `public.roles` and `public.user_roles` (no `social_account` table). | Keep PERLICA's `public.users` + `public.user_roles` schema; map OAuth `name`/`full_name` -> `full_name` and `email` -> `email`. Do NOT add legacy consent columns or `social_account`. |
| 2 | **Auto-Role on First Login** | `0001` originally auto-assigned `field_staff`; `auth_codes_template/` has no roles at all. | `0005_atomic_approval_and_no_auto_role.sql` and `LoginPage` require zero auto-assigned roles (`primary_role: null` -> *"Your account is waiting for access"*). | Upsert ONLY `public.users` on callback or `/me`; NEVER insert into `public.user_roles` automatically. |
| 3 | **Route Prefix & Response Envelope** | `auth_codes_template/router.py` uses `/v1/auth/*` and returns bare Pydantic models. | `PRD_PERLICA.md` Section 3 uses `/api/v1/auth/*`, `ApiResponse[T]` envelope (`{ success, data, meta }`), and RFC 7807 `application/problem+json` errors. | Mount all auth routes under `/api/v1/auth` and wrap responses in `ApiResponse[T]` with `request_id` metadata. |
| 4 | **Browser PKCE vs. Backend OAuth Callback** | `auth_codes_template/` runs backend callback `/v1/auth/callback` returning `access_token` + `refresh_token` in JSON. `auth.md` notes browser-only apps should prefer a frontend callback. | `constitution.md` Principle V & `frontend/src/pages/LoginPage.tsx` + `AuthCallbackPage.tsx` use browser PKCE (`supabase.auth.signInWithOAuth` -> `/auth/callback`). | Keep browser PKCE as the primary SPA flow. Implement `/api/v1/auth/oauth/{provider}` and `/api/v1/auth/callback` as additive backend endpoints with PKCE (`code_challenge` / `code_verifier` inside signed `state`) if server-mediated OAuth is needed; never expose `refresh_token` to untrusted origins. |
| 5 | **RBAC Source of Truth (`app_role` claim vs. `public.user_roles`)** | `auth_codes_template/` has no RBAC; existing `ai_provider_routes.py` (`require_owner`) and `agents/router.py` (`_check_role`) read `user.claims.get("app_role")`. | Real Supabase Cloud OAuth JWTs omit `app_role` by default; roles live in `public.user_roles` (`owner`, `ops_manager`, `finance_staff`, `field_staff`). | Refactor `ai_provider_routes.py` (`require_roles("owner")`) and `agents/router.py` (`require_roles(...)`) to use `backend/app/features/auth/dependencies.py` so real Supabase OAuth JWTs resolve roles from `public.user_roles` (with in-memory claim fallback only when Postgres is disconnected). |
| 6 | **AI Provider Settings RBAC (`owner` only vs. `owner` + `ops_manager`)** | `PRD_PERLICA.md` Section 3 lists `owner` & `ops_manager` for AI Provider Settings. | User prompt & `backend/app/api/ai_provider_routes.py` restrict `/api/v1/ai-providers` (encrypted API keys) strictly to `owner` only. | Enforce **`owner` only** for `/api/v1/ai-providers` and `/settings` (stricter security for AES-256-GCM encrypted keys); document this explicitly in the RBAC matrix. |
| 7 | **`service_role` Usage Boundary** | `auth.md` states *"Do not use the service-role key in the API."* | PERLICA's PostgreSQL RLS requires `SET LOCAL ROLE service_role` inside backend `service_tx()` for `public.users` sync, `approve_action`/`reject_action` RPCs, and `public.ai_providers` (`REVOKE ALL` from `anon, authenticated`). | Align both: NEVER send a `service_role` key in Supabase Auth HTTP calls (`apikey` MUST be `SUPABASE_ANON_KEY`) and NEVER place `service_role` in `frontend/`; keep Postgres `service_tx()` strictly inside authorized backend repositories. |
| 8 | **Language & Legacy References** | `auth_codes_template/*.py` uses Indonesian docstrings/errors (`"Token tidak valid"`, `"anggota"`); `auth.md` cites `20261125000000_init.sql` & `Arkavidia.sql`. | `PRD_PERLICA.md` Section 0 mandates **English** for all code, comments, and API error details; canonical migrations are `backend/supabase/migrations/0001`–`0007`. | Translate all error messages and docstrings to concise English; reference `backend/supabase/migrations/0001`–`0007` exclusively. |
| 9 | **Singleton `TokenVerifier` & Issuer Handling** | `auth_codes_template/service.py` constructs a new `TokenVerifier(self.settings)` per callback (losing JWKS cache); `jwt.py` passes raw `issuer` (breaks on `""`). | Existing `backend/app/features/auth/jwt.py` uses `app.state.verifier` singleton and `issuer=self._s.supabase_jwt_issuer or None`. | Reuse `request.app.state.verifier` in `AuthService` and keep `issuer or None` normalization. |

---

## Target Architecture & File Mapping

### Reference-to-Repo Mapping (`auth_codes_template/` is reference-only)

| Reference File | Target Repo Path | Adaptation Needed |
| :--- | :--- | :--- |
| `auth_codes_template/jwt.py` | `backend/app/features/auth/jwt.py` | Already aligned in English with `issuer or None` and lazy config check; keep singleton `app.state.verifier`. |
| `auth_codes_template/schemas.py` | `backend/app/features/auth/schemas.py` | Keep PERLICA `UserProfileOut`, `RoleCode`, `PermissionsSummary`; add `OAuthStartOut`, `OAuthCallbackOut`, `SupabaseOAuthUser`, `SupabaseTokenResponse` (dropping legacy `display_name`/`consent_*` fields). |
| `auth_codes_template/repository.py` | `backend/app/features/auth/repository.py` | Keep `PostgresAuthRepository` & `InMemoryAuthRepository` querying `public.users` (`full_name`, `email`) + `public.user_roles` (no auto-role). |
| `auth_codes_template/service.py` | `backend/app/features/auth/service.py` | Keep `resolve_user` & `current_profile`; add `authorization_url(provider)` (with PKCE `code_challenge`/`code_verifier` in signed `state`) and `exchange_code(code, state, verifier)` using English errors and `request.app.state.verifier`. |
| `auth_codes_template/router.py` | `backend/app/features/auth/router.py` | Keep `/api/v1/auth/me`; add `GET /api/v1/auth/oauth/{provider}` and `GET /api/v1/auth/callback` under `/api/v1/auth` wrapped in `ApiResponse[T]`. |
| `backend/docs/auth.md` | `backend/app/config/settings.py` & `backend/.env.example` | Add optional `supabase_oauth_redirect_url`, `supabase_oauth_state_secret: SecretStr | None`, `supabase_oauth_providers: str = "google"`, `supabase_auth_timeout_seconds: float = 10.0` (placeholders only in `.env.example`). |
| *(RBAC unification)* | `backend/app/api/ai_provider_routes.py` & `backend/app/features/agents/router.py` | Replace `claims.get("app_role")` checks with `require_roles(...)` from `backend/app/features/auth/dependencies.py`. |
| *(Frontend SPA)* | `frontend/src/pages/LoginPage.tsx`, `AuthCallbackPage.tsx`, `frontend/src/hooks/useAuth.tsx`, `frontend/src/lib/authRedirect.ts`, `frontend/src/lib/supabaseClient.ts` | Already implements Supabase PKCE Google OAuth, `/auth/callback`, `RoleGuard`, open-redirect protection, and *"Your account is waiting for access"* state; keep aligned with `perlica_design.md`. |

---

## Environment Variables (Names Only — Zero Secrets in Specs)

### Backend (`backend/.env.example`)
- `SUPABASE_URL` — Supabase project base URL (`https://<project-ref>.supabase.co`)
- `SUPABASE_ANON_KEY` — Supabase publishable/anon key (used as `apikey` header for `/auth/v1/token`; NEVER `service_role`)
- `SUPABASE_JWKS_URL` — Preferred asymmetric JWT verification endpoint (`https://<project-ref>.supabase.co/auth/v1/.well-known/jwks.json`)
- `SUPABASE_JWT_SECRET` — Optional HS256 fallback for local Postgres development only
- `SUPABASE_JWT_AUDIENCE` — Expected JWT audience (`authenticated`)
- `SUPABASE_JWT_ISSUER` — Expected JWT issuer (`https://<project-ref>.supabase.co/auth/v1`)
- `SUPABASE_OAUTH_REDIRECT_URL` — Optional backend OAuth callback URL (`http://localhost:8000/api/v1/auth/callback`)
- `SUPABASE_OAUTH_STATE_SECRET` — Optional 32-byte random secret signing 600s OAuth `state` JWTs (shared across API replicas)
- `SUPABASE_OAUTH_PROVIDERS` — Comma-separated allowlist (`google`, optionally `google,github`)
- `SUPABASE_AUTH_TIMEOUT_SECONDS` — HTTP timeout in seconds for Supabase Auth token exchange (default `10`)

### Frontend (`frontend/.env.example`)
- `VITE_API_BASE_URL` — FastAPI base URL (`http://localhost:8000/api/v1`)
- `VITE_SUPABASE_URL` — Same Supabase project base URL as backend
- `VITE_SUPABASE_ANON_KEY` — Same Supabase publishable/anon key as backend
- `VITE_DEMO_MODE` — `"false"` for live Supabase OAuth, `"true"` for offline demo fallback

---

## Database & RLS Impact

- **New idempotent migration `backend/supabase/migrations/0008_workspaces_invitations_and_user_role.sql`:**
  - Seeds 5th role `'user'` into `public.roles`.
  - Creates `public.workspaces` (`singleton_key BOOLEAN NOT NULL DEFAULT TRUE UNIQUE CHECK (singleton_key = TRUE)`) and `public.workspace_invitations` (partial unique index on `(workspace_id, lower(btrim(email))) WHERE status = 'PENDING'`).
  - Creates atomic `service_role`-only functions `create_initial_workspace(...)` and `accept_workspace_invitation(...)` (writing `audit_logs` and replacing `public.user_roles` cleanly).
  - Enables RLS on `public.workspaces` and `public.workspace_invitations` and revokes direct writes from `anon` and `authenticated`.
  - Does NOT add `workspace_id` to existing financial tables (`transactions`, `upload_batches`, `ledger`, `cashflow_insights`, `pending_actions`, `audit_logs`, `episodic_memory`, `agent_runs`, `ai_providers`).
