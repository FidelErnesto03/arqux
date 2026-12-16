"""Ephemeral remote operation catalog (CYCLE-23 / BLP-001 / ADR-005).

The catalog is built *after* binding: the intersection of the operations
Personal implements, the requests IPC-1 admits, the capabilities the
``Binding`` granted and the local read-only policy. It lives for one
execution and is never persisted; widening it requires a new link, not a
patch. Unknown operations or protocol versions are refused outright —
never negotiated down silently.
"""

from __future__ import annotations

from jsonschema import Draft202012Validator

IPC_VERSION = 1
API_VERSION = "v1"
MATRIX_REQUIRED = "M1"
TRUST_LEVELS = ("UNVERIFIABLE", "UNRECOGNIZED", "MODIFIED", "VERIFIED")

# Wire requests the IPC-1 read profile admits, in handshake order.
REQUEST_OPS = ("describe", "connect", "bind", "context", "task", "close")

# Read operation -> server capability that must be granted for it.
READ = {"context": "context.read", "task": "work.task.read"}

# Bounded error codes that end the local execution at once.
FATAL_CODES = (
    "ACCESS_DENIED",
    "AUTH_REQUIRED",
    "EXECUTION_CLOSED",
    "POLICY_BLOCK",
    "TRANSPORT_UNKNOWN",
    "BINDING_CONFLICT",
)

# Request contract of the IPC-1 read profile (ADR-005 §3): one op per
# object, no extra fields, identifier-shaped arguments.
REQUEST_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "required": ["op"],
            "additionalProperties": False,
            "properties": {"op": {"const": op}},
        }
        for op in ("describe", "connect", "context", "close")
    ]
    + [
        {
            "type": "object",
            "required": ["op", "space", "project", "agent"],
            "additionalProperties": False,
            "properties": {
                "op": {"const": "bind"},
                "space": {"$ref": "#/$defs/id"},
                "project": {"$ref": "#/$defs/id"},
                "agent": {"$ref": "#/$defs/id"},
            },
        },
        {
            "type": "object",
            "required": ["op", "cycle", "blueprint", "task"],
            "additionalProperties": False,
            "properties": {
                "op": {"const": "task"},
                "cycle": {"$ref": "#/$defs/id"},
                "blueprint": {"$ref": "#/$defs/id"},
                "task": {"$ref": "#/$defs/id"},
            },
        },
    ],
    "$defs": {
        "id": {
            "type": "string",
            "pattern": "^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$",
            "not": {"pattern": "[\\r\\n]"},
        }
    },
}

_REQUEST_VALIDATOR = Draft202012Validator(REQUEST_SCHEMA)


def valid_request(message: object) -> bool:
    """True when *message* is a well-formed IPC-1 read-profile request."""
    return _REQUEST_VALIDATOR.is_valid(message)


def effective_operations(granted: object) -> frozenset:
    """Capabilities the link may actually use: granted ∩ known reads."""
    return frozenset(READ.values()).intersection(granted or ())
