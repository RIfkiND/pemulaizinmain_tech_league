import { AlertTriangle, CheckCircle2, Clock, XCircle } from 'lucide-react'
import { Badge, type BadgeTone } from '../ui/Badge'
import type { TransactionStatus } from '../../types/contracts'

const statusConfig: Record<
  TransactionStatus,
  { label: string; tone: BadgeTone; Icon: typeof CheckCircle2 }
> = {
  processed: { label: 'Processed', tone: 'positive', Icon: CheckCircle2 },
  needs_review: { label: 'Needs review', tone: 'warning', Icon: AlertTriangle },
  rejected: { label: 'Rejected', tone: 'critical', Icon: XCircle },
  pending_approval: { label: 'Pending approval', tone: 'info', Icon: Clock },
}

interface StatusBadgeProps {
  status: TransactionStatus
}

export function StatusBadge({ status }: StatusBadgeProps) {
  const { label, tone, Icon } = statusConfig[status]
  return (
    <Badge tone={tone}>
      <Icon aria-hidden="true" size={13} strokeWidth={2.2} />
      <span>{label}</span>
    </Badge>
  )
}
