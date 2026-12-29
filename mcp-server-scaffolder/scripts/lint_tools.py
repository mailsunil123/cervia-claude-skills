#!/usr/bin/env python3
"""Lint the tools of any MCP server (Python, TypeScript, ...) for agent-friendliness and safety.

Usage:
  python3 lint_tools.py [--env KEY=VALUE ...] [--json] -- COMMAND [ARGS...]

Examples:
  python3 lint_tools.py -- python -m my_api_mcp
  python3 lint_tools.py -- npx -y @acme/mcp-server
  python3 lint_tools.py --env ACME_API_KEY=dummy -- node build/index.js

Starts the server over stdio, lists its tools (without calling any), and checks:
names, descriptions, parameter descriptions, annotations, confirmation on
destructive tools, and overall tool count. Exit code 1 if there are errors.
Needs the official MCP Python SDK: pip install "mcp>=2.4,<3".
"""
from __future__ import annotations

import argparse, json, os, re, sys

try:
    import anyio
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:
    sys.exit('error: the MCP Python SDK is required: pip install "mcp>=2.4,<3"')

NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
RISKY_WORDS = re.compile(r"\b(delete|remove|destroy|drop|purge|cancel|refund|pay|transfer|send|revoke|terminate|wipe)\b", re.I)


def lint(tools) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    names = [t.name for t in tools]
    if not tools:
        errors.append("server exposes no tools")
    if len(tools) > 30:
        warnings.append(f"{len(tools)} tools: agents pick tools less reliably above ~30. Trim or split the server.")
    for dup in {n for n in names if names.count(n) > 1}:
        errors.append(f"duplicate tool name '{dup}'")
    for t in tools:
        n = t.name
        if not NAME_RE.match(n):
            warnings.append(f"{n}: use short snake_case names (a-z, 0-9, _; max 64)")
        desc = (t.description or "").strip()
        if not desc:
            errors.append(f"{n}: no description (the agent can't tell what it does)")
        elif len(desc) < 40:
            warnings.append(f"{n}: description is very short ({len(desc)} chars); say what it does, when to use it, what it returns")
        elif len(desc) > 1500:
            warnings.append(f"{n}: description is very long ({len(desc)} chars); keep it focused")
        if desc and re.search(r"\(describe .*\)|TODO|FIXME", desc, re.I):
            errors.append(f"{n}: description still contains a placeholder")

        schema = t.input_schema or {}
        if schema.get("type") != "object":
            errors.append(f"{n}: input schema must be an object")
        props = schema.get("properties") or {}
        for pname, p in props.items():
            pdesc = (p.get("description") or "").strip()
            if not pdesc:
                errors.append(f"{n}.{pname}: parameter has no description")
            elif "(describe this parameter)" in pdesc:
                errors.append(f"{n}.{pname}: parameter description is a placeholder")
            if p.get("type") == "object" and not p.get("properties") and pname != "body":
                warnings.append(f"{n}.{pname}: free-form object parameter; agents fill these poorly. Spell out fields if you can.")
        if len(props) > 12:
            warnings.append(f"{n}: {len(props)} parameters; consider splitting the tool or giving defaults")

        a = t.annotations
        if a is None:
            warnings.append(f"{n}: no annotations (read_only_hint / destructive_hint help clients ask for approval)")
            looks_destructive = bool(RISKY_WORDS.search(n + " " + desc))
            if looks_destructive:
                errors.append(f"{n}: looks like it changes or deletes data but has no destructive_hint annotation")
            continue
        if a.read_only_hint and RISKY_WORDS.search(n):
            warnings.append(f"{n}: marked read-only but its name suggests it changes data; check the annotation")
        if a.destructive_hint and not a.read_only_hint:
            if "confirm" not in props:
                warnings.append(f"{n}: destructive tool without a 'confirm' parameter; make sure the client asks for approval")
        if not a.read_only_hint and a.destructive_hint is None and RISKY_WORDS.search(n + " " + desc):
            warnings.append(f"{n}: changes data and sounds risky; set destructive_hint explicitly")
    return errors, warnings


async def fetch_tools(command: list[str], env: dict[str, str]):
    params = StdioServerParameters(command=command[0], args=command[1:], env={**os.environ, **env})
    with open(os.devnull, "w") as devnull:
        async with stdio_client(params, errlog=devnull) as (read, write):
            async with ClientSession(read, write) as session:
                info = await session.initialize()
                tools, cursor = [], None
                while True:
                    from mcp import types
                    result = await session.list_tools(params=types.PaginatedRequestParams(cursor=cursor) if cursor else None)
                    tools += result.tools
                    cursor = result.next_cursor
                    if not cursor:
                        break
                return info, tools


def main():
    argv = sys.argv[1:]
    if "--" not in argv:
        sys.exit(__doc__)
    split = argv.index("--")
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv[:split])
    command = argv[split + 1:]
    if not command:
        sys.exit("error: give the server command after --")
    env = dict(e.split("=", 1) for e in a.env)
    try:
        info, tools = anyio.run(fetch_tools, command, env)
    except Exception as exc:
        sys.exit(f"error: could not start or talk to the server ({type(exc).__name__}: {exc}). "
                 "Run the command yourself to see its error output.")
    errors, warnings = lint(tools)
    if a.json:
        print(json.dumps({"server": info.server_info.name, "tools": [t.name for t in tools],
                          "errors": errors, "warnings": warnings}, indent=2))
    else:
        kinds = {"read": 0, "write": 0, "destructive": 0, "unannotated": 0}
        for t in tools:
            an = t.annotations
            kinds["unannotated" if an is None else "read" if an.read_only_hint else "destructive" if an.destructive_hint else "write"] += 1
        print(f"Server: {info.server_info.name} {info.server_info.version or ''}".rstrip())
        print(f"Tools: {len(tools)}  (" + ", ".join(f"{k} {v}" for k, v in kinds.items() if v) + ")")
        for t in tools:
            print(f"  - {t.name}")
        print()
        for e in errors:
            print(f"ERROR    {e}")
        for w in warnings:
            print(f"warning  {w}")
        print(f"\n{len(errors)} errors, {len(warnings)} warnings" + (" - looks good" if not errors and not warnings else ""))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
