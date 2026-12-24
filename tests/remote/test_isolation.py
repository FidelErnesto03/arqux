"""Two-client isolation and continuity e2e (BLP-005).

Four scenarios over independent links of the same fake server profile:
link independence, revocation without redirection, honest transport loss
and close without remote side effects — plus a local-scope smoke check
after each scenario.
"""

from __future__ import annotations

import pytest

from arqux.execution import bind_execution_key, reset_execution_key
from arqux.remote import Destination, ReadPort

from .doubles import TARGET, RevocableLink


@pytest.fixture()
def execution_key():
    token = bind_execution_key("remote-isolation-test")
    yield
    reset_execution_key(token)


def local_scope_smoke():
    """The local surface stays operative after every remote scenario."""
    from arqux.handlers import REGISTRY
    from arqux.remote.catalog import READ

    assert len(REGISTRY) == 176
    assert set(READ) == {"context", "task"}


def test_two_clients_independent_links(execution_key):
    link_a = RevocableLink("10000000-0000-4000-8000-0000000000a1")
    link_b = RevocableLink("10000000-0000-4000-8000-0000000000b2")
    port_a = ReadPort(Destination(**TARGET), link_a.exchange)
    port_b = ReadPort(Destination(**TARGET), link_b.exchange)

    # Distinct bound executions — no shared state between links.
    assert link_a.sent[-1]["op"] == "bind" and link_b.sent[-1]["op"] == "bind"
    assert port_a._execution != port_b._execution

    port_a.read("context", {})
    assert len(link_a.sent) == 4 and len(link_b.sent) == 3

    port_b.read("task", {"cycle": "C-01", "blueprint": "BLP-001", "task": "T-1.1"})
    assert len(link_b.sent) == 4 and len(link_a.sent) == 4
    local_scope_smoke()


def test_revocation_never_redirects(execution_key):
    link_a = RevocableLink("10000000-0000-4000-8000-0000000000a1")
    link_b = RevocableLink("10000000-0000-4000-8000-0000000000b2")
    port_a = ReadPort(Destination(**TARGET), link_a.exchange)
    ReadPort(Destination(**TARGET), link_b.exchange)

    link_a.revoke()
    before = len(link_a.sent)
    out = port_a.read("context", {}).to_text()
    assert "ACCESS_DENIED" in out and "trace=RVK1" in out
    # No retry on link A and the fault never borrowed link B.
    assert len(link_a.sent) == before + 1
    assert port_a.closed
    assert "EXECUTION_CLOSED" in port_a.read("context", {}).to_text()
    assert len(link_b.sent) == 3  # untouched sibling
    local_scope_smoke()


def test_transport_loss_is_honest(execution_key):
    link = RevocableLink()
    port = ReadPort(Destination(**TARGET), link.exchange)
    link.drop_transport()
    out = port.read("context", {}).to_text()
    assert "TRANSPORT_UNKNOWN" in out
    # The dead wire saw exactly one attempt; the port is closed — no retry.
    assert len(link.sent) == 4
    assert port.closed
    # close() on a dead wire classifies pending, never hangs nor retries.
    out = port.close().to_text()
    assert "OUT-ERROR" in out or "EXECUTION_CLOSED" in out
    assert len(link.sent) == 4
    local_scope_smoke()


def test_close_sends_no_remote_effects(execution_key):
    link = RevocableLink()
    port = ReadPort(Destination(**TARGET), link.exchange)
    port.read("context", {})
    port.read("task", {"cycle": "C-01", "blueprint": "BLP-001", "task": "T-1.1"})
    port.close()

    ops = [m["op"] for m in link.sent]
    assert ops == ["describe", "connect", "bind", "context", "task", "close"]
    last = link.sent[-1]
    assert last == {"op": "close"}  # closing never completes nor writes tasks
    assert link.closed_requests == 1
    assert "EXECUTION_CLOSED" in port.read("context", {}).to_text()
    local_scope_smoke()
