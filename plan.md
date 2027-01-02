# PERLICA Implementation Plan
 
**Team:** pemulaizintampil · **Competition:** Tech League 2026 · **Deadline:** 6 January 2027 · **Plan starts:** 29 December 2026
 
## 1. Goal and scope
 
PERLICA cleans messy MSME transaction data, drafts ledger entries, explains income and expense changes, and simulates what-if scenarios. No permanent financial change happens without human approval. The MVP uses synthetic data and serves a single business.
 
**Must ship:** upload and cleaning, approval gate, ledger posting, growth/downturn analysis, audit trail.
**Ship if on time:** what-if simulator, episodic memory reuse, live reasoning trace, Groq fallback.
**Out of scope:** bank or POS integration, multi-business support, PDF/Excel report export, offline mode.
 
## 2. Fix these before writing code
 
| # | Problem | Fix |
| :- | :--- | :--- |
| 1 | `Perlica.sql` uses MySQL syntax (backticks, `AUTO_INCREMENT`, inline `enum` and `COMMENT`) and will not run on Supabase. | Rewrite for PostgreSQL: identity columns, `CHECK` constraints, `COMMENT ON`. |
| 2 | `ledger.transaction_id` is `UNIQUE`, so a transaction cannot have both a debit and a credit line. | Drop it. Add `journal_id` and `line_no`; require total debit = total credit. |
| 3 | `transactions.amount` and `transaction_date` are `NOT NULL`, so incomplete raw rows cannot be stored. | Add `raw_data jsonb`. Make the fields nullable for `raw` and `ambiguous` rows only, enforced by a `CHECK`. |
| 4 | Custom `users` and `social_account` duplicate Supabase Auth and store provider tokens. | Make `users.id` reference `auth.users(id)`; drop `social_account`. |
| 5 | No Row Level Security. | Enable RLS on every table. Only the backend writes financial data. |
| 6 | `episodic_memory` allows one keyword to map to two categories. | Make `keyword` unique (case-insensitive). |
| 7 | `gemini-2.5-flash` now routes to `gemini-3.5-flash-lite`. | Set `GEMINI_MODEL=gemini-3.5-flash-lite` and retest tool calling. |
| 8 | `llama-3.3-70b-versatile` was shut down on Groq's free and developer tiers on 16 August 2026. | Set `GROQ_MODEL=openai/gpt-oss-120b`. |
| 9 | The proposal pins LangGraph 0.2.x. | Use LangGraph 1.x and pin the exact installed version. |
| 10 | The approval snippet is not atomic, trusts `approver_id` from the request, and writes a missing column (`approved_by`) to `audit_logs`. | One database function that locks the row, posts, and audits. Take the user from the JWT. |
| 11 | A 5-second timeout does not isolate LLM-generated Python. | See section 3. |
 
Model sources: [Gemini deprecations](https://ai.google.dev/gemini-api/docs/deprecations), [Groq deprecations](https://console.groq.com/docs/deprecations).
 
## 3. Design decisions
 
**Approval flow.** The graph run ends after creating a `pending_actions` row. Approval executes the stored payload directly, so no paused graph has to survive a Render restart. Status moves from `WAITING_APPROVAL` to `EXECUTED` or `REJECTED`. This replaces the LangGraph interrupt described in the proposal, so update the proposal text to match.
 
**Code execution.** Standard reports use fixed, tested pandas functions. Generated code is used only for what-if questions and unusual cleaning cases. It runs in a subprocess with an empty environment, an import allowlist, AST checks, a memory limit and a 5-second timeout. This reduces risk but is not a full sandbox; say so in the proposal.
 
**Accuracy.** Numbers come from code, never from model text. Money uses `Decimal`. Generated code can still be wrong, so cleaned totals are checked against the source rows.
 
**Auth & Workspace Onboarding (OAuth-only, single-business MVP).** Authentication MUST be OAuth-only via Supabase Auth (Google PKCE); email/password login, local signup, and password reset are out of scope. Actor/reviewer identity MUST come strictly from verified JWT claims + `public.user_roles`.
- **No workspace exists:** First authenticated OAuth user creates the single workspace (`POST /api/v1/workspace`, locked by `singleton_key = TRUE`) and atomically becomes `'owner'`.
- **Workspace exists + unexpired `PENDING` invite for verified email:** User accepts the invite (`POST /api/v1/workspace/invitations/{id}/accept`) to receive the invited role (DB-backed, no SMTP required for MVP).
- **Workspace exists + no invite:** User is provisioned as `'user'` (least-privilege default; no dead-end error) and sees a clean pending-access screen.

**Roles (5 roles in `public.roles`).**

| Action | owner | ops_manager | finance_staff | field_staff | user |
| :--- | :-: | :-: | :-: | :-: | :-: |
| Sign in (OAuth), `/auth/me`, accept/decline own invite | Yes | Yes | Yes | Yes | Yes |
| Upload transactions | Yes | Yes | Yes | Yes | No |
| View ledger and insights | Yes | Yes | Yes | No | No |
| Approve or reject | Yes | Yes | No | No | No |
| Invite non-owner members & view members | Yes | Yes | No | No | No |
| Manage AI providers, workspace settings & member roles | Yes | No | No | No | No |
 
## 4. Schedule
 
| Date | Work | Done when | Owner |
| :--- | :--- | :--- | :--- |
| 29 Dec | Schema migration, RLS, role seed | Migration runs on a clean Supabase project | Royhan, Ade |
| 29–30 Dec | FastAPI skeleton, auth, upload, seed data | A messy CSV is stored as raw rows | Rifki; seed: Royhan, Ade |
| 30–31 Dec | Data Engineer Agent, approval function | Approve posts a balanced journal exactly once | Rifki |
| 31 Dec–1 Jan | Economist and Business Advisor agents, SSE | Six-month analysis returns figures and causes | Rifki |
| 31 Dec–2 Jan | Frontend: upload, approval inbox, trace, charts, audit | Full flow works in the browser | Fabian |
| 3 Jan | Deploy to Vercel and Render, Groq fallback | Live URL passes the demo script | All |
| 4 Jan | Tests, bug fixes, feature freeze | Acceptance checks pass | All |
| 5 Jan | Proposal, ERD, screenshots, poster, video, originality letter | All files ready | All |
| 6 Jan | Upload and verify (buffer) | Submission confirmed | All |
 
If 31 December ends without a working approval flow, cut the what-if simulator and live trace first.
 
## 5. Build prompts
 
Give these to an AI coding tool one at a time, with this file and `README.md` as context. Review and test each diff before the next.
 
**P1 · Schema**
> Convert `Perlica.sql` into `supabase/migrations/0001_init_perlica.sql` for PostgreSQL. Apply fixes 1–6 from plan.md. Seed the roles owner, ops_manager, field_staff and finance_staff. Return a unified diff only.
 
**P2 · API foundation**
> Create the FastAPI app in `app/` with settings, database access, Supabase JWT verification and a role dependency. Add `POST /api/v1/transactions/upload` for CSV/XLSX that stores each row unchanged in `raw_data` with status `raw`. Limit file size and row count. Include tests.
 
**P3 · Self-healing**
> Add the Data Engineer node in LangGraph: normalize dates and currency, flag duplicates, validate, and retry at most 3 times. Never invent a missing value; mark the row `ambiguous` and create a `clarify_transaction` pending action. Apply `episodic_memory` rules before asking. Test with the seed data.
 
**P4 · Approval gate**
> Write a PostgreSQL function `approve_action(action_id, reviewer_id)` that locks the pending row, checks its status, posts balanced ledger lines and writes `audit_logs` in one transaction. Expose approve and reject endpoints that take the reviewer from the JWT. Only the backend may execute the function. Test double approval, forbidden roles and unbalanced journals.
 
**P5 · Analysis**
> Add the Economist and Business Advisor nodes. Calculate totals, net profit and growth with `Decimal` in fixed functions, attribute each change to categories, and have the model only explain the computed figures. Handle a zero previous period. Store recommendations as pending actions.
 
**P6 · What-if and trace**
> Add `POST /api/v1/agent/what-if` using the restricted runner in section 3, and stream agent steps and tool calls over SSE. Never expose secrets or raw prompts in the stream. Test blocked imports, file access and timeouts.
 
## 6. Acceptance checks
 
- First authenticated OAuth user creates the single workspace and becomes `owner`; a second creation attempt returns `409 Conflict`.
- Uninvited OAuth users auto-receive `user` role and receive `403` on financial/admin endpoints; accepting an email invite atomically upgrades their single active role.
- `ops_manager` cannot invite `owner`; demoting the last remaining `owner` returns `409 Conflict`.
- A messy CSV is cleaned, and unclear rows are asked about rather than guessed.
- Approving the same action twice posts only once.
- A field_staff user cannot approve.
- Every posted journal balances and has an audit entry.
- Analysis totals match an independent spreadsheet calculation.
- A resolved keyword is not asked about again.
- The demo works when the primary model call fails.
 
## 7. Submission checklist
 
- [ ] Replace the diagram, screenshot and ERD placeholders in the proposal
- [ ] Check page limits against the guidebook
- [ ] Update model names, LangGraph version, table count and approval flow in the proposal
- [ ] Replace "zero hallucination" and "100% accuracy" with claims the tests support
- [ ] Measure the 45-minute to 5-minute and 15-second targets, or label them as targets
- [ ] Public GitHub repository without secrets
- [ ] Wake the Render service before any demo (free instances sleep when idle)
 