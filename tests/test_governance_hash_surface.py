"""BLP-010: fingerprint de gobernanza read-only por MCP."""
from __future__ import annotations

import hashlib
from pathlib import Path

from arqux.handlers.governance import integrity_check_handler
from arqux.integrity import INTEGRITY_NAME


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_include_hashes_returns_real_hashes_without_mutating_registry(arqux_env):
    proj = arqux_env.proj_root
    base = integrity_check_handler(path=str(proj), baseline=True)
    assert base.profile == "OUT-WORK", base.to_text()
    registry = proj / ".arqux" / INTEGRITY_NAME
    before = registry.read_bytes()

    out = integrity_check_handler(
        path=str(proj), include_hashes=True, paths=["brain.cortex"]
    )
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields.get("read_only") is True
    records = out.fields.get("hashes") or []
    assert len(records) == 1
    rec = records[0]
    assert rec["path"] == "brain.cortex"
    assert rec["sha256"] == _hash(proj / ".arqux" / "brain.cortex")
    assert rec["registered_sha256"] == rec["sha256"]
    assert rec["in_sync"] is True
    assert rec["state"] == "tracked"
    assert isinstance(rec["size"], int) and rec["size"] > 0
    assert registry.read_bytes() == before


def test_changed_and_missing_are_reported(arqux_env):
    proj = arqux_env.proj_root
    assert integrity_check_handler(path=str(proj), baseline=True).profile == "OUT-WORK"
    brain = proj / ".arqux" / "brain.cortex"
    brain.write_text(brain.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    changed = integrity_check_handler(
        path=str(proj), include_hashes=True, paths=["brain.cortex"]
    )
    rec = (changed.fields.get("hashes") or [])[0]
    assert rec["state"] == "changed"
    assert rec["in_sync"] is False
    assert rec["sha256"] == _hash(brain)
    assert rec["registered_sha256"] != rec["sha256"]

    manifest = (
        proj / ".arqux" / "cycles" / arqux_env.cycle_id / "MANIFEST.md"
    )
    assert manifest.exists()
    manifest.unlink()
    rel_manifest = f"cycles/{arqux_env.cycle_id}/MANIFEST.md"
    missing = integrity_check_handler(
        path=str(proj),
        include_hashes=True,
        paths=[rel_manifest],
    )
    assert missing.profile == "OUT-WORK", missing.to_text()
    mrec = (missing.fields.get("hashes") or [])[0]
    assert mrec["state"] == "missing"
    assert mrec["sha256"] is None
    assert mrec["registered_sha256"]
    assert mrec["in_sync"] is False


def test_paths_reject_traversal_untracked_and_absolute(arqux_env):
    proj = arqux_env.proj_root
    assert integrity_check_handler(path=str(proj), baseline=True).profile == "OUT-WORK"
    for bad in ("../outside", "/etc/passwd", "portal-state.json", "no-such.cortex"):
        out = integrity_check_handler(
            path=str(proj), include_hashes=True, paths=[bad]
        )
        assert out.profile == "OUT-ERROR", (bad, out.to_text())
        assert out.fields.get("code") == "INVALID_ARGS"


def test_baseline_plus_include_hashes_is_rejected_without_write(arqux_env):
    proj = arqux_env.proj_root
    assert integrity_check_handler(path=str(proj), baseline=True).profile == "OUT-WORK"
    registry = proj / ".arqux" / INTEGRITY_NAME
    before = registry.read_bytes()
    out = integrity_check_handler(
        path=str(proj), baseline=True, include_hashes=True
    )
    assert out.profile == "OUT-ERROR"
    assert out.fields.get("code") == "INVALID_ARGS"
    assert registry.read_bytes() == before


def test_compat_without_include_hashes_and_unregistered_state(arqux_env):
    proj = arqux_env.proj_root
    base = integrity_check_handler(path=str(proj), baseline=True)
    compat = integrity_check_handler(path=str(proj))
    assert compat.profile == "OUT-WORK"
    assert "hashes" not in compat.fields
    assert compat.fields.get("mode") == "check"

    new_file = proj / ".arqux" / "cycles" / arqux_env.cycle_id / "NEW.md"
    new_file.write_text("# new governance file\n", encoding="utf-8")
    rel_new = f"cycles/{arqux_env.cycle_id}/NEW.md"
    out = integrity_check_handler(
        path=str(proj),
        include_hashes=True,
        paths=[rel_new],
    )
    assert out.profile == "OUT-WORK", out.to_text()
    rec = (out.fields.get("hashes") or [])[0]
    assert rec["path"] == rel_new
    assert rec["state"] == "unregistered"
    assert rec["in_sync"] is False
    assert rec["sha256"] == _hash(new_file)
    assert base.profile == "OUT-WORK"
