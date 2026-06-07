# Hancom HWPX MCP

Local MCP server for inspecting and opening `.hwpx` files while developing the
report generator.

It does not depend on a private Hancom API. The server works at the HWPX package
level and can optionally launch the file in the system default app, such as
Hancom Office if it is installed.

## Tools

- `inspect_hwpx`: summarize HWPX zip entries, preview text, embedded images,
  tables, pictures, page-number controls, footer text, and common broken markers.
- `validate_hwpx`: check required HWPX package entries and parse core XML files.
- `open_hwpx`: open a local HWPX file with macOS `open`, optionally with a named
  app.

## Codex MCP Config Example

Add this to the MCP config and restart Codex so the tools become available in a
future session.

```json
{
  "mcpServers": {
    "hancom-hwpx": {
      "command": "node",
      "args": [
        "/Users/minjun/구민준/extra/바이브코딩/CODEX/tools/hancom-hwpx-mcp/server.js"
      ]
    }
  }
}
```

## Direct CLI Use

```bash
node tools/hancom-hwpx-mcp/server.js --call inspect_hwpx '{"path":"/path/to/file.hwpx"}'
node tools/hancom-hwpx-mcp/server.js --call validate_hwpx '{"path":"/path/to/file.hwpx"}'
node tools/hancom-hwpx-mcp/server.js --call open_hwpx '{"path":"/path/to/file.hwpx"}'
```
