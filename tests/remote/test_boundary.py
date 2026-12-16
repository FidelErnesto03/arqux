"""Negative frontier tests for the public remote read boundary.

Mirrors the verified lab contract with in-memory doubles: person/server
mismatch, capability intersection, undue arguments, execution-key switch,
stale policy, transport loss and invalid output — all with fictitious
data, no private material.
"""

from __future__ import annotations

import pytest

from arqux.execution import bind_execution_key, reset_execution_key
from arqux.remote import Destination, Fault, ReadPort

from .doubles import BINDING, RESPONSES, TARGET, scripted_exchange


@pytest.fixture()
def execution_key():
    token = bind_execution_key("remote-test")
    yield
    reset_execution_key(token)


@pytest.fixture()
def exchange():
    return scripted_exchange()


def open_port(exchange):
    return ReadPort(Destination(**TARGET), exchange)


def test_person_mismatch_closes(execution_key, exchange):
    exchange.table["bind"] = {**BINDING, "person": "Bruno"}
    with pytest.raises(Fault, match="BINDING_CONFLICT"):
        open_port(exchange)


def test_server_mismatch_closes(execution_key, exchange):
    exchange.table["connect"] = {"server": "B", "engine": "double", "versions": ["v1"]}
    with pytest.raises(Fault, match="PROTOCOL_INCOMPATIBLE"):
        open_port(exchange)
    assert [m["op"] for m in exchange.sent] == ["describe", "connect"]


def test_protocol_unknown_closes(execution_key, exchange):
    exchange.table["describe"] = {"profile": "A", "protocol": 2, "trust": "VERIFIED"}
    with pytest.raises(Fault, match="PROTOCOL_INCOMPATIBLE"):
        open_port(exchange)
    assert exchange.sent == [{"op": "describe"}]


def test_capability_intersection(execution_key, exchange):
    exchange.table["bind"] = {**BINDING, "capabilities": ["context.read", "work.task.claim"]}
    port = open_port(exchange)
    assert port.capabilities == frozenset({"context.read"})
    assert "CAPABILITY_UNAVAILABLE" in port.read("task", {}).to_text()
    # The refused op never reached the wire.
    assert len(exchange.sent) == 3


def test_undue_arguments_never_reach_the_wire(execution_key, exchange):
    port = open_port(exchange)
    for field in ("path", "cwd", "token", "url", "headers", "person", "execution"):
        out = port.read("context", {field: "x"})
        assert "INVALID_ARGUMENT" in out.to_text(), field
    assert exchange.sent[-1] == {"op": "bind", "space": "E1", "project": "P1", "agent": "Alfred"}


def test_context_takes_no_arguments(execution_key, exchange):
    port = open_port(exchange)
    assert "INVALID_ARGUMENT" in port.read("context", {"space": "E1"}).to_text()
    out = port.read("context", {})
    assert "source=remote" in out.to_text() and "partial=true" in out.to_text()


def test_execution_key_switch(execution_key, exchange):
    port = open_port(exchange)
    foreign = bind_execution_key("other-execution")
    try:
        assert "BINDING_CONFLICT" in port.read("context", {}).to_text()
    finally:
        reset_execution_key(foreign)
    assert len(exchange.sent) == 3


def test_stale_policy_closes(execution_key, exchange):
    exchange.table["context"] = dict(RESPONSES["context"], policy="P2")
    out = open_port(exchange).read("context", {})
    assert "BINDING_CONFLICT" in out.to_text()


def test_task_echo_mismatch_closes(execution_key, exchange):
    port = open_port(exchange)
    exchange.table["task"] = dict(RESPONSES["task"], task="T-9.9")
    params = {"cycle": "C-01", "blueprint": "BLP-001", "task": "T-1.1"}
    assert "BINDING_CONFLICT" in port.read("task", params).to_text()


def test_transport_loss_closes_and_hides(execution_key, exchange):
    port = open_port(exchange)

    def lost(_message):
        raise TimeoutError("INTERNAL-SECRET")

    port._exchange = lost
    out = port.read("context", {}).to_text()
    assert "INTERNAL-SECRET" not in out
    assert "TRANSPORT_UNKNOWN" in out
    assert "EXECUTION_CLOSED" in port.read("context", {}).to_text()


def test_invalid_output_never_leaks(execution_key, exchange):
    exchange.table["context"] = dict(RESPONSES["context"], raw="INTERNAL-SECRET")
    out = open_port(exchange).read("context", {}).to_text()
    assert "INTERNAL-SECRET" not in out
    assert "INVALID_REMOTE_RESPONSE" in out


def test_denial_code_closes(execution_key, exchange):
    port = open_port(exchange)
    exchange.table["context"] = {"error": "ACCESS_DENIED", "status": 403, "trace": "T1"}
    out = port.read("context", {}).to_text()
    assert "ACCESS_DENIED" in out
    assert port.closed


def test_close_invalidates_execution(execution_key, exchange):
    port = open_port(exchange)
    out = port.close()
    assert "OUT-WORK" in out.to_text() and "closed" in out.to_text()
    assert "EXECUTION_CLOSED" in port.read("context", {}).to_text()


def test_close_pending_on_transport_loss(execution_key, exchange):
    port = open_port(exchange)
    port._exchange = lambda _m: (_ for _ in ()).throw(EOFError())
    out = port.close()
    assert "TRANSPORT_UNKNOWN" in out.to_text()
    assert port.closed


def test_missing_execution_key_refused():
    # Under ARQUX_STRICT_EXECUTION an unbound open must not proceed: mask the
    # transport key the conftest binds for every test.
    import os

    os.environ["ARQUX_STRICT_EXECUTION"] = "1"
    token = bind_execution_key(None)
    try:
        with pytest.raises(Fault, match="SESSION_BINDING_REQUIRED"):
            open_port(scripted_exchange())
    finally:
        reset_execution_key(token)
        del os.environ["ARQUX_STRICT_EXECUTION"]
