"""arqux quickstart — interactive workspace onboarding (BLP-008/BLP-004)."""

from __future__ import annotations

import hashlib
import os
import secrets
import shutil
import sys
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


# BLP-023 §8.10: minimal curated question catalog for first-profile seeding.
# Four questions map to at most four SKL:behavior_* candidates — exactly the
# transition batch limit (primary op + three ``changes``). Answers select a
# deterministic template; nothing free-form reaches the artifact unvalidated.
# Templates are DECLARATIVE person-knowledge in third person (the profile
# describes the user; it never issues commands to the agent — CA-13).
_PROFILE_QUESTIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("language", ("es", "en")),
    ("style", ("concise", "detailed", "tables")),
    ("review", ("always", "critical", "report")),
    ("pii", ("yes", "no")),
)

_PROFILE_LESSONS: dict[str, dict[str, tuple[str, str, str]]] = {
    "language": {
        "es": ("The user prefers replies in Spanish.", "Every user-facing reply", "When the user writes in another language"),
        "en": ("The user prefers replies in English.", "Every user-facing reply", "When the user writes in another language"),
    },
    "style": {
        "concise": ("The user prefers concise answers led by the result.", "Any substantive reply", "When the user explicitly asks for detail"),
        "detailed": ("The user prefers detailed explanations with context.", "Any substantive reply", "When the user asks for brevity"),
        "tables": ("The user prefers tables and structured layouts for comparisons.", "Any substantive reply", "When the user asks for prose"),
    },
    "review": {
        "always": ("The user wants the exact change shown and confirmed before anything is applied.", "Before mutating governed state", "When the user pre-approves a plan"),
        "critical": ("The user accepts routine changes directly but expects confirmation for destructive or governance actions.", "Before mutating governed state", "When the user pre-approves a plan"),
        "report": ("The user expects autonomous work within scope with a report of what changed afterwards.", "Before mutating governed state", "When the user pre-approves a plan"),
    },
    "pii": {
        "yes": ("The user consents to personalization: first name and stated preferences may shape replies.", "Handling user data", "Never store secrets, credentials or documents"),
        "no": ("The user prefers minimal personal data: no names, emails or documents stored or echoed.", "Handling user data", "Never store secrets, credentials or documents"),
    },
}

_PROFILE_NAMES = {
    "language": "preferred_language",
    "style": "response_style",
    "review": "review_protocol",
    "pii": "privacy_bounds",
}


def _profile_ops(answers: dict[str, str]) -> list[dict]:
    """Map curated answers to transition ops (deterministic templates)."""
    ops = []
    for key, _choices in _PROFILE_QUESTIONS:
        choice = answers.get(key)
        if not choice:
            continue
        lesson, when, exception = _PROFILE_LESSONS[key][choice]
        ops.append(
            {
                "action": "add",
                "name": _PROFILE_NAMES[key],
                "lesson": lesson,
                "cause": "quickstart onboarding",
                "when": when,
                "exception": exception,
            }
        )
    return ops


def _profile_step(workspace_dir: Path, lang: str) -> dict:
    """Optional minimal user-profile seeding (BLP-023 §8.10).

    Interactive only, skippable at any point, non-blocking on every
    failure. The terminal batch + single confirmation IS the human review;
    the write goes through the same ``_plan_user``/``_commit_user``
    machinery as ``user.record`` (seal, verify, replay, audit).
    """
    if not sys.stdin.isatty():
        return {"status": "skipped", "reason": "non_interactive"}

    print()
    print(f"── {msg('profile_title', lang)} ──")
    print(msg("profile_intro", lang))
    answers: dict[str, str] = {}
    for key, choices in _PROFILE_QUESTIONS:
        print(msg(f"profile_q_{key}", lang))
        for i, choice in enumerate(choices, 1):
            print(f"  {i}) {msg(f'profile_c_{key}_{choice}', lang)}")
        try:
            raw = input(msg("profile_prompt", lang)).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not raw:
            continue
        if raw.isdigit() and 1 <= int(raw) <= len(choices):
            answers[key] = choices[int(raw) - 1]
        elif raw.casefold() in choices:
            answers[key] = raw.casefold()
        else:
            print(msg("profile_invalid", lang))

    ops = _profile_ops(answers)
    if not ops:
        return {"status": "skipped", "reason": "no_answers"}

    try:
        from .handlers.identity.behavior import owner
        from .handlers.user.profile import _commit_user, _plan_user
        from .permissions import PermissionContext

        ctx = PermissionContext.from_env()
        # The proposing identity is the active one — same resolution
        # ``_plan_user`` applies; no identity bound means no proposal.
        proposer = owner(Path(workspace_dir), ctx)
    except Exception as exc:  # noqa: BLE001 - onboarding must never break quickstart
        code = getattr(exc, "code", type(exc).__name__)
        print(msg("profile_unavailable", lang, reason=str(code)))
        return {"status": "skipped", "reason": str(code)}

    primary, *extra = ops
    args = {
        "path": str(workspace_dir),
        "agent_id": proposer,
        "action": primary["action"],
        "name": primary["name"],
        "lesson": primary["lesson"],
        "cause": primary["cause"],
        "when": primary["when"],
        "exception": primary["exception"],
        "changes": extra or None,
    }

    try:
        event = secrets.token_hex(10)
        plan = _plan_user(ctx, args, event)
    except Exception as exc:  # noqa: BLE001 - onboarding must never break quickstart
        code = getattr(exc, "code", type(exc).__name__)
        print(msg("profile_unavailable", lang, reason=str(code)))
        return {"status": "skipped", "reason": str(code)}

    print()
    print(plan.message)
    try:
        decision = input(msg("profile_confirm", lang)).strip().casefold()
    except (EOFError, KeyboardInterrupt):
        decision = ""
    if decision not in ("s", "si", "sí", "y", "yes"):
        print(msg("profile_declined", lang))
        return {"status": "declined"}

    try:
        out = _commit_user(plan, args)
    except Exception as exc:  # noqa: BLE001
        code = getattr(exc, "code", type(exc).__name__)
        print(msg("profile_failed", lang, reason=str(code)))
        return {"status": "failed", "reason": str(code)}
    if getattr(out, "profile", "") == "OUT-WORK" and out.fields.get("written"):
        print(msg("profile_saved", lang, user=plan.subject, count=len(ops)))
        return {"status": "saved", "user": plan.subject, "entries": len(ops)}
    print(msg("profile_failed", lang, reason="commit"))
    return {"status": "failed", "reason": "commit"}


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

    # BLP-023 §8.10: optional minimal user-profile seeding. Interactive
    # only; every failure path returns a skipped/declined dict — the
    # onboarding flow itself never breaks.
    try:
        profile = _profile_step(workspace_dir, lang)
        status = profile.get("status")
        if status == "saved":
            steps.append(
                f"✅ {msg('profile_step_saved', lang, user=profile.get('user', ''), count=profile.get('entries', 0))}"
            )
        elif status not in (None, "skipped", "declined"):
            steps.append(f"⚠️ {msg('profile_step_note', lang)}")
    except Exception:  # noqa: BLE001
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
