"""MCP stdio surface for the remote read catalog (BLP-003 / ADR-005).

A factory instance per destination: ``serve_stdio`` binds exactly one
``Destination`` and exposes only the tools the link's capabilities
intersect — never the local 141-handler registry. Every call re-validates
the tool name, the schema-shaped arguments and the bound execution key
inside ``ReadPort.read``; failures surface as honest ``isError=true``
results, never tracebacks and never silent fallbacks.

The local portal autostart is not involved: this server is its own stdio
process and owns no workspace state.
"""

from __future__ import annotations

import asyncio
import tempfile
from typing import Any

from .catalog import READ
from .port import ReadPort, StdioTransport
from .target import Destination
from .views import Fault, remote_error

SERVER_NAME = "arqux-remote"
TOOL_PREFIX = "remote_"


def _tool_schema(operation: str) -> dict[str, Any]:
    """Input schema for one remote tool — closed, identifier-shaped."""
    fields = [] if operation == "context" else ["cycle", "blueprint", "task"]
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            k: {"type": "string", "pattern": r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$"}
            for k in fields
        },
        "required": fields,
    }


def build_tools(port: ReadPort):
    """The ephemeral tool table: known reads ∩ granted capabilities."""
    from mcp.types import Tool

    tools = {}
    for op, capability in READ.items():
        if capability not in port.capabilities:
            continue
        name = TOOL_PREFIX + op
        tools[name] = Tool(
            name=name,
            description=f"Read a partial remote {op} view (source=remote, partial=true).",
            inputSchema=_tool_schema(op),
        )
    return tools


def canonical_tool(name: str, tools: dict) -> str | None:
    """Resolve exactly one canonical operation per tool name, else None.

    Accepts the ``remote_x`` and ``remote.x`` spellings — same revalidation
    either way; unknown names and out-of-catalog ops refuse with None.
    """
    for alias in (name, name.replace(".", "_")):
        if alias in tools:
            return alias[len(TOOL_PREFIX):]
    return None


async def _serve(port: ReadPort) -> None:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import CallToolResult, TextContent

    server = Server(SERVER_NAME)
    tools = build_tools(port)
    lock = asyncio.Lock()

    @server.list_tools()
    async def list_tools():
        return list(tools.values())

    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict | None):
        async with lock:
            op = canonical_tool(name, tools)
            if op is None:
                out = remote_error("CAPABILITY_UNAVAILABLE")
            else:
                try:
                    out = port.read(op, dict(arguments or {}))
                except Fault as exc:
                    out = remote_error(exc.args[0])
            return CallToolResult(
                content=[TextContent(type="text", text=out.to_text())],
                isError=out.profile == "OUT-ERROR",
            )

    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def serve_stdio(destination: Destination, argv: list[str]) -> None:
    """Bind one destination and serve its read catalog on stdio (blocking)."""
    from ..execution import authoritative_execution_key, bind_execution_key, mint_execution_key

    if authoritative_execution_key() is None:
        bind_execution_key(mint_execution_key("mcp-remote"))
    transport = StdioTransport(argv, cwd=tempfile.mkdtemp(prefix="arqux-remote-mcp-"))
    port = None
    try:
        port = ReadPort(destination, transport.exchange)
        asyncio.run(_serve(port))
    finally:
        try:
            if port is not None and not port.closed:
                port.close()
        finally:
            transport.close()
