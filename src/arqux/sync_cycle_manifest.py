"""Cycle MANIFEST derivation — §6 BLP index, §7 metrics, frontmatter.

A cycle manifest is a derived document: §§6-7 are regenerated from the cycle's
blueprints and tasks, and the frontmatter (status, governor, quality gates) is
synchronized with them. Two invariants protect operator content (BLP-005
CA-19):

* only the body between ``<!-- CYCLE:N -->`` markers is replaced, so the
  section stays parseable and the next reconcile finds it again;
* an ``<!-- OPERATOR -->`` block survives regeneration, and content derived
  from a blueprint can never open one (Heimdall R-3) — a title must not become
  permanent manifest text.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .sync_metrics import _read_task_status


def _fm_val(fm_text: str, key: str) -> str:
    """Extract a frontmatter scalar by key (quote-tolerant — BLP-003 F-5)."""
    m = re.search(rf"^{re.escape(key)}:\s*(.*)$", fm_text, re.MULTILINE)
    if not m:
        return ""
    val = m.group(1).strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        val = val[1:-1]
    return val


def _body_title(body: str | None) -> str:
    """Extract a Blueprint title from the body (BLP:TITLE marker or heading).

    Mirrors ``blueprint._read._body_title`` (kept local to avoid a circular
    import between ``sync`` and the blueprint package — BLP-003 F-2).
    """
    text = body or ""
    marker = re.search(
        r"<!--\s*BLP:TITLE\s*-->(.*?)<!--\s*/BLP:TITLE\s*-->",
        text,
        re.DOTALL | re.IGNORECASE,
    )
    if marker:
        for line in marker.group(1).splitlines():
            line = line.strip()
            if not line:
                continue
            m = re.match(r"^#?\s*BLP-\d+:\s*(.*)$", line)
            if m and m.group(1).strip():
                return m.group(1).strip()
            return line.lstrip("#").strip()
    heading = re.search(r"^#\s+BLP-\d+:\s*(.+?)\s*$", text, re.MULTILINE)
    if heading and heading.group(1).strip():
        return heading.group(1).strip()
    return ""


# Cycle MANIFEST quality-gate keys (mirror CYCLE_MANIFEST_TEMPLATE.md).
MANIFEST_GATE_KEYS = [
    "has_clear_purpose",
    "has_explicit_scope",
    "has_measurable_objectives",
    "has_operational_guidelines",
    "has_control_points",
    "aligns_with_project",
]


def _split_frontmatter(text: str) -> tuple[str | None, str]:
    """Split a markdown file into (frontmatter_text, body) (BLP-003)."""
    if not text.startswith("---"):
        return None, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, text
    return parts[1].strip("\n"), parts[2]


def _set_fm_scalar(fm_text: str, key: str, value: str) -> str:
    """Set/replace a scalar frontmatter field as a quoted value (BLP-003)."""
    pattern = rf"(?m)^{re.escape(key)}:\s*.*$"
    repl = f'{key}: "{value}"'
    if re.search(pattern, fm_text):
        # lambda replacement keeps backslashes in *value* literal (H-F8).
        return re.sub(pattern, lambda _m: repl, fm_text, count=1)
    return fm_text.rstrip("\n") + f"\n{repl}\n"


def _read_gate_table(text: str, keys: list[str]) -> dict[str, bool]:
    """Read boolean quality gates from a markdown table by key (BLP-003)."""
    gates: dict[str, bool] = {}
    for key in keys:
        m = re.search(rf"\|\s*{re.escape(key)}\s*\|\s*([^|]*)\|", text or "")
        gates[key] = bool(m and "\u2705" in m.group(1))
    return gates


def _write_gate_block(
    fm_text: str, gates: dict[str, bool], key: str = "quality_gates@"
) -> str:
    """Replace/insert the ``quality_gates@`` block, cleaning legacy forms.

    Handles both the canonical multi-line block (``key: { ... }``) and the
    legacy flattened form written by older writers (``key: "{"`` followed by
    orphan ``has_*: "false,"`` lines), without leaving duplicate keys (BLP-003).
    """
    gate_names = set(gates)
    new_block = [f"{key}: {{"]
    for gate_key, gate_val in gates.items():
        new_block.append(f"  {gate_key}: {'true' if gate_val else 'false'},")
    new_block.append("}")

    lines = fm_text.split("\n")
    out: list[str] = []
    i = 0
    replaced = False
    while i < len(lines):
        line = lines[i]
        if not replaced and line.strip().startswith(f"{key}:"):
            opens_block = line.rstrip().endswith("{")
            i += 1
            # Consume only the declared block: indented lines + closing brace
            # when it opens a block, or orphan flat gate lines in the legacy
            # (quoted `"{"`) form. Never eat unrelated indented keys (F-3).
            while i < len(lines):
                stripped = lines[i].strip()
                if not stripped:
                    if opens_block:
                        i += 1
                        continue
                    break
                head = stripped.split(":", 1)[0].strip() if ":" in stripped else ""
                if opens_block:
                    if stripped == "}" or lines[i][:1] in (" ", "\t"):
                        i += 1
                        if stripped == "}":
                            break
                        continue
                    break
                if head in gate_names:
                    i += 1
                    continue
                if stripped == "}":
                    i += 1
                    break
                break
            out.extend(new_block)
            replaced = True
            continue
        out.append(line)
        i += 1

    if not replaced:
        out.extend(new_block)
    return "\n".join(out)


def _resolve_governor(project_root: Path) -> str:
    """Resolve the project governor from brain.cortex ``$1/IDN`` (best-effort)."""
    try:
        from arqux.state import crud_read

        brain_path = project_root / ".arqux" / "brain.cortex"
        if brain_path.exists():
            read = crud_read(brain_path, "$1/IDN:governor")
            for entry in read.get("entries", []):
                gov = (entry.get("value") or {}).get("governor")
                if gov:
                    return str(gov)
    except Exception:
        pass
    return ""


def _read_blp_objective(text: str) -> str:
    """Extract the cycle objective a blueprint declares, if any.

    BLP-005 CA-19, hardened after Heimdall V-6. Only a *declaration*
    counts: the ``objetivo``/``objective`` frontmatter key, or an explicit
    ``*Objetivo:*`` line in the body. Free prose is never scanned.

    The previous version searched the whole document for ``CYC-OBJ-N``,
    so a blueprint stating "this does NOT address CYC-OBJ-7" was recorded
    as serving CYC-OBJ-7. An index that guesses is worse than one that
    admits ignorance, because the guess looks exactly like a truth.
    """
    fm_match = re.search(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    if fm_match:
        raw = _fm_val(fm_match.group(1), "objetivo") or _fm_val(
            fm_match.group(1), "objective"
        )
        if raw:
            return raw.strip()
    declared = re.search(
        r"^\s*\*\s*Objetivo\s*:\s*\*?\s*(CYC-OBJ-\d+)", text, re.MULTILINE | re.IGNORECASE
    )
    return declared.group(1) if declared else ""


_OPERATOR_BLOCK_RE = re.compile(
    r"<!--\s*OPERATOR\s*-->.*?<!--\s*/OPERATOR\s*-->", re.DOTALL
)


def _cell(value: str) -> str:
    """Make a value safe to interpolate into a derived manifest table.

    BLP-005 V-8 (Heimdall R-3, CRITICO). A blueprint title carrying
    ``<!-- OPERATOR --> ... <!-- /OPERATOR -->`` was written into the §6
    index verbatim. Because the reconciler preserves the operator block,
    that injection became permanent and read as if the Architect had
    written it. Any content derived from a blueprint must therefore lose
    its ability to open a marker.

    Comment delimiters are removed rather than escaped: a governance table
    has no legitimate use for them, and leaving the text visible keeps the
    index honest about what it contains.

    Args:
        value: Raw cell text.

    Returns:
        The text with comment delimiters removed and pipes escaped.
    """
    text = re.sub(r"<!--.*?-->", " ", value, flags=re.DOTALL)
    text = re.sub(r"<!--|-->", "", text)
    text = text.replace("|", "\\|")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _operator_block(existing: str) -> str:
    """Return the operator's preserved block from a section being rebuilt.

    BLP-005 CA-19, hardened after Heimdall V-7. §6 and §7 are derived: the
    reconciler regenerates them wholesale, so anything an operator wrote
    between the markers used to vanish without warning. Rather than
    document the loss, the section now carries an explicit block that
    survives regeneration:

    ``<!-- OPERATOR --> ... <!-- /OPERATOR -->``

    The operator opts in by delimiting their note. Everything outside the
    pair stays derived, so the section cannot quietly accumulate state
    that the filesystem no longer reflects.

    A block sitting inside a table row is refused outright. That is where
    an injected one lands, and it is how Heimdall R-3 turned a blueprint
    title into permanent manifest content.
    """
    found = _OPERATOR_BLOCK_RE.search(existing)
    if not found:
        return ""
    line_start = existing.rfind("\n", 0, found.start()) + 1
    if existing[line_start:found.start()].lstrip().startswith("|"):
        return ""
    return "\n\n" + found.group(0)


def _replace_marked_section(text: str, number: int, body: str) -> str:
    """Replace the content of ``§N`` without destroying its markers.

    BLP-005 CA-19. Two cases:

    * **Marked section** — the manifest declares
      ``<!-- CYCLE:N --> ... <!-- /CYCLE:N -->``. Only the text between
      the pair is replaced; both markers survive, so the section stays
      parseable and the next reconcile can find it again.
    * **Unmarked section** — fall back to the header-to-next-header span,
      which is the pre-existing behaviour.

    Args:
        text: Manifest body.
        number: Section number.
        body: Replacement content.

    Returns:
        The text with the section body replaced.
    """
    marked = re.compile(
        rf"(<!--\s*CYCLE:{number}\s*-->)(.*?)(<!--\s*/CYCLE:{number}\s*-->)",
        re.DOTALL,
    )
    if marked.search(text):
        return marked.sub(
            lambda m: m.group(1)
            + "\n"
            + body
            + _operator_block(m.group(2))
            + "\n"
            + m.group(3),
            text,
            count=1,
        )

    plain = re.compile(
        rf"(## §{number}:[^\n]*\n)(?:.*?)(?=\n## §\d+:|\Z)",
        re.DOTALL,
    )
    return plain.sub(lambda m: m.group(1) + "\n" + body + "\n", text, count=1)


def _scan_cycle_blueprints(
    bp_dir: Path,
) -> tuple[dict[str, int], list[dict[str, str]]]:
    """Scan this cycle's BLPs: status counts and §6 index rows."""
    bp_counts: dict[str, int] = {}
    bp_rows: list[dict[str, str]] = []

    if bp_dir.is_dir():
        for bp_file in sorted(bp_dir.glob("BLP-*.md")):
            try:
                text = bp_file.read_text(encoding="utf-8")
                fm_match = re.search(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
                if not fm_match:
                    continue
                fm_text = fm_match.group(1)

                bp_id = _fm_val(fm_text, "blueprint_id") or bp_file.stem
                title = _fm_val(fm_text, "title") or _body_title(text)
                status = _fm_val(fm_text, "status") or "draft"
                priority = _fm_val(fm_text, "priority") or "medium"
                governor = _fm_val(fm_text, "governor") or ""

                bp_counts[status] = bp_counts.get(status, 0) + 1
                display_title = (title[:60] + "...") if len(title) > 60 else title

                bp_rows.append({
                    "id": bp_id,
                    "title": display_title,
                    "status": status,
                    "priority": priority,
                    "governor": governor,
                    # BLP-005 CA-19: read the declared cycle objective so the
                    # index can link each blueprint back to §3.
                    "objective": _read_blp_objective(text),
                })
            except Exception:
                continue
    return bp_counts, bp_rows


def _scan_cycle_tasks(tasks_dir: Path) -> dict[str, int]:
    """Count this cycle's task files by status."""
    task_counts: dict[str, int] = {}
    if tasks_dir.is_dir():
        for tfile in sorted(tasks_dir.glob("*.cortex")):
            status = _read_task_status(tfile)
            if status:
                task_counts[status] = task_counts.get(status, 0) + 1
    return task_counts


def _build_blp_index(bp_rows: list[dict[str, str]]) -> str:
    """Build the §6 BLP index table.

    BLP-005 CA-19: the index carries the Objetivo column so §6 links each
    blueprint to the cycle objective it serves. Losing it disconnects the
    index from §3 and breaks the loop's objective selector.
    """
    table_rows = []
    for row in bp_rows:
        te = _cell(row["title"])
        table_rows.append(
            f"| {row['id']} | {te} | {_cell(row['status'])} | {_cell(row['priority'])} "
            f"| {_cell(row['objective']) or '—'} | {_cell(row['governor'])} |"
        )
    table_header = (
        "| BLP ID | Título | Estado | Prioridad | Objetivo | Gobernador |\n"
        "|---|---|---|---|---|---|"
    )
    return (
        table_header + "\n" + "\n".join(table_rows)
        if table_rows
        else table_header + "\n| _— | _Sin BLPs en este ciclo_ | _ | _ | _ | _ |"
    )


def _build_cycle_metrics(
    bp_counts: dict[str, int],
    task_counts: dict[str, int],
    total_blps: int,
    total_tasks: int,
) -> str:
    """Build the §7 metrics block (blueprint and task counts)."""
    order = ["draft", "defined", "ready", "in_progress",
             "review", "done", "cancelled", "blocked"]

    labels = {
        "draft": "Draft", "defined": "Definido", "ready": "Ready",
        "in_progress": "En Progreso", "review": "Review", "done": "Done",
        "cancelled": "Cancelado", "blocked": "Bloqueado",
    }
    parts = []
    for s in order:
        c = bp_counts.get(s, 0)
        parts.append(f"**{labels[s]}:** {c}")

    progress_pct = 0
    if total_blps > 0:
        done_or_blocked = bp_counts.get("done", 0) + bp_counts.get("cancelled", 0)
        progress_pct = round(done_or_blocked / total_blps * 100)

    section_7 = (
        f"**Total Blueprints:** {total_blps} | "
        + " | ".join(parts)
        + f"\n**Progreso:** {progress_pct}%"
    )
    if total_tasks > 0:
        t_labels = {
            "open": "Abiertas", "draft": "Borrador", "in_progress": "En Progreso",
            "done": "Completadas", "blocked": "Bloqueadas",
            "cancelled": "Canceladas", "review": "Review",
        }
        t_parts = []
        for s in ["open", "draft", "in_progress", "done", "blocked",
                  "cancelled", "review"]:
            c = task_counts.get(s, 0)
            t_parts.append(f"**{t_labels[s]}:** {c}")
        section_7 += f"\n**Total Tareas:** {total_tasks} | " + " | ".join(t_parts)
    return section_7


def _sync_manifest_frontmatter(
    fm_text: str,
    m_body: str,
    bp_counts: dict[str, int],
    project_root: Path,
    ts: str,
) -> str:
    """BLP-003: synchronize the MANIFEST frontmatter with reality."""
    # Preserve terminal/operator states (closed, active).
    if _fm_val(fm_text, "status") not in ("closed", "active"):
        active = any(
            bp_counts.get(s, 0)
            for s in ("ready", "in_progress", "review", "done")
        )
        fm_text = _set_fm_scalar(
            fm_text, "status", "active" if active else "draft"
        )
    governor = _fm_val(fm_text, "governor")
    if not governor or governor.lower() == "anonymous":
        governor = _resolve_governor(project_root)
    if governor:
        fm_text = _set_fm_scalar(fm_text, "governor", governor)
    if not _fm_val(fm_text, "project_ref"):
        fm_text = _set_fm_scalar(fm_text, "project_ref", project_root.name)
    fm_text = _set_fm_scalar(fm_text, "updated_at", ts)

    # Only touch quality_gates@ when §9 actually declares gate rows.
    m9 = re.search(r"## §9:.*?(?=\n## §10:|\Z)", m_body, re.DOTALL)
    m9_text = m9.group(0) if m9 else ""
    if any(
        re.search(rf"\|\s*{re.escape(k)}\s*\|", m9_text)
        for k in MANIFEST_GATE_KEYS
    ):
        fm_text = _write_gate_block(
            fm_text, _read_gate_table(m9_text, MANIFEST_GATE_KEYS)
        )
    return fm_text


def _rewrite_manifest(
    manifest_path: Path,
    section_6: str,
    section_7: str,
    bp_counts: dict[str, int],
    project_root: Path,
    ts: str,
    result: dict[str, Any],
) -> None:
    """Step 5 — rewrite MANIFEST.md §6/§7 and its frontmatter.

    T-024: the rewrite is a read-modify-write of a governed artifact — it
    runs under the manifest lock and persists atomically, so a reconcile
    can never clobber a concurrent ``cycle.update`` with stale text.
    """
    from .concurrency import reentrant_file_lock
    from .cortex.atomic import atomic_write_text

    try:
        with reentrant_file_lock(manifest_path.with_name(manifest_path.name + ".lock")):
            manifest_text = manifest_path.read_text(encoding="utf-8")

            # BLP-005 CA-19: replace only the content between the section's
            # markers. The previous regex spanned from the header to the next
            # ``## §N``, which swallowed the closing ``<!-- /CYCLE:N -->`` and
            # any prose the blueprint had placed in the section, leaving the
            # manifest structurally invalid after every reconcile.
            manifest_text = _replace_marked_section(manifest_text, 6, section_6)
            manifest_text = _replace_marked_section(manifest_text, 7, section_7)

            # BLP-003: synchronize the MANIFEST frontmatter with reality.
            fm_text, m_body = _split_frontmatter(manifest_text)
            if fm_text is not None:
                fm_text = _sync_manifest_frontmatter(
                    fm_text, m_body, bp_counts, project_root, ts
                )
                manifest_text = f"---\n{fm_text}\n---{m_body}"

            atomic_write_text(manifest_text, str(manifest_path))
            result["reconciled"] = True
            result["updated_at"] = ts

    except Exception as e:
        result["errors"].append(f"Failed to write MANIFEST.md: {e}")
