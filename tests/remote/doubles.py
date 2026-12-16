"""Local doubles for the public remote suite — fictitious data only.

Nothing here contacts a network, a credential or a private contract. The
scripted exchange answers the IPC-1 read profile in memory; the fake
connector script speaks the same profile over stdio for transport tests.
"""

from __future__ import annotations

EXECUTION_ID = "10000000-0000-4000-8000-000000000100"

TARGET = {"server": "A", "space": "E1", "project": "P1", "agent": "Alfred", "person": "Ana"}

BINDING = {
    "agent": "Alfred",
    "delegation": "D",
    "space": "E1",
    "project": "P1",
    "person": "Ana",
    "session": "S",
    "execution": EXECUTION_ID,
    "policy": "P",
    "matrix": "M1",
    "capabilities": ["context.read", "work.task.read"],
}

RESPONSES = {
    "describe": {"profile": "A", "protocol": 1, "trust": "UNVERIFIABLE"},
    "connect": {"server": "A", "engine": "double", "versions": ["v1"]},
    "bind": BINDING,
    "context": {"revision": 1, "focus": "F", "decisions": [], "rules": [], "skills": [], "policy": "P"},
    "task": {
        "cycle": "C-01",
        "blueprint": "BLP-001",
        "task": "T-1.1",
        "revision": 2,
        "state": "open",
        "owner": None,
        "offer": None,
        "evidence": None,
    },
    "close": {"execution": EXECUTION_ID, "closed": True},
}


def scripted_exchange(responses=None):
    """In-memory IPC-1 exchange: records requests, answers from a table."""
    table = dict(RESPONSES if responses is None else responses)
    sent = []

    def exchange(message):
        sent.append(message)
        reply = table.get(message["op"])
        if isinstance(reply, dict) and "error" in reply:
            return dict(reply)
        return {"result": reply}

    exchange.sent = sent
    exchange.table = table
    return exchange


class RevocableLink:
    """One link of a multi-execution server double.

    Each instance is an independent bound execution: `revoke()` makes every
    later request answer ACCESS_DENIED; `drop_transport()` makes the wire
    die. A sibling link is never affected.
    """

    def __init__(self, execution_id=EXECUTION_ID, capabilities=None):
        self.execution_id = execution_id
        self.revoked = False
        self.dropped = False
        self.sent = []
        self.closed_requests = 0
        caps = capabilities if capabilities is not None else ["context.read", "work.task.read"]
        self.responses = {
            **RESPONSES,
            "bind": {**BINDING, "execution": execution_id, "capabilities": caps},
            "close": {"execution": execution_id, "closed": True},
        }

    def revoke(self):
        self.revoked = True

    def drop_transport(self):
        self.dropped = True

    def exchange(self, message):
        self.sent.append(message)
        if self.dropped:
            raise EOFError("wire down")
        if self.revoked:
            return {"error": "ACCESS_DENIED", "status": 403, "trace": "RVK1"}
        if message["op"] == "close":
            self.closed_requests += 1
        reply = self.responses.get(message["op"])
        return {"result": reply}
