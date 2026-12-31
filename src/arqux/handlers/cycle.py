"""
PATCH: src/arqux/handlers/cycle.py
==================================

This file REPLACES the existing cycle.py.
The obsolete `mature` handler was removed in BLP-003 — cycle state machine
simplified to draft → closed. Maturation is conversational, not a handler.

CHANGES vs original:
    1. `create_cycle()` now writes status="draft" explicitly (was implicit
       via template).
    2. `close_cycle()` unchanged except for also updating MANIFEST.md.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from ..concurrency import reentrant_file_lock
from ..core.timeutil import now_iso as _now_iso
from ..cortex.atomic import atomic_write_text

logger = logging.getLogger(__name__)

from .. import template_store
from ..constants import (
    BLUEPRINTS_DIR,
    CYCLE_CLOSED,
    CYCLE_OPEN,
    CYCLES_DIR,
    TASK_BLOCKED,
    TASK_CANCELLED,
    TASK_DONE,
    TASK_DRAFT,
    TASK_IN_PROGRESS,
    TASK_OPEN,
    TASK_REVIEW,
    TASKS_DIR,
)
from ..cortex_out import CortexOUT
from ..permissions import PermissionContext, enforce_ctx
from ..pulse import record_pulse
from ..state import (
    cycle_dir,
    find_workspace_root,
    find_write_project_root,
    next_cycle_id,
    write_cortex_pair,
)
from ..state import (
    parse_cortex_file as _parse_cortex_file,
)
from ..sync import reconcile_cycle, sync_brain
from .blueprint._synthesize_common import parse_content_sections

# --- Cycle states (BLP-003 simplification) --------------------------------
# Simplified to 2 states: draft (open/designing) and closed (finished).
# The "open" alias is kept for backward compatibility (mapped to closed).

CYCLE_DRAFT = "draft"

CYCLE_TRANSITIONS: dict[str, tuple[str, ...]] = {
    CYCLE_DRAFT: (CYCLE_CLOSED,),
    CYCLE_CLOSED: (),
    # Backward compat: "open" maps to closed.
    CYCLE_OPEN: (CYCLE_CLOSED,),
}


# ---------------------------------------------------------------------------
# Template-based marker system (BLP-001 / BLP-019)
# ---------------------------------------------------------------------------

MARKER_PATTERN = re.compile(r"(?<!\w)_([\w¿¡][\w\s\-/.,;:¿?!¡()]*?)_(?!\w)")

_CYCLE_TEMPLATE_FILE = "CYCLE_MANIFEST_TEMPLATE.md"


def parse_cycle_template(
    template_path: str | Path | None = None,
    *,
    root: str | Path | None = None,
) -> dict[int, list[str]]:
    """Parse CYCLE_MANIFEST_TEMPLATE.md and return markers by section.

    Returns ``{section_num: [marker_text, ...]}`` where each marker_text
    is the full placeholder string (e.g. ``"_Ítem 1_"``).

    The parser discovers markers dynamically — no hardcoded list.
    Uses ``<!-- CYCLE:N -->`` markers as canonical delimiters (like BLPs),
    with ``## §N:`` headers as fallback.

    Resolution goes through :mod:`arqux.template_store`:

    - ``root`` (project/workspace path) resolves the canonical override chain
      ``project > workspace > packaged``; without root only the packaged
      template is used (never ``Path.cwd()``).
    - An explicit ``template_path`` stays supported for compatibility: a
      missing path returns ``{}``; an existing file is accepted only when it
      is the canonical file name (security allowlist).
    """
    text = ""
    if template_path is not None:
        p = Path(template_path)
        if not p.exists() or not p.is_file():
            return {}
        if p.name != _CYCLE_TEMPLATE_FILE:
            return {}
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            return {}
    else:
        try:
            resolved = template_store.resolve("cycle_manifest", root=root)
        except template_store.TemplateStoreError:
            return {}
        text = resolved.content

    sections: dict[int, list[str]] = {}

    # Split body after frontmatter
    parts = text.split("---", 2)
    body = parts[2] if len(parts) >= 3 else text

    # Try CYCLE:N markers first (more precise)
    cycle_markers = list(re.finditer(r"<!--\s*CYCLE:(\d+)\s*-->(.*?)<!--\s*/CYCLE:\1\s*-->", body, re.DOTALL))

    if cycle_markers:
        # Use CYCLE:N markers as delimiters
        for m in cycle_markers:
            snum = int(m.group(1))
            section_text = m.group(2)
            markers = []
            for marker_m in MARKER_PATTERN.finditer(section_text):
                marker_text = f"_{marker_m.group(1)}_"
                if marker_text not in markers:
                    markers.append(marker_text)
            sections[snum] = markers
    else:
        # Fallback: split by ## §N: headers
        section_headers = list(re.finditer(r"^## §(\d+):", body, re.MULTILINE))
        for i, header in enumerate(section_headers):
            snum = int(header.group(1))
            start = header.end()
            end = section_headers[i + 1].start() if i + 1 < len(section_headers) else len(body)
            section_text = body[start:end]
            markers = []
            for m in MARKER_PATTERN.finditer(section_text):
                marker_text = f"_{m.group(1)}_"
                if marker_text not in markers:
                    markers.append(marker_text)
            sections[snum] = markers

    return sections


def _read_allowed_placeholders(mf_text: str) -> list[str]:
    """Read ``allowed_placeholders@`` from MANIFEST.md frontmatter.

    Returns a list of placeholder strings that should be ignored during
    maturity validation.
    """
    parts = mf_text.split("---", 2)
    if len(parts) < 2:
        return []
    fm_text = parts[1]
    m = re.search(r"allowed_placeholders@:\s*\[(.*?)\]", fm_text, re.DOTALL)
    if not m:
        return []
    raw = m.group(1)
    # Parse comma-separated quoted strings
    allowed: list[str] = []
    for item in re.findall(r'"([^"]*)"', raw):
        allowed.append(item)
    return allowed


def _find_template_markers_in_body(body: str, tmpl_markers: dict[int, list[str]]) -> list[str]:
    """Find markers from the template that remain in the manifest body.

    Returns a list of unmatched marker strings found in the body.
    """
    found: list[str] = []
    for _snum, markers in tmpl_markers.items():
        for marker in markers:
            if marker in body and marker not in found:
                found.append(marker)
    return found


def _replace_markers_in_section(
    manifest_text: str,
    section_num: int,
    markers: dict[str, str],
) -> str:
    """Replace specific markers in a section of the manifest.

    ``markers`` is a dict mapping the original marker (e.g. ``"_Ítem 1_"``)
    to its replacement value.

    Only replaces markers that exist in the template section.
    """
    marker = f"## §{section_num}:"
    # Find the section boundaries
    pattern = re.compile(
        rf"^{re.escape(marker)}.*?(?=^## §\d+:|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    section_match = pattern.search(manifest_text)
    if not section_match:
        logger.warning(
            "_replace_markers_in_section: section §%d (%s) not found in manifest — "
            "no replacement performed. markers=%s",
            section_num, marker, markers,
        )
        return manifest_text

    section_content = section_match.group(0)
    unmatched = []
    for orig_marker, replacement in markers.items():
        if orig_marker in section_content:
            section_content = section_content.replace(orig_marker, replacement)
        else:
            unmatched.append(orig_marker)

    if unmatched:
        logger.warning(
            "_replace_markers_in_section: %d marker(s) not found in section §%d: %s",
            len(unmatched), section_num, unmatched,
        )

    return pattern.sub(lambda _m: section_content, manifest_text, count=1)


def _has_known_markers(content_body: str, tmpl_markers: dict[int, list[str]]) -> bool:
    """Check if content_body contains any markers from the template."""
    for _snum, markers in tmpl_markers.items():
        for marker in markers:
            if marker in content_body:
                return True
    return False


# ---------------------------------------------------------------------------
# §3 objectives (T-025) — the cycle closes by objectives, not by last BLP.
# States are icon-based: [ ] pending · [x] fulfilled · [>] superseded · [-]
# abandoned; tokens carry evidence/motive/successor.
# ---------------------------------------------------------------------------

_OBJECTIVE_LINE_RE = re.compile(
    r"^\s*[-*+]\s+\[([ x>~-])\]\s*\*\*(CYC-OBJ-\d+):\*\*\s*(.*)$",
    re.MULTILINE,
)
_OBJECTIVE_STATUS = {" ": "pending", "x": "fulfilled", ">": "superseded", "-": "abandoned"}
_CUMPLIDO_RE = re.compile(r"\[cumplido(?::\s*([^\]]*))?\]", re.IGNORECASE)
_SOBRESEIDO_RE = re.compile(
    r"\[sobrese[ií]do\s+por\s+(CYC-OBJ-\d+)(?::\s*([^\]]*))?\]", re.IGNORECASE
)
_ABANDONADO_RE = re.compile(r"\[abandonado(?::\s*([^\]]*))?\]", re.IGNORECASE)


def _cycle_section_text(body: str, section_num: int) -> str:
    """Body of one manifest section (CYCLE markers first, header fallback)."""
    m = re.search(
        rf"<!--\s*CYCLE:{section_num}\s*-->(.*?)<!--\s*/CYCLE:{section_num}\s*-->",
        body, re.DOTALL,
    )
    if m:
        return m.group(1)
    h = re.search(
        rf"(?m)^##\s*§{section_num}:[^\n]*\n(.*?)(?=^##\s*§\d+:|\Z)", body, re.DOTALL
    )
    return h.group(1) if h else ""


def _parse_objectives(body: str) -> list[dict[str, str]]:
    """Parse §3 objectives with icon states (T-025).

    ``[ ]`` pending · ``[x]`` fulfilled · ``[>]`` superseded · ``[-]``
    abandoned. ``[~]`` is tolerated as pending. Tokens:
    ``[cumplido: evidence]``, ``[sobreseído por CYC-OBJ-M: motive]``,
    ``[abandonado: motive]``.
    """
    objectives: list[dict[str, str]] = []
    section = _cycle_section_text(body, 3)
    for m in _OBJECTIVE_LINE_RE.finditer(section):
        icon, obj_id, text = m.group(1), m.group(2), m.group(3).strip()
        status = _OBJECTIVE_STATUS.get(icon, "pending")
        reason = ""
        successor = ""
        if status == "fulfilled":
            tok = _CUMPLIDO_RE.search(text)
            reason = (tok.group(1) or "").strip() if tok else ""
        elif status == "superseded":
            tok = _SOBRESEIDO_RE.search(text)
            if tok:
                successor = tok.group(1)
                reason = (tok.group(2) or "").strip()
        elif status == "abandoned":
            tok = _ABANDONADO_RE.search(text)
            reason = (tok.group(1) or "").strip() if tok else ""
        clean = _ABANDONADO_RE.sub("", _SOBRESEIDO_RE.sub("", _CUMPLIDO_RE.sub("", text))).strip()
        objectives.append({
            "id": obj_id,
            "text": clean,
            "status": status,
            "reason": reason,
            "successor": successor,
        })
    return objectives


def _objectives_conformance(objectives: list[dict[str, str]]) -> list[str]:
    """Structural errors for the §3 objective set (T-025)."""
    errors: list[str] = []
    if not objectives:
        errors.append(
            "§3 declares no objectives — the cycle closes by objectives; "
            "declare at least one `- [ ] **CYC-OBJ-N:** <objective — success criterion>`"
        )
        return errors
    ids = [o["id"] for o in objectives]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        errors.append(f"duplicate objective id(s): {', '.join(dupes)}")
    known = set(ids)
    for o in objectives:
        if o["status"] == "superseded":
            if not o["successor"]:
                errors.append(
                    f"{o['id']} is superseded but does not name its successor — "
                    "`[sobreseído por CYC-OBJ-M: motive]`"
                )
            elif o["successor"] == o["id"]:
                errors.append(f"{o['id']} cannot supersede itself")
            elif o["successor"] not in known:
                errors.append(f"{o['id']} is superseded by unknown {o['successor']}")
            if not o["reason"]:
                errors.append(f"{o['id']} is superseded without a motive")
        if o["status"] == "abandoned" and not o["reason"]:
            errors.append(
                f"{o['id']} is abandoned without a motive — `[abandonado: motive]`"
            )
    return errors


def _manifest_body_has_placeholders(
    text: str,
    root: str | Path | None = None,
) -> list[str]:
    """Check if the manifest body contains template placeholders.

    Returns a list of matched placeholder full text (empty = clean).
    Uses dynamic markers from the effective template (``root`` resolves
    project/workspace overrides; no root => packaged only).
    """
    parts = text.split("---", 2)
    if len(parts) < 3:
        return []
    body = parts[2]

    # Get allowed placeholders from frontmatter
    allowed = _read_allowed_placeholders(text)

    # Find markers from the template that remain in the body
    tmpl_markers = parse_cycle_template(root=root)
    found = _find_template_markers_in_body(body, tmpl_markers)

    # Filter out allowed placeholders
    filtered = [m for m in found if m not in allowed]

    return filtered


def _lesson_section(brain_path: Path) -> str:
    """Section that already holds lessons, or the canonical $8."""
    try:
        from ..state import crud_list

        entries = crud_list(brain_path, sigil="LNG").get("entries", [])
    except Exception:  # noqa: BLE001
        return "$8"
    if not entries:
        return "$8"
    return entries[0].get("section") or "$8"


def _read_cycle_manifest(cdir: Path) -> dict[str, Any] | None:
    """Read the cycle's MANIFEST.md frontmatter."""
    mf = cdir / "MANIFEST.md"
    if not mf.exists():
        return None
    text = mf.read_text(encoding="utf-8")
    # Parse frontmatter (between --- markers).
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    fm_raw = parts[1].strip()
    fm: dict[str, Any] = {}
    for line in fm_raw.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        if line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        fm[key.strip()] = value
    return fm


def _write_cycle_manifest(cdir: Path, fm: dict[str, Any]) -> None:
    """Write the cycle's MANIFEST.md with updated frontmatter."""
    mf = cdir / "MANIFEST.md"
    text = mf.read_text(encoding="utf-8") if mf.exists() else ""
    parts = text.split("---", 2)
    body = parts[2] if len(parts) >= 3 else ""

    new_fm_lines = ["---"]
    for k, v in fm.items():
        if isinstance(v, str):
            new_fm_lines.append(f'{k}: "{v}"')
        elif isinstance(v, bool):
            new_fm_lines.append(f'{k}: {str(v).lower()}')
        else:
            new_fm_lines.append(f"{k}: {v}")
    new_fm_lines.append("---")

    new_text = "\n".join(new_fm_lines) + "\n" + body
    atomic_write_text(new_text, str(mf))


def create_cycle(
    name: str | None = None,
    description: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Open a new cycle in the active project.

    v0.4.0 change: cycle starts in status="draft". Already active on creation.
    """
    ctx = enforce_ctx(ctx, "cycle.create")
    root = _resolve_project_root(path)
    if root[0] is None:
        return CortexOUT.error(root[1], code="NOT_FOUND")
    root = root[0]

    cycle_id = next_cycle_id(root)
    cdir = cycle_dir(root, cycle_id)
    cdir.mkdir(parents=True, exist_ok=True)

    template_path = None
    try:
        template_res = template_store.resolve("cycle_manifest", root=root)
    except template_store.TemplateStoreError as exc:
        return CortexOUT.error(
            f"manifest template unavailable: {exc.message}",
            code=exc.code,
            hint=(
                "Inspect with template.get(kind='cycle_manifest') and preview "
                "workspace materialization with template.refresh(dry_run=true)."
            ),
            next_command=(
                f"template.get(kind='cycle_manifest', path='{root}')"
            ),
        )
    template_path = template_res.path

    if template_res and template_path and template_path.exists():
        raw = template_res.content
        raw = raw.replace('cycle_id: ""', f'cycle_id: "{cycle_id}"')
        raw = raw.replace('name: ""', f'name: "{name or cycle_id}"')
        raw = raw.replace('governor: ""', f'governor: "{ctx.effective_agent}"')
        raw = raw.replace('created_at: ""', f'created_at: "{_now_iso()}"')
        # v0.4.0: explicit draft status.
        raw = raw.replace('status: "open"', 'status: "draft"')
        atomic_write_text(raw, str(cdir / "MANIFEST.md"))

    fm = {
        "id": cycle_id,
        "name": name or cycle_id,
        "description": description or "",
        "status": CYCLE_DRAFT,
        "created": _now_iso(),
    }
    body = f"# CYCLE {cycle_id}\n\n{description or ''}\n"
    write_cortex_pair(cdir, "cycle", fm, body)

    sync_brain(root, "cycle.create", focus=f"Ciclo {cycle_id} iniciado", detail=f"cycle {cycle_id} created")

    reconcile_cycle(root, cycle_id)

    return CortexOUT.work(
        f"cycle.create ok id={cycle_id} status=draft",
        cycle_id=cycle_id,
        path=str(cdir),
        status=CYCLE_DRAFT,
        instruction=(
            f"Cycle {cycle_id} is in draft state. "
            "Use cycle.synthesize() to fill the manifest, then create blueprints with blueprint.create()."
        ),
    )


# mature_cycle() removed in BLP-003 — cycle state machine simplified to
# draft → closed. Maturation is conversational, not a handler.


def _cycle_status(cdir: Path) -> str:
    """Lifecycle status of a cycle directory; legacy cycles count as open."""
    manifest = _read_cycle_manifest(cdir)
    if not manifest:
        return CYCLE_OPEN
    return str(manifest.get("status") or CYCLE_OPEN).strip().lower()


def list_cycles(
    status: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """List cycles in the active project, optionally filtered by status.

    The filter was accepted and ignored: ``status=open`` and ``status=closed``
    returned the same list (issue 2026-10-28). A cycle is closed only when its
    manifest says so; draft and legacy cycles without a manifest are open.
    """
    root = _resolve_project_root(path)
    if root[0] is None:
        return CortexOUT.error(root[1], code="NOT_FOUND")
    root = root[0]

    cycles_base = root / CYCLES_DIR
    if not cycles_base.exists():
        return CortexOUT.work("no cycles yet", count=0)

    cycles: list[str] = []
    for cdir in sorted(cycles_base.iterdir()):
        if not cdir.is_dir():
            continue
        if status in ("open", "closed"):
            is_closed = _cycle_status(cdir) == CYCLE_CLOSED
            if is_closed != (status == "closed"):
                continue
        cycles.append(cdir.name)

    return CortexOUT.work(
        f"cycles={len(cycles)}",
        cycles=cycles,
        status=status or "all",
    )


def _cycle_sequence(name: str) -> int:
    """Numeric suffix of a cycle directory, so CYCLE-100 sorts after CYCLE-99."""
    match = re.search(r"(\d+)$", name)
    return int(match.group(1)) if match else -1


def current_cycle(path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    """Get all currently active cycles (non-closed).

    Returns ALL cycles whose status is NOT 'closed'.
    The list is sorted by name (highest number = most recent).

    For projects with legacy cycles (no MANIFEST.md), they are
    treated as open for backward compatibility.

    Returns:
        CortexOUT with:
        - open_cycles: list of all non-closed cycle IDs
        - count: number of open cycles
        - latest: the most recent cycle (highest ID)
    """
    root = _resolve_project_root(path)
    if root[0] is None:
        return CortexOUT.error(root[1], code="NOT_FOUND")
    root = root[0]

    cycles_base = root / CYCLES_DIR
    if not cycles_base.exists():
        return CortexOUT.error("no cycles", code="NOT_FOUND")

    open_cycles = []
    cycle_dirs = [p for p in cycles_base.iterdir() if p.is_dir()]
    for cdir in sorted(cycle_dirs, key=lambda p: _cycle_sequence(p.name), reverse=True):
        # Read manifest to verify cycle is not closed.
        fm = _read_cycle_manifest(cdir)
        if fm is None:
            # No manifest — treat as open for backward compat.
            open_cycles.append(cdir.name)
            continue
        status = fm.get("status", "")
        if status != CYCLE_CLOSED:
            open_cycles.append(cdir.name)

    # Reverse to get ascending order, so open_cycles[-1] is the most recent.
    open_cycles.reverse()

    if not open_cycles:
        return CortexOUT.work(
            "no open cycles",
            open_cycles=[],
            count=0,
            latest=None,
        )

    return CortexOUT.work(
        f"open_cycles={len(open_cycles)}",
        open_cycles=open_cycles,
        count=len(open_cycles),
        latest=open_cycles[-1],  # Most recent (highest ID)
    )


def _reject_with_placeholders(
    cdir: Path, cycle_id: str
) -> CortexOUT | None:
    """A cycle must be designed before it can be closed (BLP-003 / T-024).

    Applies in EVERY status: cycles become ``active`` as soon as a blueprint
    reaches ready/in_progress, so a draft-only gate was effectively bypassed
    for the cycles that actually close. Returns the error OUT when
    MANIFEST.md still carries template placeholders, ``None`` otherwise.
    """
    mf_path = cdir / "MANIFEST.md"
    if not mf_path.exists():
        return None

    mf_text = mf_path.read_text(encoding="utf-8")
    placeholders = _manifest_body_has_placeholders(mf_text, root=cdir)
    if placeholders:
        return CortexOUT.error(
            f"cycle {cycle_id} MANIFEST.md still has template placeholders. "
            f"Complete the conversational design first via "
            f"cycle.update(section=N, content=...). Found: {placeholders}",
            code="INVALID_STATE",
            remediation="cycle.update(cycle_id=..., section=N, content=...) per pending section",
            missing_step="manifest_placeholders",
            next_command="cycle.update(cycle_id=..., section=N, content=...)",
            manual_ref="handler.how_to(topic='ciclo')",
            template_ref="template.get(kind='cycle_manifest')",
        )
    return None


def _reject_with_failing_gates(
    cdir: Path, cycle_id: str
) -> CortexOUT | None:
    """Close requires a satisfied §9 quality contract (T-024).

    §9 must declare the exact gate table (``MANIFEST_GATE_KEYS`` rows) and
    every gate must be true. Prose instead of the table leaves every gate
    false — that is refused with the remediation, not silently closed.
    """
    mf_path = cdir / "MANIFEST.md"
    if not mf_path.exists():
        return None

    gates = _read_quality_gates_from_manifest(mf_path.read_text(encoding="utf-8"))
    if not gates:
        return CortexOUT.error(
            f"cycle {cycle_id} MANIFEST.md §9 does not declare the quality gate "
            "table. Write the exact table via cycle.update(section=9); prose "
            "leaves every gate false and close is refused.",
            code="INVALID_STATE",
            remediation="cycle.update(cycle_id=..., section=9, content=<gate table>)",
            missing_step="quality_gate_table",
            next_command="cycle.update(cycle_id=..., section=9, content=<gate table>)",
            manual_ref="handler.how_to(topic='ciclo')",
        )
    failing = sorted(k for k, v in gates.items() if not v)
    if failing:
        return CortexOUT.error(
            f"cycle {cycle_id} quality gates not satisfied: {', '.join(failing)}. "
            "Satisfy them and set ✅ in §9 before closing.",
            code="INVALID_STATE",
            failing_gates=failing,
            remediation="cycle.update(cycle_id=..., section=9, content=<table with ✅>)",
            missing_step="cycle_quality_gates",
            next_command="cycle.update(cycle_id=..., section=9, content=<table with ✅>)",
            manual_ref="handler.how_to(topic='ciclo')",
        )
    return None


def _reject_with_unresolved_objectives(
    cdir: Path, cycle_id: str
) -> tuple[CortexOUT | None, list[str], dict[str, Any]]:
    """The cycle closes by OBJECTIVES, not by last BLP (T-025).

    Hard errors: §3 without objectives, pending objectives, structurally
    broken states (duplicate id / missing successor / missing motive),
    blueprints without an objective (D3) and blueprints referencing an
    unknown objective. ``fulfilled`` with non-terminal blueprints is a
    WARNING only — sufficiency is a holistic judgement (D4).

    Returns ``(error_or_none, warnings, summary)``.
    """
    mf_path = cdir / "MANIFEST.md"
    summary: dict[str, Any] = {
        "objectives_total": 0,
        "objectives_resolved": 0,
        "unresolved_objectives": [],
        "undirected_blps": [],
    }
    warnings: list[str] = []
    if not mf_path.exists():
        return None, warnings, summary

    text = mf_path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    body = parts[2] if len(parts) >= 3 else text
    objectives = _parse_objectives(body)

    from ..sync_cycle_manifest import _scan_cycle_blueprints

    _, bp_rows = _scan_cycle_blueprints(cdir / BLUEPRINTS_DIR)
    known = {o["id"] for o in objectives}
    undirected = [r["id"] for r in bp_rows if not r.get("objective")]
    unknown_refs = [
        (r["id"], r["objective"])
        for r in bp_rows
        if r.get("objective") and r["objective"] not in known
    ]
    pending = [o["id"] for o in objectives if o["status"] == "pending"]
    summary.update({
        "objectives_total": len(objectives),
        "objectives_resolved": sum(1 for o in objectives if o["status"] != "pending"),
        "unresolved_objectives": pending,
        "undirected_blps": undirected,
    })

    errors = _objectives_conformance(objectives)
    if pending:
        errors.append(
            f"cycle {cycle_id} has unresolved objectives: {', '.join(pending)} — "
            "mark each one [x] fulfilled, [>] superseded or [-] abandoned in §3"
        )
    if undirected:
        errors.append(
            f"cycle {cycle_id} has blueprints with no objective: {', '.join(undirected)} — "
            "every blueprint in a cycle must declare its objective "
            "(blueprint.frontmatter.update(objective='CYC-OBJ-N'))"
        )
    for bp_id, ref in unknown_refs:
        errors.append(
            f"{bp_id} references unknown objective {ref} — declare it in §3 "
            "or fix the blueprint link"
        )
    for o in objectives:
        if o["status"] != "fulfilled":
            continue
        open_bps = [
            r["id"]
            for r in bp_rows
            if r.get("objective") == o["id"] and r.get("status") not in ("done", "cancelled")
        ]
        if open_bps:
            warnings.append(
                f"{o['id']} is fulfilled but its blueprints are not all done: "
                f"{', '.join(open_bps)} — holistic judgement: confirm the objective "
                "is truly met before closing"
            )

    if errors:
        return (
            CortexOUT.error("; ".join(errors), code="INVALID_STATE", errors=errors),
            warnings,
            summary,
        )
    return None, warnings, summary


def _close_preflight(cdir: Path, cycle_id: str) -> tuple[list[CortexOUT], list[str], dict[str, Any]]:
    """Run every close preflight and collect errors/warnings (T-024/T-025)."""
    errors: list[CortexOUT] = []
    warnings: list[str] = []
    for check in (_reject_with_placeholders, _reject_with_failing_gates):
        err = check(cdir, cycle_id)
        if err is not None:
            errors.append(err)
    objectives_error, objective_warnings, summary = _reject_with_unresolved_objectives(
        cdir, cycle_id
    )
    if objectives_error is not None:
        errors.append(objectives_error)
    warnings.extend(objective_warnings)
    return errors, warnings, summary


def _scan_tasks(
    tasks_dir: Path,
) -> tuple[list[str], list[str], list[str], list[Path]]:
    """Split the cycle's task files into (open, completed, failed, all files)."""
    open_tasks: list[str] = []
    completed: list[str] = []
    failed: list[str] = []
    task_list = sorted(tasks_dir.iterdir()) if tasks_dir.exists() else []

    for tfile in task_list:
        if tfile.suffix not in (".cortex",):
            continue
        try:
            tfm, _ = _parse_cortex_file(tfile)
            ts = tfm.get("status", "")
            tid = tfm.get("id", tfile.stem)
            if ts in (TASK_OPEN, TASK_DRAFT, TASK_IN_PROGRESS, TASK_REVIEW):
                open_tasks.append(tid)
            elif ts == TASK_DONE:
                completed.append(tid)
            elif ts in (TASK_BLOCKED, TASK_CANCELLED):
                failed.append(tid)
        except Exception:
            continue
    return open_tasks, completed, failed, task_list


def _build_lesson_entries(
    cycle_id: str, failed: list[str], completed: list[str]
) -> list[tuple[str, dict[str, str]]]:
    """Auto-generate the lessons a closed cycle leaves behind."""
    lesson_entries: list[tuple[str, dict[str, str]]] = []
    if failed:
        lesson_entries.append((
            f"{cycle_id.lower()}_blockers".replace("-", "_"),
            {
                "type": "process",
                "cause": f"{len(failed)} task(s) blocked in {cycle_id}",
                "lesson": "Identify blockers early to avoid cycle delays",
                "prevention": "Surface blockers in the cycle manifest before they age",
                "status": "current",
            },
        ))
    if completed:
        lesson_entries.append((
            f"{cycle_id.lower()}_completion".replace("-", "_"),
            {
                "type": "process",
                "cause": f"{len(completed)} task(s) completed in {cycle_id}",
                "lesson": "Completed tasks show effective cycle planning",
                "prevention": "Keep the completion criteria explicit in the manifest",
                "status": "current",
            },
        ))
    return lesson_entries


def _record_cycle_lessons(
    root: Path,
    cycle_id: str,
    summary: str | None,
    lesson_entries: list[tuple[str, dict[str, str]]],
    completed: list[str],
    failed: list[str],
    ctx: PermissionContext | None,
) -> None:
    """Persist the generated lessons and the cycle PULSE (best effort).

    CYCLE-12 / BLP-024: lessons are added entry by entry. Writing them as
    free-text lines and rebuilding the brain from the legacy sections
    model renamed them to a slug of their first words and destroyed the
    structured entries already in the file.
    """
    if not lesson_entries:
        return
    try:
        from ..state import crud_add

        project_dir = root.parent
        brain_path = project_dir / ".arqux" / "brain.cortex"
        section = _lesson_section(brain_path)
        for name, attrs in lesson_entries:
            crud_add(brain_path, section, "LNG", name, attrs,
                     create_section=True, force=True)
        record_pulse(
            project_dir, task_id="-", kind="cycle",
            agent=(ctx.effective_agent if ctx else "alfred"),
            payload=f"{cycle_id} closed: {summary or 'no summary'} "
                    f"({len(completed)} completed, {len(failed)} failed)",
            cycle=cycle_id,
        )
    except Exception:
        pass


def _run_learning_scan(root: Path) -> dict[str, Any]:
    """Run the learning scan for the closed cycle; degrade to a status."""
    learning_scan: dict[str, Any] = {
        "status": "not_run",
        "candidates": [],
    }
    try:
        from ..learning import list_candidates, scan_brain

        project_dir = root.parent
        scan = scan_brain(project_dir, verbose=True)
        if scan.get("engine") == "unavailable":
            learning_scan = {
                "status": "unavailable",
                "error": "learning engine unavailable",
                "candidates": [],
            }
        elif "error" in scan:
            learning_scan = {
                "status": "error",
                "error": scan["error"],
                "candidates": [],
            }
        else:
            _lc = list_candidates(root)
            candidates = scan.get("candidates", []) or ([] if isinstance(_lc, dict) else _lc)
            learning_scan = {
                "status": "ok",
                "total": scan.get("count", 0),
                "candidates": candidates,
            }
    except Exception as exc:  # noqa: BLE001
        learning_scan = {
            "status": "error",
            "error": str(exc),
            "candidates": [],
        }
    return learning_scan


def _write_close_documents(
    cdir: Path,
    cycle_id: str,
    summary: str | None,
    now: str,
    *,
    task_list: list[Path],
    open_tasks: list[str],
    completed: list[str],
    failed: list[str],
    lesson_entries: list[tuple[str, dict[str, str]]],
    learning_scan: dict[str, Any],
) -> str | None:
    """Write cycle.cortex, mark MANIFEST.md closed and seal the cycle.

    Returns the root ``seal_sha256`` (``None`` when sealing is unavailable).
    """
    fm = {
        "id": cycle_id,
        "status": CYCLE_CLOSED,
        "closed": now,
        "summary": summary or "",
        "tasks_total": len(task_list),
        "tasks_completed": len(completed),
        "tasks_failed": len(failed),
        "tasks_open": len(open_tasks),
        "lessons_generated": len(lesson_entries),
        "learning_scan": learning_scan["status"],
        "learning_candidates": len(learning_scan.get("candidates", [])),
    }
    body = (
        f"# CYCLE {cycle_id} (closed)\n\n"
        f"## Summary\n{summary or 'Cycle closed'}\n\n"
        f"## Metrics\n"
        f"- Tasks completed: {len(completed)}\n"
        f"- Tasks failed: {len(failed)}\n"
        f"- Tasks open on close: {len(open_tasks)}\n"
        f"- Lessons auto-generated: {len(lesson_entries)}\n"
        f"- Learning scan: {learning_scan['status']}\n"
        f"- Elevation candidates proposed: {len(learning_scan.get('candidates', []))}\n"
    )
    write_cortex_pair(cdir, "cycle", fm, body)

    manifest_fm = _read_cycle_manifest(cdir)
    if manifest_fm is not None:
        manifest_fm["status"] = CYCLE_CLOSED
        manifest_fm["closed_at"] = now
        _write_cycle_manifest(cdir, manifest_fm)

    # REQ-03: seal the cycle — every .cortex artifact gets a SHA-256
    # recomputed on disk; the root seal goes into the manifest and the
    # per-file hashes into seal.cortex (verified by cortex.verify).
    seal_sha256 = _seal_cycle(cdir)
    if seal_sha256 and manifest_fm is not None:
        manifest_fm["seal_sha256"] = seal_sha256
        _write_cycle_manifest(cdir, manifest_fm)
    return seal_sha256


def close_cycle(
    cycle_id: str,
    summary: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    dry_run: bool = False,
) -> CortexOUT:
    """Close a cycle with automatic lesson generation.

    T-025: the cycle closes by OBJECTIVES — every §3 objective must be
    terminal (fulfilled/superseded/abandoned) and every blueprint must
    declare its objective. ``dry_run=True`` returns the verdict without
    writing anything.
    """
    ctx = enforce_ctx(ctx, "cycle.close")
    root = _resolve_cycle_root(cycle_id, path)
    if root[0] is None:
        return CortexOUT.error(root[1], code="NOT_FOUND")
    root = root[0]

    cdir = cycle_dir(root, cycle_id)
    if not cdir.exists():
        return CortexOUT.error(f"cycle {cycle_id} not found", code="NOT_FOUND")

    # T-024/T-025: preflight in EVERY status — placeholders, §9 gates and
    # unresolved objectives block the close with the exact remediation.
    errors, warnings, objective_summary = _close_preflight(cdir, cycle_id)

    # Concurrent sessions (issue 2026-12-11): closing the cycle never closes
    # sessions; warn when any remain open.
    try:
        from ..session_identity import list_sessions

        open_ses = [
            s["session_id"] for s in list_sessions(root)
            if s.get("state") == "open"
        ]
        if open_ses:
            warnings = list(warnings) + [
                f"{len(open_ses)} open session(s) remain in this project: "
                + ", ".join(open_ses)
                + " — cycle close does not close sessions; close them explicitly."
            ]
    except Exception:
        pass

    if dry_run:
        return CortexOUT.work(
            f"cycle.close dry_run id={cycle_id} would_close={not errors}",
            cycle_id=cycle_id,
            dry_run=True,
            would_close=not errors,
            errors=[err.message for err in errors],
            warnings=warnings,
            **objective_summary,
        )

    if errors:
        first = errors[0]
        if len(errors) > 1:
            first.fields["other_errors"] = [err.message for err in errors[1:]]
        if warnings:
            first.fields["warnings"] = warnings
        return first

    tasks_dir = cdir / TASKS_DIR
    now = _now_iso()

    open_tasks, completed, failed, task_list = _scan_tasks(tasks_dir)

    if open_tasks and not summary:
        return CortexOUT.work(
            f"cycle {cycle_id} has {len(open_tasks)} open tasks: {', '.join(open_tasks)}. "
            f"Close or complete them first, or provide a summary to force close.",
            cycle_id=cycle_id,
            open_tasks=open_tasks,
            hint="Provide a summary to force-close with open tasks.",
        )

    lesson_entries = _build_lesson_entries(cycle_id, failed, completed)
    _record_cycle_lessons(
        root, cycle_id, summary, lesson_entries, completed, failed, ctx
    )

    learning_scan = _run_learning_scan(root)

    seal_sha256 = _write_close_documents(
        cdir, cycle_id, summary, now,
        task_list=task_list,
        open_tasks=open_tasks,
        completed=completed,
        failed=failed,
        lesson_entries=lesson_entries,
        learning_scan=learning_scan,
    )

    sync_brain(root, "cycle.close", focus="Ciclo cerrado", metrics={"cycles_closed": 1}, detail=f"cycle {cycle_id} closed")

    reconcile_cycle(root, cycle_id)

    return CortexOUT.work(
        f"cycle.close ok id={cycle_id} completed={len(completed)} "
        f"failed={len(failed)} lessons={len(lesson_entries)} "
        f"learning_scan={learning_scan['status']} "
        f"candidates={len(learning_scan.get('candidates', []))}",
        cycle_id=cycle_id,
        status=CYCLE_CLOSED,
        tasks_completed=len(completed),
        tasks_failed=len(failed),
        lessons_generated=len(lesson_entries),
        learning_scan=learning_scan["status"],
        learning_candidates=len(learning_scan.get("candidates", [])),
        seal_sha256=seal_sha256,
        warnings=warnings,
        **objective_summary,
    instruction="Review cortex.learn candidates; apply elevations only with Architect approval.",
        )


def _seal_cycle(cdir: Path) -> str | None:
    """Write ``seal.cortex`` for *cdir* and return its root ``seal_sha256``.

    Every ``.cortex`` artifact of the cycle (cycle.cortex + tasks/*.cortex)
    is hashed on disk; the seal is the SHA-256 over the sorted per-file
    hashes. ``cortex.verify`` recomputes the entries and reports
    ``ERR_HASH_MISMATCH`` on drift (REQ-03).
    """
    import hashlib

    artifacts = sorted(
        p for p in cdir.rglob("*.cortex") if p.name != "seal.cortex"
    )
    if not artifacts:
        return None

    entries: list[tuple[str, str, str]] = []
    for artifact in artifacts:
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        rel = artifact.relative_to(cdir).as_posix()
        entries.append((rel, digest, rel.replace("/", "_").replace(".", "_").replace("-", "_")))

    root_hash = hashlib.sha256(
        "".join(d for _, d, _ in entries).encode("utf-8")
    ).hexdigest()

    lines = [
        "$0",
        "$0:format{cortex:1.0, encoding:UTF-8}",
        "",
        "# -- $0: GLOSSARY --",
        "# SEL | seal   | attrs | H | Root seal of a closed cycle",
        "# HSH | hash   | attrs | M | Per-artifact SHA-256 record",
        'SEL:sel_contract{type:"attrs", weight:"H", focus:"seal_sha256", fields:"cycle:text|seal_sha256:text|artifacts:int", desc:"Cycle seal", open:true}',
        'HSH:hsh_contract{type:"attrs", weight:"M", focus:"file", fields:"file:text|sha256:text", desc:"Artifact hash", open:true}',
        "",
        "$1: SEAL",
        f"SEL:seal{{cycle:\"{cdir.name}\", seal_sha256:\"{root_hash}\", artifacts:{len(entries)}}}",
    ]
    for rel, digest, name in entries:
        lines.append(f'HSH:{name}{{file:"{rel}", sha256:"{digest}"}}')

    atomic_write_text("\n".join(lines) + "\n", str(cdir / "seal.cortex"))
    from ..integrity import record_governance_write

    record_governance_write(cdir / "seal.cortex")
    return root_hash



def _resolve_project_root(path: str | None = None) -> tuple[Path | None, str]:
    """Resolve project root from path or by scanning workspace projects.

    Returns (root, error_msg) where error_msg is empty-string on success.
    """
    root = find_write_project_root(start=path)
    if root is not None:
        return root, ""

    if path is not None:
        return None, "no project initialized"

    # Try known workspace locations
    for wdir in [Path.cwd(), Path.home() / "workspace", Path.home() / "proyectos"]:
        ws_root = find_workspace_root(start=str(wdir))
        if ws_root is None:
            continue
        # Use the first project with .arqux/brain.cortex
        for entry in sorted(ws_root.parent.iterdir()):
            if not entry.is_dir() or entry.name.startswith("."):
                continue
            pa = entry / ".arqux"
            if (pa / "brain.cortex").exists():
                return pa, ""
    return None, (
        "no project initialized. "
        "Provide 'path' or run session.context.set first."
    )


def _resolve_cycle_root(cycle_id: str, path: str | None = None) -> tuple[Path | None, str]:
    """Resolve project root from path or by scanning workspace for a cycle.

    Returns (root, error_msg) where error_msg is empty-string on success.
    """
    root = find_write_project_root(start=path)
    if root is not None:
        return root, ""

    # Fallback: scan workspace when path is not provided
    if path is not None:
        return None, "no project initialized"

    # Try known workspace locations
    for wdir in [Path.cwd(), Path.home() / "workspace", Path.home() / "proyectos"]:
        ws_root = find_workspace_root(start=str(wdir))
        if ws_root is None:
            continue
        # Check ws-level cycles first
        if (ws_root / "cycles" / cycle_id).is_dir():
            return ws_root.parent, ""
        # Search projects
        for entry in sorted(ws_root.parent.iterdir()):
            if not entry.is_dir() or entry.name.startswith("."):
                continue
            pa = entry / ".arqux"
            if not (pa / "brain.cortex").exists():
                continue
            if (pa / "cycles" / cycle_id).is_dir():
                return pa, ""
    return None, (
        f"cycle {cycle_id} not found in any workspace project. "
        "Provide 'path' or run session.context.set first."
    )


#: Machine-facing markdown contract per MANIFEST section (T-024). Returned as
#: ``next_section.format_contract`` so the agent writes the exact shape the
#: lifecycle reads (``_read_quality_gates_from_manifest``, ``close`` preflight,
#: placeholder detection) instead of paraphrasing the template prose. English
#: per AXM:agent_lang. Keep in sync with CYCLE_MANIFEST_TEMPLATE.md and
#: ``sync_cycle_manifest.MANIFEST_GATE_KEYS``.
_CYCLE_SECTION_FORMAT_CONTRACTS: dict[int, str] = {
    1: (
        "Purpose: prose stating why this cycle exists, with its evidence. "
        "Concrete and verifiable — this is what §9 `has_clear_purpose` checks."
    ),
    2: (
        "Scope: `**Dentro:**` bullet list followed by `**Fuera:**` bullet "
        "list — what the cycle covers and what it explicitly excludes."
    ),
    3: (
        "Objectives — the cycle closes by these: one checkbox per objective — "
        "`- [ ] **CYC-OBJ-N:** <objective — success criterion>`. Terminal states: "
        "`[x]` fulfilled (`[cumplido: evidence]`), `[>]` superseded "
        "(`[sobreseído por CYC-OBJ-M: motive]`), `[-]` abandoned "
        "(`[abandonado: motive]`). cycle.close refuses while any objective is "
        "pending; every blueprint declares exactly one objective "
        "(`objective: CYC-OBJ-N`)."
    ),
    4: (
        "Guidelines: numbered list `1.` `2.` — non-negotiable operating rules "
        "for every blueprint in this cycle."
    ),
    5: (
        "Control points: bullet list `- CP-NN: <checkpoint — evidence>` — the "
        "gates where progress is verified."
    ),
    6: (
        "Auto-derived: the blueprint index is regenerated by reconcile from "
        "the cycle's blueprints. Do not write this section."
    ),
    7: (
        "Auto-derived: state and metrics are regenerated by reconcile. "
        "Do not write this section."
    ),
    8: (
        "Cycle rules: prose or bullet list — the operating rules that apply "
        "to every blueprint (definition of done, review gates)."
    ),
    9: (
        "Quality contract: markdown table `| Compuerta | Estado |` with EXACTLY "
        "these rows — `| has_clear_purpose | ✅ |`, "
        "`| has_explicit_scope | ✅ |`, "
        "`| has_measurable_objectives | ✅ |`, "
        "`| has_operational_guidelines | ✅ |`, "
        "`| has_control_points | ✅ |`, `| aligns_with_project | ✅ |`. "
        "Set ☐→✅ only when truly satisfied; prose instead of the table "
        "leaves every gate false and blocks cycle.close."
    ),
}

_GENERIC_CYCLE_FORMAT_CONTRACT = (
    "Follow the template skeleton for this section exactly — preserve bullet "
    "and table structure; replace every `_..._` marker with real content."
)


def _cycle_format_contract(section_num: int) -> str:
    """Return the markdown contract the lifecycle requires for *section_num*."""
    return _CYCLE_SECTION_FORMAT_CONTRACTS.get(section_num, _GENERIC_CYCLE_FORMAT_CONTRACT)


def _cycle_template_section(root: Path, section_num: int) -> str:
    """Body of one section from the effective CYCLE_MANIFEST_TEMPLATE.md."""
    try:
        resolved = template_store.resolve("cycle_manifest", root=root)
    except template_store.TemplateStoreError:
        return ""
    text = resolved.content
    m = re.search(
        rf"^## §{section_num}:[^\n]*\n(.*?)(?=^## §\d+:|\Z)",
        text, re.MULTILINE | re.DOTALL,
    )
    if not m:
        return ""
    # The template carries its own CYCLE markers; strip them so an agent
    # copying the skeleton into cycle.update() content never trips the
    # "markers are owned by the manifest" guard.
    cleaned = re.sub(r"<!--\s*/?\s*CYCLE:\d+\s*-->[ \t]*\n?", "", m.group(1))
    return cleaned.strip()


def synthesize_cycle(
    cycle_id: str,
    content: str | None = None,
    *,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Populate a cycle MANIFEST.md from CORTEX content (§1-§9).

    Two modes (auto-detected per section):

    1. **Marker replacement** — Content body contains known template
       markers (``_marker_``). Each marker in the content is matched to
       the template, and the *following text* (after ``→``) replaces the
       original marker in the manifest.

       Example::

           $4:{_Ítem 1_→Refinar pipeline de gobernanza}

       This replaces only ``_Ítem 1_`` in §4 with
       ``Refinar pipeline de gobernanza``, leaving the rest of §4 intact.

    2. **Section replacement** (backward compat) — Content body has NO
       template markers. The entire section block ``## §N:...`` is
       replaced by the provided content.

       Example::

           $4:{Contenido completamente nuevo para §4}

    Parses CYCLE_MANIFEST_TEMPLATE.md dynamically — no hardcoded
    structure knowledge.
    """
    root = _resolve_cycle_root(cycle_id, path)
    if root[0] is None:
        return CortexOUT.error(root[1], code="NOT_FOUND")
    root = root[0]
    cdir = cycle_dir(root, cycle_id)
    if not cdir.exists():
        return CortexOUT.error(f"cycle {cycle_id} not found", code="NOT_FOUND")
    mf = cdir / "MANIFEST.md"
    if not mf.exists():
        return CortexOUT.error("MANIFEST.md not found", code="NOT_FOUND")
    text = mf.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) < 3:
        return CortexOUT.error("invalid MANIFEST.md format", code="INVALID_STATE")
    body = parts[2]

    # Parse template markers once for marker-based replacement
    tmpl_markers = parse_cycle_template(root=root)

    if not content or not str(content).strip():
        section_info = []
        for snum in range(1, 10):
            markers = tmpl_markers.get(snum, [])
            remaining = [m for m in markers if m in body]
            auto = snum in (6, 7)
            gate = snum == 9
            section_info.append({
                "section": f"${snum}",
                "pending_markers": remaining,
                "pending": bool(remaining),
                "auto_populated": auto,
                "quality_gate": gate,
            })
        pending = [s["section"] for s in section_info if s["pending"] and not s["auto_populated"]]
        # T-024: §9 stays actionable until the gate table is declared AND
        # every gate is ✅ — prose or ☐ rows keep it as the next section.
        gate_values = _read_quality_gates_from_manifest(body)
        gates_ready = bool(gate_values) and all(gate_values.values())
        next_id = next(
            (s["section"] for s in section_info if s["pending"] and not s["auto_populated"]),
            None,
        )
        if next_id is None and not gates_ready:
            next_id = "$9"
        next_section = None
        if next_id is not None:
            snum = int(next_id.lstrip("$"))
            next_section = {
                "section_id": next_id,
                "template": _cycle_template_section(root, snum),
                "pending_markers": next(
                    (s["pending_markers"] for s in section_info if s["section"] == next_id), []
                ),
                "format_contract": _cycle_format_contract(snum),
            }
        sections_pending = {
            s["section"]: s["pending_markers"] for s in section_info if s["pending"]
        }
        return CortexOUT.work(
            f"cycle.synthesize guide id={cycle_id} pending={len(pending)}",
            cycle_id=cycle_id,
            mode="guide",
            next_section=next_section,
            sections=section_info,
            sections_pending=sections_pending,
            pending_sections=pending,
            format="$N:{content}",
            hint=(
                "Write ONE section per call via cycle.update(section=N, content=...). "
                "$6/$7 are auto-populated by reconcile; §9 carries the quality gates."
            ),
        )

    warnings: list[str] = []
    if content is not None and str(content).strip():
        warnings.append(
            "CONTENT_DEPRECATED: bulk $1..$9 content still writes for compatibility; "
            "the sanctioned path is cycle.update(section=N) per section "
            "(guide mode returns next_section + format_contract)."
        )
    sections = parse_content_sections(content)
    if not sections:
        from .blueprint._synthesize_common import no_sections_hint
        return CortexOUT.error(
            f"no sections parsed from content — {no_sections_hint(content)}",
            code="INVALID_ARGS",
        )
    valid_ids = {str(i) for i in range(1, 10)}
    unknown = [sid for sid in sections if sid not in valid_ids]
    if unknown:
        return CortexOUT.error(
            f"unknown section id(s): {sorted(unknown)}; valid ids are $1..$9",
            code="INVALID_ARGS",
            unknown_sections=sorted(unknown),
            valid_sections=[f"${i}" for i in range(1, 10)],
        )
    try:
        sections_written = _apply_bulk_sections(mf, sections, tmpl_markers)
    except ValueError as exc:
        return CortexOUT.error(str(exc), code="INVALID_STATE")

    reconcile_cycle(root, cycle_id)

    return CortexOUT.work(
        f"cycle.synthesize ok id={cycle_id} sections={len(sections_written)}",
        cycle_id=cycle_id,
        sections_written=sections_written,
        path=str(mf),
        warnings=warnings,
    )


def _apply_bulk_sections(
    mf: Path, sections: dict[str, str], tmpl_markers: dict[int, list[str]]
) -> list[str]:
    """Bulk ``$N:{...}`` write — deprecated path, kept for compatibility (T-024).

    Holds the manifest lock and re-reads inside it so a bulk write never
    clobbers a concurrent ``cycle.update``; the write itself is atomic.
    """
    # BLP-006: the deprecated bulk path is still a governed write — gate
    # every section body before the lock+replace.
    from ..core.policy_engine import evaluate_write_hooks

    for sid, section_body in sections.items():
        violations = evaluate_write_hooks(mf, "cycle.synthesize", section_body, when="pre")
        if violations:
            raise ValueError(
                f"Policy hook blocked the bulk write (§{sid}): " + "; ".join(violations)
            )

    with reentrant_file_lock(mf.with_name(mf.name + ".lock")):
        text = mf.read_text(encoding="utf-8")
        parts = text.split("---", 2)
        if len(parts) < 3:
            raise ValueError("invalid MANIFEST.md format")
        fm_text, body = parts[1], parts[2]
        sections_written: list[str] = []
        for sid, section_body in sections.items():
            try:
                snum = int(sid)
                if snum < 1 or snum > 9:
                    continue
            except ValueError:
                continue

            # Check if content contains known markers → marker-level replacement
            known_markers = tmpl_markers.get(snum, [])
            marker_map: dict[str, str] = {}
            for marker in known_markers:
                if marker in section_body:
                    # Extract value after "→" or after the marker itself
                    after_marker = section_body.split(marker, 1)[1].strip()
                    # Remove leading → or : if present
                    if after_marker.startswith("→") or after_marker.startswith(":"):
                        after_marker = after_marker[1:].strip()
                    # If there's a quoted value, extract it
                    if after_marker and after_marker[0] in ('"', "'"):
                        end_quote = after_marker.find(after_marker[0], 1)
                        if end_quote > 1:
                            after_marker = after_marker[1:end_quote]
                    marker_map[marker] = after_marker

            if marker_map:
                # Marker-level replacement: replace each marker in the manifest
                body = _replace_markers_in_section(body, snum, marker_map)
                sections_written.append(f"{sid}(markers)")
            else:
                # No known markers — replace entire section (backward compat)
                body = _replace_manifest_section(body, snum, section_body.strip())
                sections_written.append(sid)

        atomic_write_text(f"---{fm_text}---\n{body}", str(mf))
        return sections_written


def _replace_manifest_section(manifest_text: str, section_num: int, new_content: str) -> str:
    """Replace a section (SN) in manifest text. Returns original if section not found.
    Preserves CYCLE:N comment markers if present.
    """
    # Try to find CYCLE:N markers first (more precise)
    cycle_pat = re.compile(
        rf"(<!--\s*CYCLE:{section_num}\s*-->).*?(<!--\s*/CYCLE:{section_num}\s*-->)",
        re.DOTALL,
    )
    cycle_match = cycle_pat.search(manifest_text)
    if cycle_match:
        open_tag = cycle_match.group(1)
        close_tag = cycle_match.group(2)
        replacement = f"{open_tag}\n{new_content}\n{close_tag}"
        return cycle_pat.sub(lambda _m: replacement, manifest_text, count=1)

    # Fallback: split by ## §N: headers (backward compat). Preserve the
    # existing header line — including its title — instead of rewriting it:
    # hardcoding "## §N:" stripped titles such as "## §6: Blueprints (Índice)".
    pattern = re.compile(
        rf"^(## §{section_num}:[^\n]*\n)(?:.*?)(?=^## §\d+:|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(manifest_text)
    if match:
        header = match.group(1)
        return pattern.sub(
            lambda _m: f"{header}\n{new_content.strip()}\n", manifest_text, count=1
        )
    return manifest_text


def update_cycle_section(
    cycle_id: str,
    section: int | str,
    content: str,
    *,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Write ONE MANIFEST.md section deterministically (T-024, BLP parity).

    Replaces the section body inside its ``<!-- CYCLE:N -->`` markers (or
    under its ``## §N:`` header) with guard rails: marker literals and
    section headers are refused in the content, marker parity/balance is
    re-checked after the replace, and the whole read-modify-write runs under
    the manifest lock with an atomic persist.
    """
    ctx = enforce_ctx(ctx, "cycle.update")
    root = _resolve_cycle_root(cycle_id, path)
    if root[0] is None:
        return CortexOUT.error(root[1], code="NOT_FOUND")
    root = root[0]
    cdir = cycle_dir(root, cycle_id)
    if not cdir.exists():
        return CortexOUT.error(f"cycle {cycle_id} not found", code="NOT_FOUND")
    mf = cdir / "MANIFEST.md"
    if not mf.exists():
        return CortexOUT.error("MANIFEST.md not found", code="NOT_FOUND")

    from ..timelog_capture import require_open_cycle

    rejection = require_open_cycle(root, cycle_id, action="cycle.update")
    if rejection:
        return CortexOUT.error(
            rejection["message"], code=rejection["code"],
            remediation=rejection.get("remediation"),
        )

    sec = str(section).lstrip("§$").strip()
    if not sec.isdigit() or not 1 <= int(sec) <= 9:
        return CortexOUT.error(
            f"invalid section {section!r}; valid sections are 1..9", code="INVALID_ARGS"
        )
    snum = int(sec)
    body_text = str(content or "").strip()
    if not body_text:
        return CortexOUT.error("content is required", code="INVALID_ARGS")
    if re.search(r"<!--\s*/?\s*CYCLE:\d+\s*-->", body_text):
        return CortexOUT.error(
            "content must not contain CYCLE marker literals — markers are owned by the manifest",
            code="VALIDATION",
        )
    if re.search(r"(?m)^##\s*§\d+", body_text):
        return CortexOUT.error(
            "content must not contain section headers (## §N:) — write the section body only",
            code="VALIDATION",
        )
    if snum == 3:
        # T-025: §3 is the objective contract — validate its structure here,
        # not at close time, so the write that introduces the defect fails.
        objective_errors = _objectives_conformance(
            _parse_objectives(f"<!-- CYCLE:3 -->\n{body_text}\n<!-- /CYCLE:3 -->")
        )
        if objective_errors:
            return CortexOUT.error(
                "§3 objective conformance failed: " + "; ".join(objective_errors),
                code="VALIDATION",
                errors=objective_errors,
            )

    # BLP-006: policy gate on the section body being written.
    from ..core.policy_engine import evaluate_write_hooks

    violations = evaluate_write_hooks(mf, "cycle.update", body_text, when="pre")
    if violations:
        return CortexOUT.error(
            f"Policy hook blocked the write ({len(violations)} violation(s)).",
            code="POLICY_BLOCK",
            diagnostics=violations,
        )

    with reentrant_file_lock(mf.with_name(mf.name + ".lock")):
        text = mf.read_text(encoding="utf-8")
        parts = text.split("---", 2)
        if len(parts) < 3:
            return CortexOUT.error("invalid MANIFEST.md format", code="INVALID_STATE")
        fm_text, body = parts[1], parts[2]
        has_marker = re.search(rf"<!--\s*CYCLE:{snum}\s*-->", body)
        has_header = re.search(rf"(?m)^##\s*§{snum}:", body)
        if not has_marker and not has_header:
            return CortexOUT.error(
                f"section §{snum} not found in MANIFEST.md", code="NOT_FOUND"
            )
        ids_before = sorted(set(re.findall(r"<!--\s*CYCLE:(\d+)\s*-->", body)))
        opens_before = len(re.findall(r"<!--\s*CYCLE:\d+\s*-->", body))
        new_body = _replace_manifest_section(body, snum, body_text)
        ids_after = sorted(set(re.findall(r"<!--\s*CYCLE:(\d+)\s*-->", new_body)))
        opens_after = len(re.findall(r"<!--\s*CYCLE:\d+\s*-->", new_body))
        closes_after = len(re.findall(r"<!--\s*/CYCLE:\d+\s*-->", new_body))
        if (
            ids_after != ids_before
            or opens_after != opens_before
            or opens_after != closes_after
        ):
            return CortexOUT.error(
                "refusing to write: CYCLE markers changed or unbalanced after the update",
                code="VALIDATION",
                markers_before=ids_before,
                markers_after=ids_after,
            )
        atomic_write_text(f"---{fm_text}---\n{new_body}", str(mf))

    reconcile_cycle(root, cycle_id)

    return CortexOUT.work(
        f"cycle.update ok id={cycle_id} section={snum}",
        cycle_id=cycle_id,
        section=str(snum),
        path=str(mf),
        bytes_written=len(body_text.encode("utf-8")),
        markers_ok=True,
    )


def read_cycle(
    cycle_id: str,
    *,
    path: str | None = None,
    lint: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read a cycle's MANIFEST.md (frontmatter + body + sections) — read-only."""
    root = _resolve_cycle_root(cycle_id, path)
    if root[0] is None:
        return CortexOUT.error(root[1], code="NOT_FOUND")
    root = root[0]
    cdir = cycle_dir(root, cycle_id)
    if not cdir.exists():
        return CortexOUT.error(f"cycle {cycle_id} not found", code="NOT_FOUND")
    mf = cdir / "MANIFEST.md"
    if not mf.exists():
        return CortexOUT.error("MANIFEST.md not found", code="NOT_FOUND")

    text = mf.read_text(encoding="utf-8")
    frontmatter = _read_cycle_manifest(cdir) or {}
    parts = text.split("---", 2)
    body = parts[2].lstrip("\n") if len(parts) >= 3 else text
    sections: dict[str, str] = {}
    for snum in range(1, 10):
        m = re.search(
            rf"<!--\s*CYCLE:{snum}\s*-->(.*?)<!--\s*/CYCLE:{snum}\s*-->",
            body, re.DOTALL,
        )
        if m:
            sections[str(snum)] = m.group(1).strip()
            continue
        h = re.search(
            rf"(?m)^##\s*§{snum}:[^\n]*\n(.*?)(?=^##\s*§\d+:|\Z)", body, re.DOTALL
        )
        if h:
            sections[str(snum)] = h.group(1).strip()
    markers_ok = len(re.findall(r"<!--\s*CYCLE:\d+\s*-->", body)) == len(
        re.findall(r"<!--\s*/CYCLE:\d+\s*-->", body)
    )

    # T-025: objectives with their blueprints — the closure contract.
    objectives = _parse_objectives(body)
    from ..sync_cycle_manifest import _scan_cycle_blueprints

    _, bp_rows = _scan_cycle_blueprints(cdir / BLUEPRINTS_DIR)
    by_objective: dict[str, list[dict[str, str]]] = {}
    for row in bp_rows:
        ref = row.get("objective") or ""
        if ref:
            by_objective.setdefault(ref, []).append(
                {"id": row["id"], "status": row["status"]}
            )
    for objective in objectives:
        objective["blps"] = by_objective.get(objective["id"], [])

    lint_data = None
    if lint:
        from .blueprint._lint import cycle_lint

        lint_data = cycle_lint(cdir, mf)

    fields: dict[str, Any] = {
        "cycle_id": cycle_id,
        "status": str(frontmatter.get("status", "")),
        "frontmatter": frontmatter,
        "body": body,
        "sections": sections,
        "markers_ok": markers_ok,
        "objectives": objectives,
        "blueprints": [
            {"id": r["id"], "status": r["status"], "objective": r.get("objective", "")}
            for r in bp_rows
        ],
        "undirected_blps": [r["id"] for r in bp_rows if not r.get("objective")],
        "path": str(mf),
    }
    if lint_data is not None:
        fields["lint"] = lint_data
    return CortexOUT.work(f"cycle.read ok id={cycle_id}", **fields)


def _read_quality_gates_from_manifest(manifest_text: str) -> dict[str, bool]:
    """Extract quality gates from MANIFEST.md body. Reads §9 table.

    Only rows whose second cell is a gate value (✅/☐/true/false) count —
    the ``| Compuerta | Estado |`` header and any prose rows are skipped
    instead of becoming fake gates (T-024).
    """
    gates: dict[str, bool] = {}
    m = re.search(r"## §9:.*?\n((?:\|.*?\n)+)", manifest_text, re.DOTALL)
    if not m:
        return gates
    table = m.group(1)
    truthy = ("✅", "true", "☑", "☒")
    falsey = ("☐", "false")
    for line in table.strip().splitlines():
        line = line.strip()
        if not line.startswith("|") or "---" in line:
            continue
        cells = [c.strip() for c in line.split("|")[1:-1]]
        if len(cells) >= 2:
            name = cells[0].strip()
            val = cells[1].strip().lower()
            if val not in truthy + falsey:
                continue
            gates[name] = val in truthy
    return gates


def reopen_cycle(
    cycle_id: str,
    *,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Reopen a closed cycle so its manifest can be amended (BLP-006).

    ``cycle.close`` was terminal and there was no way back: a premature close
    could only be undone out-of-band. This is the sanctioned reversal — it
    reopens only a cycle that is actually ``closed`` and clears ``closed_at``.
    """
    ctx = enforce_ctx(ctx, "cycle.reopen")
    root = _resolve_cycle_root(cycle_id, path)
    if root[0] is None:
        return CortexOUT.error(root[1], code="NOT_FOUND")
    root = root[0]
    cdir = cycle_dir(root, cycle_id)
    if not cdir.exists():
        return CortexOUT.error(f"cycle {cycle_id} not found", code="NOT_FOUND")

    fm = _read_cycle_manifest(cdir)
    if fm is None:
        return CortexOUT.error("MANIFEST.md not found", code="NOT_FOUND")
    if fm.get("status") != CYCLE_CLOSED:
        return CortexOUT.error(
            f"cycle {cycle_id} is not closed (status={fm.get('status')!r})",
            code="INVALID_STATE",
        )

    fm["status"] = CYCLE_OPEN
    fm.pop("closed_at", None)
    _write_cycle_manifest(cdir, fm)
    reconcile_cycle(root, cycle_id)
    return CortexOUT.work(
        f"cycle.reopen ok id={cycle_id}", cycle_id=cycle_id, status=CYCLE_OPEN
    )


handler_schemas = [
    {"name": "cycle.create", "fn": create_cycle, "description": "Open a new cycle in the active project.", "input_schema": {"type": "object", "properties": {"name": {"type": "string"}, "description": {"type": "string"}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}}},
    {"name": "cycle.list", "fn": list_cycles, "description": "List cycles in the active project.", "input_schema": {"type": "object", "properties": {"status": {"type": "string", "enum": ["open", "closed"]}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}}},
    {"name": "cycle.current", "fn": current_cycle, "description": "Get the currently active cycle.", "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}}},
    {"name": "cycle.close", "fn": close_cycle, "description": "Close a cycle. The cycle closes by OBJECTIVES (T-025): every §3 objective must be terminal ([x] fulfilled / [>] superseded / [-] abandoned) and every blueprint must declare its objective; placeholders and unsatisfied §9 gates also block. dry_run=true returns the verdict without writing.", "input_schema": {"type": "object", "properties": {"cycle_id": {"type": "string"}, "summary": {"type": "string"}, "dry_run": {"type": "boolean", "default": False, "description": "Return the preflight verdict (would_close, errors, warnings) without writing."}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}, "required": ["cycle_id"]}},
    {"name": "cycle.reopen", "fn": reopen_cycle, "description": "Reopen a closed cycle so its manifest can be amended.", "input_schema": {"type": "object", "properties": {"cycle_id": {"type": "string"}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}, "required": ["cycle_id"]}},
    {"name": "cycle.synthesize", "fn": synthesize_cycle, "description": "GUIDE MODE: returns next_section (section_id, template, pending_markers, format_contract — the exact markdown shape the lifecycle requires) plus sections_pending; $6/$7 are auto-populated by reconcile and §9 carries the quality gates. Write ONE section per call via cycle.update(section=N). Bulk $1..$9 content still writes for compatibility but is DEPRECATED (CONTENT_DEPRECATED).", "input_schema": {"type": "object", "properties": {"cycle_id": {"type": "string"}, "content": {"type": "string", "description": "Deprecated bulk $N:{...} sections. Prefer cycle.update(section=N) per section."}, "path": {"type": "string"}}, "required": ["cycle_id"]}},
    {"name": "cycle.update", "fn": update_cycle_section, "description": "Write ONE MANIFEST.md section deterministically (BLP parity): replaces the body inside its <!-- CYCLE:N --> markers (or under its ## §N: header), refuses marker literals/section headers in the content, re-checks marker parity/balance, and persists atomically under the manifest lock. Content is the section BODY only.", "input_schema": {"type": "object", "properties": {"cycle_id": {"type": "string"}, "section": {"type": "integer", "description": "Section number 1..9 (accepts '§N'/'$N')."}, "content": {"type": "string", "description": "Section body (no ## §N: header, no CYCLE markers)."}, "path": {"type": "string"}}, "required": ["cycle_id", "section", "content"]}},
    {"name": "cycle.read", "fn": read_cycle, "description": "Read a cycle's MANIFEST.md: frontmatter, body, per-section content and marker balance — read-only. lint=true adds sections/markers/placeholders/gates/blueprint counts in one call.", "input_schema": {"type": "object", "properties": {"cycle_id": {"type": "string"}, "lint": {"type": "boolean", "default": False, "description": "Add the one-call structural lint (read-only)."}, "path": {"type": "string"}}, "required": ["cycle_id"]}},
]

