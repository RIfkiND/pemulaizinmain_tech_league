export type UserRole =
  | 'owner'
  | 'ops_manager'
  | 'finance_staff'
  | 'field_staff'
  | 'user'

export interface AuthPermissions {
  can_upload: boolean
  can_view_ledger: boolean
  can_run_agents: boolean
  can_approve: boolean
  can_manage_team?: boolean
  can_manage_ai_providers?: boolean
}

export interface WorkspaceSummary {
  id: string
  name: string
  business_type: string | null
  currency_code: string
  created_at: string
  updated_at: string
}

export interface PendingInvitation {
  id: string
  workspace_id: string
  workspace_name: string
  email: string
  role_code: UserRole
  status: string
  expires_at: string
  created_at: string
}

export interface WorkspaceMember {
  user_id: string
  email: string
  full_name: string
  role_code: UserRole
  assigned_at: string
}

export interface WorkspaceInvitation {
  id: string
  workspace_id: string
  workspace_name: string
  email: string
  role_code: UserRole
  status: 'PENDING' | 'ACCEPTED' | 'REVOKED' | 'EXPIRED'
  invited_by: string
  accepted_by: string | null
  accepted_at: string | null
  expires_at: string
  created_at: string
  updated_at: string
  login_url: string | null
}

export interface AuthProfile {
  id: string
  email: string
  full_name: string
  role?: UserRole | null
  primary_role: UserRole | null
  roles: UserRole[]
  permissions: AuthPermissions
  workspace?: WorkspaceSummary | null
  needs_workspace_setup?: boolean
  can_create_workspace?: boolean
  pending_invitations?: PendingInvitation[]
  created_at: string
  updated_at: string
}

export interface UserProfile {
  id: string
  email: string
  displayName: string
  role: UserRole
  createdAt: string
}

export type TransactionStatus =
  | 'processed'
  | 'needs_review'
  | 'rejected'
  | 'pending_approval'

export interface TransactionRow {
  id: string
  transactionDate: string
  description: string
  amount: number
  direction: 'income' | 'expense'
  category: string | null
  status: TransactionStatus
  source: string
}

export interface UploadBatchSummary {
  id: string
  fileName: string
  status: 'queued' | 'processing' | 'completed' | 'failed'
  totalRows: number
  acceptedRows: number
  rejectedRows: number
  uploadedAt: string
  issueSummary: string | null
}

export interface LedgerLine {
  id: string
  journalEntryId: string
  accountCode: string
  accountName: string
  debit: number
  credit: number
  memo: string | null
  transactionDate: string
}

export interface JournalEntryGroup {
  id: string
  entryDate: string
  description: string
  reference: string | null
  lines: LedgerLine[]
  postedAt: string | null
}

export interface CashflowInsight {
  id: string
  title: string
  summary: string
  periodStart: string
  periodEnd: string
  direction: 'inflow' | 'outflow' | 'net'
  amount: number
}

export interface CategoryDriver {
  category: string
  currentAmount: number
  previousAmount: number
  changeRatio: number
}

export interface PendingAction {
  id: string
  actionType: string
  summary: string
  requestedBy: string
  requestedAt: string
  status: 'pending' | 'approved' | 'rejected'
}

export interface EpisodicRule {
  id: string
  description: string
  sourceActionId: string
  createdAt: string
  updatedAt: string
  enabled: boolean
}

export interface AuditLogEntry {
  id: string
  actorId: string | null
  action: string
  entityType: string
  entityId: string | null
  occurredAt: string
  metadata: Record<string, unknown>
}

export interface AgentTraceEvent {
  id: string
  runId: string
  occurredAt: string
  kind: 'agent' | 'tool' | 'approval' | 'result' | 'error'
  actor: string
  message: string
  status: 'started' | 'completed' | 'waiting' | 'failed'
}

export interface AgentPlanRequest {
  task: string
  transactionIds: string[]
  context?: Record<string, unknown>
}

export interface WhatIfRequest {
  openingBalance: number
  monthlyInflow: number
  monthlyOutflow: number
  periodMonths: number
  inflowChangeRatio?: number
  outflowChangeRatio?: number
}

export interface WhatIfProjectionPeriod {
  period: string
  balance: number
  inflow: number
  outflow: number
}

export interface WhatIfSimulationResult {
  openingBalance: number
  closingBalance: number
  periods: WhatIfProjectionPeriod[]
  assumptions: string[]
}

export interface AiProviderSettings {
  provider: 'openai' | 'anthropic' | 'google' | 'custom'
  model: string
  isConfigured: boolean
  updatedAt: string | null
}

export interface ApiResponse<T> {
  data: T | null
  status: number
  requestId: string | null
}

export interface ProblemDetail {
  type?: string
  title?: string
  status?: number
  detail?: string
  instance?: string
  [extension: string]: unknown
}
