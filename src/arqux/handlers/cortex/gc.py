"""cortex.gc handler — garbage collection / repair for duplicate entries.

Scans a .cortex file for entries with the same sigil:name in the same
section and either removes the extra occurrences (``mode="dedupe"``,
conserving the first/last ``first_kept`` occurrences) or renames them
to unique sequential names (``mode="rename"``, preserving every
occurrence).

Optional ``section``/``sigil``/``name`` filters restrict which duplicate
groups are affected; unfiltered invocations behave as before.

BLP-002 G-5: Created to address the accumulation of duplicate entries
without any mechanism for automated cleanup.
T-018: scoped repair — filters + keep-last + rename mode (pulse trail
repair: distinct AUD events sharing an E_NNNN id get unique names).
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ...cortex.atomic import atomic_write_json, atomic_write_text
from ...cortex.reader import cortex_to_dict
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...pulse import record_pulse
from ...state import find_project_root

_VALID_KEEP = ("first", "last")
_VALID_MODE = ("dedupe", "rename", "purge_dialect")

# Entry names ending in digits have a "numeric suffix" used by rename
# mode: ``E_0157`` -> prefix ``E_``, suffix ``0157`` (width 4).
_NUM_SUFFIX_RE = re.compile(r"^(?P<prefix>.*?)(?P<digits>\d+)$")

# --- purge_dialect (BUG-1 residual) -------------------------------------------
#
# The strict rc.1 writer used to inject into ``$0`` a ``$0:format{...}``
# version line plus a generated sigil-schema dictionary — entries the
# ArqUX dict model does not represent, so no CRUD selector can reach
# them (``entry.list $0`` -> count=0, ``entry.delete`` rejects the
# section).  This mode removes them at text level.
#
# A generated schema declaration has the shape
# ``SIGIL:name{type:"...", weight:"...", focus:"...", desc:"..."}`` —
# all four declaration keys present.  ArqUX-dialect files declare their
# glossary as ``#`` comment-table rows instead, so a file whose ``$0``
# block contains declaration entries but NO comment-table glossary is
# a genuinely migrated rc.1 document: purging it would strip required
# declarations, so we refuse.

#: ``$0:format{...}`` or ``$0: format{...}`` version line.
_FORMAT_LINE_RE = re.compile(r"^\s*\$0\s*:\s*format\s*\{")

#: Schema declaration: SIGIL:name{...} carrying all four declaration keys.
_DECL_LINE_RE = re.compile(
    r"^\s*[A-Z][A-Z0-9_]*\s*:\s*[\w.\-]+\s*\{[^}]*\}"
)

#: A ``#`` comment row containing ``|`` marks the ArqUX comment-table
#: glossary — the dialect signal that makes declaration lines foreign.
_COMMENT_TABLE_RE = re.compile(r"^\s*#.*\|")

#: Start of a numbered section ($1, $2.1, ...) ends the $0 block.
_SECTION_RE = re.compile(r"^\s*\$(?!0\s*[:{\s])\d")


def _purge_dialect_scan(text: str) -> dict[str, Any]:
    """Locate removable rc.1 artifacts inside the ``$0`` block."""
    lines = text.splitlines(keepends=True)
    # $0 region: from the first ``$0`` header line to the first numbered
    # section header.
    start = next(
        (i for i, ln in enumerate(lines)
         if re.match(r"^\s*\$0\b", ln)),
        None,
    )
    if start is None:
        return {"error": "no $0 section found", "code": "NOT_FOUND"}
    end = next(
        (i for i, ln in enumerate(lines[start + 1:], start + 1)
         if _SECTION_RE.match(ln)),
        len(lines),
    )
    block = lines[start:end]

    has_comment_table = any(_COMMENT_TABLE_RE.match(ln) for ln in block)
    artifacts: list[dict[str, Any]] = []
    for off, ln in enumerate(block[1:], start=1):
        stripped = ln.strip()
        if _FORMAT_LINE_RE.match(ln):
            artifacts.append(
                {"line": start + off + 1, "kind": "format_declaration",
                 "content": stripped}
            )
            continue
        m = _DECL_LINE_RE.match(ln)
        if m:
            body = m.group(0)
            if all(f"{k}:" in body for k in ("type", "weight", "focus", "desc")):
                artifacts.append(
                    {"line": start + off + 1, "kind": "schema_declaration",
                     "content": stripped}
                )
    return {
        "start": start, "end": end, "lines": lines,
        "has_comment_table": has_comment_table, "artifacts": artifacts,
    }


def _purge_dialect(
    path: str,
    *,
    dry_run: bool,
    force: bool,
    ctx: PermissionContext | None,
) -> CortexOUT:
    """Remove rc.1 dialect artifacts injected into ``$0`` (BUG-1 residual).

    Operates at text level because the artifacts are not representable
    in the ArqUX dict model — no CRUD selector reaches them.
    """
    src_path = Path(path)
    if not src_path.exists():
        return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
    scan = _purge_dialect_scan(src_path.read_text(encoding="utf-8"))
    if "error" in scan:
        return CortexOUT.error(scan["error"], code=scan["code"])

    artifacts = scan["artifacts"]
    if not scan["has_comment_table"] and artifacts:
        # No comment-table glossary: the declarations are the file's own
        # dialect, not injected noise — purging would break an
        # intentionally migrated rc.1 document.
        return CortexOUT.error(
            "no comment-table glossary in $0 — this looks like an "
            "intentionally migrated rc.1 file; refusing to strip its "
            "declarations",
            code="INVALID_STATE",
        )
    common = {"path": path, "mode": "purge_dialect"}
    if not artifacts:
        return CortexOUT.work(
            f"cortex.gc purge_dialect ok — 0 artifacts in {path}",
            dry_run=dry_run, force=force, artifacts=[], removed=0,
            **common,
        )
    if dry_run:
        return CortexOUT.work(
            f"cortex.gc purge_dialect dry_run — {len(artifacts)} "
            f"artifact(s) would be removed from $0",
            dry_run=True, force=False, artifacts=artifacts,
            would_remove=len(artifacts), removed=0, **common,
        )
    if not force:
        return CortexOUT.error(
            f"{len(artifacts)} dialect artifact(s) found — "
            "pass force=True to purge",
            code="CONFIRM_REQUIRED",
        )

    drop = {a["line"] - 1 for a in artifacts}
    lines = scan["lines"]
    kept = [ln for i, ln in enumerate(lines) if i not in drop]
    # Tidy: collapse runs of 3+ blank lines left inside the $0 block.
    out: list[str] = []
    blanks = 0
    for i, ln in enumerate(kept):
        if not ln.strip():
            blanks += 1
            if i < scan["end"] and blanks > 1:
                continue
        else:
            blanks = 0
        out.append(ln)
    try:
        result = atomic_write_text("".join(out), str(src_path))
    except Exception as exc:
        return CortexOUT.error(
            f"cortex.gc purge_dialect failed: {exc}", code="GC_ERROR",
        )
    try:
        root = find_project_root(start=path)
        if root is not None:
            agent = (ctx or PermissionContext.from_env()).effective_agent
            record_pulse(
                root, task_id="-", kind="cortex_gc", agent=agent,
                payload=(
                    f"[cortex.gc] mode=purge_dialect "
                    f"removed={len(artifacts)} path={src_path.name}"
                ),
            )
    except Exception:
        pass
    return CortexOUT.work(
        f"cortex.gc purge_dialect ok — {len(artifacts)} artifact(s) "
        f"removed from {path}",
        dry_run=False, force=True, removed=len(artifacts),
        artifacts=artifacts,
        bytes_written=getattr(result, "bytes_written", None),
        backup=getattr(result, "backup", None),
        **common,
    )

# Attr keys that may embed the entry's own identifier.  Pulse AUD entries
# store ``event:"E-0157"`` (hyphen form) while the entry name is
# ``E_0157`` (underscore form); rename mode keeps them consistent.
_ID_ATTR_KEYS = ("event", "id")


def _matches_filters(
    sec_id: str,
    sigil: str,
    name: str,
    f_section: str | None,
    f_sigil: str | None,
    f_name: str | None,
) -> bool:
    """True when the (section, sigil, name) group passes all filters."""
    if f_section is not None and sec_id != f_section:
        return False
    if f_sigil is not None and sigil != f_sigil:
        return False
    return f_name is None or name == f_name


def _namespace_state(
    cache: dict[tuple[int, str], dict[str, Any]],
    sec_i: int,
    sigil: str,
    entries: list[dict],
) -> dict[str, Any]:
    """Lazily compute rename state for a (section, sigil) namespace.

    ``next`` is the global maximum numeric suffix over ALL *same-sigil*
    entry names in the section + 1 — computed once, then incremented per
    rename so renamed extras never collide with existing (or newer) ids.
    ``used`` holds every name currently taken in the namespace (names are
    only unique within a (section, sigil) pair, so other sigils' names
    are ignored).
    """
    key = (sec_i, sigil)
    st = cache.get(key)
    if st is None:
        max_num = 0
        used: set[str] = set()
        for entry in entries:
            if entry.get("sigil") != sigil:
                continue
            n = entry.get("name", "")
            used.add(n)
            m = _NUM_SUFFIX_RE.match(n)
            if m is not None:
                num = int(m.group("digits"))
                if num > max_num:
                    max_num = num
        st = {"next": max_num + 1, "used": used}
        cache[key] = st
    return st


def _next_unique_name(ns: dict[str, Any], old_name: str) -> str:
    """Return the next free rename for *old_name* in namespace *ns*.

    Names with a trailing numeric suffix keep their prefix and draw the
    number from the shared namespace counter (global max + 1, incrementing
    per rename, zero-padded to the original suffix width).  Names with no
    numeric suffix get ``_001``, ``_002``, ... appended (documented
    behavior).  Candidates already in ``ns['used']`` are skipped.
    """
    m = _NUM_SUFFIX_RE.match(old_name)
    if m is not None:
        prefix, digits = m.group("prefix"), m.group("digits")
        width = len(digits)
        while True:
            cand = f"{prefix}{ns['next']:0{width}d}"
            ns["next"] += 1
            if cand not in ns["used"]:
                break
    else:
        n = 1
        while True:
            cand = f"{old_name}_{n:03d}"
            n += 1
            if cand not in ns["used"]:
                break
    ns["used"].add(cand)
    return cand


def _id_attr_updates(entry: dict, old_name: str, new_name: str) -> dict[str, str]:
    """Compute attr updates so embedded ids stay consistent after rename.

    Handles both storage forms: an attr equal to the old entry name
    verbatim is set to the new name verbatim; an attr equal to the old
    name's hyphen form (``E-0157`` for ``E_0157``) is set to the new
    name's hyphen form.  Non-matching values are left untouched.
    """
    updates: dict[str, str] = {}
    attrs = entry.get("attrs")
    if not isinstance(attrs, dict):
        return updates
    old_hyphen = old_name.replace("_", "-")
    for key in _ID_ATTR_KEYS:
        value = attrs.get(key)
        if not isinstance(value, str):
            continue
        if value == old_name:
            updates[key] = new_name
        elif value == old_hyphen:
            updates[key] = new_name.replace("_", "-")
    return updates


@dataclass
class _GcPlan:
    """Mutation plan computed by the duplicate scan, applied after the gate."""

    duplicates: list[dict] = field(default_factory=list)
    matched_groups: int = 0
    skipped_groups: int = 0
    drop_by_section: dict[int, set[int]] = field(default_factory=dict)
    rename_by_section: dict[int, dict[int, tuple[str, dict[str, str]]]] = field(
        default_factory=dict
    )


def _validate_gc_args(
    first_kept: Any, keep: str, mode: str
) -> tuple[int, CortexOUT | None]:
    """Validate ``first_kept``/``keep``/``mode``; return the coerced value.

    The second element is the error OUT when validation fails (and the
    caller must return it as-is).
    """
    try:
        first_kept = max(1, int(first_kept))
    except (TypeError, ValueError):
        return 0, CortexOUT.error(
            f"invalid first_kept={first_kept!r} (must be an integer >= 1)",
            code="INVALID_ARGS",
        )

    if keep not in _VALID_KEEP:
        return first_kept, CortexOUT.error(
            f"invalid keep={keep!r} (must be 'first' or 'last')",
            code="INVALID_ARGS",
        )
    if mode not in _VALID_MODE:
        return first_kept, CortexOUT.error(
            f"invalid mode={mode!r} (must be 'dedupe' or 'rename')",
            code="INVALID_ARGS",
        )
    return first_kept, None


def _normalise_filters(
    section: str | None, sigil: str | None, name: str | None
) -> tuple[str | None, dict[str, str]]:
    """Normalise the section filter (accept both ``"$6"`` and ``"6"``)."""
    f_section: str | None = None
    if section is not None:
        f_section = section if section.startswith("$") else f"${section}"

    filters: dict[str, str] = {}
    if f_section is not None:
        filters["section"] = f_section
    if sigil is not None:
        filters["sigil"] = sigil
    if name is not None:
        filters["name"] = name
    return f_section, filters


def _resolve_gc_candidates(
    doc: dict,
    *,
    first_kept: int,
    keep: str,
    mode: str,
    f_section: str | None,
    sigil: str | None,
    name: str | None,
) -> _GcPlan:
    """Scan *doc* for duplicate groups and build the mutation plan."""
    plan = _GcPlan()
    ns_cache: dict[tuple[int, str], dict[str, Any]] = {}

    for sec_i, sec in enumerate(doc.get("sections", [])):
        sec_id = sec.get("id", "")
        entries = sec.get("entries", [])
        groups: dict[tuple[str, str], list[int]] = defaultdict(list)
        for idx, entry in enumerate(entries):
            e_sigil = entry.get("sigil", "")
            e_name = entry.get("name", "")
            if not e_sigil or not e_name:
                continue
            groups[(e_sigil, e_name)].append(idx)

        for (g_sigil, g_name), idxs in groups.items():
            if len(idxs) <= first_kept:
                continue
            if not _matches_filters(
                sec_id, g_sigil, g_name, f_section, sigil, name
            ):
                plan.skipped_groups += 1
                continue
            plan.matched_groups += 1
            if keep == "first":
                kept_idxs = idxs[:first_kept]
                extra_idxs = idxs[first_kept:]
            else:
                kept_idxs = idxs[len(idxs) - first_kept:]
                extra_idxs = idxs[: len(idxs) - first_kept]
            kept_names = [entries[i].get("name", g_name) for i in kept_idxs]
            # Renames are assigned in file order (chronological
            # preservation) regardless of which occurrences are kept.
            for idx in extra_idxs:
                item: dict[str, Any] = {
                    "section": sec_id,
                    "sigil": g_sigil,
                    "name": g_name,
                    "count": len(idxs),
                    "first_kept": first_kept,
                    "keep": keep,
                    "kept_names": kept_names,
                    "index": idx,
                }
                if mode == "dedupe":
                    plan.drop_by_section.setdefault(sec_i, set()).add(idx)
                    item["action"] = "removed"
                else:
                    ns = _namespace_state(ns_cache, sec_i, g_sigil, entries)
                    new_name = _next_unique_name(ns, g_name)
                    attr_updates = _id_attr_updates(
                        entries[idx], g_name, new_name
                    )
                    plan.rename_by_section.setdefault(sec_i, {})[idx] = (
                        new_name,
                        attr_updates,
                    )
                    item["action"] = "renamed"
                    item["new_name"] = new_name
                    if attr_updates:
                        item["event_updated"] = True
                plan.duplicates.append(item)
    return plan


def _apply_gc_plan(doc: dict, plan: _GcPlan) -> None:
    """Mutate *doc* in place according to *plan* (drops, then renames)."""
    for sec_i, idxs in plan.drop_by_section.items():
        sec = doc["sections"][sec_i]
        entries = sec["entries"]
        sec["entries"] = [
            e for i, e in enumerate(entries) if i not in idxs
        ]
    for sec_i, renames in plan.rename_by_section.items():
        entries = doc["sections"][sec_i]["entries"]
        for idx, (new_name, attr_updates) in renames.items():
            entries[idx]["name"] = new_name
            attrs = entries[idx].get("attrs")
            if attr_updates and isinstance(attrs, dict):
                attrs.update(attr_updates)


def _gc_common(
    path: str,
    mode: str,
    keep: str,
    plan: _GcPlan,
    filters: dict[str, str],
) -> dict[str, Any]:
    """Build the OUT payload fields shared by every gc_handler response."""
    common: dict[str, Any] = {
        "path": path,
        "mode": mode,
        "keep": keep,
        "matched_groups": plan.matched_groups,
        "skipped_groups": plan.skipped_groups,
    }
    if filters:
        common["filters"] = filters
    return common


def _gc_empty_result(
    dry_run: bool, force: bool, plan: _GcPlan, common: dict[str, Any]
) -> CortexOUT:
    """OUT-WORK for a run that matched no duplicate group."""
    skipped = (
        f" — {plan.skipped_groups} duplicate group(s) skipped by filters"
        if plan.skipped_groups
        else ""
    )
    return CortexOUT.work(
        f"cortex.gc ok — 0 duplicates matched in {common['path']}{skipped}",
        dry_run=dry_run, force=force,
        duplicates=[], removed=0, renamed=0,
        **common,
    )


def _gc_dry_run_result(plan: _GcPlan, common: dict[str, Any]) -> CortexOUT:
    """OUT-WORK preview listing every affected occurrence."""
    mode = common["mode"]
    if mode == "rename":
        msg = (
            f"cortex.gc dry_run — {len(plan.duplicates)} occurrence(s) "
            f"would be renamed"
        )
    else:
        msg = (
            f"cortex.gc dry_run — {len(plan.duplicates)} duplicate(s) "
            f"detected"
        )
    return CortexOUT.work(
        msg,
        dry_run=True, force=False,
        duplicates=plan.duplicates, removed=0, renamed=0,
        would_remove=len(plan.duplicates) if mode == "dedupe" else 0,
        would_rename=len(plan.duplicates) if mode == "rename" else 0,
        **common,
    )


def _record_gc_pulse(
    path: str,
    mode: str,
    removed: int,
    renamed: int,
    failed: int,
    ctx: PermissionContext | None,
) -> None:
    """Emit the ``cortex_gc`` PULSE event (best effort, never raises)."""
    try:
        root = find_project_root(start=path)
        if root is not None:
            agent = (ctx or PermissionContext.from_env()).effective_agent
            record_pulse(
                root,
                task_id="-",
                kind="cortex_gc",
                agent=agent,
                payload=(
                    f"[cortex.gc] mode={mode} removed={removed} "
                    f"renamed={renamed} failed={failed}"
                ),
            )
    except Exception:
        pass


def _gc_success_message(mode: str, removed: int, renamed: int, failed: int) -> str:
    """Success message for a completed (non-preview) gc run."""
    if mode == "rename":
        return (
            f"cortex.gc ok — {renamed} occurrence(s) renamed "
            f"(failed={failed})"
        )
    return (
        f"cortex.gc ok — {removed} duplicate(s) removed "
        f"(failed={failed})"
    )


def gc_handler(
    path: str,
    *,
    dry_run: bool = True,
    force: bool = False,
    first_kept: int = 1,
    section: str | None = None,
    sigil: str | None = None,
    name: str | None = None,
    keep: str = "first",
    mode: str = "dedupe",
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Garbage-collect or repair duplicate entries in a .cortex file.

    Duplicates are entries that share the same (section, sigil, name).
    With ``dry_run=True`` (default), returns the list of affected
    occurrences without modifying the file.  With ``dry_run=False`` and
    ``force=True``, applies the mutation in a single atomic rewrite.

    Args:
        path: Path to the .cortex file (e.g., ``brain.cortex``).
        dry_run: If True (default), preview without mutating.
        force: Required to perform the actual mutation.
        first_kept: Number of occurrences to keep per duplicate group.
        section: Optional filter — only affect groups in this section
            (``"$6"``; the ``$`` prefix may be omitted).
        sigil: Optional filter — only affect groups with this sigil.
        name: Optional filter — only affect groups with this entry name.
        keep: ``"first"`` (default) conserves the first ``first_kept``
            occurrences in file order; ``"last"`` conserves the last
            ones (metrics: keeps the most recent values).
        mode: ``"dedupe"`` (default) removes extra occurrences;
            ``"rename"`` preserves every occurrence and assigns extras a
            new unique name — next sequential numeric id in the
            (section, sigil) namespace for numeric-suffixed names
            (``E_0157`` -> ``E_0343``...), or ``_001``, ``_002``, ...
            appended for names without a numeric suffix.  Embedded
            ``event``/``id`` attrs are updated consistently.
        ctx: Permission context.

    Returns:
        ``OUT-WORK`` with ``duplicates`` list (one item per affected
        occurrence, carrying ``action`` and — in rename mode —
        ``new_name``), ``matched_groups``/``skipped_groups`` counts,
        ``removed``/``renamed`` counts.  ``bytes_written``/``file_bytes``
        report the whole file size after the rewrite (unlike
        ``entry.add``, where ``bytes_written`` is the serialized entry
        size).
    """
    src_path = Path(path)
    if not src_path.exists():
        return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")

    # BUG-1 residual: text-level purge of rc.1 artifacts injected into $0.
    # Runs before the dict-model scan because those artifacts are not
    # representable in the model — no selector can reach them.
    if mode == "purge_dialect":
        return _purge_dialect(path, dry_run=dry_run, force=force, ctx=ctx)

    try:
        doc = cortex_to_dict(src_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return CortexOUT.error(str(exc), code="PARSE_ERROR")

    first_kept, arg_error = _validate_gc_args(first_kept, keep, mode)
    if arg_error is not None:
        return arg_error

    f_section, filters = _normalise_filters(section, sigil, name)
    plan = _resolve_gc_candidates(
        doc,
        first_kept=first_kept,
        keep=keep,
        mode=mode,
        f_section=f_section,
        sigil=sigil,
        name=name,
    )
    common = _gc_common(path, mode, keep, plan, filters)

    if not plan.duplicates:
        return _gc_empty_result(dry_run, force, plan, common)

    if dry_run:
        return _gc_dry_run_result(plan, common)

    if not force:
        verb = "rename" if mode == "rename" else "remove"
        return CortexOUT.error(
            f"{len(plan.duplicates)} duplicates found — pass force=True to {verb}",
            code="CONFIRM_REQUIRED",
        )

    try:
        _apply_gc_plan(doc, plan)
        result = atomic_write_json(doc, str(src_path))
    except Exception:
        return CortexOUT.error(
            f"cortex.gc failed — 0 of {len(plan.duplicates)} duplicate(s) repaired",
            code="GC_ERROR",
        )

    removed = len(plan.duplicates) if mode == "dedupe" else 0
    renamed = len(plan.duplicates) if mode == "rename" else 0
    failed = 0
    _record_gc_pulse(path, mode, removed, renamed, failed, ctx)
    return CortexOUT.work(
        _gc_success_message(mode, removed, renamed, failed),
        dry_run=False, force=True,
        duplicates=plan.duplicates, removed=removed, renamed=renamed,
        failed=failed,
        bytes_written=result.bytes_written,
        file_bytes=result.bytes_written,
        backup=result.backup,
        **common,
    )
