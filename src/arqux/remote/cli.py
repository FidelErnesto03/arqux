"""``arqux remote`` support — explicit remote-mode entry (BLP-002 / ADR-005).

The thin click wrappers live in ``arqux.cli`` (lazy imports, repo
convention); this module holds the logic. Remote arguments never flow
through ``_call_handler``: no ``@file`` expansion, no ``@-`` stdin read,
no workspace discovery.

Profiles are the *approved* registry of the local account, read from
``~/.config/arqux/remote.json`` (``ARQUX_REMOTE_PROFILES`` overrides the
location — tests only). A profile carries the connector argv and the
admitted person; the caller may only *select* one — never supply an
executable, an origin, a credential or an identity change:

    {
      "banco": {
        "server": "A",
        "person": "Ana",
        "connector": ["/usr/bin/python3", "-I", "/opt/connector.pyz", "/opt/client"]
      }
    }
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from ..execution import authoritative_execution_key, bind_execution_key, mint_execution_key
from .port import ReadPort, StdioTransport
from .target import Destination, identifier
from .views import Fault

ENV_PROFILES = "ARQUX_REMOTE_PROFILES"
DEFAULT_PROFILES = Path.home() / ".config" / "arqux" / "remote.json"

_PROFILE_REQUIRED = ("server", "person", "connector")


def profiles_path() -> Path:
    return Path(os.environ.get(ENV_PROFILES, str(DEFAULT_PROFILES))).expanduser()


def load_profiles(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """The approved remote profiles of the local account (empty when absent)."""
    source = path or profiles_path()
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if isinstance(v, dict)}


def resolve_destination(
    profile_name: str,
    *,
    space: str | None,
    project: str | None,
    agent: str | None,
    profiles: dict[str, dict[str, Any]] | None = None,
) -> tuple[Destination, list[str]]:
    """Resolve a verified selection into (Destination, connector argv).

    Fails closed: unknown profile, malformed entry or missing/incoherent
    identifiers are ``Fault``s raised before any subprocess exists.
    """
    table = load_profiles() if profiles is None else profiles
    entry = table.get(profile_name)
    if entry is None:
        raise Fault("PROFILE_UNKNOWN")
    for field in _PROFILE_REQUIRED:
        if not entry.get(field):
            raise Fault("PROFILE_INVALID")
    argv = entry["connector"]
    if not (isinstance(argv, list) and argv and all(isinstance(part, str) for part in argv)):
        raise Fault("PROFILE_INVALID")
    destination = Destination(
        server=entry["server"],
        space=space or entry.get("space", ""),
        project=project or entry.get("project", ""),
        agent=agent or entry.get("agent", ""),
        person=entry["person"],
    )
    if not all(identifier(v) for v in vars(destination).values()):
        raise Fault("INVALID_DESTINATION")
    return destination, list(argv)


def read_once(
    operation: str,
    params: dict[str, str],
    *,
    profile: str,
    space: str | None,
    project: str | None,
    agent: str | None,
):
    """open → read → close. Returns the CORTEX-OUT result; close always runs."""
    from .views import remote_error

    try:
        destination, argv = resolve_destination(
            profile, space=space, project=project, agent=agent
        )
    except Fault as exc:
        return remote_error(exc.args[0])
    if authoritative_execution_key() is None:
        bind_execution_key(mint_execution_key("cli-remote"))
    transport = StdioTransport(argv, cwd=tempfile.mkdtemp(prefix="arqux-remote-"))
    port = None
    try:
        port = ReadPort(destination, transport.exchange)
        return port.read(operation, params)
    except Fault as exc:
        return remote_error(exc.args[0])
    finally:
        try:
            if port is not None and not port.closed:
                port.close()
        finally:
            transport.close()


def serve(profile: str, space: str | None, project: str | None, agent: str | None):
    """Serve the remote read catalog over MCP stdio (delegates to remote.mcp)."""
    from .views import remote_error

    try:
        destination, argv = resolve_destination(
            profile, space=space, project=project, agent=agent
        )
    except Fault as exc:
        return remote_error(exc.args[0])
    from .mcp import serve_stdio

    serve_stdio(destination, argv)
    return None
