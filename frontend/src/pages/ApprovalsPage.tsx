import { Link } from 'react-router-dom'
import { ApprovalsQueueSection } from '../components/features/approvals/ApprovalsQueueSection'
import { PageHeader } from '../components/shared/PageHeader'
import { buttonStyles } from '../lib/buttonStyles'
import { episodicRules, pendingActions } from '../mocks/perlicaMocks'

export function ApprovalsPage() {
  return (
    <div className="page-content">
      <PageHeader
        actions={
          <Link className={buttonStyles('secondary')} to="/ledger">
            Inspect general ledger
          </Link>
        }
        description="Approve or reject AI-proposed journal postings, transaction clarifications, and spending policies."
        eyebrow="Governance"
        title="Approvals & Episodic Rules"
      />

      <ApprovalsQueueSection
        initialActions={pendingActions}
        initialRules={episodicRules}
      />
    </div>
  )
}
