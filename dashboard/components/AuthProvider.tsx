'use client'

import { createContext, useContext, useState, useEffect, ReactNode, useCallback } from 'react'
import { AuthUser } from '@/lib/types'
import { api } from '@/lib/mock-api'

interface AuthContextType {
  user: AuthUser | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  loading: true,
  login: async () => {},
  logout: () => {},
})

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const stored = localStorage.getItem('agent_hub_user')
    if (stored) {
      try { setUser(JSON.parse(stored)) } catch { localStorage.removeItem('agent_hub_user') }
    }
    setLoading(false)
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const result = await api.login(email, password)
    localStorage.setItem('agent_hub_user', JSON.stringify(result.user))
    localStorage.setItem('agent_hub_token', result.token)
    setUser(result.user)
  }, [])

  const logout = useCallback(() => {
    localStorage.removeItem('agent_hub_user')
    localStorage.removeItem('agent_hub_token')
    setUser(null)
  }, [])

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
