"""config handler package (CYCLE-26 / BLP-024).

Handlers:

- ``config.list`` — inventory of runtime parameters: effective value,
  origin (file/env/default), type, bounds, editable/locked/hot_reload.
- ``config.get`` — one parameter's effective value + full spec.
- ``config.set`` — governed write to ``.arqux/config.cortex`` (schema
  validation, retroactive-limit guard, PULSE ``config_set``); locked
  parameters require governor + the ``review=true`` human transport.
- ``config.validate`` — dry-run health report of the resolved file.
"""

from __future__ import annotations

from .manage import (
    config_get,
    config_list,
    config_set,
    config_validate,
    review,
)

__all__ = [
    "config_get",
    "config_list",
    "config_set",
    "config_validate",
    "review",
    "handler_schemas",
]

handler_schemas = [
    {
        "name": "config.list",
        "fn": config_list,
        "description": (
            "List runtime configuration parameters (CYCLE-26 / BLP-024): "
            "effective value, origin (file/env/default), type, bounds, "
            "editable/locked/hot_reload flags, env alias and description "
            "for every CFG:* in the schema. Optional domain filter. Also "
            "reports file overrides, orphan CFG:* entries unknown to the "
            "schema and the declared schema_version. Read-only; never "
            "writes or emits PULSE."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "domain": {
                    "type": "string",
                    "description": (
                        "Optional domain filter: identity, session, "
                        "learning, loops, pagination, pulse, remote, "
                        "rooms, bootstrap, issues, timelog, server, "
                        "portal, security, telemetry, onboarding."
                    ),
                },
                "path": {
                    "type": "string",
                    "description": "Start path for resolving workspace/project roots.",
                },
            },
        },
    },
    {
        "name": "config.get",
        "fn": config_get,
        "description": (
            "Return one runtime config parameter: effective typed value, "
            "origin (file/env/default), full schema spec (type, default, "
            "bounds, editable/locked/hot_reload, env alias, description) "
            "and whether a file override is active. Read-only."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Dotted parameter name, e.g. identity.max_bytes.",
                },
                "path": {
                    "type": "string",
                    "description": "Start path for resolving workspace/project roots.",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "config.set",
        "fn": config_set,
        "description": (
            "Set or reset one runtime config parameter (governed write, "
            "CYCLE-26 / BLP-024). Validates type/bounds against the "
            "declarative schema, persists the value as the CFG:<name> "
            "value attr in .arqux/config.cortex under reentrant_file_lock, "
            "verifies readback and records PULSE config_set. Editable "
            "parameters write directly; locked/non-editable parameters "
            "require the governor role AND review=true (preview first, "
            "written=true only after human approval — same machinery as "
            "user.record/identity.record). reset=true removes the file "
            "override so the parameter returns to env>default. "
            "override=true is required when the new limit would sit below "
            "an existing artifact (identity sizes, PULSE/timelog "
            "retention) and emits a PULSE warning. Pass exactly one of "
            "value or reset=true."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Dotted parameter name, e.g. loops.claim_ttl_s.",
                },
                "value": {
                    "description": (
                        "New value matching the parameter type "
                        "(string/number/boolean). Omit when reset=true."
                    ),
                },
                "reset": {
                    "type": "boolean",
                    "default": False,
                    "description": "Remove the file override; parameter returns to env>default.",
                },
                "override": {
                    "type": "boolean",
                    "default": False,
                    "description": "Required to lower a limit below existing artifacts (retroactive guard).",
                },
                "review": {
                    "type": "boolean",
                    "default": False,
                    "description": "Request the human review transport; mandatory for locked parameters.",
                },
                "path": {
                    "type": "string",
                    "description": "Start path for resolving workspace/project roots.",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "config.validate",
        "fn": config_validate,
        "description": (
            "Validate the resolved .arqux/config.cortex against the code "
            "schema (dry-run, auditor-safe): parses every CFG:* entry, "
            "checks each file value against type/bounds, and reports "
            "orphans (CFG:* unknown to the schema), missing schema "
            "entries and schema_version drift. Never writes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Start path for resolving workspace/project roots.",
                },
            },
        },
    },
]
