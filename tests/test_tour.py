from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

import arqux.connect as connect_mod
from arqux.connect import bind_identity
from arqux.tour import TOUR_STEP_IDS, Tour


def test_tour_has_11_steps_state_and_no_guide_seeding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)

    tour = Tour(path=tmp_path, lang="es")
    status = tour.status()
    assert status["steps_total"] == 11
    assert [s.id for s in tour.steps] == list(TOUR_STEP_IDS)
    assert status["current"]["id"] == "que_es_arqux"
    assert status["speaker"] == "Alfred"

    result = tour.advance()
    assert result["status"] == "advanced"
    assert result["step"] == "que_es_arqux"
    assert (tmp_path / ".arqux" / "tour.state.json").is_file()
    assert not (tmp_path / "EMPIEZA-AQUI.md").exists()

    state = json.loads((tmp_path / ".arqux" / "tour.state.json").read_text(encoding="utf-8"))
    assert state["completed"] == ["que_es_arqux"]
    assert state["step_index"] == 1

    reset = tour.reset()
    assert reset["status"] == "reset"
    assert not (tmp_path / ".arqux" / "tour.state.json").exists()


def test_mcp_step_rejects_no_identity_and_persists_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    monkeypatch.setattr(connect_mod, "resolve_launcher", lambda: Path(sys.executable))

    arqux_dir = tmp_path / ".arqux"
    arqux_dir.mkdir(parents=True, exist_ok=True)

    tour = Tour(path=tmp_path, lang="es")
    state = tour.load()
    mcp_index = TOUR_STEP_IDS.index("mcp")
    state["step_index"] = mcp_index
    tour.save(state)

    blocked = tour.advance()
    assert blocked["status"] == "blocked"
    assert blocked["error_code"] == "NO_IDENTITY"
    assert blocked["mcp_evidence"] is None
    assert blocked["attempts"]["mcp"] == 1

    (tmp_path / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
    (tmp_path / "EMPIEZA-AQUI.md").write_text("# Guia\n", encoding="utf-8")
    bound = bind_identity("alfred", "governor", path=tmp_path, lang="es")
    assert bound["status"] in {"bound", "unchanged"}

    advanced = tour.advance()
    assert advanced["status"] == "advanced"
    assert advanced["step"] == "mcp"
    evidence = advanced["mcp_evidence"]
    assert evidence["handler"] == "arqux connect --verify"
    assert evidence["result"] == "ok"
    assert evidence["timestamp"]
    assert evidence["identity"]["agent_id"] == "alfred"
    assert evidence["identity"]["source"] == "workspace"

    saved = json.loads((arqux_dir / "tour.state.json").read_text(encoding="utf-8"))
    assert saved["mcp_evidence"]["result"] == "ok"
    assert saved["step_index"] == mcp_index + 1
