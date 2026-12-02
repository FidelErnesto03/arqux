"""blueprint.synthesize handler — guided sequencer for BLP creation.

GUIDE MODE:
  1. Create or find the BLP in the active cycle
  2. Scan the body with ``Sequencer("BLP").scan()``
  3. Return the first pending section (lowest ID with unfilled markers)
  4. Agent writes directly via ``blueprint.update()``

NOTE (T-020 doc fix): synthesize DOES write when the BLP does not exist —
``_find_or_create_blueprint`` creates ``cycles/<cycle>/blueprints/`` and
persists the template body to ``<bp_id>.md`` (see ``created`` in the
return). Existing BLPs are only scanned (no write). Agents write section
content via ``blueprint.update()``.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

from ...blueprint.template import parse_blp_template
from ...constants import BLUEPRINTS_DIR, CYCLES_DIR
from ...core.timeutil import now_iso as _now_iso
from ...cortex_out import OUT_ERROR, CortexOUT
from ...permissions import PermissionContext
from ...pulse import record_pulse
from ...state import find_write_project_root


def _set_frontmatter_line(text: str, key: str, value: str) -> str:
    """Set a frontmatter scalar by string replace, inserting it if absent.

    Uses a lambda replacement so backslashes in *value* stay literal
    (BLP-003 H-F8) and inserts the key when the template lacks it (H-F9).
    """
    pattern = rf"(?m)^{re.escape(key)}:.*$"
    line = f'{key}: "{value}"'
    if re.search(pattern, text):
        return re.sub(pattern, lambda _m: line, text, count=1)
    newline = text.find("\n")
    if text.startswith("---") and newline != -1:
        return text[: newline + 1] + line + "\n" + text[newline + 1 :]
    return text


# ---------------------------------------------------------------------------
# synthesize
# ---------------------------------------------------------------------------


def synthesize_blueprint(
    bp_id: str,
    content: str | None = None,
    *,
    cycle: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Write a Blueprint's content sections via guided orchestration.

    Args:
        bp_id: Blueprint ID (e.g. ``"BLP-007"``). Created if not exists.
        content: CORTEX content payload. Per-section form:
            ``$1:{full section body}``.
            Omit for GUIDE MODE.
        path: Starting path for resolving the project root.
        ctx: Permission context.

    Returns ``OUT-WORK`` with:
        - ``blueprint_id`` (str)
        - ``path`` (str) — path to the written BLP file
        - ``sections_written`` (list[str])
        - ``next_section`` (dict | None) — next section to fill
        - ``frontmatter_prompt`` (dict | None) — YAML fields after §18
    """
    if not bp_id or not isinstance(bp_id, str):
        return CortexOUT.error("bp_id is required", code="INVALID_ARGS")
    if not re.match(r"^BLP-\d{3}$", bp_id):
        return CortexOUT.error(
            f"invalid bp_id={bp_id!r} (must match BLP-NNN)",
            code="INVALID_ARGS",
        )
    if content is not None and not isinstance(content, str):
        return CortexOUT.error("invalid content type", code="INVALID_ARGS")

    root = find_write_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    # Validate section IDs against template.
    tmpl_result = parse_blp_template(path=path)
    if tmpl_result.profile != "OUT-WORK":
        return CortexOUT.error(
            f"cannot validate sections: {tmpl_result.message}",
            code="TEMPLATE_MISSING",
        )
    valid_ids = set(tmpl_result.fields.get("markers", {}))

    # Validate content section IDs against template (non-GUIDE mode).
    if content is not None:
        from ._synthesize_common import parse_content_sections
        sections = parse_content_sections(content)
        unknown = [
            sid for sid in sections
            if f"BLP:{sid}" not in valid_ids
        ]
        if unknown:
            return CortexOUT.error(
                f"unknown section(s) {unknown} — not in BLP_TEMPLATE.md markers",
                code="TEMPLATE_MISMATCH",
            )

    # Find or create the BLP file. When freshly created, the helper persists
    # the canonical template itself (preserving the ``quality_gates@`` block).
    # BLP-022 invariante C (E-1816): the write cycle is the explicit one or the
    # context cycle — never "the most recent by order" — and a closed cycle is
    # refused before any file is created.
    from ...timelog_capture import require_open_cycle

    target_cycle = _resolve_target_cycle(root, cycle)
    rejection = require_open_cycle(root, target_cycle, action="blueprint.synthesize")
    if rejection:
        return CortexOUT.error(
            rejection["message"], code=rejection["code"],
            remediation=rejection["remediation"],
        )

    bp_path, fm, body, created = _find_or_create_blueprint(
        root, bp_id, ctx, path_hint=path, cycle=target_cycle,
    )

    # HD-03 (audit 2026-11-13, decision: expose content): a payload that is
    # validated but never written makes the parameter a lie. Apply each
    # section through blueprint.update — the marker-safe write path — and
    # report what was written.
    written: list[str] = []
    if content is not None:
        from ._synthesize_common import parse_content_sections
        from .manage import update_blueprint

        sections_to_write = parse_content_sections(content)
        for sid in sorted(sections_to_write, key=lambda value: (len(value), value)):
            result = update_blueprint(
                bp_id, section=sid, content=sections_to_write[sid],
                cycle=target_cycle, path=str(root), ctx=ctx,
            )
            if result.profile == OUT_ERROR:
                return CortexOUT.error(
                    f"blueprint.synthesize could not write section {sid}: "
                    f"{result.to_text()}",
                    code=result.fields.get("code", "SECTION_WRITE_ERROR"),
                    blueprint_id=bp_id,
                    section=sid,
                    sections_written=written,
                )
            written.append(sid)
        # Re-read so GUIDE MODE sees the applied content. Keep the original
        # `created` flag: the re-read always reports False and would make the
        # response claim an existing file was reused.
        bp_path, fm, body, _ = _find_or_create_blueprint(
            root, bp_id, ctx, path_hint=path, cycle=target_cycle,
        )

    # GUIDE MODE: scan BLP with Sequencer and return next pending section.
    from ...core.sequencer import Sequencer
    seq = Sequencer("BLP")
    pending_segments = seq.scan(body).pending
    if not pending_segments:
        # All sections filled — prompt for YAML frontmatter.
        return _prompt_yaml(created, bp_path, bp_id)
    next_seg = pending_segments[0]
    return CortexOUT.work(
        f"blueprint.synthesize guide id={bp_id}",
        blueprint_id=bp_id,
        path=str(bp_path),
        sections_written=written,
        next_section={
            "section_id": next_seg.id,
            "template": next_seg.template,
            "markers": next_seg.pending_markers if not next_seg.has_content else [],
        },
        sections_pending={s.id: s.pending_markers for s in pending_segments},
        created=created,
    )


# ---------------------------------------------------------------------------
# synthesize
# ---------------------------------------------------------------------------


def _prompt_yaml(created: bool, bp_path: Path, bp_id: str) -> CortexOUT:
    """Return YAML frontmatter prompt when all sections are filled."""
    return CortexOUT.work(
        f"blueprint.synthesize complete id={bp_id}",
        blueprint_id=bp_id,
        path=str(bp_path),
        next_section=None,
        frontmatter_prompt={
            "title": "string",
            "priority": "low|medium|high",
            "complexity": "simple|standard|complex",
            "has_clear_objective": "true|false",
            "has_verifiable_preconditions": "true|false",
            "has_scope_and_exclusions": "true|false",
            "has_acceptance_criteria": "true|false",
            "has_work_procedure": "true|false",
            "has_required_validations": "true|false",
            "has_learning_recorded": "true|false",
        },
        created=created,
    )


# ---------------------------------------------------------------------------
# BLP file find-or-create
# ---------------------------------------------------------------------------


def _resolve_target_cycle(root: Path, cycle: str | None) -> str | None:
    """The cycle ``synthesize`` writes to: the explicit one, else the context.

    Never "the most recent by order" (E-1816). With no explicit cycle and no
    context pointer, the fallback mirrors ``_find_or_create_blueprint`` — the
    last non-closed cycle, else the last directory — so the closed-cycle check
    of ``require_open_cycle`` still applies to *every* path (F5).
    """
    if cycle:
        return cycle

    from ...state import crud_read
    from ...timelog_capture import cycle_is_closed

    brain_path = root / "brain.cortex"
    if not brain_path.exists():
        brain_path = root / ".arqux" / "brain.cortex"
    if brain_path.exists():
        try:
            cur = crud_read(brain_path, "FCS:current")
            fcs = cur.get("entries", [{}])[0].get("value", {}) if cur.get("entries") else {}
            context_cycle = fcs.get("cycle", "") or None
        except Exception:  # noqa: BLE001
            context_cycle = None
        if context_cycle:
            return context_cycle

    cycles_base = root / CYCLES_DIR
    if cycles_base.exists():
        names = [c.name for c in sorted(cycles_base.iterdir()) if c.is_dir()]
        open_names = [n for n in names if not cycle_is_closed(root, n)]
        if open_names:
            return open_names[-1]
        if names:
            return names[-1]  # even a closed one — require_open_cycle will reject
    return None


def _find_or_create_blueprint(
    root: Path,
    bp_id: str,
    ctx: PermissionContext | None,
    *,
    path_hint: str | None = None,
    cycle: str | None = None,
) -> tuple[Path, dict[str, Any], str, bool]:
    """Find the BLP file in the active cycle, or create a new draft.

    synthesize only searches one cycle — BLP numbers reset per cycle and the
    synthesizer must respect session context. ``cycle`` (BLP-022) is the
    resolved target; when absent the context pointer decides, never "the most
    recent by order".

    Returns ``(bp_path, frontmatter, body, created)``.
    """
    cycles_base = root / CYCLES_DIR

    # Determine the write cycle: the explicit target wins, else the context
    # pointer from the brain.
    from ...state import crud_read
    cycle_id = cycle or ""
    if not cycle_id:
        try:
            brain_path = root / "brain.cortex"
            if not brain_path.exists():
                brain_path = root / ".arqux" / "brain.cortex"
            if brain_path.exists():
                cur = crud_read(brain_path, "FCS:current")
                fcs = cur.get("entries", [{}])[0].get("value", {}) if cur.get("entries") else {}
                cycle_id = fcs.get("cycle", "")
        except Exception:
            pass

    # 1. Active cycle lookup (scope: only the active cycle)
    if cycle_id and cycles_base.exists():
        bp_path = cycles_base / cycle_id / BLUEPRINTS_DIR / f"{bp_id}.md"
        if bp_path.exists():
            text = bp_path.read_text(encoding="utf-8")
            fm, body = _parse_md(text)
            return bp_path, fm, body, False

    # Fallback: search for last open (non-closed) cycle
    if not cycle_id and cycles_base.exists():
        active_cycles: list[str] = []
        for cdir in sorted(cycles_base.iterdir()):
            if not cdir.is_dir():
                continue
            manifest_path = cdir / "MANIFEST.md"
            if manifest_path.exists():
                manifest_text = manifest_path.read_text(encoding="utf-8")
                if "status: closed" not in manifest_text:
                    active_cycles.append(cdir.name)
        cycle_id = active_cycles[-1] if active_cycles else None
        if cycle_id:
            bp_path = cycles_base / cycle_id / BLUEPRINTS_DIR / f"{bp_id}.md"
            if bp_path.exists():
                text = bp_path.read_text(encoding="utf-8")
                fm, body = _parse_md(text)
                return bp_path, fm, body, False

    if not cycle_id:
        cycle_id = "CYCLE-01"

    # Not found — create fresh in the target cycle.
    bp_dir = cycles_base / cycle_id / BLUEPRINTS_DIR
    bp_dir.mkdir(parents=True, exist_ok=True)
    bp_path = bp_dir / f"{bp_id}.md"

    from ...blueprint.template import _resolve_template
    template_path = _resolve_template(path=str(root.parent))
    if template_path and template_path.exists():
        body = template_path.read_text(encoding="utf-8")
        body = body.replace("# BLP-NNN: Título", f"# {bp_id}: Synthesized")
    else:
        body = (
            "---\n"
            f'blueprint_id: "{bp_id}"\n'
            'title: "Synthesized"\n'
            f'cycle: "{cycle_id}"\n'
            'status: "draft"\n'
            "---\n\n"
            f"# {bp_id}: Synthesized\n"
        )

    # BLP-003: fill the frontmatter scalars by string replacement so the
    # canonical ``quality_gates@`` block is preserved. Re-serializing through
    # ``_parse_md`` + ``_write_blueprint`` would flatten it into the legacy
    # ``quality_gates: "{"`` form (F-1).
    governor = (ctx or PermissionContext.from_env(project_root=root)).agent_id
    now = _now_iso()
    body = _set_frontmatter_line(body, "blueprint_id", bp_id)
    body = _set_frontmatter_line(body, "title", "Synthesized")
    body = _set_frontmatter_line(body, "cycle", cycle_id)
    body = _set_frontmatter_line(body, "status", "draft")
    body = _set_frontmatter_line(body, "governor", governor)
    body = _set_frontmatter_line(body, "created_at", now)
    body = _set_frontmatter_line(body, "updated_at", now)
    # BLP-005 H-06: same atomic persistence as every other write route. The
    # body is still composed by string replacement on purpose — re-serializing
    # through _write_blueprint would flatten the canonical quality_gates@
    # block into the legacy `quality_gates: "{"` form (F-1). Distinct
    # formatting, identical persistence.
    from ._helpers import _atomic_persist

    _atomic_persist(bp_path, body)

    fm, parsed_body = _parse_md(body)
    return bp_path, fm, parsed_body, True


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------


def _parse_md(text: str) -> tuple[dict[str, Any], str]:
    """Parse a BLP .md file into (frontmatter, body)."""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    fm_raw = parts[1].strip()
    body = parts[2].strip()
    fm: dict[str, Any] = {}
    for line in fm_raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        k, _, v = line.partition(":")
        k = k.strip().rstrip("@")
        v = v.strip().strip('"').strip("'")
        if v == "true":
            v = True
        elif v == "false":
            v = False
        fm[k] = v
    return fm, body


def _record_pulse(
    root: Path,
    ctx: PermissionContext | None,
    *,
    bp_id: str,
    action: str,
    sections_written: list[str],
) -> None:
    """Append a PULSE event for the synthesize call (best-effort)."""
    try:
        agent = (ctx or PermissionContext.from_env(project_root=root)).agent_id
        record_pulse(
            root,
            task_id=bp_id,
            kind="blueprint_lifecycle",
            agent=agent,
            payload=f"[{action}] sections={','.join(sections_written)}",
        )
    except Exception:  # noqa: BLE001
        pass
