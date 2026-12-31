"""Tests for the unified template store (CYCLE-26 / BLP-019)."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from arqux import template_store
from arqux.blueprint.template import parse_blp_template
from arqux.handlers.cycle import (
    _manifest_body_has_placeholders,
    parse_cycle_template,
)
from arqux.handlers.project import init_project
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext

ROOT = Path(__file__).resolve().parent.parent
CTX = PermissionContext(agent_id="test-governor", role="governor")


def _make_env(tmp_path: Path) -> tuple[Path, Path]:
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    init_workspace(path=str(ws), ctx=CTX)
    init_project(name="proj", path=str(proj), ctx=CTX)
    return ws, proj


def _write_custom(path: Path, marker: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(marker, encoding="utf-8")


def test_kinds_and_aliases_are_closed_allowlist() -> None:
    for kind in (
        "blp",
        "cycle_manifest",
        "task",
        "identity",
        "learn_policies",
        "delegation_envelope",
        "brain",
        "meta_brain",
        "quickstart_es",
        "quickstart_en",
        "agents",
        "agents_lite",
        "agents_full",
    ):
        assert kind in template_store.KINDS
    assert template_store.resolve_kind("blueprint") == "blp"
    assert template_store.resolve_kind("plantilla") == "blp"
    assert template_store.resolve_kind("manifiesto") == "cycle_manifest"
    assert template_store.resolve_kind("ciclo") == "cycle_manifest"
    assert template_store.resolve_kind("tarea") == "task"
    assert template_store.resolve_kind("ad hoc") == "task"
    assert template_store.resolve_kind("identidad") == "identity"
    assert template_store.resolve_kind("learn-policies") == "learn_policies"
    assert template_store.resolve_kind("delegation") == "delegation_envelope"
    assert template_store.resolve_kind("meta-brain") == "meta_brain"
    assert template_store.resolve_kind("empieza") == "quickstart_es"

    with pytest.raises(template_store.TemplateStoreError) as exc:
        template_store.resolve_kind("../etc/passwd")
    assert exc.value.code == "TEMPLATE_UNKNOWN_KIND"
    assert exc.value.details["kinds"]
    assert exc.value.details["aliases"]


def test_no_root_resolves_packaged_only_not_cwd(tmp_path: Path, monkeypatch) -> None:
    ws, proj = _make_env(tmp_path)
    project_template = proj / ".arqux" / "templates" / "BLP_TEMPLATE.md"
    _write_custom(project_template, "<!-- BLP:1 -->\nCUSTOM PROJECT\n<!-- /BLP:1 -->\n")
    monkeypatch.chdir(proj)

    packaged = template_store.resolve("blp")
    assert packaged.source == "packaged"
    assert packaged.path == template_store.TEMPLATES_DIR / "BLP_TEMPLATE.md"
    assert "CUSTOM PROJECT" not in packaged.content

    # Helpers without root are deterministic (packaged), never cwd.
    parsed = parse_blp_template()
    assert parsed.fields["source"] == "packaged"
    assert parsed.fields["markers"]["BLP:1"] == "<!-- BLP:1 -->"

    # Explicit root honours the canonical override chain.
    resolved = template_store.resolve("blp", root=proj)
    assert resolved.source == "project"
    assert "CUSTOM PROJECT" in resolved.content
    parsed_root = parse_blp_template(root=proj)
    assert parsed_root.fields["source"] == "project"

    cycle_packaged = parse_cycle_template()
    cycle_project = parse_cycle_template(root=proj)
    assert cycle_packaged  # packaged markers exist
    assert cycle_project == cycle_packaged  # project has no cycle override; falls back
    assert _manifest_body_has_placeholders(
        "---\ncycle_id: x\n---\n_Ítem 1_\n", root=proj
    )


def test_arbitrary_dir_with_blp_template_is_not_a_source(tmp_path: Path) -> None:
    rogue = tmp_path / "rogue"
    rogue.mkdir()
    _write_custom(rogue / "BLP_TEMPLATE.md", "<!-- BLP:1 -->\nROGUE\n<!-- /BLP:1 -->\n")
    result = parse_blp_template(path=str(rogue))
    assert result.profile == "OUT-WORK"
    assert result.fields["source"] == "packaged"
    assert "ROGUE" not in result.fields["markers"].get("BLP:1", "")


def test_precedence_project_workspace_packaged_per_kind(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    project_tpl = proj / ".arqux" / "templates" / "BLP_TEMPLATE.md"
    workspace_tpl = ws / ".arqux" / "templates" / "BLP_TEMPLATE.md"

    _write_custom(workspace_tpl, "<!-- BLP:1 -->\nWORKSPACE\n<!-- /BLP:1 -->\n")
    assert template_store.resolve("blp", root=proj).source == "workspace"

    _write_custom(project_tpl, "<!-- BLP:1 -->\nPROJECT\n<!-- /BLP:1 -->\n")
    res = template_store.resolve("blp", root=proj)
    assert res.source == "project"
    assert res.override is True
    assert res.differs_from_packaged is True

    project_tpl.unlink()
    workspace_tpl.unlink()
    assert template_store.resolve("blp", root=proj).source == "packaged"

    # quickstart: workspace > packaged (no project source in scope)
    qs_ws = ws / ".arqux" / "templates" / "EMPIEZA-AQUI.es.md"
    qs_ws.write_text("LOCAL QUICKSTART\n", encoding="utf-8")
    qs = template_store.resolve("quickstart_es", root=proj)
    assert qs.source == "workspace"
    assert qs.content == "LOCAL QUICKSTART\n"
    with pytest.raises(template_store.TemplateStoreError) as exc:
        template_store.resolve("quickstart_es", root=proj, source="project")
    assert exc.value.code == "TEMPLATE_SOURCE_UNAVAILABLE"


def test_learn_policies_never_uses_workspace_and_project_wins(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    # init_project seeds a project policy; remove it to inspect the fallback.
    (proj / ".arqux" / "learn-policies.cortex").unlink()
    ws_policy_tpl = ws / ".arqux" / "templates" / "learn-policies.cortex"
    _write_custom(ws_policy_tpl, "$0\n# WORKSPACE SHOULD NEVER BE USED\n")
    res = template_store.resolve("learn_policies", root=proj)
    assert res.source == "packaged"
    assert "WORKSPACE SHOULD NEVER" not in res.content
    with pytest.raises(template_store.TemplateStoreError) as exc:
        template_store.resolve("learn_policies", root=proj, source="workspace")
    assert exc.value.code == "TEMPLATE_SOURCE_UNAVAILABLE"

    project_policy = proj / ".arqux" / "learn-policies.cortex"
    project_policy.write_text("$0\n# PROJECT POLICY\n", encoding="utf-8")
    res = template_store.resolve("learn_policies", root=proj)
    assert res.source == "project"
    assert res.path == project_policy
    assert "PROJECT POLICY" in res.content


def test_agents_semantics_workspace_project_packaged(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    ws_agents = ws / "AGENTS.md"
    assert ws_agents.exists()  # workspace.init placed it
    assert template_store.resolve("agents", root=proj).source == "workspace"
    assert template_store.resolve("agents", root=proj).path == ws_agents

    project_agents = proj / ".arqux" / "AGENTS.md"
    project_agents.write_text("# project override\n", encoding="utf-8")
    # workspace still wins over project per canonical agents semantics
    assert template_store.resolve("agents", root=proj).source == "workspace"

    ws_agents.unlink()
    res = template_store.resolve("agents", root=proj)
    assert res.source == "project"
    assert res.path == project_agents

    project_agents.unlink()
    assert template_store.resolve("agents", root=proj).source == "packaged"


def test_drift_hashes_warnings_and_cortex_seal_normalization(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    # workspace copy created by init is sealed for cortex; normalized digest
    # equals the packaged content -> override but NOT stale.
    identity = template_store.resolve("identity", root=proj)
    assert identity.source == "workspace"
    assert identity.override is True
    assert identity.differs_from_packaged is False
    assert identity.packaged_sha256
    assert identity.markers == () or isinstance(identity.markers, tuple)

    task_ws = ws / ".arqux" / "templates" / "TASK_TEMPLATE.md"
    task_ws.write_text("LOCAL DIVERGENT TASK MOLD\n", encoding="utf-8")
    divergent = template_store.resolve("task", root=proj)
    assert divergent.differs_from_packaged is True
    warnings = template_store.warnings_for(divergent)
    assert any(w.startswith("CODE_TEMPLATE_STALE") for w in warnings)

    # Missing workspace copy produces the documented warning.
    blp_ws = ws / ".arqux" / "templates" / "BLP_TEMPLATE.md"
    blp_ws.unlink()
    blp = template_store.resolve("blp", root=proj)
    assert blp.missing_in_workspace is True
    assert any(
        w.startswith("CODE_TEMPLATE_MISSING_IN_WORKSPACE")
        for w in template_store.warnings_for(blp)
    )


def test_list_templates_inventory_and_legacy(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    data = template_store.list_templates(root=proj)
    by_kind = {e["kind"]: e for e in data["entries"]}
    assert "blp" in by_kind and "task" in by_kind
    assert "brain_md" not in by_kind
    assert by_kind["blp"]["markers_count"] == 19
    assert by_kind["cycle_manifest"]["markers_count"] == 9
    assert by_kind["blp"]["effective_source"] in ("project", "workspace", "packaged")
    assert by_kind["blp"]["effective_sha256"]
    assert by_kind["blp"]["packaged_sha256"]
    assert "counts" in data and data["counts"]["total"] == len(data["entries"])
    assert "by_source" in data["counts"]

    legacy = template_store.list_templates(root=proj, include_legacy=True)
    legacy_kinds = {e["kind"] for e in legacy["entries"]}
    assert {"brain_md", "brain_yaml"} <= legacy_kinds
    assert legacy["counts"]["legacy"] >= 2


def test_refresh_preview_apply_force_backup_and_skips(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    templates_dir = ws / ".arqux" / "templates"
    task_ws = templates_dir / "TASK_TEMPLATE.md"
    identity_ws = templates_dir / "identity.cortex"
    task_ws.unlink()
    identity_ws.unlink()
    (templates_dir / "learn-policies.cortex").unlink()
    assert not task_ws.exists() and not identity_ws.exists()

    preview = template_store.refresh(None, root=proj, dry_run=True)
    assert preview["mode"] == "preview"
    assert not task_ws.exists() and not identity_ws.exists()
    prev_by_kind = {e["kind"]: e for e in preview["entries"]}
    assert prev_by_kind["task"]["status"] == "would_materialize"
    assert prev_by_kind["identity"]["status"] == "would_materialize"
    assert prev_by_kind["blp"]["status"] == "noop"
    assert prev_by_kind["learn_policies"]["status"] == "skipped"
    assert "brain_md" not in prev_by_kind
    assert "task" in preview["written"]
    assert not (templates_dir / "learn-policies.cortex").exists()

    applied = template_store.refresh("task,identity", root=proj, dry_run=False)
    assert applied["mode"] == "apply"
    assert set(applied["written"]) == {"task", "identity"}
    assert task_ws.exists() and identity_ws.exists()
    # LF and sealed .cortex
    assert b"\r\n" not in task_ws.read_bytes()
    assert identity_ws.read_text(encoding="utf-8").startswith("# $INTEGRITY: sha256:")
    # no .bak for newly materialized files
    assert not (templates_dir / "TASK_TEMPLATE.md.bak").exists()
    assert not (templates_dir / "identity.cortex.bak").exists()

    # Divergent override: preview flags force, apply refuses, force replaces
    # and keeps a backup of the previous content.
    local = "LOCAL OVERRIDE KEEP ME\n"
    task_ws.write_text(local, encoding="utf-8")
    preview_diff = template_store.refresh("task", root=proj, dry_run=True)
    assert preview_diff["entries"][0]["status"] == "would_replace_only_with_force"
    with pytest.raises(template_store.TemplateStoreError) as exc:
        template_store.refresh("task", root=proj, dry_run=False, force=False)
    assert exc.value.code == "TEMPLATE_OVERRIDE_DIFF"
    assert task_ws.read_text(encoding="utf-8") == local

    replaced = template_store.refresh("task", root=proj, dry_run=False, force=True)
    assert replaced["entries"][0]["status"] == "replaced"
    bak = templates_dir / "TASK_TEMPLATE.md.bak"
    assert bak.exists()
    assert bak.read_text(encoding="utf-8") == local
    assert "Plantilla de Tarea Ad-Hoc" in task_ws.read_text(encoding="utf-8")


def test_refresh_root_unresolved_and_symlink_escape(tmp_path: Path) -> None:
    orphan = tmp_path / "orphan"
    orphan.mkdir()
    (orphan / ".arqux").mkdir()
    with pytest.raises(template_store.TemplateStoreError) as exc:
        template_store.refresh(None, root=orphan, dry_run=True)
    assert exc.value.code == "TEMPLATE_ROOT_UNRESOLVED"

    ws, proj = _make_env(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    target = outside / "BLP_TEMPLATE.md"
    target.write_text("SECRET OUTSIDE\n", encoding="utf-8")
    blp_ws = ws / ".arqux" / "templates" / "BLP_TEMPLATE.md"
    blp_ws.unlink()
    os.symlink(target, blp_ws)
    with pytest.raises(template_store.TemplateStoreError) as exc:
        template_store.resolve("blp", root=proj)
    assert exc.value.code == "TEMPLATE_SOURCE_UNAVAILABLE"
    assert "SECRET OUTSIDE" not in str(exc.value)

    # A symlinked templates dir escaping the workspace is rejected too.
    bad_ws = tmp_path / "bad_ws"
    bad_ws.mkdir()
    (bad_ws / ".arqux").mkdir()
    (bad_ws / ".arqux" / "meta-brain.cortex").write_text("$0\n", encoding="utf-8")
    outside_templates = tmp_path / "outside_templates"
    outside_templates.mkdir()
    os.symlink(outside_templates, bad_ws / ".arqux" / "templates")
    with pytest.raises(template_store.TemplateStoreError) as exc:
        template_store.refresh("task", root=bad_ws, dry_run=True)
    assert exc.value.code == "TEMPLATE_SOURCE_UNAVAILABLE"


def test_workspace_init_materializes_full_set_including_task_template(tmp_path: Path) -> None:
    ws = tmp_path / "fresh"
    ws.mkdir()
    init_workspace(path=str(ws), ctx=CTX)
    templates = ws / ".arqux" / "templates"
    names = {p.name for p in templates.iterdir() if p.is_file() and not p.name.endswith(".lock")}
    expected_pkg = {
        spec.file for spec in template_store.workspace_template_specs()
    } | set(template_store.WORKSPACE_EXTRA_TEMPLATE_FILES)
    assert expected_pkg <= names
    assert "TASK_TEMPLATE.md" in names
    assert "identity.cortex" in names
    assert "delegation-envelope.cortex" in names
    assert "EMPIEZA-AQUI.es.md" in names
    assert "EMPIEZA-AQUI.en.md" in names
    assert "learn-policies.cortex" in names
    assert "meta-brain.md" in names
    # existing overrides are preserved on re-init
    (templates / "TASK_TEMPLATE.md").write_text("CUSTOM\n", encoding="utf-8")
    init_workspace(path=str(ws), ctx=CTX)
    assert (templates / "TASK_TEMPLATE.md").read_text(encoding="utf-8") == "CUSTOM\n"


def test_grep_invariant_single_resolver_has_no_direct_template_reads() -> None:
    """No consumer builds template paths or walks the fs directly."""
    offenders: list[str] = []
    for py in sorted((ROOT / "src" / "arqux").rglob("*.py")):
        rel = py.relative_to(ROOT).as_posix()
        if rel.endswith("template_store.py") or rel.endswith("constants.py"):
            continue
        text = py.read_text(encoding="utf-8")
        if "_find_workspace_template" in text:
            offenders.append(f"{rel}: _find_workspace_template")
        for match in re.finditer(r"/\s*[\"']templates[\"']", text):
            line = text[: match.start()].count("\n") + 1
            offenders.append(f"{rel}:{line}: direct templates path")
        if "TEMPLATES_DIR" in text:
            line = text[: text.index("TEMPLATES_DIR")].count("\n") + 1
            offenders.append(f"{rel}:{line}: TEMPLATES_DIR direct use")
    assert not offenders, "\n".join(offenders)
