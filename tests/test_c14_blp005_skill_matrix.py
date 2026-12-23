"""CYCLE-14 / BLP-005 — timeline doctrine, migrated to the canonical skill.

BLP-013 (CYCLE-24) replaced ``protocol.skill.md`` with the canonical
``arqux.skill.md``; the timelog contract lives in §3 (SESSION & TIMELOG).
These checks keep the same guarantees over the new single source.
"""

from __future__ import annotations

from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1]
SRC_MATRIX = PACKAGE / "src" / "arqux" / "skills" / "arqux.skill.md"
SRC_GUIDES = PACKAGE / "src" / "arqux" / "guides.cortex"
EFFECTIVE_MATRIX = PACKAGE / ".arqux" / "skills" / "arqux.skill.md"


def _effective_matrix() -> Path:
    """The deployed project copy, when present (CI checks out the package alone)."""
    if not EFFECTIVE_MATRIX.exists():
        pytest.skip(
            "project deployment tree not present (CI checkout has no "
            "project .arqux/skills); packaged-copy checks still run"
        )
    return EFFECTIVE_MATRIX


REQUIREMENTS = ("ses_real", "ruta_acordada", "inicio_conservado", "independencia",
                "limites_naturales", "consulta_control", "conjunto_cobertura")


class TestAc01MatrixIdentity:
    def test_distributed_and_effective_carry_the_section(self):
        assert SRC_MATRIX.exists()
        source = SRC_MATRIX.read_text(encoding="utf-8")
        assert "timelog_native" in source
        assert "$3: PROCEDURE" in source

        effective = _effective_matrix().read_text(encoding="utf-8")
        assert "timelog_native" in effective
        assert "$3: PROCEDURE" in effective

    def test_no_new_skill_or_agents_file_was_created(self):
        assert not (PACKAGE / "src" / "arqux" / "skills" / "timelog.skill.md").exists()
        for name in ("AGENTS.md", "AGENTS.lite.md", "AGENTS.full.md"):
            assert (PACKAGE / name).exists()

    def test_matrix_did_not_gain_a_second_glossary(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        assert text.count("$0:format") == 1


class TestAc02SevenRequirements:
    def test_all_seven_requirements_are_present(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        for requirement in REQUIREMENTS:
            assert requirement in text, requirement

    def test_canonical_path_and_names_are_documented(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        assert "SESXXX_yyyymmdd_hhmiss.cortex" in text
        assert ".arqux/timelog/" in text

    def test_real_session_and_preserved_start_are_documented(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        assert "SES real" in text
        assert "inicio UTC original" in text

    def test_coverage_and_permission_exceptions_are_documented(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        assert "coverage=limited" in text
        assert "auditor" in text


class TestAc03IsolatedInstallation:
    def test_packaged_source_is_self_contained(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        assert "/home/" not in text
        assert "timelog.query" in text

    def test_effective_copy_matches_the_package(self):
        effective = _effective_matrix().read_text(encoding="utf-8")
        assert effective == SRC_MATRIX.read_text(encoding="utf-8")

    def test_guides_corpus_is_single_source(self):
        assert SRC_GUIDES.exists()
        assert not (PACKAGE / ".arqux" / "guides.cortex").exists()


class TestAc04NoDedicatedCalls:
    def test_matrix_forbids_dedicated_calls_and_stopwatches(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        assert "timelog_no_dedicated_calls" in text
        assert "NO arranca cronometros" in text

    def test_guide_measures_cost_honestly(self):
        text = SRC_GUIDES.read_text(encoding="utf-8")
        assert "sin cronometros ni llamadas dedicadas" in text


class TestAc05LanguageAndJointWork:
    def test_matrix_keeps_joint_work_and_no_blame(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        assert "functional unit" in text
        assert "ranking" not in text or "sin rankings" in text

    def test_language_rule_is_stated(self):
        assert "session language" in SRC_MATRIX.read_text(encoding="utf-8")


class TestAc06DiscoveryHonesty:
    def test_projection_state_is_documented(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        assert "provider bridge" in text
        assert "external projection" in text

    def test_how_to_returns_the_timelog_guide(self):
        from arqux.handlers import REGISTRY

        out = REGISTRY["handler.how_to"].fn(intent="registro de tiempo")
        assert out.profile == "OUT-WORK"
        assert "timelog.query" in str(out.to_text())

    def test_guide_references_only_real_handlers(self):
        from arqux.handlers import REGISTRY

        text = SRC_GUIDES.read_text(encoding="utf-8")
        for handler in ("timelog.query", "timelog.review", "timelog.purge"):
            assert handler in REGISTRY
            assert handler in text

    def test_permissions_are_documented_with_the_matrix(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        assert "timelog.query" in text
        assert "auditor" in text


class TestAc07NoExternalEffects:
    def test_matrix_states_external_is_optional_and_opt_in(self):
        text = SRC_MATRIX.read_text(encoding="utf-8")
        assert "external projection" in text
        assert "Optional" in text

    def test_no_timer_or_provider_is_configured(self):
        for path in (SRC_MATRIX, SRC_GUIDES):
            text = path.read_text(encoding="utf-8").lower()
            assert "api_key" not in text
            assert "token=" not in text
