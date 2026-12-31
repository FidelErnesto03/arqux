"""`template` module — governed template surface (CYCLE-26 / BLP-019).

Handlers:
    template.list     — read-only inventory of governance templates (NANO)
    template.get      — read-only template content or metadata (NANO)
    template.refresh  — conditional-mutating preview/apply into
                        ``<ws>/.arqux/templates`` (dry_run defaults true)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import template_store
from ..cortex_out import CortexOUT
from ..permissions import PermissionContext, PermissionDenied


def _root_hint(path: str | None, ctx: PermissionContext | None) -> str | None:
    """Resolve the explicit root hint for a handler call (never cwd)."""
    if path is not None and str(path).strip():
        return str(path)
    if ctx is not None:
        project = getattr(ctx, "project", None)
        if project and str(project).strip():
            candidate = Path(str(project))
            if candidate.exists():
                return str(candidate)
    return None


def _roots_available(root: str | None) -> bool:
    if root is None:
        return False
    roots = template_store.roots_from(root=root)
    return roots.project_root is not None or roots.workspace_root is not None


def _error_from_store(
    exc: template_store.TemplateStoreError,
    *,
    path: str | None = None,
    kind: str | None = None,
    source: str | None = None,
) -> CortexOUT:
    details = dict(exc.details)
    details.pop("next_command", None)
    next_command = str(
        exc.details.get("next_command")
        or (
            f"template.get(kind='{kind}', path='{path}')"
            if kind
            else f"template.list(path='{path or '<workspace|project>'}')"
        )
    )
    fields: dict[str, Any] = {
        "code": exc.code,
        "hint": (
            "Use template.list to see available kinds, aliases and sources; "
            "template.get(kind=...) reads one template and template.refresh "
            "previews materialization of missing workspace copies."
        ),
        "next_command": next_command,
    }
    if kind is not None:
        fields["kind"] = kind
    if source is not None:
        fields["source"] = source
    fields.update(details)
    return CortexOUT.error(exc.message, **fields)


def template_list(
    path: str | None = None,
    include_legacy: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read-only inventory of governance templates with provenance/drift."""
    root = _root_hint(path, ctx)
    if root is None or not _roots_available(root):
        return CortexOUT.error(
            "no root resolved for template.list: pass path pointing at a "
            "governed project or workspace",
            code="TEMPLATE_ROOT_UNRESOLVED",
            next_command="template.list(path='<project|workspace>')",
            hint="The handler never reads cwd; pass path explicitly.",
        )
    try:
        data = template_store.list_templates(
            root=root, include_legacy=bool(include_legacy)
        )
    except template_store.TemplateStoreError as exc:
        return _error_from_store(exc, path=root)
    return CortexOUT.work(
        f"template.list ok kinds={len(data['entries'])}",
        **data,
    )


def template_get(
    kind: str = "",
    source: str = "auto",
    include_content: bool = True,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read one template completely (or metadata only with include_content=false)."""
    if not isinstance(kind, str) or not kind.strip():
        return CortexOUT.error(
            "kind is required; use a canonical kind or an alias",
            code="INVALID_ARGS",
            field="kind",
            kinds=template_store.available_kinds(),
            aliases=template_store.available_aliases(),
            next_command="template.get(kind='blp', path='<project|workspace>')",
            hint="template.list shows every kind and alias with its source/hash.",
        )
    source_norm = str(source or "auto").strip().lower()
    if source_norm not in template_store.VALID_SOURCES:
        return CortexOUT.error(
            f"invalid source {source!r}; valid sources: "
            f"{', '.join(template_store.VALID_SOURCES)}",
            code="TEMPLATE_SOURCE_UNAVAILABLE",
            source=source,
            valid_sources=list(template_store.VALID_SOURCES),
            next_command=f"template.get(kind='{kind}', source='auto', path='<project|workspace>')",
            hint="source must be one of auto|project|workspace|packaged.",
        )
    try:
        canonical_kind = template_store.resolve_kind(kind)
    except template_store.TemplateStoreError as exc:
        exc.details.setdefault("kinds", template_store.available_kinds())
        exc.details.setdefault("aliases", template_store.available_aliases())
        return _error_from_store(exc, path=path, kind=None, source=source_norm)
    root = _root_hint(path, ctx)
    if root is not None and source_norm != "packaged" and not _roots_available(root):
        return CortexOUT.error(
            "no project or workspace root resolved from path for template.get; "
            "pass path pointing at a governed project/workspace (or source='packaged')",
            code="TEMPLATE_ROOT_UNRESOLVED",
            kind=kind,
            source=source_norm,
            next_command=f"template.get(kind='{kind}', path='<project|workspace>')",
            hint="The handler never reads cwd and never accepts arbitrary directories.",
        )
    if root is None and source_norm != "packaged":
        return CortexOUT.error(
            "no root resolved for template.get: pass path pointing at a "
            "governed project or workspace (or source='packaged')",
            code="TEMPLATE_ROOT_UNRESOLVED",
            kind=kind,
            source=source_norm,
            next_command=f"template.get(kind='{kind}', path='<project|workspace>')",
            hint="The handler never reads cwd; pass path explicitly.",
        )
    try:
        res = template_store.resolve(canonical_kind, root=root, source=source_norm)
    except template_store.TemplateStoreError as exc:
        if exc.code == "TEMPLATE_UNKNOWN_KIND":
            exc.details.setdefault("kinds", template_store.available_kinds())
            exc.details.setdefault("aliases", template_store.available_aliases())
        return _error_from_store(exc, path=root, kind=kind, source=source_norm)

    fields: dict[str, Any] = {
        "kind": res.kind,
        "file": res.file,
        "format": res.format,
        "source": res.source,
        "source_requested": source_norm,
        "path": str(res.path),
        "path_rel": res.path_rel,
        "effective_sha256": res.sha256,
        "sha256": res.sha256,
        "packaged_sha256": res.packaged_sha256,
        "override": res.override,
        "differs_from_packaged": res.differs_from_packaged,
        "missing_in_workspace": res.missing_in_workspace,
        "size": res.size,
        "version": res.version,
        "markers": list(res.markers),
        "markers_count": len(res.markers),
        "placeholders_count": res.placeholders_count,
        "next_handlers": list(res.next_handlers),
        "format_contract": template_store.format_contract(res.kind),
        "legacy": res.legacy,
        "aliases": list(res.aliases),
        "include_content": bool(include_content),
        "warnings": template_store.warnings_for(res),
    }
    if include_content:
        fields["content"] = res.content
    return CortexOUT.work(
        f"template.get ok kind={res.kind} source={res.source} size={res.size}",
        **fields,
    )


def template_refresh(
    kind: str = "",
    dry_run: bool = True,
    force: bool = False,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Preview (default) or apply materialization of workspace templates."""
    if ctx is None:
        ctx = PermissionContext.from_env()
    try:
        ctx.check(
            "template.refresh",
            kind=kind,
            dry_run=bool(dry_run),
            force=bool(force),
        )
    except PermissionDenied as exc:
        return CortexOUT.error(
            f"TEMPLATE_WRITE_DENIED: permission denied: {exc.reason}",
            code="PERMISSION_DENIED",
            template_error="TEMPLATE_WRITE_DENIED",
            handler="template.refresh",
            reason=exc.reason,
        )
    root = _root_hint(path, ctx)
    if root is None:
        return CortexOUT.error(
            "no workspace root resolved for template.refresh: pass path "
            "pointing at a governed workspace or a project inside it",
            code="TEMPLATE_ROOT_UNRESOLVED",
            next_command="template.refresh(path='<workspace|project>', dry_run=true)",
            hint="The handler never reads cwd; pass path explicitly.",
        )
    try:
        data = template_store.refresh(
            kind,
            root=root,
            dry_run=bool(dry_run),
            force=bool(force),
        )
    except template_store.TemplateStoreError as exc:
        return _error_from_store(exc, path=root, kind=kind)

    warnings = list(data.get("warnings") or [])
    pulse_event = ""
    if not dry_run:
        pulse_event, pulse_warning = _record_refresh_pulse(
            root_hint=root, ctx=ctx, data=data, force=bool(force)
        )
        if pulse_warning:
            warnings.append(pulse_warning)
    data["pulse_event"] = pulse_event
    data["warnings"] = warnings
    data["agent"] = ctx.effective_agent
    mode = data.get("mode", "preview")
    return CortexOUT.work(
        f"template.refresh ok mode={mode} written={len(data.get('written', []))} "
        f"preserved={len(data.get('preserved', []))}",
        **data,
    )


def _record_refresh_pulse(
    *,
    root_hint: str,
    ctx: PermissionContext,
    data: dict[str, Any],
    force: bool,
) -> tuple[str, str]:
    """Record PULSE ``template_refresh`` for an apply; never fails the apply."""
    try:
        from ..pulse import record_pulse
        from ..state import find_project_root

        found = find_project_root(start=root_hint)
        if found is None:
            return "", (
                "PULSE_NOT_RECORDED: no project root resolved for template.refresh "
                "apply; pass path pointing at a governed project to audit the change."
            )
        project_root = found.parent if found.name == ".arqux" else found
        entries = data.get("entries") or []
        written = list(data.get("written") or [])
        preserved = list(data.get("preserved") or [])
        before = {
            e.get("kind"): e.get("before_sha256", "")
            for e in entries
            if e.get("kind") in written
        }
        after = {
            e.get("kind"): e.get("after_sha256", "")
            for e in entries
            if e.get("kind") in written
        }
        agent = ctx.effective_agent or ctx.agent_id
        payload = (
            f"template_refresh agent={agent} dry_run=false force={str(bool(force)).lower()} "
            f"kinds={','.join(written) or '-'} written={','.join(written) or '-'} "
            f"preserved={','.join(preserved) or '-'} "
            f"hashes_before={before} hashes_after={after}"
        )
        event_id = record_pulse(
            project_root,
            task_id="-",
            kind="template_refresh",
            agent=agent,
            payload=payload,
        )
        return event_id, ""
    except Exception as exc:  # noqa: BLE001 — audit failure never undoes apply
        return "", f"PULSE_NOT_RECORDED: {exc}"


# Backward-friendly names for direct imports.
list_templates = template_list
get_template = template_get
refresh_templates = template_refresh


handler_schemas: list[dict[str, Any]] = [
    {
        "name": "template.list",
        "fn": template_list,
        "description": (
            "Read-only NANO inventory of governance templates (BLP, cycle "
            "manifest, task, identity, brain, etc.) with effective source "
            "(project > workspace > packaged), sha256, override/divergence "
            "state, missing_in_workspace, size, markers_count and warnings "
            "CODE_TEMPLATE_STALE/CODE_TEMPLATE_MISSING_IN_WORKSPACE. Never "
            "writes or emits PULSE."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Project or workspace path used to resolve project/workspace template roots.",
                },
                "include_legacy": {
                    "type": "boolean",
                    "default": False,
                    "description": "Include legacy kinds (brain_md, brain_yaml).",
                },
            },
        },
    },
    {
        "name": "template.get",
        "fn": template_get,
        "description": (
            "Read-only NANO retrieval of one governance template by kind or "
            "alias (blp/blueprint/plantilla, manifest/ciclo/manifiesto, "
            "task/tarea, identity/identidad, ...). Returns provenance, hashes, "
            "markers, next_handlers and format_contract plus the full content "
            "unless include_content=false (metadata only for agent budget). "
            "source=auto|project|workspace|packaged. Never writes or emits PULSE."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "kind": {
                    "type": "string",
                    "description": "Template kind or alias (e.g. 'blp', 'cycle_manifest', 'task', 'identity').",
                },
                "source": {
                    "type": "string",
                    "enum": ["auto", "project", "workspace", "packaged"],
                    "default": "auto",
                    "description": "Explicit source or auto (canonical precedence per kind).",
                },
                "include_content": {
                    "type": "boolean",
                    "default": True,
                    "description": "When false return only metadata/markers/next_handlers/size.",
                },
                "path": {
                    "type": "string",
                    "description": "Project or workspace path used to resolve template roots.",
                },
            },
            "required": ["kind"],
        },
    },
    {
        "name": "template.refresh",
        "fn": template_refresh,
        "description": (
            "Conditional-mutating governed materialization of packaged "
            "templates into <ws>/.arqux/templates. dry_run=true (default) "
            "previews missing/equal/divergent overrides for every role; "
            "dry_run=false applies for governor/executor (auditor denied), "
            "materializes missing files, requires force=true to replace a "
            "divergent override (TEMPLATE_OVERRIDE_DIFF), writes atomically "
            "sealed/LF with backup and records PULSE template_refresh. Never "
            "writes project overrides or learn-policies."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "kind": {
                    "type": "string",
                    "default": "",
                    "description": "Optional kind/alias or comma-separated list; empty means all non-legacy kinds.",
                },
                "dry_run": {
                    "type": "boolean",
                    "default": True,
                    "description": "Preview only (default true). Set false to apply.",
                },
                "force": {
                    "type": "boolean",
                    "default": False,
                    "description": "Allow replacing a workspace override that differs from the packaged template.",
                },
                "path": {
                    "type": "string",
                    "description": "Workspace or project path used to resolve <ws>/.arqux/templates.",
                },
            },
        },
    },
]
