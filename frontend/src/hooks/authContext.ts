import { createContext, useContext } from 'react'
import type { Session } from '@supabase/supabase-js'
import type { AuthProfile } from '../types/contracts'

export type AuthStatus =
  | 'loading'
  | 'unauthenticated'
  | 'authenticated'
  | 'no_role'
  | 'error'

export interface AuthContextValue {
  status: AuthStatus
  session: Session | null
  profile: AuthProfile | null
  errorMessage: string | null
  isConfigured: boolean
  signInWithGoogle: (nextPath?: string | null) => Promise<void>
  signOut: () => Promise<void>
  refreshProfile: () => Promise<void>
  getAccessToken: () => Promise<string | null>
  clearError: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider')
  }
  return ctx
}
