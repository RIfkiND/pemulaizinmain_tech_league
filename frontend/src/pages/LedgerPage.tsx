import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { JournalLedgerSection } from '../components/features/ledger/JournalLedgerSection'
import { PageHeader } from '../components/shared/PageHeader'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import { useAuth } from '../hooks/authContext'
import { buttonStyles } from '../lib/buttonStyles'
import { fetchLedgerGroups } from '../lib/perlicaApi'
import { journalEntryGroups as mockJournalGroups } from '../mocks/perlicaMocks'
import type { JournalEntryGroup } from '../types/contracts'

export function LedgerPage() {
  const { getAccessToken } = useAuth()
  const [entries, setEntries] = useState<JournalEntryGroup[]>(mockJournalGroups)
  const [isLoading, setIsLoading] = useState(true)
  const [isLive, setIsLive] = useState(false)

  useEffect(() => {
    let active = true
    async function loadLedger() {
      setIsLoading(true)
      try {
        const liveEntries = await fetchLedgerGroups(getAccessToken)
        if (!active) return
        if (liveEntries.length > 0) {
          setEntries(liveEntries)
          setIsLive(true)
        } else {
          setEntries(mockJournalGroups)
          setIsLive(false)
        }
      } catch {
        if (active) {
          setEntries(mockJournalGroups)
          setIsLive(false)
        }
      } finally {
        if (active) setIsLoading(false)
      }
    }
    void loadLedger()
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
            <Link className={buttonStyles('secondary')} to="/approvals">
              Pending ledger approvals
            </Link>
          </div>
        }
        description="Balanced double-entry journal groups with trial balance verification for UD Berkah Jaya Distribusi."
        eyebrow="Accounting"
        title="General Ledger"
      />

      {isLoading ? (
        <Skeleton className="h-48" label="Loading general ledger" />
      ) : (
        <JournalLedgerSection entries={entries} />
      )}
    </div>
  )
}
