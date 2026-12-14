"""CYCLE-22 audit R1 — upgrade path 0.9.0 → 1.0.0.

The strict parser stays strict; the CLI/MCP boundary translates the
failure into an actionable diagnosis, and ``cortex-migrate`` is
idempotent, honest about formats and truthful about batch failures.
"""

from __future__ import annotations

import hashlib

from click.testing import CliRunner

from arqux.cli import main
from arqux.core.state._project import CortexParseError
from arqux.cortex.diagnostics import (
    KIND_FORMAT_OLD,
    KIND_INTEGRITY,
    KIND_UNREADABLE,
    classify_cortex_failure,
)
from arqux.cortex.migration import inspect_file, migrate_file, migrate_tree
from arqux.cortex.reader import cortex_to_dict
from arqux.cortex.writer import write_cortex_from_json


def _legacy_document() -> str:
    return (
        "$0\n"
        'GSIG:LNG{name:"lesson", type:"attrs", risk:"M", '
        'layer:"Episodic", description:"Lesson"}\n'
        "$1: DATA\n"
        'LNG:first{type:"process", lesson:"legacy"}\n'
    )


def _legacy_multiline() -> str:
    # Bodies with embedded newlines were the casualty of the audit's
    # re-escape bug (Alfred's identity file grew \\n -> \\\\n on pass 2).
    doc = cortex_to_dict(_legacy_document())
    doc["sections"][0]["entries"].append(
        {
            "sigil": "LNG",
            "name": "multiline",
            "attrs": {"body": "line one\nline two\nline three"},
        }
    )
    return write_cortex_from_json(doc)


def _g010_error(path: str) -> CortexParseError:
    return CortexParseError(
        f"cannot parse sigil-format artifact {path}: "
        "G010_FORMAT_REQUIRED @ 0:0 — Missing $0:format declaration. "
        "Refusing to degrade to the legacy parser."
    )


# -- T-1.1: actionable classification -------------------------------------


def test_classifier_marks_missing_dialect_as_format_old() -> None:
    diag = classify_cortex_failure(_g010_error("/ws/.arqux/brain.cortex"))
    assert diag["kind"] == KIND_FORMAT_OLD
    assert diag["code"] == "MIGRATION_REQUIRED"
    assert diag["path"] == "/ws/.arqux/brain.cortex"
    assert "cortex-migrate" in diag["remediation"]


def test_classifier_marks_integrity_failures() -> None:
    diag = classify_cortex_failure(
        CortexParseError("integrity violation in /x/brain.cortex: hash mismatch")
    )
    assert diag["kind"] == KIND_INTEGRITY
    assert diag["code"] == "INTEGRITY_FAILED"
    assert "cortex-seal" in diag["remediation"]


def test_classifier_marks_unreadable_io() -> None:
    diag = classify_cortex_failure(OSError("permission denied"))
    assert diag["kind"] == KIND_UNREADABLE


def test_cli_boundary_translates_g010(tmp_path) -> None:
    # A governed tree whose brain.cortex is a legacy (no $0:format) file:
    # `project status` must fail fast with an actionable message — never a
    # traceback (audit R1 reproduction).
    gov = tmp_path / ".arqux"
    gov.mkdir()
    (gov / "brain.cortex").write_text(_legacy_document(), encoding="utf-8")
    runner = CliRunner()
    result = runner.invoke(
        main, ["call", "project.status", f"path={tmp_path}"]
    )
    assert result.exit_code != 0
    assert "MIGRATION_REQUIRED" in result.output
    assert "format_old" in result.output
    assert "cortex-migrate" in result.output
    assert "Traceback" not in result.output


# -- T-1.2: honest migration -----------------------------------------------


def test_inspect_reports_the_real_target_format(tmp_path) -> None:
    source = tmp_path / "legacy.cortex"
    source.write_text(_legacy_document(), encoding="utf-8")
    plan = inspect_file(source)
    assert plan["source_format"] == "legacy"
    assert plan["target_format"] == "1.0"
    assert plan["changed"] is True


def test_second_pass_is_a_noop(tmp_path) -> None:
    source = tmp_path / "legacy.cortex"
    source.write_text(_legacy_document(), encoding="utf-8")
    first = migrate_file(source, dry_run=False)
    assert first["status"] == "migrated"
    digest_after_first = hashlib.sha256(source.read_bytes()).hexdigest()

    second = migrate_file(source, dry_run=False)
    assert second["status"] == "unchanged"
    assert second["already_migrated"] is True
    assert hashlib.sha256(source.read_bytes()).hexdigest() == digest_after_first


def test_multiline_bodies_survive_two_passes(tmp_path) -> None:
    source = tmp_path / "multi.cortex"
    source.write_text(_legacy_multiline(), encoding="utf-8")
    migrate_file(source, dry_run=False)
    pass1 = source.read_text(encoding="utf-8")
    migrate_file(source, dry_run=False)
    # Audit R1: a second apply must not gain extra escapes or alter bytes.
    assert source.read_text(encoding="utf-8") == pass1
    # …and the content still round-trips to the same entries.
    body = str(cortex_to_dict(pass1))
    assert "line one" in body and "line three" in body


def test_batch_exit_code_reports_failures(tmp_path) -> None:
    good = tmp_path / "good.cortex"
    good.write_text(_legacy_document(), encoding="utf-8")
    bad = tmp_path / "bad.cortex"
    bad.write_bytes(b"\x00\xff\x00 not cortex at all")
    results = migrate_tree(tmp_path, dry_run=True)
    statuses = {r["path"].split("/")[-1]: r.get("status") for r in results}
    assert statuses["bad.cortex"] in {"unreadable", "unparseable"}
    runner = CliRunner()
    result = runner.invoke(main, ["cortex-migrate", str(tmp_path)])
    assert result.exit_code == 1
    assert "failure" in result.output + (result.stderr or "")


def test_tree_apply_never_drops_the_batch(tmp_path) -> None:
    # One poisoned file must not stop the rest from migrating.
    good = tmp_path / "good.cortex"
    good.write_text(_legacy_document(), encoding="utf-8")
    bad = tmp_path / "bad.cortex"
    bad.write_bytes(b"\x00\xff\x00")
    results = migrate_tree(tmp_path, dry_run=False)
    assert any(r.get("status") == "migrated" for r in results)
    assert any(r.get("status") in {"unparseable", "unreadable", "error"} for r in results)


# -- T-1.1 surface: task.list remediation ----------------------------------


def test_task_list_reports_remediation_on_parse_errors(
    workspace_root, governor_ctx
) -> None:
    from arqux.handlers import project, task, workspace
    from arqux.handlers.cycle import create_cycle

    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    project_dir = workspace_root / "my-app"
    project_dir.mkdir()
    project.init_project(name="my-app", path=str(project_dir))
    cycle = create_cycle(name="Test cycle", path=str(project_dir))
    cycle_id = cycle.fields["cycle_id"]
    tasks_dir = project_dir / ".arqux" / "cycles" / cycle_id / "tasks"
    tasks_dir.mkdir(parents=True)
    (tasks_dir / "T-001.cortex").write_text(
        _legacy_document(), encoding="utf-8"
    )
    out = task.list_tasks(path=str(project_dir), ctx=governor_ctx)
    text = out.to_text() if hasattr(out, "to_text") else str(out)
    assert "parse_errors" in text
    assert "format_old" in text
    assert "cortex-migrate" in text
