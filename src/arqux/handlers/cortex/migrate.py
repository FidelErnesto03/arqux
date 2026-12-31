"""cortex.migrate handler (BLP-010).

Reads a source .cortex file, applies a transform function by name
("reseccionar", "resigilar"), and writes the target .cortex file.

Uses temp file + rename for atomicity. Supports dry_run mode.
"""

from __future__ import annotations

import contextlib
import os
import re
import tempfile
from pathlib import Path

from ...cortex.parse_content import parse_content_entry
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...pulse import record_pulse
from ...state import find_project_root

VALID_TRANSFORMS = ("reseccionar", "resigilar", "legacy_task", "add-dialect")


def _legacy_task(source_text: str) -> str:
    """Migrate a legacy ``tasks/*.cortex`` artifact to CODEC-CORTEX v0.5."""
    from ...cortex.legacy_task import STRIP_FRONTMATTER, migrate_legacy_task
    from ...cortex.reader import cortex_to_dict
    from ...cortex.writer import write_cortex_from_json

    doc = cortex_to_dict(STRIP_FRONTMATTER(source_text))
    migrated = migrate_legacy_task(doc)
    return write_cortex_from_json(migrated, strict=True)


# --- add-dialect (G010 remediation, issue 2026-11-20-tareas-sigil) ----------

_FORMAT_DECL_LINE = "$0:format{cortex:1.0, encoding:UTF-8}"

#: Sigil used by a body entry: ``WRK:task{...}`` (attrs) or
#: ``HDL:handoff|...`` (attrs-pos pipe cells — no braces).
_SIGIL_USE_RE = re.compile(r"^([A-Z][A-Z0-9_]{1,9}):[\w.\-]+(?:\{|\|)", re.MULTILINE)
#: Executable declaration (a contract always carries ``type:``).
_SIGIL_DECLARED_RE = re.compile(
    r"^([A-Z][A-Z0-9_]{1,9}):[\w.\-]+\{[^}\n]*\btype\s*:", re.MULTILINE
)

#: Sigils a handler may append to an artifact even before the artifact uses
#: them — declared proactively so the surgical write path never hits
#: I001_UNDECLARED_SYMBOL (BLP-007 BUG-3). Each anchor identifies the
#: artifact kind; matched sigils are added to ``missing`` even when unused.
_EXPECTED_SIGIL_ANCHORS: tuple[tuple[re.Pattern, tuple[str, ...]], ...] = (
    # Task artifacts canonically receive AUD:<section>{text:...} appends on
    # claim/complete/fail — a legacy file without the contract aborts there.
    (re.compile(r"^WRK:task\{", re.MULTILINE), ("AUD",)),
)


def _contract_line(sigil: str, sdef: dict) -> str:
    """One executable ``SIGIL:<lower>_contract{...}`` declaration line.

    Delegates to ``formats.contract_line`` — the single source for the
    contract shape (BLP-007 BUG-3). *sdef* is accepted for call-site
    compatibility; the canonical ``_SIGIL_DEFS`` lookup wins.
    """
    from ...formats import contract_line

    return contract_line(sigil) or ""


def add_dialect_transform(text: str) -> str:
    """G010 remediation: add ``$0:format`` + missing sigil declarations.

    Surgical: body entries and sections are untouched byte-for-byte; only
    the ``$0`` block gains the dialect line and the executable contracts for
    sigils used in the body but not yet declared. Raises ``ValueError``
    when there is no ``$0`` header or a used sigil has no canonical
    definition (auto-declaring an unknown sigil would be invention).
    """
    from ...formats import _SIGIL_DEFS

    header = re.search(r"^\$0\b[^\n]*$", text, re.MULTILINE)
    if header is None:
        raise ValueError("no $0 section header found; cannot add dialect safely")

    inserts: list[str] = []
    if not re.search(r"^\$0:format\s*\{", text, re.MULTILINE):
        inserts.append(_FORMAT_DECL_LINE)

    # Declarations live INSIDE the $0 block only. Scanning the whole file
    # miscounted data entries that legitimately carry a ``type:`` attr
    # (LNG:...{type:"infrastructure"} lessons) as declarations, leaving
    # their sigil undeclared (I001).
    tail = text[header.end():]
    # N >= 1: ``$0:format{...}``/``$0:sigil-map`` glossary lines belong to
    # the $0 block and must not end it.
    section = re.search(r"^\$[1-9]\d*:[^\n]*$", tail, re.MULTILINE)
    insert_at = header.end() + section.start() if section else len(text.rstrip("\n"))
    zero_block = text[:insert_at]
    declared = {m.group(1) for m in _SIGIL_DECLARED_RE.finditer(zero_block)}
    used = {m.group(1) for m in _SIGIL_USE_RE.finditer(text)}
    missing = used - declared
    # Prospective declarations: sigils the handlers will append to this
    # artifact kind even though nothing uses them yet (BLP-007 BUG-3).
    for anchor_re, sigils in _EXPECTED_SIGIL_ANCHORS:
        if anchor_re.search(text):
            missing |= set(sigils) - declared
    known = {d["sigil"]: d for d in _SIGIL_DEFS}
    unknown = missing - set(known)
    if unknown:
        raise ValueError(
            f"unknown sigils cannot be auto-declared: {sorted(unknown)}"
        )
    inserts.extend(_contract_line(s, known[s]) for s in sorted(missing))

    if not inserts:
        return text

    # Insert at the END of the $0 block (right before the first $N: section
    # header), so the comment glossary stays contiguous.
    before = text[:insert_at].rstrip("\n")
    after = text[insert_at:].lstrip("\n")
    return before + "\n\n" + "\n".join(inserts) + "\n\n" + after


def migrate_handler(
    source_path: str,
    target_path: str,
    transform: str,
    *,
    content: str | None = None,
    dry_run: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Migrate a .cortex file by applying a named transform.

    Args:
        source_path: Path to the source .cortex file.
        target_path: Path to the target .cortex file (will be created/overwritten).
        transform: Transform name. One of: ``"reseccionar"``,
            ``"resigilar"``.
        content: Optional CORTEX content with keys:
            ``source_path, target_path, transform``.
        dry_run: If True, report what would happen without writing.
        ctx: Permission context.

    Transforms:

    - ``reseccionar`` — re-numbers sections sequentially ($1, $2, $3, ...)
      preserving their content.
    - ``resigilar`` — uppercases all sigil IDs (e.g. ``fcs:`` → ``FCS:``)
      and ensures they match the canonical form.
    """
    # Merge content CORTEX.
    if content:
        parsed = parse_content_entry(content)
        if parsed:
            source_path = parsed.get("source_path", source_path)
            target_path = parsed.get("target_path", target_path)
            transform = parsed.get("transform", transform)

    if transform not in VALID_TRANSFORMS:
        return CortexOUT.error(
            f"invalid transform={transform!r} (must be one of {VALID_TRANSFORMS})",
            code="INVALID_ARGS",
        )

    src = Path(source_path)
    if not src.exists():
        return CortexOUT.error(f"source file not found: {source_path}", code="NOT_FOUND")

    try:
        source_text = src.read_text(encoding="utf-8")
    except OSError as exc:
        return CortexOUT.error(str(exc), code="READ_ERROR")

    # Apply transform.
    try:
        if transform == "reseccionar":
            migrated_text = _reseccionar(source_text)
        elif transform == "legacy_task":
            migrated_text = _legacy_task(source_text)
        elif transform == "add-dialect":
            migrated_text = add_dialect_transform(source_text)
        else:  # resigilar
            migrated_text = _resigilar(source_text)
    except Exception as exc:  # noqa: BLE001
        return CortexOUT.error(str(exc), code="TRANSFORM_ERROR")

    # BLP-006: policy gate on the migrated text (also on dry_run — a preview
    # of a violating write must report the block, matching patch semantics).
    from ...core.policy_engine import evaluate_write_hooks

    violations = evaluate_write_hooks(
        Path(target_path), "cortex.migrate", migrated_text, when="pre"
    )
    if violations:
        return CortexOUT.error(
            f"Policy hook blocked the write ({len(violations)} violation(s)).",
            code="POLICY_BLOCK",
            diagnostics=violations,
        )

    if dry_run:
        return CortexOUT.work(
            f"cortex.migrate dry_run source={source_path} target={target_path} "
            f"transform={transform} bytes={len(migrated_text)}",
            source_path=source_path,
            target_path=target_path,
            transform=transform,
            dry_run=True,
            bytes_out=len(migrated_text),
        )

    # Atomic write.
    target = Path(target_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.suffix == ".cortex":
        from ...security import seal_cortex_text

        migrated_text = seal_cortex_text(migrated_text)
    fd, tmp_path = tempfile.mkstemp(
        prefix=f".{target.stem}_",
        suffix=".tmp",
        dir=str(target.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(migrated_text)
        os.replace(tmp_path, target)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp_path)
        raise

    _record_pulse(source_path, ctx, transform=transform, target=target_path)

    return CortexOUT.work(
        f"cortex.migrate ok source={source_path} target={target_path} "
        f"transform={transform} bytes={len(migrated_text)}",
        source_path=source_path,
        target_path=target_path,
        transform=transform,
        bytes_out=len(migrated_text),
    )


# ---------------------------------------------------------------------------
# Transforms
# ---------------------------------------------------------------------------


def _reseccionar(text: str) -> str:
    """Re-number sections sequentially ($1, $2, $3, ...).

    Preserves the section title and content. Only the section ID is
    renumbered.
    """
    import re

    # Find all section headers: $N or $N.M at the start of a line,
    # followed by optional ": TITLE".
    section_pattern = re.compile(r"^\$(\d+(?:\.\d+)?)(:\s*.*)?$", re.MULTILINE)
    matches = list(section_pattern.finditer(text))

    if not matches:
        return text

    # Build the new text by replacing each section ID with a sequential one.
    out = []
    last_end = 0
    counter = 0
    for m in matches:
        # Skip $0 (glossary) and $0.1 (metadata) — they stay as-is.
        if m.group(1).startswith("0"):
            out.append(text[last_end : m.end()])
            last_end = m.end()
            continue
        counter += 1
        out.append(text[last_end : m.start()])
        new_id = f"${counter}"
        title = m.group(2) or ""
        out.append(f"{new_id}{title}")
        last_end = m.end()
    out.append(text[last_end:])
    return "".join(out)


def _resigilar(text: str) -> str:
    """Uppercase all sigil IDs and ensure canonical form.

    ``fcs:primary{...}`` → ``FCS:primary{...}``
    ``lng:lesson_001{...}`` → ``LNG:lesson_001{...}``
    """
    import re

    # Match sigil entries at the start of a line: SIGIL:name{...}
    # where SIGIL is lowercase or mixed-case.
    pattern = re.compile(
        r"^([a-z][a-z0-9_]{1,9}):([A-Za-z0-9_\-.]+)(\{)",
        re.MULTILINE,
    )

    def _upper(match: re.Match) -> str:
        sigil = match.group(1).upper()
        name = match.group(2)
        brace = match.group(3)
        return f"{sigil}:{name}{brace}"

    return pattern.sub(_upper, text)


def _record_pulse(
    source_path: str | None,
    ctx: PermissionContext | None,
    *,
    transform: str,
    target: str,
) -> None:
    """Append a PULSE event for the migrate call (best-effort)."""
    try:
        root = find_project_root(start=source_path)
        if root is None:
            return
        agent = (ctx or PermissionContext.from_env()).effective_agent
        record_pulse(
            root,
            task_id="-",
            kind="cortex_migrate",
            agent=agent,
            payload=f"[cortex.migrate] transform={transform} target={target}",
        )
    except Exception:  # noqa: BLE001
        pass
