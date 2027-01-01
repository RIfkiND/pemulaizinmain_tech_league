import { useMemo, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { EmptyState } from '../../shared/EmptyState'
import { ErrorBanner } from '../../shared/ErrorBanner'
import { MoneyCell } from '../../shared/MoneyCell'
import { Badge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { Select } from '../../ui/Select'
import { Skeleton } from '../../ui/Skeleton'
import { Table } from '../../ui/Table'
import { formatIdrCurrency, formatSignedPercentage } from '../../../lib/formatters'
import type { CashflowInsight, CategoryDriver } from '../../../types/contracts'

interface CashflowOverviewSectionProps {
  insights: CashflowInsight[]
  categoryDrivers: CategoryDriver[]
}

interface MonthlySummaryRow {
  monthKey: string
  label: string
  inflow: number
  outflow: number
  net: number
  note: string
}

const MONTH_LABELS: Record<string, string> = {
  '2026-07': 'Jul 2026',
  '2026-08': 'Aug 2026',
  '2026-09': 'Sep 2026',
  '2026-10': 'Oct 2026',
  '2026-11': 'Nov 2026',
  '2026-12': 'Dec 2026',
}

function buildMonthlyRows(insights: CashflowInsight[]): MonthlySummaryRow[] {
  const grouped = new Map<string, Partial<MonthlySummaryRow>>()

  for (const item of insights) {
    const monthKey = item.periodStart.slice(0, 7)
    const current = grouped.get(monthKey) ?? {
      monthKey,
      label: MONTH_LABELS[monthKey] ?? monthKey,
      inflow: 0,
      outflow: 0,
      net: 0,
      note: '',
    }

    if (item.direction === 'inflow') current.inflow = item.amount
    if (item.direction === 'outflow') current.outflow = item.amount
    if (item.direction === 'net') {
      current.net = item.amount
      current.note = item.summary
    }

    grouped.set(monthKey, current)
  }

  return Array.from(grouped.values())
    .sort((a, b) => (a.monthKey ?? '').localeCompare(b.monthKey ?? ''))
    .map((row) => ({
      monthKey: row.monthKey ?? '',
      label: row.label ?? '',
      inflow: row.inflow ?? 0,
      outflow: row.outflow ?? 0,
      net: row.net ?? 0,
      note: row.note ?? '',
    }))
}

export function CashflowOverviewSection({
  insights,
  categoryDrivers,
}: CashflowOverviewSectionProps) {
  const [periodWindow, setPeriodWindow] = useState<'6m' | 'q4' | 'dec'>('6m')
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const monthlyRows = useMemo(() => buildMonthlyRows(insights), [insights])

  const visibleRows = useMemo(() => {
    if (periodWindow === 'q4') {
      return monthlyRows.filter((row) => row.monthKey >= '2026-10')
    }
    if (periodWindow === 'dec') {
      return monthlyRows.filter((row) => row.monthKey === '2026-12')
    }
    return monthlyRows
  }, [monthlyRows, periodWindow])

  const totals = useMemo(() => {
    return visibleRows.reduce(
      (acc, row) => ({
        inflow: acc.inflow + row.inflow,
        outflow: acc.outflow + row.outflow,
        net: acc.net + row.net,
      }),
      { inflow: 0, outflow: 0, net: 0 },
    )
  }, [visibleRows])

  function handleRefreshSnapshot(): void {
    setError(null)
    setIsRefreshing(true)
    window.setTimeout(() => {
      setIsRefreshing(false)
    }, 300)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="w-full max-w-xs">
          <Select
            id="overview-period-window"
            label="Reporting window"
            onChange={(event) =>
              setPeriodWindow(event.currentTarget.value as '6m' | 'q4' | 'dec')
            }
            value={periodWindow}
          >
            <option value="6m">H2 2026 (Jul - Dec 2026)</option>
            <option value="q4">Q4 2026 (Oct - Dec 2026)</option>
            <option value="dec">December 2026 Downturn</option>
          </Select>
        </div>
        <Button onClick={handleRefreshSnapshot} variant="secondary">
          Refresh snapshot
        </Button>
      </div>

      {error && (
        <ErrorBanner
          message={error}
          onDismiss={() => setError(null)}
          title="Unable to load cashflow summary"
        />
      )}

      {isRefreshing ? (
        <div className="grid gap-4 md:grid-cols-3">
          <Skeleton className="h-28" label="Loading inflow summary" />
          <Skeleton className="h-28" label="Loading outflow summary" />
          <Skeleton className="h-28" label="Loading net cashflow summary" />
        </div>
      ) : visibleRows.length === 0 ? (
        <Card>
          <EmptyState
            action={
              <Button onClick={() => setPeriodWindow('6m')} variant="secondary">
                Show all H2 2026 months
              </Button>
            }
            description="No cashflow insights match the selected reporting window."
            title="No cashflow records"
          />
        </Card>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Total Inflow
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(totals.inflow)}
              </p>
              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                {visibleRows.length} month(s) in selected window
              </p>
            </Card>
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Total Outflow
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(totals.outflow)}
              </p>
              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                Includes Dec fuel and overtime spikes
              </p>
            </Card>
            <Card>
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                  Net Cashflow
                </p>
                <Badge tone={totals.net >= 0 ? 'positive' : 'critical'}>
                  {totals.net >= 0 ? 'Surplus' : 'Deficit'}
                </Badge>
              </div>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(totals.net)}
              </p>
              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                Exact inflow minus outflow balance
              </p>
            </Card>
          </div>

          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Monthly Inflow vs Outflow (IDR)
                </h2>
                <p className="text-sm text-[var(--text-secondary)]">
                  Steady growth from Jul to Nov 2026 followed by a December cost spike.
                </p>
              </div>
              <Badge tone="warning">Dec 2026 Net: -IDR 27,000,000</Badge>
            </div>
            <div className="h-72 w-full">
              <ResponsiveContainer height="100%" width="100%">
                <BarChart data={visibleRows} margin={{ top: 8, right: 12, left: 12, bottom: 4 }}>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="label"
                    stroke="var(--text-muted)"
                    tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
                  />
                  <YAxis
                    stroke="var(--text-muted)"
                    tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
                    tickFormatter={(value: number) => `${Math.round(value / 1_000_000)}M`}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--surface)',
                      borderColor: 'var(--border)',
                      color: 'var(--text-primary)',
                    }}
                    formatter={(value) => formatIdrCurrency(Number(value ?? 0))}
                  />
                  <Bar dataKey="inflow" fill="var(--positive)" name="Inflow" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="outflow" fill="var(--critical)" name="Outflow" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card>
            <h2 className="mb-3 text-base font-semibold text-[var(--text-primary)]">
              Monthly Cashflow Ledger Summary
            </h2>
            <Table caption="Monthly cashflow summary for UD Berkah Jaya Distribusi">
              <thead>
                <tr>
                  <th scope="col">Month</th>
                  <th scope="col">Inflow</th>
                  <th scope="col">Outflow</th>
                  <th scope="col">Net</th>
                  <th scope="col">Summary</th>
                </tr>
              </thead>
              <tbody>
                {visibleRows.map((row) => (
                  <tr key={row.monthKey}>
                    <td className="font-medium text-[var(--text-primary)]">{row.label}</td>
                    <MoneyCell amount={row.inflow} />
                    <MoneyCell amount={row.outflow} />
                    <MoneyCell amount={row.net} />
                    <td className="text-sm text-[var(--text-secondary)]">{row.note}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>

          <Card>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  December 2026 Cost Variance Drivers
                </h2>
                <p className="text-sm text-[var(--text-secondary)]">
                  Comparison of December 2026 vs November 2026 operating outflows.
                </p>
              </div>
              <Badge tone="info">Total Dec Outflow: IDR 492,000,000</Badge>
            </div>
            <Table caption="December 2026 expense category drivers">
              <thead>
                <tr>
                  <th scope="col">Category</th>
                  <th scope="col">Nov 2026</th>
                  <th scope="col">Dec 2026</th>
                  <th scope="col">MoM Change</th>
                </tr>
              </thead>
              <tbody>
                {categoryDrivers.map((driver) => (
                  <tr key={driver.category}>
                    <td className="font-medium text-[var(--text-primary)]">{driver.category}</td>
                    <MoneyCell amount={driver.previousAmount} />
                    <MoneyCell amount={driver.currentAmount} />
                    <td className="tabular-nums">
                      <Badge tone={driver.changeRatio > 0.5 ? 'critical' : 'neutral'}>
                        {formatSignedPercentage(driver.changeRatio)}
                      </Badge>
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
