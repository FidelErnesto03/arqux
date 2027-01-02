"""arqux doctor — workspace/project health diagnostics (BLP-007)."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .constants import (
    ARQUX_DIR,
    BRAIN_CORTEX,
    META_BRAIN_CORTEX,
    PORTAL_RUNTIME_DIRS,
    PORTAL_RUNTIME_FILES,
    PRODUCT_NAME,
)
from .cortex_out import CortexOUT
from .state import find_project_root, find_workspace_root

ContextType = Literal["workspace", "project", "unknown"]


def detect_context(path: str | None = None) -> ContextType:
    """Detect whether we're in a workspace root, project, or unknown."""
    cursor = Path(path or os.getcwd()).resolve()
    # Walk up looking for .arqux/
    while True:
        arqux_dir = cursor / ARQUX_DIR
        if arqux_dir.is_dir():
            meta_brain = arqux_dir / META_BRAIN_CORTEX
            brain = arqux_dir / BRAIN_CORTEX
            has_meta = meta_brain.exists()
            has_brain = brain.exists()
            if has_meta and not has_brain:
                return "workspace"
            if has_brain:
                return "project"
        if cursor.parent == cursor:
            break
        cursor = cursor.parent
    return "unknown"


@dataclass
class CheckResult:
    name: str
    status: Literal["pass", "fail", "warn"]
    message: str
    detail: str = ""
    fixable: bool = False
    context: Literal["workspace", "project", "both"] = "both"


def _handler_count() -> int:
    """Return the number of registered handlers."""
    try:
        from .handlers import REGISTRY

        return len(REGISTRY)
    except Exception:
        return 0


# ---------------------------------------------------------------------------
# Workspace checks
# ---------------------------------------------------------------------------


def check_meta_brain_integrity(arqux_dir: Path) -> CheckResult:
    """Verify meta-brain.cortex exists and is parseable."""
    meta_brain = arqux_dir / META_BRAIN_CORTEX
    if not meta_brain.exists():
        return CheckResult(
            name="meta-brain.cortex",
            status="fail",
            message="meta-brain.cortex not found",
            fixable=False,
            context="workspace",
        )
    try:
        content = meta_brain.read_text(encoding="utf-8")
        if "$0" not in content:
            return CheckResult(
                name="meta-brain.cortex",
                status="fail",
                message="meta-brain.cortex missing $0 section",
                fixable=False,
                context="workspace",
            )
        return CheckResult(
            name="meta-brain.cortex",
            status="pass",
            message=f"meta-brain.cortex ok ({len(content)} bytes)",
            context="workspace",
        )
    except Exception as exc:
        return CheckResult(
            name="meta-brain.cortex",
            status="fail",
            message=f"meta-brain.cortex read error: {exc}",
            fixable=False,
            context="workspace",
        )


def check_codec_version_drift(arqux_dir: Path) -> CheckResult:
    """Detect .cortex files declaring a codec version older than implemented.

    BLP-005: drift means ``$0:format{...cortex:"X"...}`` where X differs from
    the version ARQUX implements. Detection only — migration requires an
    explicit Architect order (never auto-fix).
    """
    from .migrate import IMPLEMENTED_CODEC_VERSION, scan_codec_drift

    drift = scan_codec_drift(arqux_dir)
    if drift:
        detail = "; ".join(
            f"{r.path.relative_to(arqux_dir)} (cortex:{r.declared} → {IMPLEMENTED_CODEC_VERSION})"
            for r in drift[:10]
        )
        if len(drift) > 10:
            detail += f"; … +{len(drift) - 10} more"
        return CheckResult(
            name="codec-version-drift",
            status="fail",
            message=f"{len(drift)} .cortex file(s) declare a codec version older than {IMPLEMENTED_CODEC_VERSION}",
            detail=detail,
            fixable=False,
            context="both",
        )
    return CheckResult(
        name="codec-version-drift",
        status="pass",
        message=f"All .cortex files declare codec {IMPLEMENTED_CODEC_VERSION} or are unversioned",
        context="both",
    )


def check_metadata_section(arqux_dir: Path) -> CheckResult:
    """Verify .cortex files do not use the deprecated ``$0.1`` marker.

    Checks brain.cortex and meta-brain.cortex for the deprecated
    ``$0.1`` section identifier (removed in codec-cortex 0.5.0+; the
    canonical metadata slot is ``$15`` for project brains per
    docs/es/especificacion/secciones-cerebro-canon.md).
    """
    cortex_files = [
        ("meta-brain.cortex", arqux_dir / META_BRAIN_CORTEX, "workspace"),
        ("brain.cortex", arqux_dir / BRAIN_CORTEX, "project"),
    ]
    issues: list[str] = []
    for name, path, _ctx in cortex_files:
        if not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8")
            # Match $0.1 only as a section header — historical lessons may
            # legitimately mention "$0.1" inside entry payloads (the
            # migration lessons themselves do).
            if re.search(r"^\$0\.1[:\s]", text, re.MULTILINE):
                issues.append(f"{name} uses deprecated $0.1 marker")
        except Exception:
            issues.append(f"{name} unreadable")

    if issues:
        return CheckResult(
            name="metadata-section",
            status="fail",
            message="; ".join(issues),
            fixable=False,
            context="both",
        )
    return CheckResult(
        name="metadata-section",
        status="pass",
        message="No .cortex files use the deprecated $0.1 marker",
        context="both",
    )


def check_bak_files(arqux_dir: Path) -> CheckResult:
    """Check for .bak files in git."""
    try:
        result = subprocess.run(
            ["git", "ls-files"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=arqux_dir.parent,
        )
        bak_files = [f for f in result.stdout.splitlines() if ".bak" in f]
        if bak_files:
            return CheckResult(
                name=".bak files in git",
                status="fail",
                message=f"{len(bak_files)} .bak file(s) tracked",
                detail=", ".join(bak_files[:5]),
                fixable=True,
                context="workspace",
            )
        return CheckResult(
            name=".bak files in git",
            status="pass",
            message="No .bak files tracked",
            context="workspace",
        )
    except Exception as exc:
        return CheckResult(
            name=".bak files in git",
            status="warn",
            message=f"Could not check .bak files: {exc}",
            context="workspace",
        )


# ---------------------------------------------------------------------------
# Project checks
# ---------------------------------------------------------------------------


def check_brain_integrity(arqux_dir: Path) -> CheckResult:
    """Verify brain.cortex exists and is parseable."""
    brain = arqux_dir / BRAIN_CORTEX
    if not brain.exists():
        return CheckResult(
            name="brain.cortex",
            status="fail",
            message="brain.cortex not found",
            fixable=False,
            context="project",
        )
    try:
        content = brain.read_text(encoding="utf-8")
        if "$0" not in content:
            return CheckResult(
                name="brain.cortex",
                status="fail",
                message="brain.cortex missing $0 section",
                fixable=False,
                context="project",
            )
        return CheckResult(
            name="brain.cortex",
            status="pass",
            message=f"brain.cortex ok ({len(content)} bytes)",
            context="project",
        )
    except Exception as exc:
        return CheckResult(
            name="brain.cortex",
            status="fail",
            message=f"brain.cortex read error: {exc}",
            fixable=False,
            context="project",
        )


def check_pulse_density(arqux_dir: Path) -> CheckResult:
    """Legacy brain-PULSE residue density: warn when residual AUD entries
    exceed the sweep trigger. Canonical session events live in timelog
    ``$5 EVENTS`` (append-only) and are not counted here."""
    brain = arqux_dir / BRAIN_CORTEX
    if not brain.exists():
        return CheckResult(
            name="pulse density",
            status="pass",
            message="no brain.cortex — skipped",
            context="project",
        )
    try:
        content = brain.read_text(encoding="utf-8")
    except OSError as exc:
        return CheckResult(
            name="pulse density",
            status="warn",
            message=f"brain.cortex unreadable: {exc}",
            context="project",
        )
    from .config import get as config_get
    from .pulse import count_aud_entries

    aud_count = count_aud_entries(content)

    sweep_at = int(config_get("pulse.sweep_at", path=arqux_dir))
    threshold = sweep_at * 2
    if aud_count > threshold:
        return CheckResult(
            name="pulse density",
            status="warn",
            message=(f"PULSE dense: {aud_count} AUD entries (hot window is {sweep_at})"),
            detail="Residual brain-PULSE entries only — canonical timelog events are append-only. Run session.pulse.gc to sweep the legacy residue.",
            fixable=True,
            context="project",
        )
    return CheckResult(
        name="pulse density",
        status="pass",
        message=f"PULSE ok ({aud_count} AUD entries)",
        context="project",
    )


def check_readme_badge(arqux_dir: Path) -> CheckResult:
    """Check if README handler badge matches actual count."""
    readme = arqux_dir.parent / "README.md"
    if not readme.exists():
        return CheckResult(
            name="README badge",
            status="warn",
            message="README.md not found",
            context="project",
        )
    try:
        content = readme.read_text(encoding="utf-8")
        actual = _handler_count()
        m = re.search(r"MCP%20Handlers-(\d+)", content)
        if m:
            badge_count = int(m.group(1))
            if badge_count == actual:
                return CheckResult(
                    name="README badge",
                    status="pass",
                    message=f"Handler badge correct ({badge_count})",
                    context="project",
                )
            return CheckResult(
                name="README badge",
                status="fail",
                message=f"Badge shows {badge_count}, actual is {actual}",
                fixable=True,
                context="project",
            )
        return CheckResult(
            name="README badge",
            status="warn",
            message="No MCP Handlers badge found in README",
            context="project",
        )
    except Exception as exc:
        return CheckResult(
            name="README badge",
            status="warn",
            message=f"README check error: {exc}",
            context="project",
        )


# ---------------------------------------------------------------------------
# Context-agnostic checks
# ---------------------------------------------------------------------------


def check_nested_arqux(arqux_dir: Path) -> CheckResult:
    """Detect a nested/circular ``.arqux`` inside ``.arqux``.

    A ``.arqux/.arqux`` entry — a symlink resolving to an ancestor or a
    copied governance tree — makes recursive scans loop forever or
    double-process the tree (observed 2026-10-16: ``.arqux/.arqux -> .``).
    """
    nested = arqux_dir / ".arqux"
    if not nested.is_symlink() and not nested.exists():
        return CheckResult(
            name="nested .arqux",
            status="pass",
            message="No .arqux inside .arqux",
            context="both",
        )
    if nested.is_symlink():
        resolved = nested.resolve()
        circular = resolved in (arqux_dir, *arqux_dir.parents)
        detail = f"{nested} is a symlink -> {resolved}" + (
            " (circular: resolves to an ancestor — infinite recursion)" if circular else ""
        )
    else:
        detail = f"{nested} is a real directory — duplicated governance tree"
    return CheckResult(
        name="nested .arqux",
        status="fail",
        message="Nested .arqux inside .arqux",
        detail=detail,
        fixable=False,
        context="both",
    )


# Directories each governance level legitimately holds. Anything else under
# .arqux/ is residue (empty dirs from older models, misplaced project-level
# concepts) — workspace audit 2026-10-16 removed cycles/blueprints/handoffs/
# issues/backups that had no business at workspace level.
_WS_DIRS = {
    "archive",
    "behavior-audit",
    "behavior-pending",
    "contexts",
    "identities",
    "issues",
    "packages",
    "skills",
    "templates",
    # BLP-023: OS-user profile artifact + its pending/audit namespaces.
    "users",
    "user-pending",
    "user-audit",
}
_PROJ_DIRS = {
    "archive",
    "audits",
    "backups",
    "blueprints",
    "contexts",
    "cycles",
    "handoffs",
    "identities",
    "issues",
    "loops",
    "packages",
    "reports",
    "scripts",
    "skills",
    "templates",
    "timelog",
    "vault",
}
_RESIDUE_ALWAYS = (".bck", ".pre-")
_RESIDUE_ORPHAN = (".bak", ".lock")  # residue only when the target is gone
# Full backup-chain suffixes: <name>.bak (gen 0), <name>.bak.N (older
# generations), <name>.bak.pre-restore (snapshot kept by a failed
# restore rotation — restore.py). Orphan rule is the same as .bak.
_RESIDUE_CHAIN = re.compile(r"\.bak(?:\.\d+|\.pre-restore)?$")


def check_orphan_dirs(arqux_dir: Path, ctx: str = "both") -> CheckResult:
    """Directories inside .arqux/ that no handler writes at this level."""
    allowed = (
        _WS_DIRS
        if ctx == "workspace"
        else _PROJ_DIRS
        if ctx == "project"
        else _WS_DIRS | _PROJ_DIRS
    )
    allowed = allowed | PORTAL_RUNTIME_DIRS
    orphans = [
        d.name
        for d in sorted(arqux_dir.iterdir())
        if d.is_dir() and not d.is_symlink() and d.name not in allowed
    ]
    if orphans:
        return CheckResult(
            name="orphan dirs",
            status="warn",
            message=f"Directories with no writer at this level: {orphans}",
            detail="Empty/misplaced governance dirs are residue — archive them under archive/hygiene-<date>/",
            fixable=False,
            context="both",
        )
    return CheckResult(
        name="orphan dirs",
        status="pass",
        message="Every directory has a writer at this level",
        context="both",
    )


def check_residue(arqux_dir: Path) -> CheckResult:
    """Backup/lock residue inside .arqux/ whose target is missing or stale.

    atomic writes leave ``<file>.bak`` next to the target; migrations leave
    ``.bck``; locks should never survive their writer. ``archive/`` is
    exempt (it is where residue goes to die).
    """
    leftovers: list[str] = []
    for f in sorted(arqux_dir.rglob("*")):
        if not f.is_file() or "archive" in f.parts:
            continue
        name = f.name
        if name in PORTAL_RUNTIME_FILES and f.parent == arqux_dir:
            continue
        if (
            name.endswith(_RESIDUE_ALWAYS)
            or f.match("*.bak-*")
            or f.match("*.pre-migration-*")
            or f.match("*.pre-migracion-*")
            or f.match("*.tmp")
        ):
            leftovers.append(str(f.relative_to(arqux_dir)))
            continue
        chain = _RESIDUE_CHAIN.search(name)
        suffix = (
            chain.group(0)
            if chain
            else next((s for s in _RESIDUE_ORPHAN if name.endswith(s)), None)
        )
        if suffix:
            # Hidden sidecar locks (``.<name>.lock``) are concurrency
            # infrastructure — the lock itself is the file; there is no
            # ``.<name>`` target to orphan (concurrency.py contract).
            if suffix == ".lock" and name.startswith("."):
                continue
            # A live atomic rotation sits next to its target — only an
            # orphan (target deleted/never existed) is residue. A bare
            # chain suffix with no base name (".bak.1") has empty stem —
            # flag it directly instead of crashing on with_name("").
            stem = name[: -len(suffix)]
            if not stem:
                leftovers.append(str(f.relative_to(arqux_dir)))
                continue
            target = f.with_name(stem)
            if not target.exists():
                leftovers.append(str(f.relative_to(arqux_dir)))
    if leftovers:
        return CheckResult(
            name="residue files",
            status="warn",
            message=f"{len(leftovers)} backup/lock residue file(s) in .arqux",
            detail=", ".join(leftovers[:8])
            + " — archive under archive/hygiene-<date>/ (nothing is deleted)",
            fixable=False,
            context="both",
        )
    return CheckResult(
        name="residue files",
        status="pass",
        message="No backup/lock residue",
        context="both",
    )


_GITIGNORE_RESIDUE_PATTERNS = (
    ".arqux/**/*.lock",
    ".arqux/behavior-pending/",
    ".arqux/user-pending/",
    "*.cortex.lock",
    "*.bak",
    "*.bak-*",
    "*.bak.*",
    "*.bck",
)


def check_gitignore(arqux_dir: Path) -> CheckResult:
    """Governance residue patterns must live in the project .gitignore.

    Locks and atomic backups are transient by contract; when they are not
    ignored they surface as permanent untracked noise in ``git status``
    (issue 2026-11-01, E-2078).
    """
    gitignore = arqux_dir.parent / ".gitignore"
    # A non-git workspace/project has no untracked-noise surface — the
    # residue patterns exist to keep `git status` clean, which does not
    # apply without a repository.
    if not (arqux_dir.parent / ".git").exists():
        return CheckResult(
            name=".gitignore residue patterns",
            status="pass",
            message="not a git repository — residue patterns not required",
            context="both",
        )
    if not gitignore.exists():
        return CheckResult(
            name=".gitignore residue patterns",
            status="warn",
            message="no .gitignore in project root",
            detail="run with fix to create it with the residue patterns",
            fixable=True,
            context="both",
        )
    lines = {ln.strip() for ln in gitignore.read_text(encoding="utf-8").splitlines()}
    missing = [p for p in _GITIGNORE_RESIDUE_PATTERNS if p not in lines]
    if missing:
        return CheckResult(
            name=".gitignore residue patterns",
            status="warn",
            message=f"{len(missing)} residue pattern(s) missing",
            detail=", ".join(missing),
            fixable=True,
            context="both",
        )
    return CheckResult(
        name=".gitignore residue patterns",
        status="pass",
        message="all governance residue patterns ignored",
        context="both",
    )


def check_arqux_dir_structure(arqux_dir: Path, ctx: str = "both") -> CheckResult:
    """Verify .arqux/ has the subdirectories its context expects.

    A workspace .arqux never holds cycles/blueprints (the workspace is a
    container, not a project); a project .arqux expects cycles+packages
    (project_init) and may carry skills/templates overrides.
    """
    if ctx == "workspace":
        expected_dirs = ["identities", "skills", "templates", "packages"]
    elif ctx == "project":
        expected_dirs = ["cycles", "packages"]
    else:
        expected_dirs = ["skills", "templates", "packages"]
    present = [d for d in expected_dirs if (arqux_dir / d).is_dir()]
    missing = [d for d in expected_dirs if d not in present]
    if missing:
        return CheckResult(
            name=".arqux/ structure",
            status="warn",
            message=f"Missing: {', '.join(missing)}",
            detail=f"Present: {', '.join(present)}",
            context="both",
        )
    return CheckResult(
        name=".arqux/ structure",
        status="pass",
        message=f"All {len(expected_dirs)} expected dirs present",
        context="both",
    )


# ---------------------------------------------------------------------------
# Fix functions
# ---------------------------------------------------------------------------


def fix_bak_files(arqux_dir: Path) -> str:
    """Remove .bak files from git tracking."""
    try:
        result = subprocess.run(
            ["git", "ls-files"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=arqux_dir.parent,
        )
        bak_files = [f for f in result.stdout.splitlines() if ".bak" in f]
        if not bak_files:
            return "No .bak files to fix"
        for f in bak_files:
            subprocess.run(["git", "rm", f], capture_output=True, cwd=arqux_dir.parent)
        gitignore = arqux_dir.parent / ".gitignore"
        if gitignore.exists():
            content = gitignore.read_text(encoding="utf-8")
            if "*.bak" not in content:
                with gitignore.open("a", encoding="utf-8") as fh:
                    fh.write("\n# Backup files\n*.bak\n*.bak-*\n")
        return f"Removed {len(bak_files)} .bak file(s) from git"
    except Exception as exc:
        return f"Fix failed: {exc}"


def fix_gitignore(arqux_dir: Path) -> str:
    """Append the missing governance residue patterns to .gitignore."""
    gitignore = arqux_dir.parent / ".gitignore"
    lines: set[str] = set()
    if gitignore.exists():
        lines = {ln.strip() for ln in gitignore.read_text(encoding="utf-8").splitlines()}
    missing = [p for p in _GITIGNORE_RESIDUE_PATTERNS if p not in lines]
    if not missing:
        return ".gitignore already covers governance residue"
    with gitignore.open("a", encoding="utf-8") as fh:
        fh.write("\n# ArqUX governance residue (locks, atomic backups)\n")
        for pattern in missing:
            fh.write(pattern + "\n")
    return f"added {len(missing)} residue pattern(s) to .gitignore"


def fix_readme_badge(arqux_dir: Path) -> str:
    """Update the README handler badge to match actual count."""
    readme = arqux_dir.parent / "README.md"
    if not readme.exists():
        return "README.md not found"
    try:
        content = readme.read_text(encoding="utf-8")
        actual = _handler_count()
        content = re.sub(
            r"MCP%20Handlers-\d+",
            f"MCP%20Handlers-{actual}",
            content,
        )
        readme.write_text(content, encoding="utf-8")
        return f"README badge updated to {actual}"
    except Exception as exc:
        return f"Fix failed: {exc}"


def check_vault(arqux_dir: Path) -> CheckResult:
    """Project credential vault: plaintext source, permissions and readability."""
    project_root = arqux_dir.parent
    plaintext = project_root / ".config" / "credentials"
    try:
        from .vault import VaultError, index_path, key_path, policy_path, vault_path, verify_vault

        if plaintext.is_file():
            return CheckResult(
                name="vault",
                status="warn",
                message=".config/credentials is still plaintext",
                detail="migrate it with 'arqux vault import .config/credentials' (TTY)",
                context="project",
            )
        if not vault_path(project_root).exists():
            return CheckResult(
                name="vault",
                status="pass",
                message="no vault initialized",
                context="project",
            )
        key = key_path()
        if os.name == "posix" and key.exists():
            mode = key.stat().st_mode & 0o777
            if mode & 0o077:
                return CheckResult(
                    name="vault",
                    status="fail",
                    message=f"master key mode {oct(mode)} is too open",
                    detail="run: chmod 600 ~/.config/arqux/vault.key",
                    context="project",
                )
        if not index_path(project_root).exists():
            return CheckResult(
                name="vault",
                status="warn",
                message="vault index missing",
                detail="run 'arqux vault verify'",
                context="project",
            )
        if not policy_path(project_root).exists():
            return CheckResult(
                name="vault",
                status="warn",
                message="vault policy missing",
                detail="run 'arqux vault init'",
                context="project",
            )
        result = verify_vault(project_root)
        if not result.get("ok"):
            return CheckResult(
                name="vault",
                status="fail",
                message=f"vault verification failed: {result.get('error')}",
                detail=result.get("message", ""),
                context="project",
            )
        return CheckResult(
            name="vault",
            status="pass",
            message=f"vault ok ({result.get('entries', 0)} entries)",
            context="project",
        )
    except VaultError as exc:
        return CheckResult(
            name="vault",
            status="warn",
            message=f"vault check unavailable: {exc.code}",
            context="project",
        )
    except Exception as exc:  # noqa: BLE001
        return CheckResult(
            name="vault",
            status="warn",
            message=f"vault check failed: {exc}",
            context="project",
        )


# ---------------------------------------------------------------------------
# Main runner
# ---------------------------------------------------------------------------

FixMap = dict[str, Callable[[Path], str]]


def check_onboarding_surface(workspace_root: Path) -> CheckResult:
    """Persistent workspace guide seeded by ``arqux quickstart`` (BLP-004)."""

    guide = workspace_root / "EMPIEZA-AQUI.md"
    if guide.is_file():
        return CheckResult(
            name="onboarding guide",
            status="pass",
            message="EMPIEZA-AQUI.md present",
            context="workspace",
        )
    return CheckResult(
        name="onboarding guide",
        status="warn",
        message="EMPIEZA-AQUI.md missing",
        detail="run arqux quickstart to seed the persistent workspace guide",
        fixable=False,
        context="workspace",
    )


def run_all(path: str | None = None, fix: bool = False) -> CortexOUT:
    """Run all relevant checks and optionally apply fixes.

    Returns:
        CortexOUT with check results and fix report.
    """
    ctx = detect_context(path)
    arqux_dir: Path | None = None

    if ctx == "workspace":
        ws = find_workspace_root(start=path)
        if ws:
            arqux_dir = ws
    elif ctx == "project":
        pr = find_project_root(start=path)
        if pr:
            arqux_dir = pr

    if ctx == "unknown" or arqux_dir is None:
        return CortexOUT.error(
            f"No {PRODUCT_NAME} governance found",
            code="NOT_FOUND",
            context=ctx,
        )

    # Build check list based on context
    checks: list[CheckResult] = []
    fixes: FixMap = {}

    # Context-agnostic checks
    checks.append(check_nested_arqux(arqux_dir))
    checks.append(check_arqux_dir_structure(arqux_dir, ctx))
    checks.append(check_orphan_dirs(arqux_dir, ctx))
    checks.append(check_residue(arqux_dir))
    checks.append(check_gitignore(arqux_dir))
    fixes["fix_gitignore"] = fix_gitignore
    checks.append(check_metadata_section(arqux_dir))
    checks.append(check_codec_version_drift(arqux_dir))

    if ctx == "workspace":
        checks.append(check_meta_brain_integrity(arqux_dir))
        checks.append(check_onboarding_surface(arqux_dir.parent))
        checks.append(check_bak_files(arqux_dir))
        fixes["fix_bak_files"] = fix_bak_files
    elif ctx == "project":
        checks.append(check_brain_integrity(arqux_dir))
        checks.append(check_pulse_density(arqux_dir))
        checks.append(check_bak_files(arqux_dir))
        checks.append(check_readme_badge(arqux_dir))
        checks.append(check_vault(arqux_dir))
        fixes["fix_bak_files"] = fix_bak_files
        fixes["fix_readme_badge"] = fix_readme_badge

    # Apply fixes if requested
    fix_results: list[str] = []
    if fix:
        for _name, fn in fixes.items():
            fix_results.append(fn(arqux_dir))

    passed = sum(1 for c in checks if c.status == "pass")
    failed = sum(1 for c in checks if c.status == "fail")
    warned = sum(1 for c in checks if c.status == "warn")

    # Build output fields
    fields = {
        "context": ctx,
        "checks": len(checks),
        "passed": passed,
        "failed": failed,
        "warned": warned,
    }
    try:
        from .preflight import run_preflight

        preflight = run_preflight(path=path)
        fields["preflight_summary"] = {
            "ok": not preflight.get("missing"),
            "missing": preflight.get("missing", []),
            "authorization_required": preflight.get("authorization_required", False),
        }
    except Exception:  # noqa: BLE001 - additive summary must never break doctor
        fields["preflight_summary"] = {
            "ok": False,
            "missing": [],
            "authorization_required": False,
        }
    if fix_results:
        fields["fixes"] = fix_results

    detail_lines = [
        f"  [{'✅' if c.status == 'pass' else '❌' if c.status == 'fail' else '⚠️'}] {c.name}: {c.message}"
        for c in checks
    ]
    detail = "\n".join(detail_lines)

    return CortexOUT.work(
        f"{PRODUCT_NAME} doctor: {len(checks)} checks ({passed} passed, {failed} failed, {warned} warned)",
        **fields,
        detail=detail,
    )
