"""El puntero de contexto debe releerse con CUALQUIER nombre de identidad.

Defecto hallado al endurecer el guard de identidad (2026-12-06): el writer
emitía `CTX:{agent}{...}` con el nombre resuelto —que puede llevar espacios
("Governor Role", "Executor Role")— mientras el reader usaba `[^\\s{]+` y se
detenía en el primer espacio. La entrada entera se descartaba en silencio y
`context_get` devolvía solo `agent`, perdiendo scope, proyecto y sesión.
"""

from __future__ import annotations

import pytest

from arqux.execution import bind_execution_key, mint_execution_key, reset_execution_key
from arqux.handlers.session_context import context_get, context_set
from arqux.permissions import PermissionContext

SPACED = ["Governor Role", "Executor Role", "Alfred", "Heimdall", "gsig_agent 01"]


@pytest.mark.parametrize("agent", SPACED)
def test_context_roundtrip_with_spaced_agent(tmp_path, agent):
    """Escribir y releer conserva scope, proyecto y agente."""
    from arqux.handlers.project import init_project
    from arqux.handlers.workspace import init_workspace

    ctx = PermissionContext(agent_id=agent, role="governor")
    ws = tmp_path / "ws"
    ws.mkdir()
    init_workspace(path=str(ws), ctx=ctx)
    proj = ws / "proj"
    proj.mkdir()
    init_project(name="proj", path=str(proj), ctx=ctx)

    key = mint_execution_key()
    token = bind_execution_key(key)
    try:
        written = context_set(
            project="proj", scope="CYCLE-X", intent="new", path=str(ws), ctx=ctx
        )
        assert written.fields.get("scope") == "CYCLE-X", written

        read = context_get(
            path=str(ws),
            ctx=PermissionContext(agent_id=agent, role="governor", execution_key=key),
        )
        assert read.fields.get("scope") == "CYCLE-X", (
            f"agent {agent!r} no se pudo releer: {read}"
        )
        assert read.fields.get("project") == "proj"
        assert read.fields.get("agent") == agent
    finally:
        reset_execution_key(token)


def test_contract_declaration_is_not_mistaken_for_the_entry(tmp_path):
    """El glosario declara CTX:ctx_contract; no debe leerse como puntero vivo."""
    from arqux.handlers.project import init_project
    from arqux.handlers.workspace import init_workspace

    ctx = PermissionContext(agent_id="Alfred", role="governor")
    ws = tmp_path / "ws"
    ws.mkdir()
    init_workspace(path=str(ws), ctx=ctx)
    proj = ws / "proj"
    proj.mkdir()
    init_project(name="proj", path=str(proj), ctx=ctx)

    key = mint_execution_key()
    token = bind_execution_key(key)
    try:
        context_set(project="proj", scope="CYCLE-Y", intent="new", path=str(ws), ctx=ctx)
        read = context_get(
            path=str(ws),
            ctx=PermissionContext(agent_id="Alfred", role="governor", execution_key=key),
        )
        assert read.fields.get("scope") == "CYCLE-Y"
        assert read.fields.get("agent") == "Alfred", "no debe quedarse con ctx_contract"
    finally:
        reset_execution_key(token)
