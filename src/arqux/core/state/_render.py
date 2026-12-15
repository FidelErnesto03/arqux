"""Rendering and writing helpers for CORTEX files."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ... import formats
from ...cortex.atomic import atomic_write_text
from ...newlines import write_text_lf
from ..primitives import render_cortex as _render_cortex  # noqa: F401 — re-export
from ..primitives import yaml_value as _yaml_value

# BLP-fix (T-005/G-9): _HAS_CODEC_CORTEX / _cc_* are defined in
# core.state.__init__ (as None when CODEC-CORTEX is absent), so a
# top-level 'from . import' is safe and no longer circular.
from . import _CODEC_CORTEX_MISSING, _HAS_CODEC_CORTEX, _cc_parser, _cc_renderer


def write_cortex_pair(
    directory: Path,
    stem: str,
    frontmatter: dict[str, Any],
    body: str,
) -> tuple[Path, Path]:
    """Write a `.cortex` file.

    Governance files (brain, manifest, meta-brain, projects, cycle, T-NNN)
    are written in canonical CODEC-CORTEX sigil format when the library is
    available. Other files use the legacy YAML frontmatter format.

    HCORTEX .md twins are NOT automatically generated. Request them on demand
    via `cortex.render` MCP handler when the Architect needs human review.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    cortex_path = directory / f"{stem}.cortex"

    # Preserve an existing document's glossary (BLP-001 / T-002).
    #
    # ``_render_governance_cortex`` builds the file from frontmatter + body and
    # knows nothing about the glossary, so writing its output straight over an
    # existing artifact erased ``$0:format{cortex:1.0}`` and every sigil
    # declaration — every ``task.claim``, ``identity.switch`` or ``context_set``
    # sent the artifact back to G010_FORMAT_REQUIRED. When the file already
    # exists and carries a glossary, keep it and only replace the content
    # sections.
    preserved_glossary = _existing_glossary(cortex_path)

    # BLP-042: ALL .cortex files use the canonical CORTEX writer.
    # ``render_governance_cortex`` is self-sufficient: it uses CODEC-CORTEX
    # when present and ArqUX's own string builders otherwise. Gating it on
    # ``_HAS_CODEC_CORTEX`` wrongly degraded every governance file to legacy
    # YAML+markdown when the library was absent (roundtrip regression,
    # test_writer_roundtrip).
    cortex_content = _render_governance_cortex(stem, frontmatter, body)

    if preserved_glossary is not None:
        cortex_content = _restore_glossary(cortex_content, preserved_glossary)

    previous_text: str | None = None
    if cortex_path.exists():
        try:
            previous_text = cortex_path.read_text(encoding="utf-8")
        except OSError as exc:
            # Never unlink an artifact whose previous bytes could not be read.
            raise RuntimeError(
                f"cannot read existing {cortex_path} before rewriting it: {exc}"
            ) from exc

    atomic_write_text(cortex_content, str(cortex_path))

    # AXM:silent_corruption — a write is not done until its artifact can be
    # read back. A rendered file that does not re-parse is corruption in
    # flight: restore the previous bytes and abort instead of reporting ok.
    if _HAS_CODEC_CORTEX and cortex_content.lstrip("\ufeff \t\r\n").startswith("$0"):
        try:
            _cc_parser.parse_cortex(cortex_content, path=str(cortex_path))
        except Exception as exc:  # noqa: BLE001
            if previous_text is not None:
                atomic_write_text(previous_text, str(cortex_path), keep_backup=False)
            else:
                cortex_path.unlink(missing_ok=True)
            raise RuntimeError(
                f"write aborted: rendered {cortex_path.name} does not re-parse "
                f"under codec-cortex ({exc})"
            ) from exc

    return cortex_path, cortex_path  # Backward compat: returns (cortex, cortex)


def _existing_glossary(cortex_path: Path) -> dict[str, Any] | None:
    """Return the current glossary (dialect + declarations) of *cortex_path*.

    ``None`` when the file does not exist, is not parseable, or has nothing worth
    preserving — in that case the rendered content is written as-is.
    """
    if not cortex_path.exists():
        return None
    try:
        from ...cortex.reader import cortex_to_dict

        doc = cortex_to_dict(cortex_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - a broken file must not block the write
        return None

    glossary = doc.get("glossary") or {}
    preserved = {
        "format_decl": glossary.get("format_decl"),
        "declarations": glossary.get("declarations") or [],
    }
    if not preserved["format_decl"] and not preserved["declarations"]:
        return None
    return preserved


def _restore_glossary(content: str, preserved: dict[str, Any]) -> str:
    """Re-insert the preserved dialect declaration and sigil declarations.

    The rendered content already carries the current glossary. Preserved
    declarations are appended to the ``$0`` block only when the same
    ``SIGIL:name`` is not declared there yet, and always *after* the rendered
    glossary (before the first ``$N:`` section). The dialect line is kept only
    when the rendered content has none.

    Re-inserting blindly produced two ``$0:format`` declarations (G006) on
    every rewrite of an existing artifact, which made the file unparseable and,
    on the next mutation, wiped the task metadata (issue 2026-11-20).
    """
    lines = content.split("\n")
    try:
        zero_index = next(i for i, ln in enumerate(lines) if ln.strip() == "$0")
    except StopIteration:
        return content

    # The $0 block ends at the first section header ($N:) after it. Glossary
    # entries such as ``$0:format{...}`` also start with ``$0:`` and must not
    # be mistaken for a section boundary.
    block_end = len(lines)
    for i in range(zero_index + 1, len(lines)):
        stripped = lines[i].strip()
        if re.match(r"^\$\d+:", stripped) and not stripped.startswith("$0:"):
            block_end = i
            break

    declared = {
        ln.strip().split("{")[0]
        for ln in lines[zero_index + 1: block_end]
        if not ln.lstrip().startswith("#") and "{" in ln
    }
    # A sigil may be declared only once. Legacy artifacts carry e.g.
    # ``ARQX:arqx_contract`` while the rendered glossary declares the canonical
    # ``ARQX:artifact``; key-level dedupe let both through and the codec then
    # rejected the file with G015_DUPLICATE_SYMBOL (live probe 2026-11-20).
    declared_sigils = {key.split(":", 1)[0] for key in declared}

    block: list[str] = []
    format_decl = preserved.get("format_decl")
    if format_decl and "$0:format" not in declared:
        block.append(str(format_decl))
        declared.add("$0:format")
    for declaration in preserved.get("declarations") or []:
        if not isinstance(declaration, dict):
            continue
        sigil = declaration.get("sigil")
        name = declaration.get("name")
        attrs = declaration.get("attrs")
        if not (sigil and name and isinstance(attrs, dict)):
            continue
        key = f"{sigil}:{name}"
        if key in declared or sigil in declared_sigils:
            continue
        pairs = ", ".join(f'{k}:{json.dumps(v, ensure_ascii=False)}' for k, v in attrs.items())
        block.append(f"{key}{{{pairs}}}")
        declared.add(key)
        declared_sigils.add(sigil)

    if not block:
        return content

    # Insert before the trailing blank lines of the $0 block so the next
    # section keeps its separating line.
    insert_at = block_end
    while insert_at > zero_index + 1 and not lines[insert_at - 1].strip():
        insert_at -= 1
    return "\n".join(lines[:insert_at] + block + lines[insert_at:])


def _render_governance_cortex(
    stem: str,
    frontmatter: dict[str, Any],
    body: str | dict,
) -> str:
    """Render a governance file in canonical CODEC-CORTEX format.

    Delegates to ``formats.render_governance_cortex()`` which uses
    CODEC-CORTEX's ``write_cortex()`` when available, falling back to
    the string-based builders otherwise.
    """
    return formats.render_governance_cortex(stem, frontmatter, body)


def _write_md_twin(
    cortex_path: Path,
    hcortex_path: Path,
    frontmatter: dict[str, Any],
    body: str,
) -> bool:
    """Write the .md twin. Returns True if CODEC-CORTEX was used."""
    # Guard the renderer handle explicitly: under CODEC-CORTEX 1.0.0rc1 the
    # parser resolves but render_hcortex_read does not exist, so _HAS_CODEC_CORTEX
    # alone would reach a None handle and fall into the broad except below,
    # silently losing the HCORTEX render instead of degrading on purpose.
    if _HAS_CODEC_CORTEX and "render_hcortex_read" not in _CODEC_CORTEX_MISSING:
        # Try to parse as proper CORTEX and render.
        try:
            text = cortex_path.read_text(encoding="utf-8")
            doc = _cc_parser.parse_cortex(text, path=str(cortex_path))
            md_content = _cc_renderer.render_hcortex_read(doc)
            write_text_lf(hcortex_path, md_content)
            return True
        except Exception:  # noqa: BLE001
            # Fall through to manual rendering if parse fails (e.g. YAML format).
            pass

    hcortex_content = _render_hcortex(frontmatter, body)
    write_text_lf(hcortex_path, hcortex_content)
    return False


def _render_hcortex(frontmatter: dict[str, Any], body: str) -> str:
    """Render an HCORTEX file: human-readable markdown derived from CORTEX.

    HCORTEX is a form of writing markdown oriented to facilitate reading,
    understanding, and organization, minimizing token consumption. The
    transformation rules are defined in AGENTS.md §9 (HCORTEX format).
    """
    title = frontmatter.get("id") or frontmatter.get("name") or "Untitled"
    lines: list[str] = [f"# {title}", ""]
    if "name" in frontmatter and frontmatter["name"] != title:
        lines.append(f"**Name:** {frontmatter['name']}")
        lines.append("")

    lines.append("## Metadata")
    lines.append("")
    for key, value in frontmatter.items():
        if key in {"id", "name"}:
            continue
        lines.append(f"- **{key}:** {_yaml_value(value)}")
    lines.append("")
    lines.append("## Body")
    lines.append("")
    lines.append(body.rstrip())
    lines.append("")
    return "\n".join(lines)
