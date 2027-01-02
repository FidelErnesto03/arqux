"""Domain protocol views (BLP-011/013/014/015).

Each view is a pure read: it composes existing handlers/readers and returns
the common envelope from ``core.protocol``. Views are registered here and
served through ``governance.protocol`` so a new domain never grows the
handler budget.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from .core.inventory import page as _page
from .core.protocol import protocol_envelope
from .core.protocol_states import next_legal as _next_legal

ViewFn = Callable[..., dict[str, Any]]


def _blueprint_commands(bp_id: str, cycle: str | None) -> dict[str, str]:
    args = f"bp_id='{bp_id}'" + (f", cycle='{cycle}'" if cycle else "")
    return {
        "ready": f"blueprint.ready({args})",
        "claim": f"blueprint.claim({args})",
        "task_in_progress": f"blueprint.task({args}, task_id='T-N.N', status='in_progress')",
        "task_completed": f"blueprint.task({args}, task_id='T-N.N', status='completed')",
        "ac": f"blueprint.ac({args}, ac_id='AC-NN', status='verified')",
        "complete": f"blueprint.complete({args})",
        "fail": f"blueprint.fail({args}, reason='...')",
        "cancel": f"blueprint.cancel({args}, reason='...')",
        "re_delegate": f"blueprint.re_delegate({args})",
    }


def blueprint_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-011: state, legal transitions, pending gates and commands."""
    from .handlers.blueprint._helpers import VALID_TRANSITIONS
    from .handlers.blueprint._read import read_blueprint

    manual_ref = "handler.how_to(topic='blueprint')"
    if not ident:
        return protocol_envelope(
            "blueprint",
            blocking=["blueprint_id_required"],
            commands={"index": "governance.protocol(domain='blueprint')"},
            manual_ref=manual_ref,
        )

    out = read_blueprint(ident, path=str(root), cycle=cycle)
    fields = getattr(out, "fields", {}) or {}
    if out.profile == "OUT-ERROR":
        return protocol_envelope(
            "blueprint",
            state=None,
            blocking=[str(fields.get("code") or "NOT_FOUND")],
            commands={"index": "blueprint.list()"},
            manual_ref=manual_ref,
            title=None,
        )

    import re

    from .core.protocol import content_sha256

    provenance = None
    last_writer = str(fields.get("last_writer@") or "")
    if last_writer:
        digest = re.search(r"sha256:([0-9a-f]{64})", last_writer)
        if digest:
            body_text = str(getattr(out, "message", "") or "").strip()
            provenance = (
                "current"
                if content_sha256(body_text) == digest.group(1)
                else "diverged"
            )

    status = str(fields.get("status") or "draft")
    gates = {
        key[len("has_"):]: bool(fields.get(key))
        for key in fields
        if key.startswith("has_")
    }
    commands = _blueprint_commands(ident, cycle or fields.get("cycle"))
    next_legal = list(VALID_TRANSITIONS.get(status, []))
    pending_gates = [name for name, ok in gates.items() if not ok]
    blocking: list[str] = []
    if status == "draft":
        blocking = [f"quality_gate:{name}" for name in pending_gates]
    if status == "ready":
        blocking = ["claim_required"]
    return protocol_envelope(
        "blueprint",
        state=status,
        next_legal=next_legal,
        blocking=blocking,
        commands=commands,
        evidence_pending=pending_gates,
        provenance=provenance,
        manual_ref=manual_ref,
        title=fields.get("title"),
        cycle=fields.get("cycle") or cycle,
        gates=gates,
    )


def _handler_fn(module: str, name: str):
    from importlib import import_module

    schemas = import_module(f".handlers.{module}", __package__).handler_schemas
    return next(h for h in schemas if h["name"] == name)["fn"]


def _fields(out) -> dict[str, Any]:
    return getattr(out, "fields", {}) or {}


def cycle_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-013: active cycle state, legal transitions and commands."""
    manual_ref = "handler.how_to(topic='ciclo')"
    current = _fields(_handler_fn("cycle", "cycle.current")(path=str(root)))
    cid = ident or cycle or current.get("latest")
    if not cid:
        return protocol_envelope(
            "cycle", blocking=["cycle_not_found"], manual_ref=manual_ref,
            commands={"list": "cycle.list()"},
        )
    out = _handler_fn("cycle", "cycle.read")(cid, path=str(root))
    fields = _fields(out)
    if out.profile == "OUT-ERROR":
        return protocol_envelope(
            "cycle", state=None, blocking=[str(fields.get("code") or "NOT_FOUND")],
            manual_ref=manual_ref, commands={"list": "cycle.list()"},
        )
    status = str(fields.get("status") or "")
    commands = {
        "read": f"cycle.read(cycle_id='{cid}')",
        "update": f"cycle.update(cycle_id='{cid}', section=N, content=...)",
        "close": f"cycle.close(cycle_id='{cid}')",
        "reopen": f"cycle.reopen(cycle_id='{cid}')",
    }
    next_legal = _next_legal("cycle", status)
    blocking = list(fields.get("undirected_blps") or [])
    return protocol_envelope(
        "cycle", state=status, next_legal=next_legal, blocking=blocking,
        commands=commands, manual_ref=manual_ref, cycle=cid,
    )


def task_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-013: governed task state, legal transitions and commands."""
    manual_ref = "handler.how_to(topic='tarea')"
    if not ident:
        return protocol_envelope(
            "task", blocking=["task_id_required"], manual_ref=manual_ref,
            commands={"list": "task.list()"},
        )
    listing = _fields(_handler_fn("task", "task.list")(cycle=cycle, path=str(root)))
    match = next((t for t in listing.get("tasks") or [] if t.get("id") == ident), None)
    if match is None:
        return protocol_envelope(
            "task", state=None, blocking=["task_not_found"], manual_ref=manual_ref,
            commands={"list": "task.list()"},
        )
    status = str(match.get("status") or "")
    commands = {
        "read": f"task.read(task_id='{ident}')",
        "claim": f"task.claim(task_id='{ident}')",
        "complete": f"task.complete(task_id='{ident}')",
        "fail": f"task.fail(task_id='{ident}', reason='...')",
        "reopen": f"task.reopen(task_id='{ident}', reason='...')",
    }
    next_legal = _next_legal("task", status)
    return protocol_envelope(
        "task", state=status, next_legal=next_legal, commands=commands,
        manual_ref=manual_ref, task=ident, cycle=match.get("cycle") or cycle,
    )


def session_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-013: session state; ambiguity is reported, never guessed."""
    manual_ref = "handler.how_to(topic='sesion')"
    out = _handler_fn("session", "session.status")(ident or None, path=str(root))
    fields = _fields(out)
    if out.profile == "OUT-ERROR":
        return protocol_envelope(
            "session", state=None,
            blocking=[str(fields.get("code") or "NOT_FOUND")],
            commands={"status": "session.status(session_ref=...)"},
            manual_ref=manual_ref,
            candidates=fields.get("alternatives"),
        )
    status = str(fields.get("state") or "")
    ref = fields.get("session_ref") or ident
    commands = {
        "status": f"session.status(session_ref='{ref}')",
        "resume": f"session.resume(session_ref='{ref}')",
        "close": "session.close(summary='...')",
    }
    next_legal = _next_legal("session", status)
    return protocol_envelope(
        "session", state=status, next_legal=next_legal, commands=commands,
        manual_ref=manual_ref, session_ref=ref, cycle=cycle,
    )


def loop_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-013: loop registry state for one loop (or the list when no id)."""
    manual_ref = "handler.how_to(topic='loop')"
    fields = _fields(_handler_fn("loops", "loop.list")(str(root)))
    loops = fields.get("loops") or []
    if not ident:
        return protocol_envelope(
            "loop", commands={"register": "loop.register(name='...', phases=[...])"},
            manual_ref=manual_ref, loops=[l.get("name") for l in loops],
        )
    match = next((l for l in loops if l.get("name") == ident), None)
    if match is None:
        return protocol_envelope(
            "loop", state=None, blocking=["loop_not_found"],
            commands={"register": f"loop.register(name='{ident}', phases=[...])"},
            manual_ref=manual_ref,
        )
    status = str(match.get("state") or "")
    commands = {
        "activate": f"loop.activate(name='{ident}')",
        "advance": f"loop.advance(name='{ident}', checkpoint='...')",
        "deactivate": f"loop.deactivate(name='{ident}')",
        "complete": f"loop.complete(name='{ident}', summary='...')",
    }
    next_legal = _next_legal("loop", status)
    return protocol_envelope(
        "loop", state=status, next_legal=next_legal, commands=commands,
        manual_ref=manual_ref, index=match.get("index"), next=match.get("next"),
    )


def cortex_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-014: cortex corpus inventory."""
    manual_ref = "handler.how_to(topic='cortex')"
    fields = _fields(_handler_fn("cortex_corpus", "cortex.corpus.list")(str(root)))
    files = list(fields.get("files") or [])
    if ident:
        matches = [f for f in files if ident in str(f)]
        if not matches:
            return protocol_envelope(
                "cortex", state=None, blocking=["artifact_not_found"],
                commands={"list": "cortex.corpus.list(path=...)"}, manual_ref=manual_ref,
            )
        files = matches
    window, meta = _page(files)
    from .integrity import read_provenance

    return protocol_envelope(
        "cortex", commands={"list": "cortex.corpus.list(path=...)",
                            "read": "cortex.read(path=...)"},
        manual_ref=manual_ref, count=len(files), files=window, meta=meta,
        provenance=read_provenance(root / ".arqux" / "brain.cortex"),
    )


def skill_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-014: skill inventory and one-skill lookup."""
    manual_ref = "handler.how_to(topic='skill')"
    if ident:
        out = _handler_fn("skill", "skill.get")(ident, path=str(root))
        fields = _fields(out)
        if out.profile == "OUT-ERROR":
            return protocol_envelope(
                "skill", state=None, blocking=[str(fields.get("code") or "NOT_FOUND")],
                commands={"list": "skill.list()"}, manual_ref=manual_ref,
            )
        path = fields.get("path")
        from .integrity import read_provenance

        return protocol_envelope(
            "skill", commands={"get": f"skill.get(name='{ident}')"},
            manual_ref=manual_ref,
            skill={"name": ident, "size": fields.get("size")},
            provenance=read_provenance(path) if path else None,
        )
    fields = _fields(_handler_fn("skill", "skill.list")(path=str(root)))
    skills = list(fields.get("skills") or [])
    return protocol_envelope(
        "skill", commands={"get": "skill.get(name='...')", "list": "skill.list()"},
        manual_ref=manual_ref, count=len(skills), skills=skills,
    )


def issue_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-014: issue inventory and one-issue lookup."""
    manual_ref = "handler.how_to(topic='issue')"
    if ident:
        out = _handler_fn("issue", "issue.read")(ident, path=str(root))
        fields = _fields(out)
        if out.profile == "OUT-ERROR":
            return protocol_envelope(
                "issue", state=None, blocking=[str(fields.get("code") or "NOT_FOUND")],
                commands={"list": "issue.list()"}, manual_ref=manual_ref,
            )
        return protocol_envelope(
            "issue", state=str(fields.get("status") or ""),
            commands={"read": f"issue.read(issue_id='{ident}')"},
            manual_ref=manual_ref, issue={"id": ident},
        )
    fields = _fields(_handler_fn("issue", "issue.list")(path=str(root)))
    issues = list(fields.get("issues") or [])
    return protocol_envelope(
        "issue", commands={"read": "issue.read(issue_id='...')", "list": "issue.list()"},
        manual_ref=manual_ref, total=fields.get("total", len(issues)), issues=issues,
    )


def evidence_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-014: evidence trail inventory."""
    manual_ref = "handler.how_to(topic='evidencia')"
    if ident:
        out = _handler_fn("evidence", "evidence.read")(ident, path=str(root))
        fields = _fields(out)
        if out.profile == "OUT-ERROR":
            return protocol_envelope(
                "evidence", state=None, blocking=[str(fields.get("code") or "NOT_FOUND")],
                commands={"list": "evidence.list()"}, manual_ref=manual_ref,
            )
        return protocol_envelope(
            "evidence", commands={"read": f"evidence.read(event_id='{ident}')"},
            manual_ref=manual_ref, event=ident,
        )
    fields = _fields(_handler_fn("evidence", "evidence.list")(path=str(root)))
    events = list(fields.get("events") or [])
    window, meta = _page(events)
    from .integrity import read_provenance

    return protocol_envelope(
        "evidence", commands={"read": "evidence.read(event_id='...')", "list": "evidence.list()"},
        manual_ref=manual_ref, total=fields.get("total", len(events)),
        returned=fields.get("returned", len(events)), events=window, meta=meta,
        provenance=read_provenance(root / ".arqux" / "brain.cortex"),
    )


def timelog_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-014: timelog session inventory (a session ref is required)."""
    manual_ref = "handler.how_to(topic='timelog')"
    if not ident:
        return protocol_envelope(
            "timelog", blocking=["session_ref_required"],
            commands={"query": "timelog.query(session_ref='SESNNN')"},
            manual_ref=manual_ref,
        )
    out = _handler_fn("timelog", "timelog.query")(session_ref=ident, path=str(root))
    fields = _fields(out)
    if out.profile == "OUT-ERROR":
        return protocol_envelope(
            "timelog", state=None, blocking=[str(fields.get("code") or "NOT_FOUND")],
            commands={"query": "timelog.query(session_ref='SESNNN')"},
            manual_ref=manual_ref, session_ref=ident,
        )
    return protocol_envelope(
        "timelog", commands={"query": f"timelog.query(session_ref='{ident}')"},
        manual_ref=manual_ref, session_ref=ident,
        blocks=fields.get("blocks") or fields.get("activity_blocks") or [],
    )


def workspace_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-015: workspace context and next actions."""
    manual_ref = "handler.how_to(topic='workspace')"
    fields = _fields(_handler_fn("workspace", "workspace.status")(path=str(root)))
    return protocol_envelope(
        "workspace",
        commands={"status": "workspace.status()", "projects": "project.status(path=...)"},
        manual_ref=manual_ref,
        workspace=fields.get("workspace"), registry_projects=fields.get("registry_projects"),
        next_actions=fields.get("next_actions"),
    )


def project_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-015: project context (cycles, agents, brain)."""
    manual_ref = "handler.how_to(topic='proyecto')"
    fields = _fields(_handler_fn("project", "project.status")(path=str(root)))
    return protocol_envelope(
        "project",
        commands={"status": "project.status(path=...)", "bind": "project.bind(agent_id=..., role=...)"},
        manual_ref=manual_ref,
        project=fields.get("project"), cycles=fields.get("cycles"),
        active_agents=fields.get("active_agents"), brain_version=fields.get("brain_version"),
    )


def identity_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-015: identity contract summary for one agent."""
    manual_ref = "handler.how_to(topic='identidad')"
    agent = ident or "alfred"
    out = _handler_fn("identity", "identity.get")(agent)
    fields = _fields(out)
    if out.profile == "OUT-ERROR":
        return protocol_envelope(
            "identity", state=None, blocking=[str(fields.get("code") or "NOT_FOUND")],
            commands={"get": "identity.get(agent_id='...')"}, manual_ref=manual_ref,
        )
    return protocol_envelope(
        "identity", state="current",
        commands={"get": f"identity.get(agent_id='{agent}')",
                  "switch": f"identity.switch(agent_id='{agent}')",
                  "record": "identity.record(lesson=...,cause=...,prevention=...) for project lessons. Agent guidance: compare identity.get(view=reflection), discuss, then destination=identity, agent_id, name, cause, review=true via MCP. Actions: add, replace, retire, defer, discard, assess, consolidate"},
        manual_ref=manual_ref, agent_id=fields.get("agent_id") or agent,
        size_bytes=fields.get("size_bytes"), source=fields.get("source"),
    )


def vault_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-015: vault metadata and policy (never values)."""
    manual_ref = "handler.how_to(topic='vault')"
    out = _handler_fn("vault", "secret.list")(path=str(root))
    fields = _fields(out)
    if out.profile == "OUT-ERROR":
        return protocol_envelope(
            "vault", state=None, blocking=[str(fields.get("code") or "NOT_FOUND")],
            commands={"verify": "secret.verify(path=...)", "policy": "secret.policy(path=...)"},
            manual_ref=manual_ref,
        )
    return protocol_envelope(
        "vault",
        commands={"list": "secret.list(path=...)", "verify": "secret.verify(path=...)",
                  "policy": "secret.policy(path=...)"},
        manual_ref=manual_ref, total=fields.get("total"), counts=fields.get("counts"),
    )


def handlers_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-015: handler registry inventory."""
    manual_ref = "handler.how_to(topic='handlers')"
    listing = _handler_fn("handler", "handler.list")("FULL", limit=1, compact=True)
    return protocol_envelope(
        "handlers",
        commands={"list": "handler.list(tier='FULL')", "how_to": "handler.how_to(intent=...)"},
        manual_ref=manual_ref, total=listing.get("_total"),
    )


def directives_view(root: Path, ident: str, cycle: str | None = None) -> dict[str, Any]:
    """BLP-015: directives resolve to the manual index."""
    from .core.protocol import ManualIndex

    manual = ManualIndex()
    manual_ref = manual.manual_ref("directivas")
    return protocol_envelope(
        "directives",
        commands={"how_to": manual_ref, "manual": manual.manual_ref(manual.ROOT_TOPIC)},
        manual_ref=manual_ref, manuals=manual.index(),
    )


VIEWS: dict[str, ViewFn] = {
    "blueprint": blueprint_view,
    "cycle": cycle_view,
    "task": task_view,
    "session": session_view,
    "loop": loop_view,
    "cortex": cortex_view,
    "skill": skill_view,
    "issue": issue_view,
    "evidence": evidence_view,
    "timelog": timelog_view,
    "workspace": workspace_view,
    "project": project_view,
    "identity": identity_view,
    "vault": vault_view,
    "handlers": handlers_view,
    "directives": directives_view,
}
