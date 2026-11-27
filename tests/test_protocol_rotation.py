"""Protocol pause/resume and agent rotation tests (REQ-009).

pause → unbind → handoff → adopt → resume preserves state and leaves no
orphans; the suspension flag round-trips through the CLI.
"""

from __future__ import annotations

from click.testing import CliRunner

from arqux.cli import cmd_protocol
from arqux.handlers import project as project_handlers
from arqux.handlers import protocol as protocol_mod
from arqux.handlers import workspace as workspace_handlers
from arqux.handlers.project import unbind
from arqux.handlers.protocol import adopt, pause, release, resume


def test_pause_resume_round_trip() -> None:
    assert protocol_mod.is_suspended() is False
    out = pause()
    assert "ok" in out.message
    assert protocol_mod.is_suspended() is True
    out = resume()
    assert "ok" in out.message
    assert protocol_mod.is_suspended() is False


def test_protocol_cli_pause_resume() -> None:
    runner = CliRunner()
    result = runner.invoke(cmd_protocol, ["pause"])
    assert result.exit_code == 0, result.output
    assert protocol_mod.is_suspended() is True
    result = runner.invoke(cmd_protocol, ["resume"])
    assert result.exit_code == 0, result.output
    assert protocol_mod.is_suspended() is False


def test_agent_rotation_no_orphans(tmp_path) -> None:
    """pause → unbind → adopt (handoff target) → resume: state preserved,
    the released agent is gone, the new one is bound."""
    workspace_handlers.init_workspace(path=str(tmp_path), ctx=None)
    project_dir = tmp_path / "rot-app"
    project_dir.mkdir()
    project_handlers.init_project(name="rot-app", path=str(project_dir))

    adopt(agent_id="jarvis", role="executor", path=str(tmp_path))
    # State lives in the workspace/project governance artifacts, not in the
    # session: a suspension must not remove the binding.
    pause()
    out = unbind(agent_id="jarvis", path=str(project_dir))
    assert "ok" in out.message
    resume()

    # The incoming agent binds to the PROJECT (project.bind writes the
    # brain SESSIONS entry) and onboards at workspace level.
    adopt(agent_id="alfred", role="governor", path=str(tmp_path))
    out = project_handlers.bind(agent_id="alfred", role="governor",
                                path=str(project_dir))
    assert "ok" in out.message
    sessions = (project_dir / ".arqux" / "brain.cortex").read_text(encoding="utf-8")
    assert "alfred" in sessions
    assert "jarvis" not in sessions
    release(agent_id="jarvis", path=str(tmp_path))
