import {
  createElement,
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import type { Session } from '@supabase/supabase-js'
import { apiRequest, ApiClientError } from '../lib/apiClient'
import { API_BASE_URL, isDemoMode, isSupabaseConfigured, supabase } from '../lib/supabaseClient'
import { sanitizeInternalRedirect } from '../lib/authRedirect'
import type { AuthProfile, UserRole } from '../types/contracts'

export type AuthStatus =
  | 'loading'
  | 'unauthenticated'
  | 'authenticated'
  | 'needs_setup'
  | 'pending_access'
  | 'no_role'
  | 'error'

export type OAuthProvider = 'google' | 'github'

export interface AuthContextValue {
  user: AuthProfile | null
  profile: AuthProfile | null
  isLoading: boolean
  status: AuthStatus
  session: Session | null
  errorMessage: string | null
  isConfigured: boolean
  signInWithOAuth: (provider?: OAuthProvider, nextPath?: string | null) => Promise<void>
  signInWithGoogle: (nextPath?: string | null) => Promise<void>
  signOut: () => Promise<void>
  switchDemoRole: (role: UserRole) => void
  hasRole: (roles: UserRole[]) => boolean
  refreshProfile: () => Promise<void>
  getAccessToken: () => Promise<string | null>
  clearError: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

const DEMO_ROLE_STORAGE_KEY = 'perlica-demo-role'

function getStoredDemoRole(): UserRole | null {
  const storedRole = window.localStorage.getItem(DEMO_ROLE_STORAGE_KEY)
  return [
    'owner',
    'ops_manager',
    'finance_staff',
    'field_staff',
  ].includes(storedRole as UserRole)
    ? (storedRole as UserRole)
    : null
}

function demoProfile(role: UserRole): AuthProfile {
  const roleLabels: Record<UserRole, string> = {
    owner: 'Owner',
    ops_manager: 'Operations Manager',
    finance_staff: 'Finance Staff',
    field_staff: 'Field Staff',
    user: 'Authenticated User',
  }

  return {
    id: `demo-${role}`,
    email: `${role}@demo.perlica.id`,
    full_name: roleLabels[role],
    primary_role: role,
    roles: [role],
    permissions: {
      can_upload: role !== 'user',
      can_view_ledger: role !== 'field_staff' && role !== 'user',
      can_run_agents: role !== 'field_staff' && role !== 'user',
      can_approve: role === 'owner' || role === 'ops_manager',
      can_manage_team: role === 'owner' || role === 'ops_manager',
      can_manage_ai_providers: role === 'owner',
    },
    workspace: {
      id: 'demo-workspace',
      name: 'UD Berkah Jaya Distribusi',
      business_type: 'Wholesale Distribution',
      currency_code: 'IDR',
      created_at: '2027-01-01T00:00:00.000Z',
      updated_at: '2027-01-01T00:00:00.000Z',
    },
    needs_workspace_setup: false,
    can_create_workspace: false,
    pending_invitations: [],
    created_at: '2027-01-01T00:00:00.000Z',
    updated_at: '2027-01-01T00:00:00.000Z',
  }
}

interface BackendEnvelope<T> {
  success: boolean
  data: T
  meta?: Record<string, unknown>
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const initialDemoProfile =
    isDemoMode && getStoredDemoRole()
      ? demoProfile(getStoredDemoRole() as UserRole)
      : null

  const [status, setStatus] = useState<AuthStatus>(
    initialDemoProfile
      ? 'authenticated'
      : isDemoMode
        ? 'unauthenticated'
        : isSupabaseConfigured
          ? 'loading'
          : 'unauthenticated',
  )
  const [session, setSession] = useState<Session | null>(null)
  const [profile, setProfile] = useState<AuthProfile | null>(initialDemoProfile)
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
      const envelope = response.data as BackendEnvelope<AuthProfile> | AuthProfile | null
      const loadedProfile =
        envelope && 'data' in envelope
          ? envelope.data
          : (envelope as AuthProfile | null)

      if (!loadedProfile) {
        setProfile(null)
        setErrorMessage('The server returned an empty user profile.')
        setStatus('error')
        return
      }

      setProfile(loadedProfile)
      if (loadedProfile.needs_workspace_setup) {
        setStatus('needs_setup')
      } else if (
        loadedProfile.roles.length === 0 ||
        loadedProfile.primary_role === 'user'
      ) {
        setStatus('pending_access')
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
    if (!supabase || isDemoMode) return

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

  const signInWithOAuth = useCallback(
    async (provider: OAuthProvider = 'google', nextPath?: string | null) => {
      setErrorMessage(null)

      if (!supabase || isDemoMode) {
        setErrorMessage(
          'OAuth sign-in requires VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, and VITE_DEMO_MODE=false.',
        )
        setStatus('error')
        return
      }

      setStatus('loading')
      const safeNext = sanitizeInternalRedirect(nextPath, '/overview')
      const callbackUrl = new URL('/auth/callback', window.location.origin)
      callbackUrl.searchParams.set('next', safeNext)

      const { error } = await supabase.auth.signInWithOAuth({
        provider,
        options: {
          redirectTo: callbackUrl.toString(),
        },
      })

      if (error) {
        setStatus('error')
        setErrorMessage(error.message)
      }
    },
    [],
  )

  const signInWithGoogle = useCallback(
    async (nextPath?: string | null) => signInWithOAuth('google', nextPath),
    [signInWithOAuth],
  )

  const signOut = useCallback(async () => {
    if (supabase && !isDemoMode) {
      await supabase.auth.signOut()
    }
    setSession(null)
    setProfile(null)
    window.localStorage.removeItem(DEMO_ROLE_STORAGE_KEY)
    setErrorMessage(null)
    setStatus('unauthenticated')
  }, [])

  const switchDemoRole = useCallback((role: UserRole) => {
    if (!isDemoMode) return
    window.localStorage.setItem(DEMO_ROLE_STORAGE_KEY, role)
    setErrorMessage(null)
    setSession(null)
    setProfile(demoProfile(role))
    setStatus('authenticated')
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

  const hasRole = useCallback(
    (roles: UserRole[]) => Boolean(profile?.roles.some((role) => roles.includes(role))),
    [profile],
  )

  const clearError = useCallback(() => setErrorMessage(null), [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user: profile,
      profile,
      isLoading: status === 'loading',
      status,
      session,
      errorMessage,
      isConfigured: isSupabaseConfigured,
      signInWithOAuth,
      signInWithGoogle,
      signOut,
      switchDemoRole,
      hasRole,
      refreshProfile,
      getAccessToken,
      clearError,
    }),
    [
      profile,
      status,
      session,
      errorMessage,
      signInWithOAuth,
      signInWithGoogle,
      signOut,
      switchDemoRole,
      hasRole,
      refreshProfile,
      getAccessToken,
      clearError,
    ],
  )

  return createElement(AuthContext.Provider, { value }, children)
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used inside an AuthProvider')
  }
  return context
}
