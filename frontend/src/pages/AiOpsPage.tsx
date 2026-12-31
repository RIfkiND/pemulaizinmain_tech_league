import { Link } from 'react-router-dom'
import { EmptyState } from '../components/shared/EmptyState'
import { PageHeader } from '../components/shared/PageHeader'
import { Card } from '../components/ui/Card'
import { buttonStyles } from '../lib/buttonStyles'

export function AiOpsPage() {
  return (
    <div className="mx-auto w-full max-w-5xl">
      <PageHeader
        description="Review agent activity and its human checkpoints before allowing work to proceed."
        eyebrow="Governance"
        title="AI operations"
      />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
        <Card className="grid gap-4">
          <p className="m-0 font-[var(--font-mono)] text-xs font-medium text-[#006BB8]">
            Trace and approval controls
          </p>
          <h2 className="m-0 text-lg font-bold text-[var(--text-primary)]">
            Automation should leave a record.
          </h2>
          <p className="m-0 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
            PERLICA is designed to show the steps behind a result and pause actions that
            need a person. This workspace preview is not connected to an agent provider.
          </p>
          <div className="pt-2">
            <EmptyState
              description="No live runs or trace events are available in this preview. No agent has been started."
              title="No agent activity"
              action={
                <Link className={buttonStyles('secondary')} to="/transactions">
                  Check a transaction file
                </Link>
              }
            />
          </div>
        </Card>

        {/* Glass-Box Trace Panel styled per perlica_design.md Section 5 */}
        <section
          aria-label="Glass-Box reasoning trace preview"
          className="flex flex-col rounded-xl border border-[#1E293B] bg-[#0B1120] p-5 text-[#E2E8F0]"
        >
          <div className="flex items-center justify-between gap-3 border-b border-[#1E293B] pb-3">
            <span className="font-[var(--font-mono)] text-xs font-medium text-[#38BDF8]">
              GLASS-BOX TRACE
            </span>
            <span className="inline-flex items-center gap-2 font-[var(--font-mono)] text-xs text-[#FBBF24]">
              <span aria-hidden="true" className="pixel-loader" />
              Idle
            </span>
          </div>
          <div className="mt-4 space-y-2.5 font-[var(--font-mono)] text-xs leading-relaxed">
            <p className="m-0 text-[#38BDF8]">[Orchestrator] Waiting for diagnostic run...</p>
            <p className="m-0 text-[#E2E8F0]">
              Connect the backend API to stream live SSE reasoning steps and HITL checkpoints.
            </p>
          </div>
        </section>
      </div>
    </div>
  )
}
