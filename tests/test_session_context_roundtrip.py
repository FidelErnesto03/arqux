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


def test_multi_project_roundtrip_own_session_per_project(tmp_path):
    """BLP-003: P1 -> P2(intent=new) -> P1(intent=resumed) same execution."""
    from pathlib import Path

    from arqux.handlers.cycle import create_cycle
    from arqux.handlers.project import init_project
    from arqux.handlers.task import claim_task, complete_task, create_task
    from arqux.handlers.workspace import init_workspace
    from arqux.session_identity import get_session, open_session

    key = mint_execution_key()
    token = bind_execution_key(key)
    gov = PermissionContext(agent_id="alfred", role="governor", execution_key=key)
    jarvis = PermissionContext(agent_id="jarvis", role="executor", execution_key=key)
    try:
        ws = tmp_path / "ws"
        ws.mkdir()
        init_workspace(path=str(ws), ctx=gov)
        proj1 = ws / "p1"
        proj2 = ws / "p2"
        proj1.mkdir()
        proj2.mkdir()
        init_project(name="p1", path=str(proj1), ctx=gov)
        init_project(name="p2", path=str(proj2), ctx=gov)
        create_cycle(name="P1 cycle", path=str(proj1), ctx=gov)
        create_cycle(name="P2 cycle", path=str(proj2), ctx=gov)

        first = context_set(
            project="p1", scope="CYCLE-01", intent="new", path=str(ws), ctx=jarvis
        )
        assert first.profile == "OUT-WORK", first.to_text()
        ses_p1 = first.fields["session_ref"]
        tl_p1 = first.fields["timelog_path"]

        # Create/claim T-001 in P2 while P2 has no session identity yet.
        t2 = create_task(obj="P2 task", assignee="jarvis", path=str(proj2), ctx=gov)
        tid2 = t2.fields["task_id"]
        assert claim_task(tid2, path=str(proj2), ctx=jarvis).profile == "OUT-WORK"

        # P2 now has session identity under another execution; our execution is bound to P1.
        other_exec = mint_execution_key()
        open_session(
            proj2,
            agent="jarvis",
            project="p2",
            execution=other_exec,
            scope="CYCLE-01",
        )
        blocked = complete_task(
            tid2, evidence="p2 done", path=str(proj2), ctx=jarvis
        )
        assert blocked.profile == "OUT-ERROR"
        assert blocked.fields["code"] == "SESSION_UNBOUND"
        assert "project='p2'" in blocked.fields["next_command"]
        assert "intent='new'" in blocked.fields["next_command"]

        second = context_set(
            project="p2", scope="CYCLE-01", intent="new", path=str(ws), ctx=jarvis
        )
        assert second.profile == "OUT-WORK", second.to_text()
        ses_p2 = second.fields["session_ref"]
        assert ses_p2 != ses_p1
        assert second.fields["execution_rebound"] is False
        assert not any(
            "SESSION_EXECUTION_REBOUND" in w for w in second.fields["warnings"]
        )
        assert get_session(proj1, ses_p1)["state"] == "open"

        done = complete_task(tid2, evidence="p2 done", path=str(proj2), ctx=jarvis)
        assert done.profile == "OUT-WORK", done.to_text()

        back = context_set(
            project="p1",
            scope="CYCLE-01",
            intent="resumed",
            session_ref=ses_p1,
            path=str(ws),
            ctx=jarvis,
        )
        assert back.profile == "OUT-WORK", back.to_text()
        assert back.fields["session_ref"] == ses_p1
        assert back.fields["execution_rebound"] is False
        assert not any(
            "SESSION_EXECUTION_REBOUND" in w for w in back.fields["warnings"]
        )
        assert get_session(proj1, ses_p1)["state"] == "open"
        assert get_session(proj2, ses_p2)["state"] == "open"
        tl_p2 = second.fields.get("timelog_path") or ""
        assert Path(tl_p1).exists() and Path(tl_p1).stat().st_size > 0
        assert Path(tl_p2).exists() and Path(tl_p2).stat().st_size > 0

        # Cross-execution resumed keeps the loud rebound warning.
        cross_key = mint_execution_key()
        cross_ctx = PermissionContext(
            agent_id="jarvis", role="executor", execution_key=cross_key
        )
        cross = context_set(
            project="p2",
            scope="CYCLE-01",
            intent="resumed",
            session_ref=ses_p2,
            path=str(ws),
            ctx=cross_ctx,
        )
        assert cross.profile == "OUT-WORK", cross.to_text()
        assert cross.fields["execution_rebound"] is True
        assert any(
            "SESSION_EXECUTION_REBOUND" in w for w in cross.fields["warnings"]
        )
    finally:
        reset_execution_key(token)
