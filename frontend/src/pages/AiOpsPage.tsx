import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { EmptyState } from '../components/shared/EmptyState'
import { ErrorBanner } from '../components/shared/ErrorBanner'
import { PageHeader } from '../components/shared/PageHeader'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { useAuth } from '../hooks/authContext'
import { useAgentTraceStream, type LiveTraceEvent } from '../hooks/useAgentTraceStream'
import { apiRequest } from '../lib/apiClient'
import { buttonStyles } from '../lib/buttonStyles'
import { API_BASE_URL } from '../lib/supabaseClient'

interface PlanApiData {
  run_id: string
  subtasks: string[]
  causal_summary: string
  recommendations: Array<{
    pending_action_id: string
    action_type: string
    title: string
    recommendation: string
    estimated_impact_idr: string
    status: string
  }>
  model_used: string
  used_fallback: boolean
  trace_events: LiveTraceEvent[]
}

interface BackendEnvelope<T> {
  success: boolean
  data: T
}

const QUICK_PROMPTS = [
  'Analisis tren pemasukan dan pengeluaran 6 bulan terakhir, temukan penyebab penurunan laba Desember, dan siapkan opsi efisiensi.',
  'Identifikasi kategori biaya dengan kenaikan tertinggi bulan ini dan ajukan rekomendasi penyesuaian anggaran.',
  'Ringkas kinerja margin laba bersih dan susun langkah pemulihan arus kas untuk kuartal berikutnya.',
]

export function AiOpsPage() {
  const { getAccessToken } = useAuth()
  const [instruction, setInstruction] = useState(QUICK_PROMPTS[0])
  const [isRunning, setIsRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [planResult, setPlanResult] = useState<PlanApiData | null>(null)
  const [streamToken, setStreamToken] = useState<string | null>(null)

  const { events, isStreaming } = useAgentTraceStream(
    planResult?.run_id ?? null,
    streamToken,
    planResult?.trace_events ?? [],
  )

  async function handleRunPlan(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault()
    if (!instruction.trim()) return

    setIsRunning(true)
    setError(null)
    try {
      const token = await getAccessToken()
      setStreamToken(token)
      const res = await apiRequest<BackendEnvelope<PlanApiData>>(
        `${API_BASE_URL}/agent/plan`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          getAccessToken: () => token,
          body: JSON.stringify({ instruction: instruction.trim() }),
        },
      )
      if (res.data?.data) {
        setPlanResult(res.data.data)
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Could not run the diagnostic agent plan.',
      )
    } finally {
      setIsRunning(false)
    }
  }

  return (
    <div className="page-content">
      <PageHeader
        actions={
          <Link className={buttonStyles('secondary')} to="/approvals">
            Open Approval Inbox
          </Link>
        }
        description="Run multi-agent cashflow diagnostics and watch the live Glass-Box reasoning trace."
        eyebrow="Governance"
        title="AI operations"
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
        <Card className="grid gap-5">
          <form className="grid gap-4" onSubmit={(e) => void handleRunPlan(e)}>
            <div className="grid gap-2">
              <label
                className="text-sm font-semibold text-[var(--text-primary)]"
                htmlFor="ai-ops-instruction"
              >
                Owner diagnostic instruction
              </label>
              <textarea
                className="min-h-24 w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2.5 text-sm text-[var(--text-primary)] focus-visible:border-[var(--color-link)]"
                id="ai-ops-instruction"
                onChange={(e) => setInstruction(e.currentTarget.value)}
                rows={3}
                value={instruction}
              />
            </div>

            <div className="flex flex-wrap gap-2">
              {QUICK_PROMPTS.map((preset, index) => (
                <button
                  className="rounded-md border border-[#BCE6FF] bg-[#F2FAFF] px-2.5 py-1.5 text-left text-xs font-medium text-[#006BB8] hover:border-[#0099FF]"
                  key={preset}
                  onClick={() => setInstruction(preset)}
                  type="button"
                >
                  Preset {index + 1}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Button disabled={isRunning} type="submit" variant="primary">
                {isRunning ? 'Running diagnostic plan...' : 'Run diagnostic plan'}
              </Button>
              {planResult && (
                <Badge tone={planResult.used_fallback ? 'warning' : 'info'}>
                  Model: {planResult.model_used}
                  {planResult.used_fallback ? ' (fallback)' : ''}
                </Badge>
              )}
            </div>
          </form>

          {error && (
            <ErrorBanner
              message={error}
              onDismiss={() => setError(null)}
              title="Diagnostic run failed"
            />
          )}

          {planResult ? (
            <div className="grid gap-4 border-t border-[var(--border-subtle)] pt-4">
              <div>
                <h2 className="m-0 text-base font-bold text-[var(--text-primary)]">
                  Causal summary
                </h2>
                <p className="mt-1.5 text-sm leading-relaxed text-[var(--text-secondary)]">
                  {planResult.causal_summary}
                </p>
              </div>
              {planResult.recommendations.length > 0 && (
                <div className="grid gap-2.5">
                  <h3 className="m-0 text-sm font-bold text-[var(--text-primary)]">
                    Staged policy drafts (WAITING_APPROVAL)
                  </h3>
                  {planResult.recommendations.map((rec) => (
                    <div
                      className="rounded-lg border border-amber-200 bg-amber-50/70 p-3.5 text-sm"
                      key={rec.pending_action_id}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-[var(--text-primary)]">
                          {rec.title}
                        </span>
                        <span className="font-[var(--font-mono)] text-xs font-semibold tabular-nums text-[#B45309]">
                          Est. Rp {rec.estimated_impact_idr}
                        </span>
                      </div>
                      <p className="m-0 mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
                        {rec.recommendation}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <EmptyState
              description="Submit an instruction above to run the Economist and Business Advisor agents."
              title="No diagnostic run yet"
              action={
                <Link className={buttonStyles('secondary')} to="/transactions">
                  Check a transaction file
                </Link>
              }
            />
          )}
        </Card>

        {/* Glass-Box Trace Panel styled per perlica_design.md Section 5 */}
        <section
          aria-label="Glass-Box reasoning trace"
          className="flex flex-col rounded-xl border border-[#1E293B] bg-[#0B1120] p-5 text-[#E2E8F0]"
        >
          <div className="flex items-center justify-between gap-3 border-b border-[#1E293B] pb-3">
            <span className="font-[var(--font-mono)] text-xs font-medium text-[#38BDF8]">
              GLASS-BOX SSE TRACE
            </span>
            <span className="inline-flex items-center gap-2 font-[var(--font-mono)] text-xs text-[#34D399]">
              {(isRunning || isStreaming) && (
                <span aria-hidden="true" className="pixel-loader" />
              )}
              {isRunning || isStreaming ? 'Streaming' : events.length > 0 ? 'Completed' : 'Idle'}
            </span>
          </div>

          {events.length === 0 ? (
            <div className="mt-4 space-y-2.5 font-[var(--font-mono)] text-xs leading-relaxed">
              <p className="m-0 text-[#38BDF8]">[Orchestrator] Waiting for diagnostic run...</p>
              <p className="m-0 text-[#E2E8F0]">
                Run a plan to stream real-time agent steps, deterministic tool calls, and HITL checkpoints.
              </p>
            </div>
          ) : (
            <ol className="m-0 mt-4 list-none space-y-3 p-0 font-[var(--font-mono)] text-xs leading-relaxed">
              {events.map((evt) => {
                const tone =
                  evt.event_type === 'run_failed'
                    ? 'text-[#FB7185]'
                    : evt.event_type === 'pending_action_created' ||
                        evt.event_type === 'fallback_triggered' ||
                        evt.event_type === 'self_heal_retry'
                      ? 'text-[#FBBF24]'
                      : evt.event_type === 'run_completed' || evt.event_type === 'tool_result'
                        ? 'text-[#34D399]'
                        : 'text-[#E2E8F0]'
                return (
                  <li className="flex gap-2.5" key={`${evt.run_id}-${evt.seq}`}>
                    <span className="shrink-0 text-[#38BDF8]">[{evt.agent}]</span>
                    <span className={tone}>{evt.summary}</span>
                  </li>
                )
              })}
            </ol>
          )}
        </section>
      </div>
    </div>
  )
}
