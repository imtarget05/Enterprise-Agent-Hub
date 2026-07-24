'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/mock-api'
import { RouteGuard } from '@/components/RouteGuard'
import { Search, RefreshCw, Trash2, Save, X } from 'lucide-react'

function EditableCell({
  value,
  editing,
  onChange,
}: {
  value: string | number
  editing: boolean
  onChange: (v: string | number) => void
}) {
  if (!editing) return <span>{value}</span>
  return (
    <input
      className="input text-xs py-1 px-2 w-full"
      value={value}
      onChange={e => onChange(e.target.value)}
      autoFocus
    />
  )
}

export default function SheetsPage() {
  const queryClient = useQueryClient()
  const [selectedSheet, setSelectedSheet] = useState<string>('Sales2026')
  const [searchQuery, setSearchQuery] = useState('')
  const [editingRow, setEditingRow] = useState<number | null>(null)
  const [editData, setEditData] = useState<Record<string, string | number> | null>(null)

  const { data: sheetsList = [] } = useQuery({
    queryKey: ['sheets-list'],
    queryFn: api.getSheets,
  })

  const { data: sheet, isLoading } = useQuery({
    queryKey: ['sheet', selectedSheet],
    queryFn: () => api.getSheet(selectedSheet),
  })

  const updateMutation = useMutation({
    mutationFn: ({ rowIndex, data }: { rowIndex: number; data: Record<string, string | number> }) =>
      api.updateSheetRow(selectedSheet, rowIndex, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sheet', selectedSheet] })
      setEditingRow(null)
      setEditData(null)
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (rowIndex: number) => api.deleteSheetRow(selectedSheet, rowIndex),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['sheet', selectedSheet] }),
  })

  const filteredRows = sheet?.rows.filter(row =>
    Object.values(row).some(v =>
      String(v).toLowerCase().includes(searchQuery.toLowerCase())
    )
  ) || []

  const startEdit = (idx: number) => {
    const row = sheet?.rows[idx]
    if (row) { setEditingRow(idx); setEditData({ ...row }) }
  }

  const cancelEdit = () => { setEditingRow(null); setEditData(null) }

  const saveEdit = () => {
    if (editingRow !== null && editData) {
      updateMutation.mutate({ rowIndex: editingRow, data: editData })
    }
  }

  return (
    <RouteGuard>
      <div>
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-lg font-semibold text-white">Business Data</h1>
            <p className="text-sm text-gray-500">
              {sheet ? `Last synced ${new Date(sheet.lastSyncedAt).toLocaleString()}` : ''}
            </p>
          </div>
          <button className="btn-ghost flex items-center gap-1.5 text-xs">
            <RefreshCw size={14} /> Sync
          </button>
        </div>

        <div className="flex gap-4 mb-4">
          {sheetsList.map(name => (
            <button
              key={name}
              onClick={() => { setSelectedSheet(name); setSearchQuery('') }}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                selectedSheet === name
                  ? 'bg-accent/10 text-accent border border-accent/30'
                  : 'text-gray-400 border border-surface-700 hover:text-white'
              }`}
            >
              {name}
            </button>
          ))}
        </div>

        <div className="relative mb-4">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
          <input
            className="input pl-9 max-w-xs"
            placeholder="Search..."
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
          />
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center py-16">
            <div className="animate-spin w-5 h-5 border-2 border-accent border-t-transparent rounded-full" />
          </div>
        ) : sheet ? (
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="bg-surface-850">
                    {sheet.columns.map(col => (
                      <th key={col} className="table-header">{col}</th>
                    ))}
                    <th className="table-header w-24">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredRows.map((row, idx) => {
                    const actualIdx = sheet.rows.indexOf(row)
                    const editing = editingRow === actualIdx
                    return (
                      <tr key={actualIdx} className="border-t border-surface-700 hover:bg-surface-700/30 transition-colors">
                        {sheet.columns.map(col => (
                          <td key={col} className="table-cell">
                            <EditableCell
                              value={editData && editing ? (editData[col] ?? row[col]) : row[col]}
                              editing={editing}
                              onChange={v => editData && setEditData({ ...editData, [col]: v })}
                            />
                          </td>
                        ))}
                        <td className="table-cell">
                          {editing ? (
                            <div className="flex gap-1">
                              <button onClick={saveEdit} className="btn-ghost p-1 text-green-400"><Save size={14} /></button>
                              <button onClick={cancelEdit} className="btn-ghost p-1"><X size={14} /></button>
                            </div>
                          ) : (
                            <div className="flex gap-1">
                              <button onClick={() => startEdit(actualIdx)} className="btn-ghost p-1 text-xs">Edit</button>
                              <button
                                onClick={() => { if (confirm('Delete this row?')) deleteMutation.mutate(actualIdx) }}
                                className="btn-ghost p-1 text-red-400"
                              >
                                <Trash2 size={14} />
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            {filteredRows.length === 0 && (
              <p className="text-center text-gray-600 py-8 text-sm">No matching rows</p>
            )}
          </div>
        ) : null}
      </div>
    </RouteGuard>
  )
}
