"""Public remote-read boundary (CYCLE-23 / ADR-005).

Typed read-only integration between Personal and a remote Server authority.
The package mediates between the local CLI/MCP surfaces and the private
Connector process over IPC-1 JSONL. It ships no connector, credential,
private contract or server endpoint: the exchange callable is injected by
the entry points (`remote.cli` / `remote.mcp`).
"""

from .catalog import IPC_VERSION, READ
from .port import ReadPort
from .target import Destination
from .views import Fault

__all__ = [
    "Destination",
    "Fault",
    "IPC_VERSION",
    "READ",
    "ReadPort",
]
