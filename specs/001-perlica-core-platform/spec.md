# Feature Specification: PERLICA Core Platform (Autonomous MSME Data Treatment, Bookkeeping, Causal Diagnostics & HITL Governance)

**Feature Branch**: `001-perlica-core-platform`

**Created**: 2026-12-30

**Status**: Draft

**Input**: User description: "Create the full feature specification from @PRD_PERLICA.md covering: autonomous self-healing data treatment for messy raw transactions, double-entry ledger drafting, income/expense growth and downturn causal analysis, what-if Python sandbox simulation, real-time SSE Glass-Box reasoning trace, episodic memory, and HITL approval gates."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Autonomous Self-Healing Data Treatment for Messy Raw Transactions (Priority: P1)

Field staff, finance staff, operations managers, or business owners upload raw daily transaction spreadsheets (CSV or Excel) or submit manual daily field records containing messy, real-world formatting such as mixed Indonesian Rupiah notations (`"Rp 1.250rb"`, `"1,25 jt"`, `"1250000"`), inconsistent date formats (`"28/12/2026"`, `"28 Des 2026"`), duplicate rows, missing amounts, or vague descriptions. The system preserves every raw record verbatim, runs an autonomous self-healing cleaning pipeline capped at 3 retry attempts, detects duplicates, applies previously learned categorization rules, and flags incomplete or unclear rows as ambiguous for human clarification without ever fabricating missing numbers.

**Why this priority**: Messy field records are the root bottleneck for Indonesian distribution MSMEs (UMKM), consuming ~45 minutes per day in manual reconciliation and causing generic assistants to fail. Reliable, lossless ingestion and cleaning is the prerequisite for accurate bookkeeping and financial diagnostics.

**Independent Test**: Upload a messy sample spreadsheet containing mixed currency formats, mixed date formats, exact duplicates, an ambiguous description, and a row with a missing amount; verify that every raw row is preserved, valid rows are normalized accurately, duplicates are flagged, missing/unclear rows are marked ambiguous with zero guessed figures, and the cleaning loop never exceeds 3 retry attempts.

**Acceptance Scenarios**:

1. **Given** an authenticated user uploads a spreadsheet with mixed Rupiah formats (`"Rp 2.450.000"`, `"350rb"`, `"1,2 jt"`) and mixed dates (`"28/12/2026"`, `"28 Des 2026"`), **When** the autonomous cleaning pipeline completes, **Then** every valid row is normalized to an exact monetary amount and standard calendar date while retaining the original raw values for side-by-side comparison.
2. **Given** an uploaded batch contains duplicate entries (either within the same file or matching an existing transaction), **When** cleaning runs, **Then** duplicate rows are flagged as duplicates linked to the original record and excluded from draft journal creation.
3. **Given** an uploaded row has a missing/unparseable amount or an unrecognized description not covered by learned categorization rules, **When** cleaning runs, **Then** the system does NOT fabricate a number or guess a category; it marks the row as ambiguous and creates a clarification request in the Approval Inbox.
4. **Given** an uploaded file contains non-standard formatting that fails initial parsing, **When** the self-healing loop retries normalization, **Then** it uses prior validation errors to correct its parsing strategy and terminates after at most 3 retry attempts, surfacing a structured summary if rows still fail.
5. **Given** an uploaded file exceeds the maximum allowed file size (5 MB) or row count (2,000 rows), **When** the user submits the upload, **Then** the system rejects the upload with a clear, actionable error message and reference identifier before processing.

---

### User Story 2 - Human-in-the-Loop (HITL) Approval Gate, Double-Entry Ledger Posting & Episodic Memory (Priority: P1)

Every cleaned transaction generates a balanced double-entry journal draft (total debits equal total credits), and every ambiguous transaction or policy proposal enters the Approval Inbox in a waiting state rather than modifying permanent company books directly. Business Owners and Operations Managers inspect the agent's reasoning and pre-posting preview, then approve or reject each item. Approving a journal draft posts balanced permanent entries to the General Ledger atomically (preventing duplicate posting under repeated clicks) and writes an immutable entry to the Audit Trail. Approving an ambiguous transaction clarification updates the transaction and optionally saves the keyword-to-category rule into Episodic Memory so future uploads recognize matching descriptions automatically.

**Why this priority**: Human accountability and balanced double-entry integrity are non-negotiable for MSME financial governance. Without atomic approval gating and episodic memory, AI automation risks corrupting official books and repeating the same clarification questions every period.

**Independent Test**: Stage a balanced journal draft, an unbalanced journal draft, and an ambiguous transaction clarification; verify that only Business Owners and Operations Managers can approve or reject them, that double-clicking approve posts the balanced journal exactly once, that the unbalanced draft is rejected with zero ledger writes, that every decision is recorded permanently in the Audit Trail, and that saving a clarification keyword causes a subsequent matching upload to categorize automatically.

**Acceptance Scenarios**:

1. **Given** a cleaned transaction has produced a balanced journal draft in the Approval Inbox, **When** a Business Owner or Operations Manager clicks Approve, **Then** the journal is posted to the General Ledger with verified debit-equals-credit balance, the source transaction is marked verified, the approval item transitions to Executed, and an immutable human-actor record is added to the Audit Trail.
2. **Given** a Business Owner or Operations Manager submits two simultaneous approval requests for the same waiting item, **When** the system processes both requests, **Then** exactly one approval succeeds and posts the journal once, while the second request is safely rejected as already processed.
3. **Given** a journal draft has unequal total debits and total credits, **When** approval is attempted, **Then** the system rejects the posting with a clear validation error and writes zero entries to the General Ledger.
4. **Given** an ambiguous transaction (e.g., `"Transfer Pak Slamet"`) is awaiting clarification, **When** a Business Owner or Operations Manager selects a category, enters a trigger keyword, enables saving to Episodic Memory, and approves, **Then** the rule is stored case-insensitively and a subsequent upload containing that keyword is categorized automatically without creating a new clarification request.
5. **Given** a Finance Staff or Field Staff member attempts to approve or reject any item in the Approval Inbox, **When** the action is submitted, **Then** the system denies the action with an authorization error and leaves the item unchanged.
6. **Given** entries exist in the General Ledger or Audit Trail, **When** any user views the General Ledger, **Then** they can inspect grouped balanced journals, verify total debits equal total credits, and export the active ledger view as a real downloadable CSV file; permanent ledger and audit records cannot be altered or deleted.

---

### User Story 3 - Multi-Period Growth & Downturn Causal Analysis and Policy Recommendations (Priority: P2)

Business Owners, Operations Managers, and Finance Staff view multi-month cashflow trends and issue high-level diagnostic instructions (such as investigating why current-month profit declined over the past 6 months). The system decomposes the instruction into ordered analytical steps, computes exact periodic income, expense, net profit, profit margin, month-over-month percentage change, and top causal category drivers using deterministic fixed-precision arithmetic, presents a causal narrative strictly grounded in those computed figures, and stages concrete cost-efficiency or budget policy recommendations in the Approval Inbox.

**Why this priority**: MSME owners frequently discover cashflow downturns too late because they lack rapid cross-period comparisons and root-cause attribution. Grounding causal explanations in exact deterministic math delivers immediate decision-making value without hallucinated figures.

**Independent Test**: Seed 6 months of verified transactions with a known downturn in the 6th month driven by specific cost increases and revenue drops; run a diagnostic plan request and verify that all periodic totals, growth/downturn classifications, and ranked causal drivers match independent manual calculations exactly, and that resulting policy recommendations are staged in the Approval Inbox rather than applied automatically.

**Acceptance Scenarios**:

1. **Given** 6 months of verified transaction data exist with a profit decline in the latest month, **When** an authorized user views the Cashflow Overview or triggers a diagnostic plan, **Then** the system displays exact income, expense, net profit, margin, month-over-month change, trend status (`growth`, `downturn`, or `stable`), and ranked category drivers explaining the profit variance in both currency and percentage terms.
2. **Given** the diagnostic workflow generates efficiency or budget recommendations, **When** the run completes, **Then** each recommendation includes an estimated monetary impact computed by deterministic code and is staged in the Approval Inbox in `Waiting Approval` status.
3. **Given** the user switches the dashboard period filter between 3 months and 6 months, **When** the filter changes, **Then** both the trend chart and underlying summary metrics update accurately to reflect the selected range.
4. **Given** the prior comparison period has zero net profit or zero income (or only a single period of data exists), **When** growth metrics are calculated, **Then** the system avoids divide-by-zero errors, leaves percentage growth unset, and reports absolute currency change clearly.

---

### User Story 4 - Isolated What-If Scenario Simulation (Priority: P2)

Business Owners, Operations Managers, and Finance Staff explore forward-looking business decisions by adjusting scenario parameters (such as fuel/logistics cost efficiency percentage, wholesale selling price percentage, or sales volume change) or entering a custom scenario question. The system computes baseline versus projected outcomes inside an isolated computational sandbox with strict security boundaries and a 5-second execution timeout, renders a side-by-side comparison and projection chart, and allows users to submit a chosen scenario as a draft budget policy to the Approval Inbox.

**Why this priority**: Before approving price adjustments or cost-cutting policies, MSME owners need trustworthy quantitative projections that are both mathematically exact and safe from unsafe dynamic code execution.

**Independent Test**: Run a what-if simulation adjusting logistics costs and selling prices; verify that baseline vs. projected income, expense, net profit, and delta match exact arithmetic, verify that an unsafe or infinite-loop calculation is safely blocked or terminated within 5 seconds without disrupting the application, and verify that submitting the scenario stages a draft policy in the Approval Inbox.

**Acceptance Scenarios**:

1. **Given** historical baseline cashflow data exists, **When** an authorized user adjusts logistics cost efficiency, selling price, or sales volume parameters and runs the simulation, **Then** the system displays exact Baseline Net Profit, Projected Net Profit, and currency/percentage impact delta alongside a visual comparison chart.
2. **Given** a user submits a natural-language what-if scenario question, **When** the system translates and executes the calculation in the isolated sandbox, **Then** the returned figures are computed deterministically inside the sandbox rather than estimated in free-form text.
3. **Given** a calculation script attempts forbidden system, file, network, or introspective operations, **When** the sandbox validates the script before execution, **Then** execution is deterministically rejected with a safe error message.
4. **Given** a calculation script enters a long-running or infinite loop, **When** execution reaches the 5-second limit, **Then** the sandbox terminates the execution cleanly and returns a safe timeout notice without degrading service availability for other users.

---

### User Story 5 - Real-Time Glass-Box Reasoning Trace & Model Resilience (Priority: P3)

While autonomous cleaning, diagnostic planning, or what-if simulations execute, users watch a live chronological Glass-Box Reasoning Trace showing each specialist role's step, invoked analytical operation, timestamp, self-healing retry warnings, backup-model fallback indicators, and links to newly created approval items. If the primary reasoning engine fails or times out, the system automatically switches to a backup reasoning engine so the workflow completes uninterrupted.

**Why this priority**: Live transparency builds owner trust in AI-assisted accounting, and automatic model fallback prevents live operational or competition demo failures during external provider outages.

**Independent Test**: Trigger a diagnostic analysis run and verify that real-time trace steps appear in sequential order, contain zero leaked secrets or internal system prompts, and replay cleanly for completed runs; then simulate a primary reasoning provider outage and verify that the backup provider completes the run while recording a fallback indicator in the trace.

**Acceptance Scenarios**:

1. **Given** an authorized user starts a diagnostic analysis or simulation, **When** the workflow executes, **Then** the Glass-Box Reasoning Trace streams ordered events in real time displaying the active specialist role, operation name, timestamp, concise reasoning summary, and final status.
2. **Given** a reasoning run has already completed, **When** a user opens or reconnects to that run's trace, **Then** the complete recorded sequence of trace events replays in order.
3. **Given** the primary reasoning provider times out or returns a service error, **When** an agent step runs, **Then** the system automatically switches to the backup reasoning provider, emits a fallback-triggered trace event, and completes the workflow without failing the user request.
4. **Given** any trace event is emitted or stored, **When** the event payload is inspected, **Then** it contains zero API credentials, database connection secrets, or raw internal system prompts.

---

### User Story 6 - Role-Based Access Control & Competition Demo Onboarding (Priority: P3)

Users authenticate into PERLICA and experience a workspace tailored strictly to their assigned role (`Business Owner`, `Operations Manager`, `Finance Staff`, or `Field Staff`). Field Staff are routed directly to transaction upload and can only view their own submissions; Finance Staff can view company books, insights, and approval queues in read-only mode; Business Owners and Operations Managers have full analytical and approval authority. In demo mode, evaluators can switch across all four realistic MSME user profiles in a single click.

**Why this priority**: Clear role separation reflects real MSME organizational structures (preventing field collectors from viewing company profit statements or approving journals) and enables rapid end-to-end evaluation across all personas.

**Independent Test**: Sign in as each of the four roles and verify navigation visibility, data isolation (Field Staff cannot view another user's uploads or the General Ledger), read-only enforcement for Finance Staff on the Approval Inbox, and full approval permissions for Business Owner and Operations Manager.

**Acceptance Scenarios**:

1. **Given** a Field Staff user signs in, **When** the workspace loads, **Then** they are directed to the transaction upload view, see only their own uploaded transactions, and receive a clear Access Restricted screen if they attempt to open company-wide books or the Approval Inbox.
2. **Given** a Finance Staff user signs in, **When** they open the Approval Inbox, **Then** they can inspect waiting drafts and reasoning but approval and rejection controls are disabled with a clear notice that only the Business Owner or Operations Manager can approve.
3. **Given** the application is running in demo mode, **When** an evaluator selects any of the four preset demo personas on the login screen or workspace switcher, **Then** the session switches cleanly to that persona with matching role permissions and navigation.

---

### Edge Cases

- **Missing or Unparseable Values:** What happens when a spreadsheet row has a blank amount, negative/zero amount, invalid date, or non-currency text? The raw row MUST be preserved verbatim, marked `ambiguous`, and queued for human clarification without fabricating any value.
- **Unbounded Self-Healing Retries:** What happens when malformed data still fails validation after 3 cleaning iterations? The loop MUST halt at iteration 3, mark the batch status appropriately (`needs_clarification` or `failed`), and present structured validation diagnostics.
- **Concurrent Double-Approval:** What happens when two approvers (or double-clicks) submit approval for the same `Waiting Approval` item simultaneously? Row-level locking MUST ensure only the first request executes and posts to the ledger; the second MUST fail cleanly as already processed.
- **Unbalanced Journal Drafts:** What happens if a journal draft differs between total debits and total credits by even Rp 0.01? Approval MUST abort atomically with zero rows written to the ledger.
- **Spoofed Approver Identity:** What happens if a client attempts to submit another user's identifier as the approver? The system MUST ignore client-supplied approver fields and enforce identity strictly from the authenticated session.
- **Divide-by-Zero in Trend Analysis:** What happens when a prior period has zero income, zero profit, or no historical data? Growth percentage MUST be reported as unavailable rather than crashing, while showing absolute currency deltas.
- **Sandbox Abuse & Runaway Loops:** What happens when dynamic simulation code attempts filesystem/OS/network access or runs an infinite loop? Pre-execution validation MUST block forbidden operations, and the 5-second timeout MUST kill runaway processes safely.
- **Duplicate Episodic Memory Keywords:** What happens when a reviewer saves a rule for a keyword that differs only by letter casing or surrounding whitespace (e.g., `"  pak slamet "` vs `"Pak Slamet"`)? The system MUST update the existing case-insensitive rule rather than creating conflicting duplicates.
- **Oversized or Corrupt Files:** What happens when an uploaded file exceeds 5 MB, exceeds 2,000 rows, or has an unsupported format? The system MUST reject it immediately with a structured error message and request identifier.
- **Primary Reasoning Provider Outage:** What happens when the primary AI provider is rate-limited or unreachable? The system MUST automatically switch to the backup provider and log the fallback event.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 (OAuth-Only Auth, Single-Workspace Onboarding & 5-Role RBAC):** System MUST authenticate users via Supabase OAuth only (email/password login, signup, and password reset are out of scope) and enforce five distinct roles (`owner`, `ops_manager`, `finance_staff`, `field_staff`, `user`) across both user interface navigation and server-side data access. When no workspace exists, the first authenticated OAuth user creates the single business workspace and atomically becomes `owner`; when a workspace exists, uninvited new OAuth users default to `user` (least-privilege; MUST NOT upload, view ledger/insights, approve/reject, manage AI providers, or invite members) until they accept an email-matched `PENDING` invitation. `field_staff` remains restricted strictly to their own transaction submissions.
- **FR-002 (Lossless Raw Transaction Ingestion):** System MUST accept CSV/Excel uploads (up to 5 MB and 2,000 rows) and manual daily field entries, persisting every raw row verbatim prior to any cleaning or transformation.
- **FR-003 (Autonomous Self-Healing Cleaning):** System MUST normalize varied Indonesian currency strings and date formats into exact fixed-precision monetary amounts and standard dates, detect intra-batch and cross-batch duplicates, and cap autonomous self-healing retries at a maximum of 3 attempts per batch.
- **FR-004 (Zero Fabrication on Ambiguity):** System MUST NOT guess or fabricate missing amounts, dates, or uncertain categories; rows failing deterministic normalization or rule matching MUST be marked `ambiguous` and staged as clarification requests.
- **FR-005 (Double-Entry Journal Drafting):** System MUST generate balanced double-entry journal drafts (at least two lines with positive amounts where total debits equal total credits) for cleaned transactions and stage them in the Approval Inbox rather than posting directly to the General Ledger.
- **FR-006 (Mandatory HITL Atomic Approval Gate):** System MUST hold all permanent ledger postings, transaction clarifications, budget adjustments, and policy recommendations in a `Waiting Approval` queue and MUST execute them ONLY upon explicit approval by an `owner` or `ops_manager` using an atomic, race-safe operation that prevents double-execution and enforces debit-equals-credit balance.
- **FR-007 (Rejection Workflow):** System MUST allow `owner` and `ops_manager` users to reject any waiting item with an optional rejection reason, transitioning the item to `Rejected` without modifying permanent books.
- **FR-008 (Episodic Memory Learning):** System MUST persist confirmed keyword-to-category rules (uniquely normalized by lowercase trimmed keyword) when requested during transaction clarification, and MUST apply stored rules automatically on subsequent uploads ordered by most specific match first.
- **FR-009 (Immutable General Ledger & Audit Trail):** System MUST prevent modification or deletion of approved General Ledger entries and Audit Trail records, recording every approval, rejection, and completed agent workflow with actor type (`human` or `ai_agent`), actor identity, event name, timestamp, and details.
- **FR-010 (Zero-Hallucination Financial Diagnostics):** System MUST compute all periodic totals, net profit, margins, month-over-month percentage changes, trend classifications (`growth` > +2%, `downturn` < -2%, else `stable`), and ranked per-category causal drivers using deterministic fixed-precision arithmetic, constraining narrative explanations strictly to those computed figures.
- **FR-011 (Task Decomposition & Policy Drafting):** System MUST decompose high-level owner diagnostic instructions into ordered analytical steps and stage concrete efficiency or budget policy recommendations in the Approval Inbox with code-computed monetary impact estimates.
- **FR-012 (Isolated What-If Scenario Simulation):** System MUST execute structured and natural-language what-if projections inside an isolated computational sandbox enforcing pre-execution safety validation, zero system/file/network access, and a strict 5-second timeout, returning exact baseline vs. projected comparisons.
- **FR-013 (Real-Time Glass-Box Reasoning Trace):** System MUST stream chronological reasoning trace events in real time for active agent runs and replay stored traces for completed runs, including agent role, event type, operation name, retry/fallback indicators, and concise summaries free of sensitive credentials or raw system prompts.
- **FR-014 (Automatic Reasoning Provider Fallback):** System MUST automatically fail over from the primary reasoning provider to the backup provider on timeout, rate limit, or error, recording the fallback indicator in the run record and reasoning trace.
- **FR-015 (Operational Reporting & Export):** System MUST present all monetary amounts, balances, percentages, codes, and timestamps in aligned tabular numerals, support four mandatory view states (ideal, loading, empty, and error with reference ID) on every data screen, and provide real CSV export for the active General Ledger view.
- **FR-016 (Single Source of Truth Design System — `perlica_design.md`):** All frontend components, pages, and global styles MUST strictly follow `perlica_design.md` ("Pixel Market" design system) as the single source of truth for color palette (`#0099FF`, `#57C1FF`, `#BCE6FF`, `#F2FAFF`, `#FFFFFF`, `#0B0D10`, `#292A2D`, `#006BB8`, `#ECEDEE`, semantic emerald/rose/amber/AI-processing tokens, `#0B1120` Glass-Box trace panel, and Recharts series colors), typography (`Plus Jakarta Sans` with `tabular-nums`, `IBM Plex Mono`, and `Pixelify Sans` for logo only), pixel-usage boundaries (pixels decorate only where Section 8 allows; never on financial tables, ledger, approval inbox, or charts), component states, visible focus outlines, and responsive layout rules (e.g., 144px mobile skyline).
- **FR-017 (Global Token Mapping & Removal of Legacy `App.css`):** Default/legacy `frontend/src/App.css` styles are deprecated and have been removed from `frontend/`. All global styling MUST live in `frontend/src/index.css` (or `globals.css`) with CSS custom properties and Tailwind CSS theme tokens mapped directly to `perlica_design.md` rather than ad-hoc CSS files. Any new UI view or component added in future tasks MUST reference `perlica_design.md` and MUST NOT reintroduce `App.css`.

### Key Entities *(include if feature involves data)*

- **User, Workspace, Invitation & Role Assignment:** Represents an authenticated MSME team member (full name, email, active role among `owner`, `ops_manager`, `finance_staff`, `field_staff`, `user`), the single business workspace (`public.workspaces` locked by `singleton_key = TRUE`), and email-based invitations (`public.workspace_invitations` with lifecycle `PENDING -> ACCEPTED | REVOKED | EXPIRED`).
- **Upload Batch:** Represents a single file or manual upload job (uploader, source filename, row counts by outcome — total, cleaned, ambiguous, duplicate, failed — self-healing retry count 0–3, batch status, timestamps).
- **Transaction:** Represents a single field financial record preserving raw source payload alongside normalized date, type (`income`/`expense`), category, description, raw amount text, exact numeric amount, duplicate reference, validation status (`raw`, `cleaned`, `ambiguous`, `duplicate`, `verified`, `rejected`), and cleaning notes.
- **Ledger Entry:** Represents an immutable line within a balanced double-entry journal (shared journal identifier, line number, optional source transaction reference, entry date, account code, account name, entry type `debit`/`credit`, positive exact amount, category, notes, approver, approval timestamp).
- **Cashflow Insight:** Represents a periodic financial diagnostic snapshot (period label, date range, total income, total expense, net profit, growth rate percentage, trend status `growth`/`downturn`/`stable`, ranked causal drivers, causal narrative, generation timestamp).
- **Pending Action:** Represents a staged HITL governance item awaiting human decision (run reference, action type `approve_ledger` / `clarify_transaction` / `adjust_budget` / `policy_recommendation`, optional target transaction, structured payload, agent reasoning, status `WAITING_APPROVAL` / `EXECUTED` / `REJECTED`, requesting agent, reviewer, review notes, timestamps).
- **Episodic Memory Rule:** Represents a durable human-confirmed categorization rule (case-insensitive unique keyword, assigned category, optional default account code, rule description, source action reference, creator, timestamp).
- **Audit Log:** Represents an immutable, append-only governance event (optional action reference, actor type `human`/`ai_agent`, actor or agent identity, event name, structured details, timestamp).
- **Agent Run:** Represents a tracked multi-agent execution session (requester, run type `upload_heal` / `diagnostic_plan` / `what_if`, instruction, run status, model used, fallback flag, structured result summary, ordered reasoning trace events, timestamps).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001 (Cleaning Accuracy & Zero Fabrication):** 100% of valid messy currency and date rows in test field spreadsheets are normalized accurately within at most 3 self-healing retries, and 100% of rows with missing amounts or unresolvable categories are held as `ambiguous` with zero fabricated figures.
- **SC-002 (Arithmetic Fidelity):** 100% of computed periodic totals, net profit figures, profit margins, month-over-month percentage changes, causal driver deltas, and what-if projections match independent manual spreadsheet calculations exact to Rp 0.01.
- **SC-003 (Idempotent & Balanced Approval Integrity):** Under concurrent duplicate approval requests for the same pending item, 100% of trials result in exactly one ledger posting and one clean conflict rejection; 100% of posted journals satisfy exact total debit equal to total credit; 0% of unbalanced drafts enter the General Ledger.
- **SC-004 (Role & Governance Enforcement):** 100% of approval or rejection attempts by `finance_staff` or `field_staff` are denied, and 100% of `field_staff` attempts to access company-wide books or other users' uploads are blocked.
- **SC-005 (Episodic Memory Automation):** After a reviewer clarifies a transaction keyword and saves it to Episodic Memory, 100% of subsequent uploads containing that keyword (regardless of letter case) map to the confirmed category automatically without generating a repeat clarification prompt.
- **SC-006 (Sandbox Containment & Responsiveness):** 100% of unsafe simulation scripts (attempting file, OS, network, or introspective access) are rejected prior to execution, and 100% of runaway/infinite loops terminate within 5.5 seconds without interrupting other users.
- **SC-007 (Trace Transparency & Provider Resilience):** 100% of agent runs emit ordered Glass-Box trace events containing zero leaked secrets, and 100% of simulated primary reasoning provider outages fail over seamlessly to the backup provider without breaking the end-to-end user flow.
- **SC-008 (Operational Time Savings):** Field-to-ledger reconciliation for a typical 25-row messy daily field recap completes end-to-end (upload, self-healing, review, and approval) in under 3 minutes compared to the ~45-minute manual baseline.
- **SC-009 (Design System & Styling Compliance):** `frontend/src/App.css` is completely removed with zero imports or reintroductions across `frontend/`, `frontend/src/index.css` and Tailwind CSS theme tokens map 1:1 to `perlica_design.md`, and 100% of frontend views and components conform to `perlica_design.md` color, typography, component state, and responsive rules.

## Assumptions

- **Synthetic Demo Data Only:** All ingestion, 6-month historical analytics (July–December 2026 for a representative Indonesian distribution MSME, UD Berkah Jaya Distribusi), and evaluation scenarios use synthetic datasets; live bank feeds, physical POS hardware integrations, and tax-filing exports are explicitly out of scope for the MVP.
- **Currency & Locale:** Monetary amounts default to Indonesian Rupiah (`IDR`) using standard Indonesian formatting conventions, with timestamps displayed in Western Indonesian Time (WIB).
- **Single-Company Workspace Scope:** The MVP operates for a single MSME business unit with role-based access control across its 4 internal staff roles rather than multi-tenant SaaS billing.
- **Demo Mode Convenience:** A configurable demo mode allows competition judges to switch across all four user personas quickly without manually provisioning credentials, while full authenticated sessions remain supported for live operation.
- **Resource Envelope:** All workflows are bounded (max 5 MB upload, max 2,000 rows per batch, max 3 self-healing retries, 5-second simulation timeout) so the platform remains stable and responsive within free-tier hosting constraints ahead of the January 6, 2027 competition deadline.
