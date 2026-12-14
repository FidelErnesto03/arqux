"""
ArqUX — open-source governance for projects run by AI agents.

Public API surface:
    - `cli.main()` — entry point for the `arqux` console script.
    - `server.serve()` — start the MCP server.
    - `__version__` — package version string.

The framework exposes 141 MCP handlers across 21 governance domains for an
individual operator coordinating several agents: workspace, project, cycle,
blueprint, task, evidence, identity, session, timelog and their supporting
surfaces. See `HANDLERS.md` for the generated inventory and `AGENTS.md` for
the single-entry-point contract.
"""

from .constants import (
    ARQUX_DIR,
    ARQUX_VERSION,
    PRODUCT_NAME,
)

__version__ = ARQUX_VERSION

__all__ = [
    "PRODUCT_NAME",
    "ARQUX_DIR",
    "ARQUX_VERSION",
    "__version__",
    "concurrency",
    "security",
    "Role",
]


# v0.4.0 — security and concurrency modules
from arqux import concurrency, security
from arqux.permissions import Role
