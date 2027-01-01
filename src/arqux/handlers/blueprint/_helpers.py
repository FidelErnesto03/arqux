"""Blueprint helpers and constants.

Private helpers, shared constants, and the read-only handler functions
(``read_blueprint``, ``list_blueprints``).
"""

from __future__ import annotations

import logging
import re
from contextlib import suppress
from pathlib import Path
from typing import Any

from ...constants import (
    ARQUX_DIR,
    BLUEPRINTS_DIR,
    CYCLES_DIR,
    is_name_component,
)
from ...core.timeutil import now_iso as _now_iso  # noqa: F401 — re-export
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...pulse import record_pulse
from ...state import find_write_project_root, read_brain

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BLUEPRINT_TEMPLATE = "BLP_TEMPLATE.md"
MAX_VERIFICATION_LOOPS = 3
LEARNING_GATE = "has_learning_recorded"


class AmbiguousBlueprint(LookupError):
    """A ``bp_id`` exists in more than one cycle and no cycle was given.

    Raised instead of silently picking "the most recent" (BLP-005 H-05): that
    silent choice is how a governed write lands in a different artifact than
    the caller intended while still returning ok.
    """

    def __init__(self, bp_id: str, candidates: list[str]) -> None:
        self.bp_id = bp_id
        self.candidates = candidates
        listed = ", ".join(candidates)
        super().__init__(
            f"blueprint {bp_id} is ambiguous: found in {len(candidates)} cycles "
            f"({listed}). Pass cycle= or use a qualified id CICLO/{bp_id}."
        )


class BlueprintCycleClosed(PermissionError):
    """A write was attempted against a closed cycle (BLP-005 H-01)."""

    def __init__(self, cycle: str) -> None:
        self.cycle = cycle
        super().__init__(
            f"cycle {cycle} is closed. A closed cycle is immutable: "
            f"no blueprint in it may be written."
        )


QUALITY_GATES = [
    "has_clear_objective",
    "has_verifiable_preconditions",
    "has_scope_and_exclusions",
    "has_acceptance_criteria",
    "has_work_procedure",
    "has_required_validations",
    LEARNING_GATE,
]
# Blueprint states (BP_DEFINED eliminated — ISS-002)
# Simplified lifecycle: draft → ready → in_progress → done + cancelled/blocked (BLP-004)
BP_DRAFT = "draft"
BP_READY = "ready"
BP_IN_PROGRESS = "in_progress"
BP_BLOCKED = "blocked"
BP_DONE = "done"
BP_CANCELLED = "cancelled"

VALID_TRANSITIONS = {
    BP_DRAFT: [BP_READY, BP_CANCELLED],
    BP_READY: [BP_IN_PROGRESS, BP_CANCELLED],
    BP_IN_PROGRESS: [BP_DONE, BP_BLOCKED, BP_CANCELLED],
    BP_BLOCKED: [BP_IN_PROGRESS, BP_CANCELLED],
    BP_DONE: [],
    BP_CANCELLED: [],
}

# Terminal states cannot be force-overwritten by fail/cancel/block (BLP-004 D-06)
TERMINAL_STATES = (BP_DONE, BP_CANCELLED)

# Legacy frontmatter status values written by pre-state-machine versions.
# Normalized in memory only; the canonical state is persisted on next write.
LEGACY_STATUS_MAP = {
    "pending": BP_DRAFT,
    "defined": BP_DRAFT,
    "closed": BP_DONE,
    "closed_with_observations": BP_DONE,
}


def _effective_status(fm: dict[str, Any]) -> str:
    """Return the canonical status for a blueprint frontmatter dict.

    Legacy BLPs may carry status values outside VALID_TRANSITIONS
    (e.g. "pending"). Mapped values are returned canonical; unknown
    unmapped values are returned raw so callers fail loudly.
    """
    raw = str(fm.get("status", "")).strip().lower()
    return LEGACY_STATUS_MAP.get(raw, raw)


def _is_blank(value: Any) -> bool:
    """True when a frontmatter scalar is empty/null-like (BLP-003 F-4).

    Booleans count as blank so ``title: false`` cannot evade the ready gate.
    """
    if value is None or isinstance(value, bool):
        return True
    return not str(value).strip()


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def _learning_instruction(action: str) -> str:
    return (
        f"Record learning for {action}: call identity.record("
        "lesson='<what changed or failed>', kind='process', "
        "cause='<blueprint evidence>', prevention='<next action>') before closing this governance step."
    )


def _resolve_root(path: str | None = None) -> Path | None:
    """Find the .arqux/ root for a WRITE. Returns the .arqux/ path.

    Uses the write-safe resolver: a stale workspace pointer must never send a
    blueprint write into another project (T-003; the CYCLE-14 incident).
    """
    return find_write_project_root(start=path)


def _blueprints_dir(root: Path, cycle_id: str) -> Path:
    """Return blueprints/ directory for a cycle."""
    return root / CYCLES_DIR / cycle_id / BLUEPRINTS_DIR


def next_blueprint_id_safe(bp_dir: Path) -> str:
    """Generate next blueprint ID (BLP-NNN)."""
    existing = []
    if bp_dir.exists():
        for f in bp_dir.glob("BLP-*.md"):
            m = re.match(r"BLP-(\d+)\.md", f.name)
            if m:
                existing.append(int(m.group(1)))
    n = max(existing) + 1 if existing else 1
    return f"BLP-{n:03d}"


def _transition(bp_id: str, from_state: str, to_state: str) -> str | None:
    """Validate transition. Returns error message or None if valid."""
    effective = LEGACY_STATUS_MAP.get(from_state, from_state)
    if to_state not in VALID_TRANSITIONS.get(effective, []):
        return f"invalid transition: {from_state} \u2192 {to_state}"
    return None


def _truthy(value: Any) -> bool:
    """Coerce a frontmatter gate value (bool | 'true,' string) to bool."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().rstrip(",").lower() == "true"
    return bool(value)


def _atomic_persist(path: Path, content: str, *, lock: bool = True) -> str:
    """Persist *content* to *path* atomically and return the sha256 written.

    This is the ONLY place in the blueprint package that touches a BLP file
    on disk (BLP-005 H-06 / Regla 13). Every write route — ``_write_blueprint``,
    ``create_blueprint`` and ``_find_or_create_blueprint`` — converges here so
    no path can silently escape atomicity or the lock.

    The write goes to a temporary sibling in the SAME directory (``os.replace``
    is only atomic within a filesystem) and is swapped into place after
    ``fsync``. The read-back hash lets callers prove the effect landed instead
    of trusting an ``ok`` (BLP-005 H-04).
    """
    import hashlib
    import os
    import tempfile

    from ...concurrency import file_lock

    path = Path(path)
    data = content.encode("utf-8")
    before_sha = (
        hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    )

    if not lock:
        path.write_bytes(data)
        try:
            from ...integrity import record_governance_write

            record_governance_write(path, previous_sha256=before_sha)
        except Exception:  # noqa: BLE001 — integrity never blocks the write
            pass
        return hashlib.sha256(data).hexdigest()

    lock_path = path.with_name(path.name + ".lock")
    with file_lock(lock_path):
        fd, tmp_name = tempfile.mkstemp(
            dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, path)
        except BaseException:
            with suppress(OSError):
                os.unlink(tmp_name)
            raise

    try:
        from ...integrity import record_governance_write

        record_governance_write(path, previous_sha256=before_sha)
    except Exception:  # noqa: BLE001 — integrity never blocks the write
        pass

    return hashlib.sha256(data).hexdigest()


def _clean_title(title: str | None) -> str:
    """Normalize a caller-supplied BLP title to a single safe line.

    Frontmatter stores ``title: "<value>"`` — embedded double quotes or
    newlines would corrupt the scalar, so they are collapsed/replaced
    (BLP-007 BUG-2). Shared by ``synthesize`` (creation) and
    ``frontmatter.update`` (repair).
    """
    if not title:
        return ""
    cleaned = re.sub(r"\s+", " ", str(title)).strip().replace('"', "'")
    return cleaned


def _write_blueprint(
    path: Path,
    fm: dict[str, Any],
    body: str,
    *,
    handler: str = "blueprint.write",
) -> None:
    """Write blueprint HCORTEX .md file.

    Gate keys are emitted as a canonical ``quality_gates@: { ... }`` block
    (never flattened into loose ``has_*`` keys), so the frontmatter survives
    the whole lifecycle — create/ready/claim/update/complete (BLP-003 H-F7).

    Every write stamps ``last_writer@`` with the handler, the agent, the
    sha256 of the body and the timestamp (BLP-011 T-1.2). Provenance is
    informative: it lets integrity compare a handler write with a native
    edit; it never blocks a write.
    """
    import os

    from ...core.protocol import content_sha256
    from ...core.timeutil import now_iso

    agent = os.environ.get("ARQUX_AGENT_ID") or "unknown"
    fm["last_writer@"] = (
        f"{{handler:{handler},agent:{agent},"
        f"sha256:{content_sha256(body.strip())},at:{now_iso()}}}"
    )
    gate_keys = [k for k in QUALITY_GATES if k in fm]
    content = "---\n"
    for k, v in fm.items():
        if k in gate_keys or k in ("quality_gates", "quality_gates@"):
            continue
        if isinstance(v, bool):
            v = str(v).lower()
        elif isinstance(v, str):
            v = f'"{v}"'
        content += f"{k}: {v}\n"
    if gate_keys:
        content += "quality_gates@: {\n"
        for gk in QUALITY_GATES:
            if gk in fm:
                content += f"  {gk}: {'true' if _truthy(fm[gk]) else 'false'},\n"
        content += "}\n"
    content += "---\n\n" + body
    _atomic_persist(path, content)


def _read_blueprint(path: Path) -> tuple[dict[str, Any], str] | None:
    """Parse a blueprint .md file. Returns (fm, body) or None."""
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    # Split frontmatter (--- ... ---) from body
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    fm_raw = parts[1].strip()
    body = parts[2].strip()
    fm: dict[str, Any] = {}
    for line in fm_raw.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip()
        # BLP-003: treat quoted/None-like scalars as empty so the ready gate
        # and the list fallback cannot be evaded with `''`, `~` or `null`.
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if val.strip().lower() in ("", "~", "null", "none"):
            val = ""
        elif val == "true":
            val = True
        elif val == "false":
            val = False
        fm[key] = val
    return fm, body


def scan_markers(text: str) -> list[str]:
    """Scan text for all ``<!-- BLP:ID -->`` markers and return their IDs.

    Discards closing markers (``<!-- /BLP:ID -->``). Returns IDs in order
    of appearance, e.g. ``[\"BLP:TITLE\", \"BLP:1\", \"BLP:2\", ...]``.
    """
    import re
    return re.findall(r"<!-- (BLP:[\w.]+) -->", text)


# ---------------------------------------------------------------------------
# Blueprint helpers
# ---------------------------------------------------------------------------


def _split_qualified_bp_id(bp_id: str, cycle: str | None = None) -> tuple[str, str | None]:
    """Return the plain blueprint ID and an optional cycle qualifier."""
    if "/" in bp_id:
        qualified_cycle, plain_id = bp_id.split("/", 1)
        if qualified_cycle and plain_id:
            return plain_id, qualified_cycle
    return bp_id, cycle


def _find_blueprint(
    root: Path,
    bp_id: str,
    *,
    cycle: str | None = None,
    path_hint: str | None = None,
) -> tuple[Path | None, dict[str, Any] | None, str | None]:
    """Find a Blueprint by ID. Respects path_hint (explicit path) first,
    then active cycle, then falls back to global search.

    Returns (path, fm, body).
    """
    bp_id, cycle = _split_qualified_bp_id(bp_id, cycle)
    cycles_base = root / CYCLES_DIR
    if not cycles_base.exists():
        return None, None, None

    if cycle:
        bp_path = cycles_base / cycle / BLUEPRINTS_DIR / f"{bp_id}.md"
        if bp_path.exists():
            result = _read_blueprint(bp_path)
            if result:
                return bp_path, result[0], result[1]
        return None, None, None

    # 2. Explicit path hint
    if path_hint:
        bp_path = _resolve_blueprint_path(root, bp_id, path_hint=path_hint)
        if bp_path and bp_path.exists():
            result = _read_blueprint(bp_path)
            if result:
                return bp_path, result[0], result[1]
        return None, None, None

    # 3. Active cycle
    from ...state import crud_read
    try:
        # find_project_root returns the .arqux dir; keep legacy fallback for
        # callers that pass the project root instead.
        brain_path = root / "brain.cortex"
        if not brain_path.exists():
            brain_path = root / ".arqux" / "brain.cortex"
        if brain_path.exists():
            cur = crud_read(brain_path, "FCS:current")
            fcs = cur.get("entries", [{}])[0].get("value", {}) if cur.get("entries") else {}
            active_cycle = fcs.get("cycle", "")
            if active_cycle:
                bp_path = cycles_base / active_cycle / BLUEPRINTS_DIR / f"{bp_id}.md"
                if bp_path.exists():
                    result = _read_blueprint(bp_path)
                    if result:
                        return bp_path, result[0], result[1]
    except Exception:
        pass

    # 4. Fallback: global search — but never silently (BLP-005 H-05).
    # The same BLP-NNN exists in many cycles. Picking "the most recent" here
    # is how a write lands in the wrong artifact while the handler reports ok.
    candidates = [
        cdir.name
        for cdir in sorted(cycles_base.iterdir(), reverse=True)
        if (cdir / BLUEPRINTS_DIR / f"{bp_id}.md").exists()
    ]
    if len(candidates) > 1:
        raise AmbiguousBlueprint(bp_id, candidates)
    if not candidates:
        return None, None, None
    bp_path = cycles_base / candidates[0] / BLUEPRINTS_DIR / f"{bp_id}.md"
    result = _read_blueprint(bp_path)
    if result:
        return bp_path, result[0], result[1]
    return None, None, None


def _require_writable_cycle(root: Path, cycle: str | None) -> None:
    """Raise when *cycle* is closed (BLP-005 H-01).

    A closed cycle is immutable: the seal is only meaningful if nothing can
    write afterwards. Every mutating blueprint route calls this before touching
    a file, so no handler can reopen a closed cycle by accident.
    """
    from ...timelog_capture import cycle_is_closed

    if cycle and cycle_is_closed(root, cycle):
        raise BlueprintCycleClosed(cycle)


#: A claim line written under a task by ``blueprint.task``.
#: Shape: ``> [<iso>] claim @<agent> scope=<scope>``
CLAIM_RE = re.compile(
    r"^>\s*\[(?P<ts>[^\]]+)\]\s*claim\s+@(?P<agent>\S+)\s+scope=(?P<scope>\S+)\s*$"
)
#: A completion line written under a task by ``blueprint.task``.
#: Shape: ``> [<iso>] done @<agent> — <evidence>``
DONE_RE = re.compile(r"^>\s*\[(?P<ts>[^\]]+)\]\s*done\s+@(?P<agent>\S+)\s*[—-]\s*(?P<evidence>.+)$")

#: Canonical id shapes: one pattern per kind, shared by the matchers, the
#: state trackers and the op=add validators (BLP-015). Dotless T-N is part of
#: the ratified contract (v1.2.2); ids are case-sensitive.
_TASK_ID_CORE = r"T-\d+(?:\.\d+)?"
_AC_ID_CORE = r"(?:AC|CA)-\d+"
_TASK_ID_SHAPE = re.compile(rf"^{_TASK_ID_CORE}$")
_AC_ID_SHAPE = re.compile(rf"^{_AC_ID_CORE}$")

#: A §14 task line, capturing its marker and id.
TASK_LINE_RE = re.compile(
    r"^- \[(?P<marker>[ ~x])\] \*\*(?P<task_id>" + _TASK_ID_CORE + r"):\*\*"
)


def _task_block(body: str, task_id: str) -> tuple[int, int] | None:
    """Return the ``(start, end)`` line span of a task and its annotation block.

    The block starts at the task line and extends over the following indented
    ``>`` lines, so claim/done notes travel with the task they belong to.
    """
    lines = body.splitlines(keepends=True)
    start = None
    for index, line in enumerate(lines):
        match = TASK_LINE_RE.match(line)
        if match and match.group("task_id") == task_id:
            start = index
            break
    if start is None:
        return None
    end = start + 1
    while end < len(lines) and lines[end].lstrip().startswith(">"):
        end += 1
    return start, end


def _parse_claims(body: str) -> dict[str, dict[str, str]]:
    """Map ``task_id`` to its live claim, for every annotated task in the body.

    A claim is live while the task is marked ``[~]``. Tolerates legacy BLPs
    with no annotation at all: they simply yield no entries, so old documents
    keep working (BLP-005 §7 Regla 7).
    """
    claims: dict[str, dict[str, str]] = {}
    lines = body.splitlines()
    current_task: str | None = None
    current_marker: str | None = None

    def flush() -> None:
        if current_task and current_marker == "~" and current_task not in claims:
            claims[current_task] = {}

    for line in lines:
        match = TASK_LINE_RE.match(line)
        if match:
            flush()
            current_task = match.group("task_id")
            current_marker = match.group("marker")
            continue
        if current_task is None:
            continue
        stripped = line.strip()
        claim = CLAIM_RE.match(stripped)
        if claim and current_marker == "~":
            claims[current_task] = {
                "agent": claim.group("agent"),
                "ts": claim.group("ts"),
                "scope": claim.group("scope"),
            }
    flush()
    return claims


def _task_has_evidence(body: str, task_id: str) -> bool:
    """True when the task carries a ``done`` note with non-empty evidence."""
    span = _task_block(body, task_id)
    if span is None:
        return False
    start, end = span
    lines = body.splitlines()[start:end]
    return any(DONE_RE.match(line.strip()) for line in lines)


def _resolve_blueprint_path(root: Path, bp_id: str, *, path_hint: str | None = None) -> Path | None:
    """Resolve a blueprint path, scoped by path_hint if provided.

    If path_hint is a directory, searches that directory for the blueprint.
    If path_hint is a cycle directory, searches its blueprints/ subdirectory.
    """
    if not path_hint:
        return None
    hint = Path(path_hint)
    if not hint.is_absolute():
        hint = root / hint
    # Direct path to the file
    direct = hint if hint.suffix == ".md" else hint / f"{bp_id}.md"
    if direct.exists():
        return direct
    # hint is a cycle directory
    bp_sub = hint / BLUEPRINTS_DIR / f"{bp_id}.md"
    if bp_sub.exists():
        return bp_sub
    return None


def _read_quality_gates(fm: dict[str, Any]) -> dict[str, bool] | None:
    """Extract quality gates from the Blueprint frontmatter.

    The frontmatter parser flattens multi-line YAML structures into individual
    keys. We check for the expected gate keys directly. If legacy Blueprints
    have the original 6 gates but no learning gate, the learning gate defaults
    to false so they must pass through the new learning contract before ready
    or complete.
    Returns dict of gate_name: bool, or None if no gates found.
    """
    gates = {}
    for name in QUALITY_GATES:
        raw = fm.get(name)
        if raw is not None:
            if isinstance(raw, bool):
                gates[name] = raw
            elif isinstance(raw, str):
                gates[name] = raw.strip().rstrip(",").lower() == "true"
    if not gates:
        return None
    if len(gates) == len(QUALITY_GATES) - 1 and LEARNING_GATE not in gates:
        gates[LEARNING_GATE] = False
    return gates if len(gates) == len(QUALITY_GATES) else None


def _read_quality_gates_section(body: str) -> dict[str, bool] | None:
    """Read quality gates from §18 markdown table (✅/☐)."""
    sec = _section(body, 18)
    if not sec:
        return None
    gates: dict[str, bool] = {}
    for name in QUALITY_GATES:
        m = re.search(rf"\|\s*{re.escape(name)}\s*\|\s*(✅|☐|true|false)\s*\|", sec, re.IGNORECASE)
        if not m:
            continue
        gates[name] = m.group(1) in ("✅", "true", "True")
    return gates if len(gates) == len(QUALITY_GATES) else None


def _render_quality_gates_section(gates: dict[str, bool]) -> str:
    rows = ["| Compuerta | Estado |", "|---|---|"]
    for name in QUALITY_GATES:
        rows.append(f"| {name} | {'✅' if gates.get(name) else '☐'} |")
    return "\n".join(rows)


def _sync_quality_gates_section(body: str, gates: dict[str, bool]) -> str:
    """Replace §18 table with gates state. No-op if section/table missing."""
    sec = _section(body, 18)
    if not sec or "| Compuerta | Estado |" not in sec:
        return body
    new_table = _render_quality_gates_section(gates)
    pattern = r"\| Compuerta \| Estado \|[\s\S]*?(?=\n<!-- /BLP:18 -->|\n>\s*Todas|\n\n<!-- /BLP:18 -->|\Z)"
    new_sec = re.sub(pattern, new_table + "\n", sec, count=1)
    return body.replace(sec, new_sec) if new_sec != sec else body


def _section(body: str, number: int) -> str:
    # BLP-004 D-05: previously used \xdf (ß, U+00DF) which never matched the
    # real § (U+00A7) section marker — leaving completion gates dead.
    match = re.search(rf"## §{number}:.*?(?=\n## §\d+:|$)", body, flags=re.DOTALL)
    return match.group(0) if match else ""


_AC_ID_RE = re.compile(rf"\b{_AC_ID_CORE}\b")
_TASK_ID_RE = re.compile(rf"\b{_TASK_ID_CORE}\b")

_ITEM_ID_CONTRACTS = {
    "task_id": (_TASK_ID_SHAPE, "T-N o T-N.M", "T-1.1"),
    "ac_id": (_AC_ID_SHAPE, "(AC|CA)-N", "AC-01"),
}


def _validate_item_id(kind: str, value: str) -> CortexOUT | None:
    """INVALID_ARGS when *value* is outside the id contract, else None.

    op=add validates the new id before writing: an id that the state trackers
    cannot see (T-N/T-N.M, AC-N/CA-N) is an invisible item. edit/remove only
    look up an existing id and are not re-validated (BLP-015).
    """
    pattern, expected, example = _ITEM_ID_CONTRACTS[kind]
    if pattern.fullmatch(str(value)):
        return None
    return CortexOUT.error(
        f"{kind} {value!r} does not match the id contract "
        f"(expected {expected}, e.g. {example})",
        code="INVALID_ARGS",
        field=kind,
        expected=expected,
        example=example,
    )


def section_conformance(body: str) -> list[str]:
    """Return deterministic section-conformance problems for ready/complete.

    The BLP template declares the expected shape of §12, §14 and §18. A BLP
    can be structurally valid (markers, placeholders) and still be semantically
    empty; this lint catches that class before the contract becomes ready.
    """
    problems: list[str] = []
    if not _AC_ID_RE.search(_section(body, 12)):
        problems.append("§12: no AC-N/CA-N acceptance criterion")
    if not _TASK_ID_RE.search(_section(body, 14)):
        problems.append("§14: no T-N task")
    section_18 = _section(body, 18)
    missing_gates = [
        gate for gate in QUALITY_GATES
        if not re.search(rf"\|\s*{re.escape(gate)}\s*\|", section_18)
    ]
    if missing_gates:
        problems.append(
            "§18: missing quality-gate row(s): " + ", ".join(missing_gates)
        )
    return problems


def _find_ac(body: str, ac_id: str) -> tuple[str, str] | None:
    """Locate an acceptance-criterion line by ID (BLP-004 D-02).

    Supports canonical checkbox items (``- [ ] **AC-01:** ...``) and legacy
    table rows (``| AC-01 | desc | ... | status |``). Returns
    ``(line, format)`` where format is ``"checkbox"`` or ``"table"``,
    or ``None`` when the AC is not present in either format.
    """
    esc = re.escape(ac_id)
    # The id may carry a short annotation before the closing `:**` — e.g.
    # ``**AC-07 (H-06):**`` — which is how a criterion records the finding it
    # traces to. Requiring a bare ``AC-NN:`` made those criteria invisible.
    m = re.search(
        rf"^(- \[[ ~x]\] \*\*{esc}(?:\s*\([^)]*\))?:\*\* .+)$", body, re.MULTILINE
    )
    if m:
        return m.group(1), "checkbox"
    m = re.search(rf"^(\|\s*{esc}\s*\|[^\n]+)$", body, re.MULTILINE)
    if m:
        return m.group(1), "table"
    return None


def _mark_table_ac(line: str, status: str) -> str | None:
    """Rewrite the last cell of a legacy AC table row to ``status``.

    Returns the rewritten row, or None if the row has fewer than 3 cells
    (cannot safely identify the status column).
    """
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) < 3:
        return None
    cells[-1] = status
    return "| " + " | ".join(cells) + " |"


def _unchecked_items(body: str, section_number: int, prefix: str) -> list[str]:
    section = _section(body, section_number)
    items: list[str] = []
    pattern = re.compile(rf"^- \[([ ~x])\] \*\*({prefix}-\d+(?:\.\d+)?):\*\* (.+)$", re.MULTILINE)
    for marker, item_id, title in pattern.findall(section):
        if marker != "x":
            items.append(f"{item_id}: {title.strip()}")
    return items


def _has_required_validation_rows(body: str) -> bool:
    section = _section(body, 13)
    rows = [
        line
        for line in section.splitlines()
        if line.startswith("|")
        and "---" not in line
        and "Tipo" not in line
        and "Type" not in line
        and "_Description_" not in line
    ]
    return bool(rows)


def _missing_required_artifacts(body: str, project_root: Path) -> list[str]:
    section = _section(body, 17)
    missing: list[str] = []
    in_files = False
    for raw_line in section.splitlines():
        line = raw_line.strip()
        lower = line.lower()
        if lower.startswith("archivos modificados") or lower.startswith("files modified"):
            in_files = True
            continue
        if in_files and not line:
            continue
        if in_files and not line.startswith("- "):
            break
        if not in_files or not line.startswith("- "):
            continue
        candidate = line[2:].strip()
        if " " in candidate or not any(sep in candidate for sep in ("/", ".")):
            continue
        if not (project_root / candidate).exists():
            missing.append(candidate)
    return missing


def _validate_execution_complete(body: str, evidence: str | None) -> dict[str, Any]:
    errors: dict[str, Any] = {}
    # ``[~]`` counts as unfinished: a live claim is work in flight, not work done.
    pending_tasks = _unchecked_items(body, 14, "T")
    if pending_tasks:
        errors["missing_tasks"] = pending_tasks
    # A task marked [x] with no done note is a claim of completion nobody can
    # verify — exactly the BLP-004 pattern this Blueprint exists to stop.
    section = _section(body, 14)
    unproven = [
        task_id
        for marker, task_id in re.findall(
            r"^- \[([ ~x])\] \*\*(T-\d+(?:\.\d+)?):\*\*", section, re.MULTILINE
        )
        if marker == "x" and not _task_has_evidence(body, task_id)
    ]
    if unproven:
        errors["tasks_without_evidence"] = sorted(set(unproven))
    if _has_required_validation_rows(body) and not evidence:
        errors["missing_validations"] = ["completion evidence is required for declared validations"]
    return errors



def _has_learning_recorded(root: Path, bp_id: str) -> bool:
    """Return true when any workspace/project identity has an LNG for bp_id.

    Uses IdentityManager for consistent path resolution (BLP-008 GOV-001 P2.3).
    """
    from ...identity import IdentityManager

    im = IdentityManager(project_root=root.parent)
    try:
        identities = im.list_identities()
    except Exception:
        identities = []

    # Also check workspace-level identities
    ws_ids: list[str] = []
    ws_dir = root.parent.parent / ARQUX_DIR / "identities"
    if ws_dir.exists():
        ws_ids = [p.stem for p in ws_dir.glob("*.cortex")
                  if not p.name.endswith(".lessons.cortex")]

    all_identities = list(set(identities + ws_ids))
    needles = {bp_id.lower(), bp_id.lower().replace("-", "_")}
    for identity_name in all_identities:
        # Try IdentityManager first
        try:
            artifact = im.resolve(identity_name)
            text = artifact.payload.lower()
            if "lng:" in text and any(needle in text for needle in needles):
                return True
        except Exception:
            pass
        # Fallback: check workspace identity file directly
        if not is_name_component(identity_name):
            continue
        identity_file = ws_dir / f"{identity_name}.cortex"
        if identity_file.exists():
            try:
                text = identity_file.read_text(encoding="utf-8").lower()
                if "lng:" in text and any(needle in text for needle in needles):
                    return True
            except OSError:
                continue
    return False


def _record_to_brain(root: Path, bp_id: str, outcome: str, evidence: str) -> str | None:
    """Record Blueprint outcome via the unified pulse path (BLP-042).

    GRADIENT-12: routes through ``record_pulse`` so the event lands in the
    session timelog ``$5 EVENTS`` when a session is active, or the legacy
    brain ``PULSE`` fallback — never positionally in ``$7`` (canon
    ACTIVE_CONTEXT).

    Returns the recorded event line, or ``None`` when the write failed —
    the failure is logged (audit B-09: a lost event must not be silent).
    """
    try:
        from ...pulse import record_pulse

        return record_pulse(
            root,
            task_id=bp_id,
            kind="blueprint",
            agent=PermissionContext.from_env().effective_agent,
            payload=f"{bp_id} {outcome}: {evidence}",
        )
    except Exception as exc:
        _log.warning("pulse outcome for %s (%s) was not recorded: %s", bp_id, outcome, exc)
        return None


def _record_bp_evidence(
    root: Path,
    bp_id: str,
    handler: str,
    payload: str,
    *,
    task_id: str | None = None,
    ctx: PermissionContext | None = None,
) -> str | None:
    """Record a blueprint lifecycle event as evidence in brain PULSE.

    Uses append_pulse_to_brain() for consistent formatting with evidence.record handler.
    Returns the event line if successful, ``None`` on failure — and logs it
    so a lost lifecycle event is visible (audit B-09).
    """
    try:
        agent = (ctx or PermissionContext.from_env()).effective_agent
        event_id = record_pulse(
            root,
            task_id=task_id or bp_id,
            kind="blueprint_lifecycle",
            agent=agent,
            payload=f"[{handler}] {payload}",
        )
        return event_id
    except Exception as exc:
        _log.warning(
            "blueprint lifecycle evidence for %s via %s was not recorded: %s",
            bp_id, handler, exc,
        )
        return None


def _prefill_from_context(body: str, root: Path, cycle_id: str) -> str:
    """Pre-fill the Blueprint template with context from brain.cortex and cycle manifest.

    This ensures the draft is immediately readable by the Architect, enabling
    the cyclic maturation interaction to begin immediately — no empty placeholder phase.
    """
    try:
        fm, sections, _ = read_brain(root)

        # Extract knowledge from brain
        focus = sections.get("FOCUS", "").strip()
        knowledge = sections.get("KNOWLEDGE", "").strip()
        lessons = sections.get("LESSONS", "").strip()
        risks_section = sections.get("RISKS", "").strip()

        # Pre-fill §1 Problem Statement with project focus
        if focus:
            focus_line = focus.splitlines()[0] if focus else focus
            placeholder = "_Describe the problem this Blueprint addresses. What evidence exists that it's real?_"
            body = body.replace(placeholder, f"Addresses project focus: {focus_line}\n\n_Describe the specific problem within this scope._")

        # Pre-fill §3 Preconditions with known dependencies from brain knowledge
        if knowledge:
            knw_lines = [l.strip() for l in knowledge.splitlines() if l.strip()][:3]
            pre = "_\n".join(f"- [ ] Dependency identified from project brain: {l}" for l in knw_lines)
            placeholder = "- [ ] _Precondition 1 — verifiable via command or inspection_"
            body = body.replace(placeholder, pre, 1)

        # Pre-fill §4 Guiding Principle with relevant lessons
        if lessons:
            relevant = [l.strip() for l in lessons.splitlines() if l.strip()][:1]
            if relevant:
                placeholder = "_The rule that governs this Blueprint. Executor must follow it without exception._"
                body = body.replace(placeholder, f"Based on project lesson: {relevant[0]}")

        # Pre-fill §15 Risks with known risks from brain
        if risks_section:
            risk_lines = [l.strip() for l in risks_section.splitlines() if l.strip()][:2]
            placeholder = "| R-01 | _Description_ | _Impact_ | _Mitigation_ |"
            if risk_lines:
                body = body.replace(placeholder, f"| R-01 | Inherited from project brain | {risk_lines[0][:60]} | Review |", 1)

    except Exception:
        pass

    # Pre-fill from cycle manifest
    try:
        cycle_mf = root / CYCLES_DIR / cycle_id / "MANIFEST.md"
        if cycle_mf.exists():
            mf_text = cycle_mf.read_text(encoding="utf-8")
            # Extract cycle objectives for §2
            obj_match = re.search(r"CYC-OBJ-\d+:\s*([^\n]+)", mf_text)
            if obj_match:
                placeholder = "_Concrete, verifiable, self-contained. An executor reading only this section should understand what to achieve._"
                body = body.replace(placeholder, f"Contributes to cycle objective: {obj_match.group(1)}\n\n_Describe the specific Blueprint objective._")

            # Extract cycle guidelines for §7 Mandatory Rules
            guide_match = re.findall(r"(\d+\.\s+_[^\n]+_)\s*—\s*([^\n]+)", mf_text)
            if guide_match and len(guide_match) >= 1:
                guideline_text = guide_match[0][1][:100] if guide_match[0][1] else ""
                if guideline_text:
                    placeholder = "1. _Rule 1"
                    body = body.replace(placeholder, f"1. From cycle guideline: {guideline_text}\n2. _Rule 2", 1)
    except Exception:
        pass

    return body


# ---------------------------------------------------------------------------
# Item state guards (issues 2026-12-11, Mesa_de_entrada_AI)
# ---------------------------------------------------------------------------

_TASK_STATE_RE = re.compile(
    r"^- \[(?P<marker>[ ~x])\] \*\*(?P<task_id>" + _TASK_ID_CORE + r"):\*\*",
    re.MULTILINE,
)
_AC_CHECKBOX_STATE_RE = re.compile(
    r"^- \[(?P<marker>[ ~x])\] \*\*(?P<ac_id>" + _AC_ID_CORE + r")(?:\s*\([^)]*\))?:\*\*",
    re.MULTILINE,
)
_AC_TABLE_STATE_RE = re.compile(
    r"^\|\s*(?P<ac_id>" + _AC_ID_CORE + r")\s*\|[^\n]*\|\s*(?P<status>[^|\s][^|]*?)\s*\|\s*$",
    re.MULTILINE,
)
_BLOCK_NOTE_RE = re.compile(r"^>\s*\[[^\]]+\]")
_PRECOND_STATE_RE = re.compile(
    r"^\s*-\s*\[(?P<marker>[ ~x])\]\s+(?P<text>.+)$", re.MULTILINE
)


def _task_markers(section: str) -> dict[str, str]:
    return {m.group("task_id"): m.group("marker") for m in _TASK_STATE_RE.finditer(section)}


def _ac_states(section: str) -> dict[str, str]:
    states: dict[str, str] = {}
    for m in _AC_CHECKBOX_STATE_RE.finditer(section):
        if m.group("marker") != " ":
            states[m.group("ac_id")] = m.group("marker")
    for m in _AC_TABLE_STATE_RE.finditer(section):
        status = m.group("status").strip().lower()
        if status in ("verified", "failed"):
            states[m.group("ac_id")] = status
    return states


def section_state_losses(old_section: str, new_section: str, section_num: str) -> list[dict[str, str]]:
    """Per-item state that a full-section rewrite would silently erase.

    Protects the evidence written by ``blueprint.task``/``blueprint.ac`` and
    the annotation notes under items (claim/done/verified/FAIL/progress) when a
    whole section is replaced (issues 2026-12-11, Mesa_de_entrada_AI).
    """
    losses: list[dict[str, str]] = []
    new_lines = {ln.strip() for ln in new_section.splitlines() if ln.strip()}

    for line in old_section.splitlines():
        note = line.strip()
        if _BLOCK_NOTE_RE.match(note) and note not in new_lines:
            losses.append({"kind": "note", "detail": note[:200]})

    old_tasks = _task_markers(old_section)
    new_tasks = _task_markers(new_section)
    for tid, marker in old_tasks.items():
        if marker == " ":
            continue
        new_marker = new_tasks.get(tid)
        if new_marker is None:
            losses.append({
                "kind": "task_state", "item": tid,
                "detail": f"{tid} with state [{marker}] removed",
            })
        elif new_marker == " " or (marker == "x" and new_marker != "x"):
            losses.append({
                "kind": "task_state", "item": tid,
                "detail": f"{tid} state [{marker}] -> [{new_marker}]",
            })

    old_acs = _ac_states(old_section)
    new_acs = _ac_states(new_section)
    for aid, state in old_acs.items():
        if new_acs.get(aid) != state:
            losses.append({
                "kind": "ac_state", "item": aid,
                "detail": f"{aid} state {state} lost",
            })

    if str(section_num) == "3":
        new_pre = {
            m.group("text").strip(): m.group("marker")
            for m in _PRECOND_STATE_RE.finditer(new_section)
        }
        for m in _PRECOND_STATE_RE.finditer(old_section):
            if m.group("marker") == "x":
                text = m.group("text").strip()
                if new_pre.get(text) != "x":
                    losses.append({"kind": "precondition", "detail": text[:200]})
    return losses


def section_hashes(body: str) -> dict[str, str]:
    """sha256 of each marked section body, keyed by its marker id (e.g. '14')."""
    from ...core.protocol import content_sha256

    out: dict[str, str] = {}
    for m in re.finditer(
        r"<!--\s*BLP:([\w.]+)\s*-->(.*?)<!--\s*/BLP:\1\s*-->", body, re.DOTALL
    ):
        out[m.group(1)] = content_sha256(m.group(2).strip())
    return out


def _cross_agent_notice(
    fm: dict[str, Any],
    ctx: PermissionContext | None,
    bp_id: str,
    root: Path,
) -> tuple[bool, list[str]]:
    """(is_cross, warning) when an in_progress BLP is edited off its executor.

    A warning, not a refusal: the governor edits progress notes and certifies
    ACs during execution (issues 2026-12-11). The hard guard is state loss.
    """
    if _effective_status(fm) != BP_IN_PROGRESS:
        return False, []
    caller = (ctx or PermissionContext.from_env(project_root=root)).effective_agent
    executor = str(fm.get("executor", "") or "").strip()
    if not (executor and caller):
        return False, []
    caller_clean = caller.strip()
    if caller_clean.lower() in ("", "anonymous"):
        return False, []
    if caller_clean.casefold() == executor.strip().casefold():
        return False, []
    return True, [
        f"CROSS_AGENT_EDIT: blueprint {bp_id} is in_progress under executor "
        f"{executor}; caller {caller_clean} is not the executor — recorded as a "
        "cross-agent edit"
    ]


_INLINE_BLP_MARKER_RE = re.compile(r"<!-+\s*/?\s*BLP\s*:", re.IGNORECASE)
_INLINE_MD_SECTION_RE = re.compile(
    r"#{1,6}[^\S\n]*[\u200b-\u200f\u2060\ufeff]*[^\S\n]*§"
)


def inline_item_text_problem(value: str | None, *, field: str = "title") -> str | None:
    """Reason why *value* cannot be written as a one-line item text, or None.

    Item ops write free text into a single checklist line; a newline or a
    ``<!-- BLP`` marker / ``## §N:`` header inside it would inject document
    structure (shadowing sections or flipping quality gates) while passing
    the marker-set invariant.
    """
    text = str(value or "")
    if "\n" in text or "\r" in text:
        return (
            f"{field} must be a single line — newlines would break section "
            "parsing and the document structure"
        )
    if _INLINE_BLP_MARKER_RE.search(text) or _INLINE_MD_SECTION_RE.search(text):
        return (
            f"{field} must not contain '<!-- BLP' markers or '## §' headers "
            "(blueprint.* manages them)"
        )
    return None
