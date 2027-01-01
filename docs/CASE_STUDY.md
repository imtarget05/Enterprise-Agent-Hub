# Isolating Department Workflow Context by Slack Origin

## Problem

The imported Slack workflow used only `userId` as the LangChain memory key. A user's conversation context could therefore be reused across teams, channels, and threads, confusing which department or conversation authorized a request.

## Design and implementation

```text
Slack event → require team + channel + thread + user → orchestrator
                                             └─ memory key: team/channel/thread/user
```

The event parser now rejects empty messages or missing origin identifiers. It preserves the team, channel, thread, and user in its output. Shared memory uses all four identifiers as its session key, keeping context inside that origin scope while preserving continuity within one thread.

This is a narrow workflow configuration change, not a new department authorization system. The workflow still relies on model instructions for ambiguity handling; it does not enforce a calibrated confidence threshold or a server-side department permission map.

## Evidence

Baseline commit: `80367359a05b10fdab12aee2d609c8d8bb4a7d4a`.

Before editing, the workflow JSON parsed successfully with `python3 -m json.tool`. There was no existing automated test suite for the exported workflow.

The new tests execute the actual embedded Code-node JavaScript and evaluate the actual n8n session-key expression:

```text
$ node --test tests/workflow_scope.test.js
✔ Slack events without an origin scope are discarded
✔ Slack events retain the origin identifiers used by scoped memory
✔ Slack memory scope separates teams, channels, and threads
ℹ tests 3
ℹ pass 3
ℹ fail 0
```

The workflow JSON also passed `python3 -m json.tool n8n/clean-workflows/enterprise_agent.json`.

## Limits

No n8n instance, Slack API, or business-system credentials were used. The generic webhook workflow does not verify Slack's HMAC signature or persistently deduplicate event IDs, so a forged but well-shaped payload and duplicate side effects are not prevented by this change. Configure a verified signature-validation boundary and durable event idempotency before accepting untrusted webhook traffic or enabling writes.
