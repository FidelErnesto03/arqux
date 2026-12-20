from __future__ import annotations

from pathlib import Path

from arqux.constants import TEMPLATES_DIR
from arqux.quickstart import quickstart, seed_runtime_gitignore, seed_workspace_guide


def test_seed_guide_only_by_quickstart_with_provenance_and_sha(tmp_path: Path) -> None:
    first = seed_workspace_guide(tmp_path, "es")
    assert first["status"] == "seeded"
    assert first["provenance"] == "seeded_by_kit"
    guide = tmp_path / "EMPIEZA-AQUI.md"
    assert guide.is_file()
    assert first["sha256"] == first["template_sha256"]

    second = seed_workspace_guide(tmp_path, "es")
    assert second["status"] == "already_present"
    assert second["provenance"] == "preexisting_unverified"
    assert second["matches_kit_template"] is True
    assert second["verified"] is True

    guide.write_text(
        guide.read_text(encoding="utf-8") + "\nCambio local no verificado\n", encoding="utf-8"
    )
    modified = seed_workspace_guide(tmp_path, "es")
    assert modified["status"] == "already_present"
    assert modified["matches_kit_template"] is False
    assert modified["verified"] is False
    assert (
        "no verificada" in modified["message"].lower() or "difiere" in modified["message"].lower()
    )

    forced = seed_workspace_guide(tmp_path, "es", force=True)
    assert forced["status"] == "seeded"
    assert forced["matches_kit_template"] is True


def test_gitignore_runtime_patterns_idempotent(tmp_path: Path) -> None:
    first = seed_runtime_gitignore(tmp_path)
    assert first["status"] == "updated"
    content = (tmp_path / ".gitignore").read_text(encoding="utf-8")
    assert ".arqux/tour.state.json" in content
    assert ".arqux/onboarding.identity.json" in content

    second = seed_runtime_gitignore(tmp_path)
    assert second["status"] == "unchanged"
    content = (tmp_path / ".gitignore").read_text(encoding="utf-8")
    assert content.count(".arqux/tour.state.json") == 1
    assert content.count(".arqux/onboarding.identity.json") == 1


def test_quickstart_integration_seeds_guide_and_next_block(tmp_path: Path) -> None:
    result = quickstart(path=str(tmp_path), lang="es")
    text = result.to_text()
    assert (tmp_path / "EMPIEZA-AQUI.md").is_file()
    assert "EMPIEZA-AQUI" in text
    assert "arqux tour" in text
    assert "arqux connect --json" in text
    assert "arqux ui --print-only --no-open" in text
    assert TEMPLATES_DIR.joinpath("EMPIEZA-AQUI.es.md").is_file()
    assert TEMPLATES_DIR.joinpath("EMPIEZA-AQUI.en.md").is_file()
