'use client'

import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/mock-api'
import { RouteGuard } from '@/components/RouteGuard'
import { MessageSquare, ChevronLeft, ChevronRight } from 'lucide-react'
import clsx from 'clsx'

const channelLabels: Record<string, string> = {
  slack: 'Slack',
}

const channelColors: Record<string, string> = {
  slack: 'text-purple-400 bg-purple-500/10',
}

export default function LogsPage() {
  const [page, setPage] = useState(1)
  const [channel, setChannel] = useState('')
  const [agent, setAgent] = useState('')
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['conversations', { channel, agent, from: fromDate, to: toDate, page }],
    queryFn: () =>
      api.getConversations({
        channel: channel || undefined,
        agent: agent || undefined,
        from: fromDate || undefined,
        to: toDate || undefined,
        page,
        perPage: 10,
      }),
  })

  const allAgents = ['Email Agent', 'Calendar Agent', 'Contact Agent', 'Content Agent', 'Web/Research Agent', 'Data Agent']

  return (
    <RouteGuard>
      <div>
        <div className="mb-6">
          <h1 className="text-lg font-semibold text-white">Conversation Logs</h1>
          <p className="text-sm text-gray-500">{data ? `${data.total} conversations` : ''}</p>
        </div>

        {/* Filters */}
        <div className="card p-4 mb-4 flex flex-wrap gap-3 items-end">
          <div>
            <label className="block text-[11px] text-gray-500 mb-1">Channel</label>
            <select className="select text-xs py-1.5 min-w-[120px]" value={channel} onChange={e => { setChannel(e.target.value); setPage(1) }}>
              <option value="">All</option>
              <option value="slack">Slack</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-gray-500 mb-1">Agent</label>
            <select className="select text-xs py-1.5 min-w-[140px]" value={agent} onChange={e => { setAgent(e.target.value); setPage(1) }}>
              <option value="">All</option>
              {allAgents.map(a => <option key={a} value={a}>{a}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-gray-500 mb-1">From</label>
            <input type="date" className="input text-xs py-1.5" value={fromDate} onChange={e => { setFromDate(e.target.value); setPage(1) }} />
          </div>
          <div>
            <label className="block text-[11px] text-gray-500 mb-1">To</label>
            <input type="date" className="input text-xs py-1.5" value={toDate} onChange={e => { setToDate(e.target.value); setPage(1) }} />
          </div>
        </div>

        {/* Table */}
        {isLoading ? (
          <div className="flex items-center justify-center py-16">
            <div className="animate-spin w-5 h-5 border-2 border-accent border-t-transparent rounded-full" />
          </div>
        ) : data ? (
          <>
            <div className="card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr className="bg-surface-850">
                      <th className="table-header">User</th>
                      <th className="table-header">Channel</th>
                      <th className="table-header">Agent</th>
                      <th className="table-header">Question</th>
                      <th className="table-header">Answer</th>
                      <th className="table-header">Time</th>
                      <th className="table-header">Duration</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.data.map(conv => (
                      <tr key={conv.id} className="border-t border-surface-700 hover:bg-surface-700/30 transition-colors">
                        <td className="table-cell">
                          <div className="flex items-center gap-2">
                            <div className="w-6 h-6 rounded-full bg-surface-700 flex items-center justify-center text-[11px] text-gray-400 font-medium">
                              {conv.userName[0]}
                            </div>
                            <span className="text-white text-xs">{conv.userName}</span>
                          </div>
                        </td>
                        <td className="table-cell">
                          <span className={clsx('badge', channelColors[conv.channel])}>
                            {channelLabels[conv.channel]}
                          </span>
                        </td>
                        <td className="table-cell text-xs">{conv.agentName}</td>
                        <td className="table-cell text-xs max-w-[200px] truncate">{conv.question}</td>
                        <td className="table-cell text-xs max-w-[200px] truncate text-gray-500">{conv.answer}</td>
                        <td className="table-cell text-xs text-gray-500 whitespace-nowrap">
                          {new Date(conv.timestamp).toLocaleDateString()}
                          <br />
                          {new Date(conv.timestamp).toLocaleTimeString()}
                        </td>
                        <td className="table-cell text-xs text-gray-500">{conv.durationMs}ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Pagination */}
            <div className="flex items-center justify-between mt-4">
              <p className="text-xs text-gray-500">
                Page {data.page} of {data.totalPages} ({data.total} total)
              </p>
              <div className="flex gap-2">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage(p => p - 1)}
                  className="btn-ghost p-1.5"
                >
                  <ChevronLeft size={16} />
                </button>
                <button
                  disabled={page >= data.totalPages}
                  onClick={() => setPage(p => p + 1)}
                  className="btn-ghost p-1.5"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>
          </>
        ) : null}
      </div>
    </RouteGuard>
  )
}
