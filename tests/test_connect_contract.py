from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

import arqux.connect as connect_mod
from arqux.connect import (
    HANDLER_COUNT_BASELINE,
    bind_identity,
    build_contract,
    live_handler_count,
    resolve_identity,
    resolve_workspace,
    verify_contract,
)
from arqux.handlers import handler_count


def test_neutral_contract_fields_and_live_handler_count(tmp_path: Path) -> None:
    contract = build_contract(str(tmp_path), "es")

    assert set(contract) >= {
        "schema_version",
        "launcher",
        "workspace",
        "identity",
        "requirements",
        "verification",
    }
    assert contract["launcher"]["args"] == ["serve"]
    assert contract["launcher"]["transport"] == "stdio"
    assert contract["workspace"]["path"] == str(tmp_path.resolve())
    assert [r["id"] for r in contract["requirements"]] == [
        "mcp_server",
        "agents_md_channel",
        "default_workspace",
        "backup_merge",
        "verification",
        "fallback_level1",
    ]
    assert (
        contract["verification"]["handler_count"] == live_handler_count() == handler_count() == 166
    )
    assert contract["verification"]["handler_count_baseline"] == HANDLER_COUNT_BASELINE == 166

    serialized = json.dumps(contract, ensure_ascii=False).lower()
    assert "opencode.jsonc" not in serialized
    assert "mcp.servers" not in serialized
    assert "adapter" not in serialized


def test_source_has_no_harness_projections() -> None:
    root = Path(connect_mod.__file__).parent
    for name in ("connect.py", "preflight.py", "tour.py", "quickstart.py"):
        text = (root / name).read_text(encoding="utf-8").lower()
        assert "opencode.jsonc" not in text
        assert "mcp.servers" not in text
        assert "harnessadapter" not in text
        assert "adapters" not in text


def test_identity_precedence_env_file_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    _, arqux_dir = resolve_workspace(tmp_path)

    assert resolve_identity(tmp_path, arqux_dir) is None

    bound = bind_identity("alfred", "governor", path=tmp_path, lang="es")
    assert bound["status"] == "bound"
    runtime = arqux_dir / "onboarding.identity.json"
    assert runtime.is_file()
    assert oct(runtime.stat().st_mode & 0o777) == "0o600"

    file_identity = resolve_identity(tmp_path, arqux_dir)
    assert file_identity["source"] == "workspace"
    assert file_identity["agent_id"] == "alfred"

    monkeypatch.setenv("ARQUX_AGENT_ID", "jarvis")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "executor")
    env_identity = resolve_identity(tmp_path, arqux_dir)
    assert env_identity["source"] == "env"
    assert env_identity["agent_id"] == "jarvis"

    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    again = bind_identity("alfred", "governor", path=tmp_path, lang="es")
    assert again["status"] == "unchanged"


def test_verify_no_identity_then_bound_ok(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    monkeypatch.setattr(connect_mod, "resolve_launcher", lambda: Path(sys.executable))

    failed = verify_contract(str(tmp_path), "es")
    assert failed["ok"] is False
    assert failed["error_code"] == "NO_IDENTITY"

    (tmp_path / ".arqux").mkdir(parents=True, exist_ok=True)
    (tmp_path / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
    (tmp_path / "EMPIEZA-AQUI.md").write_text("# Guia\n", encoding="utf-8")
    bound = bind_identity("alfred", "governor", path=tmp_path, lang="es")
    assert bound["status"] in {"bound", "unchanged"}

    ok = verify_contract(str(tmp_path), "es")
    assert ok["ok"] is True, ok
    assert {c["id"] for c in ok["checks"]} == {
        "launcher_executable",
        "workspace_governed",
        "agents_md",
        "guide",
        "serve_ready",
        "identity_resolution",
    }
    assert ok["handler_count"] == 166
