"""Regression tests for sectionless artifacts and the lossy-write guard.

Issue 2026-12-10-cortex-write-trunca-silenciosamente-cortex-sin-s:
``cortex.write`` accepted a sectionless policy file, dropped every entry
outside a section and reported success with a 42-byte file. The sanctioned
restore path rejected the same format with S005_CONTENT_OUTSIDE_SECTION.
"""

from __future__ import annotations

from pathlib import Path

from arqux.constants import OUT_ERROR
from arqux.core.state import cortex_write
from arqux.cortex.reader import cortex_structure_problems, cortex_to_dict
from arqux.handlers.cortex.restore import restore_backup_handler

POLICY = """$0:format{cortex:1.0, encoding:UTF-8}

# VAULT POLICY — deny by default. Add one POL rule per agent/project.
POL:policy_contract{name:"policy_contract", type:"attrs", status:"current"}
POL:default{name:"default", effect:"deny", status:"current"}
POL:metadata_reader{name:"metadata_reader", agent:"alfred", project:"*", read_metadata:"true", status:"current"}
"""

SECTIONED = """$0

$0:format{cortex:1.0, encoding:UTF-8}

$1: TEST
IDN:marker{name:"version-1"}
"""


def _ok(result) -> bool:
    return result.profile != OUT_ERROR


class TestSectionlessDetection:
    def test_unplaced_entries_and_comments_are_counted(self) -> None:
        doc = cortex_to_dict(POLICY)
        assert doc["sections"] == []
        assert doc["unplaced"] == {"entries": 3, "comments": 1}

    def test_sectionless_artifact_is_structurally_valid(self) -> None:
        assert cortex_structure_problems(POLICY) == []

    def test_garbage_is_not_structurally_valid(self) -> None:
        assert cortex_structure_problems("this is not cortex {{{")

    def test_sectioned_document_has_no_unplaced_content(self) -> None:
        assert cortex_to_dict(SECTIONED)["unplaced"] == {"entries": 0, "comments": 0}


class TestLossyWriteGuard:
    def test_sectionless_write_rejected_without_mutation(self, tmp_path: Path) -> None:
        target = tmp_path / "vault-policy.cortex"
        target.write_text(POLICY, encoding="utf-8")
        before = target.read_bytes()

        result = cortex_write(target, POLICY)

        assert "error" in result
        assert "[E_LOSS]" in str(result["diagnostics"])
        assert target.read_bytes() == before

    def test_force_overrides_the_loss_gate(self, tmp_path: Path) -> None:
        target = tmp_path / "vault-policy.cortex"
        target.write_text(POLICY, encoding="utf-8")

        result = cortex_write(target, POLICY, force=True)

        assert "error" not in result

    def test_sectioned_write_is_not_flagged(self, tmp_path: Path) -> None:
        target = tmp_path / "doc.cortex"
        result = cortex_write(target, SECTIONED)
        assert "error" not in result


class TestSectionlessRestore:
    def _files(self, tmp_path: Path) -> Path:
        target = tmp_path / "vault-policy.cortex"
        target.write_text("$0:format{cortex:1.0, encoding:UTF-8}\n", encoding="utf-8")
        (tmp_path / "vault-policy.cortex.bak").write_text(POLICY, encoding="utf-8")
        return target

    def test_preview_accepts_sectionless_backup(self, tmp_path: Path) -> None:
        target = self._files(tmp_path)
        result = restore_backup_handler(str(target))
        assert _ok(result), result.to_text()
        assert result.fields["source_validation"] == "structural"
        assert result.fields["source_bytes"] == len(POLICY.encode("utf-8"))

    def test_apply_restores_sectionless_backup(self, tmp_path: Path) -> None:
        target = self._files(tmp_path)
        result = restore_backup_handler(str(target), dry_run=False, force=True)
        assert _ok(result), result.to_text()
        assert result.fields["source_validation"] == "structural"
        from arqux.security import strip_integrity_header

        restored = target.read_text(encoding="utf-8")
        assert strip_integrity_header(restored) == POLICY
        assert restored.startswith("# $INTEGRITY:")

    def test_garbage_backup_still_rejected(self, tmp_path: Path) -> None:
        target = self._files(tmp_path)
        (tmp_path / "vault-policy.cortex.bak").write_text(
            "this is not cortex {{{", encoding="utf-8"
        )
        result = restore_backup_handler(str(target))
        assert not _ok(result), result.to_text()
        assert result.fields.get("code") == "VALIDATION_FAILED"
