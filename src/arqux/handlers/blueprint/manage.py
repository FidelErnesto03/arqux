"""Blueprint management handlers.

Simplified: update, task
"""

from __future__ import annotations

import re
from pathlib import Path

from ... import config as runtime_config
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext, enforce_ctx
from ...sync import _read_gate_table
from ._helpers import (
    BP_DONE,
    BP_DRAFT,
    BP_IN_PROGRESS,
    BP_READY,
    QUALITY_GATES,
    TASK_LINE_RE,
    AmbiguousBlueprint,
    BlueprintCycleClosed,
    _cross_agent_notice,
    _effective_status,
    _find_blueprint,
    _now_iso,
    _parse_claims,
    _read_blueprint,
    _record_bp_evidence,
    _require_writable_cycle,
    _resolve_root,
    _section,
    _task_block,
    _task_has_evidence,
    _validate_item_id,
    _write_blueprint,
    inline_item_text_problem,
    section_hashes,
    section_state_losses,
)
from ._read import _body_title


def _append_progress_note(body: str, note_line: str) -> str:
    """Insert a progress note INSIDE a section, never past the last marker.

    BLP-006 (Heimdall audit): appending at the end of the body placed the note
    outside every ``<!-- BLP:N -->`` block. It was still readable by a human,
    but a section-aware reader — which is how the blueprint is parsed — never
    saw it. Progress belongs to §14 (tasks) and, failing that, to §17.

    Appending after the last closer is the fallback of last resort and only
    applies to a body that has no recognizable section at all.
    """
    for section_id in (14, 17):
        closer = f"<!-- /BLP:{section_id} -->"
        index = body.find(closer)
        if index == -1:
            continue
        before = body[:index].rstrip()
        after = body[index:]
        return f"{before}\n\n{note_line}\n{after}"
    return f"{body.rstrip()}\n\n{note_line}"


def _markers_balanced(body: str) -> bool:
    """True when every ``<!-- BLP:N -->`` opener has a matching closer (BLP-014)."""
    opens = len(re.findall(r"<!--\s*BLP:[\w.]+\s*-->", body))
    closes = len(re.findall(r"<!--\s*/BLP:[\w.]+\s*-->", body))
    return opens == closes


# Any BLP marker (opener or closer), tolerant to whitespace, extra dashes and a
# space before the colon (BLP-014, N13).
_BLP_MARKER_RE = re.compile(r"<!-+\s*/?\s*BLP\s*:", re.IGNORECASE)
# Opener markers only, for the marker-set invariant.
_BLP_OPEN_RE = re.compile(r"<!--\s*BLP:[\w.]+\s*-->")

# E-2073: semantic shape guards — task checklists live in §14 (Tareas) and
# acceptance-criteria rows in §12 (Criterios de Aceptación).
_TASK_LINE_RE = re.compile(r"^\s*[-*+]\s+\[[ ~x]\]\s+\*{0,2}T-\d+(?:\.\d+)?", re.MULTILINE)
_AC_ROW_RE = re.compile(r"(^\s*\|[^\n|]*\bAC-\d+|^\s*[-*+]\s+AC-\d+)", re.MULTILINE)


def _section_of_offset(body: str, pos: int) -> str:
    """Number of the ``<!-- BLP:N -->`` section enclosing *pos* (E-2073)."""
    sec = "?"
    for m in re.finditer(r"<!--\s*BLP:([\w.]+)\s*-->", body):
        if m.start() <= pos:
            sec = m.group(1)
        else:
            break
    return sec
# Any markdown header carrying a § section marker (`##§`, `#  §`, ZWSP, ...).
_MD_SECTION_RE = re.compile(r"#{1,6}[^\S\n]*[\u200b-\u200f\u2060\ufeff]*[^\S\n]*§")

# §3 precondition checkbox lines only — prose and headers are never items
# (BLP-013). Same shape as ``_PRECOND_STATE_RE`` in _helpers.
_PRECOND_LINE_RE = re.compile(r"^\s*-\s*\[(?P<marker>[ ~x])\]\s+(?P<text>.+)$")


def _find_precond_matches(
    lines: list[str], needle: str | None
) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """Return ``(exact, substring)`` matches for *needle* among §3 checkbox lines.

    ``exact`` compares the item text (trimmed, casefolded) with the needle;
    ``substring`` is the legacy containment search over the checkbox line.
    Prose is ignored, so a needle that only appears in a note matches nothing
    instead of steering an item operation (BLP-013).
    """
    low = (needle or "").strip().casefold()
    exact: list[tuple[int, str]] = []
    substring: list[tuple[int, str]] = []
    if not low:
        return exact, substring
    for idx, line in enumerate(lines):
        match = _PRECOND_LINE_RE.match(line)
        if not match:
            continue
        text = match.group("text").strip()
        if text.casefold() == low:
            exact.append((idx, text))
        elif low in line.casefold():
            substring.append((idx, text))
    return exact, substring

# ---------------------------------------------------------------------------
# blueprint.update
# ---------------------------------------------------------------------------


def update_blueprint(
    bp_id: str,
    note: str | None = None,
    section: str | None = None,
    content: str | None = None,
    puml: str | None = None,
    path: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
    force: bool = False,
    expected_hash: str | None = None,
    op: str | None = None,
    item_id: str | None = None,
    title: str | None = None,
) -> CortexOUT:
    """Update Blueprint progress (note), refine a section or edit one precondition.

    Guards (issues 2026-12-11): a full-section rewrite refuses
    (ITEM_STATE_WOULD_BE_LOST) when it would erase task/AC/precondition state or
    annotation notes unless force=true; a cross-agent edit while in_progress is
    flagged (CROSS_AGENT_EDIT warning + pulse); expected_hash rejects a stale
    write (STALE_SECTION). ``op`` edits one §3 precondition without touching any
    other item.
    """
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")
    if body is None:
        return CortexOUT.error(
            f"blueprint {bp_id} has no body", code="INTERNAL_STATE"
        )

    # --- Cross-agent notice (issues 2026-12-11) -----------------------------
    # A warning, not a refusal: the governor edits progress notes and certifies
    # ACs during execution. The hard guard is the state-loss check below.
    from ...core.protocol import content_sha256

    caller = (ctx or PermissionContext.from_env(project_root=root)).effective_agent
    executor = str(fm.get("executor", "") or "").strip()
    cross_agent, cross_agent_warnings = _cross_agent_notice(fm, ctx, bp_id, root)

    # --- Optimistic concurrency (STALE_SECTION) ----------------------------
    if expected_hash:
        current_body_hash = content_sha256(body.strip())
        acceptable = {current_body_hash}
        if section:
            sec_key = section.lstrip("§").strip()
            if sec_key.startswith("BLP:"):
                sec_key = sec_key[4:]
            sec_hash = section_hashes(body).get(sec_key)
            if sec_hash:
                acceptable.add(sec_hash)
        if expected_hash.strip() not in acceptable:
            return CortexOUT.error(
                f"blueprint {bp_id} changed since it was read: expected_hash does "
                "not match the current body/section hash (STALE_SECTION)",
                code="STALE_SECTION",
                expected_hash=expected_hash.strip(),
                body_hash=current_body_hash,
            )

    fm["updated_at"] = _now_iso()
    markers_before = frozenset(re.findall(_BLP_OPEN_RE, body))

    forced_loss: list[dict[str, str]] = []
    section_content: str | None = None

    # --- §3 precondition item operations (never touch other items) ---------
    if op:
        if op not in ("add", "edit", "check", "uncheck", "remove"):
            return CortexOUT.error(
                "op must be one of add|edit|check|uncheck|remove for §3 preconditions",
                code="INVALID_ARGS",
            )
        if section and section.lstrip("§").strip().replace("BLP:", "") != "3":
            return CortexOUT.error(
                "item-level op is defined for §3 preconditions; use "
                "blueprint.task / blueprint.ac for tasks and ACs",
                code="INVALID_ARGS",
            )
        sec_open, sec_close = "<!-- BLP:3 -->", "<!-- /BLP:3 -->"
        if sec_open not in body or sec_close not in body:
            return CortexOUT.error("section 3 not found via marker pair", code="NOT_FOUND")
        start = body.index(sec_open) + len(sec_open)
        end = body.index(sec_close, start)
        lines = body[start:end].splitlines()

        if op == "add":
            text = (title or item_id or "").strip()
            if not text:
                return CortexOUT.error(
                    "op=add requires title (the precondition text)", code="INVALID_ARGS"
                )
            problem = inline_item_text_problem(text, field="title")
            if problem:
                return CortexOUT.error(problem, code="INVALID_ARGS")
            insert_at = len(lines)
            while insert_at > 0 and lines[insert_at - 1].strip() == "":
                insert_at -= 1
            lines.insert(insert_at, f"- [ ] {text}")
        else:
            needle = item_id or title
            exact, substring = _find_precond_matches(lines, needle)
            matches = exact or substring
            if not matches:
                return CortexOUT.error(
                    f"precondition {item_id!r} not found in §3", code="NOT_FOUND"
                )
            if len(matches) > 1:
                # Fail closed: an ambiguous needle never edits "the first" item.
                max_candidates = int(
                    runtime_config.get("loops.max_ambiguous_candidates", path=str(root))
                )
                candidates = [
                    {"line": idx + 1, "text": text}
                    for idx, text in matches[:max_candidates]
                ]
                return CortexOUT.error(
                    f"precondition needle {needle!r} matches {len(matches)} items "
                    "in §3 — refine item_id with the full precondition text",
                    code="AMBIGUOUS_ITEM",
                    candidates=candidates,
                    missing_step="item_id",
                    next_command=(
                        f"blueprint.update(bp_id='{bp_id}', op='{op}', "
                        f"item_id='{matches[0][1]}')"
                    ),
                )
            idx = matches[0][0]
            line = lines[idx]
            marker_m = re.match(r"^(\s*-\s*\[)([ ~x])(\])", line)
            if not marker_m:
                return CortexOUT.error(
                    "matched line in §3 is not a checkbox precondition",
                    code="INVALID_STATE",
                )
            marker = marker_m.group(2)
            text = line[marker_m.end():].strip()
            if op == "edit":
                new_text = (title or "").strip()
                if not new_text:
                    return CortexOUT.error(
                        "op=edit requires title (the new text)", code="INVALID_ARGS"
                    )
                problem = inline_item_text_problem(new_text, field="title")
                if problem:
                    return CortexOUT.error(problem, code="INVALID_ARGS")
                lines[idx] = line[:marker_m.end()] + f" {new_text}"
            elif op in ("check", "uncheck"):
                new_marker = "x" if op == "check" else " "
                lines[idx] = line[:marker_m.start(2)] + new_marker + line[marker_m.end(2):]
            elif op == "remove":
                if marker == "x" and not force:
                    return CortexOUT.error(
                        "cannot remove a checked precondition without force=true",
                        code="ITEM_STATE_WOULD_BE_LOST",
                        lost=[{"kind": "precondition", "detail": text[:200]}],
                    )
                if marker == "x":
                    forced_loss.append({"kind": "precondition", "detail": text[:200]})
                del lines[idx]

        body = body[:start] + "\n".join(lines) + body[end:]

    # Section refinement takes priority over note
    if section and not op:
        sec_input = section.lstrip("§").strip()

        # Build replacement content
        if puml:
            section_content = f"{content or ''}\n\n```puml\n{puml}\n```"
        elif content:
            section_content = content.strip()
        else:
            return CortexOUT.error(
                "section requires 'content' or 'puml' parameter",
                code="INVALID_ARGS",
            )

        # Resolve marker ID: accept "BLP:3" directly, or derive "3" → "BLP:3"
        if sec_input.startswith("BLP:"):
            marker_id = sec_input
            sec_num = sec_input.replace("BLP:", "")
        else:
            sec_num = sec_input
            marker_id = f"BLP:{sec_num}"

        # BLP-014: the handler owns the markers and section headers. Reject any
        # BLP marker (opener/closer) and any '## §' header except a single
        # leading one whose number matches the target section.
        if _BLP_MARKER_RE.search(section_content):
            return CortexOUT.error(
                "section content must not contain '<!-- BLP' markers "
                "(blueprint.update manages them)",
                code="INVALID_ARGS",
            )
        md_headers = _MD_SECTION_RE.findall(section_content)
        if md_headers:
            # Only the exact canonical leading ``## §N:`` (the form the Updater
            # recognises) whose N matches the target section is allowed.
            expected = f"## §{sec_num}:"
            if not (len(md_headers) == 1 and section_content.startswith(expected)):
                return CortexOUT.error(
                    "section content may contain at most one leading '## §N:' header "
                    "whose N matches the target section",
                    code="INVALID_ARGS",
                )

        # E-2073: reject content whose shape belongs to a different section.
        # Writing tasks into §7, risks into §9 or ACs into §10 left a
        # structurally invalid blueprint that the handlers could not serve.
        if sec_num != "14" and _TASK_LINE_RE.search(section_content):
            return CortexOUT.error(
                f"task checklist lines (T-N.N) belong to §14, not §{sec_num}",
                code="INVALID_ARGS",
            )
        if sec_num != "12" and _AC_ROW_RE.search(section_content):
            return CortexOUT.error(
                f"acceptance-criteria rows (AC-N) belong to §12, not §{sec_num}",
                code="INVALID_ARGS",
            )

        # Validate marker against frontmatter map if available
        blp_markers_raw = fm.get("blp_markers@", "")
        if blp_markers_raw and isinstance(blp_markers_raw, str):
            known = [m.strip().strip('"') for m in blp_markers_raw.strip("[]").split(",") if m.strip()]
            if known and marker_id not in known:
                return CortexOUT.error(
                    f"marker {marker_id} not in blueprint marker map. Known: {known}",
                    code="NOT_FOUND",
                )

        # BLP-014: locate the section strictly by the marker pair — never by the
        # header text. The old header fallback swept to the next '## §M:' and
        # ate markers (silent corruption, N12), and also triggered on an
        # idempotent re-send (Updater no-op).
        open_tag = f"<!-- BLP:{sec_num} -->"
        close_tag = f"<!-- /BLP:{sec_num} -->"
        if open_tag not in body or close_tag not in body:
            return CortexOUT.error(
                f"section {section} not found via marker pair "
                f"({open_tag} ... {close_tag})",
                code="NOT_FOUND",
            )

        # State guard (issues 2026-12-11): a full-section rewrite must not
        # silently erase item state/evidence/notes written by the lifecycle.
        # The old text comes from the SAME marker pair the write replaces — a
        # header-derived read (``_section``) returns "" on a non-canonical
        # ``## §N`` header and would fail open.
        sec_start = body.index(open_tag) + len(open_tag)
        sec_end = body.index(close_tag, sec_start)
        old_section = body[sec_start:sec_end]
        try:
            sec_int: int | None = int(sec_num)
        except ValueError:
            sec_int = None
        if sec_int is not None:
            lost = section_state_losses(old_section, section_content, sec_num)
            if lost and not force:
                return CortexOUT.error(
                    f"refusing to overwrite section {sec_num}: it would erase "
                    "item state/evidence/notes written by blueprint.task/"
                    "blueprint.ac (pass force=true to overwrite and record the loss)",
                    code="ITEM_STATE_WOULD_BE_LOST",
                    lost=lost,
                    hint="edit items with blueprint.task/blueprint.ac ops or pass force=true",
                )
            if lost:
                forced_loss.extend(lost)

        from ...core.updater import Updater
        body = Updater("BLP").replace(body, sec_num, section_content)

    if note:
        # BLP-014: the note path is a second write surface — same guards.
        if _BLP_MARKER_RE.search(note) or _MD_SECTION_RE.search(note):
            return CortexOUT.error(
                "note must not contain '<!-- BLP' markers or '## §' headers "
                "(blueprint.update manages them)",
                code="INVALID_ARGS",
            )
        body = _append_progress_note(body, f"> [{_now_iso()}] {note}")

    if not section and not note and not op:
        return CortexOUT.error("provide 'note', 'section', or both", code="INVALID_ARGS")

    # BLP-003: keep quality_gates@ in sync with §18 on every update.
    for gate_key, gate_val in _read_gate_table(_section(body, 18), QUALITY_GATES).items():
        fm[gate_key] = gate_val
    fm.pop("quality_gates", None)
    fm.pop("quality_gates@", None)

    # BLP-014: never persist a mutated marker structure. Parity alone is not
    # enough — a corruption can drop an opener AND a closer (N12).
    markers_after = frozenset(re.findall(_BLP_OPEN_RE, body))
    if markers_after != markers_before or not _markers_balanced(body):
        return CortexOUT.error(
            "refusing to write: the set of <!-- BLP:N --> markers changed or is "
            "unbalanced after the update",
            code="VALIDATION",
            markers_expected=sorted(markers_before),
            markers_after=sorted(markers_after),
        )

    # BLP-006: policy gate on the free content being written (section body
    # and/or progress note).
    from ...core.policy_engine import evaluate_write_hooks

    policy_content = "\n".join(
        t for t in (section_content if (section and not op) else None, note) if t
    )
    violations = evaluate_write_hooks(bp_path, "blueprint.update", policy_content, when="pre")
    if violations:
        return CortexOUT.error(
            f"Policy hook blocked the write ({len(violations)} violation(s)).",
            code="POLICY_BLOCK",
            diagnostics=violations,
        )

    _write_blueprint(bp_path, fm, body, handler="blueprint.update")

    if forced_loss:
        _record_bp_evidence(
            root, bp_id, "blueprint.update",
            "forced overwrite lost: "
            + "; ".join(str(l.get("detail", "")) for l in forced_loss[:10]),
            ctx=ctx,
        )
    if cross_agent:
        _record_bp_evidence(
            root, bp_id, "blueprint.update",
            f"cross-agent edit by {caller} (executor {executor})",
            ctx=ctx,
        )

    from ...timelog_capture import observe, unbound_warning

    lifecycle = observe(root, ctx, event="update",
                        operation_ref=f"blueprint:{bp_id}:update",
                        activity=f"blueprint:{bp_id}")

    fields = {
        "blueprint_id": bp_id,
        "section": section,
        "note": note,
        "op": op,
        "lifecycle": lifecycle,
        "warnings": [w for w in (unbound_warning(lifecycle, action="blueprint.update"),) if w]
        + cross_agent_warnings,
    }
    if forced_loss:
        fields["forced_state_loss"] = forced_loss
    if cross_agent:
        fields["cross_agent_edit"] = True
    if section:
        fields["instruction"] = "Record learning via identity.record()"
    return CortexOUT.work(
        f"blueprint.update ok id={bp_id}",
        **fields,
    )


# ---------------------------------------------------------------------------
# blueprint.task
# ---------------------------------------------------------------------------


_TASK_RE = re.compile(r"^(- \[[ ~x]\] \*\*T-\d+(?:\.\d+)?:\*\* .+)$", re.MULTILINE)


def task_blueprint(
    bp_id: str,
    task_id: str,
    status: str | None = None,
    evidence: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    cycle: str | None = None,
    op: str | None = None,
    title: str | None = None,
) -> CortexOUT:
    """Update one task's checkbox in §14. Status: in_progress → [~], completed → [x].

    BLP-005: the claim is written to disk *before* the work runs, so an
    interrupted execution can resume from the last claimed task using the
    blueprint itself as the map. The scope declared by ``blueprint.claim``
    decides whether a second live claim is legal.
    """
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    try:
        bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    except AmbiguousBlueprint as exc:
        return CortexOUT.error(str(exc), code="AMBIGUOUS_BLUEPRINT", candidates=exc.candidates)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    if op is None and _effective_status(fm) not in (BP_IN_PROGRESS, BP_DONE):
        return CortexOUT.error(
            f"blueprint is {fm.get('status')} — must be in_progress to update tasks",
            code="INVALID_STATE",
            missing_step="blueprint.claim",
            next_command=f"blueprint.claim(bp_id='{bp_id}')",
        )

    resolved_cycle = str(fm.get("cycle", "") or cycle or "")
    try:
        _require_writable_cycle(root, resolved_cycle)
    except BlueprintCycleClosed as exc:
        return CortexOUT.error(str(exc), code="CYCLE_CLOSED", cycle=exc.cycle)

    if op is not None:
        # Atomic item-level task operations (issue 2026-12-11): the edit
        # touches exactly this task line and never any other item/note.
        if op not in ("add", "edit", "remove"):
            return CortexOUT.error("op must be one of add|edit|remove", code="INVALID_ARGS")
        if _effective_status(fm) not in (BP_DRAFT, BP_READY, BP_IN_PROGRESS):
            return CortexOUT.error(
                f"blueprint is {fm.get('status')} — item ops require draft/ready/in_progress",
                code="INVALID_STATE",
                missing_step="blueprint.claim",
                next_command=f"blueprint.claim(bp_id='{bp_id}')",
            )
        ts = _now_iso()
        op_caller = (ctx or PermissionContext.from_env(project_root=root)).effective_agent
        op_cross_agent, op_cross_warnings = _cross_agent_notice(fm, ctx, bp_id, root)
        if op == "add":
            invalid_id = _validate_item_id("task_id", task_id)
            if invalid_id:
                return invalid_id
            if not (title or "").strip():
                return CortexOUT.error("op=add requires title", code="INVALID_ARGS")
            problem = inline_item_text_problem(title, field="title")
            if problem:
                return CortexOUT.error(problem, code="INVALID_ARGS")
            if re.search(
                r"^- \[[ ~x]\] \*\*" + re.escape(task_id) + r":\*\*", body, re.MULTILINE
            ):
                return CortexOUT.error(f"task {task_id} already exists", code="ALREADY_EXISTS")
            close_idx = body.find("<!-- /BLP:14 -->")
            if close_idx == -1:
                return CortexOUT.error("section 14 not found via marker pair", code="NOT_FOUND")
            prefix = body[:close_idx]
            sep = "" if prefix.endswith("\n") else "\n"
            body = prefix + sep + f"- [ ] **{task_id}:** {title.strip()}\n" + body[close_idx:]
        elif op == "edit":
            if not (title or "").strip():
                return CortexOUT.error("op=edit requires title", code="INVALID_ARGS")
            problem = inline_item_text_problem(title, field="title")
            if problem:
                return CortexOUT.error(problem, code="INVALID_ARGS")
            edit_pattern = r"^(- \[[ ~x]\] \*\*" + re.escape(task_id) + r":\*\* )(.*)$"
            edit_match = re.search(edit_pattern, body, re.MULTILINE)
            if not edit_match:
                return CortexOUT.error(f"task {task_id} not found in §14", code="NOT_FOUND")
            body = body.replace(edit_match.group(0), edit_match.group(1) + title.strip(), 1)
        else:  # remove
            span = _task_block(body, task_id)
            if span is None:
                return CortexOUT.error(f"task {task_id} not found in §14", code="NOT_FOUND")
            lines = body.splitlines(keepends=True)
            start, end = span
            marker_m = TASK_LINE_RE.match(lines[start])
            marker = marker_m.group("marker") if marker_m else " "
            annotations = [ln.strip() for ln in lines[start + 1:end] if ln.strip()]
            if marker != " " or annotations:
                return CortexOUT.error(
                    f"task {task_id} has execution state; removing it would erase "
                    "state/evidence (ITEM_STATE_WOULD_BE_LOST)",
                    code="ITEM_STATE_WOULD_BE_LOST",
                    lost=[{"kind": "task_state", "item": task_id,
                           "detail": f"{task_id} state [{marker}]"}]
                    + [{"kind": "note", "detail": a[:160]} for a in annotations],
                )
            del lines[start:end]
            body = "".join(lines)

        fm["updated_at"] = ts
        _write_blueprint(bp_path, fm, body, handler="blueprint.task")
        reread = _read_blueprint(bp_path)
        if reread is None:
            return CortexOUT.error(
                "write verification failed: the blueprint could not be re-read",
                code="WRITE_NOT_VERIFIED", task_id=task_id,
            )
        _, verify_body = reread
        line_match = re.search(
            r"^- \[[ ~x]\] \*\*" + re.escape(task_id) + r":\*\* .+$",
            verify_body, re.MULTILINE,
        )
        if op in ("add", "edit"):
            if not line_match or title.strip() not in line_match.group(0):
                return CortexOUT.error(
                    f"write verification failed: {task_id} text not on disk",
                    code="WRITE_NOT_VERIFIED", task_id=task_id, cycle=resolved_cycle,
                )
        elif line_match:
            return CortexOUT.error(
                f"write verification failed: {task_id} still on disk after remove",
                code="WRITE_NOT_VERIFIED", task_id=task_id, cycle=resolved_cycle,
            )

        evidence_event = _record_bp_evidence(
            root, bp_id, "blueprint.task",
            f"task {task_id} {op}" + (f" — {title.strip()}" if title else ""),
            task_id=task_id, ctx=ctx,
        )
        if op_cross_agent:
            _record_bp_evidence(
                root, bp_id, "blueprint.task",
                f"cross-agent edit by {op_caller} (op={op})",
                task_id=task_id, ctx=ctx,
            )
        from ...timelog_capture import observe, unbound_warning

        lifecycle = observe(root, ctx, event="update",
                            operation_ref=f"blueprint:{bp_id}:task:{task_id}",
                            activity=f"blueprint:{bp_id}:task:{task_id}")
        op_fields = {
            "blueprint_id": bp_id,
            "task_id": task_id,
            "op": op,
            "status": "item_op",
            "cycle": resolved_cycle,
            "path": str(bp_path),
            "verified": True,
            "evidence_event": evidence_event or "UNRECORDED",
            "lifecycle": lifecycle,
            "warnings": [w for w in (unbound_warning(lifecycle, action="blueprint.task"),) if w]
            + op_cross_warnings,
        }
        if op_cross_agent:
            op_fields["cross_agent_edit"] = True
        return CortexOUT.work(
            f"blueprint.task ok id={bp_id} task={task_id} op={op}",
            **op_fields,
        )

    if status not in ("in_progress", "completed"):
        return CortexOUT.error("status must be 'in_progress' or 'completed'", code="INVALID_ARGS")

    # Evidence is mandatory to close a task: the map is useless if it records
    # that something finished without recording what it achieved (BLP-005).
    missing_evidence = status == "completed" and not (evidence or "").strip()

    marker = "[~]" if status == "in_progress" else "[x]"
    old_marker_pattern = r"^(- \[[ ~x]\] \*\*" + re.escape(task_id) + r":\*\* .+)$"
    match = re.search(old_marker_pattern, body, re.MULTILINE)
    if not match:
        # E-2073: the task may exist but live in the wrong section or in a
        # non-canonical shape — search globally and say where it is.
        loose = re.search(rf"\b{re.escape(task_id)}\b", body)
        if loose:
            sec = _section_of_offset(body, loose.start())
            return CortexOUT.error(
                f"task {task_id} found in §{sec}, not as a §14 checklist item "
                "(- [ ] **T-N.N:**) — fix the blueprint structure first",
                code="NOT_FOUND",
                found_in_section=sec,
            )
        return CortexOUT.error(f"task {task_id} not found in §14", code="NOT_FOUND")

    # Only demand evidence once we know the task is real: answering
    # EVIDENCE_REQUIRED for a task that does not exist would mislead.
    if missing_evidence:
        return CortexOUT.error(
            "closing a task requires evidence — the blueprint is the resume map, "
            "and a task closed without evidence cannot be verified",
            code="EVIDENCE_REQUIRED",
            task_id=task_id,
        )

    ts = _now_iso()
    agent = (ctx or PermissionContext.from_env(project_root=root)).effective_agent
    scope = str(fm.get("scope", "") or "sequential")
    claims = _parse_claims(body)

    if status == "in_progress":
        # A claim is exclusive per task_id in every scope.
        live = claims.get(task_id)
        if live and live.get("agent") and live["agent"] != agent:
            return CortexOUT.error(
                f"task {task_id} is already claimed by {live['agent']} "
                f"since {live.get('ts', '?')}",
                code="CLAIM_CONFLICT",
                task_id=task_id,
                claimed_by=live["agent"],
            )
        # Sequential scope allows exactly one live claim in the whole blueprint.
        if scope == "sequential":
            others = {tid: c for tid, c in claims.items() if tid != task_id}
            if others:
                blocking = sorted(others)
                return CortexOUT.error(
                    f"scope is sequential: task(s) {', '.join(blocking)} still claimed. "
                    "Complete them before taking another, or claim with "
                    f"scope=task:{task_id} for parallel work.",
                    code="SEQUENCE_VIOLATION",
                    task_id=task_id,
                    blocking=blocking,
                )

    old_line = match.group(1)
    new_line = old_line.replace(old_line[2:5], marker, 1)

    if status == "in_progress":
        note = f"> [{ts}] claim @{agent} scope={scope}"
    else:
        note = f"> [{ts}] done @{agent} — {evidence.strip()}"

    # BLP-006: policy gate on the free-text evidence being recorded.
    if evidence:
        from ...core.policy_engine import evaluate_write_hooks

        violations = evaluate_write_hooks(bp_path, "blueprint.task", evidence, when="pre")
        if violations:
            return CortexOUT.error(
                f"Policy hook blocked the write ({len(violations)} violation(s)).",
                code="POLICY_BLOCK",
                diagnostics=violations,
            )
    new_line += f"\n  {note}"

    body = body.replace(old_line, new_line, 1)
    fm["updated_at"] = ts
    _write_blueprint(bp_path, fm, body, handler="blueprint.task")

    # H-04: prove the effect instead of trusting the write. This re-reads the
    # file from disk — a success flag from the writer is a claim, not evidence.
    reread = _read_blueprint(bp_path)
    if reread is None:
        return CortexOUT.error(
            "write verification failed: the blueprint could not be re-read",
            code="WRITE_NOT_VERIFIED",
            task_id=task_id,
        )
    _, verify_body = reread
    expected_marker = "[~]" if status == "in_progress" else "[x]"
    if f"- {expected_marker} **{task_id}:**" not in verify_body:
        return CortexOUT.error(
            f"write verification failed: {task_id} is not marked {expected_marker} on disk",
            code="WRITE_NOT_VERIFIED",
            task_id=task_id,
            cycle=resolved_cycle,
        )
    if status == "completed" and not _task_has_evidence(verify_body, task_id):
        return CortexOUT.error(
            "write verification failed: the done note is not present on disk",
            code="WRITE_NOT_VERIFIED",
            task_id=task_id,
            cycle=resolved_cycle,
        )

    # Record evidence in brain PULSE — surfaced (audit B-09).
    evidence_event = _record_bp_evidence(root, bp_id, "blueprint.task",
                        f"task {task_id} marked as {status}{' — ' + evidence if evidence else ''}",
                        task_id=task_id, ctx=ctx)

    from ...timelog_capture import observe, unbound_warning

    lifecycle = observe(
        root, ctx,
        event="open" if status == "in_progress" else "close",
        operation_ref=f"blueprint:{bp_id}:task:{task_id}",
        activity=f"blueprint:{bp_id}:task:{task_id}",
    )

    fields = {
        "blueprint_id": bp_id,
        "task_id": task_id,
        "status": status,
        "cycle": resolved_cycle,
        "path": str(bp_path),
        "scope": scope,
        "verified": True,
        "evidence_event": evidence_event or "UNRECORDED",
        "lifecycle": lifecycle,
        "warnings": [w for w in (unbound_warning(lifecycle, action="blueprint.task"),) if w],
    }
    if status == "completed":
        fields["instruction"] = "Record learning: identity.record()"
    return CortexOUT.work(
        f"blueprint.task ok id={bp_id} cycle={resolved_cycle} task={task_id} status={status}",
        **fields,
    )


# ---------------------------------------------------------------------------
# blueprint.frontmatter.update (BLP-003 measure #2)
# ---------------------------------------------------------------------------


def _sync_body_title(body: str, bp_path: Path, title: str) -> str:
    """Write *title* into the body title surfaces (BLP-007 BUG-2 / HM-06).

    Prefers the ``<!-- BLP:TITLE -->`` block through the same ``Updater``
    path as ``blueprint.update(section="TITLE")``; falls back to rewriting
    the ``# BLP-NNN:`` heading for legacy/hand-made BLPs without the marker.
    Returns *body* unchanged when no title surface exists.
    """
    stem = bp_path.stem
    line = f"# {stem}: {title.strip()}"
    open_tag = "<!-- BLP:TITLE -->"
    close_tag = "<!-- /BLP:TITLE -->"
    if open_tag in body and close_tag in body:
        from ...core.updater import Updater
        return Updater("BLP").replace(body, "TITLE", line)
    return re.sub(
        rf"(?m)^#\s+{re.escape(stem)}:[^\n]*$",
        lambda _m: line,
        body,
        count=1,
    )


def update_frontmatter(
    bp_id: str,
    *,
    title: str | None = None,
    cycle: str | None = None,
    priority: str | None = None,
    complexity: str | None = None,
    objective: str | None = None,
    quality_gates: dict[str, bool] | bool | None = None,
    gate_evidence: dict[str, str] | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    target_cycle: str | None = None,
) -> CortexOUT:
    """Set/repair frontmatter scalars (``title``, ``cycle``, ``priority``, ``complexity``).

    Provides the sanctioned write path for frontmatter fields that other
    handlers do not set on an existing Blueprint. When ``title`` is omitted
    and the frontmatter title is empty, it is derived from the body
    (``BLP:TITLE`` marker or ``# BLP-NNN:`` heading).

    ``quality_gates`` sets frontmatter quality_gates@ AND §18 table atomically.
    Pass ``true``/``all_true`` to mark all gates verified, or a dict of gate->bool.

    BLP-005 H-03: ``cycle`` is the VALUE to write, not the place to look.
    Those two used to be the same parameter, so a lookup for a homonymous
    id silently wandered into another cycle and rewrote its ``cycle:`` field.
    The lookup cycle is ``target_cycle`` (or the qualifier in ``bp_id``).
    """
    ctx = enforce_ctx(ctx, "blueprint.frontmatter.update")
    if objective is not None and objective != "" and not re.fullmatch(r"CYC-OBJ-\d+", objective):
        return CortexOUT.error(
            f"invalid objective {objective!r}; expected CYC-OBJ-N", code="INVALID_ARGS"
        )

    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    from ...constants import BLUEPRINTS_DIR, CYCLES_DIR

    if target_cycle is None and "/" not in bp_id:
        cycles_base = root / CYCLES_DIR
        if cycles_base.is_dir():
            candidates = [
                cdir.name
                for cdir in sorted(cycles_base.iterdir(), reverse=True)
                if (cdir / BLUEPRINTS_DIR / f"{bp_id}.md").exists()
            ]
            if len(candidates) > 1:
                return CortexOUT.error(
                    f"blueprint {bp_id} exists in multiple cycles ({', '.join(candidates)}); "
                    f"pass target_cycle explicitly",
                    code="AMBIGUOUS_BLUEPRINT",
                    candidates=candidates,
                )

    try:
        bp_path, fm, body = _find_blueprint(root, bp_id, cycle=target_cycle)
    except AmbiguousBlueprint as exc:
        return CortexOUT.error(str(exc), code="AMBIGUOUS_BLUEPRINT", candidates=exc.candidates)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    # BLP-005 H-01: repairing frontmatter is still a write.
    try:
        _require_writable_cycle(root, str(fm.get("cycle", "") or target_cycle or ""))
    except BlueprintCycleClosed as exc:
        return CortexOUT.error(str(exc), code="CYCLE_CLOSED", cycle=exc.cycle)

    current_cycle = str(fm.get("cycle", "") or "").strip()
    if cycle is not None and cycle.strip() != current_cycle:
        status = str(fm.get("status", "") or "").strip()
        if status != "draft":
            return CortexOUT.error(
                f"cannot change cycle of blueprint {bp_id} with status {status!r}; "
                "only draft blueprints can be retargeted",
                code="BLUEPRINT_IMMUTABLE",
                status=status,
            )
        target_cycle_id = cycle.strip()
        if not (root / CYCLES_DIR / target_cycle_id).is_dir():
            return CortexOUT.error(
                f"target cycle {target_cycle_id} does not exist",
                code="NOT_FOUND",
                cycle=target_cycle_id,
            )
        try:
            _require_writable_cycle(root, target_cycle_id)
        except BlueprintCycleClosed as exc:
            return CortexOUT.error(str(exc), code="CYCLE_CLOSED", cycle=exc.cycle)

    changed: list[str] = []
    if title is not None:
        from ._helpers import _clean_title

        fm["title"] = _clean_title(title)
        # BLP-007 BUG-2: an explicit title must not leave the body heading
        # stale — sync the BLP:TITLE block (or the # BLP-NNN: heading).
        if body and fm["title"]:
            body = _sync_body_title(body, bp_path, str(fm["title"]))
        changed.append("title")
    if cycle is not None:
        fm["cycle"] = cycle.strip()
        changed.append("cycle")
    if priority is not None:
        fm["priority"] = priority.strip()
        changed.append("priority")
    if complexity is not None:
        fm["complexity"] = complexity.strip()
        changed.append("complexity")
    if objective is not None:
        # T-025: one blueprint is directed by exactly one cycle objective.
        fm["objective"] = objective.strip()
        changed.append("objective")
    if quality_gates is not None:
        from ._helpers import QUALITY_GATES, _sync_quality_gates_section
        if isinstance(quality_gates, bool):
            gates = dict.fromkeys(QUALITY_GATES, quality_gates)
        elif isinstance(quality_gates, dict):
            gates = {}
            for k in QUALITY_GATES:
                v = quality_gates.get(k)
                if isinstance(v, bool):
                    gates[k] = v
                elif isinstance(v, str):
                    gates[k] = v.strip().lower() == "true"
                else:
                    gates[k] = bool(v) if v is not None else False
            # reject unknown keys
            unknown = [k for k in quality_gates if k not in QUALITY_GATES]
            if unknown:
                return CortexOUT.error(
                    f"unknown quality gate(s): {', '.join(sorted(unknown))}",
                    code="INVALID_ARGS",
                    allowed=QUALITY_GATES,
                )
        else:
            return CortexOUT.error(
                "quality_gates must be bool or dict of gate->bool",
                code="INVALID_ARGS",
            )
        fm["quality_gates@"] = gates
        # also keep flat keys for legacy readers
        for k, v in gates.items():
            fm[k] = v
        evidence = {
            str(k): str(v).strip()
            for k, v in (gate_evidence or {}).items()
            if str(v).strip()
        }
        missing_evidence = sorted(k for k, v in gates.items() if v and k not in evidence)
        if missing_evidence:
            from ...core.protocol import instructive_error

            return instructive_error(
                "VALIDATION",
                "quality gates cannot be marked true without evidence: "
                + ", ".join(missing_evidence),
                missing_step="gate_evidence",
                next_command=(
                    f"blueprint.frontmatter.update(bp_id='{bp_id}', "
                    f"quality_gates={{...}}, gate_evidence={{'{missing_evidence[0]}': '...'}})"
                ),
                manual_ref="handler.how_to(topic='blueprint')",
                missing_gate_evidence=missing_evidence,
            )
        if evidence:
            fm["quality_gates_evidence@"] = "; ".join(
                f"{gate}={evidence[gate]}" for gate in QUALITY_GATES if gate in evidence
            )
        if body:
            body = _sync_quality_gates_section(body, gates)
        changed.append("quality_gates")

    if not str(fm.get("title", "")).strip():
        derived = _body_title(body or "")
        if derived:
            fm["title"] = derived
            changed.append("title<-body")

    if not changed:
        return CortexOUT.error(
            "provide 'title', 'cycle', 'priority', 'complexity', 'objective', and/or 'quality_gates' (or a body title to derive)",
            code="INVALID_ARGS",
        )

    fm["updated_at"] = _now_iso()
    _write_blueprint(bp_path, fm, body, handler="blueprint.frontmatter.update")

    return CortexOUT.work(
        f"blueprint.frontmatter.update ok id={bp_id} cycle={fm.get('cycle', '')}",
        blueprint_id=bp_id,
        title=fm.get("title", ""),
        cycle=fm.get("cycle", ""),
        priority=fm.get("priority", ""),
        complexity=fm.get("complexity", ""),
        objective=fm.get("objective", ""),
        path=str(bp_path),
        updated=sorted(changed),
    )
