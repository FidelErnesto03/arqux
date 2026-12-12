"""Integrity reports writes made outside handlers (BLP-011 T-1.7)."""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.blueprint._helpers import _write_blueprint
from arqux.integrity import _blueprint_provenance_issue, check_integrity


def _governed(path: Path, body: str = "cuerpo") -> None:
    _write_blueprint(path, {"status": "draft", "title": "t"}, body, handler="blueprint.update")


def test_governed_write_has_no_issue(tmp_path) -> None:
    target = tmp_path / "BLP-001.md"
    _governed(target)
    assert _blueprint_provenance_issue(target) is None


def test_native_body_edit_is_detected(tmp_path) -> None:
    target = tmp_path / "BLP-001.md"
    _governed(target)
    target.write_text(target.read_text(encoding="utf-8") + "\nedit manual\n", encoding="utf-8")
    assert _blueprint_provenance_issue(target) == "body_hash_mismatch"


def test_missing_provenance_is_detected(tmp_path) -> None:
    target = tmp_path / "BLP-001.md"
    target.write_text("---\nstatus: draft\n---\n\ncuerpo\n", encoding="utf-8")
    assert _blueprint_provenance_issue(target) == "missing_provenance"


def test_integrity_check_reports_ungoverned_write(tmp_path) -> None:
    arqux = tmp_path / ".arqux"
    bp_dir = arqux / "cycles" / "CYCLE-01" / "blueprints"
    bp_dir.mkdir(parents=True)
    _governed(bp_dir / "BLP-001.md")

    assert check_integrity(arqux, baseline=True)["mode"] == "baseline"

    target = bp_dir / "BLP-001.md"
    target.write_text(target.read_text(encoding="utf-8") + "\nmanual\n", encoding="utf-8")
    result = check_integrity(arqux)
    assert result["changed"]
    assert result["ungoverned_writes"] == [
        {"path": "cycles/CYCLE-01/blueprints/BLP-001.md", "reason": "body_hash_mismatch"}
    ]
