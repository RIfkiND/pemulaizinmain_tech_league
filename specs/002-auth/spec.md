# Feature Specification: OAuth-Only Auth, First-Owner Workspace Creation, Invitations & 5-Role RBAC

**Feature Branch**: `002-auth`  
**Created**: 2027-01-02  
**Status**: Approved  
**Input**: `backend/docs/auth.md`, `auth_codes_template/*`, `.specify/memory/constitution.md`, `plan.md`, `PRD_PERLICA.md`

## Overview

PERLICA delegates identity management and OAuth provider federation (Google OAuth PKCE) to **Supabase Auth** (`auth.users`). Email/password login, local signup, and password reset are explicitly out of scope. The FastAPI backend MUST NEVER store passwords, OAuth provider tokens, or a legacy `social_account` table. Application profiles live in `public.users` keyed by `auth.users(id)`, single-business workspace metadata lives in `public.workspaces` (`singleton_key = TRUE`), email invitations live in `public.workspace_invitations`, and authorization is enforced via PERLICA's **5-role RBAC model** (`owner`, `ops_manager`, `finance_staff`, `field_staff`, `user`) in both FastAPI dependencies and PostgreSQL Row Level Security (RLS). Existing financial tables MUST NOT add `workspace_id`.

---

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Browser Sign-In via Google OAuth & Session Restore (Priority: P1)

As an MSME team member (`owner`, `ops_manager`, `finance_staff`, or `field_staff`), I want to sign in with Google from `/login`, complete the OAuth callback cleanly, and stay signed in across page refreshes so I can access only the PERLICA routes authorized for my role.

**Why this priority**: Authentication gates every financial workspace route and ensures every action has a verifiable actor identity.

**Independent Test**: Initiate Google OAuth from `/login`, complete `/auth/callback`, verify `GET /api/v1/auth/me` returns `200` with `roles` and `permissions`, refresh the browser, and confirm session + role-based routing persist without re-login.

**Acceptance Scenarios**:
1. **Given** an unauthenticated user visits `/overview` or `/approvals`, **When** the route guard evaluates auth state, **Then** the user MUST be redirected to `/login?next=<encoded-internal-path>` (rejecting external/open-redirect URLs).
2. **Given** an authenticated user with role `owner`, `ops_manager`, or `finance_staff` completes OAuth, **When** `GET /api/v1/auth/me` resolves their profile, **Then** they MUST be routed to `next` (if valid internal path) or `/overview`.
3. **Given** an authenticated user with role `field_staff` completes OAuth, **When** `GET /api/v1/auth/me` resolves their profile, **Then** they MUST be routed to `/transactions` and MUST be blocked from `/overview`, `/ledger`, `/approvals`, `/ai-ops`, `/what-if`, `/audit`, and `/settings`.
4. **Given** an authenticated user refreshes the page or clicks **Sign out**, **When** session restoration or logout runs, **Then** a valid session MUST restore automatically on refresh, and logout MUST clear the Supabase browser session and return the user to `/login`.

---

### User Story 2 — 3-State First-Login Onboarding, First-Owner Creation & Default `user` Role (Priority: P1)

As a business owner or invited team member, I want first-time OAuth login to guide me smoothly into creating the initial single workspace, accepting an email invitation, or viewing a clear pending-access state as a `'user'` role without hitting a dead-end error.

**Acceptance Scenarios**:
1. **No workspace exists:** Given `public.workspaces` is empty, **When** an authenticated OAuth user calls `GET /api/v1/auth/me`, **Then** the API MUST return `needs_workspace_setup: true`, `can_create_workspace: true`, `workspace: null`, `pending_invitations: []`, and all workspace action permissions `false`. Submitting `POST /api/v1/workspace` MUST atomically create the single workspace, assign `'owner'` in `public.user_roles`, write `audit_logs`, and return `201`; any concurrent/second creation attempt MUST return `409 Conflict`.
2. **Workspace exists + unexpired `PENDING` invite for verified email:** Given a workspace exists and a `PENDING` unexpired invitation matches the user's lowercase verified email, **When** they accept via `POST /api/v1/workspace/invitations/{id}/accept`, **Then** `accept_workspace_invitation(...)` MUST lock the row `FOR UPDATE`, replace the user's active role in `public.user_roles` with `invitation.role_code` (never downgrading an existing `owner`), mark the invite `ACCEPTED`, and write `audit_logs`.
3. **Workspace exists + no invite:** Given a workspace exists and the user has no `public.user_roles` row, **When** they call `GET /api/v1/auth/me`, **Then** the backend MUST auto-provision `role_code = 'user'` in `public.user_roles` (no dead-end `403` on `/auth/me`) and the UI MUST show a clean pending-invitation screen with Refresh Status and Sign out.
4. **Role & Invite Governance:** `owner` MAY invite any role except `'user'`, update workspace metadata, and change member roles (rejecting demotion of the last remaining `'owner'` with `409`). `ops_manager` MAY view members/invitations and invite/revoke non-`'owner'` roles, and MUST receive `403` if attempting to invite `'owner'`. `'user'` MUST receive `403` on transaction upload, ledger, cashflow insights, approve/reject, AI provider settings, and workspace management endpoints.

---

### User Story 3 — Backend OAuth Start & Callback Endpoints for Non-Browser / API Clients (Priority: P2)

As an API or server-mediated OAuth client (matching `backend/docs/auth.md` and `auth_codes_template/`), I want `GET /api/v1/auth/oauth/{provider}` and `GET /api/v1/auth/callback` to generate a signed short-lived OAuth state, exchange the authorization code with Supabase Auth, verify the returned JWT, idempotently sync `public.users`, and return the token payload with the user's PERLICA RBAC profile.

**Why this priority**: Preserves full compatibility with `backend/docs/auth.md` and `auth_codes_template/` while keeping browser PKCE as the primary SPA flow.

**Independent Test**: Call `GET /api/v1/auth/oauth/google` (receives `authorization_url` + signed `state`), call `GET /api/v1/auth/callback?code=...&state=...` with mocked Supabase `/auth/v1/token` response, verify state signature validation, JWT verification, `public.users` sync, and `ApiResponse[OAuthCallbackResponse]`.

**Acceptance Scenarios**:
1. **Given** `provider` is in `SUPABASE_OAUTH_PROVIDERS` (e.g., `google`), **When** `GET /api/v1/auth/oauth/{provider}` is called, **Then** the API MUST return `200` with `authorization_url` pointing to `${SUPABASE_URL}/auth/v1/authorize` and an HS256-signed `state` JWT (10-minute TTL) bound to `provider` and `redirect_uri`.
2. **Given** an unsupported provider (e.g., `facebook`), **When** `GET /api/v1/auth/oauth/{provider}` is called, **Then** the API MUST return HTTP `400` (`application/problem+json`).
3. **Given** `GET /api/v1/auth/callback` receives an invalid, expired, missing, or mismatched `state`, or an `error` query parameter from the provider, **Then** the API MUST reject the request with HTTP `400` before calling Supabase `/auth/v1/token`.
4. **Given** Supabase `/auth/v1/token` returns an `access_token` whose `sub` does not match `user.id` or fails JWT verification, **Then** the API MUST return HTTP `401` and MUST NOT synchronize `public.users`.

---

### User Story 4 — Strict JWT-Derived Identity & 4-Role RBAC Across All Protected Endpoints (Priority: P1)

As a compliance auditor, I want every protected API endpoint to verify the Supabase Bearer JWT, derive actor/reviewer identity strictly from `sub`, and enforce the 4-role RBAC matrix from `public.user_roles` (both in FastAPI and in PostgreSQL RLS).

**Why this priority**: Guarantees Constitution Principles II & V (no spoofed `reviewer_id`, no privilege escalation via `field_staff` or `finance_staff`).

**Independent Test**: Issue requests with valid JWTs for each of the 4 roles (and an unassigned user) against upload, ledger, approval, and AI provider endpoints; assert exact `200`/`403` outcomes and verify `approve_action` / `reject_action` ignore any client-supplied reviewer ID.

**Acceptance Scenarios**:
1. **Given** a request omits `Authorization: Bearer <token>` or supplies an expired/tampered token, **When** it hits any protected endpoint, **Then** FastAPI MUST return HTTP `401` (`application/problem+json`).
2. **Given** a `field_staff` user calls `GET /api/v1/ledger`, `GET /api/v1/cashflow-insights`, `POST /api/v1/agent/approve/{id}`, or `GET /api/v1/ai-providers`, **Then** FastAPI MUST return HTTP `403`.
3. **Given** a `finance_staff` user calls `POST /api/v1/agent/approve/{id}`, `POST /api/v1/agent/reject/{id}`, or `GET /api/v1/ai-providers`, **Then** FastAPI MUST return HTTP `403`.
4. **Given** an `ops_manager` user calls `POST /api/v1/agent/approve/{id}`, **Then** FastAPI MUST allow it; **When** `ops_manager` calls `/api/v1/ai-providers`, **Then** FastAPI MUST return HTTP `403` (restricted to `owner` only).

---

## Functional Requirements

### Identity, Token & Session Handling
- **FR-001**: The backend MUST verify Bearer JWTs using `SUPABASE_JWKS_URL` (asymmetric `RS256`, `ES256`, `EdDSA`) when configured, falling back to `SUPABASE_JWT_SECRET` (`HS256`) only when `SUPABASE_JWKS_URL` is unset.
- **FR-002**: JWT verification MUST require `sub` (valid UUID) and `exp`, validate `aud == SUPABASE_JWT_AUDIENCE` (default `"authenticated"`), validate `iss == SUPABASE_JWT_ISSUER` when configured, and reject tokens where `role` is neither `None` nor `"authenticated"`.
- **FR-003**: Authenticated actor/reviewer IDs MUST be extracted exclusively from the verified JWT `sub` claim (`Principal.user_id`) and MUST NEVER be accepted from request bodies, headers, or query parameters.
- **FR-004**: `GET /api/v1/auth/me` MUST verify the Bearer JWT, query `public.users` and `public.user_roles`, idempotently upsert `public.users` if the Auth trigger has not yet fired (without inserting any role), and return `ApiResponse[UserProfileOut]` containing `id`, `email`, `full_name`, `primary_role`, `roles`, `permissions`, `created_at`, `updated_at`.
- **FR-005**: When backend-mediated OAuth endpoints are enabled, `GET /api/v1/auth/oauth/{provider}` MUST allow only providers listed in `SUPABASE_OAUTH_PROVIDERS`, sign a short-lived (600s) HS256 `state` JWT using `SUPABASE_OAUTH_STATE_SECRET`, and bind both `provider` and `redirect_uri` (`SUPABASE_OAUTH_REDIRECT_URL`).
- **FR-006**: `GET /api/v1/auth/callback` MUST validate `state` and `redirect_uri`, exchange `code` against `${SUPABASE_URL}/auth/v1/token?grant_type=authorization_code` using `apikey: SUPABASE_ANON_KEY` (NEVER `service_role`) within `SUPABASE_AUTH_TIMEOUT_SECONDS`, verify the returned `access_token` with the shared `TokenVerifier`, confirm `UUID(claims["sub"]) == user.id`, idempotently upsert `public.users`, and return `ApiResponse[OAuthCallbackResponse]`.
- **FR-007**: Browser SPA authentication MUST use Supabase PKCE (`supabase.auth.signInWithOAuth` -> `/auth/callback` -> `exchangeCodeForSession`) and MUST NOT store `service_role` keys or Google OAuth client secrets in `frontend/`.
- **FR-008**: All post-login redirects in `frontend/` MUST be sanitized to known internal paths only (rejecting protocol-relative `//`, `http://`, `https://`, and `javascript:` values).

### Authorization & RBAC Matrix
- **FR-009**: FastAPI route authorization MUST resolve roles from `public.user_roles` via `require_roles(...)` (falling back to JWT claims only in offline/in-memory unit test mode when Postgres is disconnected).
- **FR-010**: Every endpoint MUST enforce the canonical 5-role RBAC matrix:

| Capability / Endpoint Group | `owner` | `ops_manager` | `finance_staff` | `field_staff` | `user` |
| :--- | :-: | :-: | :-: | :-: | :-: |
| `GET /api/v1/auth/me`, `GET /api/v1/workspace`, accept/decline own invite | Allow | Allow | Allow | Allow | Allow |
| `POST /api/v1/workspace` (only when `public.workspaces` is empty) | Allow *(first)* | — | — | — | Allow *(first)* |
| `POST /api/v1/transactions/upload`, `POST /api/v1/agent/heal`, `GET /api/v1/transactions` (own for `field_staff`) | Allow | Allow | Allow | Allow (own) | Deny (`403`) |
| `GET /api/v1/ledger`, `GET /api/v1/cashflow-insights`, `GET /api/v1/agent/actions`, `GET /api/v1/episodic-memory`, `GET /api/v1/audit-logs`, `POST /api/v1/agent/plan`, `POST /api/v1/agent/what-if` | Allow | Allow | Allow | Deny (`403`) | Deny (`403`) |
| `POST /api/v1/agent/approve/{id}`, `POST /api/v1/agent/reject/{id}`, `POST /api/v1/episodic-memory/rules` | Allow | Allow | Deny (`403`) | Deny (`403`) | Deny (`403`) |
| `GET /api/v1/workspace/members`, `GET/POST/DELETE /api/v1/workspace/invitations` (non-`owner` for `ops_manager`) | Allow | Allow *(non-owner)* | Deny (`403`) | Deny (`403`) | Deny (`403`) |
| `PATCH /api/v1/workspace`, `PATCH /api/v1/workspace/members/{id}/role`, `/api/v1/ai-providers` (CRUD + `/test`) | Allow | Deny (`403`) | Deny (`403`) | Deny (`403`) | Deny (`403`) |

- **FR-011**: PostgreSQL RLS MUST remain enabled on every `public.*` table; `public.ai_providers` MUST revoke all privileges from `anon` and `authenticated` so only backend `service_role` reads/writes encrypted keys.

### Error Responses
- **FR-012**: All auth and RBAC error responses MUST conform to RFC 7807 (`application/problem+json`) in concise English, with `request_id` metadata and zero leakage of secrets, stack traces, or raw tokens:
  - `400 Bad Request`: invalid/disallowed OAuth provider, provider-returned `error`, missing `code`, invalid/expired/mismatched `state`, or unconfigured OAuth env vars.
  - `401 Unauthorized`: missing/malformed `Authorization: Bearer` header, expired/invalid JWT signature/claims, non-UUID `sub`, token-user mismatch, or Supabase Auth upstream token-exchange failure.
  - `403 Forbidden`: authenticated user lacks a required PERLICA role (including unassigned `roles: []`).

---

## Edge Cases

- **Cancelled OAuth consent**: Provider redirects back with `?error=access_denied`; frontend `/login` MUST display a clear cancellation notice and allow retry without crashing.
- **Expired or replayed `state` JWT**: Backend callback rejects with `400` after 600s TTL or if `redirect_uri` does not match `SUPABASE_OAUTH_REDIRECT_URL`.
- **Supabase Auth trigger race condition**: If `on_auth_user_created` has not yet committed `public.users` when `/api/v1/auth/me` or `/api/v1/auth/callback` executes, the backend repository MUST perform an idempotent `ON CONFLICT (id) DO UPDATE` upsert on `public.users` without assigning any role.
- **JWKS key rotation / upstream outage**: `TokenVerifier` MUST be instantiated once on `app.state.verifier` (reusing PyJWKClient cache) and surface `401` cleanly if key verification fails.
- **SSE EventSource auth**: `GET /api/v1/agent/runs/{run_id}/stream` accepts `Authorization: Bearer <token>` or `?token=<jwt>` and verifies the token with the same `TokenVerifier` before streaming.
- **Open redirect attempts**: `/login?next=https://evil.example` or `/login?next=//evil.example` MUST fall back to `/overview` (or `/transactions` for `field_staff`).

---

## Out of Scope

- Custom password hashing, local email/password registration tables, or storing OAuth provider tokens in `public.users` or `social_account`.
- Self-service role selection or automatic role elevation during OAuth signup.
- Multi-tenant / multi-business organization switching (MVP serves a single MSME).
- Enterprise SAML/OIDC SSO beyond Supabase Auth OAuth providers (`google`, optional `github`).
- Modifying `backend/app/`, `backend/supabase/`, or `frontend/src/` as part of this specification package.

---

## Success Criteria *(measurable)*

- **SC-001**: 100% of protected FastAPI routes reject missing/invalid JWTs with RFC 7807 `401` and unauthorized roles with RFC 7807 `403`.
- **SC-002**: 100% of role checks against live Supabase Google OAuth JWTs (without custom `app_role` claims) resolve accurately from `public.user_roles`.
- **SC-003**: Newly authenticated OAuth users receive `roles: []` (`primary_role: null`) and cannot mutate or read financial tables until explicitly granted a role in `public.user_roles`.
- **SC-004**: Zero secrets (`SUPABASE_JWT_SECRET`, `SUPABASE_OAUTH_STATE_SECRET`, `ENCRYPTION_MASTER_KEY`, API keys) appear in source code, `specs/`, SSE traces, or frontend bundles.
- **SC-005**: Backend (`ruff check .`, `pytest`) and Frontend (`npm run lint`, `npm run build`) pass with zero errors after implementation.
