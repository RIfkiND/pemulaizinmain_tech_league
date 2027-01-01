import { Link } from 'react-router-dom'
import { CashflowOverviewSection } from '../components/features/analytics/CashflowOverviewSection'
import { MoneyCell } from '../components/shared/MoneyCell'
import { PageHeader } from '../components/shared/PageHeader'
import { StatusBadge } from '../components/shared/StatusBadge'
import { Card } from '../components/ui/Card'
import { Table } from '../components/ui/Table'
import { buttonStyles } from '../lib/buttonStyles'
import {
  cashflowInsights,
  decemberCategoryDrivers,
  sampleTransactions,
} from '../mocks/perlicaMocks'

export function OverviewPage() {
  const flaggedTransactions = sampleTransactions.filter(
    (transaction) => transaction.status !== 'processed',
  )

  return (
    <div className="page-content">
      <PageHeader
        actions={
          <Link className={buttonStyles('secondary')} to="/approvals">
            Review pending approvals
          </Link>
        }
        description="Six-month cashflow trajectory and December 2026 cost variance analysis for UD Berkah Jaya Distribusi."
        eyebrow="Overview"
        title="Financial Overview"
      />

      <CashflowOverviewSection
        categoryDrivers={decemberCategoryDrivers}
        insights={cashflowInsights}
      />

      <Card>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Transactions Requiring Attention
            </h2>
            <p className="text-sm text-[var(--text-secondary)]">
              Messy memos, duplicate rows, and ambiguous claims isolated from the clean ledger.
            </p>
          </div>
          <Link className={buttonStyles('quiet')} to="/transactions">
            Open transactions workspace
          </Link>
        </div>
        <Table caption="Flagged transactions requiring review or approval">
          <thead>
            <tr>
              <th scope="col">Date</th>
              <th scope="col">Description</th>
              <th scope="col">Source</th>
              <th scope="col">Amount</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {flaggedTransactions.map((tx) => (
              <tr key={tx.id}>
                <td className="tabular-nums text-sm text-[var(--text-secondary)]">
                  {tx.transactionDate}
                </td>
                <td className="text-sm text-[var(--text-primary)]">{tx.description}</td>
                <td className="text-sm text-[var(--text-secondary)]">{tx.source}</td>
                <MoneyCell amount={tx.direction === 'expense' ? -tx.amount : tx.amount} />
                <td>
                  <StatusBadge status={tx.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>
    </div>
  )
}
