'use client'

import { useState, useEffect, useCallback } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/mock-api'
import { ws } from '@/lib/websocket'
import { Agent, AgentRun } from '@/lib/types'
import { RouteGuard } from '@/components/RouteGuard'
import { Play, Clock, DollarSign, Activity, X, ChevronRight } from 'lucide-react'
import clsx from 'clsx'

const statusConfig = {
  idle: { label: 'Idle', className: 'badge-idle' },
  running: { label: 'Running', className: 'badge-running' },
  error: { label: 'Error', className: 'badge-error' },
}

function AgentCard({
  agent,
  selected,
  onClick,
  onRun,
}: {
  agent: Agent
  selected: boolean
  onClick: () => void
  onRun: () => void
}) {
  const sc = statusConfig[agent.status]
  return (
    <button
      onClick={onClick}
      className={clsx(
        'card p-4 text-left w-full transition-all duration-200 hover:border-accent/50',
        selected && 'ring-2 ring-accent border-accent'
      )}
    >
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <div className={clsx('w-2 h-2 rounded-full', {
            'bg-agent-idle': agent.status === 'idle',
            'bg-agent-running animate-pulse': agent.status === 'running',
            'bg-agent-error': agent.status === 'error',
          })} />
          <span className="font-medium text-sm text-white">{agent.name}</span>
        </div>
        <span className={clsx('badge', sc.className)}>{sc.label}</span>
      </div>
      <p className="text-xs text-gray-500 mb-3 line-clamp-1">{agent.description}</p>
      <div className="grid grid-cols-2 gap-2 text-xs">
        <div className="flex items-center gap-1.5 text-gray-400">
          <Activity size={12} />
          <span>{agent.todayRequests} today</span>
        </div>
        <div className="flex items-center gap-1.5 text-gray-400">
          <Clock size={12} />
          <span>{agent.avgDurationMs}ms</span>
        </div>
        <div className="flex items-center gap-1.5 text-gray-400">
          <DollarSign size={12} />
          <span>${agent.estimatedCost.toFixed(4)}</span>
        </div>
        <div className="flex items-center gap-1.5 text-gray-400">
          <span className="text-[10px]">🪙</span>
          <span>{agent.totalTokens}</span>
        </div>
      </div>
      <div className="mt-3 pt-3 border-t border-surface-700 flex justify-between items-center">
        <button
          onClick={e => { e.stopPropagation(); onRun() }}
          className="btn-ghost p-1 text-xs flex items-center gap-1"
        >
          <Play size={12} /> Run
        </button>
        <ChevronRight size={14} className="text-gray-600" />
      </div>
    </button>
  )
}

function AgentDetailPanel({ agent, onClose }: { agent: Agent; onClose: () => void }) {
  const { data: runs = [], refetch } = useQuery({
    queryKey: ['agent-runs', agent.id],
    queryFn: () => api.getAgentRuns(agent.id),
    refetchInterval: 3000,
  })

  return (
    <div className="w-96 border-l border-surface-700 bg-surface-850 flex flex-col h-full">
      <div className="flex items-center justify-between p-4 border-b border-surface-700">
        <div>
          <h3 className="text-sm font-medium text-white">{agent.name}</h3>
          <p className="text-xs text-gray-500">{agent.description}</p>
        </div>
        <button onClick={onClose} className="btn-ghost p-1">
          <X size={16} />
        </button>
      </div>

      <div className="p-4 border-b border-surface-700 grid grid-cols-2 gap-3 text-xs">
        <div><span className="text-gray-500">Requests today</span><p className="text-white font-medium">{agent.todayRequests}</p></div>
        <div><span className="text-gray-500">Avg duration</span><p className="text-white font-medium">{agent.avgDurationMs}ms</p></div>
        <div><span className="text-gray-500">Tokens used</span><p className="text-white font-medium">{agent.totalTokens.toLocaleString()}</p></div>
        <div><span className="text-gray-500">Est. cost</span><p className="text-white font-medium">${agent.estimatedCost.toFixed(4)}</p></div>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-2">
        <h4 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Recent Runs</h4>
        {runs.length === 0 && (
          <p className="text-xs text-gray-600 text-center py-8">No runs yet. Click "Run" to trigger one.</p>
        )}
        {runs.map(run => (
          <div key={run.id} className="card p-3 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className={clsx('badge', statusConfig[run.status === 'running' && Math.random() > 0.3 ? 'running' : run.status]?.className)}>
                {run.status}
              </span>
              <span className="text-[11px] text-gray-500">{run.durationMs}ms</span>
            </div>
            <p className="text-xs text-gray-300 line-clamp-2">{run.input}</p>
            <p className="text-xs text-gray-500 line-clamp-2">{run.output}</p>
            <p className="text-[11px] text-gray-600">
              {new Date(run.timestamp).toLocaleTimeString()} · {run.tokens} tok
            </p>
          </div>
        ))}
      </div>
    </div>
  )
}

export default function AgentsPage() {
  const [selectedAgent, setSelectedAgent] = useState<Agent | null>(null)
  const [events, setEvents] = useState<number>(0)

  const { data: agents = [], refetch } = useQuery({
    queryKey: ['agents'],
    queryFn: api.getAgents,
    refetchInterval: 2000,
  })

  useEffect(() => {
    const unsub = ws.onEvent(event => {
      setEvents(e => e + 1)
      refetch()
    })
    ws.connect()
    return () => { ws.disconnect(); unsub() }
  }, [refetch])

  const handleRun = useCallback(async (agentId: string) => {
    await api.triggerAgent(agentId)
    refetch()
  }, [refetch])

  return (
    <RouteGuard requiredRole="admin">
      <div className="flex h-[calc(100vh-3.5rem-3rem)]">
        <div className="flex-1 overflow-y-auto pr-4">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h1 className="text-lg font-semibold text-white">Agent Monitor</h1>
              <p className="text-sm text-gray-500">{agents.length} agents · {events} live events</p>
            </div>
            <div className="flex items-center gap-2 text-xs text-gray-500">
              <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
              Live
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {agents.map(agent => (
              <AgentCard
                key={agent.id}
                agent={agent}
                selected={selectedAgent?.id === agent.id}
                onClick={() => setSelectedAgent(agent)}
                onRun={() => handleRun(agent.id)}
              />
            ))}
          </div>
        </div>

        {selectedAgent && (
          <AgentDetailPanel agent={selectedAgent} onClose={() => setSelectedAgent(null)} />
        )}
      </div>
    </RouteGuard>
  )
}
