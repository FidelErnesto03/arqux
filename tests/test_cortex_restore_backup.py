"""Tests for cortex.restore_backup (backup protocol restore handler).

Issue 2026-11-17-protocolo-oficial-de-copias-de-respaldo-bak-bak-:
the handler is the only sanctioned restore path from .bak/.bak.1 —
dry-run by default, force-gated apply, backup validated before use,
pre-restore state rotated into the chain.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from arqux.constants import OUT_ERROR
from arqux.handlers.cortex.restore import restore_backup_handler

V1 = """$0

$0:format{cortex:1.0, encoding:UTF-8}

# Sigil | Name | Type | Risk | Cognitive Layer | Description
# IDN   | identity  | attrs | B | Semantic | Actor identity
IDN:idn_contract{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Actor identity", open:true}

$1: TEST
IDN:marker{name:"version-1"}
"""

V2 = V1.replace("version-1", "version-2")
V3 = V2.replace("version-2", "version-3")


@pytest.fixture
def rotated_file(tmp_path: Path) -> Path:
    """A .cortex file with two backup generations, as writers leave it.

    current = V3, .bak = V2, .bak.1 = V1.
    """
    p = tmp_path / "brain.cortex"
    p.write_text(V3, encoding="utf-8")
    (tmp_path / "brain.cortex.bak").write_text(V2, encoding="utf-8")
    (tmp_path / "brain.cortex.bak.1").write_text(V1, encoding="utf-8")
    return p


def _read_marker(p: Path) -> str:
    return "version-1" if "version-1" in p.read_text(encoding="utf-8") else (
        "version-2" if "version-2" in p.read_text(encoding="utf-8") else "version-3"
    )


def _ok(result) -> bool:
    return result.profile != OUT_ERROR


class TestRestoreBackupPreview:
    def test_preview_is_default_and_non_mutating(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file))
        assert _ok(result), result.to_text()
        assert result.fields.get("dry_run") is True
        # Nothing changed on disk.
        assert _read_marker(rotated_file) == "version-3"
        assert _read_marker(rotated_file.with_name("brain.cortex.bak")) == "version-2"

    def test_preview_reports_source_details(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file))
        assert result.fields["source_entries"] == 1
        assert result.fields["generation"] == 0
        assert result.fields["target_bytes"] == len(V3)

    def test_generation_1_selects_bak1(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file), generation=1)
        assert result.fields["source"].endswith("brain.cortex.bak.1")
        assert result.fields["source_bytes"] == len(V1)

    def test_invalid_generation_rejected(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file), generation=2)
        assert not _ok(result), result.to_text()

    def test_missing_backup_rejected(self, tmp_path: Path) -> None:
        p = tmp_path / "solo.cortex"
        p.write_text(V3, encoding="utf-8")
        result = restore_backup_handler(str(p))
        assert not _ok(result), result.to_text()

    def test_unparseable_backup_rejected(self, tmp_path: Path) -> None:
        p = tmp_path / "bad.cortex"
        p.write_text(V3, encoding="utf-8")
        (tmp_path / "bad.cortex.bak").write_text("this is not cortex {{{", encoding="utf-8")
        result = restore_backup_handler(str(p))
        assert not _ok(result), result.to_text()
        # Target untouched.
        assert _read_marker(p) == "version-3"


class TestRestoreBackupApply:
    def test_apply_without_force_refused(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file), dry_run=False)
        assert not _ok(result), result.to_text()
        assert _read_marker(rotated_file) == "version-3"

    def test_apply_restores_and_rotates(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file), dry_run=False, force=True)
        assert _ok(result), result.to_text()
        # Target now holds the .bak content (V2).
        assert _read_marker(rotated_file) == "version-2"
        # Pre-restore state (V3) was rotated into the chain.
        assert _read_marker(rotated_file.with_name("brain.cortex.bak")) == "version-3"
        # Old .bak (V2) moved to .bak.1.
        assert _read_marker(rotated_file.with_name("brain.cortex.bak.1")) == "version-2"
        assert result.fields.get("rotated_to", "").endswith("brain.cortex.bak")

    def test_apply_from_generation_1(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file), generation=1, dry_run=False, force=True)
        assert _ok(result), result.to_text()
        assert _read_marker(rotated_file) == "version-1"
        assert _read_marker(rotated_file.with_name("brain.cortex.bak")) == "version-3"

    def test_restored_content_is_identical_to_source(self, rotated_file: Path) -> None:
        from arqux.security import strip_integrity_header

        bak1 = rotated_file.with_name("brain.cortex.bak.1")
        expected = strip_integrity_header(bak1.read_text(encoding="utf-8"))
        restore_backup_handler(str(rotated_file), generation=1, dry_run=False, force=True)
        assert rotated_file.exists()
        restored = rotated_file.read_text(encoding="utf-8")
        assert strip_integrity_header(restored) == expected
        assert restored.startswith("# $INTEGRITY:")

    def test_missing_target_refused(self, tmp_path: Path) -> None:
        (tmp_path / "ghost.cortex.bak").write_text(V1, encoding="utf-8")
        result = restore_backup_handler(str(tmp_path / "ghost.cortex"), dry_run=False, force=True)
        assert not _ok(result), result.to_text()

    def test_accepts_bak_path_as_input(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file.with_name("brain.cortex.bak")))
        assert result.fields["target"].endswith("brain.cortex")


class TestFlagCoercion:
    """Issue 2026-11-20 #4: string flags must coerce strictly —
    force=\"false\" is falsy intent, not truthy Python."""

    def test_force_false_string_does_not_apply(self, rotated_file: Path) -> None:
        result = restore_backup_handler(
            str(rotated_file), dry_run="false", force="false"
        )
        assert not _ok(result), result.to_text()
        assert _read_marker(rotated_file) == "version-3"

    def test_dry_run_false_string_reaches_apply_gate(self, rotated_file: Path) -> None:
        # dry_run="false" coerces to False → apply path → still needs force.
        result = restore_backup_handler(
            str(rotated_file), dry_run="false", force=True
        )
        assert _ok(result), result.to_text()
        assert _read_marker(rotated_file) == "version-2"

    def test_garbage_flag_rejected(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file), force="maybe")
        assert not _ok(result), result.to_text()


class TestGenerationResolution:
    """Issue 2026-11-20 #5: suffix is authoritative; bool/float rejected."""

    def test_bak1_suffix_implies_generation_1(self, rotated_file: Path) -> None:
        result = restore_backup_handler(
            str(rotated_file.with_name("brain.cortex.bak.1"))
        )
        assert result.fields["generation"] == 1
        assert result.fields["source"].endswith("brain.cortex.bak.1")

    def test_conflicting_generation_rejected(self, rotated_file: Path) -> None:
        result = restore_backup_handler(
            str(rotated_file.with_name("brain.cortex.bak.1")), generation=0
        )
        assert not _ok(result), result.to_text()

    def test_bool_and_float_generation_rejected(self, rotated_file: Path) -> None:
        for bad in (True, 1.0, "2"):
            result = restore_backup_handler(str(rotated_file), generation=bad)
            assert not _ok(result), (bad, result.to_text())

    def test_string_generation_accepted(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file), generation="1")
        assert result.fields["generation"] == 1


class TestPreviewApplyBinding:
    """Issue 2026-11-20 #6: expected_sha256 binds apply to the preview."""

    def test_preview_reports_source_sha256(self, rotated_file: Path) -> None:
        result = restore_backup_handler(str(rotated_file))
        assert len(result.fields["source_sha256"]) == 64

    def test_apply_with_matching_sha256_ok(self, rotated_file: Path) -> None:
        preview = restore_backup_handler(str(rotated_file))
        sha = preview.fields["source_sha256"]
        result = restore_backup_handler(
            str(rotated_file), dry_run=False, force=True, expected_sha256=sha
        )
        assert _ok(result), result.to_text()
        assert _read_marker(rotated_file) == "version-2"

    def test_apply_with_stale_sha256_aborts(self, rotated_file: Path) -> None:
        result = restore_backup_handler(
            str(rotated_file),
            dry_run=False,
            force=True,
            expected_sha256="0" * 64,
        )
        assert not _ok(result), result.to_text()
        assert _read_marker(rotated_file) == "version-3"
        # Chain untouched — abort happened before any mutation.
        assert _read_marker(rotated_file.with_name("brain.cortex.bak")) == "version-2"
        assert _read_marker(rotated_file.with_name("brain.cortex.bak.1")) == "version-1"


class TestInHandlerRoleEnforcement:
    """Issue 2026-11-20 #7: ctx is enforced inside the handler — a direct
    Python caller cannot bypass the dispatch gate."""

    def test_auditor_cannot_apply_but_can_preview(
        self, rotated_file: Path
    ) -> None:
        from arqux.permissions import ROLE_AUDITOR, PermissionContext

        auditor = PermissionContext(agent_id="heimdall", role=ROLE_AUDITOR)
        preview = restore_backup_handler(str(rotated_file), ctx=auditor)
        assert _ok(preview), preview.to_text()

        applied = restore_backup_handler(
            str(rotated_file), dry_run=False, force=True, ctx=auditor
        )
        assert not _ok(applied), applied.to_text()
        assert _read_marker(rotated_file) == "version-3"

    def test_executor_can_apply(self, rotated_file: Path) -> None:
        from arqux.permissions import ROLE_EXECUTOR, PermissionContext

        executor = PermissionContext(agent_id="jarvis", role=ROLE_EXECUTOR)
        result = restore_backup_handler(
            str(rotated_file), dry_run=False, force=True, ctx=executor
        )
        assert _ok(result), result.to_text()
        assert _read_marker(rotated_file) == "version-2"


class TestFailedRestoreIsNoOp:
    """Issue 2026-11-20 #2: rotation happens only AFTER the atomic swap —
    a failed replace must leave target AND the whole chain untouched."""

    def test_replace_failure_preserves_chain(
        self, rotated_file: Path, monkeypatch
    ) -> None:
        import os as os_mod

        real_replace = os_mod.replace
        target_str = str(rotated_file)

        def flaky_replace(src, dst):
            if str(dst) == target_str:
                raise OSError("injected replace failure")
            return real_replace(src, dst)

        monkeypatch.setattr(os_mod, "replace", flaky_replace)
        result = restore_backup_handler(
            str(rotated_file), dry_run=False, force=True
        )
        assert not _ok(result), result.to_text()
        # True no-op: target, .bak and .bak.1 all preserved.
        assert _read_marker(rotated_file) == "version-3"
        assert _read_marker(rotated_file.with_name("brain.cortex.bak")) == "version-2"
        assert _read_marker(rotated_file.with_name("brain.cortex.bak.1")) == "version-1"

    def test_rotation_failure_preserves_snapshot(
        self, rotated_file: Path, monkeypatch
    ) -> None:
        """If rotation fails AFTER the swap, the pre-restore state must not
        be lost — it is preserved as <target>.bak.pre-restore."""
        import os as os_mod

        real_replace = os_mod.replace

        def flaky_replace(src, dst):
            # Fail only the rotation step that lands the snapshot tmp as
            # .bak (src is a *.tmp staging file, dst name is exactly
            # "brain.cortex.bak"); the chain rollback src is .bak.1, so it
            # still succeeds.
            if (
                Path(dst).name == "brain.cortex.bak"
                and Path(src).name.endswith(".tmp")
            ):
                raise OSError("injected rotation replace failure")
            return real_replace(src, dst)

        monkeypatch.setattr(os_mod, "replace", flaky_replace)
        result = restore_backup_handler(
            str(rotated_file), dry_run=False, force=True
        )
        assert _ok(result), result.to_text()
        assert "warning" in result.fields
        # Restore applied; chain rolled back; snapshot preserved.
        assert _read_marker(rotated_file) == "version-2"
        preserved = rotated_file.with_name("brain.cortex.bak.pre-restore")
        assert preserved.exists()
        assert _read_marker(preserved) == "version-3"


class TestConcurrentRestore:
    """Issue 2026-11-20 #1: restores serialize on the writer lock —
    concurrent applies converge to a consistent chain, never corrupt."""

    def test_two_threads_same_generation(self, rotated_file: Path) -> None:
        results: list = []
        barrier = threading.Barrier(2)

        def worker() -> None:
            barrier.wait()
            results.append(
                restore_backup_handler(
                    str(rotated_file), dry_run=False, force=True
                )
            )

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        assert len(results) == 2
        assert all(_ok(r) for r in results), [r.to_text() for r in results]
        # Serialized applies of the same generation converge deterministically:
        # the second restore reads the post-first chain.
        assert _read_marker(rotated_file) == "version-3"
        assert _read_marker(rotated_file.with_name("brain.cortex.bak")) == "version-2"
        assert _read_marker(rotated_file.with_name("brain.cortex.bak.1")) == "version-3"


class TestExpectedSha256Validation:
    def test_non_string_sha_rejected(self, rotated_file: Path) -> None:
        result = restore_backup_handler(
            str(rotated_file),
            dry_run=False,
            force=True,
            expected_sha256=12345,
        )
        assert not _ok(result), result.to_text()


IDENTITY_BEFORE = """$0

$0:format{cortex:1.0, encoding:UTF-8}

# Sigil | Name | Type | Risk | Cognitive Layer | Description
# IDN   | identity  | attrs | B | Semantic | Actor identity
IDN:idn_contract{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Actor identity", open:true}

$1: IDENTITY
IDN:alfred{name:"Alfred", role:"governor"}

$6: LEARNING
SKL:behavior_old{name:"behavior_old", body:"Old guidance", event:"e1"}
"""

IDENTITY_AFTER = IDENTITY_BEFORE.replace("behavior_old", "behavior_new").replace(
    "Old guidance", "New guidance"
)


@pytest.fixture
def identity_rotated(tmp_path: Path) -> Path:
    identities = tmp_path / ".arqux" / "identities"
    identities.mkdir(parents=True)
    target = identities / "alfred.cortex"
    target.write_text(IDENTITY_BEFORE, encoding="utf-8")
    target.with_name("alfred.cortex.bak").write_text(IDENTITY_AFTER, encoding="utf-8")
    return target


class TestIdentityBehaviorRestore:
    def _ctx(self, role: str):
        from arqux.constants import ROLE_EXECUTOR, ROLE_GOVERNOR
        from arqux.permissions import PermissionContext

        return PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR if role == "governor" else ROLE_EXECUTOR)

    def test_preview_reports_behavior_change(self, identity_rotated: Path) -> None:
        result = restore_backup_handler(str(identity_rotated), ctx=self._ctx("governor"))
        assert _ok(result), result.to_text()
        assert result.fields["behavior_change"] is True
        assert result.fields["requires_behavior_approval"] is True

    def test_apply_requires_governor_approval_and_audits(self, identity_rotated: Path) -> None:
        denied = restore_backup_handler(
            str(identity_rotated), dry_run=False, force=True, ctx=self._ctx("governor")
        )
        assert not _ok(denied), denied.to_text()
        assert "BEHAVIOR_REVIEW_REQUIRED" in denied.to_text()
        assert "behavior_old" in identity_rotated.read_text(encoding="utf-8")

        executor = restore_backup_handler(
            str(identity_rotated),
            dry_run=False,
            force=True,
            approve_behavior=True,
            behavior_reason="restore known-good contract",
            authorization_ref="architect-test",
            ctx=self._ctx("executor"),
        )
        assert not _ok(executor), executor.to_text()
        assert "PERMISSION_DENIED" in executor.to_text()

        missing_reason = restore_backup_handler(
            str(identity_rotated),
            dry_run=False,
            force=True,
            approve_behavior=True,
            ctx=self._ctx("governor"),
        )
        assert not _ok(missing_reason), missing_reason.to_text()
        assert "INVALID_ARGS" in missing_reason.to_text()

        applied = restore_backup_handler(
            str(identity_rotated),
            dry_run=False,
            force=True,
            approve_behavior=True,
            behavior_reason="restore known-good contract",
            authorization_ref="architect-test",
            ctx=self._ctx("governor"),
        )
        assert _ok(applied), applied.to_text()
        restored = identity_rotated.read_text(encoding="utf-8")
        assert "behavior_new" in restored
        assert "behavior_old" not in restored
        receipts = list((identity_rotated.parent.parent / "behavior-audit").glob("*.json"))
        assert len(receipts) == 1
        import json

        receipt = json.loads(receipts[0].read_text(encoding="utf-8"))
        assert receipt["state"] == "applied"
        assert receipt["action"] == "restore"
        assert receipt["agent"] == "alfred"
        assert receipt["changes"] == []
