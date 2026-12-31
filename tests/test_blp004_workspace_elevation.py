"""BLP-004 workspace elevation: meta-brain $3 KNW, provenance, dedup, gates."""

from __future__ import annotations

from pathlib import Path

from arqux.core.learning.algorithms import detect_candidates
from arqux.core.learning.document import load_brain_document
from arqux.handlers.cortex.learning import learn_elevate_handler
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.workspace import init_workspace
from arqux.permissions import (
    ROLE_AUDITOR,
    ROLE_EXECUTOR,
    ROLE_GOVERNOR,
    PermissionContext,
)

_PROJECT_BRAIN = """$0
$0:format{cortex:1.0, encoding:UTF-8}

$8: LESSONS

LNG:lesson_a{type:"process", cause:"test cause a", lesson:"Always verify the session contract before writing the summary.", prevention:"check binding first"}
LNG:lesson_b{type:"process", cause:"test cause b", lesson:"Every learner elevation must keep provenance metadata.", prevention:"record source_project"}
"""


def _setup(tmp_path: Path):
    ws = tmp_path / "ws"
    ws.mkdir()
    gov = PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    proj = ws / "my-proj"
    proj.mkdir()
    init_project(name="my-proj", path=str(proj), ctx=gov)
    (proj / ".arqux" / "brain.cortex").write_text(_PROJECT_BRAIN, encoding="utf-8")
    bound = context_set(
        project="my-proj",
        scope="CYCLE-01",
        intent="new",
        path=str(ws),
        ctx=gov,
    )
    assert bound.profile == "OUT-WORK", bound.to_text()
    doc = load_brain_document(proj)
    candidates = detect_candidates(doc)
    knw = next(c for c in candidates if c.target == "KNW")
    return ws, proj, gov, knw.candidate_id


def test_workspace_elevation_dry_run_apply_provenance_dedup_and_pulse(
    tmp_path: Path,
) -> None:
    ws, proj, gov, cid = _setup(tmp_path)
    meta = ws / ".arqux" / "meta-brain.cortex"

    dry = learn_elevate_handler(
        cid, path=str(proj), scope="workspace", ctx=gov
    )
    assert dry.profile == "OUT-WORK", dry.to_text()
    assert dry.fields["mode"] == "dry_run"
    assert dry.fields["scope"] == "workspace"
    assert dry.fields["target"] == "KNW"
    assert "source_project" in dry.fields["diff"]
    assert "my-proj" in dry.fields["diff"]
    assert "source_lesson" in dry.fields["diff"]
    assert "evidence_ref" in dry.fields["diff"]
    assert dry.fields["validation_errors"] == []

    applied = learn_elevate_handler(
        cid,
        path=str(proj),
        scope="workspace",
        apply=True,
        confirm_hash=dry.fields["preview_hash"],
        ctx=gov,
    )
    assert applied.profile == "OUT-WORK", applied.to_text()
    assert applied.fields["mode"] == "applied"
    assert applied.fields["target"] == "KNW"
    assert applied.fields["entry"].startswith("KNW:my_proj_")
    assert applied.fields["pulse_event"]

    meta_text = meta.read_text(encoding="utf-8")
    entry_name = applied.fields["entry"].split(":", 1)[1]
    assert f"KNW:{entry_name}" in meta_text
    assert "source_project" in meta_text and "my-proj" in meta_text
    assert "source_lesson" in meta_text and "LNG:lesson_a" in meta_text
    assert "evidence_ref" in meta_text

    from arqux.handlers.workspace import lessons as workspace_lessons

    listed = workspace_lessons(path=str(ws))
    assert listed.profile == "OUT-WORK", listed.to_text()
    by_name = {entry["name"]: entry for entry in listed.fields["entries"]}
    assert entry_name in by_name
    elevated = by_name[entry_name]
    assert elevated["source"] == "workspace"
    assert elevated["source_project"] == "my-proj"
    assert "LNG:lesson_a" in elevated["source_lesson"]
    assert "LNG:lesson_b" in elevated["source_lesson"]
    assert elevated["evidence_ref"] == cid
    assert "Always verify the session contract" in elevated["lesson"]

    # Deterministic dedup: re-apply same candidate keeps one entry (replace).
    again = learn_elevate_handler(
        cid,
        path=str(proj),
        scope="workspace",
        apply=True,
        confirm_hash=dry.fields["preview_hash"],
        ctx=gov,
    )
    assert again.profile == "OUT-WORK", again.to_text()
    meta_after = meta.read_text(encoding="utf-8")
    assert meta_after.count(f"KNW:{entry_name}") == 1


def test_workspace_apply_role_gates_and_axm_confirmation(tmp_path: Path) -> None:
    _, proj, gov, cid = _setup(tmp_path)
    meta = proj.parent / ".arqux" / "meta-brain.cortex"
    dry = learn_elevate_handler(cid, path=str(proj), scope="workspace", ctx=gov)
    assert dry.profile == "OUT-WORK", dry.to_text()
    preview_hash = dry.fields["preview_hash"]

    executor = PermissionContext(agent_id="jarvis", role=ROLE_EXECUTOR)
    auditor = PermissionContext(agent_id="heimdall", role=ROLE_AUDITOR)

    # Dry-run allowed for executor and auditor.
    assert learn_elevate_handler(
        cid, path=str(proj), scope="workspace", ctx=executor
    ).profile == "OUT-WORK"
    assert learn_elevate_handler(
        cid, path=str(proj), scope="workspace", ctx=auditor
    ).profile == "OUT-WORK"

    # Apply workspace: governor-only; auditor explicitly denied.
    denied_exec = learn_elevate_handler(
        cid, path=str(proj), scope="workspace", apply=True,
        confirm_hash=preview_hash, ctx=executor,
    )
    assert denied_exec.profile == "OUT-ERROR"
    assert denied_exec.fields["code"] == "PERMISSION_DENIED"
    denied_aud = learn_elevate_handler(
        cid, path=str(proj), scope="workspace", apply=True,
        confirm_hash=preview_hash, ctx=auditor,
    )
    assert denied_aud.profile == "OUT-ERROR"
    assert denied_aud.fields["code"] == "PERMISSION_DENIED"

    # AXM apply requires governor + explicit confirm_axm=true.
    axm_dry = learn_elevate_handler(
        cid, path=str(proj), scope="workspace", target="AXM", ctx=gov
    )
    assert axm_dry.profile == "OUT-WORK", axm_dry.to_text()
    denied_axm_exec = learn_elevate_handler(
        cid, path=str(proj), scope="workspace", target="AXM", apply=True,
        confirm_hash=axm_dry.fields["preview_hash"], ctx=executor,
    )
    assert denied_axm_exec.profile == "OUT-ERROR"
    assert denied_axm_exec.fields["code"] == "PERMISSION_DENIED"
    missing_confirm = learn_elevate_handler(
        cid, path=str(proj), scope="workspace", target="AXM", apply=True,
        confirm_hash=axm_dry.fields["preview_hash"], ctx=gov,
    )
    assert missing_confirm.profile == "OUT-ERROR"
    assert missing_confirm.fields["code"] == "INVALID_ARGS"
    assert missing_confirm.fields["field"] == "confirm_axm"

    from arqux.core.state._crud import cortex_error_diagnostics

    diags_before = cortex_error_diagnostics(meta)
    axm_applied = learn_elevate_handler(
        cid,
        path=str(proj),
        scope="workspace",
        target="AXM",
        apply=True,
        confirm_axm=True,
        confirm_hash=axm_dry.fields["preview_hash"],
        ctx=gov,
    )
    # AXM in the Level-1 meta-brain would corrupt it (codec E023): refused.
    assert axm_applied.profile == "OUT-ERROR", axm_applied.to_text()
    assert "Level-1" in axm_applied.to_text() or "AXM" in axm_applied.to_text()
    diags_after = cortex_error_diagnostics(meta)
    assert len(diags_after) == len(diags_before)
    assert "AXM:" not in meta.read_text(encoding="utf-8")


def test_workspace_elevation_fails_closed_without_meta_brain(tmp_path: Path) -> None:
    ws, proj, gov, cid = _setup(tmp_path)
    (ws / ".arqux" / "meta-brain.cortex").unlink()
    out = learn_elevate_handler(cid, path=str(proj), scope="workspace", ctx=gov)
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "NOT_FOUND"
    assert not (ws / ".arqux" / "meta-brain.cortex").exists()
