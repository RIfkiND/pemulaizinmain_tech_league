import { useMemo, useState } from 'react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatIdrCurrency } from '../../../lib/formatters'
import type { WhatIfProjectionPeriod, WhatIfSimulationResult } from '../../../types/contracts'
import { EmptyState } from '../../shared/EmptyState'
import { ErrorBanner } from '../../shared/ErrorBanner'
import { MoneyCell } from '../../shared/MoneyCell'
import { Badge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { Input } from '../../ui/Input'
import { Select } from '../../ui/Select'
import { Skeleton } from '../../ui/Skeleton'
import { Table } from '../../ui/Table'

interface WhatIfSimulatorSectionProps {
  baseline: WhatIfSimulationResult
}

function buildProjectedPeriods(
  openingBalance: number,
  baseInflow: number,
  baseOutflow: number,
  inflowDeltaPct: number,
  outflowDeltaPct: number,
  months: number,
): WhatIfProjectionPeriod[] {
  const periods: WhatIfProjectionPeriod[] = []
  let runningBalance = openingBalance

  for (let index = 0; index < months; index += 1) {
    const monthNumber = index + 1
    const periodLabel = `2027-${String(monthNumber).padStart(2, '0')}`
    const inflow = Math.round(baseInflow * (1 + inflowDeltaPct / 100) * (1 + index * 0.02))
    const outflow = Math.round(baseOutflow * (1 + outflowDeltaPct / 100))
    runningBalance += inflow - outflow

    periods.push({
      period: periodLabel,
      inflow,
      outflow,
      balance: runningBalance,
    })
  }

  return periods
}

export function WhatIfSimulatorSection({ baseline }: WhatIfSimulatorSectionProps) {
  const [inflowDeltaPct, setInflowDeltaPct] = useState('0')
  const [outflowDeltaPct, setOutflowDeltaPct] = useState('-15')
  const [horizonMonths, setHorizonMonths] = useState<'3' | '6'>('3')
  const [isSimulating, setIsSimulating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const isBaselineSelected =
    inflowDeltaPct === '0' && outflowDeltaPct === '-15' && horizonMonths === '3'

  const projection = useMemo(() => {
    const parsedInflow = Number(inflowDeltaPct)
    const parsedOutflow = Number(outflowDeltaPct)
    const months = Number(horizonMonths)

    if (Number.isNaN(parsedInflow) || Number.isNaN(parsedOutflow)) {
      return null
    }

    if (isBaselineSelected) {
      return baseline
    }

    const baseInflow = baseline.periods[0]?.inflow ?? 500_000_000
    const baseOutflow = 492_000_000
    const periods = buildProjectedPeriods(
      baseline.openingBalance,
      baseInflow,
      baseOutflow,
      parsedInflow,
      parsedOutflow,
      months,
    )
    const closingBalance = periods[periods.length - 1]?.balance ?? baseline.openingBalance

    return {
      openingBalance: baseline.openingBalance,
      closingBalance,
      periods,
      assumptions: [
        `Inflow adjustment set to ${parsedInflow >= 0 ? `+${parsedInflow}` : parsedInflow}% from January 2027 baseline.`,
        `Outflow adjustment set to ${parsedOutflow >= 0 ? `+${parsedOutflow}` : parsedOutflow}% against December 2026 peak outflow.`,
        `Projection horizon covers ${months} consecutive month(s).`,
      ],
    } satisfies WhatIfSimulationResult
  }, [baseline, horizonMonths, inflowDeltaPct, isBaselineSelected, outflowDeltaPct])

  function handleApplyPreset(inflow: string, outflow: string): void {
    setError(null)
    setIsSimulating(true)
    setInflowDeltaPct(inflow)
    setOutflowDeltaPct(outflow)
    window.setTimeout(() => setIsSimulating(false), 220)
  }

  function handleInflowChange(value: string): void {
    setInflowDeltaPct(value)
    if (value !== '' && Number.isNaN(Number(value))) {
      setError('Inflow adjustment must be a valid percentage number.')
      return
    }
    setError(null)
  }

  function handleOutflowChange(value: string): void {
    setOutflowDeltaPct(value)
    if (value !== '' && Number.isNaN(Number(value))) {
      setError('Outflow adjustment must be a valid percentage number.')
      return
    }
    setError(null)
  }

  return (
    <div className="space-y-6">
      <Card>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Scenario Parameters
            </h2>
            <p className="text-sm text-[var(--text-secondary)]">
              Model Q1-Q2 2027 cash recovery from December 2026 closing balance (IDR 312,000,000).
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => handleApplyPreset('0', '-15')} variant="secondary">
              Baseline recovery
            </Button>
            <Button onClick={() => handleApplyPreset('5', '-22')} variant="quiet">
              Aggressive fuel cap
            </Button>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <Input
            id="whatif-inflow-pct"
            label="Inflow adjustment (%)"
            onChange={(event) => handleInflowChange(event.currentTarget.value)}
            type="number"
            value={inflowDeltaPct}
          />
          <Input
            id="whatif-outflow-pct"
            label="Outflow adjustment (%)"
            onChange={(event) => handleOutflowChange(event.currentTarget.value)}
            type="number"
            value={outflowDeltaPct}
          />
          <Select
            id="whatif-horizon"
            label="Projection horizon"
            onChange={(event) => setHorizonMonths(event.currentTarget.value as '3' | '6')}
            value={horizonMonths}
          >
            <option value="3">3 months (Q1 2027)</option>
            <option value="6">6 months (H1 2027)</option>
          </Select>
        </div>
      </Card>

      {error && (
        <ErrorBanner
          message={error}
          onDismiss={() => setError(null)}
          title="Invalid simulation parameter"
        />
      )}

      {isSimulating ? (
        <div className="grid gap-4 md:grid-cols-3">
          <Skeleton className="h-28" label="Recalculating opening balance" />
          <Skeleton className="h-28" label="Recalculating closing balance" />
          <Skeleton className="h-28" label="Recalculating net change" />
        </div>
      ) : !projection || projection.periods.length === 0 ? (
        <Card>
          <EmptyState
            action={
              <Button onClick={() => handleApplyPreset('0', '-15')} variant="secondary">
                Restore baseline scenario
              </Button>
            }
            description="Enter valid numeric adjustments to calculate a cashflow projection."
            title="No projection available"
          />
        </Card>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Opening Cash Balance
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(projection.openingBalance)}
              </p>
            </Card>
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Projected Closing Balance
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(projection.closingBalance)}
              </p>
            </Card>
            <Card>
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                  Net Cash Change
                </p>
                <Badge
                  tone={
                    projection.closingBalance >= projection.openingBalance
                      ? 'positive'
                      : 'critical'
                  }
                >
                  {projection.closingBalance >= projection.openingBalance
                    ? 'Net gain'
                    : 'Net drawdown'}
                </Badge>
              </div>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(projection.closingBalance - projection.openingBalance)}
              </p>
            </Card>
          </div>

          <Card>
            <h2 className="mb-3 text-base font-semibold text-[var(--text-primary)]">
              Projected Cash Balance Trajectory (IDR)
            </h2>
            <div className="h-72 w-full">
              <ResponsiveContainer height="100%" width="100%">
                <AreaChart
                  data={projection.periods}
                  margin={{ top: 8, right: 12, left: 12, bottom: 4 }}
                >
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="period"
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
                  <Area
                    dataKey="balance"
                    fill="var(--positive-surface)"
                    name="Projected Balance"
                    stroke="var(--positive)"
                    strokeWidth={2}
                    type="monotone"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card>
            <h2 className="mb-3 text-base font-semibold text-[var(--text-primary)]">
              Period-by-Period Projection
            </h2>
            <Table caption="What-if cashflow projection periods">
              <thead>
                <tr>
                  <th scope="col">Period</th>
                  <th scope="col">Projected Inflow</th>
                  <th scope="col">Projected Outflow</th>
                  <th scope="col">Ending Balance</th>
                </tr>
              </thead>
              <tbody>
                {projection.periods.map((item) => (
                  <tr key={item.period}>
                    <td className="font-medium tabular-nums text-[var(--text-primary)]">
                      {item.period}
                    </td>
                    <MoneyCell amount={item.inflow} />
                    <MoneyCell amount={item.outflow} />
                    <MoneyCell amount={item.balance} className="font-semibold" />
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>

          <Card>
            <h2 className="mb-2 text-base font-semibold text-[var(--text-primary)]">
              Active Assumptions
            </h2>
            <ul className="list-disc space-y-1 pl-5 text-sm text-[var(--text-secondary)]">
              {projection.assumptions.map((assumption, index) => (
                <li key={`${index}-${assumption}`}>{assumption}</li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </div>
  )
}
