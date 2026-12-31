"""Tests for template.list / template.get / template.refresh (CYCLE-26 / BLP-019)."""

from __future__ import annotations

import hashlib
import inspect
import os
from pathlib import Path

import pytest

from arqux import template_store
from arqux.handlers import REGISTRY
from arqux.handlers.handler import _load_guides, _tier_of, how_to, list_handlers
from arqux.handlers.project import init_project
from arqux.handlers.template import template_get, template_list, template_refresh
from arqux.handlers.workspace import init_workspace
from arqux.permissions import (
    CONDITIONAL_MUTATING,
    GOVERNOR_ONLY,
    MUTATING_HANDLERS,
    PermissionContext,
)

CTX = PermissionContext(agent_id="test-governor", role="governor")
AUDITOR = PermissionContext(agent_id="auditor", role="auditor")
EXECUTOR = PermissionContext(agent_id="executor", role="executor")
ANONYMOUS = PermissionContext(agent_id="anonymous", role="auditor")


def _make_env(tmp_path: Path) -> tuple[Path, Path]:
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    init_workspace(path=str(ws), ctx=CTX)
    init_project(name="proj", path=str(proj), ctx=CTX)
    return ws, proj


def _snapshot(root: Path) -> dict[str, tuple[str, int]]:
    out: dict[str, tuple[str, int]] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        out[rel] = (
            hashlib.sha256(path.read_bytes()).hexdigest(),
            path.stat().st_mtime_ns,
        )
    return out


# ---------------------------------------------------------------------------
# Read-only surface (CA-02 / CA-03)
# ---------------------------------------------------------------------------


def test_template_list_and_get_are_readonly_without_writes_or_pulse(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    before = _snapshot(tmp_path)

    listed = template_list(path=str(proj), ctx=CTX)
    assert listed.profile == "OUT-WORK", listed.to_text()
    entries = {e["kind"]: e for e in listed.fields["entries"]}
    assert "blp" in entries and "task" in entries
    assert entries["blp"]["markers_count"] == 19
    assert entries["task"]["file"] == "TASK_TEMPLATE.md"

    full = template_get(kind="blp", path=str(proj), ctx=CTX)
    assert full.profile == "OUT-WORK", full.to_text()
    assert full.fields["kind"] == "blp"
    assert full.fields["content"]
    assert "<!-- BLP:TITLE -->" in full.fields["content"]
    assert full.fields["effective_sha256"] == full.fields["sha256"]
    assert full.fields["packaged_sha256"]
    assert full.fields["next_handlers"]
    assert full.fields["format_contract"]

    meta = template_get(
        kind="blueprint",
        source="auto",
        include_content=False,
        path=str(proj),
        ctx=CTX,
    )
    assert meta.profile == "OUT-WORK"
    assert meta.fields["kind"] == "blp"
    assert "content" not in meta.fields
    assert meta.fields["markers"]
    assert meta.fields["markers_count"] == 19
    assert meta.fields["size"] > 0
    assert meta.fields["next_handlers"]

    after = _snapshot(tmp_path)
    assert before == after, "template.list/template.get must never write or emit PULSE"


def test_template_get_sources_and_alias_contract(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    packaged = template_get(kind="task", source="packaged", ctx=CTX)
    assert packaged.profile == "OUT-WORK"
    assert packaged.fields["source"] == "packaged"
    assert packaged.fields["override"] is False

    workspace = template_get(kind="task", source="workspace", path=str(proj), ctx=CTX)
    assert workspace.profile == "OUT-WORK"
    assert workspace.fields["source"] == "workspace"
    assert workspace.fields["override"] is True

    # learn_policies has no workspace source by canon.
    lp = template_get(
        kind="learn-policies", source="workspace", path=str(proj), ctx=CTX
    )
    assert lp.profile == "OUT-ERROR"
    assert lp.fields["code"] == "TEMPLATE_SOURCE_UNAVAILABLE"
    assert "project" in str(lp.fields.get("scope_order"))


def test_template_unknown_kind_and_missing_root_errors_are_instructive() -> None:
    missing = template_get(kind="not-a-kind", path="/", ctx=CTX)
    assert missing.profile == "OUT-ERROR"
    assert missing.fields["code"] == "TEMPLATE_UNKNOWN_KIND"
    assert missing.fields.get("kinds")
    assert missing.fields.get("aliases")
    assert missing.fields.get("next_command")

    invalid_source = template_get(
        kind="blp", source="bogus", path="/", ctx=CTX
    )
    assert invalid_source.profile == "OUT-ERROR"
    assert invalid_source.fields["code"] == "TEMPLATE_SOURCE_UNAVAILABLE"
    assert invalid_source.fields.get("valid_sources")

    no_root_get = template_get(kind="blp", ctx=CTX)
    assert no_root_get.profile == "OUT-ERROR"
    assert no_root_get.fields["code"] == "TEMPLATE_ROOT_UNRESOLVED"
    assert no_root_get.fields.get("next_command")

    no_root_list = template_list(ctx=CTX)
    assert no_root_list.profile == "OUT-ERROR"
    assert no_root_list.fields["code"] == "TEMPLATE_ROOT_UNRESOLVED"

    no_root_refresh = template_refresh(path=None, ctx=CTX)
    assert no_root_refresh.profile == "OUT-ERROR"
    assert no_root_refresh.fields["code"] == "TEMPLATE_ROOT_UNRESOLVED"


def test_template_handlers_reject_traversal_and_symlink_escape(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    for bad_kind in ("../etc/passwd", "/etc/passwd", "blp/../../secrets"):
        out = template_get(kind=bad_kind, path=str(proj), ctx=CTX)
        assert out.profile == "OUT-ERROR", bad_kind
        assert out.fields["code"] == "TEMPLATE_UNKNOWN_KIND"

    # Arbitrary absolute path with a rogue BLP_TEMPLATE.md is never read.
    rogue = tmp_path / "rogue"
    rogue.mkdir()
    (rogue / "BLP_TEMPLATE.md").write_text("ROGUE CONTENT\n", encoding="utf-8")
    out = template_get(kind="blp", path=str(rogue), ctx=CTX)
    assert out.profile == "OUT-ERROR"
    assert "ROGUE CONTENT" not in out.to_text()

    # Symlink escaping the canonical templates root is rejected.
    outside = tmp_path / "outside.md"
    outside.write_text("OUTSIDE SECRET\n", encoding="utf-8")
    blp_ws = ws / ".arqux" / "templates" / "BLP_TEMPLATE.md"
    blp_ws.unlink()
    os.symlink(outside, blp_ws)
    out = template_get(kind="blp", path=str(proj), ctx=CTX)
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "TEMPLATE_SOURCE_UNAVAILABLE"
    assert "OUTSIDE SECRET" not in out.to_text()


# ---------------------------------------------------------------------------
# Refresh: preview/apply/force/PULSE/roles (CA-04)
# ---------------------------------------------------------------------------


def test_refresh_preview_then_apply_records_pulse(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    task_ws = ws / ".arqux" / "templates" / "TASK_TEMPLATE.md"
    task_ws.unlink()

    before = _snapshot(tmp_path)
    preview = template_refresh(kind="task", path=str(proj), ctx=EXECUTOR)
    assert preview.profile == "OUT-WORK", preview.to_text()
    assert preview.fields["mode"] == "preview"
    assert preview.fields["dry_run"] is True
    assert not task_ws.exists()
    assert preview.fields["pulse_event"] == ""
    assert _snapshot(tmp_path) == before

    applied = template_refresh(
        kind="task", dry_run=False, path=str(proj), ctx=EXECUTOR
    )
    assert applied.profile == "OUT-WORK", applied.to_text()
    assert applied.fields["mode"] == "apply"
    assert task_ws.exists()
    assert task_ws.read_bytes().endswith(b"\n")
    assert b"\r\n" not in task_ws.read_bytes()
    pulse_event = applied.fields["pulse_event"]
    assert pulse_event.startswith("E-")

    from arqux.pulse import read_pulse_from_brain

    events = read_pulse_from_brain(proj, limit=None)
    matching = [e for e in events if e.get("kind") == "template_refresh"]
    assert matching, events
    assert any(
        e.get("id") == pulse_event or e.get("event") == pulse_event
        for e in matching
    )
    assert "template_refresh" in matching[-1].get("payload", "")


def test_refresh_override_requires_force_and_keeps_backup(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    task_ws = ws / ".arqux" / "templates" / "TASK_TEMPLATE.md"
    task_ws.write_text("LOCAL OVERRIDE\n", encoding="utf-8")

    preview = template_refresh(kind="task", path=str(proj), ctx=EXECUTOR)
    assert preview.profile == "OUT-WORK"
    assert preview.fields["entries"][0]["status"] == "would_replace_only_with_force"

    denied = template_refresh(
        kind="task", dry_run=False, force=False, path=str(proj), ctx=EXECUTOR
    )
    assert denied.profile == "OUT-ERROR"
    assert denied.fields["code"] == "TEMPLATE_OVERRIDE_DIFF"
    assert denied.fields.get("next_command")
    assert task_ws.read_text(encoding="utf-8") == "LOCAL OVERRIDE\n"

    applied = template_refresh(
        kind="task", dry_run=False, force=True, path=str(proj), ctx=EXECUTOR
    )
    assert applied.profile == "OUT-WORK"
    assert applied.fields["entries"][0]["status"] == "replaced"
    bak = task_ws.with_suffix(".md.bak")
    assert bak.exists() and bak.read_text(encoding="utf-8") == "LOCAL OVERRIDE\n"


def test_refresh_role_matrix_auditor_preview_ok_apply_denied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ARQUX_STRICT_ROLES", "1")
    ws, proj = _make_env(tmp_path)
    task_ws = ws / ".arqux" / "templates" / "TASK_TEMPLATE.md"
    task_ws.unlink()

    preview = template_refresh(kind="task", path=str(proj), ctx=AUDITOR)
    assert preview.profile == "OUT-WORK", preview.to_text()
    assert preview.fields["mode"] == "preview"
    assert not task_ws.exists()

    applied = template_refresh(
        kind="task", dry_run=False, path=str(proj), ctx=AUDITOR
    )
    assert applied.profile == "OUT-ERROR"
    assert applied.fields["code"] == "PERMISSION_DENIED"
    assert applied.fields.get("template_error") == "TEMPLATE_WRITE_DENIED"
    assert "TEMPLATE_WRITE_DENIED" in applied.message
    assert not task_ws.exists()

    anon = template_refresh(
        kind="task", dry_run=False, path=str(proj), ctx=ANONYMOUS
    )
    assert anon.profile == "OUT-ERROR"
    assert anon.fields["code"] == "PERMISSION_DENIED"
    assert not task_ws.exists()

    by_executor = template_refresh(
        kind="task", dry_run=False, path=str(proj), ctx=EXECUTOR
    )
    assert by_executor.profile == "OUT-WORK", by_executor.to_text()
    assert task_ws.exists()
    assert by_executor.fields["pulse_event"].startswith("E-")


# ---------------------------------------------------------------------------
# Contract, tier and guide coverage (CA-06 / CA-07 / CA-08)
# ---------------------------------------------------------------------------


def test_template_task_kind_exposes_adhoc_task_mold() -> None:
    out = template_get(kind="task", source="packaged", ctx=CTX)
    assert out.profile == "OUT-WORK"
    content = out.fields["content"]
    for key in (
        "obj",
        "pre",
        "proc",
        "ac",
        "blk",
        "assignee",
        "complexity",
        "priority",
        "cycle",
    ):
        assert key in content, key
    assert "T-NNN" in content
    assert "§14" in content
    assert "no reemplaza" in content.lower()


def test_template_handlers_are_nano_readonly_and_refresh_is_conditional() -> None:
    from arqux.handlers.handler import NANO_HANDLERS

    for name in ("template.list", "template.get", "template.refresh"):
        assert _tier_of(name) == "NANO"
        assert name in NANO_HANDLERS
        assert name in REGISTRY
        assert name not in MUTATING_HANDLERS
        assert name not in GOVERNOR_ONLY
    assert "template.list" not in CONDITIONAL_MUTATING
    assert "template.get" not in CONDITIONAL_MUTATING
    assert CONDITIONAL_MUTATING["template.refresh"] == ()
    assert "dry_run" in inspect.signature(REGISTRY["template.refresh"].fn).parameters
    assert inspect.signature(REGISTRY["template.refresh"].fn).parameters["dry_run"].default is True
    assert (
        inspect.signature(REGISTRY["template.get"].fn).parameters["include_content"].default
        is True
    )
    nan_names = {
        entry["name"] if isinstance(entry, dict) else entry
        for block in list_handlers("NANO", limit=500).values()
        if isinstance(block, dict)
        for entry in block.get("handlers", [])
    }
    assert {"template.list", "template.get", "template.refresh"} <= nan_names


def test_plantillas_gde_and_pointers_accessible_without_filesystem() -> None:
    out = how_to(intent="plantillas")
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["topic"] == "plantillas"
    guide = out.fields["guide"]
    assert "template.list" in guide
    assert "template.get" in guide
    assert "template.refresh" in guide
    assert "filesystem" in guide.lower()
    assert "template.list" in out.fields["handlers_involved"]

    guides = {g["topic"]: g for g in _load_guides(include_domains=True)}
    for topic in (
        "ciclo_blueprint",
        "tarea_blueprint_checkbox",
        "blueprint",
        "ciclo",
        "tarea",
        "blueprint_lifecycle",
    ):
        assert "template." in guides[topic]["steps"], topic

    # Error hints in consumers point at template.get/template.refresh.
    from arqux.blueprint.template import parse_blp_template

    assert "template.get" in (
        Path(__file__).resolve().parents[1] / "src/arqux/handlers/blueprint/lifecycle.py"
    ).read_text(encoding="utf-8")
    assert parse_blp_template  # imported consumer still available
    assert template_store.resolve("task", source="packaged").file == "TASK_TEMPLATE.md"
