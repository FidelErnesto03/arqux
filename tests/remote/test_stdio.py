"""StdioTransport against a real subprocess double (fake connector).

Exercises the wire itself — UTF-8 JSONL, request validation, reply
limits and termination — without any private material.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from arqux.execution import bind_execution_key, reset_execution_key
from arqux.remote import Destination, ReadPort
from arqux.remote.catalog import valid_request
from arqux.remote.port import StdioTransport
from arqux.remote.views import Fault

from .doubles import TARGET

FAKE = str(Path(__file__).with_name("fake_connector.py"))


@pytest.fixture()
def execution_key():
    token = bind_execution_key("remote-stdio-test")
    yield
    reset_execution_key(token)


def spawn():
    return StdioTransport([sys.executable, "-I", FAKE])


def test_full_session_over_stdio(execution_key):
    transport = spawn()
    try:
        port = ReadPort(Destination(**TARGET), transport.exchange)
        assert port.capabilities == frozenset({"context.read", "work.task.read"})
        out = port.read("context", {})
        assert "source=remote" in out.to_text()
        out = port.read("task", {"cycle": "C-01", "blueprint": "BLP-001", "task": "T-1.1"})
        assert "view=task" in out.to_text()
        assert "OUT-WORK" in port.close().to_text()
    finally:
        transport.close()


def test_invalid_request_refused_before_the_wire(execution_key):
    transport = spawn()
    try:
        with pytest.raises(Fault, match="INVALID_ARGUMENT"):
            transport.exchange({"op": "invoke", "args": {}})
        assert not valid_request({"op": "rm", "x": 1})
        assert valid_request({"op": "context"})
    finally:
        transport.close()


def test_transport_close_is_idempotent(execution_key):
    transport = spawn()
    transport.close()
    transport.close()
