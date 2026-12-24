"""Bounded-governance delegation envelope (BLP-023 §8.6 / BLP-024).

Pure module — no subprocess, no governance writes. Renders the canonical
envelope template for fresh-context delegates and applies the *implementable*
precedence filter: ``handler_discovery ⊆ authority_set``, typed ``scope``,
``read_only`` without mutators. The render is an input filter, not the
security boundary: real enforcement stays in the handlers/server
(same honesty as BLP-023 §8.3).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from .constants import TEMPLATES_DIR
from .permissions import MUTATING_HANDLERS
from .state import find_project_root


class DelegationError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


#: The nine mandatory envelope fields of BLP-023 §8.6 — 9 logical groups, 11
#: keys (identity triple ``agent_id``/``contract_ref``/``issued_by`` counts as
#: one group), canonical order.
ENVELOPE_FIELDS: tuple[str, ...] = (
    "agent_id",
    "contract_ref",
    "issued_by",
    "brain_ref",
    "session_ref",
    "handler_discovery",
    "scope",
    "output_contract",
    "context_hygiene",
    "task_ref",
    "closure",
)

TEMPLATE_NAME = "delegation-envelope.cortex"

#: Handlers an envelope may NEVER declare, whatever the authority_set:
#: authority creators and role control (BLP-023 §7 authority matrix).
FORBIDDEN_HANDLERS: frozenset[str] = frozenset(
    {
        "run.create",
        "room.create",
        "room.set_mode",
        "room.close",
        "run.recover",
        "run.release",
        "identity.switch",
        "blueprint.cancel",
    }
)

#: Typed scope keys accepted by the precedence filter (F-02). Unknown keys
#: reject the envelope — the scope is a closed vocabulary, not free text.
SCOPE_KEYS: frozenset[str] = frozenset(
    {"paths_read", "paths_write", "read_only", "single_task", "cotas"}
)

_PLACEHOLDER = re.compile(r"\{\{([a-z_]+)\}\}")


def load_envelope_template(path: str | Path | None = None) -> str:
    """Return the canonical envelope template text.

    Prefers the materialized governance instance (``.arqux/templates/``,
    copied by the template loop in ``handlers/workspace.py`` during init —
    same channel that materializes ``brain.cortex``) and falls back to the
    package resource
    (``src/arqux/templates/``). Host/worker never write it.
    """
    candidates: list[Path] = []
    root = find_project_root(start=path or os.getcwd())
    if root is not None:
        candidates.append(Path(root) / "templates" / TEMPLATE_NAME)
    candidates.append(Path(TEMPLATES_DIR) / TEMPLATE_NAME)
    for candidate in candidates:
        try:
            text = candidate.read_text(encoding="utf-8")
        except OSError:
            continue
        if text.strip():
            return text
    raise DelegationError(
        "DELEGATION_TEMPLATE_NOT_FOUND",
        f"envelope template {TEMPLATE_NAME!r} not found in .arqux/templates/ or package",
    )


def _as_list(value: Any) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    return [part.strip() for part in str(value or "").split(",") if part.strip()]


def _normalize_scope(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    text = str(value or "").strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise DelegationError(
            "DELEGATION_ENVELOPE_INCOMPLETE",
            "scope must be a typed mapping (dict or JSON object)",
        ) from exc
    if not isinstance(parsed, dict):
        raise DelegationError(
            "DELEGATION_ENVELOPE_INCOMPLETE",
            "scope must be a typed mapping (dict or JSON object)",
        )
    return parsed


def _stringify(value: Any) -> str:
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def render_envelope(
    fields: dict[str, Any],
    *,
    authority_set: Any = None,
    path: str | Path | None = None,
    template: str | None = None,
) -> str:
    """Render the delegation envelope or raise ``DelegationError``.

    Validation order (input filter, F-02):
      1. All ``ENVELOPE_FIELDS`` present and non-empty → else
         ``DELEGATION_ENVELOPE_INCOMPLETE``.
      2. ``handler_discovery`` ⊆ ``authority_set`` (when given) and disjoint
         from ``FORBIDDEN_HANDLERS`` → else ``NOT_AUTHORIZED`` (widening is
         rejected whole, never applied partially).
      3. ``scope`` typed: only ``SCOPE_KEYS``; ``read_only`` true → no
         mutating handler in ``handler_discovery`` → else ``NOT_AUTHORIZED``
         / ``DELEGATION_ENVELOPE_INCOMPLETE``.
      4. Render: every ``{{field}}`` placeholder in the template must be a
         known field; post-condition is zero unsubstituted placeholders.
    """
    if not isinstance(fields, dict):
        raise DelegationError(
            "DELEGATION_ENVELOPE_INCOMPLETE", "fields must be a mapping"
        )
    missing = [name for name in ENVELOPE_FIELDS if not str(fields.get(name) or "").strip()]
    if missing:
        raise DelegationError(
            "DELEGATION_ENVELOPE_INCOMPLETE",
            "missing or empty envelope fields: " + ", ".join(missing),
        )

    declared = _as_list(fields["handler_discovery"])
    forbidden = [h for h in declared if h in FORBIDDEN_HANDLERS]
    if forbidden:
        raise DelegationError(
            "NOT_AUTHORIZED",
            "envelope declares forbidden handlers: " + ", ".join(sorted(forbidden)),
        )
    if authority_set is not None:
        allowed = {str(h).strip() for h in _as_list(authority_set)}
        outside = [h for h in declared if h not in allowed]
        if outside:
            raise DelegationError(
                "NOT_AUTHORIZED",
                "envelope declares handlers outside authority_set: "
                + ", ".join(sorted(outside)),
            )

    scope = _normalize_scope(fields["scope"])
    unknown = [key for key in scope if key not in SCOPE_KEYS]
    if unknown:
        raise DelegationError(
            "DELEGATION_ENVELOPE_INCOMPLETE",
            "scope has unknown keys: " + ", ".join(sorted(unknown)),
        )
    if scope.get("read_only"):
        mutators = [h for h in declared if h in MUTATING_HANDLERS]
        if mutators:
            raise DelegationError(
                "NOT_AUTHORIZED",
                "read_only scope cannot declare mutating handlers: "
                + ", ".join(sorted(mutators)),
            )

    text = template if template is not None else load_envelope_template(path)
    unknown_placeholders = sorted(
        {name for name in _PLACEHOLDER.findall(text) if name not in fields}
    )
    if unknown_placeholders:
        raise DelegationError(
            "DELEGATION_ENVELOPE_INCOMPLETE",
            "template placeholders without fields: "
            + ", ".join(unknown_placeholders),
        )
    rendered = _PLACEHOLDER.sub(
        lambda match: _stringify(fields[match.group(1)]), text
    )
    if _PLACEHOLDER.search(rendered):
        raise DelegationError(
            "DELEGATION_ENVELOPE_INCOMPLETE",
            "unsubstituted placeholders remain after render",
        )
    return rendered


def default_envelope_fields(
    identity: str,
    *,
    issued_by: str,
    session: str,
    room: str,
    run_id: str,
    task_ref: str,
    context_hygiene: str,
    handler_discovery: Any,
    scope: Any,
    output_contract: str,
    closure: str,
    brain_ref: str = "pre-resolved by governor",
) -> dict[str, Any]:
    """Convenience builder producing all eleven envelope keys with explicit values.

    The caller (governor/host) supplies the session-scoped content; nothing
    is invented silently — every field is a parameter.
    """
    return {
        "agent_id": identity,
        "contract_ref": f"identity.switch({identity})",
        "issued_by": issued_by,
        "brain_ref": brain_ref,
        "session_ref": session,
        "handler_discovery": handler_discovery,
        "scope": scope,
        "output_contract": output_contract,
        "context_hygiene": context_hygiene,
        "task_ref": task_ref,
        "closure": closure,
    }
