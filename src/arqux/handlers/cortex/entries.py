"""Cortex entry CRUD and file validation handlers."""

from __future__ import annotations

import json as _json
import re as _re
from collections import defaultdict
from pathlib import Path
from typing import Any

from ... import config as runtime_config
from ...concurrency import reentrant_file_lock as _reentrant_file_lock
from ...core.primitives import split_top_level as _split_top_level

# BLP-005: Use ArqUX's own atomic writer instead of CODEC-CORTEX transactions.
from ...cortex.atomic import atomic_write_json
from ...cortex.crud import _entry_matches
from ...cortex.parse_content import parse_content_entry
from ...cortex.reader import cortex_to_dict
from ...cortex.selectors import parse_selector as _parse_selector
from ...cortex.transaction import guard_write
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...state import (
    crud_add,
    crud_delete,
    crud_list,
    crud_move,
    crud_read,
    crud_update,
)
from .read_write import _next_number


def _file_lock(path: str):
    """Sidecar lock for the WHOLE read→mutate→guard sequence of a handler.

    ``crud_*`` already serialises its internal read+write under this lock
    (CYCLE-14/BLP-001), but every handler also performs reads OUTSIDE that
    window — pre-write snapshots (``_snapshot``), uniqueness resolution
    (``_entry_exists``/``_next_number``), rollback-byte capture, the
    post-write guard and any rollback. Without exclusion between them, a
    concurrent writer commits in the middle: two same-named adds resolve to
    the same ``_XXXX`` suffix, or a rollback restores a stale snapshot and
    silently discards a committed concurrent write (issue
    2026-11-17-file-bytes-no-monotono-en-cortex-entry-add-paral).
    The lock is reentrant, so the nested ``crud_*`` acquisition does not
    deadlock.
    """
    p = Path(path)
    return _reentrant_file_lock(p.with_name(p.name + ".lock"))


def entry_get_handler(
    path: str,
    selector: str,
    *,
    format: str = "hcortex",
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read entries matching a CORTEX selector from a .cortex file.

    Two output formats (BLP-005):

    - ``format="hcortex"`` (default, canal E): renders entries as
      human-readable markdown dicts. This is the legacy behaviour.
    - ``format="cortex"`` (canal I): returns entries as raw CORTEX
      entry strings (``SIGIL:name{...}``). Used for handler-to-handler
      communication.
    """
    if format not in ("hcortex", "cortex"):
        return CortexOUT.error(
            f"invalid format={format!r} (must be 'hcortex' or 'cortex')",
            code="INVALID_ARGS",
        )

    try:
        result = crud_read(path, selector)
    except FileNotFoundError:
        return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
    except Exception as exc:
        return CortexOUT.error(str(exc), code="READ_ERROR")

    entries = result.get("entries", [])
    if not entries:
        # An archived entry must not disappear silently: return NOT_FOUND with
        # a pointer to the historical file that holds it.
        try:
            from ...constants import ARQUX_DIR
            from .maintenance import find_archived_pointer

            target = Path(path).resolve()
            project_root = (
                target.parent.parent
                if target.parent.name == ARQUX_DIR
                else target.parent
            )
            pointer = find_archived_pointer(project_root, selector)
        except Exception:  # noqa: BLE001 — pointer lookup is best-effort
            pointer = None
        if pointer:
            return CortexOUT.error(
                f"entry not found in {path}: archived at {pointer['path']} "
                f"({pointer['sigil']}:{pointer['name']})",
                code="NOT_FOUND",
                archived=pointer,
            )

    if format == "cortex":
        # Render each entry as a raw CORTEX entry string.
        entries_out = [_entry_to_cortex(e) for e in entries]
        return CortexOUT.work(
            f"entry.get ok path={path} selector={selector} count={len(entries_out)} format=cortex",
            path=path,
            selector=selector,
            format="cortex",
            count=len(entries_out),
            entries=entries_out,
        )

    # Default HCORTEX format (legacy).
    return CortexOUT.work(
        f"entry.get ok path={path} selector={selector} count={len(entries)}",
        path=path,
        selector=selector,
        format="hcortex",
        count=len(entries),
        entries=entries,
    )


def _entry_to_cortex(entry: dict[str, Any]) -> str:
    """Render a parsed entry dict back as a CORTEX entry string."""
    if not isinstance(entry, dict):
        return ""
    sigil = entry.get("sigil", "")
    name = entry.get("name", "")
    value = entry.get("value")
    if isinstance(value, dict):
        attrs = ", ".join(
            f'{k}:{_quote_attr(v)}' for k, v in value.items()
        )
        return f"{sigil}:{name}{{{attrs}}}"
    if isinstance(value, str) and value:
        # cuerpo / bloque entry — collapse newlines so the rendering
        # stays one line (compact format contract).
        body = " ".join(value.split("\n"))
        return f"{sigil}:{name}{{{body}}}"
    return f"{sigil}:{name}"


def _quote_attr(val: Any) -> str:
    """Quote a value for CORTEX attrs output."""
    s = str(val)
    if s == "":
        return '""'
    if any(c in s for c in (" ", ",", '"', "'", "{", "}")):
        escaped = s.replace('"', '\\"')
        return f'"{escaped}"'
    return s


def _quotes_balanced(s: str) -> bool:
    """True when quotes in *s* are balanced (ignoring escaped quotes) — BLP-014."""
    quote: str | None = None
    i = 0
    while i < len(s):
        c = s[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "\"'":
            quote = c
        i += 1
    return quote is None


def _parse_set(set_: str) -> dict[str, str]:
    """Parse ``key:value,key2:value2`` respecting quotes and bracket nesting.

    Unlike a naive ``str.split(',')``, a comma inside a quoted string or a
    bracketed list does not split the pair (fixes phantom attrs — BLP-014).
    """
    if not _quotes_balanced(set_):
        raise ValueError("unbalanced quotes in set_")
    out: dict[str, str] = {}
    for pair in _split_top_level(set_, ","):
        if not pair.strip():
            continue
        kv = _split_top_level(pair, ":", maxsplit=1)
        if len(kv) != 2:
            raise ValueError(f"invalid pair (expected key:value): {pair.strip()!r}")
        key = kv[0].strip().strip('"').strip("'")
        val = kv[1].strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        if not key:
            raise ValueError(f"empty key in pair: {pair.strip()!r}")
        out[key] = val
    return out


def _read_attr_keys(path: str, selector: str) -> set[str]:
    """Attr keys of the entries matching *selector* (best-effort)."""
    keys: set[str] = set()
    try:
        res = crud_read(path, selector)
    except Exception:
        return keys
    for e in res.get("entries", []):
        v = e.get("value")
        if isinstance(v, dict):
            keys |= set(v.keys())
    return keys


def _crud_error(result: dict[str, Any], code: str) -> CortexOUT:
    """Enumerate crud diagnostics (index + message) and surface non_bypassable."""
    diagnostics = result.get("diagnostics") or []
    message = result["error"]
    if diagnostics:
        message += " " + " ".join(
            f"[{i}] {d}" for i, d in enumerate(diagnostics, 1)
        )
    return CortexOUT.error(
        message,
        code=code,
        error_count=len(diagnostics),
        diagnostics=diagnostics,
        non_bypassable=bool(result.get("non_bypassable")),
    )


def _snapshot(path: str) -> str | None:
    """Pre-write text of *path* (best effort; None when unreadable)."""
    try:
        target = Path(path)
        return target.read_text(encoding="utf-8") if target.exists() else None
    except OSError:
        return None


def _guard_after_write(
    path: str,
    before_text: str | None,
    *,
    allowed_sections: set[str],
) -> CortexOUT | None:
    """Post-write transaction guard (A-01). None when the write is clean.

    *allowed_sections* is resolved by the caller BEFORE the mutation from the
    selector semantics (HD-01: never widen it by entry name — a same-named
    entry in another section must not authorise writing there).

    Metadata slots are normalization targets, not mutation targets: the
    writer always coalesces ``$0.1`` into canonical ``$19`` on any write.
    Allowing them here prevents the sanctioned normalization from being
    misread as collateral corruption on legacy files (Jarvis finding —
    the ``$0.1`` write trap).
    """
    if before_text is None:
        return None
    violation = guard_write(
        path, before_text,
        allowed_sections=allowed_sections | {"$0.1", "$19"},
    )
    if violation is None:
        return None
    return CortexOUT.error(
        violation["error"],
        code="VALIDATION",
        sections=violation.get("sections"),
        rolled_back=violation.get("rolled_back"),
    )


def _target_sections(path: str, selector: str) -> set[str]:
    """Sections the selector resolves to RIGHT NOW (before the mutation).

    Uses the same read path the mutator resolves selectors with; a failed or
    empty read yields an empty set, which makes the guard strict (any change
    is collateral). An explicit ``$N/`` section prefix is itself a resolution
    to that section — entries unreachable by name (deprecated ``_``/``*``
    names, T-022) must not leave the guard unable to scope a legitimate
    ``$N``-scoped repair (E-2540).
    """
    sections: set[str] = set()
    m = _re.match(r"\s*(\$\d+(?:\.\d+)?)\s*/", selector or "")
    if m:
        sections.add(m.group(1))
    try:
        found = crud_read(path, selector)
    except Exception:
        return sections
    sections.update(
        str(entry.get("section"))
        for entry in found.get("entries", [])
        if entry.get("section")
    )
    return sections


def _session_warnings(path: str, ctx: PermissionContext | None, action: str) -> list[str]:
    """TIMELOG_UNBOUND warning when the write's project has no bound session.

    BLP-007 BUG-4: governance writes must not proceed silently unregistered.
    ``event="boundary"`` refreshes session evidence without opening a block —
    entry writes are micro-operations, not work intervals (same rationale as
    ``identity.switch``). Files outside any project resolve no root and skip.
    """
    from ...state import find_write_project_root
    from ...timelog_capture import observe, unbound_warning

    root = find_write_project_root(start=path)
    if root is None:
        return []
    lifecycle = observe(
        root, ctx, event="boundary",
        operation_ref=f"cortex:{action}", activity=action,
    )
    return [w for w in (unbound_warning(lifecycle, action=action),) if w]


def entry_add_handler(
    path: str,
    section: str = "",
    sigil: str = "",
    name: str = "",
    value: str | None = None,
    *,
    content: str | None = None,
    create_section: bool = False,
    force: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Add a new entry to a .cortex file.

    Stores the entry under the requested name. When ``sigil:name``
    already exists in the section, appends a sequential ``_XXXX``
    suffix and reports the rename explicitly via the ``requested``
    and ``renamed`` fields (BLP-007: no silent renames).

    BLP-005: ``content`` accepts a CORTEX entry string of the form
    ``$N:{sigil:name{key:val,...}}`` or ``sigil:name{key:val,...}``.
    When provided, fields extracted from ``content`` override the
    individual ``section``, ``sigil``, ``name`` and ``value`` params
    (merge rule: content wins). ``value`` is optional when ``content``
    parses as CORTEX.

    Output metrics: ``bytes_written``/``entry_bytes`` report the size of
    the serialized entry as written on disk (writer's form, quoting
    included); ``file_bytes`` reports the whole file size.
    """
    # Normalise section so empty/None is treated as absent (BLP-017).
    if section is None:
        section = ""
    # Merge content CORTEX (canal I) over individual params.
    content_ignored: list[str] = []
    if content:
        parsed = parse_content_entry(content)
        if parsed:
            sigil = parsed.get("__sigil__", sigil)
            name = parsed.get("__name__", name)
            # BLP-017: derive section from content's $N: prefix when the
            # positional section is absent. Explicit section always wins.
            if not section and parsed.get("__section__"):
                section = parsed["__section__"]
            # Strip the meta keys before serialising the value body.
            body_keys = {k: v for k, v in parsed.items()
                         if k not in ("__sigil__", "__name__", "__section__")}
            if body_keys:
                # crud_add expects the attrs body WITHOUT outer braces
                # (e.g. 'key:val, key2:val2'). The braces are added by
                # the writer.
                value = ", ".join(
                    f'{k}:{_quote_attr(v)}' for k, v in body_keys.items()
                )
        else:
            content_ignored = ["<content did not parse>"]
    # BLP-014: align schema with behaviour — sigil/name may come from content.
    if not sigil or not name:
        return CortexOUT.error(
            "sigil and name are required (pass explicitly or via 'content')",
            code="INVALID_ARGS",
        )
    if value is None:
        return CortexOUT.error(
            "value is required when content is absent or does not parse as CORTEX",
            code="INVALID_ARGS",
        )

    # Infer section when omitted: prefer existing section(s) for same sigil.
    if not section:
        try:
            doc = cortex_to_dict(path)
        except FileNotFoundError:
            return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
        except Exception as exc:
            return CortexOUT.error(str(exc), code="ADD_ERROR")
        sigil_sections: list[str] = []
        for sec in doc.get("sections", []):
            sid = sec.get("id") or sec.get("section")
            if not sid:
                continue
            has_sigil = any(e.get("sigil") == sigil for e in sec.get("entries", []))
            if has_sigil and sid not in sigil_sections:
                sigil_sections.append(str(sid))
        if len(sigil_sections) == 1:
            section = sigil_sections[0]
        elif len(sigil_sections) > 1:
            return CortexOUT.error(
                f"section is required; sigil {sigil} exists in sections {', '.join(sigil_sections)}",
                code="INVALID_ARGS",
                sections=sigil_sections,
            )
        else:
            return CortexOUT.error(
                f"section is required; no existing entries for sigil {sigil} found to infer section",
                code="INVALID_ARGS",
            )

    # The uniqueness resolution + pre-write snapshot + mutation + guard are
    # one critical section: outside the lock a concurrent add of the same
    # sigil:name resolves the same free suffix and the second write silently
    # replaces the first (issue 2026-11-17).
    with _file_lock(path):
        requested_name = name
        numbered_name = name
        while _entry_exists(path, section, sigil, numbered_name):
            numbered_name = f"{requested_name}{_next_number(path, section, sigil, requested_name)}"

        before_text = _snapshot(path)
        try:
            result = crud_add(path, section, sigil, numbered_name, value, create_section=create_section, force=force)
        except FileNotFoundError:
            return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
        except Exception as exc:
            return CortexOUT.error(str(exc), code="ADD_ERROR")

        if "error" in result:
            return _crud_error(result, "CRUD_ERROR")

        guard_error = _guard_after_write(
            path, before_text,
            allowed_sections={section} if section else set(),
        )
        if guard_error is not None:
            return guard_error

    renamed = numbered_name != requested_name
    message = f"entry.add ok path={path} {sigil}:{numbered_name} in {section}"
    if renamed:
        message += f" renamed:{requested_name}->{numbered_name}"
    # entry_text is the writer-serialized entry (crud_add renders it via
    # the same _format_entry the writer uses), so entry_bytes matches the
    # bytes actually on disk even when quoting normalization kicks in.
    entry_text = result.get("entry_text", f"{sigil}:{numbered_name}{{{value}}}")
    file_bytes = result.get("file_bytes", result.get("bytes_written"))
    fields: dict[str, Any] = {
        "path": path, "section": section, "sigil": sigil, "name": numbered_name,
        "bytes_written": len(entry_text.encode("utf-8")),
        "entry_bytes": len(entry_text.encode("utf-8")),
        "file_bytes": file_bytes,
        "backup": result.get("backup"),
    }
    if content_ignored:
        fields["content_ignored"] = content_ignored
    if force:
        fields["applied"] = entry_text
    if renamed:
        fields["requested"] = requested_name
        fields["renamed"] = numbered_name
    session_warnings = _session_warnings(path, ctx, "cortex.entry.add")
    if session_warnings:
        fields["warnings"] = session_warnings
    return CortexOUT.work(message, **fields)


def _entry_exists(path: str, section: str, sigil: str, name: str) -> bool:
    """True if ``sigil:name`` is already present in *section* of *path*.

    Read failures are treated as "no collision" — ``crud_add`` surfaces the
    real error (e.g. NOT_FOUND) afterwards.
    """
    try:
        selector = f"{section}/{sigil}:{name}" if section else f"{sigil}:{name}"
        found = crud_read(path, selector)
    except Exception:
        return False
    return any(e.get("name") == name for e in found.get("entries", []))


def entry_update_handler(
    path: str,
    selector: str,
    *,
    set_: str | None = None,
    replace_body: str | None = None,
    append: bool = False,
    force: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Update an entry selected by a CORTEX selector.

    For attrs entries: pass ``set_`` as JSON key:value pairs (e.g. ``status:done,priority:high``).
    For cuerpo entries: pass ``replace_body`` with the new body text.

    Output metrics: ``bytes_written``/``file_bytes`` report the whole file
    size after the rewrite (unlike ``entry.add``, where ``bytes_written``
    is the serialized entry size).
    """
    set_dict = None
    if set_:
        try:
            set_dict = _json.loads(f"{{{set_}}}")
        except _json.JSONDecodeError:
            try:
                set_dict = _parse_set(set_)
            except ValueError as exc:
                return CortexOUT.error(f"invalid set_ format: {exc}", code="INVALID_ARGS")
        if not set_dict:
            return CortexOUT.error(
                f"invalid set_ format (no key:value pairs): {set_}", code="INVALID_ARGS"
            )

    # BLP-014: capture the pre-write state for the post-write check/rollback.
    # The whole read→mutate→check→rollback→guard chain is one critical
    # section; outside the lock a concurrent write between _snapshot and the
    # rollback would be discarded by restoring stale bytes (issue
    # 2026-11-17).
    with _file_lock(path):
        before_keys: set[str] = set()
        prev_bytes: bytes | None = None
        if set_dict is not None:
            before_keys = _read_attr_keys(path, selector)
            try:
                p = Path(path)
                if p.exists():
                    prev_bytes = p.read_bytes()
            except Exception:
                prev_bytes = None
        before_text = _snapshot(path)
        allowed_sections = _target_sections(path, selector)

        try:
            result = crud_update(path, selector, set_=set_dict, replace_body=replace_body, append=append, force=force)
        except FileNotFoundError:
            return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
        except Exception as exc:
            return CortexOUT.error(str(exc), code="UPDATE_ERROR")

        if "error" in result:
            return _crud_error(result, "CRUD_ERROR")

        # BLP-014: a valid set_ must not produce attrs beyond the declared keys
        # (or pre-existing attrs). Roll back atomically if it did — never leave a
        # silently corrupted governance file.
        if set_dict is not None:
            unexpected = sorted(
                _read_attr_keys(path, selector) - before_keys - set(set_dict.keys())
            )
            if unexpected:
                rolled_back = False
                if prev_bytes is not None:
                    try:
                        Path(path).write_bytes(prev_bytes)  # byte-faithful (CRLF-safe)
                        rolled_back = True
                    except Exception:
                        rolled_back = False
                status = (
                    "rolled back"
                    if rolled_back
                    else "ROLLBACK FAILED — file may be inconsistent"
                )
                return CortexOUT.error(
                    f"set_ produced unexpected attrs {unexpected} — {status}",
                    code="VALIDATION",
                    unexpected=unexpected,
                    rolled_back=rolled_back,
                )

        guard_error = _guard_after_write(
            path, before_text, allowed_sections=allowed_sections,
        )
        if guard_error is not None:
            return guard_error

    fields: dict[str, Any] = {
        "path": path, "selector": selector,
        "bytes_written": result.get("bytes_written"),
        "file_bytes": result.get("file_bytes", result.get("bytes_written")),
        "backup": result.get("backup"),
    }
    session_warnings = _session_warnings(path, ctx, "cortex.entry.update")
    if session_warnings:
        fields["warnings"] = session_warnings
    return CortexOUT.work(
        f"entry.update ok path={path} selector={selector}",
        **fields,
    )


def entry_delete_handler(
    path: str,
    selector: str,
    *,
    force: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Delete an entry matching a CORTEX selector from a .cortex file.

    Output metrics: ``bytes_written``/``file_bytes`` report the whole file
    size after the rewrite (unlike ``entry.add``, where ``bytes_written``
    is the serialized entry size).
    """
    with _file_lock(path):
        before_text = _snapshot(path)
        allowed_sections = _target_sections(path, selector)
        try:
            result = crud_delete(path, selector, force=force)
        except FileNotFoundError:
            return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
        except Exception as exc:
            return CortexOUT.error(str(exc), code="DELETE_ERROR")

        if "error" in result:
            return _crud_error(result, "CRUD_ERROR")

        guard_error = _guard_after_write(
            path, before_text, allowed_sections=allowed_sections,
        )
        if guard_error is not None:
            return guard_error

    return CortexOUT.work(
        f"entry.delete ok path={path} selector={selector}",
        path=path, selector=selector,
        bytes_written=result.get("bytes_written"),
        file_bytes=result.get("file_bytes", result.get("bytes_written")),
        backup=result.get("backup"),
    )


def entry_move_handler(
    path: str,
    selector: str,
    to_section: str,
    *,
    force: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Move an entry between sections in a .cortex file.

    Output metrics: ``bytes_written``/``file_bytes`` report the whole file
    size after the rewrite (unlike ``entry.add``, where ``bytes_written``
    is the serialized entry size).
    """
    with _file_lock(path):
        before_text = _snapshot(path)
        allowed_sections = _target_sections(path, selector) | {to_section}
        try:
            result = crud_move(path, selector, to_section, force=force)
        except FileNotFoundError:
            return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
        except Exception as exc:
            return CortexOUT.error(str(exc), code="MOVE_ERROR")

        if "error" in result:
            return _crud_error(result, "CRUD_ERROR")

        guard_error = _guard_after_write(
            path, before_text, allowed_sections=allowed_sections,
        )
        if guard_error is not None:
            return guard_error

    return CortexOUT.work(
        f"entry.move ok path={path} selector={selector} to={to_section}",
        path=path, selector=selector, to_section=to_section,
        bytes_written=result.get("bytes_written"),
        file_bytes=result.get("file_bytes", result.get("bytes_written")),
        backup=result.get("backup"),
    )


def _parse_list_selector(selector: str) -> tuple[str | None, str | None, str | None]:
    """Parse an ``entry.list`` selector into (section, sigil, name) filters.

    Selector-vocab parity with ``cortex.entry.get`` (ergonomics issue):
    accepts ``$N`` (whole section), ``$N/SIGIL:name`` and the section-less
    ``SIGIL[:name]`` forms — plus the ergonomic middle form ``$N/SIGIL``
    (sigil filter across all names, which ``entry.get``'s grammar does not
    cover). ``*`` wildcards any component. The deprecated name ``_`` is
    rejected (T-022), matching the rest of the ``entry.*`` family.
    """
    s = selector.strip()
    if not s:
        raise ValueError("empty selector")
    if s == "*":
        return None, None, None
    # Bare "$N" — a whole-section selector. Deferred to the explicit check:
    # the codec selector grammar (selectors.py) reads "$8" as a *sigil*,
    # while entry.get treats it as "all entries in $8".
    if _re.fullmatch(r"\$\d+(?:\.\d+)*", s):
        return s, None, None
    sel = _parse_selector(s)
    name = None if sel.name == "*" else sel.name
    if name == "_":
        raise ValueError(
            f"Selector name '_' is deprecated and rejected (T-022): {selector!r}. "
            f"Use the exact entry name or '*'."
        )
    return (
        None if sel.section in (None, "*") else sel.section,
        None if sel.sigil == "*" else sel.sigil,
        name,
    )


def _entry_day(entry: dict[str, Any]) -> str:
    """Best-effort YYYY-MM-DD for date filtering (date/updated/closed/created)."""
    value = entry.get("value")
    if not isinstance(value, dict):
        return ""
    for key in ("date", "updated", "closed", "created", "last_turn"):
        raw = str(value.get(key) or "").strip()
        if raw:
            return raw[:10]
    return ""


def entry_list_handler(
    path: str,
    *,
    section: str | None = None,
    sigil: str | None = None,
    selector: str | None = None,
    query: str | None = None,
    format: str = "hcortex",
    limit: int | None = None,
    offset: int = 0,
    date_from: str | None = None,
    date_to: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """List entries in a .cortex file, optionally filtered by section or sigil.

    ``selector`` is an alternative way to express the same filters, in the
    ``cortex.entry.get`` vocabulary: ``$N``, ``$N/SIGIL``, ``$N/SIGIL:name``
    or ``SIGIL[:name]``. Explicit ``section``/``sigil`` params override the
    selector-derived components; the selector's name component (which has
    no dedicated param) filters listed entries by exact name or ``x*``
    prefix — the same matching rule as ``entry.get``.

    BLP-005: ``format`` selects the output representation:

    - ``format="hcortex"`` (default, canal E): returns parsed entry
      dicts (legacy behaviour).
    - ``format="cortex"`` (canal I): returns raw CORTEX entry strings
      for handler-to-handler communication.
    - ``format="compact"``: one raw CORTEX entry per line in
      ``content`` — avoids giant single-line dict payloads.

    Output is paginated: ``limit`` (default 50) entries per page starting
    at ``offset``. Fields ``total``, ``returned``, ``offset`` and
    ``next_offset`` report the pagination state (``next_offset`` is None
    on the last page).
    """
    if format not in ("hcortex", "cortex", "compact"):
        return CortexOUT.error(
            f"invalid format={format!r} (must be 'hcortex', 'cortex' or 'compact')",
            code="INVALID_ARGS",
        )

    name_filter: str | None = None
    if selector is not None:
        try:
            sel_section, sel_sigil, name_filter = _parse_list_selector(selector)
        except ValueError as exc:
            return CortexOUT.error(str(exc), code="INVALID_ARGS")
        if section is None:
            section = sel_section
        if sigil is None:
            sigil = sel_sigil

    try:
        limit_i = (
            int(runtime_config.get("pagination.cortex_list_limit", path=path))
            if limit is None
            else int(limit)
        )
        offset_i = int(offset)
    except (TypeError, ValueError):
        return CortexOUT.error(
            "limit and offset must be integers", code="INVALID_ARGS"
        )
    if limit_i < 1 or offset_i < 0:
        return CortexOUT.error(
            "limit must be >= 1 and offset must be >= 0", code="INVALID_ARGS"
        )

    try:
        result = crud_list(path, section=section, sigil=sigil)
    except FileNotFoundError:
        return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
    except Exception as exc:
        return CortexOUT.error(str(exc), code="LIST_ERROR")

    entries = result.get("entries", [])
    if name_filter is not None:
        entries = [e for e in entries if _entry_matches(e, None, name_filter)]
    if query:
        q = str(query).lower()
        filtered = []
        for e in entries:
            name = str(e.get("name") or "").lower()
            sig = str(e.get("sigil") or "").lower()
            val = e.get("value")
            val_str = (str(val) if not isinstance(val, dict) else " ".join(f"{k}:{v}" for k, v in val.items())).lower()
            if q in name or q in sig or q in val_str:
                filtered.append(e)
        entries = filtered
    if date_from or date_to:
        filtered = []
        for e in entries:
            day = _entry_day(e)
            if not day:
                continue
            if date_from and day < date_from:
                continue
            if date_to and day > date_to:
                continue
            filtered.append(e)
        entries = filtered
    total = len(entries)
    page = entries[offset_i : offset_i + limit_i]
    next_offset = offset_i + limit_i if offset_i + limit_i < total else None
    pagination = {
        "total": total,
        "returned": len(page),
        "offset": offset_i,
        "next_offset": next_offset,
    }

    # Echo the effective filters (selector included) so callers can verify
    # which constraints were actually applied.
    filter_fields: dict[str, Any] = {
        "section": section, "sigil": sigil, "selector": selector, "query": query,
        "date_from": date_from, "date_to": date_to,
    }

    if format == "compact":
        content = "\n".join(_entry_to_cortex(e) for e in page)
        return CortexOUT.work(
            f"entry.list ok path={path} count={len(page)} format=compact",
            path=path, **filter_fields,
            format="compact",
            count=len(page),
            content=content,
            **pagination,
        )

    if format == "cortex":
        entries_out = [_entry_to_cortex(e) for e in page]
        return CortexOUT.work(
            f"entry.list ok path={path} count={len(entries_out)} format=cortex",
            path=path, **filter_fields,
            format="cortex",
            count=len(entries_out),
            entries=entries_out,
            **pagination,
        )

    return CortexOUT.work(
        f"entry.list ok path={path} count={len(page)}",
        path=path, **filter_fields,
        format="hcortex",
        count=len(page),
        entries=page,
        **pagination,
    )


def file_validate_handler(
    path: str,
    fix: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Scan a .cortex file for duplicate entry names and optionally fix them.

    Groups entries by (section, sigil, name). When multiple entries share
    the same name in the same section, they are flagged as duplicates.
    With fix=true, duplicates are renamed with a _XXXX suffix.

    BLP-005: Uses ArqUX's own reader + atomic_write_json instead of
    CODEC-CORTEX transactions.
    """

    target = Path(path)
    if not target.exists():
        return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")

    try:
        text = target.read_text(encoding="utf-8")
        doc = cortex_to_dict(text)
    except Exception as exc:
        return CortexOUT.error(str(exc), code="PARSE_ERROR")

    def _strip_suffix(n: str) -> str:
        return _re.sub(r"_\d{4}$", "", n)

    records: list[dict] = []
    #: Parallel list holding the live entry dicts, so renaming mutates exactly
    #: the right node. Matching by name alone cannot disambiguate two entries
    #: that share a name — the previous implementation renamed only the first
    #: match (``break``) and therefore never converged: a pair of ``a_0001``
    #: was walked forward one step per run, forever.
    entry_refs: list[dict] = []
    for sec in doc.get("sections", []):
        sec_id = sec.get("id", "")
        for entry in sec.get("entries", []):
            entry_name = entry.get("name", "")
            records.append({
                "section": sec_id,
                "sigil": entry.get("sigil", ""),
                "name": entry_name,
                # Stable position; records that compare equal (same section,
                # sigil and name) must still be individually addressable.
                "_pos": len(records),
            })
            entry_refs.append(entry)

    # BLP-046 / BUG-002: collapse a suffixed variant (foo_0001) into its base
    # group ONLY when an entry named exactly "foo" exists in the same
    # (section, sigil). Without this guard the PULSE naming convention
    # E_NNNN matched _\d{4}$ and every event collapsed onto base "E", so a
    # brain with 88 distinct AUD:E_NNNN events reported 87 false duplicates
    # and fix=true would have renamed the whole evidence log.
    verbatim: set[tuple[str, str, str]] = {
        (r["section"], r["sigil"], r["name"]) for r in records
    }

    def _group_key(r: dict) -> tuple[str, str, str]:
        base = _strip_suffix(r["name"])
        if base != r["name"] and (r["section"], r["sigil"], base) not in verbatim:
            return (r["section"], r["sigil"], r["name"])
        return (r["section"], r["sigil"], base)

    groups: dict[tuple[str, str, str], list] = defaultdict(list)
    for r in records:
        groups[_group_key(r)].append(r)

    duplicates = {k: v for k, v in groups.items() if len(v) > 1}
    if not duplicates:
        return CortexOUT.work(
            f"file.validate ok — 0 duplicates found in {path}",
            path=path, fix=fix, total_duplicates=0,
        )

    report = []
    for (sec_id, sigil, base), entries in sorted(duplicates.items()):
        for idx, e in enumerate(entries):
            new_name = f"{base}_{idx + 1:04d}"
            if e["name"] != new_name:
                report.append({
                    "section": sec_id,
                    "sigil": sigil,
                    "old_name": e["name"],
                    "new_name": new_name,
                    "_pos": e["_pos"],
                })

    if not fix:
        for r in report:
            r.pop("_pos", None)
        return CortexOUT.work(
            f"file.validate ok — {len(report)} duplicate(s) detected (dry-run, fix=false)",
            path=path, fix=fix, total_duplicates=len(report),
            duplicates=report,
        )

    # Apply renames by direct reference. Renaming by name search cannot tell two
    # same-named entries apart, so it renamed only one per run and the fix never
    # converged.
    for r in report:
        entry_refs[r["_pos"]]["name"] = r["new_name"]
    # _pos is internal bookkeeping; never leak it to callers.
    for r in report:
        r.pop("_pos", None)

    try:
        # BUG-1: strict=True would re-serialize the whole file in the
        # CODEC-CORTEX rc.1 dialect, injecting $0:format and sigil schema
        # declarations into a file that was valid in the pinned 0.6.2 dialect.
        result = atomic_write_json(doc, str(target), strict=False)
        return CortexOUT.work(
            f"file.validate ok — {len(report)} duplicate(s) renamed",
            path=path, fix=fix, total_duplicates=len(report),
            renamed=report,
            bytes_written=result.bytes_written,
            backup=result.backup,
        )
    except Exception as exc:
        return CortexOUT.error(str(exc), code="VALIDATION_FAILED")
