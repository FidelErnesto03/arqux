"""Cortex learning engine and identity lesson recording handlers."""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Any

from ...constants import ARQUX_DIR
from ...cortex.reader import cortex_to_dict
from ...cortex_out import CortexOUT
from ...permissions import ROLE_GOVERNOR, PermissionContext, enforce_ctx
from ...state import crud_add, find_project_root

#: Titles that identify the behavioral-lessons section of an identity file.
_LESSONS_TITLE = re.compile(r"^(BEHAVIORAL\s+)?LESSONS$", re.IGNORECASE)


def _lessons_section_for(path: Path) -> str | None:
    """Return the id of the behavioral-lessons section, or ``None``.

    Identity files do not share a section layout. In this workspace alfred and
    jarvis keep lessons in ``$6`` while governor keeps them in ``$5``, and
    heimdall/seshat use ``$6`` for EXPERTISE — a hardcoded id would file
    lessons under DESCRIPTION or EXPERTISE.
    """
    doc = cortex_to_dict(path.read_text(encoding="utf-8"))
    for section in doc.get("sections", []):
        if _LESSONS_TITLE.match(str(section.get("title") or "").strip()):
            return str(section.get("id", ""))
    return None


def _ensure_lessons_section(path: Path) -> str:
    """Return the lessons section id, creating a *titled* one when absent.

    ``crud_add(create_section=True)`` writes a bare ``$8`` with no title, which
    this resolver would not recognise on the next call — so every lesson would
    allocate a fresh section. The header is therefore created here, with the
    title, and only then is the entry added into it.
    """
    found = _lessons_section_for(path)
    if found is not None:
        return found

    doc = cortex_to_dict(path.read_text(encoding="utf-8"))
    used = [
        int(m.group(1))
        for m in (
            re.match(r"^\$(\d+)$", str(s.get("id", ""))) for s in doc.get("sections", [])
        )
        if m
    ]
    new_id = f"${max(used or [0]) + 1}"

    text = path.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    text += f"\n{new_id}: BEHAVIORAL LESSONS\n\n"
    from ...cortex.atomic import atomic_write_text
    from ...integrity import record_governance_write

    atomic_write_text(text, str(path), keep_backup=False)
    record_governance_write(path)
    return new_id


def _derive_lesson_name(
    lesson: str,
    taken: set[str],
    explicit: str | None = None,
) -> str:
    """Derive a unique, stable LNG entry name for *lesson*.

    BUG-1 follow-up: the name used to be the first word of the lesson prose.
    Spanish/English articles dominated, so ``alfred.cortex`` accumulated
    ``LNG:al`` x10, ``LNG:en`` x9, ``LNG:el`` x9 and 51 E008 duplicate
    entries in total. Entry identity must not come from prose.

    Resolution order:
      1. An explicit *name* supplied by the caller — honoured in full once
         slugified (explicit intent wins; the 30-char cap below used to
         truncate it silently — ergonomics issue). Slugification stays:
         entry names cannot carry spaces or braces in CORTEX.
      2. The first word, when it is still free.
      3. The first word plus a digest of the lesson content. The digest makes
         the result deterministic, so re-recording the same lesson yields the
         same name instead of appending yet another numeric suffix.

    The 30-char cap applies ONLY to auto-derived names (branches 2–3).
    """
    if explicit:
        candidate = re.sub(r"[^a-z0-9_]", "_", explicit.casefold()).strip("_")
        if candidate:
            return candidate
    first_word = lesson.lstrip(" -\"").lower().split()[0] if lesson.split() else "lesson"
    candidate = re.sub(r"[^a-z0-9]", "_", first_word)[:30] or "lesson"
    if candidate not in taken:
        return candidate
    digest = hashlib.sha256(lesson.encode("utf-8")).hexdigest()[:6]
    return f"{candidate}_{digest}"


def record_lesson_handler(
    lesson: str = "", kind: str | None = None, cause: str | None = None,
    prevention: str | None = None, name: str | None = None,
    agent_id: str | None = None,
    path: str | None = None, ctx: PermissionContext | None = None,
    destination: str = "project", action: str = "add", revision: str | None = None,
    when: str | None = None, exception: str | None = None, review: bool = False,
    sources: dict | None = None, outcome: str | None = None, changes: list | None = None,
    retain_days: int | None = None,pending: str | None = None,
) -> CortexOUT:
    """Record a project lesson, or return a non-writing personal preview.

    The default project destination retains the historical LNG contract.
    All kinds (behavioral, technical, process, infrastructure) are filed as
    ``LNG`` entries in ``$8`` with the originating ``agent`` preserved as a
    field. Elevation to ``$11`` KNW or to an identity ``AXM``/``LIM`` is a
    separate governed step (``cortex.learn.elevate`` / ``identity.elevate``).
    """
    if destination == "identity":
        from ..identity.behavior import preview
        agent_ctx = ctx or PermissionContext.from_env()
        agent_ctx.check("identity.record", destination=destination)
        if os.environ.get("ARQUX_STRICT_SECURITY")=="1":
            agent_ctx.require_verified("identity.record")
        return preview(agent_ctx,{"lesson": lesson,"kind": kind,"cause": cause,"prevention": prevention,
                                       "name": name,"agent_id": agent_id,"path": path,"action": action,
                                       "revision": revision,"when": when,"exception": exception,
                                       "sources":sources,"outcome":outcome,"changes":changes,"retain_days":retain_days,"pending":pending})
    if destination!="project" or action!="add" or revision or when or exception or review or any(x is not None for x in (sources,outcome,changes,retain_days,pending)):
        return CortexOUT.error("Use destination=identity for a personal review",code="INVALID_ARGS")
    authenticated = enforce_ctx(
        ctx, "identity.record",
        require_hmac=os.environ.get("ARQUX_STRICT_SECURITY") == "1",
    )
    canonical_agent = authenticated.effective_agent.casefold()
    if agent_id and agent_id.casefold() != canonical_agent:
        return CortexOUT.error(
            f"requested agent_id={agent_id!r} does not match active agent={authenticated.effective_agent!r}",
            code="IDENTITY_MISMATCH",
        )
    return record_lesson_handler_legacy(
        lesson=lesson,
        kind=kind or "behavioral",
        cause=cause or "",
        prevention=prevention or "",
        name=name,
        agent_id=authenticated.effective_agent,
        path=path or "",
        ctx=ctx,
    )


def record_lesson_handler_legacy(
    lesson: str,
    kind: str = "behavioral",
    cause: str = "",
    prevention: str = "",
    name: str | None = None,
    agent_id: str = "",
    path: str = "",
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Record a lesson into the project brain ``$8`` LESSONS section.

    Architect rule 2026-11-15: lessons live ONLY in ``brain.cortex``.
    Every kind — including ``behavioral`` — is filed as an ``LNG`` entry in
    ``$8``; the originating agent is preserved in the entry's ``agent``
    field. Identity files no longer receive lesson captures: behavioral
    knowledge reaches ``<agent>.cortex`` only through governed elevation
    (``identity.elevate`` → ``AXM``/``LIM``).

    BLP-042: prevention is REQUIRED. No fallback bypass. Brain E034 also
    rejects empty ``cause`` — both are enforced here so callers get a
    clear INVALID_ARGS instead of a downstream CRUD_ERROR.
    """
    agent = (agent_id or (ctx.agent_id if ctx else "alfred")).casefold()
    target_path = Path(path or ".").resolve()

    missing = [f for f, v in (("cause", cause), ("prevention", prevention)) if not str(v).strip()]
    if missing:
        return CortexOUT.error(
            f"required lesson field(s) empty: {', '.join(missing)} "
            f"(BLP-042/E034 — brain $8 LNG entries must carry non-empty "
            f"cause, lesson and prevention)",
            code="INVALID_ARGS",
        )

    root = find_project_root(start=str(target_path))
    brain_path = root / "brain.cortex" if root is not None else None
    if brain_path is None or not brain_path.exists():
        direct = target_path / ARQUX_DIR / "brain.cortex"
        brain_path = direct if direct.exists() else None
    if brain_path is None:
        return CortexOUT.error(
            "no project brain.cortex found — lessons are filed only in brain $8",
            code="NOT_FOUND",
        )

    try:
        content_text = brain_path.read_text(encoding="utf-8")
        taken = {m.group(1) for m in re.finditer(r"^LNG:([A-Za-z0-9_]+)", content_text, re.M)}
        entry_name = _derive_lesson_name(lesson, taken, name)
        if entry_name in ("_", "*"):  # T-022: '_'/'*' are reserved selector names
            entry_name = "lesson"
    except Exception as exc:  # noqa: BLE001
        return CortexOUT.error(str(exc), code="BRAIN_UPDATE_ERROR")

    value = {
        "type": kind,
        "cause": cause,
        "lesson": lesson,
        "prevention": prevention,
        "agent": agent,
    }

    try:
        from ...core.state._crud import crud_section_id_for_title
        lessons_sec = crud_section_id_for_title(brain_path, "LESSONS", fallback="$8")
        brain_result = crud_add(
            brain_path,
            lessons_sec, "LNG", entry_name, value,
            create_section=True, section_title="LESSONS",
        )
        # F4: only a clean write counts as filed — a crud_add that
        # returned an error must NOT be reported as persisted.
        if "error" in brain_result:
            return CortexOUT.error(brain_result["error"], code="CRUD_ERROR")
    except Exception as exc:  # noqa: BLE001
        return CortexOUT.error(str(exc), code="BRAIN_UPDATE_ERROR")

    scan_candidates = 0
    try:
        from ...learning import scan_brain  # lazy: allow monkeypatch

        project_dir = brain_path.parent.parent
        scan = scan_brain(project_dir, verbose=True)
        scan_candidates = len(scan.get("candidates", []))
    except Exception:  # noqa: BLE001
        pass

    result = CortexOUT.work(
        f"identity.record ok agent={agent} lesson={entry_name} kind={kind}",
        agent=agent,
        kind=kind,
        lesson=entry_name,
        file=str(brain_path),
        destination="brain",
    )
    if scan_candidates:
        result.fields["hint"] = f"{scan_candidates} learning candidate(s) detected — run cortex.learn.elevate to review"
        result.fields["learning_candidates"] = scan_candidates
    else:
        # The recorded lesson itself is a valid learning signal — expose it
        # as a local candidate so auto-trigger consumers (and the native
        # engine contract) get a hint.
        lesson_candidate = {
            "candidate_id": f"cand_lng_{entry_name}",
            "source_entries": [f"LNG:{entry_name}"],
            "target": "KNW",
            "source": "identity.record",
        }
        result.fields["hint"] = "1 learning candidate(s) detected — run cortex.learn.elevate to review"
        result.fields["learning_candidates"] = 1
        result.fields["candidates"] = [lesson_candidate]
    return result


def learn_scan_handler(
    scope: str = "project",
    path: str | None = None,
    content: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Scan a project brain through the CODEC-CORTEX Learning Engine.

    Returns scored entries and elevation candidates. Accepts ``content`` as
    CORTEX with keys ``scope``/``path`` (BLP-014 alignment).
    """
    if content:
        from ...cortex.parse_content import parse_content_entry

        parsed = parse_content_entry(content)
        if parsed:
            scope = parsed.get("scope", scope)
            path = parsed.get("path", path)

    from ...learning import (  # lazy: allow monkeypatch
        _resolve_project_root,
        list_candidates_report,
        scan_brain,
    )

    root = _resolve_project_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    scan = scan_brain(root, verbose=(scope == "workspace"))
    if scan.get("engine") == "unavailable":
        return CortexOUT.error(
            "CODEC-CORTEX Learning Engine not available. "
            "Requires codec-cortex >=0.4.0 with learning module.",
            code="ENGINE_UNAVAILABLE",
        )
    if "error" in scan:
        return CortexOUT.error(scan["error"], code="LEARN_ERROR")

    report = list_candidates_report(root)
    if isinstance(report, dict):
        candidates = []
        suppressed_candidates = []
    else:
        candidates, suppressed_candidates = report

    return CortexOUT.work(
        f"learn.scan ok count={scan.get('count', 0)} entries scanned",
        engine=scan.get("engine", "unknown"),
        total=scan.get("count", 0),
        profile=scan.get("profile", {}),
        candidates=candidates,
        suppressed_candidates=suppressed_candidates,
        suppressed_count=len(suppressed_candidates),
    )


def learn_elevate_handler(
    candidate_id: str,
    path: str | None = None,
    *,
    apply: bool = False,
    confirm_hash: str | None = None,
    lesson: str | None = None,
    cause: str | None = None,
    prevention: str | None = None,
    topic: str | None = None,
    content: str | None = None,
    scope: str = "project",
    target: str | None = None,
    confirm_axm: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Elevate a learning candidate (dry-run or apply).

    Default mode is dry-run (returns diff without changing brain).
    Pass apply=true to actually apply the elevation.

    Optional overrides (lesson/cause/prevention/topic/content) are merged into
    the patch before validation, diff rendering and preview_hash calculation.
    ``scope="workspace"`` writes meta-brain KNW (provenance/dedup/PULSE);
    ``target="AXM"`` apply requires governor/Architect role + confirm_axm.
    """
    from ...learning import _resolve_project_root, elevate_candidate  # lazy: allow monkeypatch

    root = _resolve_project_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    effective_ctx = ctx or PermissionContext.from_env()
    role = str(getattr(effective_ctx, "role", "") or "")
    scope_norm = str(scope or "project").strip().lower()
    if scope_norm not in {"project", "workspace"}:
        return CortexOUT.error("scope must be project|workspace", code="INVALID_ARGS")
    target_norm = str(target).strip().upper() if target else ""
    if target_norm and target_norm not in {"KNW", "AXM"}:
        return CortexOUT.error("target must be KNW|AXM", code="INVALID_ARGS")
    if apply:
        if role == "auditor":
            return CortexOUT.error(
                "auditor is read-only: apply denied, dry-run allowed",
                code="PERMISSION_DENIED",
            )
        if scope_norm == "workspace" and role != ROLE_GOVERNOR:
            return CortexOUT.error(
                "workspace elevation apply requires governor/Architect role",
                code="PERMISSION_DENIED",
                missing_step="governor_role",
            )
        if target_norm == "AXM":
            if role != ROLE_GOVERNOR:
                return CortexOUT.error(
                    "target=AXM apply requires governor/Architect role",
                    code="PERMISSION_DENIED",
                    missing_step="governor_role",
                )
            if not confirm_axm:
                return CortexOUT.error(
                    "target=AXM apply requires explicit confirm_axm=true (governor/Architect confirmation)",
                    code="INVALID_ARGS",
                    field="confirm_axm",
                    hint="pass confirm_axm=true after explicit Architect/governor approval",
                )

    overrides = {
        key: value
        for key, value in {
            "lesson": lesson,
            "cause": cause,
            "prevention": prevention,
            "topic": topic,
            "content": content,
        }.items()
        if value is not None
    }
    kwargs: dict[str, Any] = {"dry_run": not apply, "confirm_hash": confirm_hash}
    if overrides:
        kwargs["overrides"] = overrides
    if scope_norm != "project":
        kwargs["scope"] = scope_norm
    if target_norm:
        kwargs["target"] = target_norm
    result = elevate_candidate(root, candidate_id, **kwargs)
    if "error" in result:
        return CortexOUT.error(
            result["error"],
            code=result.get("code", "ELEVATE_ERROR"),
            preview_hash=result.get("preview_hash"),
            diff=result.get("diff"),
            diagnostics=result.get("diagnostics"),
        )

    warnings: list[str] = []
    if result.get("mode") == "applied" and scope_norm == "workspace":
        try:
            from ...pulse import record_pulse

            agent = str(
                getattr(effective_ctx, "effective_agent", "")
                or getattr(effective_ctx, "agent_id", "")
                or ""
            )
            result["pulse_event"] = record_pulse(
                root,
                task_id="-",
                kind="workspace_lesson_elevate",
                agent=agent,
                payload=(
                    f"cortex.learn.elevate workspace candidate={candidate_id} "
                    f"entry={result.get('entry', '')} "
                    f"source_project={result.get('source_project', '')} "
                    f"target={result.get('target', '')}"
                ),
            )
        except Exception as exc:  # noqa: BLE001 — audit failure never undoes write
            warnings.append(f"PULSE_NOT_RECORDED: {exc}")

    if result.get("mode") == "dry_run":
        fields: dict[str, Any] = {
            "candidate": candidate_id,
            "mode": "dry_run",
            "diff": result.get("diff", ""),
            "preview_hash": result.get("preview_hash", ""),
            "validation_errors": result.get("validation_errors", []),
        }
        if scope_norm == "workspace":
            fields.update(
                scope="workspace",
                target=result.get("target", target_norm or "KNW"),
                entry=result.get("entry", ""),
                source_project=result.get("source_project", ""),
            )
        return CortexOUT.work(
            f"learn.elevate dry-run candidate={candidate_id}", **fields
        )

    applied_fields: dict[str, Any] = {
        "candidate": candidate_id,
        "mode": "applied",
        "diff": result.get("diff", ""),
        "preview_hash": result.get("preview_hash", ""),
    }
    if scope_norm == "workspace":
        applied_fields.update(
            scope="workspace",
            target=result.get("target", target_norm or "KNW"),
            entry=result.get("entry", ""),
            section=result.get("section", ""),
            source_project=result.get("source_project", ""),
            pulse_event=result.get("pulse_event", ""),
        )
    if warnings:
        applied_fields["warnings"] = warnings
    return CortexOUT.work(
        f"learn.elevate applied candidate={candidate_id}", **applied_fields
    )
