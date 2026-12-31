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


def test_tour_payload_resolves_quickstart_es_and_en_through_template_store(
    tmp_path: Path,
) -> None:
    """BLP-020 R2: provenance comes from template_store for both languages."""
    from arqux import template_store

    for lang, kind in (("es", "quickstart_es"), ("en", "quickstart_en")):
        resolved = template_store.resolve(kind)
        (tmp_path / "EMPIEZA-AQUI.md").write_text(resolved.content, encoding="utf-8")
        payload = _tour_payload(tmp_path, {"lang": lang}, None)
        assert payload["lang"] == lang
        assert payload["guide"]["provenance"] == "seeded_by_kit", payload["guide"]
        assert payload["guide"]["matches_kit_template"] is True

    # A guide seeded from the other language is preexisting, not kit-matching.
    es_template = template_store.resolve("quickstart_es").content
    (tmp_path / "EMPIEZA-AQUI.md").write_text(es_template, encoding="utf-8")
    mismatch = _tour_payload(tmp_path, {"lang": "en"}, None)
    assert mismatch["guide"]["provenance"] == "preexisting_unverified"
    assert mismatch["guide"]["matches_kit_template"] is False


def test_tour_payload_honours_workspace_quickstart_override(tmp_path: Path) -> None:
    """BLP-020 R2: a workspace quickstart override is the effective template."""
    from arqux import template_store

    (tmp_path / ".arqux" / "templates").mkdir(parents=True)
    (tmp_path / ".arqux" / "meta-brain.cortex").write_text("$0\n", encoding="utf-8")
    override_text = "# Guía local\n\nOverride del workspace.\n"
    (tmp_path / ".arqux" / "templates" / "EMPIEZA-AQUI.es.md").write_text(
        override_text, encoding="utf-8"
    )
    (tmp_path / "EMPIEZA-AQUI.md").write_text(override_text, encoding="utf-8")

    overridden = _tour_payload(tmp_path, {"lang": "es"}, None)
    assert overridden["guide"]["provenance"] == "seeded_by_kit"
    assert overridden["guide"]["matches_kit_template"] is True

    # The packaged es template is no longer the effective one: a guide seeded
    # from packaged is preexisting relative to the workspace override.
    packaged_es = template_store.resolve("quickstart_es").content
    (tmp_path / "EMPIEZA-AQUI.md").write_text(packaged_es, encoding="utf-8")
    stale = _tour_payload(tmp_path, {"lang": "es"}, None)
    assert stale["guide"]["provenance"] == "preexisting_unverified"
    assert stale["guide"]["matches_kit_template"] is False


def test_tour_payload_falls_back_to_unverified_when_resolver_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """BLP-020 R2: resolver failure degrades to preexisting_unverified."""
    from arqux import template_store

    guide = "# Guía\n\ncontenido local\n"
    (tmp_path / "EMPIEZA-AQUI.md").write_text(guide, encoding="utf-8")

    def _boom(kind, **kwargs):
        raise template_store.TemplateStoreError("TEMPLATE_NOT_FOUND", "boom", kind=kind)

    monkeypatch.setattr(template_store, "resolve", _boom)
    payload = _tour_payload(tmp_path, {"lang": "es"}, None)
    assert payload["guide"]["provenance"] == "preexisting_unverified"
    assert payload["guide"]["matches_kit_template"] is False
    assert "contenido local" in payload["guide"]["body_md"]
