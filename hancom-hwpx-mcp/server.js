#!/usr/bin/env node
const { spawnSync } = require("child_process");
const path = require("path");

const SERVER_INFO = { name: "hancom-hwpx-mcp", version: "0.1.0" };
const TOOL_SCRIPT = path.join(__dirname, "hwpx_tools.py");

const tools = [
  {
    name: "inspect_hwpx",
    description: "Inspect a local HWPX package for template assets, tables, pictures, preview text, footer/page-number controls, and broken markers.",
    inputSchema: {
      type: "object",
      properties: { path: { type: "string", description: "Absolute path to a .hwpx file." } },
      required: ["path"],
    },
  },
  {
    name: "validate_hwpx",
    description: "Validate required HWPX zip entries and parse core XML files.",
    inputSchema: {
      type: "object",
      properties: { path: { type: "string", description: "Absolute path to a .hwpx file." } },
      required: ["path"],
    },
  },
  {
    name: "open_hwpx",
    description: "Open a local HWPX file with macOS open, optionally targeting a named app such as Hancom Office.",
    inputSchema: {
      type: "object",
      properties: {
        path: { type: "string", description: "Absolute path to a .hwpx file." },
        app: { type: "string", description: "Optional app name for open -a." },
      },
      required: ["path"],
    },
  },
];

function jsonResult(value) {
  return {
    content: [{ type: "text", text: typeof value === "string" ? value : JSON.stringify(value, null, 2) }],
  };
}

function runPython(command, filePath) {
  const proc = spawnSync("python3", [TOOL_SCRIPT, command, filePath], {
    encoding: "utf8",
    maxBuffer: 10 * 1024 * 1024,
  });
  if (proc.status !== 0) {
    throw new Error((proc.stderr || proc.stdout || "python tool failed").trim());
  }
  return JSON.parse(proc.stdout);
}

function openHwpx(args) {
  const argv = args.app ? ["-a", args.app, args.path] : [args.path];
  const proc = spawnSync("open", argv, { encoding: "utf8" });
  if (proc.status !== 0) {
    throw new Error((proc.stderr || proc.stdout || "open failed").trim());
  }
  return { ok: true, path: args.path, app: args.app || "default" };
}

function callTool(name, args = {}) {
  if (name === "inspect_hwpx") return jsonResult(runPython("inspect", args.path));
  if (name === "validate_hwpx") return jsonResult(runPython("validate", args.path));
  if (name === "open_hwpx") return jsonResult(openHwpx(args));
  throw new Error(`unknown tool: ${name}`);
}

function handle(request) {
  const { id, method, params = {} } = request;
  if (method === "initialize") {
    return {
      jsonrpc: "2.0",
      id,
      result: {
        protocolVersion: params.protocolVersion || "2024-11-05",
        capabilities: { tools: {} },
        serverInfo: SERVER_INFO,
      },
    };
  }
  if (method === "notifications/initialized") return null;
  if (method === "tools/list") {
    return { jsonrpc: "2.0", id, result: { tools } };
  }
  if (method === "tools/call") {
    try {
      return { jsonrpc: "2.0", id, result: callTool(params.name, params.arguments || {}) };
    } catch (error) {
      return {
        jsonrpc: "2.0",
        id,
        error: { code: -32000, message: error.message || String(error) },
      };
    }
  }
  if (id === undefined || id === null) return null;
  return { jsonrpc: "2.0", id, error: { code: -32601, message: `method not found: ${method}` } };
}

function writeMessage(message) {
  if (!message) return;
  process.stdout.write(`${JSON.stringify(message)}\n`);
}

function runStdio() {
  let buffer = "";
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (chunk) => {
    buffer += chunk;
    let idx;
    while ((idx = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, idx).trim();
      buffer = buffer.slice(idx + 1);
      if (!line) continue;
      try {
        writeMessage(handle(JSON.parse(line)));
      } catch (error) {
        writeMessage({
          jsonrpc: "2.0",
          id: null,
          error: { code: -32700, message: error.message || String(error) },
        });
      }
    }
  });
}

function runCli() {
  const [, , flag, toolName, jsonArgs = "{}"] = process.argv;
  if (flag !== "--call" || !toolName) return false;
  const result = callTool(toolName, JSON.parse(jsonArgs));
  process.stdout.write(`${result.content[0].text}\n`);
  return true;
}

if (!runCli()) runStdio();
