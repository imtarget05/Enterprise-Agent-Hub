'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/mock-api'
import { RouteGuard } from '@/components/RouteGuard'
import { User, Shield, Plus, Trash2 } from 'lucide-react'
import clsx from 'clsx'

export default function UsersPage() {
  const queryClient = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [newEmail, setNewEmail] = useState('')
  const [newRole, setNewRole] = useState<'admin' | 'viewer'>('viewer')

  const { data: users = [], isLoading } = useQuery({
    queryKey: ['users'],
    queryFn: api.getUsers,
  })

  const createMutation = useMutation({
    mutationFn: () => api.createUser({ email: newEmail, role: newRole, status: 'active' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users'] })
      setShowForm(false); setNewEmail(''); setNewRole('viewer')
    },
  })

  const toggleStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: 'active' | 'inactive' }) =>
      api.updateUser(id, { status }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['users'] }),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.deleteUser(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['users'] }),
  })

  return (
    <RouteGuard requiredRole="admin">
      <div>
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-lg font-semibold text-white">User Management</h1>
            <p className="text-sm text-gray-500">{users.length} users</p>
          </div>
          <button onClick={() => setShowForm(true)} className="btn-primary flex items-center gap-1.5 text-xs">
            <Plus size={14} /> Add User
          </button>
        </div>

        {/* Add user form */}
        {showForm && (
          <div className="card p-4 mb-4 flex items-end gap-3">
            <div className="flex-1">
              <label className="block text-[11px] text-gray-500 mb-1">Email</label>
              <input className="input text-xs py-1.5" placeholder="user@enterprisehub.com" value={newEmail} onChange={e => setNewEmail(e.target.value)} />
            </div>
            <div>
              <label className="block text-[11px] text-gray-500 mb-1">Role</label>
              <select className="select text-xs py-1.5" value={newRole} onChange={e => setNewRole(e.target.value as 'admin' | 'viewer')}>
                <option value="viewer">Viewer</option>
                <option value="admin">Admin</option>
              </select>
            </div>
            <button
              onClick={() => createMutation.mutate()}
              disabled={!newEmail}
              className="btn-primary text-xs"
            >
              Create
            </button>
            <button onClick={() => setShowForm(false)} className="btn-ghost text-xs">Cancel</button>
          </div>
        )}

        {isLoading ? (
          <div className="flex items-center justify-center py-16">
            <div className="animate-spin w-5 h-5 border-2 border-accent border-t-transparent rounded-full" />
          </div>
        ) : (
          <div className="card overflow-hidden">
            <table className="w-full">
              <thead>
                <tr className="bg-surface-850">
                  <th className="table-header">User</th>
                  <th className="table-header">Role</th>
                  <th className="table-header">Status</th>
                  <th className="table-header">Created</th>
                  <th className="table-header w-24">Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map(u => (
                  <tr key={u.id} className="border-t border-surface-700 hover:bg-surface-700/30 transition-colors">
                    <td className="table-cell">
                      <div className="flex items-center gap-2">
                        <div className="w-7 h-7 rounded-full bg-surface-700 flex items-center justify-center">
                          <User size={14} className="text-gray-400" />
                        </div>
                        <span className="text-white text-xs">{u.email}</span>
                      </div>
                    </td>
                    <td className="table-cell">
                      <span className={clsx(
                        'badge',
                        u.role === 'admin' ? 'bg-purple-500/20 text-purple-400' : 'bg-blue-500/20 text-blue-400'
                      )}>
                        <Shield size={10} className="mr-1" />
                        {u.role}
                      </span>
                    </td>
                    <td className="table-cell">
                      <button
                        onClick={() => toggleStatus.mutate({ id: u.id, status: u.status === 'active' ? 'inactive' : 'active' })}
                        className={clsx(
                          'badge cursor-pointer',
                          u.status === 'active' ? 'badge-running' : 'bg-gray-500/20 text-gray-500'
                        )}
                      >
                        {u.status}
                      </button>
                    </td>
                    <td className="table-cell text-xs text-gray-500">
                      {new Date(u.createdAt).toLocaleDateString()}
                    </td>
                    <td className="table-cell">
                      <button
                        onClick={() => { if (confirm(`Delete ${u.email}?`)) deleteMutation.mutate(u.id) }}
                        className="btn-ghost p-1 text-red-400"
                      >
                        <Trash2 size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </RouteGuard>
  )
}
