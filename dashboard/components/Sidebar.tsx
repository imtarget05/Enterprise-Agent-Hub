'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import {
  LayoutDashboard, Database, MessageSquare, Users, Cpu,
} from 'lucide-react'
import clsx from 'clsx'
import { useAuth } from './AuthProvider'

const adminLinks = [
  { href: '/agents', label: 'Agents', icon: Cpu },
  { href: '/users', label: 'Users', icon: Users },
]

const viewerLinks = [
  { href: '/sheets', label: 'Sheets', icon: Database },
  { href: '/logs', label: 'Logs', icon: MessageSquare },
  { href: '/mlops', label: 'MLOps', icon: LayoutDashboard },
]

export default function Sidebar() {
  const pathname = usePathname()
  const { user } = useAuth()
  const role = user?.role || 'viewer'
  const links = role === 'admin' ? [...adminLinks, ...viewerLinks] : viewerLinks

  return (
    <aside className="fixed left-0 top-0 bottom-0 w-56 bg-surface-850 border-r border-surface-700 flex flex-col z-40">
      <div className="p-4 border-b border-surface-700">
        <Link href="/agents" className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-accent flex items-center justify-center">
            <Cpu size={16} className="text-black" />
          </div>
          <span className="font-semibold text-sm text-white">Agent Hub</span>
        </Link>
      </div>

      <nav className="flex-1 p-2 space-y-0.5 overflow-y-auto">
        {links.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || (href !== '/agents' && pathname.startsWith(href))
          return (
            <Link
              key={href}
              href={href}
              className={clsx(
                'flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors',
                active
                  ? 'bg-accent/10 text-accent font-medium'
                  : 'text-gray-400 hover:text-white hover:bg-surface-700'
              )}
            >
              <Icon size={16} />
              {label}
            </Link>
          )
        })}
      </nav>

      <div className="p-3 border-t border-surface-700 text-[11px] text-gray-600 text-center">
        v0.4.0
      </div>
    </aside>
  )
}
