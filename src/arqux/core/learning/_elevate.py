"""Contextual elevation logic — native, governed implementation (BLP-004)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ...constants import ARQUX_DIR, BRAIN_CORTEX, META_BRAIN_CORTEX
from ._common import (
    _build_brain_doc,
    _hash_text,
    _load_policies,
    _resolve_project_root,
    learning_engine_available,
)
from .algorithms import detect_candidates, plan_patch, render_diff
from .sections import section_for_sigil, section_title


def _preview_hash(diff: str) -> str:
    """Stable approval token for an exact learning elevation preview."""
    return _hash_text(diff)


def _brain_path(project_root: Path) -> Path:
    # project_root may be workspace/project root or .arqux dir.
    if (project_root / BRAIN_CORTEX).is_file() and project_root.name == ARQUX_DIR:
        return project_root / BRAIN_CORTEX
    if (project_root / ARQUX_DIR / BRAIN_CORTEX).is_file():
        return project_root / ARQUX_DIR / BRAIN_CORTEX
    return project_root / BRAIN_CORTEX


def _workspace_meta_brain_path(project_root: Path) -> Path | None:
    from ...state import find_workspace_root

    ws = find_workspace_root(start=str(project_root))
    if ws is None:
        return None
    base = Path(ws)
    meta = (
        base / META_BRAIN_CORTEX
        if base.name == ARQUX_DIR
        else base / ARQUX_DIR / META_BRAIN_CORTEX
    )
    return meta if meta.is_file() else None


def _load_learning_document(path: Path):
    from ...cortex.reader import cortex_to_dict
    from .document import from_cortex_dict

    return from_cortex_dict(cortex_to_dict(path.read_text(encoding="utf-8")))


_ALLOWED_OVERRIDES = ("lesson", "cause", "prevention", "topic", "content")


def _merge_overrides(patch: Any, overrides: dict[str, Any] | None) -> dict[str, Any] | None:
    if not overrides:
        return None
    unknown = sorted(set(overrides) - set(_ALLOWED_OVERRIDES))
    if unknown:
        return {
            "error": f"unsupported override field(s): {', '.join(unknown)}",
            "code": "INVALID_ARGS",
            "allowed": list(_ALLOWED_OVERRIDES),
        }
    merged = dict(getattr(patch, "new_entry_value", {}) or {})
    for key in _ALLOWED_OVERRIDES:
        if key in overrides and overrides[key] is not None:
            merged[key] = str(overrides[key])
    patch.new_entry_value = merged
    return None


def _project_label(project_root: Path | str) -> str:
    path = Path(project_root)
    if path.name == ARQUX_DIR:
        path = path.parent
    return path.name or "project"


def _workspace_entry_name(project_label: str, base_name: str) -> str:
    slug = re.sub(r"[^a-z0-9_]+", "_", str(project_label).casefold()).strip("_") or "project"
    clean = re.sub(r"[^a-z0-9_]+", "_", str(base_name or "elevated").casefold()).strip("_") or "elevated"
    return f"{slug}_{clean}"[:80]


def _planned_entry(target: Any) -> tuple[str, str, dict[str, Any]]:
    """Neutralized fallback: no placeholder payload is ever fabricated.

    Real values come from aggregate/plan_patch/overrides. An empty fallback is
    rejected by the shared validator instead of writing boilerplate.
    """
    new_sigil = getattr(target, "target", "KNW")
    new_name = getattr(target, "candidate_id", "elevated")
    return new_sigil, new_name, {}


def _validate_elevation_payload(
    new_sigil: str,
    new_value: dict[str, Any],
    diff: str,
) -> list[str]:
    problems: list[str] = []
    serialized_values = [str(v).strip() for v in new_value.values()]
    if not new_value:
        problems.append("proposed elevation contains no fields")
    if any(v in {"", "[]", "{}", "None"} for v in serialized_values):
        problems.append("proposed elevation contains empty fields")
    generic_markers = [
        "elevated_outcome",
        'input:""',
        'output:""',
        'date:""',
        'input=""',
        'output=""',
        'date=""',
    ]
    if any(marker in diff for marker in generic_markers):
        problems.append("proposed elevation contains generic or placeholder content")
    if new_sigil not in {"SES", "LNG", "KNW", "CNST", "STP", "AXM"}:
        problems.append(f"unexpected elevation target: {new_sigil}")
    boilerplate = {"active", "pending", "follow_policy", "not_applicable", "not_specified"}
    for key, val in new_value.items():
        v = str(val).strip()
        if str(key).casefold() == "status":
            # Structural status (e.g. KNW status:active) is a valid contract
            # field, not boilerplate prose. Placeholder vocabulary below still
            # applies to content-bearing fields.
            continue
        if v.lower() in boilerplate:
            problems.append(f"boilerplate value in {key}: {v!r} — elevation refused")
    # A4 (EXPERTA 2026-12-09): governance defaults are not lessons. Refuse
    # drafts whose only content is the engine's own placeholder vocabulary or
    # a count of lifecycle states.
    low_value = {
        "related_occurrences", "consult_this_decision", "elevated_lesson",
        "elevated_outcome", "elevated_knowledge", "elevated_constraint",
        "next_action", "elevated_from_recurrent_nxt",
    }
    lifecycle = {
        "closed", "open", "active", "in_progress", "done", "pending",
        "completed", "ok", "success", "failed",
    }
    for key, val in new_value.items():
        v = str(val).strip()
        low = v.casefold()
        if low in low_value:
            problems.append(f"placeholder value in {key}: {v!r} — elevation refused")
            continue
        match = re.match(r"recurring pattern across \d+ sessions:\s*(.*)$", low)
        if match:
            parts = [p.strip() for p in match.group(1).split(";") if p.strip()]
            if parts and all(p in lifecycle for p in parts):
                problems.append(
                    f"generic session-count lesson in {key}: {v!r} — elevation refused"
                )
    if new_sigil == "LNG" and not str(new_value.get("lesson", "")).strip():
        problems.append("LNG elevation requires a non-empty lesson")
    if new_sigil == "KNW" and not str(new_value.get("content", "")).strip():
        problems.append("KNW elevation requires a non-empty content")
    if new_sigil == "KNW" and not str(new_value.get("topic", "")).strip():
        problems.append("KNW elevation requires a non-empty topic")
    if new_sigil == "AXM" and not str(new_value.get("content", new_value.get("lesson", ""))).strip():
        problems.append("AXM elevation requires a non-empty content")
    return problems


def _quote_cortex_val(val: Any) -> str:
    from ...formats import _escape_attr_string
    s = str(val)
    if any(c in s for c in (" ", ",", '"', "'", "{", "}", "\n", "\r", "\t")):
        return '"' + _escape_attr_string(s) + '"'
    return s


def _format_attrs(value: dict[str, Any]) -> str:
    return "{" + ", ".join(f"{k}:{_quote_cortex_val(v)}" for k, v in value.items()) + "}"


def _diagnostic_signature(diag: str) -> str:
    """Diagnostic identity without the volatile ``(line N)`` suffix.

    Inserting one entry shifts the line numbers of every later entry; a
    pre-existing error that only moved lines is not introduced by this write.
    """
    return re.sub(r"\s*\(line \d+\)\s*$", "", str(diag))


def _apply_patch_governed(brain_file: Path, section_id: str, sigil: str, name: str, value: dict[str, Any]) -> dict[str, Any]:
    from collections import Counter

    from ...concurrency import reentrant_file_lock
    from ...core.state._crud import cortex_error_diagnostics
    from ...cortex.atomic import atomic_write_text
    from ...cortex.reader import cortex_to_dict
    from ...cortex.transaction import guard_write
    from ...cortex.writer import write_cortex_from_json

    # AXM:silent_corruption — read → mutate → write → verify → rollback is one
    # critical section across processes (the shared meta-brain receives
    # concurrent WRK:last_touch updates from other projects).
    with reentrant_file_lock(brain_file.with_name(brain_file.name + ".lock")):
        before_text = brain_file.read_text(encoding="utf-8")
        try:
            before_diags: Counter[str] | None = Counter(
                _diagnostic_signature(d) for d in cortex_error_diagnostics(brain_file)
            )
        except Exception:  # noqa: BLE001 - pre-existing undiagnosable artifact
            before_diags = None
        doc = cortex_to_dict(before_text)
        sections = doc.setdefault("sections", [])
        target = None
        for sec in sections:
            if str(sec.get("id")) == str(section_id):
                target = sec
                break
        if target is None:
            target = {"id": str(section_id), "title": section_title(section_id) or "", "entries": [], "comments": []}
            sections.append(target)
        target.setdefault("entries", [])

        # Idempotent replace if same sigil:name exists in target section.
        entry = {"sigil": sigil, "name": name, "attrs": dict(value)}
        replaced = False
        for i, existing in enumerate(target.get("entries") or []):
            if isinstance(existing, dict) and existing.get("sigil") == sigil and existing.get("name") == name:
                target["entries"][i] = entry
                replaced = True
                break
        if not replaced:
            target["entries"].append(entry)

        after_text = write_cortex_from_json(doc)
        result = atomic_write_text(after_text, str(brain_file))
        # AXM:silent_corruption — no ok before validating what was written.
        # Only NEW error-severity diagnostics introduced by this write abort
        # and roll back (an artifact already malformed stays editable).
        try:
            after_raw = cortex_error_diagnostics(brain_file)
            after_diags: Counter[str] | None = Counter(
                _diagnostic_signature(d) for d in after_raw
            )
        except Exception as exc:  # noqa: BLE001
            if before_diags is not None:
                atomic_write_text(before_text, str(brain_file), keep_backup=False)
                return {
                    "error": "elevation write left the artifact unreadable; reverted",
                    "diagnostics": [f"cortex_error_diagnostics raised: {exc}"],
                }
            after_diags = None
        if before_diags is not None and after_diags is not None:
            new_errors = after_diags - before_diags
            if new_errors:
                atomic_write_text(before_text, str(brain_file), keep_backup=False)
                new_msgs = sorted(
                    {
                        d for d in after_raw
                        if _diagnostic_signature(d) in new_errors
                    }
                )
                return {
                    "error": "elevation write produced codec errors; reverted",
                    "diagnostics": new_msgs,
                }
        violation = guard_write(str(brain_file), before_text, allowed_sections=[str(section_id)])
        if violation:
            atomic_write_text(before_text, str(brain_file), keep_backup=False)
            return {"error": violation.get("error", "transaction guard rejected write"), **violation}
        return {"ok": True, "bytes_written": getattr(result, "bytes_written", None), "section": str(section_id)}


def elevate_candidate(
    project_root: Path,
    candidate_id: str,
    *,
    dry_run: bool = True,
    confirm_hash: str | None = None,
    overrides: dict[str, Any] | None = None,
    scope: str = "project",
    target: str | None = None,
) -> dict[str, Any]:
    """Elevate a candidate (SES→LNG or LNG→KNW, governed).

    When ``dry_run=True`` (default), returns the diff without applying.
    When ``dry_run=False``, applies only with a valid ``confirm_hash`` and
    through governed write (writer+atomic+transaction guard).

    ``overrides`` (lesson/cause/prevention/topic/content) are merged into the
    patch BEFORE validation -> diff -> preview_hash, so the reviewed hash always
    covers the exact payload that will be written.

    ``scope="workspace"`` elevates a project LNG candidate into the workspace
    meta-brain ($3 KNOWLEDGE KNW by default; $2 AXIOMS AXM only with governor
    confirmation in the handler), adding provenance, deterministic dedup and a
    fail-closed meta-brain resolution + guarded write.
    """
    ok, cause = learning_engine_available()
    if not ok:
        return {"error": "learning engine unavailable", "cause": cause or "unknown"}

    scope_norm = str(scope or "project").strip().lower()
    if scope_norm not in {"project", "workspace"}:
        return {"error": "scope must be project|workspace", "code": "INVALID_ARGS"}
    requested_target = str(target).strip().upper() if target else ""
    if requested_target and requested_target not in {"KNW", "AXM"}:
        return {"error": "target must be KNW|AXM", "code": "INVALID_ARGS"}

    try:
        brain_doc = _build_brain_doc(project_root)
        if not brain_doc:
            return {"error": "could_not_build_document"}

        policy_set = _load_policies(project_root)
        candidates = detect_candidates(brain_doc, path=project_root)

        candidate = None
        for c in candidates:
            if getattr(c, "candidate_id", None) == candidate_id:
                candidate = c
                break
        if candidate is None:
            return {"error": f"candidate {candidate_id!r} not found", "code": "NOT_FOUND"}

        root = _resolve_project_root(str(project_root)) or Path(project_root)

        if scope_norm == "project":
            if requested_target and requested_target != str(getattr(candidate, "target", "")):
                return {
                    "error": "target override is only supported for scope=workspace",
                    "code": "INVALID_ARGS",
                }
            patch = plan_patch(brain_doc, policy_set, candidate)
            if getattr(patch, "mode", "") == "block":
                return {"error": f"elevation blocked: {getattr(patch, 'reason', 'blocked')}"}
            merge_error = _merge_overrides(patch, overrides)
            if merge_error is not None:
                return merge_error

            new_sigil = patch.new_entry_sigil or getattr(candidate, "target", "KNW")
            new_name = patch.new_entry_name
            new_value = dict(patch.new_entry_value or {})
            if not new_name or not new_value:
                fallback_sigil, fallback_name, fallback_value = _planned_entry(candidate)
                new_sigil = new_sigil or fallback_sigil
                new_name = new_name or fallback_name
                if not new_value:
                    new_value = fallback_value

            patch.new_entry_sigil = new_sigil
            patch.new_entry_name = new_name
            patch.new_entry_value = new_value
            diff = render_diff(brain_doc, patch)
            validation_errors = _validate_elevation_payload(new_sigil, new_value, diff)
            preview_hash = _preview_hash(diff)

            if dry_run:
                return {
                    "mode": "dry_run",
                    "scope": "project",
                    "target": new_sigil,
                    "diff": diff,
                    "candidate": candidate_id,
                    "preview_hash": preview_hash,
                    "validation_errors": validation_errors,
                }

            if validation_errors:
                return {
                    "error": "unsafe elevation blocked: " + "; ".join(validation_errors),
                    "preview_hash": preview_hash,
                    "diff": diff,
                }

            if confirm_hash != preview_hash:
                return {
                    "error": (
                        "preview approval required before applying elevation. "
                        "Run dry-run, review the exact diff, then pass confirm_hash."
                    ),
                    "preview_hash": preview_hash,
                    "diff": diff,
                }

            brain_file = _brain_path(root)
            section = section_for_sigil(new_sigil, brain_doc) or patch.target_section
            applied = _apply_patch_governed(brain_file, section, new_sigil, new_name, new_value)
            if "error" in applied:
                return {"error": f"elevation write failed: {applied['error']}", "preview_hash": preview_hash, "diff": diff, **{k:v for k,v in applied.items() if k!='error'}}

            return {
                "mode": "applied",
                "scope": "project",
                "target": new_sigil,
                "diff": diff,
                "candidate": candidate_id,
                "preview_hash": preview_hash,
                "section": section,
            }

        # scope == workspace: promote a project LNG candidate into meta-brain.
        src_entries = list(getattr(candidate, "source_entries", []) or [])
        if not src_entries or any(not str(e).startswith("LNG:") for e in src_entries):
            return {
                "error": "workspace elevation requires a project candidate sourced from LNG entries",
                "code": "INVALID_ARGS",
            }
        meta_path = _workspace_meta_brain_path(root)
        if meta_path is None:
            return {
                "error": "workspace meta-brain.cortex not found — workspace elevation is fail-closed",
                "code": "NOT_FOUND",
            }
        meta_doc = _load_learning_document(meta_path)
        patch = plan_patch(brain_doc, policy_set, candidate)
        if getattr(patch, "mode", "") == "block":
            return {"error": f"elevation blocked: {getattr(patch, 'reason', 'blocked')}"}

        effective_target = requested_target or "KNW"
        base_name = patch.new_entry_name or getattr(candidate, "candidate_id", "elevated")
        project_label = _project_label(root)
        entry_name = _workspace_entry_name(project_label, base_name)
        patch.new_entry_sigil = effective_target
        patch.new_entry_name = entry_name
        merge_error = _merge_overrides(patch, overrides)
        if merge_error is not None:
            return merge_error

        value = dict(patch.new_entry_value or {})
        source_lesson = ", ".join(src_entries[:10]) + ("..." if len(src_entries) > 10 else "")
        value["source_project"] = project_label
        value["source_lesson"] = source_lesson
        value["evidence_ref"] = candidate_id
        patch.new_entry_value = value

        section = section_for_sigil(effective_target, meta_doc) or (
            "$2" if effective_target == "AXM" else "$3"
        )
        patch.target_layer = effective_target
        patch.target_section = section
        patch.affected_files = [".arqux/meta-brain.cortex"]
        diff = render_diff(meta_doc, patch)
        validation_errors = _validate_elevation_payload(effective_target, value, diff)
        if effective_target == "AXM":
            # The workspace meta-brain is a Level-1 artifact: codec-cortex
            # classifies an artifact carrying AXM as a skill and flags every
            # live-state sigil (FCS/OBJ/DOM...) with E023. Writing AXM there
            # corrupts the shared meta-brain for every project.
            validation_errors = list(validation_errors) + [
                "AXM cannot be written to the workspace meta-brain: a Level-1 "
                "artifact forbids AXM alongside live-state sigils (codec E023)"
            ]
        preview_hash = _preview_hash(diff)
        base_result = {
            "scope": "workspace",
            "target": effective_target,
            "candidate": candidate_id,
            "diff": diff,
            "preview_hash": preview_hash,
            "entry": f"{effective_target}:{entry_name}",
            "source_project": project_label,
            "source_lesson": source_lesson,
        }

        if dry_run:
            return {
                "mode": "dry_run",
                "validation_errors": validation_errors,
                **base_result,
            }

        if validation_errors:
            return {
                "error": "unsafe elevation blocked: " + "; ".join(validation_errors),
                "preview_hash": preview_hash,
                "diff": diff,
            }

        if confirm_hash != preview_hash:
            return {
                "error": (
                    "preview approval required before applying elevation. "
                    "Run dry-run, review the exact diff, then pass confirm_hash."
                ),
                "preview_hash": preview_hash,
                "diff": diff,
            }

        applied = _apply_patch_governed(meta_path, section, effective_target, entry_name, value)
        if "error" in applied:
            return {
                "error": f"elevation write failed: {applied['error']}",
                "preview_hash": preview_hash,
                "diff": diff,
                **{k: v for k, v in applied.items() if k != "error"},
            }

        return {
            "mode": "applied",
            "section": section,
            "written": str(meta_path),
            **base_result,
        }

    except Exception as exc:
        return {"error": str(exc)}


__all__ = ["elevate_candidate"]
