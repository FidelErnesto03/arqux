from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from arqux.preflight import CHECK_IDS, format_human, run_preflight


def test_preflight_contract_12_neutral_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)

    report = run_preflight(str(tmp_path), "es")

    assert report["schema_version"] == "1"
    assert [c["id"] for c in report["checks"]] == list(CHECK_IDS)
    assert len(CHECK_IDS) == 12
    assert "harness_detected" not in report
    assert "harness_mcp_entry" not in report
    for check in report["checks"]:
        assert "harness" not in check
        assert set(check) >= {"id", "status", "detail", "why", "remediation"}

    assert "workspace_governed" in report["missing"]
    assert "workspace_guide" in report["missing"]
    assert "identity_resolution" in report["missing"]
    assert report["idempotent"] is True
    assert report["authorization_required"] is True
    assert report["next"]["command"] == "arqux quickstart"

    serialized = json.dumps(report, ensure_ascii=False).lower()
    assert "sudo" not in serialized
    assert "opencode.jsonc" not in serialized
    assert "mcp.servers" not in serialized

    human = format_human(report, "es")
    assert "Revisión previa" in human or "preflight" in human.lower()


def test_preflight_is_read_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    before = sorted(p.name for p in tmp_path.iterdir())
    run_preflight(str(tmp_path), "en")
    after = sorted(p.name for p in tmp_path.iterdir())
    assert before == after
    assert "python" in CHECK_IDS
    assert "serve_ready" in CHECK_IDS
    assert "launcher_resolved" in CHECK_IDS
    assert "harness_detected" not in CHECK_IDS
    assert "harness_mcp_entry" not in CHECK_IDS
    assert sys.version_info >= (3, 10)
