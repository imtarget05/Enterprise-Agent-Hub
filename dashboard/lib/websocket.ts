import { WebSocketEvent, Agent, AgentRun } from './types'
import { api } from './mock-api'

type EventHandler = (event: WebSocketEvent) => void

class MockWebSocket {
  private handlers: Set<EventHandler> = new Set()
  private interval: ReturnType<typeof setInterval> | null = null
  private agents: Agent[] = []

  connect() {
    api.getAgents().then(agents => {
      this.agents = agents
    })

    // Simulate random agent activity every 2-5 seconds
    this.interval = setInterval(() => {
      const agentId = ['email', 'calendar', 'contact', 'content', 'web', 'data'][
        Math.floor(Math.random() * 6)
      ]
      api.triggerAgent(agentId).then(run => {
        const event: WebSocketEvent = {
          type: run.status === 'error' ? 'agent:error' : 'agent:complete',
          agentId,
          run,
          timestamp: new Date().toISOString(),
        }
        this.handlers.forEach(h => h(event))
      })
    }, 3000 + Math.random() * 4000)
  }

  disconnect() {
    if (this.interval) clearInterval(this.interval)
    this.handlers.clear()
  }

  onEvent(handler: EventHandler) {
    this.handlers.add(handler)
    return () => this.handlers.delete(handler)
  }
}

export const ws = new MockWebSocket()
