import type { Metadata } from 'next'
import './globals.css'
import { LayoutClient } from './layout-client'

export const metadata: Metadata = {
  title: 'Enterprise Agent Hub',
  description: 'Admin dashboard for multi-agent business automation platform',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <LayoutClient>{children}</LayoutClient>
}
