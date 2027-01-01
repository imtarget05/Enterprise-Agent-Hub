const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");

const workflowPath = path.join(
  __dirname,
  "..",
  "n8n",
  "clean-workflows",
  "enterprise_agent.json",
);
const workflow = JSON.parse(fs.readFileSync(workflowPath, "utf8"));
const parseSlackEvent = workflow.nodes.find(
  (node) => node.name === "Parse Slack Event",
).parameters.jsCode;
const sessionKeyExpression = workflow.nodes.find(
  (node) => node.name === "Shared Memory",
).parameters.sessionKey;

function parseEvent(body) {
  return new Function("$input", parseSlackEvent)({
    first: () => ({ json: { body } }),
  });
}

function sessionKey(event) {
  const expression = sessionKeyExpression.match(/^=\{\{([\s\S]*)\}\}$/)?.[1];
  assert.ok(expression, "n8n session key must be an expression");
  return new Function("$", `return ${expression}`)((nodeName) => ({
    item: { json: event },
  }));
}

test("Slack events without an origin scope are discarded", () => {
  const output = parseEvent({
    team_id: "T1",
    event: { text: "show reports", user: "U1", ts: "1.0" },
  });
  assert.deepEqual(output, []);
});

test("Slack events retain the origin identifiers used by scoped memory", () => {
  const [item] = parseEvent({
    team_id: "T1",
    event: {
      type: "message",
      text: "show reports",
      user: "U1",
      channel: "C1",
      ts: "100.1",
    },
  });
  assert.equal(item.json.message, "show reports");
  assert.equal(item.json.userId, "U1");
  assert.equal(item.json.channelId, "C1");
  assert.equal(item.json.threadTs, "100.1");
  assert.equal(item.json.teamId, "T1");
  assert.ok(item.json.timestamp);
});

test("Slack memory scope separates teams, channels, and threads", () => {
  const event = {
    teamId: "T1",
    channelId: "C1",
    threadTs: "100.1",
    userId: "U1",
  };
  const sameThread = sessionKey({ ...event });
  assert.equal(sessionKey({ ...event }), sameThread);
  assert.notEqual(sessionKey({ ...event, channelId: "C2" }), sameThread);
  assert.notEqual(sessionKey({ ...event, teamId: "T2" }), sameThread);
  assert.notEqual(sessionKey({ ...event, threadTs: "200.1" }), sameThread);
});
