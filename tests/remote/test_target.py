"""Destination immutability and pre-wire validation (CA-2/CA-5/CA-6)."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from arqux.execution import bind_execution_key, reset_execution_key
from arqux.remote import Destination, Fault, ReadPort
from arqux.remote.catalog import valid_request

from .doubles import TARGET, scripted_exchange


@pytest.fixture()
def execution_key():
    token = bind_execution_key("remote-target-test")
    yield
    reset_execution_key(token)


def test_destination_is_frozen(execution_key):
    target = Destination(**TARGET)
    with pytest.raises(FrozenInstanceError):
        target.space = "E2"


def test_invalid_destination_never_touches_the_wire(execution_key):
    exchange = scripted_exchange()
    bad = dict(TARGET, space="E1/../escape")
    with pytest.raises(Fault, match="INVALID_DESTINATION"):
        ReadPort(Destination(**bad), exchange)
    assert exchange.sent == []


def test_two_sessions_share_no_state(execution_key):
    first = scripted_exchange()
    second = scripted_exchange()
    port_a = ReadPort(Destination(**TARGET), first)
    port_b = ReadPort(Destination(**TARGET), second)
    assert port_a is not port_b
    assert port_a.capabilities == port_b.capabilities
    port_a.read("context", {})
    assert len(first.sent) == 4 and len(second.sent) == 3


def test_every_wire_message_stays_in_the_protocol(execution_key):
    exchange = scripted_exchange()
    port = ReadPort(Destination(**TARGET), exchange)
    port.read("context", {})
    port.read("task", {"cycle": "C-01", "blueprint": "BLP-001", "task": "T-1.1"})
    port.close()
    assert exchange.sent, "expected wire traffic"
    for message in exchange.sent:
        assert valid_request(message), message
        assert set(message) <= {"op", "space", "project", "agent", "cycle", "blueprint", "task"}
