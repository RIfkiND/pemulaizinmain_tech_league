import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { WhatIfSimulatorSection } from '../components/features/what-if/WhatIfSimulatorSection'
import { ErrorBanner } from '../components/shared/ErrorBanner'
import { PageHeader } from '../components/shared/PageHeader'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Input } from '../components/ui/Input'
import { useAuth } from '../hooks/authContext'
import { buttonStyles } from '../lib/buttonStyles'
import { formatIdrCurrency } from '../lib/formatters'
import { runWhatIfSandbox, type WhatIfApiResponseData } from '../lib/perlicaApi'
import { whatIfBaselineResult } from '../mocks/perlicaMocks'

export function WhatIfPage() {
  const { getAccessToken } = useAuth()
  const [pricePct, setPricePct] = useState('5')
  const [volumePct, setVolumePct] = useState('0')
  const [expensePct, setExpensePct] = useState('-15')
  const [stageAction, setStageAction] = useState(false)
  const [isRunning, setIsRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [sandboxResult, setSandboxResult] = useState<WhatIfApiResponseData | null>(null)

  async function handleRunSandbox(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault()
    setError(null)
    setIsRunning(true)
    try {
      const res = await runWhatIfSandbox(
        {
          instruction: `Simulate price ${pricePct}%, volume ${volumePct}%, expense ${expensePct}%`,
          baseline_income: 500_000_000,
          baseline_expense: 492_000_000,
          price_change_pct: Number(pricePct) || 0,
          volume_change_pct: Number(volumePct) || 0,
          expense_change_pct: Number(expensePct) || 0,
          stage_as_pending_action: stageAction,
        },
        getAccessToken,
      )
      setSandboxResult(res)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not run the deterministic Python What-If sandbox.',
      )
    } finally {
      setIsRunning(false)
    }
  }

  return (
    <div className="page-content">
      <PageHeader
        actions={
          <Link className={buttonStyles('secondary')} to="/overview">
            Back to overview
          </Link>
        }
        description="Simulate cashflow recovery scenarios using deterministic Python Decimal math in the isolated 5-second sandbox."
        eyebrow="Forecasting"
        title="What-If Cashflow Simulator"
      />

      <Card>
        <form className="space-y-4" onSubmit={(e) => void handleRunSandbox(e)}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="m-0 text-base font-semibold text-[var(--text-primary)]">
                Live Python Sandbox Verification (`POST /api/v1/agent/what-if`)
              </h2>
              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                Executes in an AST-validated subprocess with zero hallucinated arithmetic.
              </p>
            </div>
            {sandboxResult && (
              <Badge tone="positive">
                Verified · {sandboxResult.model_used}
              </Badge>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <Input
              id="sandbox-price-pct"
              label="Price change (%)"
              onChange={(e) => setPricePct(e.currentTarget.value)}
              type="number"
              value={pricePct}
            />
            <Input
              id="sandbox-volume-pct"
              label="Volume change (%)"
              onChange={(e) => setVolumePct(e.currentTarget.value)}
              type="number"
              value={volumePct}
            />
            <Input
              id="sandbox-expense-pct"
              label="Expense change (%)"
              onChange={(e) => setExpensePct(e.currentTarget.value)}
              type="number"
              value={expensePct}
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="flex items-center gap-2 text-sm text-[var(--text-secondary)]">
              <input
                checked={stageAction}
                onChange={(e) => setStageAction(e.currentTarget.checked)}
                type="checkbox"
              />
              Stage scenario recommendation into Approval Inbox (`WAITING_APPROVAL`)
            </label>
            <Button disabled={isRunning} type="submit" variant="primary">
              {isRunning ? 'Running 5s Python sandbox...' : 'Run deterministic sandbox'}
            </Button>
          </div>
        </form>

        {error && (
          <div className="mt-4">
            <ErrorBanner
              message={error}
              onDismiss={() => setError(null)}
              title="Sandbox simulation failed"
            />
          </div>
        )}

        {sandboxResult && (
          <div className="mt-4 grid gap-3 rounded-lg border border-[#BCE6FF] bg-[#F2FAFF] p-4 sm:grid-cols-3">
            <div>
              <p className="m-0 text-xs text-[#006BB8]">Projected Income</p>
              <p className="m-0 mt-1 text-lg font-bold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(Number(sandboxResult.what_if_result.projected_income ?? 0))}
              </p>
            </div>
            <div>
              <p className="m-0 text-xs text-[#006BB8]">Projected Expense</p>
              <p className="m-0 mt-1 text-lg font-bold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(Number(sandboxResult.what_if_result.projected_expense ?? 0))}
              </p>
            </div>
            <div>
              <p className="m-0 text-xs text-[#006BB8]">Projected Net Profit</p>
              <p className="m-0 mt-1 text-lg font-bold tabular-nums text-[var(--text-primary)]">
                {formatIdrCurrency(Number(sandboxResult.what_if_result.projected_net ?? 0))}
              </p>
            </div>
          </div>
        )}
      </Card>

      <WhatIfSimulatorSection baseline={whatIfBaselineResult} />
    </div>
  )
}
