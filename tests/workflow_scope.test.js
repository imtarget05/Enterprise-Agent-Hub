const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawn } = require("node:child_process");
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
const verifySlackRequest = workflow.nodes.find(
  (node) => node.name === "Verify Slack Request",
).parameters.jsCode;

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

function signedSlackInput({ rawBody, timestamp, eventId = "Ev1", secret = "signing-secret" }) {
  const signature =
    "v0=" +
    crypto
      .createHmac("sha256", secret)
      .update(`v0:${timestamp}:${rawBody}`)
      .digest("hex");
  return {
    headers: {
      "x-slack-request-timestamp": String(timestamp),
      "x-slack-signature": signature,
    },
    rawBody,
    body: { type: "event_callback", event_id: eventId },
  };
}

function verifyRequest(input, staticData, nowSeconds = 1_700_000_000) {
  const FakeDate = class extends Date {
    static now() {
      return nowSeconds * 1000;
    }
  };
  return new Function(
    "require",
    "$input",
    "$getWorkflowStaticData",
    "$env",
    "Date",
    verifySlackRequest,
  )(
    require,
    { first: () => ({ json: input }) },
    () => staticData,
    { SLACK_SIGNING_SECRET: "signing-secret" },
    FakeDate,
  );
}

test("Slack webhook rejects invalid HMAC and stale timestamp", () => {
  const rawBody = '{"type":"event_callback","event_id":"Ev1"}';
  const valid = signedSlackInput({ rawBody, timestamp: 1_700_000_000 });
  const badSignature = {
    ...valid,
    headers: { ...valid.headers, "x-slack-signature": "v0=bad" },
  };
  assert.deepEqual(verifyRequest(badSignature, {}), []);
  assert.deepEqual(
    verifyRequest(
      signedSlackInput({ rawBody, timestamp: 1_700_000_000 - 301 }),
      {},
    ),
    [],
  );
});

test("Slack webhook accepts signed event once and rejects deterministic replay", () => {
  const rawBody = '{"type":"event_callback","event_id":"Ev1"}';
  const input = signedSlackInput({ rawBody, timestamp: 1_700_000_000 });
  const staticData = {};
  assert.equal(verifyRequest(input, staticData).length, 1);
  assert.deepEqual(verifyRequest(input, staticData), []);
});

test("local HTTP smoke verifies invalid, valid, replay, and restart persistence", async (context) => {
  const tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "enterprise-agent-hub-"));
  const statePath = path.join(tempDir, "state.json");
  const readyPath = path.join(tempDir, "ready.json");
  const scriptPath = path.join(__dirname, "..", "scripts", "slack_webhook_smoke.js");
  const timestamp = Math.floor(Date.now() / 1000);

  async function startServer() {
    if (fs.existsSync(readyPath)) fs.unlinkSync(readyPath);
    const child = spawn(process.execPath, [
      scriptPath,
      "--port=0",
      `--state=${statePath}`,
      `--ready=${readyPath}`,
    ], {
      env: { ...process.env, SLACK_SIGNING_SECRET: "smoke-secret" },
      stdio: ["ignore", "ignore", "inherit"],
    });
    for (let attempt = 0; attempt < 50; attempt += 1) {
      if (fs.existsSync(readyPath)) break;
      await new Promise((resolve) => setTimeout(resolve, 20));
    }
    assert.ok(fs.existsSync(readyPath), "smoke server did not become ready");
    const port = JSON.parse(fs.readFileSync(readyPath, "utf8")).port;
    return { child, port };
  }

  async function stopServer(child) {
    if (child.exitCode !== null) return;
    child.kill("SIGTERM");
    await new Promise((resolve) => child.once("exit", resolve));
  }

  async function post(port, rawBody, signature, requestTimestamp = timestamp) {
    return fetch(`http://127.0.0.1:${port}/slack-events`, {
      method: "POST",
      headers: {
        "content-type": "application/json",
        "x-slack-request-timestamp": String(requestTimestamp),
        "x-slack-signature": signature,
      },
      body: rawBody,
    });
  }

  const rawBody =
    '{"type":"event_callback","event_id":"HttpEv1","event":{"type":"message","text":"hello","user":"U1","channel":"C1","ts":"100.1"}}';
  const signature =
    "v0=" +
    crypto
      .createHmac("sha256", "smoke-secret")
      .update(`v0:${timestamp}:${rawBody}`)
      .digest("hex");

  const first = await startServer();
  context.after(() => stopServer(first.child).catch(() => {}));
  assert.equal((await post(first.port, rawBody, "v0=bad")).status, 400);
  assert.equal((await post(first.port, rawBody, signature)).status, 200);
  assert.equal((await post(first.port, rawBody, signature)).status, 400);
  await stopServer(first.child);
  context.after(() => {});

  const restarted = await startServer();
  context.after(() => stopServer(restarted.child).catch(() => {}));
  assert.equal((await post(restarted.port, rawBody, signature)).status, 400);
  const replayTimestamp = timestamp + 1;
  const replayBody = rawBody.replace('"text":"hello"', '"text":"changed"');
  const replaySignature =
    "v0=" +
    crypto
      .createHmac("sha256", "smoke-secret")
      .update(`v0:${replayTimestamp}:${replayBody}`)
      .digest("hex");
  assert.equal(
    (await post(restarted.port, replayBody, replaySignature, replayTimestamp)).status,
    400,
  );
  const crossTeamTimestamp = timestamp + 2;
  const crossTeamBody = rawBody.replace(
    '"event_callback"',
    '"event_callback","team_id":"T2"',
  );
  const crossTeamSignature =
    "v0=" +
    crypto
      .createHmac("sha256", "smoke-secret")
      .update(`v0:${crossTeamTimestamp}:${crossTeamBody}`)
      .digest("hex");
  assert.equal(
    (await post(
      restarted.port,
      crossTeamBody,
      crossTeamSignature,
      crossTeamTimestamp,
    )).status,
    400,
  );
  await stopServer(restarted.child);
  context.after(() => {});
});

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
