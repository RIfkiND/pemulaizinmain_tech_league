import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AuditHistorySection } from '../components/features/audit/AuditHistorySection'
import { PageHeader } from '../components/shared/PageHeader'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import { useAuth } from '../hooks/authContext'
import { buttonStyles } from '../lib/buttonStyles'
import { fetchAuditLogsList } from '../lib/perlicaApi'
import {
  agentTraceEvents,
  auditLogEntries as mockAuditLogs,
  demoUsers,
} from '../mocks/perlicaMocks'
import type { AuditLogEntry } from '../types/contracts'

export function AuditPage() {
  const { getAccessToken } = useAuth()
  const [entries, setEntries] = useState<AuditLogEntry[]>(mockAuditLogs)
  const [isLoading, setIsLoading] = useState(true)
  const [isLive, setIsLive] = useState(false)

  useEffect(() => {
    let active = true
    async function loadAudit() {
      setIsLoading(true)
      try {
        const liveLogs = await fetchAuditLogsList(getAccessToken, 100)
        if (!active) return
        if (liveLogs.length > 0) {
          setEntries(liveLogs)
          setIsLive(true)
        } else {
          setEntries(mockAuditLogs)
          setIsLive(false)
        }
      } catch {
        if (active) {
          setEntries(mockAuditLogs)
          setIsLive(false)
        }
      } finally {
        if (active) setIsLoading(false)
      }
    }
    void loadAudit()
    return () => {
      active = false
    }
  }, [getAccessToken])

  return (
    <div className="page-content">
      <PageHeader
        actions={
          <div className="flex items-center gap-2">
            <Badge tone={isLive ? 'positive' : 'neutral'}>
              {isLive ? 'Live backend' : 'Sample fallback'}
            </Badge>
            <Link className={buttonStyles('secondary')} to="/ai-ops">
              Open AI operations
            </Link>
          </div>
        }
        description="Immutable governance audit trail and AI agent execution trace for UD Berkah Jaya Distribusi."
        eyebrow="Compliance"
        title="Audit Trail & Agent Trace"
      />

      {isLoading ? (
        <Skeleton className="h-48" label="Loading audit trail" />
      ) : (
        <AuditHistorySection
          entries={entries}
          traceEvents={agentTraceEvents}
          users={demoUsers}
        />
      )}
    </div>
  )
}
