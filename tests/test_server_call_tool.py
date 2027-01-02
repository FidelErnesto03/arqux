"""Regression test for issue 2026-10-01 (arqux serve / call_tool).

Two defects on the transport layer:

1. call_tool rejected tool names forwarded with the server prefix
   (e.g. ``arqux_project_status``) because handlers are registered under
   the safe dotted→underscore name only.
2. The NOT_FOUND branch built ``TextContent(text=CortexOUT(...))`` without
   ``.to_text()`` — the client received an illegible Pydantic error
   ("Input should be a valid string") instead of the real NOT_FOUND
   message.

Fix: call_tool normalizes the prefix before lookup and the NOT_FOUND
branch serializes via ``.to_text()``.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

pytest.importorskip("mcp")

import arqux.server as server_mod  # noqa: E402
from arqux.constants import OUT_ERROR, PRODUCT_NAME  # noqa: E402
from arqux.handlers import HandlerSpec  # noqa: E402
from arqux.server import build_server  # noqa: E402


def _extract_call_tool(server: Any) -> Any:
    from mcp.types import CallToolRequest

    handler = server.request_handlers[CallToolRequest]
    return handler


def _content(result: Any) -> list[Any]:
    """Unwrap the lowlevel ServerResult → CallToolResult → content blocks."""
    content = getattr(result, "content", None)
    if content is None and hasattr(result, "root"):
        content = result.root.content
    return content


def _make_request(name: str, arguments: dict[str, Any] | None = None) -> Any:
    from mcp.types import CallToolRequest, CallToolRequestParams

    return CallToolRequest(
        method="tools/call",
        params=CallToolRequestParams(name=name, arguments=arguments or {}),
    )


@pytest.fixture()
def fake_registry(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Single no-op handler registered as 'test.echo' (safe name: test_echo)."""

    def echo(ctx: Any = None, **kwargs: Any) -> str:
        return "OK test.echo"

    spec = HandlerSpec(
        name="test.echo",
        fn=echo,
        description="echo handler",
        input_schema={"type": "object", "properties": {}},
    )
    monkeypatch.setattr(server_mod, "REGISTRY", {"test.echo": spec})
    return server_mod.REGISTRY


@pytest.mark.asyncio()
async def test_call_tool_accepts_prefixed_name(fake_registry: dict[str, Any]) -> None:
    """A tool name with the server prefix ('arqux_test_echo') must resolve."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(_make_request(f"{PRODUCT_NAME}_test_echo"))
    content = _content(result)
    assert content and len(content) == 1
    text = content[0].text
    assert isinstance(text, str)
    assert "OK test.echo" in text


@pytest.mark.asyncio()
async def test_call_tool_accepts_plain_name(fake_registry: dict[str, Any]) -> None:
    """The plain safe name still works (no normalization side effects)."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(_make_request("test_echo"))
    assert "OK test.echo" in _content(result)[0].text


@pytest.mark.asyncio()
async def test_call_tool_not_found_is_plain_text(fake_registry: dict[str, Any]) -> None:
    """NOT_FOUND must return a readable string, not a Pydantic dump."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(_make_request(f"{PRODUCT_NAME}_definitely_missing"))
    content = _content(result)
    assert content and len(content) == 1
    text = content[0].text
    assert isinstance(text, str)
    assert OUT_ERROR in text
    assert "NOT_FOUND" in text
    assert "definitely_missing" in text


# ---------------------------------------------------------------------------
# Compact INVALID_ARGS (issue 2026-11-02)
#
# The SDK's validate_input=True rejected schema violations with an isError
# result; MCP clients respond by re-dumping the entire tool catalog (thousands
# of tokens, critical at tier LITE). call_tool now validates itself and
# answers with a compact plain-text INVALID_ARGS naming field + expected.
# ---------------------------------------------------------------------------


@pytest.fixture()
def schema_registry(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Handler with an enum + a required param + a typed param."""

    def picky(
        ctx: Any = None,
        status: str = "open",
        limit: int = 10,
        mode: str = "a",
    ) -> str:
        return f"OK picky status={status} limit={limit} mode={mode}"

    spec = HandlerSpec(
        name="test.picky",
        fn=picky,
        description="picky handler",
        input_schema={
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["open", "closed"]},
                "limit": {"type": "integer"},
                "mode": {"type": "string"},
            },
            "required": ["status"],
        },
    )
    monkeypatch.setattr(server_mod, "REGISTRY", {"test.picky": spec})
    return server_mod.REGISTRY


@pytest.mark.asyncio()
async def test_schema_enum_error_is_compact(schema_registry: dict[str, Any]) -> None:
    """Bad enum value → compact INVALID_ARGS with valid values + example."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(
        _make_request("test_picky", {"status": "bogus", "limit": 5})
    )
    content = _content(result)
    assert content and len(content) == 1
    text = content[0].text
    assert "INVALID_ARGS" in text
    assert "test.picky" in text
    assert "status" in text
    assert "open" in text and "closed" in text
    # No isError flag — plain text content only.
    assert getattr(result, "isError", False) in (False, None)


@pytest.mark.asyncio()
async def test_schema_type_error_is_compact(schema_registry: dict[str, Any]) -> None:
    """Wrong JSON type → compact INVALID_ARGS naming expected type."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(
        _make_request("test_picky", {"status": "open", "limit": "five"})
    )
    text = _content(result)[0].text
    assert "INVALID_ARGS" in text
    assert "limit" in text
    assert "integer" in text


@pytest.mark.asyncio()
async def test_schema_missing_required_is_compact(schema_registry: dict[str, Any]) -> None:
    """Missing required param → compact INVALID_ARGS."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(_make_request("test_picky", {"limit": 3}))
    text = _content(result)[0].text
    assert "INVALID_ARGS" in text
    assert "status" in text


@pytest.mark.asyncio()
async def test_valid_call_still_dispatches(schema_registry: dict[str, Any]) -> None:
    """A schema-valid call reaches the handler unchanged."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(
        _make_request("test_picky", {"status": "closed", "limit": 2, "mode": "b"})
    )
    text = _content(result)[0].text
    assert "OK picky status=closed limit=2 mode=b" in text


# ---------------------------------------------------------------------------
# Numeric coercion (REQ-004, issue 2026-11-22)
#
# MCP clients serialize ``integer``/``number`` params as strings (e.g.
# handler.list(limit="200")), which jsonschema rejects even though the
# handler coerces internally. call_tool now coerces numeric strings (and
# integral floats) to the declared type before validating; non-numeric
# strings still fail with the compact INVALID_ARGS.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio()
async def test_numeric_string_limit_is_coerced(schema_registry: dict[str, Any]) -> None:
    """limit='200' is coerced to int and reaches the handler."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(
        _make_request("test_picky", {"status": "open", "limit": "200"})
    )
    text = _content(result)[0].text
    assert "OK picky status=open limit=200 mode=a" in text


@pytest.mark.asyncio()
async def test_non_numeric_string_still_invalid(schema_registry: dict[str, Any]) -> None:
    """limit='five' must NOT be coerced — compact INVALID_ARGS stands."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(
        _make_request("test_picky", {"status": "open", "limit": "five"})
    )
    text = _content(result)[0].text
    assert "INVALID_ARGS" in text
    assert "limit" in text
    assert "integer" in text


@pytest.mark.asyncio()
async def test_integral_float_is_coerced_to_int(schema_registry: dict[str, Any]) -> None:
    """limit=200.0 (integral float) is coerced to int 200."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(
        _make_request("test_picky", {"status": "open", "limit": 200.0})
    )
    text = _content(result)[0].text
    assert "limit=200" in text


def test_coercion_is_type_driven_and_nested() -> None:
    """Direct unit checks: number type, nested properties, strict rejection."""
    from arqux.server import _coerce_numeric_argument

    schema_number = {"type": "number"}
    assert _coerce_numeric_argument(schema_number, "1.5") == 1.5
    assert _coerce_numeric_argument(schema_number, "2") == 2.0
    assert _coerce_numeric_argument(schema_number, "abc") == "abc"

    schema_nested = {
        "type": "object",
        "properties": {
            "opts": {
                "type": "object",
                "properties": {"limit": {"type": "integer"}},
            }
        },
    }
    args: dict[str, Any] = {"opts": {"limit": "50"}}
    coerced = _coerce_numeric_argument(schema_nested, args)
    assert coerced["opts"]["limit"] == 50

    # Bool is not a numeric string and must pass through untouched.
    assert _coerce_numeric_argument({"type": "integer"}, True) is True


@pytest.mark.asyncio()
async def test_unknown_param_error_includes_contract_and_hint(
    schema_registry: dict[str, Any],
) -> None:
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(
        _make_request("test_picky", {"status": "open", "bogus": 1})
    )
    text = _content(result)[0].text
    assert "code=INVALID_ARGS" in text
    assert "bogus" in text
    assert "expected=" in text
    assert "expected_contract=" in text
    assert "hint=handler.how_to(name='test.picky')" in text
    assert len(text) < 1500


@pytest.mark.asyncio()
async def test_schema_errors_include_contract_fields(
    schema_registry: dict[str, Any],
) -> None:
    server = build_server()
    call_tool = _extract_call_tool(server)

    enum_text = _content(
        await call_tool(_make_request("test_picky", {"status": "bogus", "limit": 5}))
    )[0].text
    assert "enum=" in enum_text
    assert "type=string" in enum_text
    assert "required=true" in enum_text
    assert "description=" in enum_text
    assert "hint=handler.how_to(name='test.picky')" in enum_text

    type_text = _content(
        await call_tool(_make_request("test_picky", {"status": "open", "limit": "five"}))
    )[0].text
    assert "type=integer" in type_text
    assert "required=false" in type_text
    assert "description=" in type_text
    assert "hint=handler.how_to(name='test.picky')" in type_text

    required_text = _content(
        await call_tool(_make_request("test_picky", {"limit": 3}))
    )[0].text
    assert "field=status" in required_text
    assert "required=true" in required_text
    assert "missing=['status']" in required_text
    assert "description=" in required_text


@pytest.mark.asyncio()
async def test_invalid_args_output_is_bounded_with_long_descriptions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def huge(ctx: Any = None, alpha: str = "a") -> str:
        return "OK"

    spec = HandlerSpec(
        name="test.huge",
        fn=huge,
        description="huge handler",
        input_schema={
            "type": "object",
            "properties": {
                "alpha": {
                    "type": "string",
                    "description": "X" * 5000,
                }
            },
        },
    )
    monkeypatch.setattr(server_mod, "REGISTRY", {"test.huge": spec})
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(_make_request("test_huge", {"alpha": "a", "nope": 1}))
    text = _content(result)[0].text
    assert "code=INVALID_ARGS" in text
    assert "expected_contract=" in text
    assert len(text) < 2000


def test_nested_required_error_keeps_nested_field_description() -> None:
    jsonschema = pytest.importorskip("jsonschema")

    schema = {
        "type": "object",
        "properties": {
            "opts": {
                "type": "object",
                "required": ["need"],
                "properties": {
                    "need": {"type": "string", "description": "nested need"}
                },
            }
        },
    }
    with pytest.raises(jsonschema.ValidationError) as excinfo:
        jsonschema.validate({"opts": {}}, schema)
    text = server_mod._schema_invalid_args("test.op", excinfo.value, schema)
    assert "INVALID_ARGS" in text
    assert "field=opts.need" in text
    assert 'description="nested need"' in text


# ---------------------------------------------------------------------------
# expected_contract is bounded, parseable JSON (BLP-012)
#
# The contract used to be serialized and then hard-clipped at 800 chars, so a
# long schema emitted half a JSON token. It is now built as a compact dict,
# pruned by content (descriptions, then optional properties) and serialized
# once with `separators=(",", ":")`, so the token between ` expected_contract=`
# and ` hint=` always parses with json.loads.
# ---------------------------------------------------------------------------


def _extract_expected_contract(text: str) -> tuple[str, Any]:
    """Slice the contract token between ' expected_contract=' and ' hint='."""
    _, sep, rest = text.partition(" expected_contract=")
    assert sep, f"expected_contract= missing from: {text[:200]!r}"
    token, hint_sep, _tail = rest.partition(" hint=")
    assert hint_sep, f"hint= must follow the contract token: {rest[:200]!r}"
    return token, json.loads(token)


@pytest.fixture()
def bulky_registry(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Handler whose schema has huge descriptions, an enum and a nested object."""

    def bulky(
        ctx: Any = None,
        status: str = "open",
        limit: int = 10,
        mode: str = "a",
        opts: dict[str, Any] | None = None,
    ) -> str:
        return f"OK bulky status={status}"

    spec = HandlerSpec(
        name="test.bulky",
        fn=bulky,
        description="bulky handler",
        input_schema={
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["open", "closed"], "description": "S" * 4000},
                "limit": {"type": "integer", "description": "L" * 4000},
                "mode": {"type": "string", "description": "M" * 4000},
                "opts": {
                    "type": "object",
                    "description": "O" * 4000,
                    "properties": {"nested": {"type": "string", "description": "N" * 4000}},
                },
            },
            "required": ["status"],
        },
    )
    monkeypatch.setattr(server_mod, "REGISTRY", {"test.bulky": spec})
    return server_mod.REGISTRY


@pytest.mark.asyncio()
async def test_expected_contract_is_valid_json_with_huge_descriptions(
    bulky_registry: dict[str, Any],
) -> None:
    """CA-01/CA-02: unknown param on a huge schema -> parseable bounded contract."""
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(_make_request("test_bulky", {"status": "open", "bogus": 1}))
    text = _content(result)[0].text

    token, contract = _extract_expected_contract(text)
    assert len(token) <= server_mod._error_cap("server.max_error_contract") == 800
    assert len(text) < 2000
    assert text.endswith("hint=handler.how_to(name='test.bulky')")
    assert "unknown=" in text and "expected=" in text

    assert contract["required"] == ["status"]
    status_info = contract["properties"]["status"]
    assert status_info["type"] == "string"
    assert status_info["required"] is True
    assert status_info["enum"] == ["open", "closed"]
    for info in contract["properties"].values():
        if "description" in info:
            assert len(info["description"]) <= server_mod._error_cap("server.max_error_description") == 60
            assert info["description"].endswith("...")


@pytest.mark.asyncio()
async def test_expected_contract_is_valid_json_on_signature_typeerror(
    bulky_registry: dict[str, Any],
) -> None:
    """CA-01: the TypeError branch emits the same parseable bounded contract."""
    def exploding(ctx: Any = None, x: int = 1) -> str:
        raise TypeError("bad signature in handler")

    spec = HandlerSpec(
        name="test.exploding",
        fn=exploding,
        description="exploding handler",
        input_schema={
            "type": "object",
            "properties": {"x": {"type": "integer", "description": "X" * 4000}},
        },
    )
    server_mod.REGISTRY["test.exploding"] = spec
    server = build_server()
    call_tool = _extract_call_tool(server)
    result = await call_tool(_make_request("test_exploding", {"x": 1}))
    text = _content(result)[0].text

    assert "INVALID_ARGS" in text
    token, contract = _extract_expected_contract(text)
    assert len(token) <= server_mod._error_cap("server.max_error_contract")
    assert len(text) < 2000
    assert contract["properties"]["x"]["type"] == "integer"


def test_expected_contract_survives_pathological_schemas() -> None:
    """R-03: 60 huge props and long required enums still fit in valid JSON."""
    properties: dict[str, Any] = {}
    required: list[str] = []
    for index in range(60):
        name = f"param_{index:02d}"
        properties[name] = {
            "type": "string",
            "description": "D" * 5000,
            "enum": [f"v{j}" for j in range(200)],
        }
        if index < 10:
            required.append(name)
    schema = {"type": "object", "properties": properties, "required": required}

    encoded = server_mod._schema_param_contract(schema)
    assert len(encoded) <= server_mod._error_cap("server.max_error_contract") == 800
    contract = json.loads(encoded)
    assert contract["required"]
    assert isinstance(contract["properties"], dict)

    # A tighter budget prunes further but stays parseable and bounded.
    tight = server_mod._contract_dict(schema, 200)
    assert len(json.dumps(tight, ensure_ascii=False, separators=(",", ":"))) <= 200
    assert isinstance(json.loads(json.dumps(tight)), dict)


def test_expected_contract_prunes_descriptions_before_properties() -> None:
    """CA-02: content pruning order keeps required/type/enum and shrinks text."""
    schema = {
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "enum": ["open", "closed"],
                "description": "S" * 5000,
            },
            "limit": {"type": "integer", "description": "L" * 5000},
        },
        "required": ["status"],
    }
    contract = server_mod._contract_dict(schema)
    encoded = json.dumps(contract, ensure_ascii=False, separators=(",", ":"))
    assert len(encoded) <= server_mod._error_cap("server.max_error_contract")
    assert contract["properties"]["status"]["type"] == "string"
    assert contract["properties"]["status"]["enum"] == ["open", "closed"]
    assert contract["properties"]["status"]["required"] is True
    assert contract["properties"]["status"]["description"].endswith("...")
    assert len(contract["properties"]["status"]["description"]) <= 60


def test_expected_contract_handles_nested_schema() -> None:
    """CA-01: a deeply nested schema still yields valid JSON under the cap."""
    nested: dict[str, Any] = {"type": "string", "description": "N" * 5000}
    for index in range(12):
        nested = {
            "type": "object",
            "description": f"level-{index} " + "Z" * 5000,
            "properties": {f"field_{index}": nested},
        }
    schema = {
        "type": "object",
        "properties": {"opts": nested, "flag": {"type": "boolean"}},
        "required": ["opts"],
    }

    encoded = server_mod._schema_param_contract(schema)
    assert len(encoded) <= server_mod._error_cap("server.max_error_contract")
    contract = json.loads(encoded)
    assert contract["required"] == ["opts"]
    assert contract["properties"]["opts"]["type"] == "object"
    assert "field_0" not in json.dumps(contract)  # nested bodies are not dumped


def test_schema_param_contract_uses_compact_separators() -> None:
    """CA-02: the token is compact JSON (no space after ',' or ':')."""
    schema = {
        "type": "object",
        "properties": {
            "status": {"type": "string", "enum": ["open", "closed"]},
            "plain": {"type": "string"},
        },
        "required": ["status"],
    }
    encoded = server_mod._schema_param_contract(schema)
    assert '"type":"' in encoded
    assert '", "' not in encoded and '": ' not in encoded
    assert " " not in encoded
    assert json.loads(encoded)["properties"]["plain"]["required"] is False
