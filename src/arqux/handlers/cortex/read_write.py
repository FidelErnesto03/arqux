"""Cortex read/write/verify/render handlers."""

from __future__ import annotations

import contextlib
import re
from pathlib import Path

from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...state import cortex_read, cortex_render, cortex_verify, cortex_write, crud_list
from ...sync import sync_brain


def _next_number(path: str, section: str, sigil: str = "", base: str = "") -> str:
    """Return the next free ``_XXXX`` suffix for *base* in *section* of *path*.

    The suffix is derived from the file's own entries (max ``{base}_NNNN``
    + 1), not from process state — a per-process counter produced suffixes
    unrelated to the file (``foo_0002`` with no ``foo_0001``) and was not
    deterministic across restarts (issue
    2026-10-18-higiene-workspace-t-032-cortex-entry-add-renombr).
    """
    top = 0
    if base and sigil:
        try:
            found = crud_list(path, section=section or None, sigil=sigil)
            pattern = re.compile(rf"^{re.escape(base)}_(\d+)$")
            for entry in found.get("entries", []):
                m = pattern.match(str(entry.get("name") or ""))
                if m:
                    top = max(top, int(m.group(1)))
        except Exception:
            top = 0
    return f"_{top + 1:04d}"


def read_handler(
    path: str,
    *,
    mode: str = "cortex",
    section: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    profile: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read and parse a .cortex file using CODEC-CORTEX.

    Two modes are supported (BLP-004):

    - ``mode="cortex"`` (default, canal I): returns the raw CORTEX
      entries as a dict — ``{sections: [...], glossary: {...}, raw: str,
      size_bytes: int}``. This is the canonical form for handler-to-handler
      communication.
    - ``mode="hcortex"`` (canal E): renders the file as human-readable
      HCORTEX markdown. This is the previous behaviour of
      ``cortex.render`` and is intended for display to the Architect.

    Args:
        path: Path to the ``.cortex`` file.
        mode: Output mode — ``"cortex"`` (default) or ``"hcortex"``.
        section: Optional section filter (e.g. "$5" or "5").
        limit: Optional max chars to return in content/raw (pagination window).
        offset: Char offset for pagination window (default 0).
        profile: HCORTEX reading profile for mode='hcortex' — ``MIN``,
            ``RECOVERY``, ``WORK`` (default) or ``FULL``. ``WORK`` omits every
            P3-P5 entry; ``FULL`` projects the complete content.
        ctx: Permission context.
    """
    if mode not in ("cortex", "hcortex"):
        return CortexOUT.error(
            f"invalid mode={mode!r} (must be 'cortex' or 'hcortex')",
            code="INVALID_ARGS",
        )

    src_path = Path(path)
    if not src_path.exists():
        return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
    try:
        raw_text = src_path.read_text(encoding="utf-8")
    except OSError as exc:
        return CortexOUT.error(str(exc), code="READ_ERROR")

    sec_filter = str(section).strip() if section is not None else None
    # Try to normalize like "5" -> "$5"
    if (
        sec_filter
        and not sec_filter.startswith("$")
        and re.match(r"^\d+(\.\d+)?$", sec_filter)
    ):
        sec_filter = f"${sec_filter}"

    def _slice_content(text: str) -> tuple[str, int, int | None]:
        if offset < 0:
            raise ValueError("offset must be >= 0")
        start = min(offset, len(text))
        if limit is not None and limit >= 0:
            end = min(start + int(limit), len(text))
            chunk = text[start:end]
            next_off = end if end < len(text) else None
        else:
            chunk = text[start:]
            next_off = None
        return chunk, len(text), next_off

    if mode == "hcortex":
        try:
            md = cortex_render(src_path, profile=profile)
        except FileNotFoundError:
            return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
        except RuntimeError as exc:
            return CortexOUT.error(
                f"CODEC-CORTEX not available: {exc}",
                code="MISSING_DEPENDENCY",
            )
        except Exception as exc:  # noqa: BLE001
            return CortexOUT.error(str(exc), code="RENDER_ERROR")
        if sec_filter:
            # Extract section block from markdown by header
            m = re.search(rf"(?ms)^##\s+{re.escape(sec_filter)}\b.*?(?=^##\s+\$?\d|^##\s+§|\Z)", md)
            if not m:
                # try alternative: "## $5:" or "## §5"
                m = re.search(rf"(?ms)^##\s+.*\b{re.escape(sec_filter)}\b.*?(?=^##\s+\$?\d|^##\s+§|\Z)", md)
            md = m.group(0) if m else ""
            if not md:
                return CortexOUT.error(f"section {sec_filter} not found in rendered output", code="NOT_FOUND")
        try:
            chunk, total, next_off = _slice_content(md)
        except ValueError as e:
            return CortexOUT.error(str(e), code="INVALID_ARGS")
        return CortexOUT.work(
            f"cortex.read ok path={path} mode=hcortex bytes={len(chunk)}",
            path=path,
            mode="hcortex",
            format="hcortex-read",
            content=chunk,
            size_bytes=len(chunk),
            total_bytes=total,
            offset=offset,
            next_offset=next_off,
        )

    # mode == "cortex"
    try:
        result = cortex_read(src_path)
    except FileNotFoundError:
        return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
    except RuntimeError:
        sections_out = []
        if sec_filter:
            return CortexOUT.work(
                f"cortex.read ok path={path} mode=cortex (raw fallback, section filtered)",
                path=path,
                mode="cortex",
                format="cortex-raw",
                raw="" if sec_filter else raw_text,
                sections=[],
                glossary={},
                size_bytes=len(raw_text),
                degraded=True,
            )
        return CortexOUT.work(
            f"cortex.read ok path={path} mode=cortex (raw fallback) bytes={len(raw_text)}",
            path=path,
            mode="cortex",
            format="cortex-raw",
            raw=raw_text,
            sections=[],
            glossary={},
            size_bytes=len(raw_text),
            degraded=True,
        )
    except Exception as exc:  # noqa: BLE001
        return CortexOUT.error(str(exc), code="PARSE_ERROR")

    sections_out = result.get("sections", [])
    if sec_filter:
        sections_out = [s for s in sections_out if str(s.get("id", s.get("section", ""))) == sec_filter]
    raw_out = raw_text
    if sec_filter:
        raw_out = ""  # avoid returning full raw for section filter
    try:
        chunk, total, next_off = _slice_content(raw_out)
    except ValueError as e:
        return CortexOUT.error(str(e), code="INVALID_ARGS")
    return CortexOUT.work(
        f"cortex.read ok path={path} mode=cortex sections={len(sections_out)}",
        path=str(result.get("path", path)),
        mode="cortex",
        format="cortex",
        sections=sections_out,
        glossary=result.get("glossary", {}),
        raw=chunk,
        size_bytes=len(chunk),
        total_bytes=total,
        offset=offset,
        next_offset=next_off,
    )


def write_handler(
    path: str,
    content: str,
    force: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Write (atomically) a .cortex file from CORTEX source text.

    Validates before writing. Pass force=True to skip validation errors.

    Output metrics: ``bytes_written``/``file_bytes`` report the whole file
    size written (the mutation is the full file).
    """
    try:
        result = cortex_write(Path(path), content, force=force)
    except RuntimeError as exc:
        return CortexOUT.error(f"CODEC-CORTEX not available: {exc}", code="MISSING_DEPENDENCY")
    except Exception as exc:  # noqa: BLE001
        return CortexOUT.error(str(exc), code="WRITE_ERROR")

    if "error" in result:
        return CortexOUT.error(result["error"], code="VALIDATION_FAILED")

    # Post-write hook: auto-sync to meta-brain when writing a project brain.cortex
    _auto_sync_brain(path)

    return CortexOUT.work(
        f"cortex.write ok path={path} bytes={result['bytes_written']}",
        path=path,
        bytes_written=result["bytes_written"],
        file_bytes=result["bytes_written"],
        backup=result.get("backup"),
        diagnostics=result.get("diagnostics", []),
    )


def _auto_sync_brain(path: str) -> None:
    """If *path* is a project-level brain.cortex, sync to meta-brain."""
    p = Path(path).resolve()
    if p.name != "brain.cortex":
        return
    parent = p.parent
    if parent.name == ".arqux":
        project_root = parent.parent
    elif (parent / ".arqux" / "brain.cortex").exists():
        project_root = parent
    else:
        return
    with contextlib.suppress(Exception):
        sync_brain(project_root, "cortex.write", focus="brain.cortex auto-sync", focus_create_only=True)


def verify_handler(
    path: str,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Verify a .cortex file's structure using CODEC-CORTEX.

    Returns valid (bool), diagnostics, sections count, entries count.
    """
    try:
        result = cortex_verify(Path(path))
    except FileNotFoundError:
        return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
    except RuntimeError as exc:
        return CortexOUT.error(f"CODEC-CORTEX not available: {exc}", code="MISSING_DEPENDENCY")
    except Exception as exc:  # noqa: BLE001
        return CortexOUT.error(str(exc), code="VERIFY_ERROR")

    profile = "OK" if result["valid"] else "ERROR"
    return CortexOUT.profile(
        profile,
        f"cortex.verify path={path} valid={result['valid']} "
        f"sections={result['sections']} entries={result['entries']}",
        path=path,
        valid=result["valid"],
        sections=result["sections"],
        entries=result["entries"],
        loss_count=result.get("loss_count"),
        diagnostics=result.get("diagnostics", []),
    )


def render_handler(
    path: str,
    profile: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Render a .cortex file to HCORTEX READ markdown.

    ``profile`` selects the reading profile (MIN, RECOVERY, WORK, FULL).
    The default ``WORK`` omits every P3-P5 entry; pass ``"FULL"`` to project
    the complete content.
    """
    try:
        md = cortex_render(Path(path), profile=profile)
    except FileNotFoundError:
        return CortexOUT.error(f"file not found: {path}", code="NOT_FOUND")
    except RuntimeError as exc:
        return CortexOUT.error(f"CODEC-CORTEX not available: {exc}", code="MISSING_DEPENDENCY")
    except Exception as exc:  # noqa: BLE001
        return CortexOUT.error(str(exc), code="RENDER_ERROR")

    return CortexOUT.work(
        f"cortex.render ok path={path} rendered={len(md)} chars",
        path=path,
        format="hcortex-read",
        content=md,
    )
