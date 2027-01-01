#!/usr/bin/env node

const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");

const args = Object.fromEntries(
  process.argv.slice(2).map((value) => {
    const [key, item] = value.split("=");
    return [key, item];
  }),
);
const port = Number(args["--port"] || 0);
const statePath = args["--state"];
const readyPath = args["--ready"];
if (!statePath || !readyPath) {
  throw new Error("--state and --ready are required");
}

const workflowPath = path.join(
  __dirname,
  "..",
  "n8n",
  "clean-workflows",
  "enterprise_agent.json",
);
const workflow = JSON.parse(fs.readFileSync(workflowPath, "utf8"));
const verifyCode = workflow.nodes.find(
  (node) => node.name === "Verify Slack Request",
).parameters.jsCode;
const verify = new Function(
  "require",
  "$input",
  "$getWorkflowStaticData",
  "$env",
  "Date",
  verifyCode,
);

const state = fs.existsSync(statePath)
  ? JSON.parse(fs.readFileSync(statePath, "utf8"))
  : {};

function persist() {
  fs.writeFileSync(statePath, `${JSON.stringify(state, null, 2)}\n`);
}

const server = http.createServer((request, response) => {
  const chunks = [];
  request.on("data", (chunk) => chunks.push(chunk));
  request.on("end", () => {
    const rawBody = Buffer.concat(chunks).toString("utf8");
    let body;
    try {
      body = JSON.parse(rawBody);
    } catch {
      response.writeHead(400).end("invalid_json");
      return;
    }

    const input = {
      headers: request.headers,
      rawBody,
      body,
    };
    const output = verify(
      require,
      { first: () => ({ json: input }) },
      () => state,
      { SLACK_SIGNING_SECRET: process.env.SLACK_SIGNING_SECRET || "smoke-secret" },
      Date,
    );
    persist();
    if (!output.length) {
      response.writeHead(400).end("rejected");
      return;
    }
    response.writeHead(200, { "content-type": "application/json" });
    response.end(JSON.stringify({ ok: true }));
  });
});

server.listen(port, "127.0.0.1", () => {
  fs.writeFileSync(
    readyPath,
    JSON.stringify({ port: server.address().port }),
  );
});

function shutdown() {
  persist();
  server.closeAllConnections();
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(0), 1000).unref();
}

process.on("SIGTERM", shutdown);
process.on("SIGINT", shutdown);
