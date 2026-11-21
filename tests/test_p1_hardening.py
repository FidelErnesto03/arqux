"""P1 hardening regressions: fail-closed validator, safe restore, jar checksum."""

from __future__ import annotations

import hashlib
import io
import tarfile
from pathlib import Path

from arqux import backup as backup_mod
from arqux.core.state import _crud
from arqux.cortex.reader import cortex_to_dict
from arqux.handlers.workspace import init_workspace

VALID_BRAIN = (
    "$0\n\n"
    "$0:format{cortex:1.0, encoding:UTF-8}\n"
    'ARQX:artifact{type:"attrs", weight:"B", fields:"value:any?", '
    'focus:"value", desc:"ArqUX artifact metadata", open:true}\n\n'
    "$1: IDENTITY\n\n"
    'ARQX:artifact{level:2, name:"brain", usage:"state", kind:"native"}\n'
)


class _RaisingValidator:
    def validate(self, _doc):
        raise RuntimeError("validator crashed")


class TestValidatorFailClosed:
    def test_write_mutated_aborts_when_validator_raises(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        target = tmp_path / "brain.cortex"
        target.write_text(VALID_BRAIN, encoding="utf-8")
        doc = cortex_to_dict(VALID_BRAIN)
        monkeypatch.setattr(_crud, "_cc_validator", _RaisingValidator())

        result = _crud._write_mutated(target, doc, force=False, dry_run=False)

        assert "error" in result
        assert "VALIDATION_UNAVAILABLE" in result["diagnostics"][0]
        assert target.read_text(encoding="utf-8") == VALID_BRAIN

    def test_cortex_write_aborts_when_validator_raises(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        target = tmp_path / "brain.cortex"
        target.write_text(VALID_BRAIN, encoding="utf-8")
        monkeypatch.setattr(_crud, "_cc_validator", _RaisingValidator())

        result = _crud.cortex_write(target, VALID_BRAIN)

        assert "error" in result
        assert "VALIDATION_UNAVAILABLE" in result["diagnostics"][0]
        assert target.read_text(encoding="utf-8") == VALID_BRAIN


class TestRestoreSafety:
    def _archive_with(self, root: Path, info: tarfile.TarInfo, payload: bytes = b"") -> Path:
        archive = root / "evil.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.addfile(info, io.BytesIO(payload) if payload else None)
            sentinel = b"restored"
            good = tarfile.TarInfo(".arqux/sentinel.txt")
            good.size = len(sentinel)
            tar.addfile(good, io.BytesIO(sentinel))
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        (archive.with_suffix(".gz.sha256")).write_text(
            f"{digest}  {archive.name}\n", encoding="utf-8"
        )
        return archive

    def _malicious_archive(self, root: Path) -> Path:
        payload = b"escaped"
        info = tarfile.TarInfo("../escape.txt")
        info.size = len(payload)
        return self._archive_with(root, info, payload)


    def test_restore_rejects_path_traversal(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        init_workspace(path=str(tmp_path))
        sentinel = tmp_path / ".arqux" / "sentinel.txt"
        sentinel.write_text("original", encoding="utf-8")
        archive = self._malicious_archive(tmp_path)
        monkeypatch.chdir(tmp_path)

        result = backup_mod.restore(str(archive))

        assert "ERROR" in result.to_text().upper()
        assert "RESTORE_UNSAFE_ARCHIVE" in result.to_text()
        assert sentinel.read_text(encoding="utf-8") == "original"
        assert not (tmp_path.parent / "escape.txt").exists()

    def test_restore_rejects_symlink_member(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        init_workspace(path=str(tmp_path))
        sentinel = tmp_path / ".arqux" / "sentinel.txt"
        sentinel.write_text("original", encoding="utf-8")
        link = tarfile.TarInfo("link")
        link.type = tarfile.SYMTYPE
        link.linkname = "/etc/passwd"
        archive = self._archive_with(tmp_path, link)
        monkeypatch.chdir(tmp_path)

        result = backup_mod.restore(str(archive))

        assert "RESTORE_UNSAFE_ARCHIVE" in result.to_text()
        assert sentinel.read_text(encoding="utf-8") == "original"

    def test_restore_rejects_absolute_member(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        init_workspace(path=str(tmp_path))
        sentinel = tmp_path / ".arqux" / "sentinel.txt"
        sentinel.write_text("original", encoding="utf-8")
        payload = b"absolute"
        absolute = tarfile.TarInfo("/tmp/arqux-escape.txt")
        absolute.size = len(payload)
        archive = self._archive_with(tmp_path, absolute, payload)
        monkeypatch.chdir(tmp_path)

        result = backup_mod.restore(str(archive))

        assert "RESTORE_UNSAFE_ARCHIVE" in result.to_text()
        assert sentinel.read_text(encoding="utf-8") == "original"


class TestPlantumlChecksum:
    def test_existing_jar_with_wrong_hash_is_rejected(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        import arqux.plantuml as plantuml

        monkeypatch.setattr(plantuml, "_BIN_DIR", tmp_path)
        (tmp_path / "plantuml.jar").write_bytes(b"not-a-jar")

        ok, message = plantuml.setup_plantuml()

        assert ok is False
        assert "does not match" in message

    def test_server_binds_loopback_by_default(self) -> None:
        import inspect

        from arqux.plantuml_server import start_server

        assert inspect.signature(start_server).parameters["host"].default == "127.0.0.1"
