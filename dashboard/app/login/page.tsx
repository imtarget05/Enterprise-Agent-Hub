'use client'

import { useState } from 'react'
import { useAuth } from '@/components/AuthProvider'
import { Cpu } from 'lucide-react'

export default function LoginPage() {
  const { login } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(email, password)
    } catch {
      setError('Invalid credentials. Try admin@enterprisehub.com')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen bg-surface-900 flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="flex justify-center mb-8">
          <div className="w-12 h-12 rounded-xl bg-accent flex items-center justify-center">
            <Cpu size={24} className="text-black" />
          </div>
        </div>
        <h1 className="text-xl font-semibold text-white text-center mb-1">Enterprise Agent Hub</h1>
        <p className="text-sm text-gray-500 text-center mb-8">Sign in to your account</p>

        <form onSubmit={handleSubmit} className="card p-6 space-y-4">
          <div>
            <label className="block text-xs font-medium text-gray-400 mb-1.5">Email</label>
            <input
              className="input"
              type="email"
              placeholder="admin@enterprisehub.com"
              value={email}
              onChange={e => setEmail(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-400 mb-1.5">Password</label>
            <input
              className="input"
              type="password"
              placeholder="any password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              required
            />
          </div>
          {error && <p className="text-xs text-red-400">{error}</p>}
          <button type="submit" disabled={busy} className="btn-primary w-full">
            {busy ? 'Signing in...' : 'Sign in'}
          </button>
          <p className="text-[11px] text-gray-600 text-center">
            Demo: any email with 'admin' gets admin role
          </p>
        </form>
      </div>
    </div>
  )
}
