import { useEffect } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '../hooks/authContext'
import { sanitizeInternalRedirect } from '../lib/authRedirect'
import { supabase } from '../lib/supabaseClient'

// Guard against React StrictMode double-mounting exchanging the same PKCE code twice.
const handledCodes = new Set<string>()

export function AuthCallbackPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { status, profile, refreshProfile } = useAuth()

  const oauthError = searchParams.get('error')
  const oauthErrorDescription = searchParams.get('error_description')
  const code = searchParams.get('code')
  const nextParam = searchParams.get('next')
  const safeNext = sanitizeInternalRedirect(nextParam, '/overview')

  useEffect(() => {
    if (oauthError) {
      const params = new URLSearchParams()
      params.set('error', oauthError)
      if (oauthErrorDescription) {
        params.set('error_description', oauthErrorDescription)
      }
      if (nextParam) {
        params.set('next', safeNext)
      }
      void navigate(`/login?${params.toString()}`, { replace: true })
      return
    }

    let active = true

    async function completeExchange() {
      if (!supabase) {
        void navigate('/login', { replace: true })
        return
      }

      // Supabase client has `detectSessionInUrl: true`, so it may already have
      // exchanged the PKCE code and cleared the verifier from localStorage.
      const { data: existing } = await supabase.auth.getSession()
      if (!active) return
      if (existing.session) {
        await refreshProfile()
        return
      }

      if (code && !handledCodes.has(code)) {
        handledCodes.add(code)
        const { error } = await supabase.auth.exchangeCodeForSession(code)
        if (!active) return
        if (error) {
          // Re-check session in case automatic URL detection won the race.
          const { data: afterRace } = await supabase.auth.getSession()
          if (!active) return
          if (afterRace.session) {
            await refreshProfile()
            return
          }
          const params = new URLSearchParams({
            error: 'oauth_callback_failed',
            error_description: error.message,
          })
          void navigate(`/login?${params.toString()}`, { replace: true })
          return
        }
        await refreshProfile()
      }
    }

    void completeExchange()
    return () => {
      active = false
    }
  }, [code, navigate, nextParam, oauthError, oauthErrorDescription, refreshProfile, safeNext])

  useEffect(() => {
    if (oauthError) return
    if (status === 'authenticated' && profile?.primary_role && profile.primary_role !== 'user') {
      const defaultDest =
        profile.primary_role === 'field_staff' ? '/transactions' : '/overview'
      const target = nextParam ? safeNext : defaultDest
      void navigate(target, { replace: true })
    } else if (
      status === 'needs_setup' ||
      status === 'pending_access' ||
      status === 'no_role' ||
      status === 'error'
    ) {
      void navigate('/login', { replace: true })
    } else if (status === 'unauthenticated' && !code) {
      void navigate('/login', { replace: true })
    }
  }, [code, navigate, nextParam, oauthError, profile, safeNext, status])

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[var(--bg-canvas)] px-5 text-[var(--text-primary)]">
      <div
        aria-live="polite"
        className="flex items-center gap-3 rounded-xl border border-[#BCE6FF] bg-[#F2FAFF] px-6 py-4 text-sm font-semibold text-[#006BB8]"
        role="status"
      >
        <span aria-hidden="true" className="pixel-loader" />
        <span>Completing Google sign-in...</span>
      </div>
    </div>
  )
}
