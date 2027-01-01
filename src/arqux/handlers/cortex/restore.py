"""cortex.restore_backup — sanctioned restore from a .bak generation.

Backup protocol (issue
2026-11-17-protocolo-oficial-de-copias-de-respaldo-bak-bak-):

- Writers (``arqux/cortex/atomic.py``) keep exactly two generations next
  to every governed .cortex file: ``<name>.bak`` (the state immediately
  before the last write) and ``<name>.bak.1`` (the generation before
  that). Both are safety nets for the last write, NOT history — history
  lives in PULSE/timelog and in ``arqux backup`` tarballs.
- Manual copy/rename of a .bak over its target is FORBIDDEN
  (AXM:no_direct_edit). This handler is the only sanctioned restore path:
  it validates and stages the backup INSIDE the same lock the writers
  use, swaps the target atomically, and only then rotates the current
  state into the backup chain — a failed restore is a true no-op.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import secrets
import shutil
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from ...concurrency import reentrant_file_lock
from ...constants import PERMISSION_DENIED, ROLE_GOVERNOR
from ...cortex.reader import cortex_structure_problems
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext, PermissionDenied
from ...state import cortex_read

_TRUE_STRINGS = {"true", "1", "yes", "on"}
_FALSE_STRINGS = {"false", "0", "no", "off", ""}


def _parse_backup(path: Path) -> tuple[dict, str]:
    """Validate a backup copy and return ``(parsed, validation)``.

    The strict codec rejects content outside sections (S005), which is fatal
    for legal ArqUX artifacts such as a sectionless vault policy. Recovery
    must not be blocked by a format the rest of the system reads and writes:
    when the codec refuses, fall back to ArqUX's own section-agnostic
    structural scanner (parser authority, see ``cortex.reader``).
    """
    try:
        return cortex_read(path), "codec"
    except FileNotFoundError:
        raise
    except Exception as codec_exc:  # noqa: BLE001
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise ValueError(f"cannot read backup as UTF-8 text: {exc}") from exc
        problems = cortex_structure_problems(text)
        if problems:
            raise ValueError(
                f"{codec_exc}; native structure check failed: {problems[0]}"
            ) from codec_exc
        return {"sections": []}, "structural"


def _mtime(path: Path) -> str:
    with contextlib.suppress(OSError):
        return path.stat().st_mtime.__str__()
    return ""


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _coerce_bool(value: object, name: str, default: bool) -> tuple[bool | None, str | None]:
    """Strict boolean coercion for direct (non-MCP) callers.

    ``"false"``/``"0"`` are falsy strings in Python but MUST mean False
    here — the old truthiness check applied the restore on force="false".
    """
    if value is None:
        return default, None
    if isinstance(value, bool):
        return value, None
    if isinstance(value, str):
        v = value.strip().lower()
        if v in _TRUE_STRINGS:
            return True, None
        if v in _FALSE_STRINGS:
            return False, None
    if isinstance(value, int) and value in (0, 1):  # bool already handled above
        return bool(value), None
    return None, f"{name} must be a boolean, got {value!r}"


def _coerce_generation(value: object) -> tuple[int | None, str | None]:
    """Strict generation coercion: int 0|1 or the strings "0"/"1".

    ``True``/``1.0`` must NOT pass as generation=1 (bool is an int
    subclass and 1.0 == 1 — issue 2026-11-20).
    """
    if value is None:
        return None, None
    if isinstance(value, bool):
        return None, f"invalid generation={value!r} (must be 0 or 1)"
    if isinstance(value, int) and value in (0, 1):
        return value, None
    if isinstance(value, str) and value.strip() in ("0", "1"):
        return int(value.strip()), None
    return None, f"invalid generation={value!r} (must be 0 for .bak or 1 for .bak.1)"


def _is_identity_target(target: Path) -> bool:
    return target.parent.name.casefold() == "identities" and target.suffix.casefold() == ".cortex"


_PRIVATE_RE = re.compile(
    r"-----BEGIN .*PRIVATE KEY|/home/|\b(?:sk|ghp|gho|xox[baprs])-[\w-]{12,}"
)


def _plain(value: object, size: int, label: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string")
    text = unicodedata.normalize("NFC", value.strip())
    if not text or len(text) > size or any(not c.isprintable() or c in "{}" for c in text):
        raise ValueError(f"{label}: one plain line, max {size}, no braces or controls")
    if _PRIVATE_RE.search(text):
        raise ValueError(f"{label}: remove sensitive content")
    return text


def _behavior_receipt(
    target: Path,
    event: str,
    ctx: PermissionContext,
    *,
    state: str,
    before_text: str,
    after_text: str,
    source_sha256: str,
    reason: str,
    authorization_ref: str,
    restored_from: str,
) -> str:
    """Audit receipt for a governor-approved identity restore.

    The filename is a 20-hex event id so the personal-learning audit readers
    can index it; ``changes`` stays empty so it never counts as guidance
    history or consumes a pending hypothesis.
    """
    from ...cortex.atomic import atomic_write_text

    audit = target.parent.parent / "behavior-audit"
    if audit.is_symlink() or (audit.exists() and not audit.is_dir()):
        raise OSError("Linked or invalid audit directory")
    audit.mkdir(mode=0o700, exist_ok=True)
    receipt = audit / f"{event}.json"
    if state == "approved" and (
        receipt.exists()
        or receipt.is_symlink()
        or Path(str(receipt) + ".lock").is_symlink()
    ):
        raise OSError("Review already used")
    info = {
        "agent": target.stem,
        "actor": ctx.agent_id,
        "action": "restore",
        "name": "restore",
        "changes": [],
        "event": event,
        "transport": "cortex.restore_backup",
        "before": hashlib.sha256(before_text.encode("utf-8")).hexdigest(),
        "after": hashlib.sha256(after_text.encode("utf-8")).hexdigest(),
        "source_sha256": source_sha256,
        "reason": reason,
        "authorization_ref": authorization_ref,
        "restored_from": restored_from,
        "utc": datetime.now(timezone.utc).isoformat(),
    }
    payload = json.dumps(dict(info, state=state), sort_keys=True) + "\n"
    atomic_write_text(payload, str(receipt), keep_backup=False)
    if receipt.read_text(encoding="utf-8") != payload:
        raise OSError("audit receipt readback failed")
    return str(receipt)


def restore_backup_handler(
    path: str,
    generation: int | None = None,
    dry_run: bool = True,
    force: bool = False,
    ctx: PermissionContext | None = None,
    expected_sha256: str | None = None,
    approve_behavior: bool = False,
    behavior_reason: str | None = None,
    authorization_ref: str | None = None,
) -> CortexOUT:
    """Restore a .cortex file from its .bak / .bak.1 generation.

    Default is a dry-run preview (no mutation). Pass dry_run=False and
    force=True to apply. ``expected_sha256`` (from a prior preview's
    ``source_sha256``) binds apply to the exact backup bytes reviewed —
    the restore aborts with PREVIEW_MISMATCH if the backup changed.
    The current state is rotated into the backup chain only AFTER the
    target swap succeeds, so a failed restore never destroys a
    generation.
    """
    # Strict flag coercion — string callers must not sneak past the gates.
    dry_run, err = _coerce_bool(dry_run, "dry_run", True)
    if err:
        return CortexOUT.error(err, code="INVALID_ARGS")
    force, err = _coerce_bool(force, "force", False)
    if err:
        return CortexOUT.error(err, code="INVALID_ARGS")
    approve_behavior, err = _coerce_bool(approve_behavior, "approve_behavior", False)
    if err:
        return CortexOUT.error(err, code="INVALID_ARGS")
    gen_arg, err = _coerce_generation(generation)
    if err:
        return CortexOUT.error(err, code="INVALID_ARGS")
    if expected_sha256 is not None and (
        not isinstance(expected_sha256, str) or not expected_sha256.strip()
    ):
        return CortexOUT.error(
            f"expected_sha256 must be a non-empty sha256 hex string, got {expected_sha256!r}",
            code="INVALID_ARGS",
        )

    # Resolve target + generation. A .bak/.bak.1 suffix in ``path`` is
    # authoritative: it selects both the target and the generation, and a
    # conflicting explicit generation is rejected instead of silently
    # restoring from a different file than the one named.
    target = Path(path).resolve()
    name = target.name
    suffix_gen: int | None = None
    for suffix, gen in ((".bak.1", 1), (".bak", 0)):
        if name.endswith(suffix):
            suffix_gen = gen
            target = target.with_name(name[: -len(suffix)])
            break
    if gen_arg is not None and suffix_gen is not None and gen_arg != suffix_gen:
        return CortexOUT.error(
            f"generation={gen_arg} conflicts with the {name[name.rfind('.bak'):] if '.bak' in name else 'backup'} "
            f"suffix in path (which implies generation={suffix_gen})",
            code="INVALID_ARGS",
        )
    generation = (
        suffix_gen if suffix_gen is not None
        else gen_arg if gen_arg is not None
        else 0
    )

    # Role enforcement INSIDE the handler: dispatch (server/cli) also
    # runs ctx.check, but a direct Python caller must not bypass it —
    # the auditor may preview (non-mutating) but never apply.
    eff_ctx = ctx if ctx is not None else PermissionContext.from_env()
    try:
        eff_ctx.check(
            "cortex.restore_backup",
            path=str(path),
            generation=generation,
            dry_run=dry_run,
            force=force,
        )
    except PermissionDenied as exc:
        return CortexOUT.error(
            getattr(exc, "reason", str(exc)), code=PERMISSION_DENIED
        )

    bak = target.with_name(target.name + (".bak" if generation == 0 else ".bak.1"))
    if not bak.exists():
        return CortexOUT.error(f"backup not found: {bak}", code="NOT_FOUND")

    # Preview validation — no lock needed, nothing mutates. The apply
    # path re-validates the staged bytes inside the lock.
    try:
        parsed, validation = _parse_backup(bak)
    except FileNotFoundError:
        return CortexOUT.error(f"backup not found: {bak}", code="NOT_FOUND")
    except Exception as exc:  # noqa: BLE001
        return CortexOUT.error(
            f"backup is not parseable as CORTEX, restore aborted: {exc}",
            code="VALIDATION_FAILED",
        )

    try:
        source_sha256 = _file_sha256(bak)
    except OSError:
        source_sha256 = ""
    entry_count = sum(len(s.get("entries", [])) for s in parsed.get("sections", []))
    details = {
        "target": str(target),
        "source": str(bak),
        "generation": generation,
        "source_bytes": bak.stat().st_size if bak.exists() else None,
        "source_mtime": _mtime(bak),
        "source_sha256": source_sha256,
        "source_sections": len(parsed.get("sections", [])),
        "source_entries": entry_count,
        "source_validation": validation,
        "target_exists": target.exists(),
        "target_bytes": target.stat().st_size if target.exists() else None,
    }
    behavior_change = False
    behavior_before = behavior_after = 0
    behavior_check = "not_identity"
    if _is_identity_target(target) and target.exists():
        try:
            from ...cortex.atomic import guidance_differs, guidance_projection

            preview_before = target.read_text(encoding="utf-8")
            preview_after = bak.read_text(encoding="utf-8")
            behavior_change = guidance_differs(preview_before, preview_after)
            behavior_before = len(guidance_projection(preview_before))
            behavior_after = len(guidance_projection(preview_after))
            behavior_check = "ok"
        except (OSError, UnicodeError):
            behavior_change = None
            behavior_check = "unreadable"
    if _is_identity_target(target):
        details.update(
            {
                "behavior_target": True,
                "behavior_change": behavior_change,
                "behavior_entries_before": behavior_before,
                "behavior_entries_after": behavior_after,
                "behavior_check": behavior_check,
                "requires_behavior_approval": behavior_change is True,
            }
        )
    if expected_sha256 is not None:
        details["expected_sha256"] = expected_sha256
        details["sha256_matches"] = (
            source_sha256 == expected_sha256.strip().lower()
        )

    if dry_run:
        return CortexOUT.work(
            f"cortex.restore_backup preview target={target.name} source={bak.name} "
            f"entries={entry_count} sha256={source_sha256[:12]}… "
            f"(dry_run — pass dry_run=False force=True to apply; "
            f"expected_sha256 binds the apply to this preview)",
            dry_run=True,
            **details,
        )

    if not force:
        return CortexOUT.error(
            "refusing to restore without force=True (deliberate recovery operation)",
            code="FORCE_REQUIRED",
        )
    if not target.exists():
        return CortexOUT.error(
            f"target not found: {target} (restore only replaces an existing file)",
            code="NOT_FOUND",
        )

    behavior_event: str | None = None
    behavior_reason_text = ""
    behavior_auth = ""
    before_text = ""
    after_text = ""

    # Same lock the writers use (core/state/_crud.py). EVERYTHING that can
    # fail — lock, stat, staging, parse, replace, rotation — lives inside
    # this try so any OSError surfaces as RESTORE_FAILED, never raw.
    try:
        with reentrant_file_lock(target.with_name(target.name + ".lock")):
            from ...cortex.atomic import (
                AtomicWriteError,
                approved_transition,
                guard_guidance,
                guidance_differs,
                guidance_projection,
            )
            is_identity = _is_identity_target(target)
            if is_identity:
                try:
                    before_text = target.read_text(encoding="utf-8")
                    after_text = bak.read_text(encoding="utf-8")
                except (OSError, UnicodeError) as exc:
                    return CortexOUT.error(
                        f"cannot read restore texts: {exc}", code="RESTORE_FAILED"
                    )
                behavior_change = guidance_differs(before_text, after_text)
                details["behavior_change"] = behavior_change
                details["behavior_entries_before"] = len(guidance_projection(before_text))
                details["behavior_entries_after"] = len(guidance_projection(after_text))
                details["requires_behavior_approval"] = behavior_change
            else:
                behavior_change = False
            # TOCTOU fix: re-hash the backup INSIDE the lock and bind it to
            # the preview when expected_sha256 was given — the bytes we are
            # about to restore are the bytes that were reviewed.
            try:
                locked_sha256 = _file_sha256(bak)
                details["source_bytes"] = bak.stat().st_size
                details["source_mtime"] = _mtime(bak)
            except OSError as exc:
                return CortexOUT.error(
                    f"cannot read backup under lock: {exc}", code="RESTORE_FAILED"
                )
            if (
                expected_sha256 is not None
                and locked_sha256 != expected_sha256.strip().lower()
            ):
                return CortexOUT.error(
                    f"backup changed since preview: expected sha256="
                    f"{expected_sha256.strip().lower()} actual={locked_sha256}",
                    code="PREVIEW_MISMATCH",
                )
            if behavior_change:
                if eff_ctx.role != ROLE_GOVERNOR:
                    return CortexOUT.error(
                        "restoring personal guidance requires governor",
                        code=PERMISSION_DENIED,
                    )
                if not approve_behavior:
                    return CortexOUT.error(
                        "identity restore changes SKL:behavior_ guidance; pass "
                        "approve_behavior=true with behavior_reason and authorization_ref",
                        code="BEHAVIOR_REVIEW_REQUIRED",
                        behavior_change=True,
                        behavior_entries_before=details["behavior_entries_before"],
                        behavior_entries_after=details["behavior_entries_after"],
                        requires_behavior_approval=True,
                    )
                try:
                    behavior_reason_text = _plain(behavior_reason, 180, "behavior_reason")
                    behavior_auth = _plain(authorization_ref, 120, "authorization_ref")
                except ValueError as exc:
                    return CortexOUT.error(str(exc), code="INVALID_ARGS")
                if not behavior_reason_text or not behavior_auth:
                    return CortexOUT.error(
                        "behavior_reason and authorization_ref are required",
                        code="INVALID_ARGS",
                    )
                behavior_event = secrets.token_hex(10)
                try:
                    _behavior_receipt(
                        target,
                        behavior_event,
                        eff_ctx,
                        state="approved",
                        before_text=before_text,
                        after_text=after_text,
                        source_sha256=locked_sha256,
                        reason=behavior_reason_text,
                        authorization_ref=behavior_auth,
                        restored_from=bak.name,
                    )
                except Exception as exc:  # noqa: BLE001
                    return CortexOUT.error(
                        f"cannot record behavior restore approval: {exc}",
                        code="RESTORE_FAILED",
                    )
                try:
                    with approved_transition(target, before_text, after_text):
                        guard_guidance(target, after_text)
                except (AtomicWriteError, UnicodeError) as exc:
                    return CortexOUT.error(str(exc), code="IDENTITY_PROTECTED")
            else:
                try:
                    guard_guidance(target, after_text)
                except (AtomicWriteError, UnicodeError) as exc:
                    return CortexOUT.error(str(exc), code="IDENTITY_PROTECTED")

            tmps: list[str] = []
            try:
                fd, tmp_restore = tempfile.mkstemp(
                    dir=target.parent,
                    prefix=target.name + ".",
                    suffix=".tmp",
                )
                os.close(fd)
                tmps.append(tmp_restore)
                fd, tmp_target = tempfile.mkstemp(
                    dir=target.parent,
                    prefix=target.name + ".",
                    suffix=".tmp",
                )
                os.close(fd)
                tmps.append(tmp_target)

                # 1. Stage the backup and validate THE STAGED BYTES — the
                #    exact content that will land on the target.
                shutil.copy2(bak, tmp_restore)
                try:
                    staged, staged_validation = _parse_backup(Path(tmp_restore))
                except Exception as exc:  # noqa: BLE001
                    return CortexOUT.error(
                        f"backup is not parseable as CORTEX, restore aborted: {exc}",
                        code="VALIDATION_FAILED",
                    )
                staged_entries = sum(
                    len(s.get("entries", [])) for s in staged.get("sections", [])
                )

                # 2. Snapshot the current target (pre-restore state).
                shutil.copy2(target, tmp_target)

                # 3. Atomic restore. On failure NOTHING was rotated — the
                #    chain and the target are untouched (true no-op; the
                #    old code rotated .bak->.bak.1 and target->.bak BEFORE
                #    this replace, so a failed restore destroyed a
                #    generation — issue 2026-11-20).
                os.replace(tmp_restore, target)
                if target.suffix == ".cortex":
                    from ...security import seal_cortex_file

                    seal_cortex_file(target)

                # 4. Rotate the chain best-effort: old .bak -> .bak.1,
                #    snapshot -> .bak. The restore already succeeded, so a
                #    rotation failure degrades the safety net but is
                #    reported, not hidden.
                current_bak = target.with_name(target.name + ".bak")
                previous_bak = current_bak.with_name(current_bak.name + ".1")
                rotated_to: str | None = None
                rotation_warning: str | None = None
                try:
                    if current_bak.exists():
                        os.replace(current_bak, previous_bak)
                    # Atomic move: .bak lands whole or not at all; on
                    # failure tmp_target survives for the preserve path.
                    os.replace(tmp_target, current_bak)
                    tmps.remove(tmp_target)
                    rotated_to = str(current_bak)
                except OSError as exc:
                    # Rotation failed AFTER the restore succeeded. Roll the
                    # chain back best-effort and preserve the pre-restore
                    # snapshot as <target>.bak.pre-restore (covered by the
                    # backup "*.bak.*" exclusion) so no state is lost.
                    with contextlib.suppress(OSError):
                        if previous_bak.exists() and not current_bak.exists():
                            os.replace(previous_bak, current_bak)
                    preserved: str | None = None
                    with contextlib.suppress(OSError):
                        keep = target.with_name(target.name + ".bak.pre-restore")
                        os.replace(tmp_target, keep)
                        tmps.remove(tmp_target)
                        preserved = str(keep)
                    rotation_warning = (
                        f"restore applied but backup-chain rotation failed: {exc}"
                        + (f"; pre-restore state preserved at {preserved}" if preserved else "")
                    )
            except OSError as exc:
                return CortexOUT.error(f"restore failed: {exc}", code="RESTORE_FAILED")
            finally:
                for tmp in tmps:
                    with contextlib.suppress(OSError):
                        os.remove(tmp)

            if behavior_event is not None:
                try:
                    restored_text = target.read_text(encoding="utf-8")
                    _behavior_receipt(
                        target,
                        behavior_event,
                        eff_ctx,
                        state="applied",
                        before_text=before_text,
                        after_text=restored_text,
                        source_sha256=locked_sha256,
                        reason=behavior_reason_text,
                        authorization_ref=behavior_auth,
                        restored_from=bak.name,
                    )
                except Exception as exc:  # noqa: BLE001
                    rotation_warning = (
                        (rotation_warning + "; ") if rotation_warning else ""
                    ) + f"behavior audit receipt stayed approved: {exc}"

            fields = {
                "dry_run": False,
                "rotated_to": rotated_to,
                "source_sha256": locked_sha256,
                "source_entries": staged_entries,
                "source_validation": staged_validation,
            }
            if rotation_warning:
                fields["warning"] = rotation_warning
            return CortexOUT.work(
                f"cortex.restore_backup ok target={target.name} "
                f"restored_from={bak.name} entries={staged_entries} "
                f"sha256={locked_sha256[:12]}…"
                + (f" rotated_to={current_bak.name}" if rotated_to else ""),
                **{**details, **fields},
            )
    except (OSError, TimeoutError) as exc:
        return CortexOUT.error(f"restore failed: {exc}", code="RESTORE_FAILED")


handler_schemas = [
    {
        "name": "cortex.restore_backup",
        "fn": restore_backup_handler,
        "description": (
            "Restore a .cortex file from its .bak (generation=0) or "
            ".bak.1 (generation=1) backup — the ONLY sanctioned restore path "
            "(manual copy/rename is forbidden, AXM:no_direct_edit). A "
            ".bak/.bak.1 suffix in path selects the generation and overrides "
            "the parameter (conflicts are rejected). Validates the staged "
            "backup bytes inside the writer lock; dry_run=True (default) "
            "previews without mutating and reports source_sha256 — pass it "
            "back as expected_sha256 to bind the apply to the reviewed "
            "bytes (PREVIEW_MISMATCH on drift). Applying requires "
            "dry_run=False and force=True; role checks run inside the "
            "handler, not only at dispatch. The pre-restore state is "
            "rotated into the backup chain only after the atomic swap "
            "succeeds — a failed restore is a no-op. Backups are a safety "
            "net for the last write, not history — for history use "
            "PULSE/timelog or arqux backup tarballs. Restoring an identity "
            ".cortex whose SKL:behavior_ guidance changes additionally "
            "requires governor role plus approve_behavior=true, "
            "behavior_reason and authorization_ref; the transition is "
            "audited under .arqux/behavior-audit/."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the .cortex file (or to its .bak/.bak.1 — the suffix then picks the generation).",
                },
                "generation": {
                    "type": "integer",
                    "enum": [0, 1],
                    "description": "0 = .bak (most recent), 1 = .bak.1. Derived from a .bak/.bak.1 path suffix when present; a conflicting explicit value is rejected.",
                },
                "dry_run": {
                    "type": "boolean",
                    "default": True,
                    "description": "Preview without mutating (default true).",
                },
                "force": {
                    "type": "boolean",
                    "default": False,
                    "description": "Required (with dry_run=False) to apply the restore.",
                },
                "expected_sha256": {
                    "type": "string",
                    "description": "Optional sha256 of the backup bytes from a prior preview — apply aborts with PREVIEW_MISMATCH if the backup changed.",
                },
                "approve_behavior": {
                    "type": "boolean",
                    "default": False,
                    "description": "Required (with governor role) when restoring an identity .cortex changes SKL:behavior_ guidance.",
                },
                "behavior_reason": {
                    "type": "string",
                    "description": "Required with approve_behavior: why this guidance state is being restored (one line, max 180).",
                },
                "authorization_ref": {
                    "type": "string",
                    "description": "Required with approve_behavior: reference authorizing the guidance restore (one line, max 120).",
                },
            },
            "required": ["path"],
        },
    },
]
