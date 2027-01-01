"""`project` module — project-level governance.

Handlers:
    project.init     — initialize .arqux/ in a project, register in workspace
    project.bind     — bind an agent identity to the current project (writes to brain SESSIONS)
    project.unbind   — release an agent binding (marks session as released in brain)
    project.status   — active project status (cycles, tasks, agents, brain version)
    project.lessons  — list lessons local to current project (from brain LESSONS section)
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

from .. import template_store
from ..constants import (
    ARQUX_DIR,
    BRAIN_CORTEX,
    BRAIN_SECTION_LESSONS,
    BRAIN_SECTION_SESSIONS,
    CYCLES_DIR,
    META_BRAIN_CORTEX,
    OUT_WORK,
    PORTAL_INFRA_LOCKS,
)
from ..cortex_out import CortexOUT
from ..permissions import PermissionContext
from ..sessions import add_session_to_brain, remove_session_from_brain
from ..state import (
    cortex_write,
    crud_add,
    crud_read,
    crud_update,
    find_project_root,
    find_workspace_root,
    list_registered_projects,
    read_brain,
)
from ..sync import _normalize_dom_name, sync_brain


def _project_not_found(start_path: str | None) -> CortexOUT:
    """``NOT_FOUND`` that points at registered projects sharing the name.

    The caller usually guessed ``<workspace>/<name>``; a subproject living
    under another project (e.g. ``EXPERTA/subproyectos/<name>``) must be
    suggested by its registered absolute path instead of leaving a bare error
    (issue 2026-12-01).
    """
    start = Path(start_path).resolve() if start_path else Path.cwd().resolve()
    requested = start.name.casefold()
    suggestions: list[dict[str, str]] = []
    ws_root = find_workspace_root(start=start) or find_workspace_root()
    if ws_root is not None and requested:
        for entry in list_registered_projects(ws_root):
            path = entry.get("path", "")
            if entry["name"].casefold() == requested or (
                path and Path(path).name.casefold() == requested
            ):
                suggestions.append(entry)
    message = "no project initialized"
    if suggestions:
        hints = "; ".join(
            f"{p['name']} is registered at {p['path']}" for p in suggestions
        )
        message = (
            f"no project initialized at {start}: {hints}. "
            "Pass the registered path explicitly."
        )
    return CortexOUT.error(
        message,
        code="NOT_FOUND",
        start=str(start),
        suggestions=suggestions,
    )


def init_project(
    name: str,
    path: str | None = None,
    seed: str | None = None,
    verbose: bool = False,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Initialize `.<product>/` in a project directory and register it in the workspace.

    One-step initialization:
    1. Creates .arqux/ skeleton (manifest, cycles dir)
    2. Registers project in workspace projects index
    3. If `seed` is provided, writes it directly as brain.cortex
       (pre-populated with FCS, OBJ, RSK, KNW, etc.)
    4. Detects pre-existing context and emits seed instructions if no seed given
    """
    target = Path(path or os.getcwd()).resolve()
    gov_dir = target / ARQUX_DIR
    # Resolve the caller once, here: downstream handlers receive this ctx and
    # must not fall back to an environment that may carry no identity.
    if ctx is None:
        ctx = PermissionContext.from_env()
    if str(ctx.agent_id or "").strip().lower() in ("", "anonymous"):
        return CortexOUT.error(
            "project.init requires a resolved actor: set ARQUX_AGENT_ID first",
            code="NO_IDENTITY",
        )
    # Create .arqux/ skeleton.
    gov_dir.mkdir(parents=True, exist_ok=True)
    (gov_dir / CYCLES_DIR).mkdir(exist_ok=True)
    (gov_dir / "packages").mkdir(exist_ok=True)

    # Copy learn-policies.cortex template for learning engine (single store:
    # learn_policies = project > packaged, never workspace).
    try:
        policy_res = template_store.resolve("learn_policies", root=target)
    except template_store.TemplateStoreError as exc:
        return CortexOUT.error(
            f"learn-policies template unavailable: {exc.message}. Inspect with "
            "template.get(kind='learn_policies').",
            code=exc.code,
            hint="template.get(kind='learn_policies', path=<project>)",
            next_command=f"template.get(kind='learn_policies', path='{target}')",
        )
    dst = gov_dir / "learn-policies.cortex"
    if not dst.exists():
        from ..newlines import write_text_lf
        from ..security import seal_cortex_text

        write_text_lf(dst, seal_cortex_text(policy_res.content))

    # Register in workspace projects index (real DOM:<name> entry).
    ws_root = find_workspace_root(start=target)
    registered = (
        _register_in_workspace(ws_root, name, target)
        if ws_root is not None
        else False
    )

    if seed:
        # One-step: seed content provided — write directly as brain.cortex.
        result = cortex_write(gov_dir / BRAIN_CORTEX, seed)
        if "error" in result:
            raise RuntimeError(f"brain.cortex seed write rejected: {result['error']}")

        # Update meta-brain with cross-project knowledge.
        if ws_root is not None:
            _update_meta_brain(ws_root, name, str(target), seed)

        # P1-D: auto-create cycle if specified.
        if cycle:
            try:
                from .cycle import create_cycle
                create_cycle(name=cycle, path=str(target), ctx=ctx)
            except Exception:
                pass  # cycle creation is best-effort
        return CortexOUT.work(
            f"project.init ok name={name} path={gov_dir} brain=seeded",
            project=name,
            path=str(gov_dir),
            registered_in_workspace=registered,
            brain="seeded",
        )

    # No seed: write the level-2 starter brain from the resolved brain
    # template (validator-clean: FCS/OBJ/WRK populated) and detect context.
    agent_id = (ctx or PermissionContext.from_env()).agent_id
    try:
        seed_text = _default_brain_seed(name, agent_id, root=target)
    except template_store.TemplateStoreError as exc:
        return CortexOUT.error(
            f"brain template unavailable: {exc.message}. Inspect with "
            "template.get(kind='brain') and preview materialization with "
            "template.refresh(dry_run=true).",
            code=exc.code,
            hint="template.get(kind='brain', path=<project>)",
            next_command=f"template.get(kind='brain', path='{target}')",
        )
    result = cortex_write(gov_dir / BRAIN_CORTEX, seed_text)
    if "error" in result:
        raise RuntimeError(f"brain.cortex template write rejected: {result['error']}")

    # Detect pre-existing project context and build seed instructions.
    seed_notes = _detect_project_context(target)

    response = CortexOUT.work(
        f"project.init ok name={name} path={gov_dir}",
        project=name,
        path=str(gov_dir),
        registered_in_workspace=registered,
    )

    if seed_notes:
        seed_block = "\n".join(seed_notes)
        response = CortexOUT(
            profile=response.profile,
            message=response.message + "\n" + seed_block,
            fields=response.fields,
        )

    return response


def _detect_project_context(project_root: Path) -> list[str]:
    """Scan project for pre-existing context and return explicit seed instructions.

    Returns a list of CORTEX-formatted lines instructing the agent to study the
    project thoroughly and build a complete brain.cortex with ALL sections
    populated. The brain replaces the manifest, critical guidelines, lessons,
    and technical directives for the project.
    """
    notes: list[str] = []
    ctx_items: list[str] = []

    # 1. Detect NOMOS legacy brain.
    nomos_brain = project_root / ".cortex" / "brain.cortex"
    if nomos_brain.exists():
        ctx_items.append("  - Read .cortex/brain.cortex (NOMOS legacy) for axioms, risks, objectives")

    # 2. Detect documentation files.
    for doc_name in ("AGENTS.md", "README.md"):
        if (project_root / doc_name).exists():
            ctx_items.append(f"  - Read {doc_name} for project purpose, conventions, protocols")

    # 3. Detect tech stack.
    for fname in ("pyproject.toml", "package.json", "Cargo.toml", "go.mod", "composer.json"):
        if (project_root / fname).exists():
            ctx_items.append(f"  - Read {fname} for language, framework, dependencies")

    # 4. Detect source structure.
    for src_dir in ("src", "lib", "app", "backend", "frontend"):
        if (project_root / src_dir).is_dir():
            ctx_items.append(f"  - Scan {src_dir}/ for architecture patterns, module structure")

    notes.append("")
    notes.append("# -- BRAIN SEEDING: BUILD COMPLETE PROJECT BRAIN --")
    notes.append("")
    notes.append("STP:build_brain{")
    notes.append('  step:"1 - STUDY the project thoroughly",')
    notes.append('  sources:')
    if ctx_items:
        notes.extend(ctx_items)
    else:
        notes.append('    "(no pre-existing context found — study project structure)"')
    notes.append("")
    notes.append('  step:"2 - BUILD brain.cortex content with ALL sections below",')
    notes.append('  format:"Canonical CODEC-CORTEX sigil with $0 glossary",')
    notes.append('  sections:')
    notes.append('    $1:  IDENTITY')
    notes.append('      ARQX:artifact{level, name, usage, kind, version, last_writer, updated}')
    notes.append('      IDN:project{name, product, version, purpose}')
    notes.append('      IDN:governor{name, level, project}')
    notes.append('      DOM:scope{name, area, purpose}')
    notes.append('')
    notes.append('    $2:  AXIOMS')
    notes.append('      AXM:name{rule text, severity, survive}')
    notes.append('      Project behavioral axioms: rules imposed by the project')
    notes.append('      or elevated by forced learning. Each brain is unique.')
    notes.append('')
    notes.append('    $3:  KNOWLEDGE')
    notes.append('      KNW:stack{name, topic, content, status}')
    notes.append('      KNW:architecture{name, topic, content, status}')
    notes.append('      KNW:dependencies{name, topic, content, status}')
    notes.append('      CRITICAL: this section replaces the project manifest.')
    notes.append('      Populate with:')
    notes.append('        - Technology stack (languages, frameworks, databases, runtimes)')
    notes.append('        - Architecture patterns (layers, modules, communication)')
    notes.append('        - External and internal dependencies')
    notes.append('        - Conventions, coding standards, and project-specific guidelines')
    notes.append('')
    notes.append('    $4:  RISKS')
    notes.append('      RSK:risk{name, risk, impact, mitigation, status, survive}')
    notes.append('      LIM:limit / CNST:constraint / PFL:profile — same section.')
    notes.append('      Known risks from NOMOS brain or discovered during study.')
    notes.append('      Extract at least: description, impact (high/medium/low),')
    notes.append('      mitigation strategy. Empty entries ("-") are NOT acceptable.')
    notes.append('')
    notes.append('    $5:  FOCUS')
    notes.append('      FCS:current{name, what, priority, status, survive}')
    notes.append('      One-sentence active focus for the project.')
    notes.append('')
    notes.append('    $6:  OBJECTIVES')
    notes.append('      OBJ:name{name, goal, status, success, survive}')
    notes.append('      Active goals with measurable success criteria.')
    notes.append('')
    notes.append('    $7:  ACTIVE_CONTEXT')
    notes.append('      WRK:current{name, phase, current, blocked, survive}')
    notes.append('      HND:<target>{from, to, task, note} — pending handoffs.')
    notes.append('      Current execution phase and state.')
    notes.append('')
    notes.append('    $8:  LESSONS')
    notes.append('      LNG:name{name, type, cause, lesson, prevention}')
    notes.append('      Known lessons from previous work. Extract from NOMOS brain')
    notes.append('      or leave empty if none exist yet.')
    notes.append('')
    notes.append('    $9:  LOOPS')
    notes.append('      LOOP:name{state, phases, recurrence, next} — autonomous loops.')
    notes.append('')
    notes.append('    $10: SESSIONS')
    notes.append('      SES:agent{name, input, output, outcome, date}')
    notes.append('      Initial session: the governor adopting the project.')
    notes.append('      Session events (AUD/DEC/ERR) live in the session timelog')
    notes.append('      $5 EVENTS — never in the brain.')
    notes.append('')
    notes.append('  step:"3 - CALL project.init with the built content",')
    notes.append('  action:"project.init(name=..., path=..., seed=<built_content>)",')
    notes.append('  validator:"status must be one of: current, specification, planned,')
    notes.append('            future, experimental, deprecated, blocked, done"')
    notes.append('  validator:"survive must be one of: min, recovery, work, full"')
    notes.append('  validator:"every entry requires a name field (W001)"')
    notes.append('  warning:"Do NOT use cortex.write for governance files. Use project.init.',)
    notes.append('            The seed content is written directly to brain.cortex",')
    notes.append('  warning:"Do NOT skip sections. Empty sections should have # (empty) placeholder",')
    notes.append('  warning:"Do NOT edit .cortex/ NOMOS brain — leave it intact",')
    notes.append('')
    notes.append('  !canonical_rule{')
    notes.append('    "Every governed project MUST have its own .arqux/ directory."')
    notes.append('    "project.init creates it automatically."')
    notes.append('    "A project without .arqux/ is NOT under Arqux governance."')
    notes.append('  }')
    notes.append('  !identities_scope{')
    notes.append('    "Agent identities live ONLY at workspace level."')
    notes.append('    "Path: <workspace>/.arqux/identities/<agent>.cortex"')
    notes.append('    "Projects do NOT have their own identities/ directory."')
    notes.append('    "If you see identities inside a project .arqux/, they are ERRONEOUS."')
    notes.append('  }')
    notes.append("}")
    notes.append("")
    notes.append("# -- END BRAIN SEEDING INSTRUCTIONS --")

    return notes


def bind(
    agent_id: str,
    role: str,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Bind an agent identity to the current project with a role.

    Writes a session entry to the brain's SESSIONS section. The brain is the
    shared project mind — every agent bound to the project reads the same
    SESSIONS section to know who else is active.
    """
    root = find_project_root(start=path)
    if root is None:
        return _project_not_found(path)

    add_session_to_brain(root, agent_id, role)

    sync_brain(root, "project.bind", detail=f"agent {agent_id} bound as {role}")

    return CortexOUT.work(
        f"project.bind ok agent={agent_id} role={role} (session recorded in brain)",
        agent_id=agent_id,
        role=role,
    )


def unbind(agent_id: str, path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    """Release an agent binding from the current project.

    Marks the session as released in the brain's SESSIONS section. The entry
    is preserved for history; only the `status=active` flag changes.
    """
    root = find_project_root(start=path)
    if root is None:
        return _project_not_found(path)

    result = remove_session_from_brain(root, agent_id)
    if result == "not_found":
        return CortexOUT.work(
            f"project.unbind ok agent={agent_id} (no active session)",
            agent_id=agent_id,
        )

    return CortexOUT.work(
        f"project.unbind ok agent={agent_id} (session released in brain)",
        agent_id=agent_id,
    )


def status(path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    """Active project status: cycles, tasks, agents, brain version.

    The brain version is the optimistic-lock counter — every mutation bumps
    it. Agents reading the brain should check the version before writing.
    """
    root = find_project_root(start=path)
    if root is None:
        return _project_not_found(path)

    cycles_dir = root / CYCLES_DIR
    cycles = sorted(p.name for p in cycles_dir.iterdir()) if cycles_dir.exists() else []

    fm, sections, _ = read_brain(root)
    sessions_raw = sections.get(BRAIN_SECTION_SESSIONS, "")
    active_agents = sum(1 for ln in sessions_raw.splitlines() if "status=active" in ln)
    brain_version = fm.get("brain_version", "0")

    return CortexOUT.profile(
        OUT_WORK,
        f"project={root.parent.name} cycles={len(cycles)} active_agents={active_agents} "
        f"brain_version={brain_version}",
        project=str(root.parent),
        cycles=len(cycles),
        active_agents=active_agents,
        brain_version=brain_version,
        shared_mind=str(root / BRAIN_CORTEX),
    )


def lessons(path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    """List lessons local to the current project.

    Reads from the brain's LESSONS section. These are CONTEXTUAL lessons —
    they apply to this project only. Behavioral lessons (how a role should
    act regardless of project) live in the identity's `.cortex`, not here.
    """
    root = find_project_root(start=path)
    if root is None:
        return _project_not_found(path)

    fm, sections, _ = read_brain(root)
    lessons_raw = sections.get(BRAIN_SECTION_LESSONS, "").strip()
    lesson_lines = [ln for ln in lessons_raw.splitlines() if ln.strip()]

    return CortexOUT.work(
        f"contextual_lessons={len(lesson_lines)} (project lessons, including legacy behavioral LNG)",
        count=len(lesson_lines),
        kind="contextual",
        brain_path=str(root / BRAIN_CORTEX),
    )


def _update_meta_brain(ws_root: Path, name: str, path_str: str, seed: str) -> None:
    """Update meta-brain with cross-project knowledge from a new project."""
    from ..constants import META_BRAIN_CORTEX

    meta_path = ws_root / META_BRAIN_CORTEX
    if not meta_path.exists():
        return

    domain = ""
    stack = ""
    for line in seed.splitlines():
        if "DOM:area" in line or "DOM:scope" in line:
            m = __import__("re").search(r'purpose:"([^"]+)"', line)
            if m:
                domain = m.group(1)[:80]
        if "KNW:stack" in line:
            m = __import__("re").search(r'tech:"([^"]+)"', line)
            if m:
                stack = m.group(1)[:80]

    key = name.replace("-", "_").replace(" ", "_")
    entry = f"DOM:{key}{{name:\"{name}\", path:\"{path_str}\", domain:\"{domain}\", stack:\"{stack}\"}}"
    with meta_path.open("a", encoding="utf-8") as f:
        f.write(f"\n{entry}\n")


_BRAIN_TEMPLATE = "brain.cortex"

def _default_brain_seed(
    name: str,
    agent_id: str,
    *,
    root: str | Path | None = None,
) -> str:
    """Return the starter brain from the resolved ``brain`` template.

    The template is validator-clean out of the box (FCS/OBJ/WRK populated).
    ``__PROJECT__``/``__GOVERNOR__`` tokens are substituted here. Resolution
    uses the canonical store (project > workspace > packaged); no root =>
    packaged only.
    """
    resolved = template_store.resolve("brain", root=root)
    text = resolved.content
    today = time.strftime("%Y-%m-%d", time.gmtime())
    return (
        text.replace("__PROJECT__", name)
        .replace("__GOVERNOR__", agent_id)
        .replace("__DATE__", today)
    )


def _register_in_workspace(ws_root: Path, name: str, target: Path) -> bool:
    """Upsert ``DOM:<name>`` into the workspace meta-brain REGISTRY.

    Canon (GRADIENT-12 / G-8): the project registry lives in
    ``meta-brain.cortex`` — the standalone ``projects.cortex`` index is
    retired and must never be recreated. Returns True only when the DOM
    entry is actually present afterwards —
    ``registered_in_workspace`` stays honest.
    """
    dom_name = _normalize_dom_name(name)
    meta_brain = ws_root / META_BRAIN_CORTEX
    if not meta_brain.exists():
        return False
    try:
        from ..core.state._crud import crud_section_id_for_title
        reg_sec = next(
            (s for s in (
                crud_section_id_for_title(meta_brain, t)
                for t in ("REGISTRY", "PROJECTS", "DOMAINS")
            ) if s),
            "$10",
        )
        existing = crud_read(meta_brain, f"{reg_sec}/DOM:{dom_name}")
        if existing.get("entries"):
            result = crud_update(
                meta_brain, f"{reg_sec}/DOM:{dom_name}",
                set_={"path": str(target), "status": "current"}, force=True,
            )
        else:
            result = crud_add(
                meta_brain, reg_sec, "DOM", dom_name,
                {"name": name, "path": str(target), "status": "current"},
                create_section=True, section_title="REGISTRY", force=True,
            )
        if "error" in result:
            return False
        check = crud_read(meta_brain, f"{reg_sec}/DOM:{dom_name}")
        return any(e.get("name") == dom_name for e in check.get("entries", []))
    except Exception:
        return False


def _lock_target(lock_path: Path) -> Path:
    name = lock_path.name
    if name.endswith(".lock"):
        return lock_path.with_name(name[:-5])
    return lock_path


def _is_hidden_infra_lock(lock_path: Path) -> bool:
    name = lock_path.name
    # Hidden sidecar locks like .sessions.lock/.cycles.lock are infra.
    if name.startswith(".") and name.endswith(".lock"):
        return True
    # Runtime/infra lock files with no governed target artifact.
    return name in PORTAL_INFRA_LOCKS


def _cycle_is_closed(project_root: Path, cycle_id: str) -> bool:
    try:
        from ..timelog_capture import cycle_is_closed
        return cycle_is_closed(project_root, cycle_id)
    except Exception:
        manifest = project_root / ARQUX_DIR / CYCLES_DIR / cycle_id / "MANIFEST.md"
        try:
            return "status: closed" in manifest.read_text(encoding="utf-8")
        except Exception:
            return False


def _blueprint_status(bp_path: Path) -> str:
    try:
        text = bp_path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""
    m = re.search(r'^status:\s*"?([^"\n]+)"?', text, re.M)
    return (m.group(1).strip().lower() if m else "")


def _classify_lock(lock_path: Path, project_root: Path) -> tuple[bool, str]:
    """Return (safe_to_clean, reason). Conservative by default."""
    if _is_hidden_infra_lock(lock_path):
        return False, "infra_lock"
    target = _lock_target(lock_path)
    if not target.exists():
        return True, "orphan_lock_target_missing"

    # BLP lock: clean if BLP terminal or cycle closed.
    if target.suffix == ".md" and target.name.startswith("BLP-"):
        status = _blueprint_status(target)
        if status in {"done", "cancelled", "canceled"}:
            return True, f"terminal_blueprint:{status}"
        cycle_id = target.parent.parent.name  # .../cycles/CYCLE-X/blueprints/BLP-*.md
        if cycle_id.startswith("CYCLE-") and _cycle_is_closed(project_root, cycle_id):
            return True, f"closed_cycle:{cycle_id}"
        return False, "active_blueprint"

    # Any lock inside a closed cycle is safe residue if target exists but cycle immutable.
    parts = lock_path.relative_to(project_root).parts
    if CYCLES_DIR in parts:
        try:
            cidx = parts.index(CYCLES_DIR)
            cycle_id = parts[cidx + 1]
            if cycle_id.startswith("CYCLE-") and _cycle_is_closed(project_root, cycle_id):
                return True, f"closed_cycle:{cycle_id}"
        except Exception:
            pass

    # Timelog lock: safe only when target session is closed.
    if target.suffix == ".cortex" and "/timelog/" in str(lock_path).replace("\\", "/"):
        try:
            text = target.read_text(encoding="utf-8", errors="ignore")
            if re.search(r'^state:\s*"?closed"?', text, re.M):
                return True, "closed_timelog"
        except Exception:
            pass
        return False, "active_or_unknown_timelog"

    return False, "active_or_unknown_target"


def collect_project_lock_hygiene(project_root: Path) -> dict:
    arqux_dir = project_root / ARQUX_DIR
    candidates = []
    skipped = []
    if not arqux_dir.exists():
        return {"candidates": [], "skipped": [], "bytes_reclaimable": 0}
    for lock_path in sorted(arqux_dir.rglob("*.lock")):
        if lock_path.is_dir():
            continue
        safe, reason = _classify_lock(lock_path, project_root)
        try:
            size = lock_path.stat().st_size
        except OSError:
            size = 0
        rec = {
            "path": str(lock_path),
            "rel": str(lock_path.relative_to(project_root)),
            "reason": reason,
            "bytes": size,
        }
        if safe:
            candidates.append(rec)
        else:
            skipped.append(rec)
    return {
        "candidates": candidates,
        "skipped": skipped,
        "bytes_reclaimable": sum(c["bytes"] for c in candidates),
    }


def hygiene(
    path: str | None = None,
    dry_run: bool = True,
    force: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Clean safe lock sidecar residue in a project."""
    root = find_project_root(start=path)
    if root is None:
        return _project_not_found(path)
    project_root = root.parent if root.name == ARQUX_DIR else root

    report = collect_project_lock_hygiene(project_root)
    candidates = report["candidates"]
    removed = []
    errors = []
    if not dry_run:
        if not force:
            return CortexOUT.error(
                "dry_run=false requires force=true for project.hygiene",
                code="INVALID_ARGS",
            )
        for rec in candidates:
            p = Path(rec["path"])
            try:
                p.unlink(missing_ok=True)
                removed.append(rec)
            except Exception as exc:
                errors.append({"path": rec["rel"], "error": str(exc)})

    bytes_reclaimed = sum(r["bytes"] for r in removed)
    mode = "dry-run" if dry_run else "apply"
    msg = (
        f"project.hygiene {mode} candidates={len(candidates)} removed={len(removed)} "
        f"skipped={len(report['skipped'])} reclaimable={report['bytes_reclaimable']}"
    )
    return CortexOUT.work(
        msg,
        mode=mode,
        project_root=str(project_root),
        candidates=candidates,
        removed=removed,
        skipped=report["skipped"],
        errors=errors,
        bytes_reclaimable=report["bytes_reclaimable"],
        bytes_reclaimed=bytes_reclaimed,
    )


handler_schemas = [
    {"name": "project.init", "fn": init_project, "description": "Initialize .arqux/ in a project directory and register it in the\nworkspace.", "input_schema": {"type": "object", "properties": {"name": {"type": "string", "description": "Project name"}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}, "seed": {"type": "string", "description": "Optional pre-prepared brain.cortex CORTEX content.\nWhen provided, writes it directly as brain.cortex in one step.\nUse when the agent has already studied the project context\nand can provide FCS, OBJ, RSK, KNW, etc. directly."}, "cycle": {"type": "string", "description": "Optional cycle name to auto-create after project init (P1-D)."}}, "required": ["name"]}},
    {"name": "project.bind", "fn": bind, "description": "Bind an agent identity to the current project with a role.", "input_schema": {"type": "object", "properties": {"agent_id": {"type": "string"}, "role": {"type": "string", "enum": ["governor", "executor", "auditor"]}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}, "required": ["agent_id", "role"]}},
    {"name": "project.unbind", "fn": unbind, "description": "Release an agent binding from the current project.", "input_schema": {"type": "object", "properties": {"agent_id": {"type": "string"}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}, "required": ["agent_id"]}},
    {"name": "project.status", "fn": status, "description": "Active project status (cycles, tasks, agents).", "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}}},
    {"name": "project.lessons", "fn": lessons, "description": "List lessons local to the current project.", "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}}},
    {"name": "project.hygiene", "fn": hygiene, "description": "Scan/clean safe lock sidecar residue in a project. dry_run=true by default; apply requires dry_run=false and force=true. Cleans orphan .lock files and locks for terminal BLPs/closed cycles; skips active infra/unknown locks.", "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Path to project root. Defaults to cwd."}, "dry_run": {"type": "boolean", "default": True}, "force": {"type": "boolean", "default": False}}, "required": []}},
]
