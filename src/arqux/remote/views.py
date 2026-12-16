"""Typed remote views and controlled faults (CYCLE-23 / BLP-001 / ADR-005).

Two jobs live here:

1. The public, closed response models of the IPC-1 read profile
   (``Info``, ``Binding``, ``Context``, ``Task``, ``Closed``) as JSON
   schemas embedded in the package — self-contained, with no reference to
   the private admission contract. ``Task.offer`` is intentionally
   permissive: its internals belong to Server; the read view only needs to
   know it is either an object or null.
2. The projection to CORTEX-OUT: every authorised view crosses as
   ``source=remote`` + ``partial=true`` with the identity of the space it
   came from; every failure crosses as a controlled ``Fault`` with a
   bounded ``[A-Z_]{1,64}`` code — never a traceback, a redirect or a raw
   peer message.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from jsonschema import Draft202012Validator

from ..cortex_out import CortexOUT

_ID = {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$"}
_EXECUTION = {
    "type": "string",
    "pattern": "^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$",
}
_REVISION = {"type": "integer", "minimum": 0, "maximum": 9007199254740991}

SCHEMAS: dict[str, dict[str, Any]] = {
    "Info": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "versions": {
                "type": "array",
                "items": {"type": "string", "pattern": "^v[0-9]+$"},
                "uniqueItems": True,
            },
            "server": _ID,
            "engine": _ID,
        },
        "required": ["versions", "server", "engine"],
    },
    "Binding": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "execution": _EXECUTION,
            "session": _ID,
            "space": _ID,
            "project": _ID,
            "agent": _ID,
            "person": _ID,
            "delegation": _ID,
            "matrix": _ID,
            "capabilities": {
                "type": "array",
                "items": _ID,
                "uniqueItems": True,
            },
            "policy": _ID,
        },
        "required": [
            "execution",
            "session",
            "space",
            "project",
            "agent",
            "person",
            "delegation",
            "matrix",
            "capabilities",
            "policy",
        ],
    },
    "Context": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "revision": _REVISION,
            "focus": {"type": "string", "maxLength": 400},
            "decisions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {"id": _ID, "reason": {"type": "string", "maxLength": 800}},
                    "required": ["id", "reason"],
                },
                "uniqueItems": True,
            },
            "rules": {"type": "array", "items": _ID, "uniqueItems": True},
            "skills": {"type": "array", "items": _ID, "uniqueItems": True},
            "policy": _ID,
        },
        "required": ["revision", "focus", "decisions", "rules", "skills", "policy"],
    },
    "Task": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "cycle": _ID,
            "blueprint": _ID,
            "task": _ID,
            "revision": _REVISION,
            "state": {"type": "string", "enum": ["open", "assigned", "offered", "completed"]},
            "owner": {"oneOf": [_ID, {"type": "null"}]},
            "offer": {"oneOf": [{"type": "object"}, {"type": "null"}]},
            "evidence": {"oneOf": [_ID, {"type": "null"}]},
        },
        "required": ["cycle", "blueprint", "task", "revision", "state", "owner", "offer", "evidence"],
    },
    "Closed": {
        "type": "object",
        "additionalProperties": False,
        "properties": {"execution": _EXECUTION, "closed": {"type": "boolean", "const": True}},
        "required": ["execution", "closed"],
    },
}

_COMPONENTS = {"components": {"schemas": SCHEMAS}}
_VALIDATORS: dict[str, Draft202012Validator] = {}


def validator(model: str) -> Draft202012Validator:
    """Validator for a public response model, built once per name."""
    if model not in _VALIDATORS:
        _VALIDATORS[model] = Draft202012Validator(
            {"$ref": "#/components/schemas/" + model, **_COMPONENTS}
        )
    return _VALIDATORS[model]


class Fault(Exception):
    """Only controlled errors cross the public remote boundary.

    ``args[0]`` is the bounded code; ``args[1]`` (optional) is the peer trace
    identifier. Anything else about the failure stays inside the process.
    """


def require(ok: object, reason: str = "INVALID_REMOTE_RESPONSE") -> None:
    if not ok:
        raise Fault(reason)


def trace_of(value: object) -> str | None:
    """A trace id only when it matches the identifier shape — else dropped."""
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", value) else None


def remote_work(*, server: str, space: str, project: str, view: str, payload: Mapping) -> CortexOUT:
    """Project an authorised remote view into CORTEX-OUT."""
    return CortexOUT.work(
        source="remote",
        server=server,
        space=space,
        project=project,
        partial=True,
        view=view,
        payload=payload,
    )


def remote_error(code: str, trace: str | None = None) -> CortexOUT:
    """Project a controlled fault into CORTEX-OUT."""
    return CortexOUT.error(code=code, **({"trace": trace} if trace else {}))
