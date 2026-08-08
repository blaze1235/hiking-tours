import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { api, token } from './api'

interface AuthState {
  email: string | null
  ready: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [email, setEmail] = useState<string | null>(null)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    if (!token.get()) {
      setReady(true)
      return
    }
    api
      .get<{ email: string }>('/api/auth/me')
      .then((me) => setEmail(me.email))
      .catch(() => token.clear())
      .finally(() => setReady(true))
  }, [])

  const login = useCallback(async (address: string, password: string) => {
    const result = await api.post<{ access_token: string; email: string }>('/api/auth/login', {
      email: address,
      password,
    })
    token.set(result.access_token)
    setEmail(result.email)
  }, [])

  const logout = useCallback(() => {
    token.clear()
    setEmail(null)
  }, [])

  const value = useMemo(() => ({ email, ready, login, logout }), [email, ready, login, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
