import { Link } from 'react-router-dom'
import { JournalLedgerSection } from '../components/features/ledger/JournalLedgerSection'
import { PageHeader } from '../components/shared/PageHeader'
import { buttonStyles } from '../lib/buttonStyles'
import { journalEntryGroups } from '../mocks/perlicaMocks'

export function LedgerPage() {
  return (
    <div className="page-content">
      <PageHeader
        actions={
          <Link className={buttonStyles('secondary')} to="/approvals">
            Pending ledger approvals
          </Link>
        }
        description="Balanced double-entry journal groups with trial balance verification for UD Berkah Jaya Distribusi."
        eyebrow="Accounting"
        title="General Ledger"
      />

      <JournalLedgerSection entries={journalEntryGroups} />
    </div>
  )
}
