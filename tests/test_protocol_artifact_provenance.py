"""Provenance in the integrity registry (BLP-014 T-1.6)."""

from __future__ import annotations

from arqux.integrity import read_provenance, record_governance_write


def test_registry_records_agent_hash_and_time(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("ARQUX_INTEGRITY", "1")
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    arqux = tmp_path / ".arqux"
    arqux.mkdir()
    brain = arqux / "brain.cortex"
    brain.write_text("$0\n", encoding="utf-8")

    record_governance_write(brain)
    provenance = read_provenance(brain)

    assert provenance is not None
    assert provenance["agent"] == "alfred"
    assert len(provenance["sha256"]) == 64
    assert provenance["updated"]


def test_untracked_path_has_no_provenance(tmp_path) -> None:
    target = tmp_path / "not-governed.txt"
    target.write_text("x", encoding="utf-8")
    assert read_provenance(target) is None
