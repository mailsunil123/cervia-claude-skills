"""Generated tests: run with `pytest -q`. No real API calls are made (HTTP is mocked)."""
import json

import httpx
import pytest
import respx
from mcp import Client

from __PKG__ import api
from __PKG__.server import server

BASE = "https://api.test.invalid"
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv(f"{api.PREFIX}_BASE_URL", BASE)
    monkeypatch.setenv(f"{api.PREFIX}_API_KEY", "test-key")


def sample(schema, defs=None):
    """A plausible value for a JSON schema property (follows $ref into $defs)."""
    defs = defs or {}
    if "$ref" in schema:
        schema = defs.get(schema["$ref"].split("/")[-1], {})
    if "enum" in schema:
        return schema["enum"][0]
    for option in schema.get("anyOf", []):
        if option.get("type") != "null":
            return sample(option, defs)
    t = schema.get("type")
    if t == "object" and schema.get("properties"):
        props = schema["properties"]
        return {k: sample(props[k], defs) for k in schema.get("required", [])}
    if t == "integer":
        return max(1, schema.get("minimum", 1))
    if t == "number":
        return 1.5
    if t == "boolean":
        return True
    if t == "array":
        return []
    if t == "object":
        return {}
    return "test"


def args_for(tool, **extra):
    props = tool.input_schema.get("properties", {})
    required = tool.input_schema.get("required", [])
    defs = tool.input_schema.get("$defs", {})
    args = {name: sample(props[name], defs) for name in required if name != "confirm"}
    args.update(extra)
    return args


async def tools():
    async with Client(server) as c:
        return (await c.list_tools()).tools


async def test_tools_are_listed_and_described():
    listed = await tools()
    assert listed, "the server exposes no tools"
    for t in listed:
        assert t.description and len(t.description) >= 20, f"{t.name}: description too short"
        assert t.annotations is not None, f"{t.name}: missing annotations"
        for name, prop in t.input_schema.get("properties", {}).items():
            assert prop.get("description"), f"{t.name}.{name}: parameter has no description"


@respx.mock
async def test_read_tools_call_the_api():
    route = respx.route(host="api.test.invalid").mock(return_value=httpx.Response(200, json={"ok": True}))
    async with Client(server) as c:
        for t in (await c.list_tools()).tools:
            if t.annotations and t.annotations.read_only_hint:
                result = await c.call_tool(t.name, args_for(t))
                assert not result.is_error, f"{t.name}: {result.content}"
    if any(t.annotations and t.annotations.read_only_hint for t in await tools()):
        assert route.called
        if api.AUTH == "none":
            return
        sent = route.calls.last.request
        assert sent.headers.get("authorization") or "test-key" in str(sent.url) or any(
            v == "test-key" for v in sent.headers.values()
        ), "credentials were not sent"


@respx.mock
async def test_destructive_tools_need_confirmation():
    route = respx.route(host="api.test.invalid").mock(return_value=httpx.Response(200, json={"ok": True}))
    async with Client(server) as c:
        for t in (await c.list_tools()).tools:
            if t.annotations and t.annotations.destructive_hint:
                assert "confirm" in t.input_schema.get("properties", {}), f"{t.name}: no confirm parameter"
                result = await c.call_tool(t.name, args_for(t))
                text = " ".join(getattr(x, "text", "") for x in result.content)
                assert "confirm" in text.lower(), f"{t.name} ran without confirmation"
    assert not route.called, "a destructive tool called the API without confirm=true"


@respx.mock
async def test_api_errors_become_helpful_messages():
    listed = [t for t in await tools() if t.annotations and t.annotations.read_only_hint]
    if not listed:
        pytest.skip("no read-only tools")
    t = listed[0]
    cases = {401: "credentials", 404: "not found", 429: "rate limit", 500: "internal error"}
    async with Client(server) as c:
        for status, words in cases.items():
            respx.route(host="api.test.invalid").mock(return_value=httpx.Response(status, json={"message": "nope"}))
            result = await c.call_tool(t.name, args_for(t))
            text = " ".join(getattr(x, "text", "") for x in result.content).lower()
            assert result.is_error and words in text, f"{status}: {text}"


async def test_missing_credentials_are_explained(monkeypatch):
    if api.AUTH == "none":
        pytest.skip("API needs no credentials")
    monkeypatch.delenv(f"{api.PREFIX}_API_KEY")
    listed = [t for t in await tools() if t.annotations and t.annotations.read_only_hint]
    if not listed:
        pytest.skip("no read-only tools")
    async with Client(server) as c:
        result = await c.call_tool(listed[0].name, args_for(listed[0]))
    text = " ".join(getattr(x, "text", "") for x in result.content)
    assert result.is_error and f"{api.PREFIX}_API_KEY" in text
