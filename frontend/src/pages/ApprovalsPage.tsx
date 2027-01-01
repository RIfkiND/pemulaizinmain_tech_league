import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApprovalsQueueSection } from '../components/features/approvals/ApprovalsQueueSection'
import { PageHeader } from '../components/shared/PageHeader'
import { Badge } from '../components/ui/Badge'
import { useAuth } from '../hooks/authContext'
import { buttonStyles } from '../lib/buttonStyles'
import {
  approvePendingAction,
  fetchEpisodicMemoryList,
  fetchPendingActionsList,
  rejectPendingAction,
} from '../lib/perlicaApi'
import { episodicRules as mockRules, pendingActions as mockActions } from '../mocks/perlicaMocks'
import type { EpisodicRule, PendingAction } from '../types/contracts'

export function ApprovalsPage() {
  const { getAccessToken, profile } = useAuth()
  const [actions, setActions] = useState<PendingAction[]>([])
  const [rules, setRules] = useState<EpisodicRule[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isLive, setIsLive] = useState(true)

  const canApprove = profile?.permissions.can_approve ?? false

  const loadData = useCallback(async () => {
    setIsLoading(true)
    try {
      const [liveActions, liveRules] = await Promise.all([
        fetchPendingActionsList(getAccessToken),
        fetchEpisodicMemoryList(getAccessToken),
      ])
      setActions(liveActions)
      setRules(liveRules)
      setIsLive(true)
    } catch {
      setActions(mockActions)
      setRules(mockRules)
      setIsLive(false)
    } finally {
      setIsLoading(false)
    }
  }, [getAccessToken])

  useEffect(() => {
    let active = true
    async function init() {
      try {
        const [liveActions, liveRules] = await Promise.all([
          fetchPendingActionsList(getAccessToken),
          fetchEpisodicMemoryList(getAccessToken),
        ])
        if (!active) return
        setActions(liveActions)
        setRules(liveRules)
        setIsLive(true)
      } catch {
        if (!active) return
        setActions(mockActions)
        setRules(mockRules)
        setIsLive(false)
      } finally {
        if (active) setIsLoading(false)
      }
    }
    void init()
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
            <Link className={buttonStyles('secondary')} to="/ledger">
              Inspect general ledger
            </Link>
          </div>
        }
        description="Approve or reject AI-proposed journal postings, transaction clarifications, and spending policies."
        eyebrow="Governance"
        title="Approvals & Episodic Rules"
      />

      <ApprovalsQueueSection
        canApprove={isLive ? canApprove : true}
        initialActions={actions}
        initialRules={rules}
        isLoading={isLoading}
        onApprove={isLive ? (id) => approvePendingAction(id, getAccessToken) : undefined}
        onReject={isLive ? (id) => rejectPendingAction(id, getAccessToken) : undefined}
        onReload={loadData}
      />
    </div>
  )
}
