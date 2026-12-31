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
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...pulse import record_pulse
from ...state import find_write_project_root

#: Machine-facing markdown contract per BLP section. Returned as
#: ``next_section.format_contract`` so the agent writes the exact shape the
#: lifecycle handlers parse (``blueprint.task``, ``blueprint.ac``,
#: ``blueprint.ready``) instead of paraphrasing the template prose.
#: English per AXM:agent_lang. Keep in sync with BLP_TEMPLATE.md,
#: ``TASK_LINE_RE`` (manage.py), ``_find_ac`` and ``_read_gate_table``.
_SECTION_FORMAT_CONTRACTS: dict[str, str] = {
    "TITLE": "Title line: `# BLP-NNN: <title>` — single H1, replace NNN with the blueprint id. Every blueprint also declares its cycle objective (`objective: CYC-OBJ-N`) via blueprint.frontmatter.update or blueprint.create(objective=...).",
    "1": (
        "Problem statement: prose plus `**Evidencia:**` bullet list and "
        "`**Impacto de no resolverlo:**` line. Concrete, evidenced, verifiable."
    ),
    "2": (
        "Objective: free prose — concrete, verifiable, self-contained. "
        "An executor reading only this section must understand what to achieve."
    ),
    "3": (
        "Preconditions: one checkbox per item — `- [ ] <verifiable condition>`. "
        "Every item must be checkable by a command or inspection."
    ),
    "4": (
        "Guiding principle: prose with `**Evidencia del problema:**` and "
        "`**Impacto si se viola:**` lines."
    ),
    "5": (
        "Context: PUML diagram inside a fenced ```puml block "
        "(`@startuml` … `@enduml`). Actors, external systems, data flows."
    ),
    "6": (
        "Scope: `**Dentro del alcance:**` bullet list followed by "
        "`**Fuera del alcance (excluido explícitamente):**` bullet list."
    ),
    "7": "Mandatory rules: numbered list `1.` `2.` — non-negotiable constraints.",
    "8": (
        "Technical design: prose describing components/flow/layers; "
        "optional ```puml diagram in a fenced block."
    ),
    "9": (
        "Operational design: sequence diagram — MUST be a fenced ```puml "
        "block showing the exact execution flow, step by step."
    ),
    "10": (
        "Contracts: `**Entradas esperadas:**`, `**Salidas esperadas:**` and "
        "`**Comandos:**` bullet lists; commands in backticks — `_cmd_` — purpose."
    ),
    "11": (
        "Work procedure: `### Fase N: <name>` subsections with numbered steps "
        "(`1.` `2.`), ending with `> **Reversión:** `<command>``."
    ),
    "12": (
        "Acceptance criteria: one checkbox per criterion — "
        "`- [ ] **CA-NN:** <description — verification: command or procedure>`. "
        "ID format `CA-NN` (or `AC-NN`) with the colon INSIDE the bold; "
        "an optional parenthetical may follow the id (`**CA-07 (H-06):**`). "
        "Parsed by blueprint.ac — malformed lines are invisible to it."
    ),
    "13": (
        "Required validations: markdown table with header "
        "`| Tipo | Descripción | Comando | Evidencia Esperada |` and one row per check."
    ),
    "14": (
        "Tasks: one checkbox per task — `- [ ] **T-N.M:** <Title — Description>`. "
        "ID format is STRICT: `T-<group>.<n>` exactly two levels "
        "(T-1.1, T-2.3) — no `T-1`, no `T-1.1.1` — and the colon goes INSIDE "
        "the bold (`**T-1.1:**`, never `**T-1.1**`). blueprint.task claim/"
        "complete only matches this exact shape; anything else is unclaimable."
    ),
    "15": (
        "Risks: markdown table `| ID | Descripción | Impacto | Mitigación |` "
        "with one `R-NN` row per risk."
    ),
    "16": (
        "Blocking rule: numbered conditions, then `**Acción:** DETENER_E_INFORMAR` "
        "and `**Escalar a:** <agent or Architect>`."
    ),
    "17": (
        "Expected output: `**Archivos creados:**`, `**Archivos modificados:**` "
        "and `**Evidencia:**` bullet lists of paths, plus `**Resumen:**` "
        "followed by a `>` quote line."
    ),
    "18": (
        "Quality contract: markdown table `| Compuerta | Estado |` with EXACTLY "
        "these rows — `| has_clear_objective | ☐ |`, "
        "`| has_verifiable_preconditions | ☐ |`, "
        "`| has_scope_and_exclusions | ☐ |`, `| has_acceptance_criteria | ☐ |`, "
        "`| has_work_procedure | ☐ |`, `| has_required_validations | ☐ |`, "
        "`| has_learning_recorded | ☐ |`. Set ☐→✅ only when truly satisfied; "
        "prose instead of the table leaves every gate false and blocks "
        "blueprint.ready."
    ),
}

_GENERIC_FORMAT_CONTRACT = (
    "Follow the template skeleton in `template` exactly — preserve checkbox, "
    "table and code-fence structure; replace every `_..._` marker with real "
    "content. Do not paraphrase structural markers into prose."
)


def _section_format_contract(section_id: str) -> str:
    """Return the markdown contract the lifecycle handlers require for *section_id*."""
    return _SECTION_FORMAT_CONTRACTS.get(section_id, _GENERIC_FORMAT_CONTRACT)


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
    title: str | None = None,
    cycle: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Create/find a Blueprint and return the next pending section (GUIDE MODE).

    Args:
        bp_id: Blueprint ID (e.g. ``"BLP-007"``). Created if not exists.
        content: Deprecated. The bulk payload is ignored; write sections via
            ``blueprint.update()`` after reading ``next_section``.
        title: Optional title for a newly created BLP — written to both the
            ``# BLP-NNN:`` heading and the frontmatter ``title:`` scalar
            (BLP-007 BUG-2). Defaults to ``"Synthesized"``; ignored when the
            BLP already exists.
        path: Starting path for resolving the project root.
        ctx: Permission context.

    Returns ``OUT-WORK`` with:
        - ``blueprint_id`` (str)
        - ``path`` (str) — path to the written BLP file
        - ``sections_written`` (list[str]) — always empty; bulk is deprecated
        - ``next_section`` (dict | None) — next section to fill
        - ``frontmatter_prompt`` (dict | None) — YAML fields after §18
        - ``warnings`` (list[str]) — includes ``CONTENT_DEPRECATED`` when content
          was supplied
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

    # Validate the template exists. Bulk content is no longer validated or
    # written: GUIDE MODE is the only write path (issue 2026-11-18 / #2).
    tmpl_result = parse_blp_template(root=root)
    if tmpl_result.profile != "OUT-WORK":
        return CortexOUT.error(
            f"cannot validate sections: {tmpl_result.message}. "
            "Inspect with template.get(kind='blp') and preview workspace "
            "materialization with template.refresh(dry_run=true).",
            code="TEMPLATE_MISSING",
            hint="template.get(kind='blp', path=<project>)",
            next_command=f"template.get(kind='blp', path='{root}')",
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
        root, bp_id, ctx, path_hint=path, cycle=target_cycle, title=title,
    )

    # Issue #2 / Option A: bulk `content` is deprecated. Ignoring it here makes
    # GUIDE MODE the only write path and eliminates the section-shift class of
    # corruption; each section is written via blueprint.update().
    warnings: list[str] = []
    content_deprecated = content is not None
    if content_deprecated:
        warnings.append(
            "CONTENT_DEPRECATED: bulk content is ignored; use GUIDE MODE and "
            "blueprint.update() per section."
        )
    written: list[str] = []

    # GUIDE MODE: scan BLP with Sequencer and return next pending section.
    from ...core.sequencer import Sequencer
    seq = Sequencer("BLP")
    pending_segments = seq.scan(body).pending
    if not pending_segments:
        # All sections filled — prompt for YAML frontmatter.
        return _prompt_yaml(
            created, bp_path, bp_id,
            warnings=warnings, content_deprecated=content_deprecated,
        )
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
            "format_contract": _section_format_contract(next_seg.id),
        },
        sections_pending={s.id: s.pending_markers for s in pending_segments},
        warnings=warnings,
        content_deprecated=content_deprecated,
        created=created,
    )


# ---------------------------------------------------------------------------
# synthesize
# ---------------------------------------------------------------------------


def _prompt_yaml(
    created: bool,
    bp_path: Path,
    bp_id: str,
    *,
    warnings: list[str] | None = None,
    content_deprecated: bool = False,
) -> CortexOUT:
    """Return YAML frontmatter prompt when all sections are filled."""
    return CortexOUT.work(
        f"blueprint.synthesize complete id={bp_id}",
        blueprint_id=bp_id,
        path=str(bp_path),
        next_section=None,
        warnings=warnings or [],
        content_deprecated=content_deprecated,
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
    title: str | None = None,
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

    from ._helpers import _clean_title

    display_title = _clean_title(title) or "Synthesized"
    from ... import template_store
    try:
        template_res = template_store.resolve("blp", root=root)
    except template_store.TemplateStoreError:
        template_res = None
    if template_res is not None:
        body = template_res.content
        body = body.replace("# BLP-NNN: Título", f"# {bp_id}: {display_title}")
    else:
        body = (
            "---\n"
            f'blueprint_id: "{bp_id}"\n'
            f'title: "{display_title}"\n'
            f'cycle: "{cycle_id}"\n'
            'status: "draft"\n'
            "---\n\n"
            f"# {bp_id}: {display_title}\n"
        )

    # BLP-003: fill the frontmatter scalars by string replacement so the
    # canonical ``quality_gates@`` block is preserved. Re-serializing through
    # ``_parse_md`` + ``_write_blueprint`` would flatten it into the legacy
    # ``quality_gates: "{"`` form (F-1).
    governor = (ctx or PermissionContext.from_env(project_root=root)).effective_agent
    now = _now_iso()
    body = _set_frontmatter_line(body, "blueprint_id", bp_id)
    body = _set_frontmatter_line(body, "title", display_title)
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
        agent = (ctx or PermissionContext.from_env(project_root=root)).effective_agent
        record_pulse(
            root,
            task_id=bp_id,
            kind="blueprint_lifecycle",
            agent=agent,
            payload=f"[{action}] sections={','.join(sections_written)}",
        )
    except Exception:  # noqa: BLE001
        pass
