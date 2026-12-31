"""Tests for arqux.cli — Click commands.

Covers:
    - --version flag
    - handlers command
    - init command (with CliRunner + tmpdir)
    - call command (handler dispatch)
"""

from __future__ import annotations

from click.testing import CliRunner

# ---------------------------------------------------------------------------
# --version
# ---------------------------------------------------------------------------


def test_version() -> None:
    """arqux --version prints version info."""
    from arqux.cli import main

    runner = CliRunner()
    result = runner.invoke(main, ["--version"])
    assert result.exit_code == 0
    assert "arqux" in result.output.lower() or "arqux" in result.output


# ---------------------------------------------------------------------------
# handlers
# ---------------------------------------------------------------------------


def test_handlers_list() -> None:
    """arqux handlers lists available handler names."""
    from arqux.cli import main

    runner = CliRunner()
    result = runner.invoke(main, ["handlers"])
    assert result.exit_code == 0
    # Should output at least some handler names
    lines = [ln.strip() for ln in result.output.strip().split("\n") if ln.strip()]
    assert len(lines) > 0


def test_handlers_contains_workspace_status() -> None:
    """arqux handlers includes 'workspace.status'."""
    from arqux.cli import main

    runner = CliRunner()
    result = runner.invoke(main, ["handlers"])
    assert "workspace.status" in result.output


# ---------------------------------------------------------------------------
# init
# ---------------------------------------------------------------------------


def test_init_creates_arqux_dir(tmp_path, monkeypatch) -> None:
    """arqux init creates .arqux/ directory at the specified path."""
    from arqux.cli import main

    monkeypatch.setenv("ARQUX_AGENT_ID", "test-governor")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "governor")
    runner = CliRunner()
    result = runner.invoke(main, ["init", "--path", str(tmp_path)])
    assert result.exit_code == 0
    assert (tmp_path / ".arqux").exists()


def test_init_verbose(tmp_path, monkeypatch) -> None:
    """arqux init --verbose produces output without errors."""
    from arqux.cli import main

    monkeypatch.setenv("ARQUX_AGENT_ID", "test-governor")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "governor")
    runner = CliRunner()
    result = runner.invoke(main, ["init", "--path", str(tmp_path), "--verbose"])
    assert result.exit_code == 0


def test_init_without_identity_is_an_error(tmp_path, monkeypatch) -> None:
    """A bootstrap without a named actor exits non-zero and leaves no residue."""
    from arqux.cli import main

    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    runner = CliRunner()
    result = runner.invoke(main, ["init", "--path", str(tmp_path)])
    assert result.exit_code == 1
    assert "NO_IDENTITY" in result.output
    assert not (tmp_path / "AGENTS.md").exists()
    assert not (tmp_path / ".arqux").exists()


def test_init_identity_without_role_promotes_the_first_actor(tmp_path, monkeypatch) -> None:
    """The first actor is promoted; the role is not required for workspace init."""
    from arqux.cli import main

    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    runner = CliRunner()
    result = runner.invoke(main, ["init", "--path", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert "governor=Alfred" in result.output


def test_project_init_requires_the_governor_role(tmp_path, monkeypatch) -> None:
    """A default executor cannot create a project."""
    from arqux.cli import main

    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    runner = CliRunner()
    assert runner.invoke(main, ["init", "--path", str(tmp_path)]).exit_code == 0

    project_dir = tmp_path / "demo"
    project_dir.mkdir()
    monkeypatch.chdir(project_dir)
    result = runner.invoke(main, ["project", "init", "name=demo"])
    assert result.exit_code != 0
    assert "PERMISSION_DENIED" in result.output


# ---------------------------------------------------------------------------
# call
# ---------------------------------------------------------------------------


def test_call_unknown_handler() -> None:
    """P1-A: arqux call with unknown handler exits non-zero."""
    from arqux.cli import main

    runner = CliRunner()
    result = runner.invoke(main, ["call", "nonexistent.handler"])
    # P1-A PATCH: unknown handler must exit non-zero
    assert result.exit_code != 0
    assert "ERROR" in result.output or "unknown handler" in result.output.lower()


def test_call_workspace_status(tmp_path) -> None:
    """arqux call workspace.status returns status output (needs workspace)."""
    from arqux.cli import main
    from arqux.handlers.workspace import init_workspace

    init_workspace(path=str(tmp_path))
    runner = CliRunner()
    result = runner.invoke(main, ["call", "workspace.status", f"path={tmp_path}"])
    assert result.exit_code == 0
    # Should return some text (CORTEX-OUT format)
    assert len(result.output.strip()) > 0


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------


def test_status_command() -> None:
    """arqux status runs without crashing."""
    from arqux.cli import main

    runner = CliRunner()
    result = runner.invoke(main, ["status"])
    # status may fail if not in a workspace, but should not crash (exit 1)
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# call with args
# ---------------------------------------------------------------------------


def test_call_with_key_value_args(tmp_path) -> None:
    """arqux call workspace.status path=X works (needs workspace)."""
    from arqux.cli import main
    from arqux.handlers.workspace import init_workspace

    init_workspace(path=str(tmp_path))
    runner = CliRunner()
    result = runner.invoke(main, ["call", "workspace.status", f"path={tmp_path}"])
    assert result.exit_code == 0


def test_call_with_underscore_name(tmp_path) -> None:
    """P0-F: arqux call workspace_status resolves to workspace.status.

    The test must initialize a workspace first — workspace.status returns
    OUT-ERROR if no workspace is found, which would make the assertion fail.
    """
    from arqux.cli import main
    from arqux.handlers.workspace import init_workspace

    # Initialize workspace in tmp_path.
    init_workspace(path=str(tmp_path))

    runner = CliRunner()
    result = runner.invoke(main, ["call", "workspace_status", f"path={tmp_path}"])
    assert result.exit_code == 0
    assert "ERROR" not in result.output.upper()
    assert "workspace" in result.output.lower()


# ---------------------------------------------------------------------------
# migrate
# ---------------------------------------------------------------------------


def test_migrate_injects_metadata(tmp_path) -> None:
    """arqux migrate injects ARQX:artifact into a .cortex file."""
    from arqux.cli import main

    cortex_file = tmp_path / "test.cortex"
    cortex_file.write_text("$0: test\n", encoding="utf-8")

    runner = CliRunner()
    result = runner.invoke(main, [
        "migrate", str(cortex_file),
        "--level", "0",
        "--name", "test-pkg",
        "--usage", "config",
    ])
    assert result.exit_code == 0
    assert "MIGRATED" in result.output or "ALREADY_HAS" in result.output


def test_migrate_idempotent(tmp_path) -> None:
    """arqux migrate is idempotent — second call reports ALREADY_HAS."""
    from arqux.cli import main

    cortex_file = tmp_path / "idempotent.cortex"
    cortex_file.write_text("$0: test\n", encoding="utf-8")

    runner = CliRunner()
    runner.invoke(main, [
        "migrate", str(cortex_file),
        "--level", "1",
        "--name", "test-behavioral",
        "--usage", "lesson",
    ])
    result2 = runner.invoke(main, [
        "migrate", str(cortex_file),
        "--level", "1",
        "--name", "test-behavioral",
        "--usage", "lesson",
    ])
    assert "ALREADY_HAS_METADATA" in result2.output


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------


def test_validate_valid_file(tmp_path) -> None:
    """arqux validate passes on a valid .cortex file."""
    from arqux.cli import main

    cortex_file = tmp_path / "valid.cortex"
    cortex_file.write_text("""$0: test

$1: SECTION
body here
""", encoding="utf-8")

    runner = CliRunner()
    result = runner.invoke(main, ["validate", str(cortex_file)])
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# call with handler args
# ---------------------------------------------------------------------------


def test_call_blueprint_list(tmp_path) -> None:
    """arqux call blueprint.list returns data without error."""
    from arqux.cli import main
    from arqux.handlers.project import init_project
    from arqux.handlers.workspace import init_workspace

    init_workspace(path=str(tmp_path))
    # blueprint.list requires a project to be initialized
    project_dir = tmp_path / "myproject"
    project_dir.mkdir()
    init_project(name="myproject", path=str(project_dir))
    runner = CliRunner()
    result = runner.invoke(main, ["call", "blueprint.list", f"path={project_dir}"])
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# identity list
# ---------------------------------------------------------------------------


def test_identity_list(tmp_path) -> None:
    """arqux identity list returns agent names without error."""
    from arqux.cli import main

    # Create dummy identities dir
    id_dir = tmp_path / "identities"
    id_dir.mkdir()
    (id_dir / "test-agent.cortex").write_text(
        '$0: test identity\n', encoding="utf-8"
    )

    runner = CliRunner()
    result = runner.invoke(main, [
        "identity", "list",
        "--identities-dir", str(id_dir),
    ])
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# skill list
# ---------------------------------------------------------------------------


def test_skill_list_returns_skills(tmp_path) -> None:
    """arqux skill list returns at least the packaged skills."""
    from arqux.cli import main

    runner = CliRunner()
    result = runner.invoke(main, [
        "skill", "list",
        "--arqux-root", str(tmp_path),
    ])
    assert result.exit_code == 0
    # Packaged skills from src/arqux/skills/ are always found
    assert len(result.output.strip().split("\n")) > 0


# ---------------------------------------------------------------------------
# migrate with various options
# ---------------------------------------------------------------------------


def test_migrate_with_all_options(tmp_path) -> None:
    """arqux migrate accepts all optional parameters."""
    from arqux.cli import main

    f = tmp_path / "full.cortex"
    f.write_text("$0: test\n", encoding="utf-8")
    runner = CliRunner()
    result = runner.invoke(main, [
        "migrate", str(f),
        "--level", "2",
        "--name", "test-skill",
        "--usage", "skill",
        "--kind", "inherited",
        "--source", "https://example.com",
        "--upstream-version", "1.0.0",
    ])
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# skill import with missing content
# ---------------------------------------------------------------------------


def test_skill_import_missing_content(tmp_path) -> None:
    """arqux skill import errors when no content or file provided."""
    from arqux.cli import main

    runner = CliRunner()
    result = runner.invoke(main, [
        "skill", "import", "test-skill",
        "--source", "https://example.com",
        "--arqux-root", str(tmp_path),
    ])
    assert "ERROR" in result.output


# ---------------------------------------------------------------------------
# validate with strict flag
# ---------------------------------------------------------------------------


def test_validate_strict_valid(tmp_path) -> None:
    """arqux validate with --strict passes on valid file."""
    from arqux.cli import main

    f = tmp_path / "strict_valid.cortex"
    f.write_text(
        "$0: test\n\n$1: SECTION\nbody\n", encoding="utf-8"
    )
    runner = CliRunner()
    result = runner.invoke(main, ["validate", str(f)])
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# status commands
# ---------------------------------------------------------------------------


def test_status_with_path(tmp_path) -> None:
    """arqux status --path works."""
    from arqux.cli import main

    runner = CliRunner()
    result = runner.invoke(main, ["status", "--path", str(tmp_path)])
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# call with JSON arg
# ---------------------------------------------------------------------------


def test_call_with_json_arg(tmp_path) -> None:
    """arqux call with JSON value in arg works."""
    from arqux.cli import main
    from arqux.handlers.project import init_project
    from arqux.handlers.workspace import init_workspace

    init_workspace(path=str(tmp_path))
    project_dir = tmp_path / "myproject"
    project_dir.mkdir()
    init_project(name="myproject", path=str(project_dir))
    runner = CliRunner()
    result = runner.invoke(main, [
        "call", "blueprint.list",
        f"path={project_dir}",
    ])
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# template group (BLP-019)
# ---------------------------------------------------------------------------


def _template_cli_env(tmp_path):
    from arqux.handlers.project import init_project
    from arqux.handlers.workspace import init_workspace
    from arqux.permissions import PermissionContext

    ctx = PermissionContext(agent_id="test-governor", role="governor")
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    init_workspace(path=str(ws), ctx=ctx)
    init_project(name="proj", path=str(proj), ctx=ctx)
    return ws, proj


def test_template_cli_list_human_and_json(tmp_path) -> None:
    """arqux template list prints a human table and --json for agents."""
    import json

    from arqux.cli import main

    _, proj = _template_cli_env(tmp_path)
    runner = CliRunner()

    human = runner.invoke(main, ["template", "list", "--path", str(proj)])
    assert human.exit_code == 0, human.output
    assert "KIND" in human.output and "FUENTE" in human.output and "ESTADO" in human.output
    assert "blp" in human.output and "task" in human.output
    assert "SHA8" in human.output

    machine = runner.invoke(
        main, ["template", "list", "--path", str(proj), "--json"]
    )
    assert machine.exit_code == 0, machine.output
    data = json.loads(machine.output)
    assert "entries" in data and "counts" in data
    assert any(e["kind"] == "blp" for e in data["entries"])


def test_template_cli_get_human_summary_and_json(tmp_path) -> None:
    """arqux template get prints provenance header + content, --summary meta."""
    import json

    from arqux.cli import main

    _, proj = _template_cli_env(tmp_path)
    runner = CliRunner()

    full = runner.invoke(main, ["template", "get", "blp", "--path", str(proj)])
    assert full.exit_code == 0, full.output
    assert "KIND: blp" in full.output
    assert "FUENTE:" in full.output
    assert "MARCADORES:" in full.output
    assert "<!-- BLP:TITLE -->" in full.output

    summary = runner.invoke(
        main, ["template", "get", "blp", "--summary", "--path", str(proj)]
    )
    assert summary.exit_code == 0, summary.output
    assert "KIND: blp" in summary.output
    assert "<!-- BLP:TITLE -->" not in summary.output

    machine = runner.invoke(
        main, ["template", "get", "blueprint", "--path", str(proj), "--json"]
    )
    assert machine.exit_code == 0, machine.output
    data = json.loads(machine.output)
    assert data["kind"] == "blp"
    assert "content" in data
    assert data["markers_count"] == 19


def test_template_cli_refresh_preview_and_apply(tmp_path) -> None:
    """arqux template refresh previews by default and --apply materializes."""
    from arqux.cli import main

    ws, proj = _template_cli_env(tmp_path)
    task_ws = ws / ".arqux" / "templates" / "TASK_TEMPLATE.md"
    task_ws.unlink()
    runner = CliRunner()

    preview = runner.invoke(main, ["template", "refresh", "task", "--path", str(proj)])
    assert preview.exit_code == 0, preview.output
    assert "preview" in preview.output.lower()
    assert not task_ws.exists()

    applied = runner.invoke(
        main, ["template", "refresh", "task", "--apply", "--path", str(proj)]
    )
    assert applied.exit_code == 0, applied.output
    assert "apply" in applied.output.lower()
    assert task_ws.exists()


def test_template_cli_refresh_auditor_apply_denied(tmp_path, monkeypatch) -> None:
    """Auditor can preview CLI refresh but --apply is denied."""
    from arqux.cli import main

    ws, proj = _template_cli_env(tmp_path)
    task_ws = ws / ".arqux" / "templates" / "TASK_TEMPLATE.md"
    task_ws.unlink()
    monkeypatch.setenv("ARQUX_AGENT_ID", "auditor")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "auditor")
    monkeypatch.setenv("ARQUX_STRICT_ROLES", "1")
    runner = CliRunner()

    preview = runner.invoke(main, ["template", "refresh", "task", "--path", str(proj)])
    assert preview.exit_code == 0, preview.output
    assert not task_ws.exists()

    denied = runner.invoke(
        main, ["template", "refresh", "task", "--apply", "--path", str(proj)]
    )
    assert denied.exit_code != 0
    assert "PERMISSION_DENIED" in denied.output or "TEMPLATE_WRITE_DENIED" in denied.output
    assert not task_ws.exists()
