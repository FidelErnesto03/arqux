"""Actionable diagnosis for strict-parser read failures (audit R1).

The strict parser stays strict — this module only *classifies* what went
wrong at the CLI/MCP boundary so the operator gets a short, actionable
message instead of a raw ``CortexParseError`` traceback:

- ``format_old`` — the artifact predates the ``$0:format`` dialect
  declaration (e.g. files written by arqux 0.9.x). The remediation is the
  governed migration (``arqux cortex-migrate``), never mass re-sealing.
- ``integrity_failed`` — the seal is present but verification failed.
  Verify first (``cortex-seal --check`` / ``cortex-verify``), then restore
  from backup if the bytes are wrong.
- ``unreadable`` — IO/codec errors not attributable to dialect or seal.
"""

from __future__ import annotations

import re
from typing import Any

_G010_RE = re.compile(r"G010|FORMAT_REQUIRED|Missing \$0:format|\$0:format", re.IGNORECASE)
_INTEGRITY_RE = re.compile(r"INTEGRITY|integrity|seal|sha256", re.IGNORECASE)
_PATH_RE = re.compile(r"artifact (/\S+)|file (/\S+)|(/[^\s:]+\.cortex)", re.IGNORECASE)

KIND_FORMAT_OLD = "format_old"
KIND_INTEGRITY = "integrity_failed"
KIND_UNREADABLE = "unreadable"

_REMEDIATION = {
    KIND_FORMAT_OLD: (
        "archivo en formato anterior (sin $0:format). "
        "Previsualice la migración: arqux cortex-migrate <ruta> — "
        "aplique con: arqux cortex-migrate <ruta> --apply"
    ),
    KIND_INTEGRITY: (
        "verifique el sello: arqux cortex-seal <ruta> --check o "
        "arqux cortex-verify <archivo>; si el contenido es inválido, "
        "restaure el respaldo .bak (cortex.restore_backup)"
    ),
    KIND_UNREADABLE: (
        "archivo ilegible: valide con arqux validate <archivo> o restaure "
        "el respaldo .bak (cortex.restore_backup)"
    ),
}

_CODES = {
    KIND_FORMAT_OLD: "MIGRATION_REQUIRED",
    KIND_INTEGRITY: "INTEGRITY_FAILED",
    KIND_UNREADABLE: "PARSE_ERROR",
}


def _extract_path(text: str) -> str | None:
    match = _PATH_RE.search(text)
    if match:
        return next(g for g in match.groups() if g).rstrip(":.,;)")
    return None


def classify_cortex_failure(exc: BaseException, path: str | None = None) -> dict[str, Any]:
    """Classify a read/parse failure into an actionable diagnosis.

    Returns ``{kind, code, path, remediation}``. ``kind`` is one of
    ``format_old`` | ``integrity_failed`` | ``unreadable``; ``code`` is the
    stable machine-facing code for OUT-ERROR surfaces.
    """
    parts = [str(exc)]
    cause = getattr(exc, "__cause__", None)
    while cause is not None:
        parts.append(str(cause))
        cause = getattr(cause, "__cause__", None)
    blob = "\n".join(parts)

    if isinstance(exc, (OSError, UnicodeDecodeError)):
        kind = KIND_UNREADABLE
    elif _G010_RE.search(blob):
        kind = KIND_FORMAT_OLD
    elif _INTEGRITY_RE.search(blob):
        kind = KIND_INTEGRITY
    else:
        kind = KIND_UNREADABLE

    return {
        "kind": kind,
        "code": _CODES[kind],
        "path": path or _extract_path(blob),
        "remediation": _REMEDIATION[kind],
    }


__all__ = [
    "KIND_FORMAT_OLD",
    "KIND_INTEGRITY",
    "KIND_UNREADABLE",
    "classify_cortex_failure",
]
