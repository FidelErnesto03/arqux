"""BLP-013: Shared BLP template parser (BLP-019: single template_store resolver).

``parse_blp_template(path?, root=?)`` reads the effective ``BLP_TEMPLATE.md``
through :mod:`arqux.template_store` and extracts the ``<!-- BLP:N -->``
markers, returning ``{section_id: marker_text}``.

The parser discovers markers dynamically — it does NOT hardcode the
section IDs. This means it works with any future template that adds or
removes sections.

The template is resolved by the canonical store:

1. ``<project>/.arqux/templates/BLP_TEMPLATE.md`` (project override)
2. ``<workspace>/.arqux/templates/BLP_TEMPLATE.md`` (workspace override)
3. The packaged template shipped with arqux
   (``arqux/templates/BLP_TEMPLATE.md``)

No root -> packaged only (never ``Path.cwd()``). An arbitrary directory
holding a stray ``BLP_TEMPLATE.md`` is not a template source.
"""

from __future__ import annotations

import re
from pathlib import Path

from .. import template_store
from ..cortex_out import CortexOUT
from ..permissions import PermissionContext

TEMPLATE_NAME = "BLP_TEMPLATE.md"


def _root_from_args(path: str | None, root: str | Path | None) -> str | Path | None:
    return root if root is not None else path


def parse_blp_template(
    path: str | None = None,
    *,
    ctx: PermissionContext | None = None,
    root: str | Path | None = None,
) -> CortexOUT:
    """Parse the effective BLP_TEMPLATE.md and return its markers.

    Args:
        path: Root hint (project/workspace path) for resolving the template.
            With no ``path``/``root`` only the packaged template is used.
        ctx: Permission context.
        root: Explicit root hint (overrides ``path`` when both are given).

    Returns ``OUT-WORK`` with:

    - ``markers`` (dict[str, str]) — ``{"BLP:1": "<!-- BLP:1 -->", ...}``
    - ``inline_markers`` (dict[str, list[str]]) — inline ``_..._`` markers
      per section, e.g. ``{"1": ["_Evidencia 1_", "_Evidencia 2_"], ...}``
    - ``inline_marker_count`` (int) — total number of inline markers found
    - ``template_path`` (str) — path to the template file used
    - ``source`` (str) — effective source (project/workspace/packaged)
    - ``count`` (int) — number of section markers found
    """
    root_arg = _root_from_args(path, root)
    try:
        resolved = template_store.resolve("blp", root=root_arg)
    except template_store.TemplateStoreError as exc:
        return CortexOUT.error(
            f"template {TEMPLATE_NAME} not found: {exc.message}",
            code=exc.code,
            hint=(
                "Inspect with template.get(kind='blp') and preview workspace "
                "materialization with template.refresh(dry_run=true)."
            ),
            next_command=(
                f"template.get(kind='blp', path='{root_arg or '<project|workspace>'}')"
            ),
        )

    template_path = resolved.path
    text = resolved.content
    markers = _extract_markers(text)
    inline_markers = _extract_inline_markers_by_section(text)
    inline_count = sum(len(v) for v in inline_markers.values())

    return CortexOUT.work(
        f"parse_blp_template ok markers={len(markers)} inline_markers={inline_count} path={template_path}",
        markers=markers,
        inline_markers=inline_markers,
        inline_marker_count=inline_count,
        template_path=str(template_path),
        source=resolved.source,
        count=len(markers),
    )


def _resolve_template(
    path: str | None = None,
    *,
    root: str | Path | None = None,
) -> Path | None:
    """Resolve the effective BLP_TEMPLATE.md path through template_store.

    Canonical roots only: project/workspace ``.arqux/templates`` or the
    packaged templates directory. No arbitrary directory traversal.
    """
    root_arg = _root_from_args(path, root)
    try:
        return template_store.resolve("blp", root=root_arg).path
    except template_store.TemplateStoreError:
        return None


def _extract_markers(text: str) -> dict[str, str]:
    """Discover all ``<!-- BLP:N -->`` markers in the template text.

    Returns a dict mapping marker ID (e.g. ``"BLP:1"``) to the full
    marker text (e.g. ``"<!-- BLP:1 -->"``).

    Closing markers (``<!-- /BLP:N -->``) are NOT included — only
    opening markers.

    The IDs are discovered dynamically — no hardcoded list.
    """
    markers: dict[str, str] = {}
    # Match opening markers: <!-- BLP:N -->  or  <!-- BLP:N.M -->
    # The ID can contain letters, digits, dots, underscores.
    pattern = re.compile(r"<!--\s+(BLP:[\w.]+)\s+-->")
    for match in pattern.finditer(text):
        marker_id = match.group(1)
        # Skip closing markers (they start with /).
        # The regex above already excludes them because we require no '/'.
        # But double-check just in case.
        if marker_id.startswith("/"):
            continue
        if marker_id not in markers:
            markers[marker_id] = match.group(0)
    return markers


# Regex for inline markers: _text_ where text has at least 2 chars
_INLINE_MARKER_RE = re.compile(r"_(.+?)_")


def _extract_inline_markers_by_section(text: str) -> dict[str, list[str]]:
    """Extract inline ``_..._`` markers per section from the template text.

    For each section ``N``, returns a list of all ``_marker_`` strings
    found inside the ``<!-- BLP:N --> … <!-- /BLP:N -->`` block.

    Only markers whose inner text is at least 2 characters long and does
    not contain double-underscores (``__``) are included.
    """
    result: dict[str, list[str]] = {}
    # Find all section opening markers
    section_opener = re.compile(r"<!-- (BLP:\d+) -->")
    sections = list(section_opener.finditer(text))

    for i, opener in enumerate(sections):
        section_id = opener.group(1)  # e.g. "BLP:1"
        sec_num = section_id.replace("BLP:", "")  # e.g. "1"
        start = opener.end()

        # Find closing marker or next section boundary
        close_tag = f"<!-- /{section_id} -->"
        close_pos = text.find(close_tag, start)
        if close_pos == -1:
            # No closing marker — use up to next opener or end
            end = sections[i + 1].start() if i + 1 < len(sections) else len(text)
        else:
            end = close_pos

        section_text = text[start:end]

        # Find all inline markers in this section
        markers: list[str] = []
        for m in _INLINE_MARKER_RE.finditer(section_text):
            marker_text = m.group(0)  # e.g. "_Evidencia 1_"
            inner = m.group(1)
            # Skip too-short markers (_x_)
            if len(inner) < 2:
                continue
            # Skip double-underscore (likely emphasis)
            if "__" in inner:
                continue
            markers.append(marker_text)

        result[sec_num] = markers

    return result


def list_template_sections(
    path: str | None = None,
    *,
    ctx: PermissionContext | None = None,
) -> list[str]:
    """Return a sorted list of section IDs from the template.

    Convenience wrapper around ``parse_blp_template`` that returns just
    the IDs as a list.
    """
    result = parse_blp_template(path, ctx=ctx)
    if result.profile != "OUT-WORK":
        return []
    return sorted(result.fields.get("markers", {}).keys())
