"""Provenance stamped by every blueprint write (BLP-011 T-1.2)."""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.blueprint._helpers import _read_blueprint, _write_blueprint


def _write(path: Path, body: str, handler: str) -> dict:
    _write_blueprint(path, {"status": "draft", "title": "t"}, body, handler=handler)
    parsed = _read_blueprint(path)
    assert parsed is not None
    return parsed[0]


def test_writer_stamps_handler_agent_hash_and_time(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    fm = _write(tmp_path / "BLP-001.md", "cuerpo", "blueprint.update")
    provenance = fm["last_writer@"]
    assert provenance.startswith("{handler:blueprint.update")
    assert "agent:alfred" in provenance
    assert "sha256:" in provenance
    assert "at:" in provenance


def test_hash_tracks_the_written_body(tmp_path) -> None:
    first = _write(tmp_path / "a.md", "uno", "blueprint.update")
    second = _write(tmp_path / "b.md", "dos", "blueprint.update")
    assert first["last_writer@"] != second["last_writer@"]


def test_provenance_is_observable_in_read_fields(tmp_path) -> None:
    from arqux.handlers.blueprint._read import read_blueprint

    arqux = tmp_path / ".arqux"
    bp_dir = arqux / "cycles" / "CYCLE-01" / "blueprints"
    bp_dir.mkdir(parents=True)
    (arqux / "brain.cortex").write_text("$0\n", encoding="utf-8")
    target = bp_dir / "BLP-001.md"
    _write(target, "cuerpo", "blueprint.ac")

    out = read_blueprint("BLP-001", cycle="CYCLE-01", path=str(tmp_path))
    assert out.profile == "OUT-WORK"
    assert "handler:blueprint.ac" in out.fields["last_writer@"]
