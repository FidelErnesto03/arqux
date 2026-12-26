"""Tests de `arqux update`: versiones, chequeo PyPI, estado, instalación verificada y cron."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from click.testing import CliRunner

from arqux import update as upd
from arqux.cli import main


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *_exc) -> None:
        return None


def _pypi_payload(version: str, sha: str = "a" * 64) -> dict:
    return {
        "info": {"version": version},
        "urls": [
            {
                "filename": f"arqux-{version}-py3-none-any.whl",
                "url": f"https://files.pythonhosted.org/packages/x/arqux-{version}-py3-none-any.whl",
                "digests": {"sha256": sha},
            },
            {
                "filename": f"arqux-{version}.tar.gz",
                "url": f"https://files.pythonhosted.org/packages/x/arqux-{version}.tar.gz",
                "digests": {"sha256": "b" * 64},
            },
        ],
    }


# ---------------------------------------------------------------------------
# Versiones
# ---------------------------------------------------------------------------


def test_version_ordering():
    assert upd.is_newer("1.2.2", "1.2.1")
    assert not upd.is_newer("1.2.1", "1.2.2")
    assert not upd.is_newer("1.2.2", "1.2.2")
    assert upd.is_newer("1.0.0.post1", "1.0.0")
    assert upd.is_newer("0.9.0", "0.9.0rc1")
    assert not upd.is_newer("0.9.0rc1", "0.9.0")
    assert upd.is_newer("1.10.0", "1.9.9")


# ---------------------------------------------------------------------------
# Resolución PyPI y estado local
# ---------------------------------------------------------------------------


def test_resolve_latest_picks_wheel_and_sha(monkeypatch):
    monkeypatch.setattr(
        upd.urllib.request, "urlopen", lambda *_a, **_k: _FakeResponse(_pypi_payload("9.8.7", "c" * 64))
    )
    latest = upd.resolve_latest(timeout=1)
    assert latest == {
        "version": "9.8.7",
        "url": "https://files.pythonhosted.org/packages/x/arqux-9.8.7-py3-none-any.whl",
        "sha256": "c" * 64,
        "filename": "arqux-9.8.7-py3-none-any.whl",
    }


def test_resolve_latest_none_on_network_error(monkeypatch):
    def boom(*_a, **_k):
        raise OSError("sin red")

    monkeypatch.setattr(upd.urllib.request, "urlopen", boom)
    assert upd.resolve_latest(timeout=1) is None


def test_run_check_writes_state_and_notice(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(
        upd, "resolve_latest", lambda timeout=8.0: {"version": "9.9.9", "url": "u", "sha256": "s"}
    )
    result = upd.run_check()
    assert result["status"] == "update-available"
    assert result["latest"] == "9.9.9"
    state = json.loads((tmp_path / ".arqux" / "update-check.json").read_text(encoding="utf-8"))
    assert state["update_available"] is True
    assert state["latest_version"] == "9.9.9"
    notice = upd.cached_notice()
    assert notice and "9.9.9" in notice and "arqux update" in notice


def test_run_check_up_to_date_has_no_notice(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(
        upd, "resolve_latest", lambda timeout=8.0: {"version": "0.0.1", "url": "u", "sha256": "s"}
    )
    result = upd.run_check()
    assert result["status"] == "up-to-date"
    assert upd.cached_notice() is None


def test_cached_notice_ignores_stale_state(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    state_dir = tmp_path / ".arqux"
    state_dir.mkdir()
    (state_dir / "update-check.json").write_text(
        json.dumps({"update_available": True, "latest_version": "0.0.1"}), encoding="utf-8"
    )
    assert upd.cached_notice() is None


# ---------------------------------------------------------------------------
# Cron del usuario (con crontab falso en PATH)
# ---------------------------------------------------------------------------


def _fake_crontab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    store = tmp_path / "crontab.txt"
    script = bin_dir / "crontab"
    script.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "-l" ]; then\n'
        f'  [ -f "{store}" ] && cat "{store}" || exit 1\n'
        "else\n"
        f'  cat > "{store}"\n'
        "fi\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ.get('PATH', '')}")
    monkeypatch.setenv("HOME", str(tmp_path))
    return store


def test_cron_install_is_idempotent_and_removable(tmp_path, monkeypatch):
    store = _fake_crontab(tmp_path, monkeypatch)
    first = upd.install_cron(arqux_bin="/opt/bin/arqux")
    assert first["status"] == "installed"
    second = upd.install_cron(arqux_bin="/opt/bin/arqux")
    assert second["status"] == "unchanged"
    lines = store.read_text(encoding="utf-8").splitlines()
    marked = [ln for ln in lines if upd.CRON_MARKER in ln]
    assert len(marked) == 1
    assert "arqux update --check --quiet" in marked[0]
    removed = upd.remove_cron()
    assert removed["status"] == "removed"
    assert upd.CRON_MARKER not in store.read_text(encoding="utf-8")


def test_cron_install_unavailable_without_crontab(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path / "empty-bin"))
    monkeypatch.setenv("HOME", str(tmp_path))
    result = upd.install_cron()
    assert result["status"] == "crontab-unavailable"


# ---------------------------------------------------------------------------
# plan_update / apply_update
# ---------------------------------------------------------------------------


def test_plan_update_wheel_requires_newer(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    wheel = tmp_path / "arqux-0.0.1-py3-none-any.whl"
    wheel.write_bytes(b"x")
    plan = upd.plan_update(str(wheel))
    assert plan["status"] == "up-to-date"


def test_apply_update_aborts_on_sha_mismatch(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    wheel = tmp_path / "arqux-9.9.9-py3-none-any.whl"
    wheel.write_bytes(b"not-a-real-wheel")
    plan = {
        "status": "available",
        "current": "1.2.1",
        "target": "9.9.9",
        "source": "wheel",
        "wheel_path": str(wheel),
        "sha256": "0" * 64,
    }
    ok, message = upd.apply_update(plan)
    assert ok is False
    assert "INTEGRITY_MISMATCH" in message


def test_apply_update_uses_uv_and_verifies(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    wheel = tmp_path / "arqux-9.9.9-py3-none-any.whl"
    wheel.write_bytes(b"payload")
    plan = {
        "status": "available",
        "current": "1.2.1",
        "target": "9.9.9",
        "source": "wheel",
        "wheel_path": str(wheel),
        "sha256": upd.sha256_file(wheel),
    }
    monkeypatch.setattr(upd, "_install_engine", lambda: ("uv", ["uv", "tool", "install", "--upgrade", "--from"]))

    calls: list[list[str]] = []

    class _Proc:
        returncode = 0
        stdout = "installed"
        stderr = ""

    def runner(cmd, **_kwargs):
        calls.append(list(cmd))
        proc = _Proc()
        if "--version" in cmd:
            proc.stdout = "arqux 9.9.9"
        return proc

    ok, message = upd.apply_update(plan, runner=runner)
    assert ok is True
    assert "9.9.9" in message
    assert calls[0][:6] == ["uv", "tool", "install", "--upgrade", "--from", str(wheel)]
    assert "--version" in calls[-1]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def test_cli_update_check_up_to_date(monkeypatch):
    monkeypatch.setattr(
        upd, "run_check", lambda timeout=8.0: {"status": "up-to-date", "current": "1.2.2", "latest": "1.2.2"}
    )
    result = CliRunner().invoke(main, ["update", "--check"])
    assert result.exit_code == 0, result.output
    assert "al día" in result.output


def test_cli_update_check_available(monkeypatch):
    monkeypatch.setattr(
        upd, "run_check", lambda timeout=8.0: {"status": "update-available", "current": "1.2.1", "latest": "1.2.2"}
    )
    result = CliRunner().invoke(main, ["update", "--check"])
    assert result.exit_code == 0, result.output
    assert "Actualización disponible" in result.output and "1.2.2" in result.output


def test_cli_update_yes_applies(monkeypatch):
    captured: dict = {}

    def fake_plan(wheel=None, timeout=8.0):
        return {
            "status": "available",
            "current": "1.2.1",
            "target": "1.2.2",
            "source": "pypi",
            "url": "u",
            "sha256": "s",
        }

    def fake_apply(plan, **_kwargs):
        captured["plan"] = plan
        return True, "actualizado con uv a arqux 1.2.2"

    monkeypatch.setattr(upd, "plan_update", fake_plan)
    monkeypatch.setattr(upd, "apply_update", fake_apply)
    result = CliRunner().invoke(main, ["update", "--yes"])
    assert result.exit_code == 0, result.output
    assert "Actualizado" in result.output
    assert captured["plan"]["target"] == "1.2.2"


def test_cli_update_non_tty_requires_yes(monkeypatch):
    monkeypatch.setattr(
        upd,
        "plan_update",
        lambda wheel=None, timeout=8.0: {"status": "available", "current": "1.2.1", "target": "1.2.2"},
    )
    monkeypatch.setattr(upd, "apply_update", lambda plan, **_k: (True, "ok"))  # no debe llamarse
    result = CliRunner().invoke(main, ["update"])
    assert result.exit_code == 1
    assert "--yes" in result.output
