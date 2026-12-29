---
name: mcp-server-scaffolder
description: Turn an existing REST API (ideally with an OpenAPI/Swagger spec) into a safe, tested MCP server so Claude and other AI agents can use it. Use when someone wants to connect an internal or third-party API to Claude or another agent, build or review an MCP server, expose company systems as agent tools, or check that existing MCP tools are well described and safe.
---

# MCP server scaffolder

Builds a production-ready MCP server (Python, official `mcp` SDK v2) from an API description, with safe defaults that people usually forget: least-privilege tool selection, read/write/destructive classification, explicit confirmation for destructive actions, secrets only from environment variables, timeouts, agent-readable errors, response size limits, logging to stderr, generated tests, and a tool-quality lint.

`SKILL_DIR` is the folder containing this file.

## Requirements

Python 3.10+, `pip install pyyaml` for YAML specs. The generated project needs `mcp>=2.4,<3` and `httpx` (installed from its `pyproject.toml`).

MCP SDK v2 renamed `FastMCP` to `MCPServer` (`from mcp.server.mcpserver import MCPServer`) and tool annotations use snake_case (`read_only_hint`). Examples online often show v1 code; don't copy them into generated servers.

## Workflow

### 1. Understand the API and agree the scope

Find out, asking only what you can't work out yourself:
- **Spec:** an OpenAPI 3.x file (YAML or JSON) or URL. If there is none, write a minimal OpenAPI file from the user's description or docs first (operationId, summary, parameters, request body), and confirm it with them.
- **Base URL** and **authentication**: bearer token, API key header, API key query parameter, basic auth, or none.
- **Which operations to expose.** Recommend starting **read-only** (GET only) and adding write actions deliberately. An agent should get the smallest set of tools that does the job. Over ~30 tools, agents choose worse: group or trim.

### 2. Plan the tools

```bash
python3 SKILL_DIR/scripts/scaffold.py SPEC --plan
```

Prints every operation with its proposed tool name and class: `read` (GET), `write` (POST/PUT/PATCH), `destructive` (DELETE, or operations you mark). Review it with the user. Note operations whose names or summaries are vague: their descriptions must be improved after generation.

### 3. Generate the server

```bash
python3 SKILL_DIR/scripts/scaffold.py SPEC --out ./my-api-mcp --name my-api \
  --auth bearer --read-only
```

Options:
- `--read-only`: only GET operations (recommended first version).
- `--include op1,op2` / `--exclude op3`: pick operations by operationId (or generated tool name).
- `--destructive op4`: also treat these as destructive (for example a POST that sends money or emails).
- `--auth bearer|header:NAME|query:NAME|basic|none` (default `bearer`).
- `--base-url URL`: default base URL (otherwise taken from the spec's `servers`).
- `--force`: overwrite the output folder.

It creates a Python project: `server.py` (one tool per operation), `api.py` (HTTP client with timeouts, auth and error mapping), `tests/`, `README.md` with client setup, and `.env.example`.

### 4. Improve the tool descriptions

Read [references/tool-design.md](references/tool-design.md), then edit the generated `server.py`. Generated descriptions come from the spec and are often too thin. Each tool description should say what it does, when to use it (and when to use a sibling tool instead), and what it returns. Every parameter needs a description with format and examples. This step matters more than any other for how well agents use the server.

### 5. Test and lint

```bash
cd ./my-api-mcp
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
pytest -q
python SKILL_DIR/scripts/lint_tools.py -- python -m my_api_mcp
```

- `pytest` runs the generated tests in memory: every tool lists, read tools call the (mocked) API, destructive tools refuse without `confirm`, and API errors become helpful messages.
- `lint_tools.py` starts any MCP server over stdio (Python, TypeScript or anything else) and checks tool names, descriptions, parameter descriptions, annotations and confirmation on destructive tools. Fix every error; review warnings.

Optionally, try it against the real API with the user's credentials set in environment variables, starting with read-only tools.

### 6. Security review

Go through [references/security-checklist.md](references/security-checklist.md) with the user before connecting the server to a real agent, especially for write and destructive tools. Report anything not covered.

### 7. Connect it to a client

Follow [references/client-setup.md](references/client-setup.md) (Claude Desktop, Claude Code, and other MCP clients). Secrets go in the client's environment settings, never in the code or the repository.

## Reviewing an existing MCP server

For "review my MCP server": run `lint_tools.py` against it, then walk through the security checklist and tool-design guide, and report findings ranked by risk with concrete fixes.

## Rules

- Never put API keys or tokens in generated code, tests, README examples or git. Use environment variables and `.env.example` with placeholders.
- Never expose destructive operations without the `confirm` guard, and say clearly to the user which tools can change or delete data.
- Never print to stdout in a stdio server (it corrupts the protocol); log to stderr.
- Don't call write or destructive tools against a real API during testing unless the user explicitly asks and names a safe test environment.
