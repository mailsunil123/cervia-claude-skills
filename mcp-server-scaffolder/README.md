# mcp-server-scaffolder

A Claude skill that turns an existing REST API into a **safe, tested MCP server**, so Claude and other AI agents can use it.

**Use it when** you want to connect an internal or third-party API to Claude, expose company systems as agent tools, or review an existing MCP server. **Not for** APIs that already have a good official MCP server (use that), or one-off throwaway demos.

**Time saved:** roughly 1–3 days for a careful, secure, tested server built by hand, down to about 1–2 hours, mostly spent agreeing which tools to expose and polishing descriptions. See the [full breakdown](../README.md#how-much-time-mcp-server-scaffolder-saves).

**How to use it:** see [When to use](../README.md#when-to-use-mcp-server-scaffolder) and [How to use](../README.md#how-to-use-mcp-server-scaffolder) in the main README. Quick example, once installed, ask Claude:

> Turn the API in `./crm-openapi.yaml` into an MCP server. Start read-only, bearer token auth.

## What you get

- One tool per API operation, classified **read / write / destructive**, with MCP annotations.
- **Destructive tools refuse to run** until called with `confirm=true` (after the user approves).
- Secrets only from environment variables; never logged or shown to the agent.
- Timeouts, URL-encoded path parameters, input validation (types, enums, limits), size-limited responses.
- Errors that tell the agent what to do next (expired key, not found, rate limited...).
- Generated **tests** (mocked API) and a README with Claude Desktop / Claude Code setup.
- A **linter** that checks any MCP server's tools (Python, TypeScript or other) for unclear descriptions and unsafe annotations.

Built on the official MCP Python SDK **v2** (`MCPServer`).

## What's in this folder

| Path | Purpose |
|---|---|
| `SKILL.md` | Instructions Claude follows (7 steps, plus reviewing existing servers) |
| `scripts/scaffold.py` | OpenAPI 3 spec → MCP server project (`--plan`, `--read-only`, `--include`, `--destructive`, `--auth` ...) |
| `scripts/lint_tools.py` | Lints the tools of any MCP server over stdio |
| `templates/python/` | HTTP client, tests, README and `pyproject.toml` used by the generator |
| `references/` | Tool design guide, security checklist, client setup |
| `examples/bookstore-openapi.yaml` | Small example API to try it on |

## Try it without Claude

```bash
pip install pyyaml "mcp>=2.4,<3"
python scripts/scaffold.py examples/bookstore-openapi.yaml --plan
python scripts/scaffold.py examples/bookstore-openapi.yaml --out ./bookstore-mcp --name bookstore --auth header:X-API-Key
cd bookstore-mcp && python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]" && pytest -q
python ../scripts/lint_tools.py -- python -m bookstore_mcp
```

The example deliberately includes one badly documented endpoint (`stats`) so you can see the generator and linter flag it.
