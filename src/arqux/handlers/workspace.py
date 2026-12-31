"""`workspace` module — workspace-level governance.

Handlers:
    workspace.init     — initialize .arqux/ at workspace root
    workspace.status   — workspace status (OUT-MIN by default)
    workspace.lessons  — lessons elevated to the meta-brain
"""

from __future__ import annotations

import os
from pathlib import Path

from .. import template_store
from ..constants import (
    ARQUX_DIR,
    META_BRAIN_CORTEX,
    OUT_AUDIT,
    OUT_MIN,
    ROLE_GOVERNOR,
)
from ..cortex_out import CortexOUT
from ..permissions import PermissionContext, promote_first_governor
from ..state import (
    cortex_write,
    find_workspace_root,
    list_registered_projects,
)


def init_workspace(
    path: str | None = None,
    verbose: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Initialize a workspace root.

    Creates `.<product>/` at the given path (default: cwd) with:
        - meta-brain.cortex / meta-brain.md (cross-project knowledge)

    Does NOT overwrite existing meta-brain. Does NOT create manifest or
    projects index — all workspace state lives in meta-brain.

    The first agent to call this on a fresh workspace is implicitly promoted
    to governor (bootstrap case).

    P0-A PATCH (2026-07-12): Copy the meta-brain.cortex template directly
    instead of calling write_meta_brain() with a minimal dict. This preserves
    the $2/DOM:arqux entry that the brain-sync helper expects.
    """
    target = Path(path or os.getcwd()).resolve()
    gov_dir = target / ARQUX_DIR

    # Bootstrap: first caller becomes governor.
    if ctx is None:
        ctx = PermissionContext.from_env()
    if ctx.role != ROLE_GOVERNOR:
        ctx = promote_first_governor(ctx.agent_id)
    # A bootstrap is still a governed write: the caller must be a named actor,
    # not an unconfigured process. Without an identity there is nobody to
    # attribute the workspace's creation to. This runs BEFORE any mkdir so a
    # rejected bootstrap leaves no residue behind.
    if str(ctx.agent_id or "").strip().lower() in ("", "anonymous"):
        return CortexOUT.error(
            "workspace.init requires a resolved actor: set ARQUX_AGENT_ID "
            "before bootstrapping a workspace",
            code="NO_IDENTITY",
        )

    gov_dir.mkdir(parents=True, exist_ok=True)
    (gov_dir / "packages").mkdir(exist_ok=True)

    # Copy AGENTS.md template to workspace root for agent discovery (single
    # template store resolver; canonical order workspace > project > packaged).
    try:
        agents_res = template_store.resolve("agents", root=target)
    except template_store.TemplateStoreError as exc:
        return CortexOUT.error(
            f"AGENTS template unavailable: {exc.message}. Inspect with "
            "template.get(kind='agents').",
            code=exc.code,
            hint="template.get(kind='agents', path=<workspace>)",
            next_command=f"template.get(kind='agents', path='{target}')",
        )
    agents_dst = target / "AGENTS.md"
    if not agents_dst.exists():
        from ..newlines import write_text_lf

        write_text_lf(agents_dst, agents_res.content)

    # P0-A FIX: Copy meta-brain template directly (preserves $2/DOM:arqux).
    meta_brain_path = gov_dir / META_BRAIN_CORTEX
    if not meta_brain_path.exists():
        try:
            meta_res = template_store.resolve("meta_brain", root=target)
        except template_store.TemplateStoreError as exc:
            return CortexOUT.error(
                f"meta-brain template unavailable: {exc.message}. Inspect with "
                "template.get(kind='meta_brain').",
                code=exc.code,
                hint="template.get(kind='meta_brain', path=<workspace>)",
                next_command=f"template.get(kind='meta_brain', path='{target}')",
            )
        result = cortex_write(meta_brain_path, meta_res.content)
        if "error" in result:
            raise RuntimeError(f"meta-brain write rejected: {result['error']}")

    # GRADIENT-12/G-8: the project index lives in meta-brain REGISTRY —
    # the standalone projects.cortex pair is retired (write_projects_index
    # kept importable for legacy tooling, never invoked on init).

    # Copy identity templates to .arqux/identities/ for behavioral evolution.
    identities_src = Path(__file__).resolve().parent.parent / "identities"
    if identities_src.is_dir():
        identities_dst = gov_dir / "identities"
        identities_dst.mkdir(exist_ok=True)
        for src in identities_src.glob("*.cortex"):
            dst = identities_dst / src.name
            if not dst.exists():
                from ..newlines import write_text_lf
                from ..security import seal_cortex_text

                write_text_lf(dst, seal_cortex_text(src.read_text(encoding="utf-8")))

    # Copy learn-policies.cortex template to .arqux/ (learn_policies =
    # project > packaged; never workspace override).
    try:
        policy_res = template_store.resolve("learn_policies", root=target)
    except template_store.TemplateStoreError as exc:
        return CortexOUT.error(
            f"learn-policies template unavailable: {exc.message}. Inspect with "
            "template.get(kind='learn_policies').",
            code=exc.code,
            hint="template.get(kind='learn_policies', path=<workspace>)",
            next_command=f"template.get(kind='learn_policies', path='{target}')",
        )
    policy_dst = gov_dir / "learn-policies.cortex"
    if not policy_dst.exists():
        from ..newlines import write_text_lf
        from ..security import seal_cortex_text

        write_text_lf(policy_dst, seal_cortex_text(policy_res.content))

    # Materialize the full packaged template set into .arqux/templates/ using
    # the store inventory (includes TASK_TEMPLATE.md and previously missing
    # files; skips AGENTS.md which lives at workspace root and legacy task.*).
    template_store.materialize_missing_packaged(target)

    # Create skill management directories.
    (gov_dir / "skills" / "originals").mkdir(parents=True, exist_ok=True)
    skills_src = Path(__file__).resolve().parent.parent / "skills"
    if skills_src.is_dir():
        skills_dst = gov_dir / "skills"
        skills_dst.mkdir(exist_ok=True)
        for src in skills_src.glob("*.skill.md"):
            dst = skills_dst / src.name
            if not dst.exists():
                dst.write_bytes(src.read_bytes())

    # Workflows library archived 2026-11-20 (dormant + redundant with
    # protocol/blueprint skills and handler guides); not copied to new workspaces.

    profile = OUT_AUDIT if verbose else OUT_MIN
    return CortexOUT.profile(
        profile,
        f"workspace.init ok path={gov_dir} governor={ctx.agent_id}",
        workspace=str(gov_dir),
        governor=ctx.agent_id,
    )


def status(verbose: bool = False, dashboard: bool = False, path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    """Workspace status. Returns projects, cycles count, governor."""
    if dashboard:
        from ..dashboard import build_dashboard
        return build_dashboard(path=path, fmt="hcortex")

    root = find_workspace_root(start=path)
    if root is None:
        return CortexOUT.error("workspace not initialized", code="NOT_FOUND")

    manifest_path = root / META_BRAIN_CORTEX  # workspace root is .arqux/
    meta_brain_path = root / META_BRAIN_CORTEX
    # projects.cortex/projects_index was retired by GRADIENT-12. The live
    # registry is the meta-brain REGISTRY section; report that instead of the
    # retired artifact so health does not warn forever on a missing file.
    registered = list_registered_projects(root)

    profile = OUT_AUDIT if verbose else OUT_MIN
    from ..core.protocol import boot_guidance

    return CortexOUT.profile(
        profile,
        f"workspace={root.parent.name} manifest={manifest_path.exists()} "
        f"registry={len(registered)} meta_brain={meta_brain_path.exists()}",
        workspace=str(root),
        manifest=manifest_path.exists(),
        projects_index=bool(registered),
        registry_projects=len(registered),
        meta_brain=meta_brain_path.exists(),
        **boot_guidance(),
    )


def lessons(
    project: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """List lessons elevated to the workspace meta-brain (read-only)."""
    root = find_workspace_root(start=path)
    if root is None:
        return CortexOUT.error("workspace not initialized", code="NOT_FOUND")
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 0):
        return CortexOUT.error("limit must be a non-negative integer", code="INVALID_ARGS")
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        return CortexOUT.error("offset must be a non-negative integer", code="INVALID_ARGS")

    meta_brain_path = root / META_BRAIN_CORTEX
    if not meta_brain_path.exists():
        return CortexOUT.work(
            "no meta-brain yet", path=str(meta_brain_path),
            count=0, total=0, entries=[], returned=0, offset=offset, limit=limit,
            filter_project=project or "*",
        )

    from ..lessons import lessons_from_brain

    items = lessons_from_brain(
        meta_brain_path,
        "workspace",
        max_chars=None,
        include_metadata=True,
        include_knw=True,
    )
    if project:
        wanted = str(project).strip().casefold()
        items = [
            item for item in items
            if str(item.get("source_project") or "").strip().casefold() == wanted
        ]
    total = len(items)
    end = None if limit is None else offset + limit
    page = items[offset:end]
    return CortexOUT.work(
        f"workspace.lessons ok count={total} returned={len(page)}",
        path=str(meta_brain_path),
        filter_project=project or "*",
        count=total,
        total=total,
        entries=page,
        returned=len(page),
        offset=offset,
        limit=limit,
    )


def _workspace_project_roots(ws_root: Path) -> list[Path]:
    """Discover governed project roots under the workspace container."""
    container = ws_root.parent
    roots: list[Path] = []
    seen: set[Path] = set()
    for brain in container.rglob("brain.cortex"):
        # project brain is .../<project>/.arqux/brain.cortex
        try:
            if brain.parent.name != ARQUX_DIR:
                continue
            proj = brain.parent.parent.resolve()
        except Exception:
            continue
        if proj in seen:
            continue
        # Skip workspace root itself (it has meta-brain, not project brain normally)
        if (proj / ARQUX_DIR / META_BRAIN_CORTEX).exists() and not (proj / ARQUX_DIR / "cycles").exists():
            # heuristic: workspace meta root
            pass
        seen.add(proj)
        roots.append(proj)
    return sorted(roots)


def hygiene(
    path: str | None = None,
    dry_run: bool = True,
    force: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Scan/clean safe lock sidecar residue across workspace projects."""
    root = find_workspace_root(start=path)
    if root is None:
        return CortexOUT.error("workspace not initialized", code="NOT_FOUND")
    if not dry_run and not force:
        return CortexOUT.error(
            "dry_run=false requires force=true for workspace.hygiene",
            code="INVALID_ARGS",
        )

    from .project import collect_project_lock_hygiene

    projects = _workspace_project_roots(root)
    all_candidates = []
    all_removed = []
    all_skipped = []
    all_errors = []
    per_project = []
    for proj in projects:
        report = collect_project_lock_hygiene(proj)
        removed = []
        errors = []
        if not dry_run:
            for rec in report["candidates"]:
                p = Path(rec["path"])
                try:
                    p.unlink(missing_ok=True)
                    removed.append(rec)
                except Exception as exc:
                    errors.append({"path": rec["rel"], "project": str(proj), "error": str(exc)})
        all_candidates.extend([{**c, "project": str(proj)} for c in report["candidates"]])
        all_removed.extend([{**r, "project": str(proj)} for r in removed])
        all_skipped.extend([{**s, "project": str(proj)} for s in report["skipped"]])
        all_errors.extend(errors)
        per_project.append({
            "project": str(proj),
            "candidates": len(report["candidates"]),
            "removed": len(removed),
            "skipped": len(report["skipped"]),
            "bytes_reclaimable": report["bytes_reclaimable"],
        })

    mode = "dry-run" if dry_run else "apply"
    return CortexOUT.work(
        f"workspace.hygiene {mode} projects={len(projects)} candidates={len(all_candidates)} "
        f"removed={len(all_removed)} skipped={len(all_skipped)}",
        mode=mode,
        workspace_root=str(root.parent),
        projects_scanned=len(projects),
        per_project=per_project,
        candidates=all_candidates,
        removed=all_removed,
        skipped=all_skipped,
        errors=all_errors,
        bytes_reclaimable=sum(c.get("bytes", 0) for c in all_candidates),
        bytes_reclaimed=sum(r.get("bytes", 0) for r in all_removed),
    )


handler_schemas = [
    {"name": "workspace.init", "fn": init_workspace, "description": "Initialize .arqux/ at the workspace root.", "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Path to initialize as workspace root. Defaults to cwd."}}}},
    {"name": "workspace.status", "fn": status, "description": "Workspace status (OUT-MIN by default). Use --dashboard for rich output.", "input_schema": {"type": "object", "properties": {"verbose": {"type": "boolean", "default": False}, "dashboard": {"type": "boolean", "default": False, "description": "Show visual workspace dashboard."}, "path": {"type": "string", "description": "Path to workspace root. Defaults to cwd."}}}},
    {"name": "workspace.lessons", "fn": lessons, "description": "List lessons elevated to the meta-brain (LNG entries with source_project; legacy markdown fallback). Read-only with optional project filter and pagination.", "input_schema": {"type": "object", "properties": {"project": {"type": "string", "description": "Filter lessons by source project (case-insensitive)."}, "limit": {"type": "integer", "minimum": 0, "description": "Pagination limit (optional)."}, "offset": {"type": "integer", "minimum": 0, "default": 0, "description": "Pagination offset (default 0)."}, "path": {"type": "string", "description": "Path to workspace root. Defaults to cwd."}}}},
    {"name": "workspace.hygiene", "fn": hygiene, "description": "Scan/clean safe lock sidecar residue across governed projects in the workspace. dry_run=true by default; apply requires dry_run=false and force=true.", "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Path inside workspace. Defaults to cwd."}, "dry_run": {"type": "boolean", "default": True}, "force": {"type": "boolean", "default": False}}, "required": []}},
]
