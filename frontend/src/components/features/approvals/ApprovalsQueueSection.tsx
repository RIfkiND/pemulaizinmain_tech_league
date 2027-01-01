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
}

const ACTION_TYPE_LABELS: Record<string, string> = {
  approve_ledger: 'Approve ledger',
  clarify_transaction: 'Clarify transaction',
  policy_recommendation: 'Policy recommendation',
}

const STATUS_BADGE_MAP: Record<PendingAction['status'], { label: string; tone: BadgeTone }> = {
  pending: { label: 'Pending', tone: 'warning' },
  approved: { label: 'Approved', tone: 'positive' },
  rejected: { label: 'Rejected', tone: 'critical' },
}

export function ApprovalsQueueSection({
  initialActions,
  initialRules,
}: ApprovalsQueueSectionProps) {
  const [actions, setActions] = useState<PendingAction[]>(initialActions)
  const [rules, setRules] = useState<EpisodicRule[]>(initialRules)
  const [statusFilter, setStatusFilter] = useState<'all' | PendingAction['status']>('all')
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const filteredActions = useMemo(() => {
    if (statusFilter === 'all') return actions
    return actions.filter((action) => action.status === statusFilter)
  }, [actions, statusFilter])

  const pendingCount = useMemo(
    () => actions.filter((action) => action.status === 'pending').length,
    [actions],
  )

  function updateActionStatus(id: string, nextStatus: 'approved' | 'rejected'): void {
    setError(null)
    setActions((prev) =>
      prev.map((item) => (item.id === id ? { ...item, status: nextStatus } : item)),
    )
  }

  function toggleRule(id: string): void {
    setRules((prev) =>
      prev.map((rule) =>
        rule.id === id
          ? { ...rule, enabled: !rule.enabled, updatedAt: new Date().toISOString() }
          : rule,
      ),
    )
  }

  function handleReloadQueue(): void {
    setError(null)
    setIsLoading(true)
    window.setTimeout(() => {
      setActions(initialActions)
      setRules(initialRules)
      setIsLoading(false)
    }, 300)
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
        <Button onClick={handleReloadQueue} variant="secondary">
          Reset demo queue
        </Button>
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
                            <div className="flex flex-wrap gap-2">
                              <Button
                                onClick={() => updateActionStatus(item.id, 'approved')}
                                variant="primary"
                              >
                                Approve
                              </Button>
                              <Button
                                onClick={() => updateActionStatus(item.id, 'rejected')}
                                variant="quiet"
                              >
                                Reject
                              </Button>
                            </div>
                          ) : (
                            <span className="text-xs text-[var(--text-muted)]">Decision recorded</span>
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
                <span className="tabular-nums">
                  {rules.filter((rule) => rule.enabled).length} of {rules.length} active
                </span>
              </Badge>
            </div>
            <Table caption="Episodic governance rules">
              <thead>
                <tr>
                  <th scope="col">Rule Description</th>
                  <th scope="col">Source Action</th>
                  <th scope="col">State</th>
                  <th scope="col">Action</th>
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
                    <td>
                      <Button onClick={() => toggleRule(rule.id)} variant="secondary">
                        {rule.enabled ? 'Pause rule' : 'Enable rule'}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>
        </>
      )}
    </div>
  )
}
