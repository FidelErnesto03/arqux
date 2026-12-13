"""BLP-002 — CORTEX sealing, fail-closed verification and migration.

Covers CYC-OBJ-2: every governed .cortex is sealed on write, the verifier
rejects missing/stale headers, a single-byte tamper is detected, and the
migration command is idempotent.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from arqux.security import (
    TamperError,
    check_cortex_tree,
    inject_hash_header,
    seal_cortex_file,
    seal_cortex_tree,
    verify_cortex,
)

VALID_CORTEX = """$0
$0:format{cortex:1.0, encoding:UTF-8}

$1: TEST
IDN:agent{name:"x", role:"executor"}
"""


def _sealed(text: str = VALID_CORTEX) -> str:
    return inject_hash_header(text)


class TestCentralSeal:
    def test_atomic_write_text_seals_cortex(self, tmp_path: Path) -> None:
        from arqux.cortex.atomic import atomic_write_text

        target = tmp_path / "a.cortex"
        atomic_write_text(VALID_CORTEX, str(target), keep_backup=False)
        assert target.read_text(encoding="utf-8").startswith("# $INTEGRITY: sha256:")
        assert verify_cortex(target) is True

    def test_atomic_write_text_leaves_markdown_alone(self, tmp_path: Path) -> None:
        from arqux.cortex.atomic import atomic_write_text

        target = tmp_path / "a.md"
        atomic_write_text("# hello\n", str(target), keep_backup=False)
        assert not target.read_text(encoding="utf-8").startswith("# $INTEGRITY")

    def test_roundtrip_writer_relocates_header_and_central_writer_restores_it(
        self, tmp_path: Path
    ) -> None:
        from arqux.cortex.atomic import atomic_write_text
        from arqux.cortex.reader import cortex_to_dict
        from arqux.cortex.writer import write_cortex_from_json

        sealed = _sealed()
        relocated = write_cortex_from_json(cortex_to_dict(sealed))
        assert not relocated.startswith("# $INTEGRITY")
        assert any(
            entry.get("name") == "agent"
            for section in cortex_to_dict(relocated)["sections"]
            for entry in section.get("entries", [])
        )

        target = tmp_path / "brain.cortex"
        atomic_write_text(relocated, str(target), keep_backup=False)
        assert target.read_text(encoding="utf-8").startswith("# $INTEGRITY:")
        assert verify_cortex(target) is True


class TestFailClosedVerifier:
    def test_missing_header_raises_by_default(self, tmp_path: Path) -> None:
        target = tmp_path / "legacy.cortex"
        target.write_text(VALID_CORTEX, encoding="utf-8")
        with pytest.raises(TamperError):
            verify_cortex(target)
        assert verify_cortex(target, strict=False) is True

    def test_one_byte_tamper_is_detected(self, tmp_path: Path) -> None:
        target = tmp_path / "a.cortex"
        target.write_text(_sealed(), encoding="utf-8")
        assert verify_cortex(target) is True

        data = bytearray(target.read_bytes())
        index = data.find(b"executor")
        assert index > 0
        data[index] = ord("E")
        target.write_bytes(bytes(data))
        with pytest.raises(TamperError):
            verify_cortex(target)

    def test_cli_exits_nonzero_for_unsealed_file(self, tmp_path: Path) -> None:
        from arqux.cli import main

        target = tmp_path / "legacy.cortex"
        target.write_text(VALID_CORTEX, encoding="utf-8")
        result = CliRunner().invoke(main, ["cortex-verify", str(target)])
        assert result.exit_code == 1

    def test_cli_exits_nonzero_for_tampered_file(self, tmp_path: Path) -> None:
        from arqux.cli import main

        target = tmp_path / "a.cortex"
        target.write_text(_sealed(), encoding="utf-8")
        target.write_text(
            target.read_text(encoding="utf-8") + "# tamper\n", encoding="utf-8"
        )
        result = CliRunner().invoke(main, ["cortex-verify", str(target)])
        assert result.exit_code == 1


class TestMigration:
    def test_seal_file_is_idempotent(self, tmp_path: Path) -> None:
        target = tmp_path / "a.cortex"
        target.write_text(VALID_CORTEX, encoding="utf-8")
        assert seal_cortex_file(target)["changed"] is True
        assert seal_cortex_file(target)["changed"] is False
        assert verify_cortex(target) is True

    def test_seal_tree_skips_backups_and_temps(self, tmp_path: Path) -> None:
        gov = tmp_path / ".arqux"
        gov.mkdir()
        (gov / "a.cortex").write_text(VALID_CORTEX, encoding="utf-8")
        (gov / "b.cortex").write_text(VALID_CORTEX, encoding="utf-8")
        (gov / "a.cortex.bak").write_text(VALID_CORTEX, encoding="utf-8")
        (gov / ".tmp.cortex.tmp").write_text(VALID_CORTEX, encoding="utf-8")

        dry = seal_cortex_tree(tmp_path)
        assert dry["total"] == 2
        assert dry["changed"] == 2
        assert (gov / "a.cortex").read_text(encoding="utf-8") == VALID_CORTEX

        applied = seal_cortex_tree(tmp_path, dry_run=False)
        assert applied["changed"] == 2
        again = seal_cortex_tree(tmp_path, dry_run=False)
        assert again["changed"] == 0

        check = check_cortex_tree(tmp_path)
        assert check["total"] == 2
        assert check["failed"] == 0
        assert not (gov / "a.cortex.bak").read_text(encoding="utf-8").startswith(
            "# $INTEGRITY"
        )

    def test_cli_apply_then_check(self, tmp_path: Path) -> None:
        from arqux.cli import main

        gov = tmp_path / ".arqux"
        gov.mkdir()
        (gov / "a.cortex").write_text(VALID_CORTEX, encoding="utf-8")

        runner = CliRunner()
        applied = runner.invoke(main, ["cortex-seal", str(tmp_path), "--apply"])
        assert applied.exit_code == 0
        assert verify_cortex(gov / "a.cortex") is True

        checked = runner.invoke(main, ["cortex-seal", str(tmp_path), "--check"])
        assert checked.exit_code == 0

        (gov / "a.cortex").write_text(
            (gov / "a.cortex").read_text(encoding="utf-8") + "# tamper\n",
            encoding="utf-8",
        )
        failed = runner.invoke(main, ["cortex-seal", str(tmp_path), "--check"])
        assert failed.exit_code == 1


class TestDirectGovernanceWriters:
    def test_pulse_brain_write_is_sealed(self, tmp_path: Path) -> None:
        from arqux.pulse import _atomic_write_text

        brain = tmp_path / "brain.cortex"
        brain.write_text(VALID_CORTEX, encoding="utf-8")
        _atomic_write_text(brain, VALID_CORTEX)
        assert verify_cortex(brain) is True

    def test_timelog_write_is_sealed(self, tmp_path: Path) -> None:
        from arqux.timelog_store import _write

        log = tmp_path / "SES001_20260101_000000.cortex"
        log.write_text(VALID_CORTEX, encoding="utf-8")
        _write(log, VALID_CORTEX)
        assert verify_cortex(log) is True

    def test_execution_write_and_append_are_sealed(self, tmp_path: Path) -> None:
        from arqux.handlers.execution import execute_action
        from arqux.permissions import PermissionContext

        ctx = PermissionContext(agent_id="alfred", role="governor")
        execute_action(
            "write_file",
            {"path": "a.cortex", "content": VALID_CORTEX},
            ctx=ctx,
            root=tmp_path,
        )
        target = tmp_path / "a.cortex"
        assert verify_cortex(target) is True

        execute_action(
            "append_file",
            {"path": "a.cortex", "content": "\n# extra\n"},
            ctx=ctx,
            root=tmp_path,
        )
        assert verify_cortex(target) is True

    def test_cycle_seal_cortex_is_sealed(self, tmp_path: Path) -> None:
        from arqux.core.state._crud import _seal_hash_errors
        from arqux.handlers.cycle import _seal_cycle

        cdir = tmp_path / "cycles" / "CYCLE-01"
        cdir.mkdir(parents=True)
        (cdir / "cycle.cortex").write_text(VALID_CORTEX, encoding="utf-8")

        root_hash = _seal_cycle(cdir)
        assert root_hash
        seal = cdir / "seal.cortex"
        assert verify_cortex(seal) is True
        assert _seal_hash_errors(seal) == []
