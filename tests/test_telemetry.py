"""Local opt-in handler telemetry tests (REQ-013 / issue 2026-11-22-req-013).

Telemetry is off by default and never changes handler behavior; when
enabled it records handler/duration/status/agent/role only — never
arguments or payload content.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from arqux import telemetry
from arqux.telemetry import enabled, record, report


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(telemetry.ENV_ENABLED, raising=False)


def test_disabled_by_default(tmp_path: Path) -> None:
    assert enabled() is False
    record("loop.list", 1.0, "ok", root=tmp_path)
    assert not (tmp_path / ".arqux" / "telemetry" / "handlers.jsonl").exists()


def test_enabled_records_only_allowed_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(telemetry.ENV_ENABLED, "1")
    monkeypatch.setenv(telemetry.ENV_DIR, str(tmp_path / "tel"))
    record("loop.list", 12.5, "ok", agent_id="jarvis", role="executor")
    record("cortex.write", 3.0, "error", agent_id="jarvis", role="executor")

    events = telemetry.load_events(tmp_path)
    assert len(events) == 2
    assert set(events[0]) == set(telemetry.RECORD_FIELDS)
    assert events[0]["handler"] == "loop.list"
    assert events[1]["status"] == "error"


def test_never_records_arguments(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(telemetry.ENV_ENABLED, "1")
    monkeypatch.setenv(telemetry.ENV_DIR, str(tmp_path / "tel"))
    record("cortex.write", 1.0, "ok", root=tmp_path)
    raw = (tmp_path / "tel" / "handlers.jsonl").read_text(encoding="utf-8")
    # Whatever keys exist, none may carry payloads: only the fixed schema.
    for event in (json.loads(ln) for ln in raw.splitlines()):
        assert set(event) <= set(telemetry.RECORD_FIELDS)


def test_report_aggregates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(telemetry.ENV_ENABLED, "1")
    monkeypatch.setenv(telemetry.ENV_DIR, str(tmp_path / "tel"))
    for _ in range(3):
        record("loop.list", 10.0, "ok")
    record("cortex.write", 40.0, "error")

    data = report(tmp_path)
    assert data["total_calls"] == 4
    assert data["distinct_handlers"] == 2
    assert data["total_errors"] == 1
    top = {row["handler"]: row for row in data["top"]}
    assert top["loop.list"]["calls"] == 3
    assert top["loop.list"]["errors"] == 0
    assert top["cortex.write"]["errors"] == 1
    assert top["cortex.write"]["p95_ms"] == pytest.approx(40.0)


def test_toggle_does_not_change_behavior(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """record() is a no-op when disabled and never raises when enabled."""
    monkeypatch.setenv(telemetry.ENV_ENABLED, "1")
    monkeypatch.setenv(telemetry.ENV_DIR, str(tmp_path / "tel"))
    # Unwritable dir: record must swallow the failure.
    monkeypatch.setenv(telemetry.ENV_DIR, str(tmp_path / "file" / "blocked"))
    (tmp_path / "file").write_text("not a dir", encoding="utf-8")
    record("loop.list", 1.0, "ok")  # must not raise
