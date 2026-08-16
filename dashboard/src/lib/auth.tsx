import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, login as apiLogin, tokenStore } from './api'
import type { User } from './types'

interface AuthContextValue {
  user: User | null
  loading: boolean
  login: (phone: string, password: string, sharedDevice?: boolean) => Promise<void>
  logout: () => void
  /** Re-read the profile, so a name changed in Account updates everywhere. */
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!tokenStore.access) {
      setLoading(false)
      return
    }
    api<User>('/api/auth/me/')
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false))
  }, [])

  async function login(
    phone: string,
    password: string,
    sharedDevice = false,
  ): Promise<void> {
    await apiLogin(phone, password, sharedDevice)
    const me = await api<User>('/api/auth/me/')
    setUser(me)
  }

  function logout(): void {
    tokenStore.clear()
    setUser(null)
  }

  async function refreshUser(): Promise<void> {
    setUser(await api<User>('/api/auth/me/'))
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
