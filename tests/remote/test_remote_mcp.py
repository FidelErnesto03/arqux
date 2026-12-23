"""Remote MCP surface — ephemeral catalog, honest errors, one destination.

Two levels: the tool-table factory over an in-memory port, and a full
end-to-end exchange with a real MCP client against `arqux remote serve`
running the fake connector — all fictitious data, no private material.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from arqux.execution import bind_execution_key, reset_execution_key
from arqux.remote import Destination, ReadPort
from arqux.remote.mcp import build_tools, canonical_tool

from .doubles import BINDING, TARGET, scripted_exchange

FAKE = str(Path(__file__).with_name("fake_connector.py"))


@pytest.fixture()
def execution_key():
    token = bind_execution_key("remote-mcp-test")
    yield
    reset_execution_key(token)


def make_port(exchange):
    return ReadPort(Destination(**TARGET), exchange)


def test_tool_table_is_capability_gated(execution_key):
    exchange = scripted_exchange()
    exchange.table["bind"] = {**BINDING, "capabilities": ["context.read"]}
    tools = build_tools(make_port(exchange))
    assert set(tools) == {"remote_context"}
    assert canonical_tool("remote_context", tools) == "context"
    assert canonical_tool("remote.context", tools) == "context"
    assert canonical_tool("remote_task", tools) is None
    assert canonical_tool("context.read", tools) is None
    assert canonical_tool("workspace_status", tools) is None


def test_no_local_handler_names_as_remote_tools(execution_key):
    tools = build_tools(make_port(scripted_exchange()))
    for local in ("context.full", "cortex.checkpoint", "session.handoff",
                  "context_full", "cortex_checkpoint", "session_handoff"):
        assert canonical_tool(local, tools) is None


def test_per_call_revalidation_no_cached_permit(execution_key):
    port = make_port(scripted_exchange())
    build_tools(port)
    assert "context.read" in port.capabilities
    assert "source=remote" in port.read("context", {}).to_text()
    # Revocation mid-session: the very next call re-validates — no cache.
    port.capabilities = frozenset()
    assert "CAPABILITY_UNAVAILABLE" in port.read("context", {}).to_text()


def test_tool_schemas_are_closed(execution_key):
    tools = build_tools(make_port(scripted_exchange()))
    for tool in tools.values():
        schema = tool.inputSchema
        assert schema["additionalProperties"] is False
        assert all(
            p.get("type") == "string" and "pattern" in p
            for p in schema["properties"].values()
        )


def test_local_registry_never_hosts_remote_tools():
    from arqux.handlers import REGISTRY

    assert len(REGISTRY) == 145
    assert not any(n.startswith(("remote_", "remote.")) for n in REGISTRY)


@pytest.mark.asyncio()
async def test_serve_end_to_end(execution_key, tmp_path):
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    registry = tmp_path / "remote.json"
    registry.write_text(
        json.dumps({
            "demo": {
                "server": "A",
                "person": "Ana",
                "connector": [sys.executable, "-I", FAKE],
            }
        }),
        encoding="utf-8",
    )
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m", "arqux", "remote", "serve",
            "--profile", "demo", "--space", "E1", "--project", "P1", "--agent", "Alfred",
        ],
        env={
            "ARQUX_REMOTE_PROFILES": str(registry),
            "PYTHONPATH": str(Path(__file__).resolve().parents[2] / "src"),
        },
    )
    async with (
        stdio_client(params) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        listed = await session.list_tools()
        names = {t.name for t in listed.tools}
        assert names <= {"remote_context", "remote_task"}
        assert "context.read" not in names and "task_read" not in names

        out = await session.call_tool("remote_context", {})
        assert not out.isError
        text = out.content[0].text
        assert "source=remote" in text and "partial=true" in text

        out = await session.call_tool(
            "remote_task", {"cycle": "C-01", "blueprint": "BLP-001", "task": "T-1.1"}
        )
        assert not out.isError
        assert "view=task" in out.content[0].text

        # Denied operations surface as honest errors, never results.
        out = await session.call_tool("remote_context", {"path": "/etc"})
        assert out.isError
        assert "INVALID_ARGUMENT" in out.content[0].text

        # Dotted alias passes the same revalidation.
        out = await session.call_tool("remote.context", {})
        assert not out.isError
        assert "view=context" in out.content[0].text

        out = await session.call_tool("remote_invoke", {})
        assert out.isError
        assert "CAPABILITY_UNAVAILABLE" in out.content[0].text
