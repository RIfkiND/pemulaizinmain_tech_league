import { useEffect } from 'react'
import {
  BrowserRouter,
  Link,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom'
import { EmptyState } from './components/shared/EmptyState'
import { PageHeader } from './components/shared/PageHeader'
import { Card } from './components/ui/Card'
import { WorkspaceLayout } from './components/features/layout/WorkspaceLayout'
import { AiOpsPage } from './pages/AiOpsPage'
import { LandingPage } from './pages/LandingPage'
import { TransactionsPage } from './pages/TransactionsPage'
import { buttonStyles } from './lib/buttonStyles'
import { useTheme } from './hooks/useTheme'

interface PlaceholderPageProps {
  title: string
  description: string
}

function PlaceholderPage({ title, description }: PlaceholderPageProps) {
  return (
    <div className="mx-auto w-full max-w-5xl">
      <PageHeader description={description} eyebrow="Phase 2" title={title} />
      <Card>
        <EmptyState
          description={`${title} is not connected in this phase. This destination is reserved for the next frontend handoff.`}
          title="Coming soon"
          action={
            <Link className={buttonStyles('secondary')} to="/overview">
              Return to workspace overview
            </Link>
          }
        />
      </Card>
    </div>
  )
}

function LoginPage() {
  return (
    <div className="flex min-h-screen flex-col bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <header className="mx-auto flex min-h-[76px] w-full max-w-[1440px] items-center justify-between gap-5 border-b border-[var(--border-subtle)] px-6 sm:px-14">
        <Link
          aria-label="PERLICA home"
          className="inline-flex min-h-11 items-center gap-2 font-[var(--font-pixel)] text-xl font-bold tracking-wider text-[var(--text-primary)] no-underline"
          to="/"
        >
          <span aria-hidden="true" className="inline-block size-3 bg-[#0099FF]" />
          <span>PERLICA</span>
        </Link>
        <nav aria-label="Main navigation">
          <Link
            className="inline-flex min-h-11 items-center text-sm font-medium text-[var(--text-secondary)] no-underline hover:text-[#006BB8]"
            to="/"
          >
            Home
          </Link>
        </nav>
      </header>
      <main className="mx-auto flex w-full max-w-lg flex-1 flex-col justify-center px-6 py-12">
        <p className="m-0 mb-2 font-[var(--font-mono)] text-xs font-medium text-[#006BB8]">
          Account access
        </p>
        <h1 className="m-0 text-3xl font-bold tracking-tight text-[var(--text-primary)]">
          Sign in to PERLICA
        </h1>
        <p className="mt-3 text-base leading-relaxed text-[var(--text-secondary)]">
          Sign-in is not connected in this frontend preview. Continue to the workspace
          preview or return when authentication is available.
        </p>
        <div className="mt-6">
          <Link className={buttonStyles('primary')} to="/overview">
            Open workspace preview
          </Link>
        </div>
      </main>
      <div aria-hidden="true" className="pixel-skyline w-full" />
      <footer className="border-t border-[var(--border-subtle)] bg-[var(--bg-surface)]">
        <div className="mx-auto flex min-h-14 w-full max-w-[1440px] items-center justify-between gap-4 px-6 text-xs text-[var(--text-secondary)] sm:px-14">
          <span className="font-[var(--font-pixel)] text-sm font-bold tracking-wider text-[var(--text-primary)]">
            PERLICA
          </span>
          <span>Sign-in preview</span>
        </div>
      </footer>
    </div>
  )
}

function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <header className="mx-auto flex min-h-[76px] w-full max-w-[1440px] items-center justify-between gap-5 border-b border-[var(--border-subtle)] px-6 sm:px-14">
        <Link
          aria-label="PERLICA home"
          className="inline-flex min-h-11 items-center gap-2 font-[var(--font-pixel)] text-xl font-bold tracking-wider text-[var(--text-primary)] no-underline"
          to="/"
        >
          <span aria-hidden="true" className="inline-block size-3 bg-[#0099FF]" />
          <span>PERLICA</span>
        </Link>
        <nav aria-label="Main navigation">
          <Link
            className="inline-flex min-h-11 items-center text-sm font-medium text-[var(--text-secondary)] no-underline hover:text-[#006BB8]"
            to="/"
          >
            Home
          </Link>
        </nav>
      </header>
      <main className="mx-auto flex w-full max-w-lg flex-1 flex-col justify-center px-6 py-12">
        <p className="m-0 mb-2 font-[var(--font-mono)] text-xs font-medium text-[#006BB8]">
          Page not found
        </p>
        <h1 className="m-0 text-3xl font-bold tracking-tight text-[var(--text-primary)]">
          This address is not in the workspace.
        </h1>
        <div className="mt-6">
          <Link className={buttonStyles('primary')} to="/">
            Return to PERLICA
          </Link>
        </div>
      </main>
      <footer className="border-t border-[var(--border-subtle)] bg-[var(--bg-surface)]">
        <div className="mx-auto flex min-h-14 w-full max-w-[1440px] items-center justify-between gap-4 px-6 text-xs text-[var(--text-secondary)] sm:px-14">
          <span className="font-[var(--font-pixel)] text-sm font-bold tracking-wider text-[var(--text-primary)]">
            PERLICA
          </span>
          <span>Workspace preview</span>
        </div>
      </footer>
    </div>
  )
}

function AppRoutes() {
  const location = useLocation()
  const { theme, toggleTheme } = useTheme()

  useEffect(() => {
    const pageTitles: Record<string, string> = {
      '/': 'Financial governance',
      '/login': 'Sign in',
      '/overview': 'Overview',
      '/transactions': 'Transactions',
      '/ai-ops': 'AI operations',
      '/what-if': 'What-if analysis',
      '/approvals': 'Approvals',
      '/ledger': 'Ledger',
      '/audit': 'Audit',
      '/settings': 'Settings',
    }
    const pageTitle = pageTitles[location.pathname] ?? 'Page not found'
    document.title = `${pageTitle} | PERLICA`
  }, [location.pathname])

  return (
    <Routes>
      <Route element={<LandingPage />} path="/" />
      <Route element={<LoginPage />} path="/login" />
      <Route
        element={
          <WorkspaceLayout
            onToggleTheme={toggleTheme}
            role="owner"
            theme={theme}
          />
        }
      >
        <Route
          element={
            <PlaceholderPage
              description="A decision-focused view of current financial activity and items that need attention."
              title="Overview"
            />
          }
          path="overview"
        />
        <Route element={<TransactionsPage />} path="transactions" />
        <Route element={<AiOpsPage />} path="ai-ops" />
        <Route
          element={
            <PlaceholderPage
              description="Compare cashflow outcomes by changing explicit assumptions."
              title="What-if analysis"
            />
          }
          path="what-if"
        />
        <Route
          element={
            <PlaceholderPage
              description="Review actions that require a person before they can proceed."
              title="Approvals"
            />
          }
          path="approvals"
        />
        <Route
          element={
            <PlaceholderPage
              description="Inspect journal entries and their source records."
              title="Ledger"
            />
          }
          path="ledger"
        />
        <Route
          element={
            <PlaceholderPage
              description="Follow recorded changes and decisions across the workspace."
              title="Audit"
            />
          }
          path="audit"
        />
        <Route
          element={
            <PlaceholderPage
              description="Workspace preferences and provider configuration."
              title="Settings"
            />
          }
          path="settings"
        />
      </Route>
      <Route element={<NotFoundPage />} path="*" />
    </Routes>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  )
}

export default App
