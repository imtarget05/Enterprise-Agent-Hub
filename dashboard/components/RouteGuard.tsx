'use client'

import { ReactNode } from 'react'
import { useAuth } from './AuthProvider'
import LoginPage from '@/app/login/page'

export function RouteGuard({ children, requiredRole }: { children: ReactNode; requiredRole?: 'admin' | 'viewer' }) {
  const { user, loading } = useAuth()

  if (loading) {
    return (
      <div className="flex items-center justify-center h-screen bg-surface-900">
        <div className="animate-spin w-6 h-6 border-2 border-accent border-t-transparent rounded-full" />
      </div>
    )
  }

  if (!user) return <LoginPage />

  if (requiredRole === 'admin' && user.role !== 'admin') {
    return (
      <div className="flex items-center justify-center h-screen bg-surface-900">
        <div className="text-center">
          <p className="text-red-400 text-lg font-medium">Access Denied</p>
          <p className="text-gray-500 text-sm mt-1">Admin privileges required for this page.</p>
        </div>
      </div>
    )
  }

  return <>{children}</>
}
