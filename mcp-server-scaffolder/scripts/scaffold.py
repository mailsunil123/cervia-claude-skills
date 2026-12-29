#!/usr/bin/env python3
"""Generate a Python MCP server (official mcp SDK v2) from an OpenAPI 3.x spec.

Usage:
  python3 scaffold.py SPEC --plan
  python3 scaffold.py SPEC --out DIR --name NAME [--auth bearer|header:NAME|query:NAME|basic|none]
                      [--read-only] [--include a,b] [--exclude c] [--destructive d]
                      [--base-url URL] [--force]

SPEC is an OpenAPI 3.x file (.yaml/.yml needs PyYAML, or .json).
Each operation becomes one tool, classified as read (GET/HEAD), write (POST/PUT/PATCH)
or destructive (DELETE, or listed with --destructive). Destructive tools get a
`confirm` parameter and refuse to run until it is true.
"""
from __future__ import annotations

import argparse, json, keyword, os, re, shutil, sys, textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(os.path.dirname(HERE), "templates", "python")
METHODS = ("get", "head", "post", "put", "patch", "delete")
TYPES = {"string": "str", "integer": "int", "number": "float", "boolean": "bool", "array": "list", "object": "dict"}


def fail(msg: str):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------- spec loading
def load_spec(path: str) -> dict:
    text = open(path, encoding="utf-8").read()
    if path.endswith((".yaml", ".yml")):
        try:
            import yaml
        except ImportError:
            fail("PyYAML is needed for YAML specs: pip install pyyaml (or convert the spec to JSON)")
        spec = yaml.safe_load(text)
    else:
        spec = json.loads(text)
    if not isinstance(spec, dict) or not str(spec.get("openapi", "")).startswith("3"):
        fail("only OpenAPI 3.x specs are supported (the file needs `openapi: 3.x`). Convert Swagger 2.0 first.")
    return spec


def resolve(spec: dict, node, seen=()):
    """Inline local $refs (#/components/...)."""
    if isinstance(node, dict):
        if "$ref" in node:
            ref = node["$ref"]
            if not ref.startswith("#/") or ref in seen:
                return {"type": "object", "description": f"(see {ref})"}
            target = spec
            for part in ref[2:].split("/"):
                target = target.get(part.replace("~1", "/").replace("~0", "~"), {})
            return resolve(spec, target, seen + (ref,))
        return {k: resolve(spec, v, seen) for k, v in node.items()}
    if isinstance(node, list):
        return [resolve(spec, v, seen) for v in node]
    return node


# ---------------------------------------------------------------- naming
def snake(text: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
    return re.sub(r"_+", "_", text) or "op"


def py_ident(name: str) -> str:
    ident = snake(name)
    if ident[0].isdigit():
        ident = "p_" + ident
    if keyword.iskeyword(ident) or ident in ("confirm", "api", "server"):
        ident += "_"
    return ident


def tool_name(method: str, path: str, op: dict) -> str:
    if op.get("operationId"):
        return snake(op["operationId"])[:64]
    parts = [p for p in path.split("/") if p and not p.startswith("{")]
    return snake(f"{method}_{'_'.join(parts) or 'root'}")[:64]


# ---------------------------------------------------------------- operations
def operations(spec: dict, destructive_extra: set[str]):
    ops = []
    for path, item in (spec.get("paths") or {}).items():
        item = resolve(spec, item)
        shared = item.get("parameters", [])
        for method in METHODS:
            op = item.get(method)
            if not isinstance(op, dict):
                continue
            name = tool_name(method, path, op)
            if method in ("get", "head"):
                kind = "read"
            elif method == "delete":
                kind = "destructive"
            else:
                kind = "write"
            if name in destructive_extra or op.get("operationId") in destructive_extra:
                kind = "destructive"
            params = {(p.get("in"), p.get("name")): p for p in shared + op.get("parameters", []) if isinstance(p, dict)}
            ops.append(dict(name=name, op_id=op.get("operationId") or name, method=method.upper(), path=path, kind=kind,
                            summary=(op.get("summary") or "").strip(), description=(op.get("description") or "").strip(),
                            params=list(params.values()), body=op.get("requestBody")))
    names = [o["name"] for o in ops]
    dupes = {n for n in names if names.count(n) > 1}
    for o in ops:
        if o["name"] in dupes:
            o["name"] = snake(f"{o['name']}_{o['method']}")
    return ops


def py_type(schema: dict) -> str:
    if schema.get("enum") and all(isinstance(v, (str, int)) for v in schema["enum"]):
        return "Literal[" + ", ".join(repr(v) for v in schema["enum"]) + "]"
    t = schema.get("type")
    if isinstance(t, list):
        t = next((x for x in t if x != "null"), "string")
    if t == "array":
        inner = py_type(schema.get("items") or {})
        return f"list[{inner}]"
    return TYPES.get(t, "str")


def field_args(schema: dict, description: str) -> str:
    desc = (description or schema.get("description") or "").strip()
    parts = [f"description={desc!r}"]
    for key, arg in (("minimum", "ge"), ("maximum", "le"), ("minLength", "min_length"), ("maxLength", "max_length")):
        if key in schema and isinstance(schema[key], (int, float)):
            parts.append(f"{arg}={schema[key]!r}")
    if schema.get("format") and schema.get("type") == "string" and "format" not in desc.lower():
        parts[0] = f"description={(desc + (' ' if desc else '') + '(format: ' + schema['format'] + ')').strip()!r}"
    return ", ".join(parts)


def typed_dict(tool: str, param: str, schema: dict):
    """For a one-level object with simple fields, return (type name, TypedDict source)."""
    props = schema.get("properties") if schema.get("type", "object") == "object" else None
    if not props or len(props) > 15:
        return None
    if any(p.get("type") in ("object",) or (p.get("type") == "array" and (p.get("items") or {}).get("type") == "object")
           for p in props.values()):
        return None
    if not all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n) and not keyword.iskeyword(n) for n in props):
        return None
    cls = "".join(w.capitalize() for w in f"{tool}_{param}".split("_")) + "Input"
    required = set(schema.get("required") or [])
    lines = [f"class {cls}(TypedDict):", f"    {(schema.get('description') or param.replace('_', ' ').capitalize() + ' fields.')!r}"]
    for name, p in props.items():
        d = (p.get("description") or name.replace("_", " ")).strip()
        inner = f"Annotated[{py_type(p)}, Field({field_args(p, d)})]"
        lines.append(f"    {name}: {inner if name in required else f'NotRequired[{inner}]'}")
    return cls, "\n".join(lines)


def object_fields(schema: dict) -> str:
    """Describe an object parameter's fields, so the agent knows what to put in it."""
    props = schema.get("properties") if schema.get("type", "object") == "object" else None
    if not props:
        return ""
    required = set(schema.get("required") or [])
    parts = []
    for name, p in props.items():
        bits = [p.get("type", "any")]
        if "enum" in p:
            bits.append("one of " + "/".join(map(str, p["enum"])))
        if "minimum" in p or "maximum" in p:
            bits.append(f"{p.get('minimum', '')}-{p.get('maximum', '')}".strip("-"))
        bits.append("required" if name in required else "optional")
        d = (p.get("description") or "").strip().rstrip(".")
        parts.append(f"{name} ({', '.join(bits)})" + (f": {d}" if d else ""))
    return "Fields: " + "; ".join(parts) + "."


def build_tool(o: dict) -> tuple[str, list[str]]:
    """Return (python source for one tool, list of warnings)."""
    warnings = []
    classes: list[str] = []
    args, path_map, query_map, body_map = [], {}, {}, {}
    used = set()

    def add(raw_name: str, schema: dict, desc: str, required: bool, target: dict):
        ident = py_ident(raw_name)
        while ident in used:
            ident += "_"
        used.add(ident)
        if not (desc or schema.get("description") or object_fields(schema)):
            warnings.append(f"{o['name']}: parameter '{raw_name}' has no description")
            desc = f"{raw_name.replace('_', ' ')} (describe this parameter)"
        typ = py_type(schema)
        typed = typed_dict(o["name"], raw_name, schema)
        if typed:
            typ, class_src = typed
            classes.append(class_src)
            desc = desc or schema.get("description") or f"{raw_name.replace('_', ' ').capitalize()} details."
        elif object_fields(schema):
            desc = ((desc or schema.get("description") or f"{raw_name.replace('_', ' ').capitalize()} object").rstrip(".") + ". " + object_fields(schema)).strip()
            schema = {k: v for k, v in schema.items() if k != "description"}
        ann = f"Annotated[{typ}, Field({field_args(schema, desc)})]"
        if required:
            args.append((0, f"    {ident}: {ann},"))
        else:
            args.append((1, f"    {ident}: Annotated[{typ} | None, Field({field_args(schema, desc)})] = None,"))
        target[raw_name] = ident

    for p in o["params"]:
        where = p.get("in")
        if where not in ("path", "query"):
            if where == "header":
                warnings.append(f"{o['name']}: header parameter '{p.get('name')}' skipped (set fixed headers in api.py)")
            continue
        schema = p.get("schema") or {}
        add(p["name"], schema, p.get("description", ""), where == "path" or bool(p.get("required")),
            path_map if where == "path" else query_map)

    body_whole = None
    if o["body"]:
        content = (o["body"].get("content") or {})
        schema = (content.get("application/json") or next(iter(content.values()), {})).get("schema") or {}
        props = schema.get("properties") if schema.get("type", "object") == "object" else None
        if props:
            required = set(schema.get("required") or [])
            for pname, pschema in props.items():
                if pschema.get("readOnly"):
                    continue
                add(pname, pschema, pschema.get("description", ""), pname in required, body_map)
        else:
            ident = "body"
            used.add(ident)
            desc = o["body"].get("description") or schema.get("description") or "Request body as a JSON object."
            args.append((0 if o["body"].get("required") else 1,
                         f"    body: Annotated[dict, Field(description={desc!r})]" + ("," if o["body"].get("required") else " = None,")))
            body_whole = ident

    if o["kind"] == "destructive":
        args.append((2, "    confirm: Annotated[bool, Field(description=\"Must be true to run. Only set it after the user has explicitly approved this exact action.\")] = False,"))

    args.sort(key=lambda a: a[0])
    title = o["summary"].rstrip(".") or o["name"].replace("_", " ").capitalize()
    desc = o["summary"] if o["summary"] else ""
    if o["description"] and o["description"] != o["summary"]:
        desc = (desc + ("\n\n" if desc else "") + o["description"]).strip()
    if len(desc) < 20:
        warnings.append(f"{o['name']}: description is missing or very short; write a better one")
        desc = (desc + " " if desc else "") + f"Calls {o['method']} {o['path']}. (Describe what this does, when to use it, and what it returns.)"
    if o["kind"] == "destructive":
        desc += "\n\nThis permanently changes or deletes data. Ask the user for approval first, then call with confirm=true."
    elif o["kind"] == "write":
        desc += "\n\nThis changes data in the system."

    ann = {
        "read": "read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=True",
        "write": f"read_only_hint=False, destructive_hint=False, idempotent_hint={o['method'] == 'PUT'}, open_world_hint=True",
        "destructive": "read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True",
    }[o["kind"]]

    def mapping(m: dict) -> str:
        return "{" + ", ".join(f"{k!r}: {v}" for k, v in m.items()) + "}" if m else "None"

    lines = [
        "@server.tool(",
        f"    name={o['name']!r},",
        f"    title={title!r},",
        f"    description={desc!r},",
        f"    annotations=ToolAnnotations({ann}),",
        ")",
        f"async def {o['name']}(",
        *[a[1] for a in args],
        ") -> str:",
    ]
    if o["kind"] == "destructive":
        lines += [
            "    if not confirm:",
            f"        return needs_confirmation({(title + ' (' + o['method'] + ' ' + o['path'] + ')')!r})",
        ]
    body_expr = body_whole if body_whole else mapping(body_map) if body_map else "None"
    lines += [
        f"    return await api.request(",
        f"        {o['method']!r}, {o['path']!r},",
        f"        path_params={mapping(path_map)},",
        f"        query={mapping(query_map)},",
        f"        body={body_expr},",
        "    )",
    ]
    code = "\n".join(lines)
    if classes:
        code = "\n\n\n".join(classes) + "\n\n\n" + code
    return code, warnings


# ---------------------------------------------------------------- output
def render(template: str, values: dict) -> str:
    text = open(os.path.join(TEMPLATES, template), encoding="utf-8").read()
    for k, v in values.items():
        text = text.replace(k, v)
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--plan", action="store_true", help="only list operations and their classification")
    ap.add_argument("--out")
    ap.add_argument("--name", help="short name, e.g. 'acme-crm' (becomes acme_crm_mcp)")
    ap.add_argument("--auth", default="bearer")
    ap.add_argument("--base-url")
    ap.add_argument("--read-only", action="store_true")
    ap.add_argument("--include", default="")
    ap.add_argument("--exclude", default="")
    ap.add_argument("--destructive", default="")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    if not re.fullmatch(r"bearer|basic|none|(header|query):[A-Za-z0-9_\-]+", a.auth):
        fail("--auth must be bearer, basic, none, header:NAME or query:NAME")
    spec = load_spec(a.spec)
    split = lambda s: {x.strip() for x in s.split(",") if x.strip()}
    include, exclude, destructive = split(a.include), split(a.exclude), split(a.destructive)
    ops = operations(spec, {snake(x) for x in destructive} | destructive)
    if not ops:
        fail("the spec has no operations under `paths`")

    def chosen(o):
        keys = {o["name"], o["op_id"], snake(o["op_id"])}
        if include and not keys & (include | {snake(x) for x in include}):
            return False
        if keys & (exclude | {snake(x) for x in exclude}):
            return False
        return not (a.read_only and o["kind"] != "read")

    selected = [o for o in ops if chosen(o)]

    if a.plan:
        title = (spec.get("info") or {}).get("title", "API")
        print(f"{title}: {len(ops)} operations\n")
        print(f"{'':2}{'tool':32} {'class':12} {'method':7} path")
        for o in ops:
            mark = "*" if o in selected else " "
            print(f"{mark} {o['name'][:32]:32} {o['kind']:12} {o['method']:7} {o['path']}")
        print(f"\n* = would be generated with the current options ({len(selected)} tools).")
        if len(selected) > 30:
            print("Warning: more than 30 tools. Agents choose tools less reliably; consider --include or --read-only.")
        return

    if not a.out or not a.name:
        fail("--out and --name are required (or use --plan)")
    if not selected:
        fail("no operations selected (check --include/--exclude/--read-only)")
    name = snake(a.name).replace("_", "-")
    pkg = snake(a.name) + "_mcp"
    prefix = snake(a.name).upper()
    servers = spec.get("servers") or []
    base_url = a.base_url or (servers[0].get("url", "") if servers and isinstance(servers[0], dict) else "")
    if base_url.startswith("/") or "{" in base_url:
        print(f"note: spec server URL {base_url!r} is relative or templated; set {prefix}_BASE_URL when running.")
        base_url = ""

    out = os.path.abspath(a.out)
    if os.path.exists(out):
        if not a.force:
            fail(f"{out} already exists (use --force to replace it)")
        shutil.rmtree(out)
    src = os.path.join(out, "src", pkg)
    os.makedirs(src)
    os.makedirs(os.path.join(out, "tests"))

    info = spec.get("info") or {}
    api_title = info.get("title", name)
    rename = {o["op_id"]: o["name"] for o in ops if o["op_id"] != o["name"]}
    def fix_refs(text: str) -> str:
        for op_id, tname in rename.items():
            text = re.sub(rf"\b{re.escape(op_id)}\b", tname, text)
        return text
    for o in selected:
        o["summary"], o["description"] = fix_refs(o["summary"]), fix_refs(o["description"])
        for p in o["params"]:
            if p.get("description"):
                p["description"] = fix_refs(p["description"])
    tools_src, warnings = [], []
    for o in selected:
        code, warns = build_tool(o)
        tools_src.append(fix_refs(code))
        warnings += warns
    api_label = api_title if api_title.lower().endswith("api") else f"{api_title} API"
    instructions = f"Tools for the {api_label}. Read tools are safe to call. Tools marked destructive need the user's approval and confirm=true."

    server_py = textwrap.dedent(f'''\
        """MCP server for {api_title}. Generated by mcp-server-scaffolder; edit freely.

        Review every tool description: it is what the agent reads to decide what to call.
        """
        from __future__ import annotations

        import logging
        import sys
        from typing import Annotated, Literal  # noqa: F401  (Literal used by enum parameters)\n\n        from typing_extensions import NotRequired, TypedDict  # noqa: F401

        from mcp.server.mcpserver import MCPServer
        from mcp.types import ToolAnnotations
        from pydantic import Field

        from . import api

        server = MCPServer(
            {name!r},
            instructions={instructions!r},
        )


        def needs_confirmation(action: str) -> str:
            return (
                f"Not done yet: {{action}} changes or deletes data. Ask the user to approve this exact action, "
                "then call this tool again with confirm=true."
            )


    ''') + "\n\n\n".join(tools_src) + textwrap.dedent('''


        def main() -> None:
            # Logs go to stderr: in a stdio server, stdout carries the MCP protocol.
            logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
            server.run()


        if __name__ == "__main__":
            main()
    ''')
    open(os.path.join(src, "server.py"), "w", encoding="utf-8").write(server_py)
    open(os.path.join(src, "__init__.py"), "w").write("")
    open(os.path.join(src, "__main__.py"), "w").write("from .server import main\n\nmain()\n")

    auth_label = {"bearer": "sent as 'Authorization: Bearer <key>'", "basic": "'username:password' for basic auth",
                  "none": "not used"}.get(a.auth, f"sent as {a.auth.replace(':', ' ')}")
    values = {"__PKG__": pkg, "__PREFIX__": prefix, "__DEFAULT_BASE_URL__": base_url, "__AUTH__": a.auth,
              "__AUTH_LABEL__": auth_label}
    open(os.path.join(src, "api.py"), "w", encoding="utf-8").write(render("api.py", values))
    open(os.path.join(out, "tests", "test_server.py"), "w", encoding="utf-8").write(render("test_server.py", values))

    rows = "\n".join(f"| `{o['name']}` | {o['kind']} | `{o['method']} {o['path']}` |" for o in selected)
    readme_values = {**values, "__NAME__": name, "__TITLE__": api_title, "__TOOLS__": rows,
                     "__AUTH_ENV__": "" if a.auth == "none" else f'"{prefix}_API_KEY": "your-key-here", '}
    open(os.path.join(out, "README.md"), "w", encoding="utf-8").write(render("README.md", readme_values))
    open(os.path.join(out, "pyproject.toml"), "w").write(render("pyproject.toml", readme_values))
    env = [f"{prefix}_BASE_URL={base_url}"]
    if a.auth != "none":
        env.append(f"{prefix}_API_KEY=replace-me")
    open(os.path.join(out, ".env.example"), "w").write("\n".join(env) + "\n")
    open(os.path.join(out, ".gitignore"), "w").write(".env\n.venv/\n__pycache__/\n*.egg-info/\n.pytest_cache/\n")

    counts = {k: sum(o["kind"] == k for o in selected) for k in ("read", "write", "destructive")}
    print(f"Generated {len(selected)} tools -> {out}")
    print(f"  read: {counts['read']}   write: {counts['write']}   destructive (need confirm): {counts['destructive']}")
    print(f"  package: {pkg}   env prefix: {prefix}_   auth: {a.auth}")
    if warnings:
        print("\nImprove these in server.py (agents rely on descriptions):")
        for w in warnings:
            print(f"  - {w}")
    print("\nNext:")
    print(f"  cd {out} && python -m venv .venv && . .venv/bin/activate && pip install -e '.[dev]' && pytest -q")
    print(f"  python {os.path.join(HERE, 'lint_tools.py')} -- python -m {pkg}")


if __name__ == "__main__":
    main()
