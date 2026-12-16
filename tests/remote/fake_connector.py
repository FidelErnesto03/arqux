"""Fake IPC-1 read connector for the public suite — fictitious data only.

Speaks the IPC-1 read profile over stdio: one JSON object per line in, one
per line out. Used by ``test_stdio.py`` to exercise ``StdioTransport``
against a real subprocess without any private material.
"""

from __future__ import annotations

import json
import sys

EXECUTION_ID = "10000000-0000-4000-8000-000000000100"

REPLIES = {
    "describe": {"profile": "A", "protocol": 1, "trust": "UNVERIFIABLE"},
    "connect": {"server": "A", "engine": "double", "versions": ["v1"]},
    "bind": {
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
    },
    "context": {
        "revision": 1,
        "focus": "F",
        "decisions": [],
        "rules": [],
        "skills": [],
        "policy": "P",
    },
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

KNOWN = {"describe", "connect", "bind", "context", "task", "close"}


def main() -> int:
    for raw in sys.stdin:
        try:
            request = json.loads(raw)
        except ValueError:
            print(json.dumps({"error": "INVALID_ARGUMENT"}), flush=True)
            continue
        op = request.get("op") if isinstance(request, dict) else None
        if op not in KNOWN:
            print(json.dumps({"error": "INVALID_ARGUMENT"}), flush=True)
            continue
        print(json.dumps({"result": REPLIES[op]}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
