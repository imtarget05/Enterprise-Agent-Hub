'use client'

import { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider, useAuth } from '@/components/AuthProvider'
import Sidebar from '@/components/Sidebar'
import { LogOut, User } from 'lucide-react'
import { usePathname } from 'next/navigation'

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, retry: 1 } },
})

function Header() {
  const { user, logout } = useAuth()
  if (!user) return null
  return (
    <header className="h-14 border-b border-surface-700 flex items-center justify-end px-6 gap-4 bg-surface-850">
      <div className="flex items-center gap-2 text-sm text-gray-400">
        <User size={14} />
        <span>{user.name}</span>
        <span className="text-[11px] uppercase text-gray-600 bg-surface-700 px-1.5 py-0.5 rounded">
          {user.role}
        </span>
      </div>
      <button onClick={logout} className="btn-ghost p-1.5" title="Logout">
        <LogOut size={16} />
      </button>
    </header>
  )
}

function AppShell({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  const pathname = usePathname()
  if (!user || pathname === '/login') return <>{children}</>
  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <div className="flex-1 ml-56">
        <Header />
        <main className="p-6">{children}</main>
      </div>
    </div>
  )
}

export function LayoutClient({ children }: { children: ReactNode }) {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <AppShell>{children}</AppShell>
      </AuthProvider>
    </QueryClientProvider>
  )
}
