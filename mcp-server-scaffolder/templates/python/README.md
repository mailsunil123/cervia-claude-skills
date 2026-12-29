# __TITLE__ MCP server

Lets Claude and other MCP clients use the __TITLE__ API. Generated with [mcp-server-scaffolder](https://github.com/mailsunil123/cervia-claude-skills/tree/main/mcp-server-scaffolder).

## Tools

| Tool | Class | Calls |
|---|---|---|
__TOOLS__

- **read**: only reads data; safe for an agent to call freely.
- **write**: creates or changes data.
- **destructive**: deletes or irreversibly changes data. These refuse to run until called with `confirm=true`, which the agent should only do after you approve.

## Setup

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q            # tests use a mocked API, no real calls
```

Settings (environment variables, never in code or git):

| Variable | Meaning |
|---|---|
| `__PREFIX___BASE_URL` | API base URL (default: `__DEFAULT_BASE_URL__`) |
| `__PREFIX___API_KEY` | API credentials (__AUTH_LABEL__) |
| `__PREFIX___TIMEOUT` | seconds per request, default 20 |
| `__PREFIX___MAX_RESPONSE_CHARS` | longest response given to the agent, default 20000 |

## Connect to Claude Desktop

Add to `claude_desktop_config.json` (Settings › Developer › Edit Config), using the full path to this project's virtual environment:

```json
{
  "mcpServers": {
    "__NAME__": {
      "command": "/full/path/to/.venv/bin/python",
      "args": ["-m", "__PKG__"],
      "env": { __AUTH_ENV__"__PREFIX___BASE_URL": "__DEFAULT_BASE_URL__" }
    }
  }
}
```

Restart Claude Desktop. On Windows the command is `C:\\full\\path\\to\\.venv\\Scripts\\python.exe`.

## Connect to Claude Code

```bash
claude mcp add --env __PREFIX___API_KEY=your-key-here --transport stdio __NAME__ \
  -- /full/path/to/.venv/bin/python -m __PKG__
```

Add `--scope user` to make it available in all your projects. Keep `--transport stdio` between `--env` and the name.

## Safety notes

- The agent sees only the tools listed above. Remove any you don't need from `src/__PKG__/server.py`.
- Credentials are read from the environment and never shown to the agent or written to logs.
- Responses longer than the limit are cut, to protect the agent's context and avoid leaking bulk data.
