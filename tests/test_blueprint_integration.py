"""Blueprint integration tests using the arqux_env fixture.

Tests cover the simplified lifecycle: create → ready → claim → complete
(BLP-004). No mature/gate/assign/approve.
"""

from __future__ import annotations

import re
from pathlib import Path

from arqux.handlers.blueprint._read import list_blueprints, read_blueprint
from arqux.handlers.blueprint.lifecycle import (
    claim_blueprint,
    create_blueprint,
    ready_blueprint,
)


def _satisfy_gates_for_ready(proj_root, bp_id, cycle_id=None):
    from pathlib import Path as _P
    root = _P(proj_root)
    # find bp file
    candidates = list(root.glob(f".arqux/cycles/*/blueprints/{bp_id}.md"))
    if not candidates and cycle_id:
        candidates = [root / ".arqux" / "cycles" / cycle_id / "blueprints" / f"{bp_id}.md"]
    if not candidates:
        return
    bp_file = candidates[0]
    text = bp_file.read_text(encoding="utf-8")
    for gate in ["has_clear_objective","has_verifiable_preconditions","has_scope_and_exclusions","has_acceptance_criteria","has_work_procedure","has_required_validations","has_learning_recorded"]:
        text = text.replace(f"{gate}: false", f"{gate}: true")
        text = text.replace(f"| {gate} | ☐ |", f"| {gate} | ✅ |")
    bp_file.write_text(text, encoding="utf-8")

def define_blueprint(bp_id, **kwargs):
    """Legacy wrapper — define_blueprint removed in ISS-002.
    Uses update_blueprint to write sections (synthesize is guide-only).
    Also fills any leftover template placeholders so blueprint.ready's
    placeholder gate (BLP-009) doesn't block lifecycle tests."""
    from arqux.cortex_out import CortexOUT
    sections = kwargs.pop("sections", None) or {}
    path = kwargs.get("path")
    ctx = kwargs.get("ctx")
    for sid, body in sections.items():
        clean_sid = sid.replace("BLP:", "")
        update_blueprint(bp_id, section=clean_sid, content=body, path=path, ctx=ctx)
    if kwargs.get("pre"):
        content = "\n".join(f"- [ ] {p}" for p in kwargs["pre"])
        update_blueprint(bp_id, section="3", content=content, path=path, ctx=ctx)
    if kwargs.get("scope") or kwargs.get("exclusions"):
        parts = []
        if kwargs.get("scope"):
            parts.append(f"**Dentro:** {kwargs['scope']}")
        if kwargs.get("exclusions"):
            parts.append(f"**Fuera:** {kwargs['exclusions']}")
        update_blueprint(bp_id, section="6", content="\n".join(parts), path=path, ctx=ctx)
    if kwargs.get("acceptance_criteria"):
        acs = kwargs["acceptance_criteria"]
        content = "## §12: Criterios de Aceptación\n\n" + "\n".join(f"- [ ] **AC-{i+1:02d}:** {ac}" for i, ac in enumerate(acs))
        update_blueprint(bp_id, section="12", content=content, path=path, ctx=ctx)
    if kwargs.get("mandatory_rules"):
        content = "\n".join(f"{i+1}. {r}" for i, r in enumerate(kwargs["mandatory_rules"]))
        update_blueprint(bp_id, section="7", content=content, path=path, ctx=ctx)
    _scrub_placeholders(Path(path), bp_id)
    return CortexOUT.work(f"blueprint.update ok id={bp_id} sections defined")


def _scrub_placeholders(proj_root: Path, bp_id: str) -> None:
    """Fill any template placeholders still present in *bp_id*.

    BLP-009 added a placeholder gate to ``blueprint.ready``; lifecycle
    tests that only exercise transitions fill them with neutral content.
    """
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders

    bp_file = _bp_path(proj_root, bp_id)
    pending = _pending_placeholders(bp_file, proj_root)
    if not pending:
        return
    text = bp_file.read_text(encoding="utf-8")
    for marker in pending:
        text = text.replace(marker, "filled")
    bp_file.write_text(text, encoding="utf-8")

from arqux.handlers.blueprint.manage import update_blueprint
from arqux.handlers.blueprint.review import (
    ac_blueprint,
    block_for_architect,
    cancel_blueprint,
    complete_blueprint,
    fail_blueprint,
    re_delegate_blueprint,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _bp_path(proj_root: Path, bp_id: str) -> Path:
    """Resolve the blueprint file path for a given bp_id."""
    cycles_dir = proj_root / ".arqux" / "cycles"
    for cdir in cycles_dir.iterdir():
        candidate = cdir / "blueprints" / f"{bp_id}.md"
        if candidate.exists():
            return candidate
    raise AssertionError(f"blueprint {bp_id} not found under {cycles_dir}")


def _read_fm(proj_root: Path, bp_id: str) -> dict:
    """Parse the frontmatter of a blueprint file."""
    text = _bp_path(proj_root, bp_id).read_text(encoding="utf-8")
    parts = text.split("---", 2)
    assert len(parts) >= 3, "malformed frontmatter"
    fm: dict = {}
    for line in parts[1].strip().splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip().strip('"')
        if val == "true":
            val = True
        elif val == "false":
            val = False
        fm[key] = val
    return fm


def _set_fm(proj_root: Path, bp_id: str, key: str, value) -> None:
    """Set a single frontmatter field in a blueprint file."""
    bp_file = _bp_path(proj_root, bp_id)
    text = bp_file.read_text(encoding="utf-8")
    pattern = rf"^{re.escape(key)}:\s*.+$"
    replacement = f"{key}: {str(value).lower()}" if isinstance(value, bool) else f'{key}: "{value}"'

    if re.search(pattern, text, re.MULTILINE):
        text = re.sub(pattern, replacement, text, count=1, flags=re.MULTILINE)
    else:
        parts = text.split("---", 2)
        assert len(parts) >= 3
        parts[1] = parts[1].rstrip() + f"\n{replacement}"
        text = "---".join(parts)
    bp_file.write_text(text, encoding="utf-8")


def _clear_sections(proj_root: Path, bp_id: str) -> None:
    """Remove template validation rows and leave one completed task.

    ``complete_blueprint`` needs a declared task and evidence; §14 must not be
    emptied now that section conformance is enforced (issue #2).
    """
    update_blueprint(bp_id, section="13", content=" ", path=str(proj_root))
    update_blueprint(
        bp_id, section="14",
        content=(
            "- [x] **T-1.1:** tarea completada\n"
            "> [2026-12-02T00:00:00Z] done @test-executor — evidencia de prueba"
        ),
        path=str(proj_root),
    )


# ---------------------------------------------------------------------------
# Lifecycle tests (simplified: draft → ready → claim → complete)
# ---------------------------------------------------------------------------


def test_create_blueprint_draft(arqux_env) -> None:
    """Verify a newly created BLP exists as a file with status: draft."""
    bp_file = _bp_path(arqux_env.proj_root, arqux_env.bp_id)
    assert bp_file.exists(), f"{bp_file} should exist"
    fm = _read_fm(arqux_env.proj_root, arqux_env.bp_id)
    assert fm.get("status") == "draft", f"expected draft, got {fm.get('status')}"
    assert fm.get("blueprint_id") == arqux_env.bp_id


def test_define_blueprint(arqux_env) -> None:
    """Define a blueprint — uses synthesize wrapper (ISS-002)."""
    result = define_blueprint(
        arqux_env.bp_id,
        pre=["precondition one"],
        scope="integration test scope",
        path=str(arqux_env.proj_root),
        ctx=arqux_env.gov_ctx,
    )
    assert "blueprint.update" in result.to_text()
    fm = _read_fm(arqux_env.proj_root, arqux_env.bp_id)
    assert fm.get("status") in ("draft",), f"expected draft, got {fm.get('status')}"


def test_ready_blueprint(arqux_env) -> None:
    """Ready a BLP directly from draft — verify status=ready."""
    define_blueprint(arqux_env.bp_id, scope="x", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    _satisfy_gates_for_ready(arqux_env.proj_root, arqux_env.bp_id)
    result = ready_blueprint(arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert "blueprint.ready ok" in result.to_text(), result.to_text()
    fm = _read_fm(arqux_env.proj_root, arqux_env.bp_id)
    assert fm.get("status") == "ready"


def test_complete_blueprint(arqux_env) -> None:
    """Full path through claim and complete — verify status=done."""
    define_blueprint(arqux_env.bp_id, scope="x", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    _satisfy_gates_for_ready(arqux_env.proj_root, arqux_env.bp_id)
    ready_blueprint(arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    claim_blueprint(arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.exec_ctx)
    _clear_sections(arqux_env.proj_root, arqux_env.bp_id)
    result = complete_blueprint(arqux_env.bp_id, evidence="all done", path=str(arqux_env.proj_root), ctx=arqux_env.exec_ctx)
    assert "blueprint.complete ok" in result.to_text(), result.to_text()
    fm = _read_fm(arqux_env.proj_root, arqux_env.bp_id)
    assert fm.get("status") == "done", f"expected done, got {fm.get('status')}"


def test_fail_blueprint(arqux_env) -> None:
    """Fail a BLP — verify status=blocked."""
    result = fail_blueprint(arqux_env.bp_id, reason="unexpected obstacle", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert "blueprint.fail ok" in result.to_text(), result.to_text()
    fm = _read_fm(arqux_env.proj_root, arqux_env.bp_id)
    assert fm.get("status") == "blocked"
    assert "unexpected obstacle" in str(fm.get("blocked_reason", ""))


# ---------------------------------------------------------------------------
# Review tests
# ---------------------------------------------------------------------------


def test_ac_verify(arqux_env) -> None:
    """Verify a single AC passes during execution."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    define_blueprint(bp, acceptance_criteria=["first criterion"], path=str(proj), ctx=arqux_env.gov_ctx)
    _satisfy_gates_for_ready(proj, bp)
    ready_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    claim_blueprint(bp, path=str(proj), ctx=arqux_env.exec_ctx)
    result = ac_blueprint(bp, "AC-01", "verified", evidence="looks good", path=str(proj), ctx=arqux_env.gov_ctx)
    assert "blueprint.ac ok" in result.to_text(), result.to_text()
    assert "verified" in result.to_text()


def test_ac_fail(arqux_env) -> None:
    """AC failure records evidence without auto-redelegate."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    define_blueprint(bp, acceptance_criteria=["first criterion"], path=str(proj), ctx=arqux_env.gov_ctx)
    _satisfy_gates_for_ready(proj, bp)
    ready_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    claim_blueprint(bp, path=str(proj), ctx=arqux_env.exec_ctx)
    result = ac_blueprint(bp, "AC-01", "failed", reason="not met", path=str(proj), ctx=arqux_env.gov_ctx)
    # Should succeed (no auto-redelegate in simplified model)
    assert "blueprint.ac ok" in result.to_text(), result.to_text()
    fm = _read_fm(proj, bp)
    assert fm.get("status") == "in_progress"


def test_ac_evidence_cannot_corrupt_markers(arqux_env) -> None:
    """issue 2026-12-03: evidence citing a marker literal must not unbalance §12."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    define_blueprint(bp, acceptance_criteria=["first criterion"], path=str(proj), ctx=arqux_env.gov_ctx)
    _satisfy_gates_for_ready(proj, bp)
    ready_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    claim_blueprint(bp, path=str(proj), ctx=arqux_env.exec_ctx)
    literal = "se cita <!-- BLP:TITLE --> en la evidencia"
    result = ac_blueprint(bp, "AC-01", "verified", evidence=literal, path=str(proj), ctx=arqux_env.gov_ctx)
    assert "blueprint.ac ok" in result.to_text(), result.to_text()

    body = _bp_path(proj, bp).read_text(encoding="utf-8")
    assert "&lt;!-- BLP:TITLE -->" in body
    opens = len(re.findall(r"<!--\s*BLP:[\w.]+\s*-->", body))
    closes = len(re.findall(r"<!--\s*/BLP:[\w.]+\s*-->", body))
    assert opens == closes, (opens, closes)

    # The chicken-and-egg is gone: a later update must still be accepted.
    later = update_blueprint(bp, note="post-AC update", path=str(proj), ctx=arqux_env.gov_ctx)
    assert "blueprint.update ok" in later.to_text(), later.to_text()


def test_re_delegate(arqux_env) -> None:
    """Re-delegate re-opens a done BLP back to in_progress."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    define_blueprint(bp, scope="x", path=str(proj), ctx=arqux_env.gov_ctx)
    _satisfy_gates_for_ready(proj, bp)
    ready_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    claim_blueprint(bp, path=str(proj), ctx=arqux_env.exec_ctx)
    _clear_sections(proj, bp)
    complete_blueprint(bp, evidence="done", path=str(proj), ctx=arqux_env.exec_ctx)
    result = re_delegate_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    assert "blueprint.re_delegate ok" in result.to_text(), result.to_text()
    fm = _read_fm(proj, bp)
    assert fm.get("status") == "in_progress"


def test_block_for_architect(arqux_env) -> None:
    """block_for_architect marks BLP as blocked with appropriate message."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    result = block_for_architect(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    assert "blueprint.block_for_architect ok" in result.to_text(), result.to_text()
    fm = _read_fm(proj, bp)
    assert fm.get("status") == "blocked"


def test_cancel_blueprint(arqux_env) -> None:
    """Cancel a draft BLP — verify status=cancelled."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    result = cancel_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    assert "blueprint.cancel ok" in result.to_text(), result.to_text()
    fm = _read_fm(proj, bp)
    assert fm.get("status") == "cancelled"


# ---------------------------------------------------------------------------
# Manage tests
# ---------------------------------------------------------------------------


def test_claim_blueprint(arqux_env) -> None:
    """Claim a ready BLP — verify status=in_progress and executor assigned."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    define_blueprint(bp, scope="x", path=str(proj), ctx=arqux_env.gov_ctx)
    _satisfy_gates_for_ready(proj, bp)
    ready_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    result = claim_blueprint(bp, path=str(proj), ctx=arqux_env.exec_ctx)
    assert "blueprint.claim ok" in result.to_text(), result.to_text()
    fm = _read_fm(proj, bp)
    assert fm.get("status") == "in_progress"
    assert fm.get("executor", "") != "", "executor should be assigned implicitly"


def test_update_blueprint(arqux_env) -> None:
    """Update a section and verify content changed."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    result = update_blueprint(bp, section="2", content="Updated objective", path=str(proj), ctx=arqux_env.gov_ctx)
    assert "blueprint.update ok" in result.to_text(), result.to_text()
    body = _bp_path(proj, bp).read_text(encoding="utf-8")
    assert "Updated objective" in body


def test_update_blueprint_with_puml(arqux_env) -> None:
    """Update a section with PUML diagram."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    result = update_blueprint(bp, section="5", puml="@startuml\ntest\n@enduml", path=str(proj), ctx=arqux_env.gov_ctx)
    assert "blueprint.update ok" in result.to_text(), result.to_text()
    body = _bp_path(proj, bp).read_text(encoding="utf-8")
    assert "@startuml" in body


def test_update_blueprint_empty_args(arqux_env) -> None:
    """Update without section or note should return error."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    result = update_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    assert "error" in result.to_text().lower()


def test_read_blueprint(arqux_env) -> None:
    """Read back the blueprint content."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    result = read_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    assert "blueprint.read ok" in result.to_text() or "test BLP" in result.to_text() or bp in result.to_text()


def test_read_blueprint_canonicalizes_identity_from_path(arqux_env) -> None:
    """issue 2026-12-02: read must return the same identity list reports.

    Some legacy BLPs carry no ``cycle`` (or ``blueprint_id``) in their
    frontmatter. ``blueprint.list`` falls back to the directory cycle and the
    file stem; ``blueprint.read`` returned the raw frontmatter, so the portal's
    identity check failed with "Identidad del contrato no confirmada".
    """
    from arqux.handlers.blueprint._read import list_blueprints, read_blueprint

    project = arqux_env.proj_root
    path = _bp_path(project, arqux_env.bp_id)
    cycle = path.parent.parent.name
    text = path.read_text(encoding="utf-8")
    legacy = "".join(
        line for line in text.splitlines(keepends=True)
        if not line.startswith(("blueprint_id:", "cycle:"))
    )
    path.write_text(legacy, encoding="utf-8")

    listed = list_blueprints(cycle=cycle, path=str(project))
    entry = next(
        b for b in listed.fields["blueprints"] if b["id"] == arqux_env.bp_id
    )
    assert entry["cycle"] == cycle

    result = read_blueprint(
        arqux_env.bp_id, cycle=cycle, path=str(project), ctx=arqux_env.gov_ctx
    )
    assert result.fields["blueprint_id"] == arqux_env.bp_id
    assert result.fields["cycle"] == cycle


def test_exact_blueprint_absence_is_distinct_from_unavailable_or_malformed(arqux_env):
    from arqux.handlers.blueprint._read import read_blueprint

    project = arqux_env.proj_root
    directory = _bp_path(project, arqux_env.bp_id).parent
    cycle = directory.parent.name
    missing = read_blueprint("BLP-999999", path=str(project), cycle=cycle)
    assert missing.fields.get("absence_confirmed") is True
    assert missing.fields.get("cycle") == cycle
    unavailable = read_blueprint("BLP-999999", path=str(project), cycle="CYCLE-999999")
    assert not unavailable.fields.get("absence_confirmed")
    bad = directory / "BLP-999998.md"
    bad.write_text("malformed", encoding="utf-8")
    malformed = read_blueprint("BLP-999998", path=str(project), cycle=cycle)
    assert not malformed.fields.get("absence_confirmed")
    alias = directory.parent.parent / "CYCLE-999997"
    alias.symlink_to(directory.parent, target_is_directory=True)
    redirected = read_blueprint("BLP-999999", path=str(project), cycle=alias.name)
    assert not redirected.fields.get("absence_confirmed")


def test_list_blueprints(arqux_env) -> None:
    """List blueprints and verify the created BLP appears."""
    proj = arqux_env.proj_root
    result = list_blueprints(path=str(proj))
    assert "blueprints:" in result.to_text() or "count=" in result.to_text()
    fields = result.fields if hasattr(result, "fields") else {}
    count = fields.get("count", 0)
    assert count >= 1, f"expected at least 1 blueprint, got {count}"


def test_update_blueprint_with_note(arqux_env) -> None:
    """Update a BLP with just a note (no section)."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    result = update_blueprint(bp, note="progress note added", path=str(proj), ctx=arqux_env.gov_ctx)
    assert "blueprint.update ok" in result.to_text(), result.to_text()
    body = _bp_path(proj, bp).read_text(encoding="utf-8")
    assert "progress note added" in body


def test_task_blueprint(arqux_env) -> None:
    """Mark a blueprint task as in_progress then completed."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    define_blueprint(bp, scope="x", path=str(proj), ctx=arqux_env.gov_ctx)
    _satisfy_gates_for_ready(proj, bp)
    ready_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    claim_blueprint(bp, path=str(proj), ctx=arqux_env.exec_ctx)

    from arqux.handlers.blueprint.manage import task_blueprint
    result_in_progress = task_blueprint(bp, "T-1.1", "in_progress", path=str(proj), ctx=arqux_env.exec_ctx)
    assert "blueprint.task ok" in result_in_progress.to_text(), result_in_progress.to_text()
    result_done = task_blueprint(bp, "T-1.1", "completed", evidence="task done", path=str(proj), ctx=arqux_env.exec_ctx)
    assert "blueprint.task ok" in result_done.to_text(), result_done.to_text()


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


def test_missing_cycle(arqux_env) -> None:
    """Creating a blueprint without a cycle should fail gracefully."""
    path = str(arqux_env.proj_root)
    cycles_dir = arqux_env.proj_root / ".arqux" / "cycles"
    if cycles_dir.exists():
        for c in cycles_dir.iterdir():
            import shutil
            shutil.rmtree(c)
    result = create_blueprint(obj="orphan BLP", path=path, ctx=arqux_env.gov_ctx)
    assert "error" in result.profile.lower() or "no cycles" in result.to_text().lower()


def test_double_complete(arqux_env) -> None:
    """Completing an already-done BLP must return an error."""
    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    define_blueprint(bp, scope="x", path=str(proj), ctx=arqux_env.gov_ctx)
    _satisfy_gates_for_ready(proj, bp)
    ready_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    claim_blueprint(bp, path=str(proj), ctx=arqux_env.exec_ctx)
    _clear_sections(proj, bp)
    result_first = complete_blueprint(bp, evidence="done", path=str(proj), ctx=arqux_env.exec_ctx)
    assert "blueprint.complete ok" in result_first.to_text(), result_first.to_text()
    result_second = complete_blueprint(bp, evidence="again", path=str(proj), ctx=arqux_env.exec_ctx)
    assert "error" in result_second.profile.lower() or "invalid transition" in result_second.to_text()


def test_task_blueprint_invalid_state_has_missing_step_and_next_command(arqux_env) -> None:
    from arqux.handlers.blueprint.manage import task_blueprint

    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    # Draft blueprint -> task update refused with claim next step
    draft = task_blueprint(bp, "T-1.1", "in_progress", path=str(proj), ctx=arqux_env.exec_ctx)
    assert draft.profile == "OUT-ERROR"
    assert draft.fields["code"] == "INVALID_STATE"
    assert draft.fields["missing_step"] == "blueprint.claim"
    assert draft.fields["next_command"] == f"blueprint.claim(bp_id='{bp}')"

    define_blueprint(bp, scope="x", path=str(proj), ctx=arqux_env.gov_ctx)
    _satisfy_gates_for_ready(proj, bp)
    ready_blueprint(bp, path=str(proj), ctx=arqux_env.gov_ctx)
    ready = task_blueprint(bp, "T-1.1", "in_progress", path=str(proj), ctx=arqux_env.exec_ctx)
    assert ready.fields["code"] == "INVALID_STATE"
    assert ready.fields["missing_step"] == "blueprint.claim"


def test_claimed_status_is_rejected_without_new_state(arqux_env) -> None:
    from arqux.handlers.blueprint._helpers import VALID_TRANSITIONS, _transition
    from arqux.handlers.blueprint.manage import task_blueprint

    assert "claimed" not in VALID_TRANSITIONS
    assert _transition("BP-X", "claimed", "in_progress") is not None

    proj = arqux_env.proj_root
    bp = arqux_env.bp_id
    _set_fm(proj, bp, "status", "claimed")
    blocked = task_blueprint(bp, "T-1.1", "in_progress", path=str(proj), ctx=arqux_env.exec_ctx)
    assert blocked.profile == "OUT-ERROR"
    assert blocked.fields["code"] == "INVALID_STATE"
    assert blocked.fields["missing_step"] == "blueprint.claim"
    assert blocked.fields["next_command"] == f"blueprint.claim(bp_id='{bp}')"

    item_op = task_blueprint(
        bp, "T-1.1", op="edit", title="T-1.1: x", path=str(proj), ctx=arqux_env.gov_ctx
    )
    assert item_op.fields["code"] == "INVALID_STATE"
    assert item_op.fields["missing_step"] == "blueprint.claim"
    assert item_op.fields["next_command"] == f"blueprint.claim(bp_id='{bp}')"


def test_create_blueprint_uses_project_template_override(arqux_env) -> None:
    """blueprint.create resolves the BLP mold through template_store."""
    proj = arqux_env.proj_root
    override = proj / ".arqux" / "templates" / "BLP_TEMPLATE.md"
    override.parent.mkdir(parents=True, exist_ok=True)
    override.write_text(
        "---\n"
        'blueprint_id: ""\n'
        'title: ""\n'
        'cycle: ""\n'
        'objective: ""\n'
        'status: "draft"\n'
        'governor: ""\n'
        'executor: ""\n'
        'created_at: ""\n'
        'updated_at: ""\n'
        'closed_at: ""\n'
        'priority: "medium"\n'
        'complexity: "standard"\n'
        "quality_gates@: {\n"
        "  has_clear_objective: false,\n"
        "  has_verifiable_preconditions: false,\n"
        "  has_scope_and_exclusions: false,\n"
        "  has_acceptance_criteria: false,\n"
        "  has_work_procedure: false,\n"
        "  has_required_validations: false,\n"
        "  has_learning_recorded: false,\n"
        "}\n"
        '_template_ref: "BLP_TEMPLATE.md"\n'
        "---\n"
        "<!-- BLP:TITLE -->\n# BLP-NNN: Título\n<!-- /BLP:TITLE -->\n"
        "<!-- BLP:1 -->\n## §1: Planteamiento del Problema\n_OverrideMarker_\n<!-- /BLP:1 -->\n",
        encoding="utf-8",
    )
    result = create_blueprint(
        obj="Override mold", path=str(proj), ctx=arqux_env.gov_ctx
    )
    assert result.profile == "OUT-WORK", result.to_text()
    bp_path = Path(result.fields["path"])
    assert "_OverrideMarker_" in bp_path.read_text(encoding="utf-8")
