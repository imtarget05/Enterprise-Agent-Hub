# Handoff — Enterprise-Agent-Hub

- Feature branch: `s9/enterprise-channel-scope`
- Base commit: `80367359a05b10fdab12aee2d609c8d8bb4a7d4a` (`main` == `origin/main` at intake)
- HEAD at validation: `4676631ae71c474c6dfbba2ffc899b1734b83f9b`; follow-up changes are committed and pushed.
- PR: none; no remote write, merge, or deployment performed.
- Change: reject Slack event payloads without origin scope; key memory by team/channel/thread/user.
- Follow-up change: require Slack HMAC/timestamp and reject repeated event IDs in workflow static state.
- Evidence command: `node --test tests/workflow_scope.test.js` — exit 0, 6 passed. `python3 -m json.tool n8n/clean-workflows/enterprise_agent.json` — exit 0.
- Test scope: synthetic event payloads, local HTTP HMAC/replay flow, restart persistence, and the exported Code-node JavaScript/session expression; no n8n service or external APIs.
- Remaining risks: static-state dedupe is not durable across restart/replicas, no authoritative department authorization, and no API outage/retry experiment. A forged event cannot pass HMAC with a valid secret, but live Slack signature transport remains unverified.
- Next: add a shared durable event-ID ledger before enabling department-specific business writes across replicas.
