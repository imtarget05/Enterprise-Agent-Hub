# Interview Notes — Enterprise-Agent-Hub

## Evidence-backed walkthrough

- **Entry point:** `n8n/clean-workflows/enterprise_agent.json`, node `Parse Slack Event`.
- **Scope:** the parser requires and carries `teamId`, `channelId`, `threadTs`, and `userId`.
- **Isolation:** node `Shared Memory` builds its session key from those four fields rather than `userId` alone.
- **Proof:** `tests/workflow_scope.test.js` runs the embedded parser and session-key expression with synthetic Slack event bodies; 3 tests pass under Node's built-in test runner.

## Questions to answer precisely

1. What context crossed scope in the original memory key?
2. Which identifiers are used to partition context, and how is continuity retained inside one thread?
3. Why does this not authenticate a Slack event? The workflow still lacks HMAC timestamp/signature verification.
4. Why does this not guarantee idempotent writes? No durable event-ID ledger is connected to the workflow.
5. What should precede a live integration? A verified webhook boundary, explicit department permission map, and persistent dedupe tests.

## Attribution boundary

The exported n8n workflow and its business-system adapters are existing project assets. This contribution is limited to origin-scoped memory and missing-origin rejection; no live provider call or business write was tested.
