import { useMemo, useState } from 'react'
import { formatWibDateTime } from '../../../lib/formatters'
import type { EpisodicRule, PendingAction } from '../../../types/contracts'
import { EmptyState } from '../../shared/EmptyState'
import { ErrorBanner } from '../../shared/ErrorBanner'
import { Badge, type BadgeTone } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { Select } from '../../ui/Select'
import { Skeleton } from '../../ui/Skeleton'
import { Table } from '../../ui/Table'

interface ApprovalsQueueSectionProps {
  initialActions: PendingAction[]
  initialRules: EpisodicRule[]
  canApprove?: boolean
  isLoading?: boolean
  onApprove?: (id: string) => Promise<void>
  onReject?: (id: string) => Promise<void>
  onReload?: () => Promise<void>
}

const ACTION_TYPE_LABELS: Record<string, string> = {
  approve_ledger: 'Approve ledger',
  post_ledger: 'Post ledger',
  clarify_transaction: 'Clarify transaction',
  policy_recommendation: 'Policy recommendation',
  budget_recommendation: 'Budget recommendation',
}

const STATUS_BADGE_MAP: Record<PendingAction['status'], { label: string; tone: BadgeTone }> = {
  pending: { label: 'Pending', tone: 'warning' },
  approved: { label: 'Approved', tone: 'positive' },
  rejected: { label: 'Rejected', tone: 'critical' },
}

export function ApprovalsQueueSection({
  initialActions,
  initialRules,
  canApprove = true,
  isLoading = false,
  onApprove,
  onReject,
  onReload,
}: ApprovalsQueueSectionProps) {
  const [overrides, setOverrides] = useState<Record<string, 'approved' | 'rejected'>>({})
  const [statusFilter, setStatusFilter] = useState<'all' | PendingAction['status']>('all')
  const [busyId, setBusyId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const actions = useMemo(
    () =>
      initialActions.map((item) =>
        overrides[item.id] ? { ...item, status: overrides[item.id] } : item,
      ),
    [initialActions, overrides],
  )
  const rules = initialRules

  const filteredActions = useMemo(() => {
    if (statusFilter === 'all') return actions
    return actions.filter((action) => action.status === statusFilter)
  }, [actions, statusFilter])

  const pendingCount = useMemo(
    () => actions.filter((action) => action.status === 'pending').length,
    [actions],
  )

  async function handleDecision(id: string, nextStatus: 'approved' | 'rejected'): Promise<void> {
    setError(null)
    setBusyId(id)
    try {
      if (nextStatus === 'approved' && onApprove) {
        await onApprove(id)
      } else if (nextStatus === 'rejected' && onReject) {
        await onReject(id)
      }
      setOverrides((prev) => ({ ...prev, [id]: nextStatus }))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Approval action failed.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="w-full max-w-xs">
          <Select
            id="approvals-status-filter"
            label="Filter by decision status"
            onChange={(event) =>
              setStatusFilter(event.currentTarget.value as 'all' | PendingAction['status'])
            }
            value={statusFilter}
          >
            <option value="all">All actions ({actions.length})</option>
            <option value="pending">Pending ({pendingCount})</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
          </Select>
        </div>
        {onReload && (
          <Button onClick={() => void onReload()} variant="secondary">
            Refresh queue
          </Button>
        )}
      </div>

      {error && (
        <ErrorBanner
          message={error}
          onDismiss={() => setError(null)}
          title="Approval action failed"
        />
      )}

      {isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-24" label="Loading approval queue" />
          <Skeleton className="h-24" label="Loading episodic rules" />
        </div>
      ) : (
        <>
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Governance Action Queue
                </h2>
                <p className="text-sm text-[var(--text-secondary)]">
                  Human-in-the-loop sign-off for ledger postings, ambiguous memos, and spending caps.
                </p>
              </div>
              <Badge tone={pendingCount > 0 ? 'warning' : 'positive'}>
                <span className="tabular-nums">{pendingCount} pending</span>
              </Badge>
            </div>

            {filteredActions.length === 0 ? (
              <EmptyState
                action={
                  <Button onClick={() => setStatusFilter('all')} variant="secondary">
                    Show all actions
                  </Button>
                }
                description="No governance actions match the current status filter."
                title="Queue is clear"
              />
            ) : (
              <Table caption="Pending governance actions">
                <thead>
                  <tr>
                    <th scope="col">Type</th>
                    <th scope="col">Summary</th>
                    <th scope="col">Requested By</th>
                    <th scope="col">Requested At</th>
                    <th scope="col">Status</th>
                    <th scope="col">Decision</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredActions.map((item) => {
                    const statusMeta = STATUS_BADGE_MAP[item.status]
                    const isItemBusy = busyId === item.id
                    return (
                      <tr key={item.id}>
                        <td>
                          <Badge tone="info">
                            {ACTION_TYPE_LABELS[item.actionType] ?? item.actionType}
                          </Badge>
                        </td>
                        <td className="text-sm text-[var(--text-primary)]">{item.summary}</td>
                        <td className="text-sm text-[var(--text-secondary)]">{item.requestedBy}</td>
                        <td className="text-sm tabular-nums text-[var(--text-secondary)]">
                          {formatWibDateTime(item.requestedAt)}
                        </td>
                        <td>
                          <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                        </td>
                        <td>
                          {item.status === 'pending' ? (
                            canApprove ? (
                              <div className="flex flex-wrap gap-2">
                                <Button
                                  disabled={isItemBusy}
                                  onClick={() => void handleDecision(item.id, 'approved')}
                                  variant="primary"
                                >
                                  {isItemBusy ? 'Saving...' : 'Approve'}
                                </Button>
                                <Button
                                  disabled={isItemBusy}
                                  onClick={() => void handleDecision(item.id, 'rejected')}
                                  variant="quiet"
                                >
                                  Reject
                                </Button>
                              </div>
                            ) : (
                              <span className="text-xs text-[var(--text-muted)]">
                                Owner / Ops Manager required
                              </span>
                            )
                          ) : (
                            <span className="text-xs text-[var(--text-muted)]">
                              Decision recorded
                            </span>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </Table>
            )}
          </Card>

          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Episodic Memory Rules
                </h2>
                <p className="text-sm text-[var(--text-secondary)]">
                  Learned classification and escalation policies derived from prior owner decisions.
                </p>
              </div>
              <Badge tone="neutral">
                <span className="tabular-nums">{rules.length} active</span>
              </Badge>
            </div>
            {rules.length === 0 ? (
              <EmptyState
                description="Confirmed transaction rules saved by reviewers appear here and are reused automatically."
                title="No episodic rules yet"
              />
            ) : (
              <Table caption="Episodic governance rules">
                <thead>
                  <tr>
                    <th scope="col">Rule Description</th>
                    <th scope="col">Source</th>
                    <th scope="col">State</th>
                  </tr>
                </thead>
                <tbody>
                  {rules.map((rule) => (
                    <tr key={rule.id}>
                      <td className="text-sm text-[var(--text-primary)]">{rule.description}</td>
                      <td className="font-mono text-xs text-[var(--text-secondary)]">
                        {rule.sourceActionId}
                      </td>
                      <td>
                        <Badge tone={rule.enabled ? 'positive' : 'neutral'}>
                          {rule.enabled ? 'Enabled' : 'Paused'}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
          </Card>
        </>
      )}
    </div>
  )
}
