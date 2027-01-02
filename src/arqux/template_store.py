"""Unified governed template store (CYCLE-26 / BLP-019).

Single resolver for every governance template ArqUX ships or an operator
overrides. Consumers never walk the filesystem looking for ``templates/``:
they call :func:`resolve`, :func:`list_templates` or :func:`refresh`.

Precedence is canonical per kind (``project > workspace > packaged``) with
the documented exception ``learn_policies`` (``project > packaged`` — never
workspace, per canon). Roots come from an explicit ``root`` / ``project_root``
/ ``workspace_root``; helpers invoked with no root resolve ONLY the packaged
templates (deterministic, never ``Path.cwd()``).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .constants import (
    ARQUX_DIR,
    BRAIN_CORTEX,
    META_BRAIN_CORTEX,
    PACKAGE_ROOT,
    TEMPLATES_DIR,
)

DEFAULT_SCOPE_ORDER: tuple[str, ...] = ("project", "workspace", "packaged")
VALID_SOURCES: tuple[str, ...] = ("auto", "project", "workspace", "packaged")

MARKER_FILE = "TASK_TEMPLATE.md"

_SECTION_MARKER_RE = re.compile(r"<!--\s*((?:BLP|CYCLE|TASK):[A-Za-z0-9_.]+)\s*-->")
_LEGACY_INTEGRITY_RE = re.compile(r"\A# \$INTEGRITY:[^\n]*\n?")
_PLACEHOLDER_RE = re.compile(r"(?<!\w)_([\w¿¡][\w\s\-/.,;:¿?!¡()]*?)_(?!\w)")
_YAML_VERSION_RE = re.compile(r"^version:\s*\"?([^\"\n]+)\"?\s*$", re.MULTILINE)


@dataclass(frozen=True)
class TemplateKind:
    """One governed template kind in the closed allowlist."""

    kind: str
    file: str
    aliases: tuple[str, ...]
    format: str = "markdown"
    scope_order: tuple[str, ...] = DEFAULT_SCOPE_ORDER
    next_handlers: tuple[str, ...] = ()
    legacy: bool = False
    project_rel_dir: str = f"{ARQUX_DIR}/templates"
    workspace_rel_dir: str = f"{ARQUX_DIR}/templates"
    materialize_workspace: bool = True


KINDS: dict[str, TemplateKind] = {
    "blp": TemplateKind(
        "blp",
        "BLP_TEMPLATE.md",
        ("blp", "blueprint", "plantilla"),
        format="markdown",
        next_handlers=("blueprint.create", "blueprint.synthesize", "blueprint.update"),
    ),
    "cycle_manifest": TemplateKind(
        "cycle_manifest",
        "CYCLE_MANIFEST_TEMPLATE.md",
        ("cycle_manifest", "manifest", "ciclo", "manifiesto"),
        format="markdown",
        next_handlers=("cycle.synthesize", "cycle.update", "cycle.read"),
    ),
    "task": TemplateKind(
        "task",
        MARKER_FILE,
        ("task", "tarea", "ad hoc"),
        format="markdown",
        next_handlers=("task.create", "task.claim", "task.complete"),
    ),
    "identity": TemplateKind(
        "identity",
        "identity.cortex",
        ("identity", "identidad"),
        format="cortex",
        next_handlers=("identity.edit",),
    ),
    "learn_policies": TemplateKind(
        "learn_policies",
        "learn-policies.cortex",
        ("learn_policies", "learn-policies", "politicas"),
        format="cortex",
        scope_order=("project", "packaged"),
        next_handlers=("cortex.learn",),
        project_rel_dir=ARQUX_DIR,
    ),
    "config": TemplateKind(
        "config",
        "config.cortex",
        ("config", "configuracion", "configuration"),
        format="cortex",
        scope_order=("workspace", "packaged"),
        next_handlers=("config.list", "config.get", "config.set", "config.validate"),
        project_rel_dir=ARQUX_DIR,
        workspace_rel_dir=ARQUX_DIR,
        materialize_workspace=False,
    ),
    "delegation_envelope": TemplateKind(
        "delegation_envelope",
        "delegation-envelope.cortex",
        ("delegation_envelope", "delegation", "envelope"),
        format="cortex",
        next_handlers=("session.handoff",),
    ),
    "brain": TemplateKind(
        "brain",
        "brain.cortex",
        ("brain",),
        format="cortex",
        next_handlers=("project.init",),
    ),
    "meta_brain": TemplateKind(
        "meta_brain",
        "meta-brain.cortex",
        ("meta_brain", "meta-brain"),
        format="cortex",
        next_handlers=("workspace.init",),
    ),
    "quickstart_es": TemplateKind(
        "quickstart_es",
        "EMPIEZA-AQUI.es.md",
        ("quickstart_es", "quickstart", "empieza"),
        format="markdown",
        scope_order=("workspace", "packaged"),
        next_handlers=("quickstart",),
    ),
    "quickstart_en": TemplateKind(
        "quickstart_en",
        "EMPIEZA-AQUI.en.md",
        ("quickstart_en", "quickstart-en", "empieza-en"),
        format="markdown",
        scope_order=("workspace", "packaged"),
        next_handlers=("quickstart",),
    ),
    "agents": TemplateKind(
        "agents",
        "AGENTS.md",
        ("agents", "kernel", "agents_md", "agents-md"),
        format="markdown",
        scope_order=("workspace", "project", "packaged"),
        next_handlers=("agents.render",),
        project_rel_dir=ARQUX_DIR,
        workspace_rel_dir="",
        materialize_workspace=False,
    ),
    "agents_lite": TemplateKind(
        "agents_lite",
        "AGENTS.lite.md",
        ("agents_lite", "agents-lite", "agents lite"),
        format="markdown",
        scope_order=("workspace", "packaged"),
        next_handlers=("agents.render",),
    ),
    "agents_full": TemplateKind(
        "agents_full",
        "AGENTS.full.md",
        ("agents_full", "agents-full", "agents full"),
        format="markdown",
        scope_order=("workspace", "packaged"),
        next_handlers=("agents.render",),
    ),
    "brain_md": TemplateKind(
        "brain_md",
        "brain.md",
        ("brain_md", "brain-md"),
        format="markdown",
        legacy=True,
    ),
    "brain_yaml": TemplateKind(
        "brain_yaml",
        "brain.yaml",
        ("brain_yaml", "brain-yaml"),
        format="yaml",
        legacy=True,
    ),
}


class TemplateStoreError(Exception):
    """Actionable template-store failure with a stable code."""

    def __init__(self, code: str, message: str, **details: Any) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details


@dataclass(frozen=True)
class ResolvedTemplate:
    """One resolved template with provenance, hash and drift status."""

    kind: str
    file: str
    source: str
    path: Path
    path_rel: str
    content: str
    sha256: str
    packaged_sha256: str
    differs_from_packaged: bool
    override: bool
    format: str
    version: str
    markers: tuple[str, ...]
    placeholders_count: int
    missing_in_workspace: bool
    size: int
    next_handlers: tuple[str, ...]
    legacy: bool
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class Roots:
    """Canonical roots resolved for one store call."""

    project_root: Path | None
    workspace_root: Path | None


def _norm(value: str) -> str:
    return " ".join(str(value).strip().casefold().split()).replace("_", "-")


_ALIAS_INDEX: dict[str, str] = {}
for _kind_key, _kind_spec in KINDS.items():
    for _alias in (_kind_key, *_kind_spec.aliases):
        _ALIAS_INDEX.setdefault(_norm(_alias), _kind_key)


def available_kinds(include_legacy: bool = False) -> list[str]:
    return [
        kind for kind, spec in KINDS.items()
        if include_legacy or not spec.legacy
    ]


def available_aliases(include_legacy: bool = False) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for kind, spec in KINDS.items():
        if spec.legacy and not include_legacy:
            continue
        out[kind] = list(spec.aliases)
    return out


def resolve_kind(value: str) -> str:
    """Resolve a kind name or alias; reject anything outside the allowlist."""
    if not isinstance(value, str) or not value.strip():
        raise TemplateStoreError(
            "TEMPLATE_UNKNOWN_KIND",
            "template kind is required",
            kinds=available_kinds(),
            aliases=available_aliases(),
        )
    canonical = _ALIAS_INDEX.get(_norm(value))
    if canonical is None:
        raise TemplateStoreError(
            "TEMPLATE_UNKNOWN_KIND",
            f"unknown template kind: {value!r}",
            kinds=available_kinds(),
            aliases=available_aliases(),
            requested=value,
        )
    return canonical


def _get_spec(kind: str) -> TemplateKind:
    return KINDS[resolve_kind(kind)]


def _resolve_dir(value: str | Path) -> Path:
    p = Path(value).expanduser()
    try:
        return p.resolve()
    except OSError:
        return p.absolute()


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _project_root_from_path(path: str | Path) -> Path | None:
    p = _resolve_dir(path)
    if p.is_file():
        p = p.parent
    if p.name == ARQUX_DIR and (p / BRAIN_CORTEX).is_file():
        return p.parent
    try:
        from .state import find_project_root

        found = find_project_root(start=p)
    except Exception:  # noqa: BLE001 — discovery is best-effort
        found = None
    if found is not None:
        found_dir = _resolve_dir(found)
        return found_dir.parent if found_dir.name == ARQUX_DIR else found_dir
    arqux_dir = p if p.name == ARQUX_DIR else p / ARQUX_DIR
    if arqux_dir.is_dir() and (arqux_dir / "templates").is_dir():
        # A workspace .arqux/ carries meta-brain.cortex and no brain.cortex:
        # it is not a project root even though it has templates/.
        is_workspace_only = (arqux_dir / META_BRAIN_CORTEX).is_file() and not (
            arqux_dir / BRAIN_CORTEX
        ).is_file()
        if is_workspace_only:
            return None
        return p.parent if p.name == ARQUX_DIR else p
    return None


def _workspace_root_from_path(path: str | Path) -> Path | None:
    p = _resolve_dir(path)
    if p.is_file():
        p = p.parent
    try:
        from .state import find_workspace_root

        found = find_workspace_root(start=p)
    except Exception:  # noqa: BLE001 — discovery is best-effort
        found = None
    if found is None:
        return None
    found_dir = _resolve_dir(found)
    return found_dir.parent if found_dir.name == ARQUX_DIR else found_dir


def roots_from(
    root: str | Path | None = None,
    *,
    project_root: str | Path | None = None,
    workspace_root: str | Path | None = None,
) -> Roots:
    """Resolve canonical project/workspace roots from explicit inputs only."""
    project: Path | None = None
    workspace: Path | None = None
    if project_root is not None:
        p = _resolve_dir(project_root)
        project = p.parent if p.name == ARQUX_DIR else p
    if workspace_root is not None:
        w = _resolve_dir(workspace_root)
        workspace = w.parent if w.name == ARQUX_DIR else w
    if root is not None:
        if project is None:
            project = _project_root_from_path(root)
        if workspace is None:
            workspace = _workspace_root_from_path(root)
    if root is None and project_root is not None and workspace is None:
        workspace = _workspace_root_from_path(project)
    return Roots(project_root=project, workspace_root=workspace)


def _guard_path(candidate: Path, allowed_dir: Path, root_marker: Path) -> None:
    root_real = root_marker.resolve()
    allowed_real = allowed_dir.resolve()
    if not _is_within(allowed_real, root_real):
        raise TemplateStoreError(
            "TEMPLATE_SOURCE_UNAVAILABLE",
            f"template directory escapes its canonical root: {allowed_dir}",
            path=str(allowed_dir),
            reason="path_outside_root",
        )
    candidate_real = candidate.resolve()
    if not _is_within(candidate_real, allowed_real):
        raise TemplateStoreError(
            "TEMPLATE_SOURCE_UNAVAILABLE",
            f"template path escapes its canonical directory: {candidate}",
            path=str(candidate),
            reason="path_outside_root",
        )


def _candidate_path(spec: TemplateKind, source: str, roots: Roots) -> Path | None:
    if source == "packaged":
        allowed = TEMPLATES_DIR
        candidate = allowed / spec.file
        _guard_path(candidate, allowed, PACKAGE_ROOT)
        return candidate if candidate.is_file() else None
    if source == "project":
        if "project" not in spec.scope_order or roots.project_root is None:
            return None
        allowed = roots.project_root / spec.project_rel_dir
        candidate = allowed / spec.file
        _guard_path(candidate, allowed, roots.project_root)
        return candidate if candidate.is_file() else None
    if source == "workspace":
        if "workspace" not in spec.scope_order or roots.workspace_root is None:
            return None
        if spec.workspace_rel_dir:
            allowed = roots.workspace_root / spec.workspace_rel_dir
        else:
            allowed = roots.workspace_root
        candidate = allowed / spec.file
        _guard_path(candidate, allowed, roots.workspace_root)
        return candidate if candidate.is_file() else None
    raise TemplateStoreError(
        "TEMPLATE_SOURCE_UNAVAILABLE",
        f"invalid template source: {source!r}",
        source=source,
        valid_sources=list(VALID_SOURCES),
    )


def _read_template(path: Path) -> tuple[str, bytes]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise TemplateStoreError(
            "TEMPLATE_NOT_FOUND",
            f"cannot read template {path}: {exc}",
            path=str(path),
        ) from exc
    return raw.decode("utf-8", errors="replace"), raw


def _strip_integrity(text: str) -> str:
    while text.startswith("# $INTEGRITY:"):
        text = _LEGACY_INTEGRITY_RE.sub("", text, count=1)
    return text


def _normalized_text(text: str, fmt: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if fmt == "cortex":
        text = _strip_integrity(text)
    return text


def _content_digest(text: str, fmt: str) -> str:
    return hashlib.sha256(_normalized_text(text, fmt).encode("utf-8")).hexdigest()


def _raw_digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _extract_markers(text: str) -> tuple[str, ...]:
    return tuple(_SECTION_MARKER_RE.findall(text))


def _placeholder_count(text: str) -> int:
    return len(_PLACEHOLDER_RE.findall(text))


def _frontmatter_version(text: str) -> str:
    if not text.startswith("---"):
        return ""
    head = text.split("---", 2)
    if len(head) < 3:
        return ""
    match = _YAML_VERSION_RE.search(head[1])
    return match.group(1).strip() if match else ""


def _path_rel(spec: TemplateKind, source: str, path: Path, roots: Roots) -> str:
    base: Path | None = None
    if source == "project" and roots.project_root is not None:
        base = roots.project_root
    elif source == "workspace" and roots.workspace_root is not None:
        base = roots.workspace_root
    elif source == "packaged":
        base = PACKAGE_ROOT
    if base is not None:
        try:
            return path.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            pass
    return path.name


def _packaged_info(spec: TemplateKind) -> tuple[Path | None, str, str]:
    """Return (path, text, raw_sha256) of the packaged copy, or Nones."""
    try:
        candidate = _candidate_path(spec, "packaged", Roots(None, None))
    except TemplateStoreError:
        raise
    if candidate is None:
        return None, "", ""
    text, raw = _read_template(candidate)
    return candidate, text, _raw_digest(raw)


def _resolve_spec(spec: TemplateKind, roots: Roots, source: str) -> ResolvedTemplate:
    if source not in VALID_SOURCES:
        raise TemplateStoreError(
            "TEMPLATE_SOURCE_UNAVAILABLE",
            f"invalid template source: {source!r}",
            kind=spec.kind,
            source=source,
            valid_sources=list(VALID_SOURCES),
        )
    pkg_path, pkg_text, pkg_raw_sha = _packaged_info(spec)
    chosen_path: Path | None = None
    chosen_source: str | None = None
    if source == "auto":
        for candidate_source in spec.scope_order:
            candidate = _candidate_path(spec, candidate_source, roots)
            if candidate is not None:
                chosen_path = candidate
                chosen_source = candidate_source
                break
        if chosen_path is None or chosen_source is None:
            raise TemplateStoreError(
                "TEMPLATE_NOT_FOUND",
                f"template {spec.file} not found for kind {spec.kind} "
                f"(scope {', '.join(spec.scope_order)})",
                kind=spec.kind,
                file=spec.file,
                scope_order=list(spec.scope_order),
                next_command=f"template.refresh(kind='{spec.kind}', dry_run=true)",
            )
    else:
        if source not in spec.scope_order:
            raise TemplateStoreError(
                "TEMPLATE_SOURCE_UNAVAILABLE",
                f"source {source!r} is not available for kind {spec.kind!r} "
                f"(scope: {' > '.join(spec.scope_order)})",
                kind=spec.kind,
                source=source,
                scope_order=list(spec.scope_order),
                next_command="template.list(path=...)",
            )
        candidate = _candidate_path(spec, source, roots)
        if candidate is None:
            reason = (
                "no root resolved"
                if (source == "project" and roots.project_root is None)
                or (source == "workspace" and roots.workspace_root is None)
                else f"{source} template not present"
            )
            raise TemplateStoreError(
                "TEMPLATE_SOURCE_UNAVAILABLE",
                f"source {source!r} unavailable for kind {spec.kind!r}: {reason}",
                kind=spec.kind,
                source=source,
                file=spec.file,
                reason=reason,
                next_command="template.list(path=...)",
            )
        chosen_path = candidate
        chosen_source = source

    content, raw = _read_template(chosen_path)
    raw_sha = _raw_digest(raw)
    differs = bool(pkg_raw_sha) and (
        _content_digest(content, spec.format) != _content_digest(pkg_text, spec.format)
    )
    if pkg_path is None:
        differs = False

    missing_in_workspace = False
    if roots.workspace_root is not None and "workspace" in spec.scope_order:
        ws_candidate = _candidate_path(spec, "workspace", roots)
        missing_in_workspace = ws_candidate is None

    markers = _extract_markers(content)
    return ResolvedTemplate(
        kind=spec.kind,
        file=spec.file,
        source=chosen_source,
        path=chosen_path,
        path_rel=_path_rel(spec, chosen_source, chosen_path, roots),
        content=content,
        sha256=raw_sha,
        packaged_sha256=pkg_raw_sha,
        differs_from_packaged=differs,
        override=chosen_source != "packaged",
        format=spec.format,
        version=_frontmatter_version(content),
        markers=markers,
        placeholders_count=_placeholder_count(content),
        missing_in_workspace=missing_in_workspace,
        size=len(raw),
        next_handlers=spec.next_handlers,
        legacy=spec.legacy,
        aliases=spec.aliases,
    )


def resolve(
    kind: str,
    *,
    root: str | Path | None = None,
    project_root: str | Path | None = None,
    workspace_root: str | Path | None = None,
    source: str = "auto",
) -> ResolvedTemplate:
    """Resolve one template kind through the single canonical resolver."""
    spec = _get_spec(kind)
    roots = roots_from(
        root=root, project_root=project_root, workspace_root=workspace_root
    )
    return _resolve_spec(spec, roots, source)


def format_contract(kind: str, spec: TemplateKind | None = None) -> str:
    spec = spec or _get_spec(kind)
    nexts = ", ".join(spec.next_handlers) or "handler.list"
    return (
        f"{spec.format} template {spec.file} (kind={spec.kind}); "
        f"consume via {nexts}"
    )


def warnings_for(res: ResolvedTemplate) -> list[str]:
    warnings: list[str] = []
    if res.differs_from_packaged:
        warnings.append(
            f"CODE_TEMPLATE_STALE: kind={res.kind} source={res.source} "
            f"path={res.path_rel} override differs from the packaged template "
            "(may be a customization or an outdated version); inspect with "
            f"template.get(kind='{res.kind}') and preview with "
            "template.refresh(dry_run=true)"
        )
    if res.missing_in_workspace:
        warnings.append(
            f"CODE_TEMPLATE_MISSING_IN_WORKSPACE: kind={res.kind} "
            f"file={res.file} is missing from <ws>/.arqux/templates; run "
            "template.refresh(dry_run=true) to preview materialization"
        )
    return warnings


def list_templates(
    root: str | Path | None = None,
    *,
    project_root: str | Path | None = None,
    workspace_root: str | Path | None = None,
    include_legacy: bool = False,
) -> dict[str, Any]:
    """Return the deterministic inventory with provenance and drift warnings."""
    roots = roots_from(
        root=root, project_root=project_root, workspace_root=workspace_root
    )
    entries: list[dict[str, Any]] = []
    warnings: list[str] = []
    by_source = {"project": 0, "workspace": 0, "packaged": 0}
    for spec in KINDS.values():
        if spec.legacy and not include_legacy:
            continue
        try:
            res = _resolve_spec(spec, roots, "auto")
        except TemplateStoreError as exc:
            entries.append(
                {
                    "kind": spec.kind,
                    "file": spec.file,
                    "format": spec.format,
                    "effective_source": "missing",
                    "effective_sha256": "",
                    "packaged_sha256": "",
                    "override": False,
                    "differs_from_packaged": False,
                    "missing_in_workspace": False,
                    "size": 0,
                    "markers_count": 0,
                    "legacy": spec.legacy,
                    "aliases": list(spec.aliases),
                    "error": exc.code,
                    "message": exc.message,
                }
            )
            warnings.append(
                f"CODE_TEMPLATE_STALE: kind={spec.kind} unavailable ({exc.code})"
            )
            continue
        by_source[res.source] = by_source.get(res.source, 0) + 1
        entries.append(
            {
                "kind": res.kind,
                "file": res.file,
                "format": res.format,
                "effective_source": res.source,
                "effective_sha256": res.sha256,
                "packaged_sha256": res.packaged_sha256,
                "override": res.override,
                "differs_from_packaged": res.differs_from_packaged,
                "missing_in_workspace": res.missing_in_workspace,
                "size": res.size,
                "markers_count": len(res.markers),
                "markers": list(res.markers),
                "placeholders_count": res.placeholders_count,
                "next_handlers": list(res.next_handlers),
                "legacy": res.legacy,
                "aliases": list(res.aliases),
            }
        )
        warnings.extend(warnings_for(res))
    counts = {
        "total": len(entries),
        "by_source": by_source,
        "overrides": sum(1 for e in entries if e.get("override")),
        "differs_from_packaged": sum(
            1 for e in entries if e.get("differs_from_packaged")
        ),
        "missing_in_workspace": sum(
            1 for e in entries if e.get("missing_in_workspace")
        ),
        "legacy": sum(1 for e in entries if e.get("legacy")),
    }
    return {
        "entries": entries,
        "counts": counts,
        "warnings": warnings,
        "include_legacy": include_legacy,
        "project_root": str(roots.project_root) if roots.project_root else "",
        "workspace_root": str(roots.workspace_root) if roots.workspace_root else "",
    }


def _write_template_atomic(dest: Path, text: str, fmt: str) -> str | None:
    """Atomically write a template as sealed/LF UTF-8, with .bak backup.

    Returns the backup path when an existing destination was replaced.
    """
    import contextlib
    import os
    import shutil
    import tempfile

    from .newlines import to_lf
    from .security import seal_cortex_text

    body = to_lf(text)
    if fmt == "cortex":
        body = seal_cortex_text(body)
    backup: str | None = None
    if dest.exists():
        backup_path = str(dest) + ".bak"
        try:
            shutil.copy2(dest, backup_path)
            backup = backup_path
        except OSError:
            backup = None
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        dir=str(dest.parent), prefix=dest.name + ".", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
        if dest.exists():
            with contextlib.suppress(OSError):
                os.chmod(tmp_path, os.stat(dest).st_mode)
        os.replace(tmp_path, dest)
    except OSError:
        with contextlib.suppress(OSError):
            os.remove(tmp_path)
        raise
    return backup


def _workspace_templates_dir(roots: Roots) -> tuple[Path, Path]:
    if roots.workspace_root is None:
        raise TemplateStoreError(
            "TEMPLATE_ROOT_UNRESOLVED",
            "workspace root could not be resolved: pass path pointing at a "
            "governed workspace (or a project inside it)",
            next_command="template.refresh(path='<workspace|project>')",
        )
    ws_root = roots.workspace_root
    templates_dir = ws_root / ARQUX_DIR / "templates"
    try:
        ws_real = ws_root.resolve()
        dir_real = templates_dir.resolve()
    except OSError as exc:
        raise TemplateStoreError(
            "TEMPLATE_ROOT_UNRESOLVED",
            f"cannot resolve workspace templates root: {exc}",
            path=str(templates_dir),
        ) from exc
    if not _is_within(dir_real, ws_real):
        raise TemplateStoreError(
            "TEMPLATE_SOURCE_UNAVAILABLE",
            f"workspace templates directory escapes workspace root: {templates_dir}",
            path=str(templates_dir),
            reason="path_outside_root",
        )
    return templates_dir, ws_root


def _target_specs(target_kinds: Any) -> list[TemplateKind]:
    tokens: list[str] = []
    if target_kinds is None:
        return [s for s in KINDS.values() if not s.legacy]
    if isinstance(target_kinds, str):
        tokens = [t.strip() for t in target_kinds.split(",") if t.strip()]
    else:
        tokens = [str(t).strip() for t in target_kinds if str(t).strip()]
    if not tokens:
        return [s for s in KINDS.values() if not s.legacy]
    specs: list[TemplateKind] = []
    for token in tokens:
        spec = _get_spec(token)
        if spec not in specs:
            specs.append(spec)
    return specs


def refresh(
    target_kinds: Any = None,
    root: str | Path | None = None,
    *,
    project_root: str | Path | None = None,
    workspace_root: str | Path | None = None,
    dry_run: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    """Plan or apply materialization of packaged templates into the workspace.

    Writes exclusively under ``<ws>/.arqux/templates``; missing files are
    materialized without ``force``; a divergent override is preserved and
    requires ``force=True`` (``TEMPLATE_OVERRIDE_DIFF``). Never emits PULSE
    (the handler does, on apply only).
    """
    roots = roots_from(
        root=root, project_root=project_root, workspace_root=workspace_root
    )
    templates_dir, _ws_root = _workspace_templates_dir(roots)
    specs = _target_specs(target_kinds)
    plans: list[dict[str, Any]] = []
    contents: dict[str, str] = {}
    needs_force: list[str] = []

    for spec in specs:
        dest = templates_dir / spec.file
        base_plan: dict[str, Any] = {
            "kind": spec.kind,
            "file": spec.file,
            "dest": str(dest),
            "exists": dest.is_file(),
        }
        if spec.legacy:
            base_plan.update(
                {
                    "status": "skipped",
                    "reason": "legacy",
                    "written": False,
                    "preserved": True,
                    "before_sha256": "",
                    "after_sha256": "",
                }
            )
            plans.append(base_plan)
            continue
        if "workspace" not in spec.scope_order or not spec.materialize_workspace:
            base_plan.update(
                {
                    "status": "skipped",
                    "reason": (
                        "no_workspace_scope"
                        if "workspace" not in spec.scope_order
                        else "not_materialized_in_workspace"
                    ),
                    "written": False,
                    "preserved": True,
                    "before_sha256": "",
                    "after_sha256": "",
                }
            )
            plans.append(base_plan)
            continue
        pkg_path, pkg_text, pkg_raw_sha = _packaged_info(spec)
        if pkg_path is None:
            raise TemplateStoreError(
                "TEMPLATE_NOT_FOUND",
                f"packaged template {spec.file} not found for kind {spec.kind}",
                kind=spec.kind,
                file=spec.file,
            )
        contents[spec.kind] = pkg_text
        _guard_path(dest, templates_dir, _ws_root)
        before_sha = ""
        existing_text = ""
        if dest.is_file():
            existing_text, existing_raw = _read_template(dest)
            before_sha = _raw_digest(existing_raw)
        base_plan.update(
            {
                "packaged_sha256": pkg_raw_sha,
                "before_sha256": before_sha,
                "after_sha256": "",
                "written": False,
                "preserved": False,
            }
        )
        if not dest.is_file():
            base_plan.update(
                {
                    "status": "would_materialize" if dry_run else "materialize",
                    "reason": "missing_in_workspace",
                }
            )
            plans.append(base_plan)
            continue
        equal = _content_digest(existing_text, spec.format) == _content_digest(
            pkg_text, spec.format
        )
        if equal:
            base_plan.update(
                {
                    "status": "noop",
                    "reason": "equal",
                    "preserved": True,
                    "after_sha256": before_sha,
                }
            )
            plans.append(base_plan)
            continue
        if dry_run:
            base_plan.update(
                {
                    "status": "would_replace" if force else "would_replace_only_with_force",
                    "reason": "differs_from_packaged",
                }
            )
            plans.append(base_plan)
            continue
        if not force:
            needs_force.append(spec.kind)
            base_plan.update(
                {
                    "status": "needs_force",
                    "reason": "differs_from_packaged",
                    "preserved": True,
                }
            )
            plans.append(base_plan)
            continue
        base_plan.update(
            {
                "status": "replace",
                "reason": "differs_from_packaged",
                "backup": str(dest) + ".bak",
            }
        )
        plans.append(base_plan)

    if not dry_run and needs_force:
        raise TemplateStoreError(
            "TEMPLATE_OVERRIDE_DIFF",
            "workspace template override differs from the packaged version: "
            f"{', '.join(needs_force)}. Re-run with force=true to replace "
            "(a .bak backup is created first).",
            kinds=needs_force,
            next_command=(
                "template.refresh(kind='"
                + ",".join(needs_force)
                + "', dry_run=false, force=true)"
            ),
        )

    written: list[str] = []
    preserved: list[str] = []
    if dry_run:
        for plan in plans:
            if plan["status"] == "would_materialize" or plan["status"] == "would_replace":
                plan["written"] = True
                written.append(plan["kind"])
            else:
                preserved.append(plan["kind"])
        return {
            "mode": "preview",
            "dry_run": True,
            "force": bool(force),
            "workspace": str(_ws_root),
            "templates_dir": str(templates_dir),
            "entries": plans,
            "written": written,
            "preserved": preserved,
            "would_write": list(written),
            "counts": {
                "total": len(plans),
                "would_materialize": sum(
                    1 for p in plans if p["status"] == "would_materialize"
                ),
                "would_replace": sum(
                    1 for p in plans if p["status"] == "would_replace"
                ),
                "would_replace_only_with_force": sum(
                    1
                    for p in plans
                    if p["status"] == "would_replace_only_with_force"
                ),
                "noop": sum(1 for p in plans if p["status"] == "noop"),
                "skipped": sum(1 for p in plans if p["status"] == "skipped"),
            },
        }

    for plan in plans:
        status = plan["status"]
        if status not in ("materialize", "replace"):
            preserved.append(plan["kind"])
            continue
        kind = plan["kind"]
        spec = KINDS[kind]
        dest = Path(plan["dest"])
        backup = _write_template_atomic(dest, contents[kind], spec.format)
        plan["written"] = True
        plan["preserved"] = False
        plan["status"] = "materialized" if status == "materialize" else "replaced"
        plan["backup"] = backup or plan.get("backup")
        _, after_raw = _read_template(dest)
        plan["after_sha256"] = _raw_digest(after_raw)
        written.append(kind)
    return {
        "mode": "apply",
        "dry_run": False,
        "force": bool(force),
        "workspace": str(_ws_root),
        "templates_dir": str(templates_dir),
        "entries": plans,
        "written": written,
        "preserved": preserved,
        "counts": {
            "total": len(plans),
            "materialized": sum(1 for p in plans if p["status"] == "materialized"),
            "replaced": sum(1 for p in plans if p["status"] == "replaced"),
            "noop": sum(1 for p in plans if p["status"] == "noop"),
            "skipped": sum(1 for p in plans if p["status"] == "skipped"),
        },
    }


def workspace_template_specs(include_legacy: bool = True) -> list[TemplateKind]:
    """Kinds materialized by workspace.init (full packaged set minus specials)."""
    return [
        spec
        for spec in KINDS.values()
        if (include_legacy or not spec.legacy)
        and spec.materialize_workspace
    ]


#: Packaged template files kept in the workspace templates set without a
#: dedicated kind (legacy narrative mold copied by workspace.init).
WORKSPACE_EXTRA_TEMPLATE_FILES: tuple[str, ...] = ("meta-brain.md",)


def materialize_missing_packaged(
    workspace_root: str | Path,
    *,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Copy packaged templates missing from the workspace (init helpers).

    Never replaces an existing file unless ``overwrite`` is true (init keeps
    local overrides intact). Applies the canonical LF/seal rules without
    leaving lock sidecars.
    """
    roots = roots_from(workspace_root=workspace_root)
    templates_dir, ws_root = _workspace_templates_dir(roots)
    written: list[str] = []
    preserved: list[str] = []
    entries: list[dict[str, Any]] = []

    for spec in workspace_template_specs():
        dest = templates_dir / spec.file
        _guard_path(dest, templates_dir, ws_root)
        if dest.exists() and not overwrite:
            preserved.append(spec.kind)
            entries.append(
                {
                    "kind": spec.kind,
                    "file": spec.file,
                    "status": "preserved",
                    "dest": str(dest),
                    "written": False,
                }
            )
            continue
        pkg_path, pkg_text, _pkg_sha = _packaged_info(spec)
        if pkg_path is None:
            entries.append(
                {
                    "kind": spec.kind,
                    "file": spec.file,
                    "status": "missing_packaged",
                    "dest": str(dest),
                    "written": False,
                }
            )
            continue
        backup = _write_template_atomic(dest, pkg_text, spec.format)
        written.append(spec.kind)
        entries.append(
            {
                "kind": spec.kind,
                "file": spec.file,
                "status": "written",
                "dest": str(dest),
                "backup": backup,
                "written": True,
            }
        )
    for extra_name in WORKSPACE_EXTRA_TEMPLATE_FILES:
        dest = templates_dir / extra_name
        _guard_path(dest, templates_dir, ws_root)
        if dest.exists() and not overwrite:
            entries.append(
                {
                    "kind": extra_name,
                    "file": extra_name,
                    "status": "preserved",
                    "dest": str(dest),
                    "written": False,
                }
            )
            continue
        pkg = TEMPLATES_DIR / extra_name
        if not pkg.is_file():
            continue
        text, _raw = _read_template(pkg)
        backup = _write_template_atomic(dest, text, "markdown")
        written.append(extra_name)
        entries.append(
            {
                "kind": extra_name,
                "file": extra_name,
                "status": "written",
                "dest": str(dest),
                "backup": backup,
                "written": True,
            }
        )
    return {
        "workspace": str(ws_root),
        "templates_dir": str(templates_dir),
        "entries": entries,
        "written": written,
        "preserved": preserved,
    }


__all__ = [
    "KINDS",
    "MARKER_FILE",
    "ResolvedTemplate",
    "Roots",
    "TemplateKind",
    "TemplateStoreError",
    "VALID_SOURCES",
    "available_aliases",
    "available_kinds",
    "format_contract",
    "list_templates",
    "materialize_missing_packaged",
    "refresh",
    "resolve",
    "resolve_kind",
    "roots_from",
    "warnings_for",
    "workspace_template_specs",
]
