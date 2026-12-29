# mcp-server-scaffolder

A Claude skill that turns an existing REST API into a **safe, tested MCP server**, so Claude and other AI agents can use it.

**Use it when** you want to connect an internal or third-party API to Claude, expose company systems as agent tools, or review an existing MCP server. **Not for** APIs that already have a good official MCP server or Claude connector (use that), or one-off throwaway demos.

**Time saved:** roughly 1.5–3 days for a careful, secure, tested server built by hand, down to about 1.5–2.5 hours, mostly spent agreeing which tools to expose and polishing descriptions. These are estimates for an API with 10–20 endpoints; see the [full breakdown](../README.md#how-much-time-mcp-server-scaffolder-saves).

## How to use it

Using the skill has two parts: install it once, then ask Claude in plain English.

### 1. Install the skill (one time)

**Claude Code**, in a terminal:

```bash
git clone https://github.com/mailsunil123/cervia-claude-skills.git
cp -r cervia-claude-skills/mcp-server-scaffolder ~/.claude/skills/
```

Or with the skills installer:

```bash
npx skills add mailsunil123/cervia-claude-skills --skill mcp-server-scaffolder
```

**Claude app (web or desktop):** download this `mcp-server-scaffolder` folder, zip it (the zip should contain the folder, with `SKILL.md` inside it) and add it in the skills section of your Claude settings, where your plan allows custom skills.

You'll also need **Python 3.10 or newer** on the computer where the server will run.

### 2. Have ready

- **The API's description:** an OpenAPI / Swagger file or URL, or its documentation (Claude can write the spec from the docs if there isn't one).
- **The base URL**, for example `https://api.mycrm.com/v1`.
- **How it authenticates:** bearer token, API key in a header, API key in the URL, username and password, or none.
- **An API key**, ideally one with limited permissions, and a test account if you'll try actions that change data.

### 3. Ask Claude

For example:

> Turn the API in `./crm-openapi.yaml` into an MCP server. Start read-only. It uses a bearer token.

> Build an MCP server for our ticketing API from these docs: https://… Agents should search and read tickets and add comments, nothing else.

> Review my MCP server (`npx -y @acme/mcp-server`) for unclear tools and security risks.

### 4. What happens next

1. **Claude lists the proposed tools.** Each API operation becomes a tool marked **read**, **write** or **destructive**. It recommends starting read-only; you choose which to include.
2. **Claude generates the server**, a Python project folder.
3. **Claude improves the tool descriptions** so agents pick the right tool, and runs the linter until it's clean.
4. **Claude runs the tests** against a mocked API, so your real system isn't touched.
5. **Security review:** Claude walks you through the checklist: key permissions, which tools can change data, how secrets are handled.
6. **Claude gives you the connection settings:**
   - **Claude Desktop:** a snippet for Settings › Developer › Edit Config.
   - **Claude Code:** one command, for example:
     ```bash
     claude mcp add --env CRM_API_KEY=your-key --transport stdio crm \
       -- /path/to/crm-mcp/.venv/bin/python -m crm_mcp
     ```
   You put your real API key there, never in the code.
7. **Use it.** Restart Claude and the new tools appear. Ask something like *"Find all open tickets for Acme"*. If Claude tries a destructive action (deleting, cancelling), the tool refuses until you approve.

### Adding tools later

Just ask, for example: *"Add the create_invoice operation, and treat it as destructive."* Claude regenerates, re-tests and updates the README.

## What you get

- One tool per API operation, classified **read / write / destructive**, with MCP annotations.
- **Destructive tools refuse to run** until called with `confirm=true` (after the user approves).
- Secrets only from environment variables; never logged or shown to the agent.
- Timeouts, URL-encoded path parameters, input validation (types, enums, limits), typed nested objects, size-limited responses.
- Errors that tell the agent what to do next (expired key, not found, rate limited...).
- Generated **tests** (mocked API) and a README with Claude Desktop / Claude Code setup.
- A **linter** that checks any MCP server's tools (Python, TypeScript or other) for unclear descriptions and unsafe annotations.

Built on the official MCP Python SDK **v2** (`MCPServer`). Many examples online still use v1's `FastMCP`; the skill generates v2 code.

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

Run the scripts yourself on the included example API:

```bash
cd cervia-claude-skills/mcp-server-scaffolder
pip install pyyaml "mcp>=2.4,<3"
python scripts/scaffold.py examples/bookstore-openapi.yaml --plan
python scripts/scaffold.py examples/bookstore-openapi.yaml --out ./bookstore-mcp --name bookstore --auth header:X-API-Key
cd bookstore-mcp && python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]" && pytest -q
python ../scripts/lint_tools.py -- python -m bookstore_mcp
```

The example deliberately includes one badly documented endpoint (`stats`) so you can see the generator and linter flag it.
