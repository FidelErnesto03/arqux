"""``session.bootstrap`` — workspace/project bootstrap in STANDBY (BLP-008).

AXM:standby_first: a bootstrap presents the workspace (or the nearest project)
without auto-selecting a project or a cycle, and answers on two channels:

* ``cortex_context`` — machine-readable context (canal I);
* ``hcortex_dashboard`` — markdown dashboard (canal E).

The nearest ``.arqux/`` wins, so a path inside a governed project binds that
project even when a workspace encloses it (issue:
session-bootstrap-resolves-upward). The identity contract travels as a bounded
reference — resolved path, source and a sigil -> entry-names summary — never as
the whole ``<agent>.cortex`` file (issue: session-bootstrap-embeds).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .. import config as runtime_config
from ..constants import ARQUX_DIR, BRAIN_CORTEX, META_BRAIN_CORTEX
from ..cortex_out import CortexOUT
from ..deliberation import reminder
from ..execution import authoritative_execution_key
from ..permissions import PermissionContext
from ..pulse import record_pulse
from ..session_identity import current_session_ref
from ..state import find_workspace_root, list_registered_projects


def _resolve_bootstrap_scope(start: Path) -> tuple[str, Path] | None:
    """Nearest ``.arqux/`` at or above *start*, classified project vs workspace.

    A ``.arqux/`` holding ``brain.cortex`` is a governed project; one holding
    only ``meta-brain.cortex`` is a workspace. The CLOSEST ancestor wins, so
    an explicit path inside a project binds that project even when a
    workspace encloses it — the workspace level is reached only from
    genuinely workspace-level paths (issue: session-bootstrap-resolves-upward;
    previously find_workspace_root ran first and every project path inside a
    workspace resolved to the workspace).
    """
    cursor = start
    # Path already inside a .arqux/ directory (BC-6 parity with
    # find_project_root: never double-nest).
    if cursor.name == ARQUX_DIR:
        if (cursor / BRAIN_CORTEX).exists():
            return ("project", cursor)
        if (cursor / META_BRAIN_CORTEX).exists():
            return ("workspace", cursor)
        return None
    while True:
        candidate = cursor / ARQUX_DIR
        if (candidate / BRAIN_CORTEX).exists():
            return ("project", candidate)
        if (candidate / META_BRAIN_CORTEX).exists():
            return ("workspace", candidate)
        if cursor.parent == cursor:
            return None
        cursor = cursor.parent


#: Head of a CORTEX entry — ``SIGIL:name`` at line start.
_IDENTITY_ENTRY_RE = re.compile(r"(?m)^([A-Z][A-Z0-9]{1,11}):([^\s{:]+)")


def _identity_summary(content: str, path: str | Path | None = None) -> dict[str, list[str]]:
    """sigil → entry names — a bounded contract summary of an identity file.

    GSIG glossary declarations are schema, not contract, and are skipped.
    """
    summary_cap = int(runtime_config.get("bootstrap.identity_summary_cap", path=path))
    summary: dict[str, list[str]] = {}
    count = 0
    for m in _IDENTITY_ENTRY_RE.finditer(content):
        sigil, name = m.group(1), m.group(2)
        if sigil == "GSIG":
            continue
        names = summary.setdefault(sigil, [])
        if name not in names:
            names.append(name)
            count += 1
            if count >= summary_cap:
                break
    return summary


def _identity_reference(
    agent_id: str,
    bases: list[tuple[Path, str]], situation: str = "",
) -> tuple[dict[str, Any], str]:
    """Bounded identity reference for the bootstrap ``cortex_context``.

    The bootstrap payload used to embed the whole ``<agent>.cortex`` file as
    escaped text — several KB per call (issue: session-bootstrap-embeds).
    The reference carries just enough to locate and gauge the contract:
    resolved ``path``, ``source`` and a sigil → entry-names ``contracts``
    summary. Returns ``(reference, source)``; ``source`` is "" when no
    identity file resolved under *bases*.
    """
    from .identity.behavior import summary as _behavior_summary
    for base, source in bases:
        candidate = base / f"{agent_id}.cortex"
        if not candidate.exists():
            continue
        try:
            content = candidate.read_text(encoding="utf-8")
        except OSError:
            continue
        return {
            "agent_id": agent_id,
            "source": source,
            "path": str(candidate),
            "contracts": _identity_summary(content, path=str(candidate)),
            **_behavior_summary(content,limit=3,situation=situation,path=str(candidate)),
        }, source
    return {
        "agent_id": agent_id,
        "source": None,
        "path": None,
        "contracts": {},
    }, ""


def _user_subject() -> str:
    """OS-user profile key for bootstrap injection (BLP-023).

    Resolution mirrors ``user.get``: explicit param is not available at
    bootstrap, so the OS user applies. Any failure yields "" — a missing
    subject must never break bootstrap.
    """
    try:
        from .user.profile import resolve

        return resolve()
    except Exception:  # noqa: BLE001
        return ""


def _user_reference(subject: str, ws_root: Path | None, situation: str = "") -> dict[str, Any]:
    """Bounded user-profile reference for the bootstrap ``cortex_context``.

    Mirrors ``_identity_reference`` for the OS-user artifact: resolved
    ``path``, sigil ``contracts`` summary and at most three ranked
    ``SKL:behavior_`` guidance entries. A missing profile or subject is
    normal — the reference comes back null-shaped, never an error.
    """
    empty: dict[str, Any] = {"user": subject or None, "source": None, "path": None, "contracts": {}}
    if not subject or ws_root is None:
        return empty
    from .identity.behavior import summary as _behavior_summary
    candidate = ws_root / "users" / f"{subject}.cortex"
    if not candidate.exists():
        return empty
    try:
        content = candidate.read_text(encoding="utf-8")
    except OSError:
        return empty
    return {
        "user": subject,
        "source": "workspace",
        "path": str(candidate),
        "contracts": _identity_summary(content, path=str(candidate)),
        **_behavior_summary(content, limit=3, situation=situation, path=str(candidate)),
    }


def _list_projects_from_meta(ws_root: Path) -> list[dict[str, str]]:
    """Extract project DOM entries from the workspace meta-brain.cortex.

    Paths are resolved to absolute so the listing is actionable: a name alone
    forced the agent to search the filesystem for subprojects living outside
    the workspace root (issue 2026-12-01).
    """
    projects = list_registered_projects(ws_root)
    # Fallback: scan subdirectories with .arqux/brain.cortex
    if not projects:
        for child in sorted(ws_root.parent.iterdir()):
            if (child / ARQUX_DIR / BRAIN_CORTEX).exists():
                projects.append({"name": child.name, "path": str(child.resolve())})
    return projects


def _bootstrap_workspace(
    ws_root: Path,
    start: Path,
    agent_id: str,
    ctx: PermissionContext | None,
) -> CortexOUT:
    """Build a workspace-level bootstrap (no project auto-binding)."""
    from ..constants import IDENTITIES_DIR as _IDENTITIES_DIR

    # 1. List projects from meta-brain.
    projects = _list_projects_from_meta(ws_root)
    project_names = [p["name"] for p in projects]

    # 2. List skills.
    skills_dir = ws_root / "skills"
    skills: list[str] = []
    if skills_dir.exists():
        for f in sorted(skills_dir.iterdir()):
            if f.is_file() and f.name.endswith(".skill.md"):
                skills.append(f.stem.removesuffix(".skill"))

    # 3. Resolve the identity contract as a REFERENCE (agent_id + path +
    # contract summary) — embedding the raw file cost several KB per call
    # (issue: session-bootstrap-embeds).
    identity_ref, identity_source = _identity_reference(
        agent_id,
        [
            (ws_root / "identities", "workspace"),
            (_IDENTITIES_DIR, "package"),
        ],
    )

    # 4. Build cortex_context (workspace-level, no project/cycle binding).
    cortex_context: dict[str, Any] = {
        "found": True,
        "kind": "workspace",
        "start": str(start),
        "arqux_path": str(ws_root),
        "project": None,
        "project_path": None,
        "governor": None,
        "cycle": None,
        "cycles": [],
        "projects": project_names,
        "project_entries": projects,
        "agents": [],
        "skills": skills,
        "brain": {},
        "identity": identity_ref,
        "identity_source": identity_source,
        "user": _user_reference(_user_subject(), ws_root),
        "agent_id": agent_id,
    }

    # 5. Build workspace dashboard.
    dashboard_parts: list[str] = []
    dashboard_parts.append("# Session Bootstrap — Workspace")
    dashboard_parts.append("")
    dashboard_parts.append("**STANDBY** — no project auto-selected.")
    dashboard_parts.append(f"**Workspace:** `{ws_root.parent}`")
    dashboard_parts.append(f"**Agent:** `{agent_id}`")
    dashboard_parts.append("")
    dashboard_parts.append("## Available Projects")
    if projects:
        for p in projects:
            if p.get("path"):
                dashboard_parts.append(f"- `{p['name']}` — `{p['path']}`")
            else:
                dashboard_parts.append(f"- `{p['name']}`")
    else:
        dashboard_parts.append("_No projects registered._")
    dashboard_parts.append("")
    dashboard_parts.append("## Skills Available")
    if skills:
        for s in skills:
            dashboard_parts.append(f"- `{s}`")
    else:
        dashboard_parts.append("_No skills installed._")
    dashboard_parts.append("")
    dashboard_parts.append("## Identity")
    dashboard_parts.append(f"Source: `{identity_source or 'none'}`")
    dashboard_parts.append("")
    dashboard_parts.append(
        "**Choose a project** with `session.context.set` "
        "or `project.status` to begin working."
    )

    hcortex_dashboard = "\n".join(dashboard_parts)

    # PULSE.
    _record_bootstrap_pulse(ws_root, ctx, agent_id=agent_id, project="")

    from ..core.protocol import boot_guidance

    return CortexOUT.work(
        f"session.bootstrap ok kind=workspace projects={len(projects)} "
        f"skills={len(skills)}",
        found=True,
        kind="workspace",
        **reminder(ws_root),
        start=str(start),
        agent_id=agent_id,
        cortex_context=cortex_context,
        hcortex_dashboard=hcortex_dashboard,
        **boot_guidance(),
        warnings=[
            "TIMELOG_UNBOUND: bootstrap at workspace level binds no session — "
            "no timelog is recording. When the Architect names a project, call "
            "session.context_set(project, scope) to open the SES before work starts."
        ],
    )


def _bootstrap_project(
    project_arqux: Path,
    start: Path,
    agent_id: str,
    ctx: PermissionContext | None,
) -> CortexOUT:
    """Build a project-level bootstrap.

    Fires when the start path resolves to a project ``.arqux/`` — either a
    standalone project or one nested inside a workspace (the project wins
    over its enclosing workspace; issue: session-bootstrap-resolves-upward).
    """
    from ..constants import CYCLES_DIR as _CYCLES_DIR
    from ..constants import IDENTITIES_DIR as _IDENTITIES_DIR
    from ..state import read_brain as _read_brain

    project_root_parent = project_arqux.parent

    # 1. Read brain.
    fm, sections, raw = _read_brain(project_root_parent)
    project_name = fm.get("project", "") or project_root_parent.name
    governor = fm.get("governor", "")

    # T-017: session-start timelog hygiene gate (event-driven, no daemons).
    # BLP-007: exclude this execution's own open sessions — a stale block of
    # another execution still blocks with the documented remediation.
    from .session_context import (
        _authoritative_execution,
        _hygiene_exclusions,
        timelog_hygiene_gate,
    )
    execution = _authoritative_execution(ctx)
    hygiene_blocked = timelog_hygiene_gate(
        project_root_parent,
        exclude_session_refs=_hygiene_exclusions(project_root_parent, execution),
    )
    if hygiene_blocked is not None:
        return hygiene_blocked

    # 2. List cycles (no auto-selection).
    cycles_base = project_arqux / _CYCLES_DIR
    cycles: list[dict[str, Any]] = []
    if cycles_base.exists():
        for cdir in sorted(cycles_base.iterdir()):
            if not cdir.is_dir():
                continue
            manifest = cdir / "MANIFEST.md"
            cycle_status = ""
            if manifest.exists():
                try:
                    mf_text = manifest.read_text(encoding="utf-8")
                    m = re.search(r"status:\s*[\"']?(\w+)", mf_text)
                    if m:
                        cycle_status = m.group(1)
                except OSError:
                    pass
            cycles.append({"id": cdir.name, "status": cycle_status})

    # 3. Parse bound agents from SESSIONS.
    agents: list[dict[str, str]] = []
    sessions_text = sections.get("SESSIONS", "")
    for line in sessions_text.splitlines():
        line = line.strip()
        if not line.startswith("-"):
            continue
        m = re.search(r"agent=([^\s]+)", line)
        if m:
            agents.append({"agent_id": m.group(1), "raw": line})

    # 4. List skills.
    skills_dir = project_arqux / "skills"
    skills: list[str] = []
    if skills_dir.exists():
        for f in sorted(skills_dir.iterdir()):
            if f.is_file() and f.name.endswith(".skill.md"):
                skills.append(f.stem.removesuffix(".skill"))

    # 5. Resolve the identity contract as a REFERENCE (bounded payload —
    # issue: session-bootstrap-embeds). Identity contracts live at
    # workspace level (AXM:identity_loading), so an enclosing workspace's
    # identities dir is consulted between the project's and the package's.
    identity_bases: list[tuple[Path, str]] = [
        (project_arqux / "identities", "project"),
    ]
    enclosing_ws = find_workspace_root(start=project_root_parent)
    if enclosing_ws is not None:
        identity_bases.append((enclosing_ws / "identities", "workspace"))
    identity_bases.append((_IDENTITIES_DIR, "package"))
    identity_ref, identity_source = _identity_reference(agent_id, identity_bases,project_name+" "+sections.get("FOCUS",""))

    # Build canal-I cortex_context dict.
    cortex_context: dict[str, Any] = {
        "found": True,
        "kind": "project",
        "start": str(start),
        "arqux_path": str(project_arqux),
        "project": project_name,
        "project_path": str(project_root_parent),
        "governor": governor,
        "cycle": None,
        "cycles": cycles,
        "projects": [project_name],
        "agents": agents,
        "skills": skills,
        "brain": {
            "focus": sections.get("FOCUS", ""),
            "objectives": sections.get("OBJECTIVES", ""),
            "active_context": sections.get("ACTIVE_CONTEXT", ""),
            "lessons": sections.get("LESSONS", ""),
            "risks": sections.get("RISKS", ""),
        },
        "identity": identity_ref,
        "identity_source": identity_source,
        "user": _user_reference(
            _user_subject(), enclosing_ws, project_name + " " + sections.get("FOCUS", "")
        ),
        "agent_id": agent_id,
    }

    # REQ-005: surface pending autonomous loops at bootstrap — the same
    # fail-silent dispatcher the governed entry points use. A broken
    # dispatcher must never break bootstrap.
    try:
        from ..loops import dispatch_pending_loops

        cortex_context["pending_loop"] = dispatch_pending_loops(
            project_arqux / "brain.cortex", claimant=agent_id
        )
    except Exception:  # noqa: BLE001
        cortex_context["pending_loop"] = None

    # REQ-007: a fresh agent gets the most relevant lessons at boot —
    # project-brain lessons (local, most recent last) first, then lessons
    # elevated to the workspace meta-brain. Bounded to 5 entries.
    cortex_context["lessons_top"] = _top_lessons(project_arqux, enclosing_ws)

    # Build canal-E hcortex_dashboard markdown.
    dashboard_parts: list[str] = []
    dashboard_parts.append(f"# Session Bootstrap — {project_name}")
    dashboard_parts.append("")
    dashboard_parts.append("**STANDBY** — no cycle auto-selected.")
    dashboard_parts.append(f"**Project:** `{project_name}`")
    dashboard_parts.append(f"**Path:** `{project_root_parent}`")
    dashboard_parts.append(f"**Governor:** `{governor or '(unset)'}`")
    dashboard_parts.append(f"**Agent:** `{agent_id}` (identity: `{identity_source or 'none'}`)")
    dashboard_parts.append("")
    dashboard_parts.append("## Cycles")
    if cycles:
        for c in cycles:
            dashboard_parts.append(
                f"- `{c['id']}` — status: `{c.get('status', '?')}`"
            )
    else:
        dashboard_parts.append("_No cycles yet._")
    dashboard_parts.append("")
    dashboard_parts.append("## Bound Agents")
    if agents:
        for a in agents:
            dashboard_parts.append(f"- `{a['agent_id']}`")
    else:
        dashboard_parts.append("_No agents bound._")
    dashboard_parts.append("")
    dashboard_parts.append("## Skills Available")
    if skills:
        for s in skills:
            dashboard_parts.append(f"- `{s}`")
    else:
        dashboard_parts.append("_No skills installed._")
    dashboard_parts.append("")
    dashboard_parts.append("## Brain Focus")
    focus = sections.get("FOCUS", "").strip()
    dashboard_parts.append(focus if focus else "_(no focus set)_")
    dashboard_parts.append("")

    # REQ-012: discovery pointer — the agent learns what it can call without
    # loading the whole registry; the tier×role matrix is versioned in docs.
    role = cortex_context.get("identity", {}).get("role", "") or "governor"
    dashboard_parts.append("## Discovery")
    dashboard_parts.append(
        f"- Capabilities: `handler.list(tier=NANO|LITE|FULL)` — role `{role}`; "
        "tier×role matrix: `docs/<lang>/referencia/tiers.md`"
    )
    dashboard_parts.append(
        "- Intent guides: `handler.how_to(intent='...')` — omit intent for topics"
    )
    dashboard_parts.append("")

    hcortex_dashboard = "\n".join(dashboard_parts)

    # PULSE.
    _record_bootstrap_pulse(project_arqux, ctx, agent_id=agent_id, project=project_name)

    # BLP-007 BUG-4: project bootstrap must not proceed silently unbound —
    # observe the lifecycle boundary so a bound session registers the work
    # and an unbound one surfaces TIMELOG_UNBOUND with the bind command.
    from ..timelog_capture import observe, unbound_warning

    lifecycle = observe(
        project_root_parent, ctx, event="open",
        operation_ref="session:bootstrap", activity="session:bootstrap",
    )
    warnings = [
        w for w in (unbound_warning(lifecycle, action="session.bootstrap"),) if w
    ]

    from ..core.protocol import boot_guidance

    return CortexOUT.work(
        f"session.bootstrap ok kind=project project={project_name} "
        f"cycles={len(cycles)} agents={len(agents)} skills={len(skills)}",
        found=True,
        kind="project",
        **reminder(project_arqux),
        **({"workspace_reviews":pending} if enclosing_ws and (pending:=reminder(enclosing_ws)) else {}),
        start=str(start),
        agent_id=agent_id,
        cortex_context=cortex_context,
        hcortex_dashboard=hcortex_dashboard,
        lifecycle=lifecycle,
        **boot_guidance(),
        warnings=warnings,
    )


def _lessons_from_brain(brain_path: Path, source: str) -> list[dict[str, str]]:
    """Extract compact lessons from a brain artifact (BLP-011 shared helper)."""
    from ..lessons import lessons_from_brain

    return lessons_from_brain(brain_path, source, max_chars=200)


def _top_lessons(project_arqux: Path, workspace_root: Path | None) -> list[dict[str, str]]:
    """Top lessons: project brain first, meta-brain after."""
    lessons = _lessons_from_brain(project_arqux / "brain.cortex", "project")
    if workspace_root is not None:
        lessons += _lessons_from_brain(
            workspace_root / ".arqux" / "meta-brain.cortex", "workspace"
        )
    top_n = int(runtime_config.get("bootstrap.lessons_top_n", path=project_arqux))
    return lessons[-top_n:]


def bootstrap(
    path: str | None = None,
    *,
    agent_id: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Bootstrap a session — workspace-first, no project/cycle auto-binding.

    AXM:standby_first — the session begins in STANDBY. The bootstrap
    presents the workspace dashboard and available projects without
    auto-selecting any.

    Returns TWO outputs:
    - ``cortex_context`` (dict, canal I): machine-readable context.
    - ``hcortex_dashboard`` (str, canal E): markdown dashboard.

    If no ``.arqux/`` is found, returns an informative message.
    """
    import os as _os
    from pathlib import Path as _Path

    start = _Path(path or _os.getcwd()).resolve()

    # The authenticated context is authoritative.  An explicit agent_id is
    # presentation-only input and must not be allowed to impersonate another
    # identity (BLP-002).
    from .identity.behavior import owner
    authenticated_agent = owner(start,ctx or PermissionContext.from_env()) or "alfred"
    if agent_id and agent_id.casefold() != authenticated_agent.casefold():
        return CortexOUT.error(
            f"requested agent_id={agent_id!r} does not match authenticated agent={authenticated_agent!r}",
            code="IDENTITY_MISMATCH",
        )
    agent_id = authenticated_agent.casefold()

    # Nearest .arqux wins: a path inside a governed project bootstraps THAT
    # project context; only a genuinely workspace-level path (or one inside
    # the workspace but outside every project) binds the workspace level.
    resolved = _resolve_bootstrap_scope(start)
    if resolved is not None:
        kind, arqux_root = resolved
        if kind == "project":
            return _bootstrap_project(arqux_root, start, agent_id, ctx)
        return _bootstrap_workspace(arqux_root, start, agent_id, ctx)

    # No .arqux/ found — informative message, NOT an error.
    return CortexOUT.work(
        f"session.bootstrap ok found=false start={start}",
        found=False,
        kind=None,
        start=str(start),
        cortex_context={"found": False, "start": str(start)},
        hcortex_dashboard=(
            f"# Session Bootstrap\n\n"
            f"**Status:** No `.arqux/` directory found.\n\n"
            f"**Start path:** `{start}`\n\n"
            f"To bootstrap a session, initialise a workspace first:\n\n"
            f"```\n"
            f"arqux workspace init\n"
            f"arqux project init --name <project-name>\n"
            f"```\n"
        ),
        agent_id=agent_id,
    )


def _record_bootstrap_pulse(
    arqux_root: Path,
    ctx: PermissionContext | None,
    *,
    agent_id: str,
    project: str,
) -> None:
    """Append a PULSE event for the bootstrap call (best-effort)."""
    try:
        agent = (ctx or PermissionContext.from_env()).effective_agent
        record_pulse(
            arqux_root,
            task_id="-",
            kind="session_bootstrap",
            agent=agent,
            payload=f"[session.bootstrap] agent={agent_id} project={project}",
            ses_ref=current_session_ref(
                arqux_root, (ctx.execution_key if ctx else None) or authoritative_execution_key()
            ) or None,
        )
    except Exception:  # noqa: BLE001
        pass
