# Handoff — Enterprise-Agent-Hub

- Feature branch: `s9/enterprise-channel-scope`
- Base commit: `80367359a05b10fdab12aee2d609c8d8bb4a7d4a` (`main` == `origin/main` at intake)
- Pre-closeout pushed tip: `d6cb5578c286f5d73ac1226a17a9b6b662a63e81`. This closeout adds only the reproducibility runbook and a manually dispatched mock-only CI gate; capture the final commit SHA from `git rev-parse HEAD`.
- PR: none; topic branch only; no merge or deployment performed.
- Change: reject Slack event payloads without origin scope; key memory by team/channel/thread/user.
- Follow-up change: require Slack HMAC/timestamp and reject repeated event IDs in workflow static state.
- Evidence command: `node --test tests/workflow_scope.test.js` — exit 0, 6 passed. `python3 -m json.tool n8n/clean-workflows/enterprise_agent.json` — exit 0.
- Test scope: synthetic event payloads, local HTTP HMAC/replay flow, restart persistence, and the exported Code-node JavaScript/session expression; no n8n service or external APIs.
- Raw smoke evidence was produced before this closeout and is retained in the session evidence directory; the smoke was not rerun. See [S9-RUNBOOK.md](S9-RUNBOOK.md) for clean-checkout commands and limitations.
- Remaining risks: static-state dedupe is not durable across restart/replicas, no authoritative department authorization, and no API outage/retry experiment. A forged event cannot pass HMAC with a valid secret, but live Slack signature transport remains unverified.
- Next: add a shared durable event-ID ledger before enabling department-specific business writes across replicas.
