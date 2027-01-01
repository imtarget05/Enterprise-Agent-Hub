# S9 local verification runbook

## Clean checkout

```sh
git clone --branch s9/enterprise-channel-scope https://github.com/imtarget05/Enterprise-Agent-Hub.git
cd Enterprise-Agent-Hub
git status --short --branch
git rev-parse HEAD
```

Record the printed commit SHA with the test output. No n8n instance, Slack API,
or business-system credential is used.

## Exported workflow and local HTTP smoke

```sh
node --test tests/workflow_scope.test.js
python3 -m json.tool n8n/clean-workflows/enterprise_agent.json
```

`tests/workflow_scope.test.js` runs the embedded n8n code with deterministic
inputs and starts a loopback-only HTTP harness to test bad HMAC, valid event,
replay, and file-backed dedupe after restart. The restart result applies to the
test harness, not to n8n workflow static data.

## CI gate

The manually dispatched `.github/workflows/s9-local-gate.yml` runs only these
mocked checks; it does not invoke training, Slack, n8n, or external business
actions.

## Product boundary

Live Slack signature transport, n8n deployment behavior, shared durable
dedupe across workers, and department authorization remain unverified. The
workflow static-data replay ledger is not a production durability guarantee.
