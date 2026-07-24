export type AgentStatus = 'idle' | 'running' | 'error'

export interface Agent {
  id: string
  name: string
  description: string
  status: AgentStatus
  todayRequests: number
  avgDurationMs: number
  totalTokens: number
  estimatedCost: number
  lastRunAt: string | null
}

export interface AgentRun {
  id: string
  agentId: string
  input: string
  output: string
  status: AgentStatus
  durationMs: number
  tokens: number
  cost: number
  timestamp: string
}

export interface SheetRow {
  [key: string]: string | number
}

export interface Sheet {
  name: string
  rows: SheetRow[]
  columns: string[]
  total: number
  lastSyncedAt: string
}

export interface Conversation {
  id: string
  userId: string
  userName: string
  channel: 'slack'
  agentName: string
  question: string
  answer: string
  timestamp: string
  durationMs: number
}

export interface User {
  id: string
  email: string
  role: 'admin' | 'viewer'
  status: 'active' | 'inactive'
  createdAt: string
}

export interface AuthUser {
  id: string
  email: string
  role: 'admin' | 'viewer'
  name: string
}

export interface WebSocketEvent {
  type: 'agent:start' | 'agent:complete' | 'agent:error'
  agentId: string
  run?: AgentRun
  timestamp: string
}
