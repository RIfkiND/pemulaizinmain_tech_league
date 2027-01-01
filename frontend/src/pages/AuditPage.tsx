import { Link } from 'react-router-dom'
import { AuditHistorySection } from '../components/features/audit/AuditHistorySection'
import { PageHeader } from '../components/shared/PageHeader'
import { buttonStyles } from '../lib/buttonStyles'
import { agentTraceEvents, auditLogEntries, demoUsers } from '../mocks/perlicaMocks'

export function AuditPage() {
  return (
    <div className="page-content">
      <PageHeader
        actions={
          <Link className={buttonStyles('secondary')} to="/ai-ops">
            Open AI operations
          </Link>
        }
        description="Immutable governance audit trail and AI agent execution trace for UD Berkah Jaya Distribusi."
        eyebrow="Compliance"
        title="Audit Trail & Agent Trace"
      />

      <AuditHistorySection
        entries={auditLogEntries}
        traceEvents={agentTraceEvents}
        users={demoUsers}
      />
    </div>
  )
}
