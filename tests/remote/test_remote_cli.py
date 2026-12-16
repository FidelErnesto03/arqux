"""`arqux remote` CLI surface — dispatch, validation, output, close.

Uses CliRunner plus a monkeypatched StdioTransport so no real connector
process is needed; the fake-profile registry is injected through
``ARQUX_REMOTE_PROFILES`` with fictitious data only.
"""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from arqux import cli as arqux_cli
from arqux.remote import cli as remote_cli

from .doubles import scripted_exchange

PROFILE_TABLE = {
    "demo": {
        "server": "A",
        "person": "Ana",
        "connector": ["python3", "-I", "fake.py"],
        "space": "E1",
        "project": "P1",
        "agent": "Alfred",
    }
}


class FakeTransport:
    """StdioTransport double: same interface, in-memory exchange."""

    spawned = []

    def __init__(self, argv, *, cwd=None, env=None, timeout=10.0):
        self.argv = list(argv)
        self.closed = False
        self._exchange = scripted_exchange()
        FakeTransport.spawned.append(self)

    @property
    def exchange(self):
        return self._exchange

    def close(self):
        self.closed = True


@pytest.fixture()
def profiles(tmp_path, monkeypatch):
    registry = tmp_path / "remote.json"
    registry.write_text(json.dumps(PROFILE_TABLE), encoding="utf-8")
    monkeypatch.setenv("ARQUX_REMOTE_PROFILES", str(registry))
    monkeypatch.setattr(remote_cli, "StdioTransport", FakeTransport)
    FakeTransport.spawned.clear()
    return registry


def run_cli(*args, cwd=None):
    return CliRunner().invoke(arqux_cli.main, list(args), catch_exceptions=False)


def test_read_context_marks_remote(profiles):
    result = run_cli(
        "remote", "read", "context",
        "--profile", "demo", "--space", "E1", "--project", "P1", "--agent", "Alfred",
    )
    assert result.exit_code == 0
    assert "source=remote" in result.output
    assert "partial=true" in result.output
    assert "server=A" in result.output and "project=P1" in result.output


def test_read_task_marks_remote(profiles):
    result = run_cli(
        "remote", "read", "task",
        "--profile", "demo", "--space", "E1", "--project", "P1", "--agent", "Alfred",
        "--cycle", "C-01", "--blueprint", "BLP-001", "--task", "T-1.1",
    )
    assert result.exit_code == 0
    assert "view=task" in result.output


def test_unknown_profile_never_spawns(profiles):
    result = run_cli(
        "remote", "read", "context",
        "--profile", "missing", "--space", "E1", "--project", "P1", "--agent", "Alfred",
    )
    assert result.exit_code == 1
    assert "PROFILE_UNKNOWN" in result.output
    assert FakeTransport.spawned == []


def test_invalid_destination_never_spawns(profiles):
    result = run_cli(
        "remote", "read", "context",
        "--profile", "demo", "--space", "E1/../x", "--project", "P1", "--agent", "Alfred",
    )
    assert result.exit_code == 1
    assert "INVALID_DESTINATION" in result.output
    assert FakeTransport.spawned == []


def test_task_requires_qualified_id(profiles):
    result = run_cli(
        "remote", "read", "task",
        "--profile", "demo", "--space", "E1", "--project", "P1", "--agent", "Alfred",
    )
    assert result.exit_code == 1
    assert "INVALID_ARGUMENT" in result.output
    assert FakeTransport.spawned == []


def test_profile_defaults_fill_selection(profiles):
    result = run_cli("remote", "read", "context", "--profile", "demo")
    assert result.exit_code == 0
    assert "space=E1" in result.output


def test_close_runs_on_success(profiles):
    result = run_cli("remote", "read", "context", "--profile", "demo")
    assert result.exit_code == 0
    transport = FakeTransport.spawned[0]
    assert transport.closed
    ops = [m["op"] for m in transport.exchange.sent]
    assert ops[-1] == "close"


def test_remote_mode_needs_no_workspace(tmp_path, profiles, monkeypatch):
    # cwd without .arqux/ — remote resolution must not trigger discovery.
    monkeypatch.chdir(tmp_path)
    result = run_cli("remote", "read", "context", "--profile", "demo")
    assert result.exit_code == 0
    assert not (tmp_path / ".arqux").exists()


def test_remote_help_lists_group():
    result = CliRunner().invoke(arqux_cli.main, ["remote", "--help"])
    assert result.exit_code == 0
    assert "read" in result.output and "serve" in result.output
