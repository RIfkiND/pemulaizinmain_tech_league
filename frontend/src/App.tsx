import { useEffect, type ReactNode } from 'react'
import {
  BrowserRouter,
  Link,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from 'react-router-dom'
import { EmptyState } from './components/shared/EmptyState'
import { PageHeader } from './components/shared/PageHeader'
import { Card } from './components/ui/Card'
import { WorkspaceLayout } from './components/features/layout/WorkspaceLayout'
import { AuthProvider } from './hooks/AuthProvider'
import { useAuth } from './hooks/authContext'
import { useTheme } from './hooks/useTheme'
import { buttonStyles } from './lib/buttonStyles'
import { AiOpsPage } from './pages/AiOpsPage'
import { ApprovalsPage } from './pages/ApprovalsPage'
import { AuditPage } from './pages/AuditPage'
import { AuthCallbackPage } from './pages/AuthCallbackPage'
import { LandingPage } from './pages/LandingPage'
import { LedgerPage } from './pages/LedgerPage'
import { LoginPage } from './pages/LoginPage'
import { OverviewPage } from './pages/OverviewPage'
import { SettingsPage } from './pages/SettingsPage'
import { TransactionsPage } from './pages/TransactionsPage'
import { WhatIfPage } from './pages/WhatIfPage'
import type { UserRole } from './types/contracts'

const ANALYSIS_ROLES: UserRole[] = ['owner', 'ops_manager', 'finance_staff']
const ALL_ROLES: UserRole[] = ['owner', 'ops_manager', 'finance_staff', 'field_staff']
const OWNER_ONLY: UserRole[] = ['owner']

function RoleGuard({
  allowed,
  children,
}: {
  allowed: UserRole[]
  children: ReactNode
}) {
  const { profile } = useAuth()
  const userRoles = profile?.roles ?? []
  const hasAccess = userRoles.some((role) => allowed.includes(role))

  if (!hasAccess) {
    const fallbackPath =
      profile?.primary_role === 'field_staff' ? '/transactions' : '/overview'
    return (
      <div className="page-content">
        <PageHeader
          description="Your current workspace role does not include permission to open this view."
          eyebrow="Access restricted"
          title="Access restricted"
        />
        <Card>
          <EmptyState
            description="Contact your Business Owner if you need additional workspace permissions."
            title="Insufficient role permissions"
            action={
              <Link className={buttonStyles('secondary')} to={fallbackPath}>
                Return to allowed workspace
              </Link>
            }
          />
        </Card>
      </div>
    )
  }

  return <>{children}</>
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
          <span>Workspace</span>
        </div>
      </footer>
    </div>
  )
}

function ProtectedWorkspace({
  theme,
  onToggleTheme,
}: {
  theme: 'light' | 'dark'
  onToggleTheme: () => void
}) {
  const location = useLocation()
  const navigate = useNavigate()
  const { status, profile, signOut } = useAuth()

  if (status === 'loading') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--bg-canvas)] px-5">
        <div
          aria-live="polite"
          className="flex items-center gap-3 rounded-xl border border-[#BCE6FF] bg-[#F2FAFF] px-6 py-4 text-sm font-semibold text-[#006BB8]"
          role="status"
        >
          <span aria-hidden="true" className="pixel-loader" />
          <span>Restoring your session...</span>
        </div>
      </div>
    )
  }

  if (status === 'no_role') {
    return <Navigate replace to="/login" />
  }

  if (status !== 'authenticated' || !profile?.primary_role) {
    const next = encodeURIComponent(`${location.pathname}${location.search}`)
    return <Navigate replace to={`/login?next=${next}`} />
  }

  async function handleSignOut(): Promise<void> {
    await signOut()
    void navigate('/login', { replace: true })
  }

  return (
    <WorkspaceLayout
      onSignOut={() => void handleSignOut()}
      onToggleTheme={onToggleTheme}
      role={profile.primary_role}
      theme={theme}
      userEmail={profile.email}
    />
  )
}

function AppRoutes() {
  const location = useLocation()
  const { theme, toggleTheme } = useTheme()

  useEffect(() => {
    const pageTitles: Record<string, string> = {
      '/': 'Financial governance',
      '/login': 'Sign in',
      '/auth/callback': 'Signing in',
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
      <Route element={<AuthCallbackPage />} path="/auth/callback" />
      <Route
        element={
          <ProtectedWorkspace onToggleTheme={toggleTheme} theme={theme} />
        }
      >
        <Route
          element={
            <RoleGuard allowed={ANALYSIS_ROLES}>
              <OverviewPage />
            </RoleGuard>
          }
          path="overview"
        />
        <Route
          element={
            <RoleGuard allowed={ALL_ROLES}>
              <TransactionsPage />
            </RoleGuard>
          }
          path="transactions"
        />
        <Route
          element={
            <RoleGuard allowed={ANALYSIS_ROLES}>
              <AiOpsPage />
            </RoleGuard>
          }
          path="ai-ops"
        />
        <Route
          element={
            <RoleGuard allowed={ANALYSIS_ROLES}>
              <WhatIfPage />
            </RoleGuard>
          }
          path="what-if"
        />
        <Route
          element={
            <RoleGuard allowed={ANALYSIS_ROLES}>
              <ApprovalsPage />
            </RoleGuard>
          }
          path="approvals"
        />
        <Route
          element={
            <RoleGuard allowed={ANALYSIS_ROLES}>
              <LedgerPage />
            </RoleGuard>
          }
          path="ledger"
        />
        <Route
          element={
            <RoleGuard allowed={ANALYSIS_ROLES}>
              <AuditPage />
            </RoleGuard>
          }
          path="audit"
        />
        <Route
          element={
            <RoleGuard allowed={OWNER_ONLY}>
              <SettingsPage />
            </RoleGuard>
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
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
