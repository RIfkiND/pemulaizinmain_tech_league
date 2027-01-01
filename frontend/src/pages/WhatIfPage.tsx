import { Link } from 'react-router-dom'
import { WhatIfSimulatorSection } from '../components/features/what-if/WhatIfSimulatorSection'
import { PageHeader } from '../components/shared/PageHeader'
import { buttonStyles } from '../lib/buttonStyles'
import { whatIfBaselineResult } from '../mocks/perlicaMocks'

export function WhatIfPage() {
  return (
    <div className="page-content">
      <PageHeader
        actions={
          <Link className={buttonStyles('secondary')} to="/overview">
            Back to overview
          </Link>
        }
        description="Simulate cashflow recovery scenarios for UD Berkah Jaya Distribusi after the December 2026 cost spike."
        eyebrow="Forecasting"
        title="What-If Cashflow Simulator"
      />

      <WhatIfSimulatorSection baseline={whatIfBaselineResult} />
    </div>
  )
}
