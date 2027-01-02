import { Moon, Sun } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ErrorBanner } from '../components/shared/ErrorBanner'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { useAuth } from '../hooks/useAuth'
import { useTheme } from '../hooks/useTheme'
import { sanitizeInternalRedirect } from '../lib/authRedirect'
import {
  acceptWorkspaceInvitation,
  createInitialWorkspace,
  declineWorkspaceInvitation,
} from '../lib/perlicaApi'
import { isDemoMode } from '../lib/supabaseClient'
import type { UserRole } from '../types/contracts'

const demoRoles: Array<{
  role: UserRole
  title: string
  detail: string
}> = [
  { role: 'owner', title: 'Owner', detail: 'Full governance access' },
  { role: 'ops_manager', title: 'Operations Manager', detail: 'Operations and approvals' },
  { role: 'finance_staff', title: 'Finance Staff', detail: 'Review and ledger access' },
  { role: 'field_staff', title: 'Field Staff', detail: 'Own-upload transactions' },
]

function GoogleMark() {
  return (
    <svg
      aria-hidden="true"
      className="size-[18px] shrink-0"
      viewBox="0 0 24 24"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4" />
      <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853" />
      <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05" />
      <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335" />
    </svg>
  )
}

function resolveOAuthQueryError(
  errorCode: string | null,
  errorDescription: string | null,
): string | null {
  if (!errorCode) return null
  if (errorCode === 'access_denied') {
    return 'Google sign-in was cancelled. You can try again whenever you are ready.'
  }
  return errorDescription || 'Google sign-in could not be completed. Please try again.'
}

export function LoginPage() {
  const navigate = useNavigate()
  const { theme, toggleTheme } = useTheme()
  const [searchParams, setSearchParams] = useSearchParams()
  const {
    status,
    profile,
    isLoading,
    errorMessage,
    isConfigured,
    signInWithGoogle,
    signOut,
    switchDemoRole,
    refreshProfile,
    getAccessToken,
    clearError,
  } = useAuth()

  const [isGoogleSubmitting, setIsGoogleSubmitting] = useState(false)
  const [workspaceName, setWorkspaceName] = useState('')
  const [businessType, setBusinessType] = useState('')
  const [currencyCode, setCurrencyCode] = useState('IDR')
  const [actionBusy, setActionBusy] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  const nextParam = searchParams.get('next')
  const safeNext = sanitizeInternalRedirect(nextParam, '/overview')
  const queryError = resolveOAuthQueryError(
    searchParams.get('error'),
    searchParams.get('error_description'),
  )
  const displayError = actionError ?? errorMessage ?? queryError

  useEffect(() => {
    if (status !== 'authenticated' || !profile?.primary_role) return
    if (profile.primary_role === 'user') return

    if (profile.primary_role === 'field_staff') {
      void navigate('/transactions', { replace: true })
      return
    }

    void navigate(nextParam ? safeNext : '/overview', { replace: true })
  }, [status, profile, navigate, nextParam, safeNext])

  function dismissError(): void {
    setActionError(null)
    clearError()
    if (searchParams.has('error') || searchParams.has('error_description')) {
      const nextParams = new URLSearchParams(searchParams)
      nextParams.delete('error')
      nextParams.delete('error_description')
      setSearchParams(nextParams, { replace: true })
    }
  }

  async function submitGoogleLogin(): Promise<void> {
    dismissError()
    setIsGoogleSubmitting(true)
    try {
      await signInWithGoogle(safeNext)
    } finally {
      setIsGoogleSubmitting(false)
    }
  }

  async function handleCreateWorkspace(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault()
    if (!workspaceName.trim()) {
      setActionError('Enter a workspace or business name to continue.')
      return
    }
    setActionError(null)
    setActionBusy(true)
    try {
      await createInitialWorkspace(
        {
          name: workspaceName.trim(),
          business_type: businessType.trim() || null,
          currency_code: currencyCode.trim().toUpperCase() || 'IDR',
        },
        getAccessToken,
      )
      await refreshProfile()
      void navigate('/overview', { replace: true })
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Could not create the workspace.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  async function handleAcceptInvitation(invitationId: string): Promise<void> {
    setActionError(null)
    setActionBusy(true)
    try {
      await acceptWorkspaceInvitation(invitationId, getAccessToken)
      await refreshProfile()
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Could not accept this workspace invitation.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  async function handleDeclineInvitation(invitationId: string): Promise<void> {
    setActionError(null)
    setActionBusy(true)
    try {
      await declineWorkspaceInvitation(invitationId, getAccessToken)
      await refreshProfile()
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Could not decline this workspace invitation.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  function enterDemo(role: UserRole): void {
    dismissError()
    switchDemoRole(role)
  }

  const pendingInvites = profile?.pending_invitations ?? []

  return (
    <div className="grid h-dvh min-h-0 overflow-hidden bg-[var(--bg-canvas)] text-[var(--text-primary)] lg:grid-cols-[minmax(0,1.08fr)_minmax(440px,0.92fr)]">
      <section className="relative hidden h-full min-h-0 flex-col justify-between border-r border-[var(--border-subtle)] bg-[var(--color-primary-soft)] px-10 py-10 lg:flex xl:px-16">
        <div>
          <Link
            aria-label="PERLICA home"
            className="inline-flex min-h-11 items-center gap-3 font-[var(--font-pixel)] text-xl font-bold tracking-wider text-[var(--text-primary)] no-underline"
            to="/"
          >
            <span aria-hidden="true" className="inline-block size-3 bg-[#0099FF]" />
            <span>PERLICA</span>
          </Link>
        </div>

        <div className="max-w-xl">
          <p className="m-0 mb-4 font-[var(--font-mono)] text-xs font-semibold uppercase tracking-[0.12em] text-[#006BB8]">
            Governed finance workflow
          </p>
          <h1 className="m-0 max-w-[620px] text-balance text-5xl font-bold leading-[1.05] tracking-tight text-[var(--text-primary)]">
            From field record to reviewable ledger.
          </h1>
          <div className="mt-10 grid grid-cols-2 gap-x-8 gap-y-6 border-t border-[var(--border-subtle)] pt-6">
            <div>
              <p className="m-0 font-[var(--font-mono)] text-xs text-[#006BB8]">01 / Capture</p>
              <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                Upload daily transactions and keep validation status visible.
              </p>
            </div>
            <div>
              <p className="m-0 font-[var(--font-mono)] text-xs text-[#006BB8]">02 / Govern</p>
              <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                Route uncertain records through review, approval, and an audit trail.
              </p>
            </div>
            <div>
              <p className="m-0 font-[var(--font-mono)] text-xs text-[#006BB8]">03 / Analyze</p>
              <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                Turn approved records into cash-flow and what-if decisions.
              </p>
            </div>
            <div>
              <p className="m-0 font-[var(--font-mono)] text-xs text-[#006BB8]">04 / Trace</p>
              <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                Record every human and agent action for accountable follow-up.
              </p>
            </div>
          </div>
        </div>

        <p className="m-0 text-xs text-[var(--text-secondary)]">
          PERLICA governance workspace
        </p>
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 bottom-0 h-36 pixel-skyline"
        />
      </section>

      <main className="relative flex h-full min-h-0 flex-col items-center overflow-y-auto overscroll-contain px-5 py-16 sm:px-10">
        <button
          aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`}
          className="absolute right-5 top-5 inline-flex size-11 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] sm:right-8 sm:top-8"
          onClick={toggleTheme}
          type="button"
        >
          {theme === 'light' ? (
            <Moon aria-hidden="true" size={18} />
          ) : (
            <Sun aria-hidden="true" size={18} />
          )}
        </button>

        <section
          aria-labelledby="login-heading"
          className="my-auto w-full max-w-[460px] shrink-0"
        >
          <Link
            aria-label="PERLICA home"
            className="mb-8 inline-flex min-h-11 items-center gap-3 font-[var(--font-pixel)] text-xl font-bold tracking-wider text-[var(--text-primary)] no-underline lg:hidden"
            to="/"
          >
            <span aria-hidden="true" className="inline-block size-3 bg-[#0099FF]" />
            <span>PERLICA</span>
          </Link>

          {status === 'needs_setup' && profile ? (
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6 sm:p-8">
              <p className="m-0 mb-2 font-[var(--font-mono)] text-xs font-semibold uppercase tracking-[0.08em] text-[#006BB8]">
                Initial workspace setup
              </p>
              <h1
                className="m-0 text-balance text-2xl font-bold tracking-tight text-[var(--text-primary)]"
                id="login-heading"
              >
                Create Your PERLICA Workspace
              </h1>
              <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                Signed in as{' '}
                <span className="font-[var(--font-mono)] text-xs text-[var(--text-primary)]">
                  {profile.email}
                </span>
                . Set up your single business workspace to become the workspace owner.
              </p>

              {displayError && (
                <div className="mt-5">
                  <ErrorBanner
                    message={displayError}
                    onDismiss={dismissError}
                    title="Workspace setup failed"
                  />
                </div>
              )}

              <form
                className="mt-6 grid gap-4"
                onSubmit={(e) => void handleCreateWorkspace(e)}
              >
                <Input
                  disabled={actionBusy}
                  id="workspace-name"
                  label="Workspace / Business name"
                  onChange={(e) => setWorkspaceName(e.currentTarget.value)}
                  placeholder="UD Berkah Jaya Distribusi"
                  required
                  value={workspaceName}
                />
                <Input
                  disabled={actionBusy}
                  id="workspace-business-type"
                  label="Business type (optional)"
                  onChange={(e) => setBusinessType(e.currentTarget.value)}
                  placeholder="Wholesale Distribution"
                  value={businessType}
                />
                <Input
                  disabled={actionBusy}
                  id="workspace-currency"
                  label="Default currency"
                  onChange={(e) => setCurrencyCode(e.currentTarget.value)}
                  value={currencyCode}
                />
                <Button disabled={actionBusy} type="submit" variant="primary">
                  {actionBusy ? 'Creating workspace...' : 'Create workspace & continue as Owner'}
                </Button>
              </form>

              <div className="mt-5 border-t border-[var(--border-subtle)] pt-4">
                <button
                  className="inline-flex min-h-10 items-center text-sm font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  onClick={() => void signOut()}
                  type="button"
                >
                  Sign out
                </button>
              </div>
            </div>
          ) : (status === 'pending_access' || status === 'no_role') && profile ? (
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6 sm:p-8">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="m-0 font-[var(--font-mono)] text-xs font-semibold uppercase tracking-[0.08em] text-[#006BB8]">
                  Workspace access
                </p>
                <Badge tone="neutral">
                  <span className="font-[var(--font-mono)]">user</span>
                </Badge>
              </div>

              <h1
                className="m-0 mt-2 text-balance text-2xl font-bold tracking-tight text-[var(--text-primary)]"
                id="login-heading"
              >
                {profile.workspace?.name ?? 'PERLICA Workspace'}
              </h1>
              <p className="mt-2 font-[var(--font-mono)] text-xs text-[var(--text-secondary)]">
                {profile.email}
              </p>

              {displayError && (
                <div className="mt-5">
                  <ErrorBanner
                    message={displayError}
                    onDismiss={dismissError}
                    title="Workspace invitation error"
                  />
                </div>
              )}

              {pendingInvites.length > 0 ? (
                <div className="mt-6 grid gap-3">
                  {pendingInvites.map((invite) => (
                    <div
                      className="rounded-lg border border-[#BCE6FF] bg-[var(--color-primary-soft)] p-4"
                      key={invite.id}
                    >
                      <p className="m-0 text-sm font-semibold text-[var(--text-primary)]">
                        You have a workspace invitation
                      </p>
                      <p className="mt-1 mb-0 text-xs leading-relaxed text-[var(--text-secondary)]">
                        Workspace:{' '}
                        <span className="font-semibold text-[var(--text-primary)]">
                          {invite.workspace_name}
                        </span>{' '}
                        · Role:{' '}
                        <span className="font-[var(--font-mono)] font-semibold text-[#006BB8]">
                          {invite.role_code}
                        </span>
                      </p>
                      <div className="mt-4 flex flex-wrap gap-2">
                        <Button
                          disabled={actionBusy}
                          onClick={() => void handleAcceptInvitation(invite.id)}
                          variant="primary"
                        >
                          {actionBusy ? 'Accepting...' : 'Accept Invitation'}
                        </Button>
                        <Button
                          disabled={actionBusy}
                          onClick={() => void handleDeclineInvitation(invite.id)}
                          variant="quiet"
                        >
                          Decline
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="mt-6 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-4 text-sm text-[var(--text-secondary)]">
                  <p className="m-0 font-semibold text-[var(--text-primary)]">
                    Pending workspace invitation
                  </p>
                  <p className="mt-1.5 mb-0 leading-relaxed">
                    Your account has basic <span className="font-[var(--font-mono)]">user</span>{' '}
                    access. Ask your business owner to invite{' '}
                    <span className="font-[var(--font-mono)] text-xs text-[var(--text-primary)]">
                      {profile.email}
                    </span>{' '}
                    from Workspace Settings, then refresh your status.
                  </p>
                </div>
              )}

              <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-subtle)] pt-4">
                <Button
                  disabled={actionBusy}
                  onClick={() => void refreshProfile()}
                  variant="secondary"
                >
                  Refresh status
                </Button>
                <Button
                  disabled={actionBusy}
                  onClick={() => void signOut()}
                  variant="quiet"
                >
                  Sign out
                </Button>
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6 sm:p-8">
              <p className="m-0 mb-2 font-[var(--font-mono)] text-xs font-semibold uppercase tracking-[0.08em] text-[#006BB8]">
                Workspace sign in
              </p>
              <h1
                className="m-0 text-balance text-2xl font-bold tracking-tight text-[var(--text-primary)] sm:text-3xl"
                id="login-heading"
              >
                Sign in to PERLICA
              </h1>
              <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
                Authenticate with your Google workspace account to review ledgers, cash-flow
                diagnostics, and pending approvals.
              </p>

              {displayError && (
                <div className="mt-6">
                  <ErrorBanner
                    message={displayError}
                    onDismiss={dismissError}
                    title="Sign-in could not be completed"
                  />
                </div>
              )}

              <div className="mt-6 grid gap-3">
                <button
                  className="pixel-hover inline-flex min-h-12 w-full items-center justify-center gap-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-4 py-3 text-sm font-semibold text-[var(--text-primary)] transition-[border-color,background-color] duration-150 hover:border-[#0099FF] hover:bg-[var(--color-primary-soft)] disabled:cursor-not-allowed disabled:opacity-55"
                  disabled={!isConfigured || isLoading || isGoogleSubmitting || isDemoMode}
                  onClick={() => void submitGoogleLogin()}
                  type="button"
                >
                  {isLoading || isGoogleSubmitting ? (
                    <span aria-hidden="true" className="pixel-loader" />
                  ) : (
                    <GoogleMark />
                  )}
                  <span>
                    {isGoogleSubmitting
                      ? 'Redirecting to Google...'
                      : isLoading
                        ? 'Checking session...'
                        : 'Continue with Google'}
                  </span>
                </button>

                {!isConfigured && !isDemoMode && (
                  <p className="m-0 text-xs text-[var(--text-secondary)]">
                    Configure <span className="font-mono">VITE_SUPABASE_URL</span> and{' '}
                    <span className="font-mono">VITE_SUPABASE_ANON_KEY</span> to enable Google
                    OAuth.
                  </p>
                )}
              </div>

              <div className="mt-6 border-t border-[var(--border-subtle)] pt-4">
                <Link
                  className="inline-flex min-h-10 items-center text-sm font-medium text-[#006BB8] no-underline hover:underline"
                  to="/"
                >
                  Back to PERLICA home
                </Link>
              </div>
            </div>
          )}

          {isDemoMode && (
            <div className="mt-6 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
              <h2 className="m-0 text-sm font-bold text-[var(--text-primary)]">
                Offline Demo Preview
              </h2>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Enabled because VITE_DEMO_MODE=true. Switch roles without a live OAuth session.
              </p>
              <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
                {demoRoles.map(({ role, title, detail }) => (
                  <button
                    className="flex min-h-[68px] flex-col items-start justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3.5 py-2.5 text-left transition-[border-color,background-color] duration-150 hover:border-[#0099FF] hover:bg-[var(--color-primary-soft)]"
                    key={role}
                    onClick={() => enterDemo(role)}
                    type="button"
                  >
                    <span className="text-sm font-bold text-[var(--text-primary)]">{title}</span>
                    <span className="mt-0.5 text-xs text-[var(--text-secondary)]">{detail}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>
      </main>
    </div>
  )
}
