import { useEffect, useState } from 'react'
import { Clock, LogOut, RefreshCw } from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ErrorBanner } from '../components/shared/ErrorBanner'
import { Button } from '../components/ui/Button'
import { useAuth } from '../hooks/authContext'
import { sanitizeInternalRedirect } from '../lib/authRedirect'

function GoogleMark() {
  return (
    <svg
      aria-hidden="true"
      className="size-[18px] shrink-0"
      viewBox="0 0 24 24"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path
        d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
        fill="#4285F4"
      />
      <path
        d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
        fill="#34A853"
      />
      <path
        d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
        fill="#FBBC05"
      />
      <path
        d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
        fill="#EA4335"
      />
    </svg>
  )
}

export function LoginPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const {
    status,
    profile,
    errorMessage,
    isConfigured,
    signInWithGoogle,
    signOut,
    refreshProfile,
    clearError,
  } = useAuth()
  const [isRedirecting, setIsRedirecting] = useState(false)

  const nextParam = searchParams.get('next')
  const safeNext = sanitizeInternalRedirect(nextParam, '/overview')
  const oauthError = searchParams.get('error')
  const oauthErrorDescription = searchParams.get('error_description')

  const isCancelled = oauthError === 'access_denied'
  const callbackFailureMessage =
    oauthError && !isCancelled
      ? oauthErrorDescription || 'Google sign-in could not be completed. Please try again.'
      : null

  useEffect(() => {
    if (status === 'authenticated' && profile?.primary_role) {
      const defaultDest =
        profile.primary_role === 'field_staff' ? '/transactions' : '/overview'
      const target = nextParam ? safeNext : defaultDest
      void navigate(target, { replace: true })
    }
  }, [status, profile, navigate, nextParam, safeNext])

  async function handleGoogleSignIn(): Promise<void> {
    setIsRedirecting(true)
    try {
      await signInWithGoogle(safeNext)
    } finally {
      setIsRedirecting(false)
    }
  }

  const showLoading = status === 'loading' || isRedirecting
  const effectiveError = errorMessage || callbackFailureMessage

  return (
    <div className="flex min-h-screen flex-col bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <main className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-5 py-12">
        <section
          aria-labelledby="login-heading"
          className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-7 sm:p-8"
        >
          <div className="mb-6 flex items-center gap-2.5">
            <span aria-hidden="true" className="inline-block size-3.5 bg-[#0099FF]" />
            <span className="font-[var(--font-pixel)] text-2xl font-bold tracking-wider text-[var(--text-primary)]">
              PERLICA
            </span>
          </div>

          {status === 'no_role' && profile ? (
            <div className="grid gap-4">
              <div className="inline-flex w-fit items-center gap-2 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-[#B45309]">
                <Clock aria-hidden="true" size={14} />
                <span>Waiting for role assignment</span>
              </div>
              <h1
                className="m-0 text-balance text-2xl font-bold tracking-tight text-[var(--text-primary)]"
                id="login-heading"
              >
                Your account is waiting for access
              </h1>
              <p className="m-0 text-sm leading-relaxed text-[var(--text-secondary)]">
                You are signed in as{' '}
                <span className="font-[var(--font-mono)] font-medium text-[var(--text-primary)]">
                  {profile.email}
                </span>
                , but an owner has not assigned a workspace role to your account yet.
              </p>
              <div className="mt-2 flex flex-wrap gap-2.5">
                <Button
                  className="pixel-hover"
                  onClick={() => void refreshProfile()}
                  variant="secondary"
                >
                  <RefreshCw aria-hidden="true" size={15} />
                  <span>Check again</span>
                </Button>
                <Button
                  className="pixel-hover"
                  onClick={() => void signOut()}
                  variant="quiet"
                >
                  <LogOut aria-hidden="true" size={15} />
                  <span>Sign out</span>
                </Button>
              </div>
            </div>
          ) : (
            <div className="grid gap-5">
              <div>
                <h1
                  className="m-0 text-balance text-2xl font-bold tracking-tight text-[var(--text-primary)]"
                  id="login-heading"
                >
                  Sign in to PERLICA
                </h1>
                <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                  Use your Google account to open your MSME finance workspace.
                </p>
              </div>

              {isCancelled && (
                <div
                  className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-[#B45309]"
                  role="status"
                >
                  Sign-in was cancelled. You can continue with Google whenever you are ready.
                </div>
              )}

              {effectiveError && (
                <ErrorBanner
                  message={effectiveError}
                  onDismiss={clearError}
                  title="Sign-in failed"
                />
              )}

              {showLoading ? (
                <div
                  aria-live="polite"
                  className="flex min-h-11 items-center justify-center gap-3 rounded-lg border border-[#BCE6FF] bg-[#F2FAFF] px-4 py-3 text-sm font-semibold text-[#006BB8]"
                  role="status"
                >
                  <span aria-hidden="true" className="pixel-loader" />
                  <span>
                    {isRedirecting ? 'Redirecting to Google...' : 'Checking your session...'}
                  </span>
                </div>
              ) : (
                <button
                  className="pixel-hover inline-flex min-h-11 w-full items-center justify-center gap-3 rounded-lg border border-[#747775] bg-white px-4 py-2.5 text-sm font-semibold text-[#1F1F1F] transition-[background-color,border-color] duration-150 hover:bg-[#F8FAFC] disabled:pointer-events-none disabled:opacity-55"
                  disabled={!isConfigured}
                  onClick={() => void handleGoogleSignIn()}
                  type="button"
                >
                  <GoogleMark />
                  <span>Continue with Google</span>
                </button>
              )}

              {!isConfigured && (
                <p className="m-0 font-[var(--font-mono)] text-xs text-[var(--text-secondary)]">
                  Configure VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in frontend/.env to enable Google sign-in.
                </p>
              )}
            </div>
          )}

          <div className="mt-6 border-t border-[var(--border-subtle)] pt-4">
            <Link
              className="inline-flex min-h-11 items-center text-sm font-semibold text-[#006BB8] no-underline hover:underline"
              to="/"
            >
              Back to home
            </Link>
          </div>
        </section>
      </main>

      {/* Short pixel skyline at the bottom */}
      <div aria-hidden="true" className="pixel-skyline w-full" />
    </div>
  )
}
