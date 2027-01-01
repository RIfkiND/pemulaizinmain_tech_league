import { useMemo, useState } from 'react'
import { formatWibDateTime } from '../../../lib/formatters'
import type { AgentTraceEvent, AuditLogEntry, UserProfile } from '../../../types/contracts'
import { EmptyState } from '../../shared/EmptyState'
import { ErrorBanner } from '../../shared/ErrorBanner'
import { Badge, type BadgeTone } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { Input } from '../../ui/Input'
import { Select } from '../../ui/Select'
import { Skeleton } from '../../ui/Skeleton'
import { Table } from '../../ui/Table'

interface AuditHistorySectionProps {
  entries: AuditLogEntry[]
  traceEvents: AgentTraceEvent[]
  users: UserProfile[]
}

const TRACE_STATUS_TONE: Record<AgentTraceEvent['status'], BadgeTone> = {
  started: 'info',
  completed: 'positive',
  waiting: 'warning',
  failed: 'critical',
}

export function AuditHistorySection({
  entries,
  traceEvents,
  users,
}: AuditHistorySectionProps) {
  const [entityFilter, setEntityFilter] = useState('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const userLookup = useMemo(() => {
    const map = new Map<string, string>()
    for (const user of users) {
      map.set(user.id, user.displayName)
    }
    return map
  }, [users])

  const entityTypes = useMemo(() => {
    return Array.from(new Set(entries.map((entry) => entry.entityType)))
  }, [entries])

  const filteredEntries = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    return entries.filter((entry) => {
      if (entityFilter !== 'all' && entry.entityType !== entityFilter) return false
      if (!query) return true
      const actorName = entry.actorId ? (userLookup.get(entry.actorId) ?? entry.actorId) : 'System Agent'
      return (
        entry.action.toLowerCase().includes(query) ||
        entry.entityType.toLowerCase().includes(query) ||
        (entry.entityId ?? '').toLowerCase().includes(query) ||
        actorName.toLowerCase().includes(query)
      )
    })
  }, [entries, entityFilter, searchQuery, userLookup])

  function handleReset(): void {
    setError(null)
    setEntityFilter('all')
    setSearchQuery('')
    setIsRefreshing(true)
    window.setTimeout(() => setIsRefreshing(false), 250)
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-3">
        <Input
          id="audit-search"
          label="Search action, actor, or entity"
          onChange={(event) => setSearchQuery(event.currentTarget.value)}
          placeholder="e.g. approval.approved or Siti"
          value={searchQuery}
        />
        <Select
          id="audit-entity-filter"
          label="Entity type"
          onChange={(event) => setEntityFilter(event.currentTarget.value)}
          value={entityFilter}
        >
          <option value="all">All entity types ({entries.length})</option>
          {entityTypes.map((entityType) => (
            <option key={entityType} value={entityType}>
              {entityType}
            </option>
          ))}
        </Select>
        <div className="flex items-end">
          <Button onClick={handleReset} variant="secondary">
            Reset audit filters
          </Button>
        </div>
      </div>

      {error && (
        <ErrorBanner
          message={error}
          onDismiss={() => setError(null)}
          title="Unable to load audit log"
        />
      )}

      {isRefreshing ? (
        <div className="space-y-3">
          <Skeleton className="h-32" label="Loading audit log entries" />
          <Skeleton className="h-32" label="Loading agent trace sequence" />
        </div>
      ) : (
        <>
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Immutable Audit Trail
                </h2>
                <p className="text-sm text-[var(--text-secondary)]">
                  Chronological record of uploads, ledger approvals, anomaly detections, and settings checks.
                </p>
              </div>
              <Badge tone="neutral">
                <span className="tabular-nums">{filteredEntries.length} event(s)</span>
              </Badge>
            </div>

            {filteredEntries.length === 0 ? (
              <EmptyState
                action={
                  <Button onClick={handleReset} variant="secondary">
                    Show all audit events
                  </Button>
                }
                description="No audit entries match the current search or entity filter."
                title="No matching audit events"
              />
            ) : (
              <Table caption="Audit log history">
                <thead>
                  <tr>
                    <th scope="col">Timestamp (WIB)</th>
                    <th scope="col">Actor</th>
                    <th scope="col">Action</th>
                    <th scope="col">Entity</th>
                    <th scope="col">Metadata</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredEntries.map((entry) => (
                    <tr key={entry.id}>
                      <td className="tabular-nums text-sm text-[var(--text-secondary)]">
                        {formatWibDateTime(entry.occurredAt)}
                      </td>
                      <td className="text-sm font-medium text-[var(--text-primary)]">
                        {entry.actorId
                          ? (userLookup.get(entry.actorId) ?? entry.actorId)
                          : 'Perlica System Agent'}
                      </td>
                      <td className="font-mono text-xs text-[var(--text-primary)]">
                        {entry.action}
                      </td>
                      <td className="text-sm text-[var(--text-secondary)]">
                        <span className="font-mono text-xs">{entry.entityType}</span>
                        {entry.entityId ? ` (${entry.entityId})` : ''}
                      </td>
                      <td className="font-mono text-xs text-[var(--text-secondary)]">
                        {JSON.stringify(entry.metadata)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
          </Card>

          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Latest AI Orchestration Trace
                </h2>
                <p className="text-sm text-[var(--text-secondary)]">
                  Step-by-step execution log for run <span className="font-mono">run-dec-close-2026</span>.
                </p>
              </div>
              <Badge tone="info">
                <span className="tabular-nums">{traceEvents.length} steps</span>
              </Badge>
            </div>
            <Table caption="Agent execution trace sequence">
              <thead>
                <tr>
                  <th scope="col">Time (WIB)</th>
                  <th scope="col">Kind</th>
                  <th scope="col">Actor</th>
                  <th scope="col">Message</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {traceEvents.map((trace) => (
                  <tr key={trace.id}>
                    <td className="tabular-nums text-sm text-[var(--text-secondary)]">
                      {formatWibDateTime(trace.occurredAt)}
                    </td>
                    <td>
                      <Badge tone="neutral">{trace.kind}</Badge>
                    </td>
                    <td className="text-sm font-medium text-[var(--text-primary)]">{trace.actor}</td>
                    <td className="text-sm text-[var(--text-secondary)]">{trace.message}</td>
                    <td>
                      <Badge tone={TRACE_STATUS_TONE[trace.status]}>{trace.status}</Badge>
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
