"""user handler package (BLP-023).

Handlers:

- ``user.record`` — governed user-profile guidance: ``SKL:behavior_``
  entries in ``.arqux/users/<os_user>.cortex`` via preview → human review
  → locked commit (mutating, HMAC-required).
- ``user.get`` — read the user profile artifact (contract or reflection
  view), parallel to ``identity.get``.
"""

from __future__ import annotations

from .get import get_handler
from .record import record_handler

__all__ = [
    "get_handler",
    "record_handler",
    "handler_schemas",
]

handler_schemas = [
    {
        "name": "user.record",
        "fn": record_handler,
        "description": (
            "Record contextual guidance for the OS user in "
            ".arqux/users/<user>.cortex — guidance for agents about how to "
            "interact with this user, never canon and never agent identity. "
            "Actions: add, replace, retire, consolidate, defer (hypothesis "
            "only, 1-30 days), discard, assess. Provide lesson plus cause, "
            "when and exception; name is the stable key. user selects the "
            "profile subject (defaults to the OS user). Preview first; "
            "review=true requests an independent human decision via MCP for "
            "exactly this change. Only written=true means applied. Check "
            "user.get(view=reflection) before acting. Group related changes "
            "for one review."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "lesson": {"type": "string", "description": "Declarative knowledge about the user (third person), or exact current text to retire."},
                "user": {"type": "string", "description": "Profile subject key. Defaults to the OS user."},
                "action": {"type": "string", "enum": ["add", "replace", "retire", "consolidate", "defer", "discard", "assess"], "default": "add"},
                "revision": {"type": "string", "description": "Current event for replace, retire or assess."},
                "sources": {"type": "object", "minProperties": 2, "maxProperties": 6, "additionalProperties": {"type": "string"}, "description": "For consolidate, map every source name to its current event."},
                "changes": {"type": "array", "minItems": 1, "maxItems": 3, "items": {"type": "object"}, "description": "Up to three additional disjoint changes for this same user. One all-or-nothing review."},
                "retain_days": {"type": "integer", "minimum": 1, "maximum": 30, "description": "Required only for defer."},
                "pending": {"type": "string", "description": "Temporary reference to resolve on add, replace, consolidate or discard."},
                "outcome": {"type": "string", "enum": ["helped", "mixed", "contradicted"], "description": "Assess the current revision. Omit lesson."},
                "when": {"type": "string", "description": "Context where the guidance applies."},
                "exception": {"type": "string", "description": "When to reconsider the guidance."},
                "cause": {"type": "string", "description": "Observed reason for this guidance."},
                "name": {"type": "string", "description": "Stable guidance key [a-z][a-z0-9_]{0,47}."},
                "agent_id": {"type": "string", "description": "Required active proposing identity."},
                "review": {"type": "boolean", "default": False, "description": "Request user review, never an approval."},
                "path": {"type": "string", "description": "Start at project or workspace root."},
            },
            "required": ["cause"],
            "if": {"required": ["action"], "properties": {"action": {"enum": ["assess", "discard"]}}},
            "then": {"required": ["agent_id", "name"]},
            "else": {"required": ["agent_id", "name", "lesson"]},
        },
    },
    {
        "name": "user.get",
        "fn": get_handler,
        "description": (
            "Return the OS-user profile artifact .arqux/users/<user>.cortex. "
            "Default subject is the OS user. view=contract returns the "
            "descriptor plus a bounded guidance summary; view=reflection "
            "recalls situation matches, pending hypotheses and outcome "
            "history before proposing a change."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "user": {"type": "string", "description": "Profile subject key. Defaults to the OS user."},
                "view": {"type": "string", "enum": ["contract", "reflection"]},
                "situation": {"type": "string", "maxLength": 360, "description": "Context or observed outcome, not a transcript."},
                "interpretation": {"type": "string", "maxLength": 320, "description": "Tentative interpretation for comparison without storage."},
                "path": {"type": "string", "description": "Starting path for resolving the workspace root."},
            },
        },
    },
]
