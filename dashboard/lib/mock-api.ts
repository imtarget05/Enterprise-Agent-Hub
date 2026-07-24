import { Agent, AgentRun, Sheet, Conversation, User, AuthUser } from './types'

let agentRuns: Record<string, AgentRun[]> = {}

function simulateNewRun(agentId: string, agents: Agent[]): AgentRun {
  const inputs: Record<string, string> = {
    'email': 'Send proposal to Sarah Johnson at sarah.j@example.com',
    'calendar': 'Book meeting room tomorrow 2pm for investor presentation',
    'contact': 'Find phone number for Michael Chen at GlobalTech',
    'content': 'Write a blog post about AI automation for small businesses',
    'web': 'Search latest research papers on multi-agent LLM systems',
    'data': 'Append Q2 revenue $2.3M to financial sheet',
  }
  const outputs: Record<string, string> = {
    'email': 'Email sent to sarah.j@example.com with proposal draft. Status: delivered.',
    'calendar': 'Meeting room A booked for tomorrow 14:00-16:00. Invite sent to 5 attendees.',
    'contact': 'Michael Chen | +1-555-0199 | m.chen@globaltech.com | VP Engineering',
    'content': 'Blog post generated (850 words). Title: "5 Ways AI Automation Transforms SMBs"',
    'web': 'Found 3 relevant papers: AgentBench, ToolLLM, and SWE-agent. Summaries attached.',
    'data': 'Row appended to FinancialSheet2026: Q2 | $2,300,000 | 520 deals | 98% target',
  }
  const statuses: Array<'idle' | 'running' | 'error'> = ['running', 'running', 'running', 'error', 'running', 'running']
  const status = statuses[Math.floor(Math.random() * statuses.length)]
  const durationMs = Math.floor(Math.random() * 3000) + 500
  const tokens = Math.floor(Math.random() * 800) + 200
  const cost = +(tokens * 0.000003).toFixed(6)

  const run: AgentRun = {
    id: `run-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    agentId,
    input: inputs[agentId] || `Process request for ${agentId}`,
    output: outputs[agentId] || `Handled by ${agentId} agent`,
    status: status === 'running' ? (Math.random() > 0.3 ? 'running' : 'error') : status,
    durationMs,
    tokens,
    cost,
    timestamp: new Date().toISOString(),
  }

  if (!agentRuns[agentId]) agentRuns[agentId] = []
  agentRuns[agentId].unshift(run)
  if (agentRuns[agentId].length > 50) agentRuns[agentId].pop()

  const agent = agents.find(a => a.id === agentId)
  if (agent) {
    agent.status = run.status === 'error' ? 'error' : 'running'
    agent.todayRequests++
    agent.avgDurationMs = Math.round(
      (agent.avgDurationMs * (agent.todayRequests - 1) + durationMs) / agent.todayRequests
    )
    agent.totalTokens += tokens
    agent.estimatedCost += cost
    agent.lastRunAt = run.timestamp
    setTimeout(() => {
      if (agent.status === 'running') agent.status = 'idle'
    }, 3000)
  }

  return run
}

const agentsData: Agent[] = [
  { id: 'email', name: 'Email Agent', description: 'Send, read, search emails via Gmail', status: 'idle', todayRequests: 47, avgDurationMs: 1200, totalTokens: 28400, estimatedCost: 0.0852, lastRunAt: '2026-07-23T09:15:00Z' },
  { id: 'calendar', name: 'Calendar Agent', description: 'Create, view, update, delete events', status: 'idle', todayRequests: 23, avgDurationMs: 980, totalTokens: 15600, estimatedCost: 0.0468, lastRunAt: '2026-07-23T08:45:00Z' },
  { id: 'contact', name: 'Contact Agent', description: 'CRM contact lookup and management', status: 'idle', todayRequests: 31, avgDurationMs: 650, totalTokens: 8900, estimatedCost: 0.0267, lastRunAt: '2026-07-23T09:00:00Z' },
  { id: 'content', name: 'Content Agent', description: 'Generate and rewrite content via LLM', status: 'idle', todayRequests: 18, avgDurationMs: 3400, totalTokens: 45200, estimatedCost: 0.1356, lastRunAt: '2026-07-23T07:30:00Z' },
  { id: 'web', name: 'Web/Research Agent', description: 'Web search, scrape, YouTube data', status: 'idle', todayRequests: 36, avgDurationMs: 2100, totalTokens: 32100, estimatedCost: 0.0963, lastRunAt: '2026-07-23T09:10:00Z' },
  { id: 'data', name: 'Data Agent', description: 'Google Sheets CRUD operations', status: 'idle', todayRequests: 52, avgDurationMs: 780, totalTokens: 12000, estimatedCost: 0.0360, lastRunAt: '2026-07-23T09:20:00Z' },
]

const sheetsData: Record<string, Sheet> = {
  'Sales2026': {
    name: 'Sales2026',
    columns: ['Quarter', 'Revenue', 'Deals Closed', 'Target %'],
    rows: [
      { 'Quarter': 'Q1', 'Revenue': '$1,200,000', 'Deals Closed': 340, 'Target %': 92 },
      { 'Quarter': 'Q2', 'Revenue': '$2,300,000', 'Deals Closed': 520, 'Target %': 98 },
      { 'Quarter': 'Q3', 'Revenue': '$1,800,000', 'Deals Closed': 410, 'Target %': 87 },
      { 'Quarter': 'Q4 (Projected)', 'Revenue': '$2,600,000', 'Deals Closed': 600, 'Target %': 105 },
    ],
    total: 4,
    lastSyncedAt: '2026-07-23T09:00:00Z',
  },
  'Customers': {
    name: 'Customers',
    columns: ['Name', 'Contact', 'Company', 'Status', 'Last Contact'],
    rows: [
      { 'Name': 'John Doe', 'Contact': 'john@acmecorp.com', 'Company': 'Acme Corp', 'Status': 'Active', 'Last Contact': '2026-07-20' },
      { 'Name': 'Alice Smith', 'Contact': 'alice@techstart.io', 'Company': 'TechStart Inc', 'Status': 'Active', 'Last Contact': '2026-07-19' },
      { 'Name': 'Michael Chen', 'Contact': 'm.chen@globaltech.com', 'Company': 'GlobalTech', 'Status': 'Inactive', 'Last Contact': '2026-06-15' },
      { 'Name': 'Sarah Johnson', 'Contact': 'sarah.j@example.com', 'Company': 'Example Corp', 'Status': 'Active', 'Last Contact': '2026-07-22' },
      { 'Name': 'Tom Williams', 'Contact': 'tom@researchlab.com', 'Company': 'Research Lab', 'Status': 'Active', 'Last Contact': '2026-07-18' },
    ],
    total: 5,
    lastSyncedAt: '2026-07-23T08:55:00Z',
  },
}

const conversationsData: Conversation[] = Array.from({ length: 45 }, (_, i) => {
  const channels: Array<'slack'> = ['slack']
  const agents = ['Email Agent', 'Calendar Agent', 'Contact Agent', 'Content Agent', 'Web/Research Agent', 'Data Agent']
  const questions = [
    'Can you send the proposal to Sarah?',
    'Book a meeting for tomorrow 2pm',
    'What is Michael Chen\'s phone number?',
    'Write a blog post about AI',
    'Search for the latest AI trends',
    'Add Q2 data to the sales sheet',
    'Send follow-up email to all customers',
    'Set up weekly sync every Monday',
    'Generate social media post',
    'Update customer database with new leads',
  ]
  const hours = 23 - Math.floor(i / 2)
  const mins = (i * 17) % 60
  return {
    id: `conv-${100 + i}`,
    userId: `user_${(i % 8) + 1}`,
    userName: ['John D.', 'Alice S.', 'Bob K.', 'Maria G.', 'Tom W.', 'Sara L.', 'David C.', 'Rachel A.'][i % 8],
    channel: channels[i % 3],
    agentName: agents[i % 6],
    question: questions[i % 10],
    answer: `Processed by ${agents[i % 6]}: request completed successfully.`,
    timestamp: `2026-07-2${Math.floor(i / 8) + 1}T${String(hours).padStart(2, '0')}:${String(mins).padStart(2, '0')}:00Z`,
    durationMs: Math.floor(Math.random() * 4000) + 300,
  }
})

const usersData: User[] = [
  { id: '1', email: 'admin@enterprisehub.com', role: 'admin', status: 'active', createdAt: '2026-01-15T00:00:00Z' },
  { id: '2', email: 'manager@enterprisehub.com', role: 'admin', status: 'active', createdAt: '2026-02-01T00:00:00Z' },
  { id: '3', email: 'viewer1@enterprisehub.com', role: 'viewer', status: 'active', createdAt: '2026-03-10T00:00:00Z' },
  { id: '4', email: 'viewer2@enterprisehub.com', role: 'viewer', status: 'inactive', createdAt: '2026-03-15T00:00:00Z' },
  { id: '5', email: 'ops@enterprisehub.com', role: 'viewer', status: 'active', createdAt: '2026-04-20T00:00:00Z' },
]

function delay(ms = 200) {
  return new Promise(r => setTimeout(r, Math.random() * ms + 50))
}

export const api = {
  // Agents
  async getAgents(): Promise<Agent[]> {
    await delay()
    return agentsData.map(a => ({ ...a }))
  },

  async getAgentRuns(agentId: string): Promise<AgentRun[]> {
    await delay()
    return (agentRuns[agentId] || []).slice(0, 20)
  },

  // Simulate running an agent (trigger via UI)
  async triggerAgent(agentId: string): Promise<AgentRun> {
    await delay(300)
    return simulateNewRun(agentId, agentsData)
  },

  // Sheets
  async getSheets(): Promise<string[]> {
    await delay()
    return Object.keys(sheetsData)
  },

  async getSheet(name: string): Promise<Sheet> {
    await delay()
    const sheet = sheetsData[name]
    if (!sheet) throw new Error('Sheet not found')
    return { ...sheet, rows: [...sheet.rows] }
  },

  async updateSheetRow(sheetName: string, rowIndex: number, data: Record<string, string | number>): Promise<void> {
    await delay()
    const sheet = sheetsData[sheetName]
    if (!sheet || !sheet.rows[rowIndex]) throw new Error('Row not found')
    Object.assign(sheet.rows[rowIndex], data)
  },

  async deleteSheetRow(sheetName: string, rowIndex: number): Promise<void> {
    await delay()
    const sheet = sheetsData[sheetName]
    if (!sheet) throw new Error('Sheet not found')
    sheet.rows.splice(rowIndex, 1)
    sheet.total = sheet.rows.length
  },

  // Conversations
  async getConversations(params?: {
    channel?: string
    agent?: string
    from?: string
    to?: string
    page?: number
    perPage?: number
  }): Promise<{ data: Conversation[]; total: number; page: number; totalPages: number }> {
    await delay()
    let filtered = [...conversationsData]
    if (params?.channel) filtered = filtered.filter(c => c.channel === params.channel)
    if (params?.agent) filtered = filtered.filter(c => c.agentName === params.agent)
    if (params?.from) filtered = filtered.filter(c => c.timestamp >= params.from!)
    if (params?.to) filtered = filtered.filter(c => c.timestamp <= params.to!)
    const page = params?.page || 1
    const perPage = params?.perPage || 10
    const total = filtered.length
    const totalPages = Math.ceil(total / perPage)
    const data = filtered.slice((page - 1) * perPage, page * perPage)
    return { data, total, page, totalPages }
  },

  // Users
  async getUsers(): Promise<User[]> {
    await delay()
    return [...usersData]
  },

  async createUser(user: Omit<User, 'id' | 'createdAt'>): Promise<User> {
    await delay()
    const newUser: User = { ...user, id: String(usersData.length + 1), createdAt: new Date().toISOString() }
    usersData.push(newUser)
    return newUser
  },

  async updateUser(id: string, data: Partial<User>): Promise<void> {
    await delay()
    const idx = usersData.findIndex(u => u.id === id)
    if (idx === -1) throw new Error('User not found')
    Object.assign(usersData[idx], data)
  },

  async deleteUser(id: string): Promise<void> {
    await delay()
    const idx = usersData.findIndex(u => u.id === id)
    if (idx === -1) throw new Error('User not found')
    usersData.splice(idx, 1)
  },

  // Auth (mock)
  async login(email: string, password: string): Promise<{ user: AuthUser; token: string }> {
    await delay(500)
    if (!email.includes('@')) throw new Error('Invalid credentials')
    const role = email.includes('admin') ? 'admin' : 'viewer'
    return {
      user: { id: '1', email, role, name: email.split('@')[0] },
      token: 'mock-jwt-token-' + Date.now(),
    }
  },
}
