import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import type { Session } from '@supabase/supabase-js'
import { apiRequest, ApiClientError } from '../lib/apiClient'
import { sanitizeInternalRedirect } from '../lib/authRedirect'
import { API_BASE_URL, isSupabaseConfigured, supabase } from '../lib/supabaseClient'
import type { AuthProfile } from '../types/contracts'
import { AuthContext, type AuthContextValue, type AuthStatus } from './authContext'

interface BackendEnvelope<T> {
  success: boolean
  data: T
  meta?: Record<string, unknown>
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>(() =>
    isSupabaseConfigured ? 'loading' : 'unauthenticated',
  )
  const [session, setSession] = useState<Session | null>(null)
  const [profile, setProfile] = useState<AuthProfile | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const fetchBackendProfile = useCallback(async (activeSession: Session | null) => {
    if (!activeSession?.access_token) {
      setProfile(null)
      setStatus('unauthenticated')
      return
    }

    setStatus('loading')
    setErrorMessage(null)

    try {
      const response = await apiRequest<BackendEnvelope<AuthProfile>>(
        `${API_BASE_URL}/auth/me`,
        {
          method: 'GET',
          getAccessToken: () => activeSession.access_token,
        },
      )
      const loadedProfile = response.data?.data ?? null
      if (!loadedProfile) {
        setProfile(null)
        setErrorMessage('The server returned an empty user profile.')
        setStatus('error')
        return
      }

      setProfile(loadedProfile)
      if (!loadedProfile.roles || loadedProfile.roles.length === 0) {
        setStatus('no_role')
      } else {
        setStatus('authenticated')
      }
    } catch (err) {
      setProfile(null)
      if (err instanceof ApiClientError && err.status === 401) {
        setStatus('unauthenticated')
        setErrorMessage('Your session has expired. Please sign in again.')
        return
      }
      setErrorMessage(
        err instanceof Error
          ? err.message
          : 'Could not verify your account with the PERLICA backend.',
      )
      setStatus('error')
    }
  }, [])

  useEffect(() => {
    if (!supabase) return

    let active = true

    async function initSession() {
      if (!supabase) return
      const { data, error } = await supabase.auth.getSession()
      if (!active) return
      if (error) {
        setErrorMessage(error.message)
        setStatus('error')
        return
      }
      setSession(data.session)
      await fetchBackendProfile(data.session)
    }

    void initSession()

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (!active) return
      setSession(nextSession)
      void fetchBackendProfile(nextSession)
    })

    return () => {
      active = false
      subscription.unsubscribe()
    }
  }, [fetchBackendProfile])

  const signInWithGoogle = useCallback(async (nextPath?: string | null) => {
    if (!supabase) {
      setErrorMessage(
        'Supabase Auth is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.',
      )
      setStatus('error')
      return
    }

    setErrorMessage(null)
    const safeNext = sanitizeInternalRedirect(nextPath, '/overview')
    const callbackUrl = new URL('/auth/callback', window.location.origin)
    callbackUrl.searchParams.set('next', safeNext)

    const { error } = await supabase.auth.signInWithOAuth({
      provider: 'google',
      options: {
        redirectTo: callbackUrl.toString(),
      },
    })

    if (error) {
      setErrorMessage(error.message)
      setStatus('error')
    }
  }, [])

  const signOut = useCallback(async () => {
    if (supabase) {
      await supabase.auth.signOut()
    }
    setSession(null)
    setProfile(null)
    setErrorMessage(null)
    setStatus('unauthenticated')
  }, [])

  const refreshProfile = useCallback(async () => {
    if (!supabase) return
    const { data } = await supabase.auth.getSession()
    setSession(data.session)
    await fetchBackendProfile(data.session)
  }, [fetchBackendProfile])

  const getAccessToken = useCallback(async (): Promise<string | null> => {
    if (!supabase) return null
    const { data } = await supabase.auth.getSession()
    return data.session?.access_token ?? null
  }, [])

  const clearError = useCallback(() => {
    setErrorMessage(null)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      session,
      profile,
      errorMessage,
      isConfigured: isSupabaseConfigured,
      signInWithGoogle,
      signOut,
      refreshProfile,
      getAccessToken,
      clearError,
    }),
    [
      status,
      session,
      profile,
      errorMessage,
      signInWithGoogle,
      signOut,
      refreshProfile,
      getAccessToken,
      clearError,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
