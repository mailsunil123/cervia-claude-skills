# Connecting the server to an MCP client

The generated server uses the **stdio** transport: the client starts it as a local program and talks to it over stdin/stdout. Use the full path to the project's virtual-environment Python so the right packages are found.

Find that path after `pip install -e .`:

```bash
which python            # macOS / Linux, with the venv active
where python            # Windows
```

## Claude Desktop

Settings › Developer › **Edit Config** opens `claude_desktop_config.json`. Add the server under `mcpServers`:

```json
{
  "mcpServers": {
    "bookstore": {
      "command": "/Users/me/bookstore-mcp/.venv/bin/python",
      "args": ["-m", "bookstore_mcp"],
      "env": {
        "BOOKSTORE_API_KEY": "your-key-here",
        "BOOKSTORE_BASE_URL": "https://api.bookstore.example.com/v1"
      }
    }
  }
}
```

Save and restart Claude Desktop. The tools appear in the tools menu of a new chat. On Windows use the full path to `.venv\Scripts\python.exe` and double the backslashes in JSON.

## Claude Code

```bash
claude mcp add --env BOOKSTORE_API_KEY=your-key-here --transport stdio bookstore \
  -- /Users/me/bookstore-mcp/.venv/bin/python -m bookstore_mcp
```

- `--` separates Claude Code's options from the server command.
- Keep another option (such as `--transport stdio`) between `--env` and the server name, otherwise the name is read as another `KEY=value`.
- Default scope is local (this project). Add `--scope user` for all projects, or `--scope project` to share it with the team through `.mcp.json` (don't put real keys in that file).
- Check it with `claude mcp list`.

## Other MCP clients

Most clients (IDEs, agent frameworks) accept the same three things: **command**, **args**, **env**. Use the values above.

## Testing without a client

- `python scripts/lint_tools.py -- python -m bookstore_mcp` starts the server and lists its tools.
- The official MCP Inspector gives a web UI for calling tools by hand: `npx @modelcontextprotocol/inspector /path/to/.venv/bin/python -m bookstore_mcp`.

## Serving over HTTP (several users)

For a shared deployment, run `server.run(transport="streamable-http")` behind HTTPS and authentication, and follow the "Transport and deployment" section of [security-checklist.md](security-checklist.md). Remote MCP servers are added in Claude as connectors by URL rather than by command.
