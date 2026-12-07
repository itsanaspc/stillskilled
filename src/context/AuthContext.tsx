import { createContext, useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { authApi, isSignedOut, type AccountProfile, type ProfileUpdate, type Registration } from '../services/authApi'

type AuthState =
  | { status: 'loading' | 'anonymous' }
  | { status: 'authenticated'; user: AccountProfile }
  | { status: 'unavailable'; message: string }

interface AuthContextValue {
  state: AuthState
  restore(): Promise<void>
  login(email: string, password: string): Promise<void>
  register(registration: Registration): Promise<void>
  logout(): Promise<void>
  updateProfile(profile: ProfileUpdate): Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading' })
  const version = useRef(0)
  const sessions = useRef<BroadcastChannel | null>(null)

  const restore = useCallback(() => {
    const requestVersion = ++version.current
    return authApi.me().then(
      (user) => {
        if (version.current === requestVersion) setState({ status: 'authenticated', user })
      },
      (error: unknown) => {
        if (version.current !== requestVersion) return
        setState(isSignedOut(error) ? { status: 'anonymous' } : {
          status: 'unavailable',
          message: error instanceof Error ? error.message : 'The account service could not be reached.',
        })
      },
    )
  }, [])

  useEffect(() => {
    if (typeof BroadcastChannel !== 'undefined') {
      const channel = new BroadcastChannel('skillexpiry-session')
      sessions.current = channel
      channel.onmessage = () => {
        setState({ status: 'loading' })
        void restore()
      }
    }
    void restore()
    return () => {
      version.current += 1
      sessions.current?.close()
      sessions.current = null
    }
  }, [restore])

  async function establish(request: Promise<AccountProfile>) {
    const user = await request
    version.current += 1
    setState({ status: 'authenticated', user })
    sessions.current?.postMessage('session-changed')
  }

  async function logout() {
    try {
      await authApi.logout()
    } catch (error) {
      if (!isSignedOut(error)) throw error
    }
    version.current += 1
    setState({ status: 'anonymous' })
    sessions.current?.postMessage('session-changed')
  }

  async function updateProfile(profile: ProfileUpdate) {
    try {
      const user = await authApi.updateProfile(profile)
      setState((current) => current.status === 'authenticated' && current.user.id === user.id ? { status: 'authenticated', user } : current)
    } catch (error) {
      if (isSignedOut(error)) { version.current += 1; setState({ status: 'anonymous' }) }
      throw error
    }
  }

  return <AuthContext.Provider value={{
    state, restore: () => { setState({ status: 'loading' }); return restore() },
    login: (email, password) => establish(authApi.login({ email, password })),
    register: (registration) => establish(authApi.register(registration)),
    logout, updateProfile,
  }}>{children}</AuthContext.Provider>
}
