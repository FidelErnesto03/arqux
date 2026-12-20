from __future__ import annotations

import json
from pathlib import Path

import pytest

from arqux.constants import TEMPLATES_DIR
from arqux.serve_ui import _dispatch, _tour_payload


def test_tour_payload_guide_provenance_sanitize_evidence_and_video_omission(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ARQUX_ONBOARDING_VIDEO_URL", raising=False)

    empty = _tour_payload(tmp_path, {"lang": "es"}, None)
    assert empty["guide"]["provenance"] == "missing"
    assert empty["guide"]["body_md"] == ""
    assert empty["tour"]["mcp_evidence"] is None
    assert empty["connect"]["neutral"] is True
    assert "video" not in empty

    template = (TEMPLATES_DIR / "EMPIEZA-AQUI.es.md").read_text(encoding="utf-8")
    (tmp_path / "EMPIEZA-AQUI.md").write_text(template, encoding="utf-8")
    seeded = _tour_payload(tmp_path, {"lang": "es"}, None)
    assert seeded["guide"]["provenance"] == "seeded_by_kit"
    assert seeded["guide"]["sha256"]
    assert seeded["guide"]["sanitized"] is True
    assert "<script>" not in seeded["guide"]["body_md"]

    (tmp_path / "EMPIEZA-AQUI.md").write_text(
        template + "\n<script>alert('x')</script>\n", encoding="utf-8"
    )
    dirty = _tour_payload(tmp_path, {"lang": "es"}, None)
    assert dirty["guide"]["provenance"] == "preexisting_unverified"
    assert dirty["guide"]["matches_kit_template"] is False
    assert "<script>" not in dirty["guide"]["body_md"]
    assert "alert('x')" not in dirty["guide"]["body_md"]

    arqux_dir = tmp_path / ".arqux"
    arqux_dir.mkdir(parents=True, exist_ok=True)
    evidence = {"handler": "workspace_status", "timestamp": "2026-12-18T00:00:00Z", "result": "ok"}
    (arqux_dir / "tour.state.json").write_text(
        json.dumps({"step_index": 9, "mcp_evidence": evidence}), encoding="utf-8"
    )
    with_evidence = _tour_payload(tmp_path, {"lang": "es"}, None)
    assert with_evidence["tour"]["mcp_evidence"] == evidence
    assert with_evidence["tour"]["steps_total"] == 11

    monkeypatch.setenv("ARQUX_ONBOARDING_VIDEO_URL", "https://example.test/intro.mp4")
    with_video = _tour_payload(tmp_path, {"lang": "es"}, None)
    assert with_video["video"]["url"] == "https://example.test/intro.mp4"


def test_dispatch_tour_derived_block_is_read_only(tmp_path: Path) -> None:
    result = _dispatch("tour", {"lang": "en"}, str(tmp_path), None)
    assert result["schema_version"] == "1"
    assert result["lang"] == "en"
    assert result["tour"]["command"] == "arqux tour"
    assert result["connect"]["verify"] == "arqux connect --verify"
