"""arqux quickstart — interactive workspace onboarding (BLP-008/BLP-004)."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

from . import template_store
from .constants import ARQUX_DIR
from .cortex_out import CortexOUT
from .onboarding_i18n import msg, resolve_lang
from .state import find_workspace_root

RUNTIME_GITIGNORE_PATTERNS = (
    ".arqux/tour.state.json",
    ".arqux/onboarding.identity.json",
)


def _copy_agents_md(ws_root: Path) -> str:
    """Copy AGENTS.md from the package to the workspace root if not present."""
    dst = ws_root.parent / "AGENTS.md"
    if dst.exists():
        return "AGENTS.md already present in workspace"

    src = Path(__file__).resolve().parent.parent.parent / "AGENTS.md"
    if not src.exists():
        src = Path(__file__).resolve().parent.parent / "AGENTS.md"
    if not src.exists():
        return "AGENTS.md not found in package — create manually"
    shutil.copy2(src, dst)
    return "AGENTS.md placed in workspace root"


def _env_hint(name: str, value: str) -> str:
    if os.name == "nt":
        return f"$env:{name}={value}"
    return f"export {name}={value}"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def seed_workspace_guide(ws_dir: Path, lang: str = "es", force: bool = False) -> dict:
    """Seed EMPIEZA-AQUI.md only from quickstart. Never overwrite without force."""

    lang = resolve_lang(lang)
    kind = "quickstart_en" if str(lang).lower().startswith("en") else "quickstart_es"
    dst = Path(ws_dir) / "EMPIEZA-AQUI.md"
    try:
        resolved = template_store.resolve(kind, root=ws_dir)
    except template_store.TemplateStoreError as exc:
        return {
            "status": "template_missing",
            "path": str(dst),
            "template": "",
            "provenance": "template_missing",
            "message": f"{exc.message}; inspect with template.get(kind='{kind}')",
        }

    template_path = resolved.path
    template_bytes = template_path.read_bytes()
    template_sha = _sha256_bytes(template_bytes)

    if dst.exists() and not force:
        existing_bytes = dst.read_bytes()
        existing_sha = _sha256_bytes(existing_bytes)
        matches = existing_sha == template_sha
        return {
            "status": "already_present",
            "path": str(dst),
            "provenance": "preexisting_unverified",
            "sha256": existing_sha,
            "template_sha256": template_sha,
            "matches_kit_template": matches,
            "verified": matches,
            "template": str(template_path),
            "source": resolved.source,
            "message": msg("guide_present" if matches else "guide_unverified", lang),
        }

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(template_bytes)
    return {
        "status": "seeded",
        "path": str(dst),
        "provenance": "seeded_by_kit",
        "sha256": template_sha,
        "template_sha256": template_sha,
        "matches_kit_template": True,
        "verified": True,
        "template": str(template_path),
        "source": resolved.source,
        "message": msg("guide_seeded", lang),
    }


def seed_runtime_gitignore(ws_dir: Path) -> dict:
    """Idempotently declare kit runtime files in the workspace .gitignore."""

    ws_dir = Path(ws_dir)
    gitignore = ws_dir / ".gitignore"
    existing: set[str] = set()
    if gitignore.is_file():
        existing = {
            line.strip()
            for line in gitignore.read_text(encoding="utf-8").splitlines()
            if line.strip()
        }

    missing = [pattern for pattern in RUNTIME_GITIGNORE_PATTERNS if pattern not in existing]
    if not missing:
        return {
            "status": "unchanged",
            "path": str(gitignore),
            "patterns": list(RUNTIME_GITIGNORE_PATTERNS),
        }

    with gitignore.open("a", encoding="utf-8") as handle:
        handle.write("\n# ArqUX onboarding runtime (local state, never committed)\n")
        for pattern in missing:
            handle.write(pattern + "\n")

    return {
        "status": "updated",
        "path": str(gitignore),
        "added": missing,
        "patterns": list(RUNTIME_GITIGNORE_PATTERNS),
        "message": msg("gitignore_updated", resolve_lang(None)),
    }


def quickstart(
    path: str | None = None, lang: str | None = None, seed_guide: bool = True
) -> CortexOUT:
    """Interactive workspace onboarding.

    Initializes governance if needed, places AGENTS.md, seeds the persistent
    user guide (quickstart is the only seeder), declares runtime files and
    points to tour/connect/portal. The return type stays CortexOUT.
    """

    lang = resolve_lang(lang)
    target = Path(path or os.getcwd()).resolve()
    target / ARQUX_DIR
    ws_root = find_workspace_root(start=path)

    steps: list[str] = []
    already_governed = ws_root is not None

    if not already_governed:
        from .handlers.workspace import init_workspace

        init_workspace(path=str(target), verbose=False)
        steps.append(f"✅ Workspace initialized at {target}")
        ws_root = find_workspace_root(start=path)
    else:
        steps.append(f"✅ Workspace already governed at {ws_root.parent}")

    agents_result = _copy_agents_md(ws_root)
    steps.append(f"✅ {agents_result}")

    workspace_dir = ws_root.parent

    if seed_guide:
        guide = seed_workspace_guide(workspace_dir, lang=lang)
        steps.append(f"✅ {guide.get('message', guide['status'])}")
        gitignore = seed_runtime_gitignore(workspace_dir)
        if gitignore.get("status") == "updated":
            steps.append(f"✅ {gitignore.get('message', '.gitignore updated')}")

    try:
        from .preflight import run_preflight

        report = run_preflight(str(workspace_dir), lang=lang)
        missing = report.get("missing", [])
        if missing:
            steps.append(
                f"⚠️ Preflight: {len(missing)} pending check(s); read-only plan, "
                "the bootstrap agent can prepare the machine with one authorization."
            )
        else:
            steps.append("✅ Preflight: all checks ok")
    except Exception:  # noqa: BLE001 - quickstart must not fail on optional summary
        pass

    steps.append("")
    steps.append("📋 Next steps:")
    steps.append(f"  1. Set your identity:     {_env_hint('ARQUX_AGENT_ID', '<name>')}")
    steps.append(
        f"  2. Set your role:          {_env_hint('ARQUX_AGENT_ROLE', 'governor')}  # executor|auditor"
    )
    steps.append("  3. Guided tour:            arqux tour")
    steps.append("  4. Connection contract:    arqux connect --json")
    steps.append("  5. Local portal:           arqux ui --print-only --no-open")
    steps.append("  6. Register a project:     arqux project init name=mi-primer-proyecto")
    steps.append("  7. Create the first cycle: arqux cycle create name=CYCLE-01")

    return CortexOUT.full("\n".join(steps))
