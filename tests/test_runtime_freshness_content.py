"""Content freshness fingerprint (CYCLE-26 / BLP-011).

The runtime freshness fingerprint is a sha256 over the *bytes* of the governed
set — package ``.py`` modules plus the declared assets (``guides.cortex``,
``skills/*.md``, ``identities/*.cortex``, ``templates/*.md``) — never over
mtime/size metadata. These tests cover the three honesty cases: a same-size edit
with a preserved mtime, an asset that is not ``.py``, and the declared exclusions
(``ui/static``, ``__pycache__``, undeclared twins).
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from arqux import runtime_state
from arqux.handlers.runtime import server_info

GOVERNED_ASSETS = (
    "guides.cortex",
    "skills/s.skill.md",
    "identities/alfred.cortex",
    "templates/BLP_TEMPLATE.md",
)


def _make_package(root: Path) -> Path:
    """Fake package: 1 module + 4 governed assets + excluded noise."""
    (root / "skills").mkdir(parents=True)
    (root / "identities").mkdir()
    (root / "templates").mkdir()
    (root / "ui" / "static").mkdir(parents=True)
    (root / "__pycache__").mkdir()
    (root / "a.py").write_text("A = 1\n", encoding="utf-8")
    (root / "guides.cortex").write_text("guides v1\n", encoding="utf-8")
    (root / "skills" / "s.skill.md").write_text("skill v1\n", encoding="utf-8")
    (root / "identities" / "alfred.cortex").write_text("identity v1\n", encoding="utf-8")
    (root / "templates" / "BLP_TEMPLATE.md").write_text("template v1\n", encoding="utf-8")
    # Out of scope: volume-only UI static, bytecode cache, undeclared twins.
    (root / "ui" / "static" / "app.js").write_text("console.log(1)\n", encoding="utf-8")
    (root / "__pycache__" / "a.cpython-312.pyc").write_bytes(b"\x00pyc")
    (root / "guides.cortex.bak").write_text("backup\n", encoding="utf-8")
    (root / "identities" / "alfred.cortex.bak").write_text("backup\n", encoding="utf-8")
    (root / "templates" / "brain.cortex").write_text("not a .md asset\n", encoding="utf-8")
    (root / "notes.txt").write_text("not governed\n", encoding="utf-8")
    return root


def _patch_snapshot_to(monkeypatch: pytest.MonkeyPatch, root: Path) -> None:
    """Make server.info read the disk snapshot from the fake package root."""
    original = runtime_state.snapshot
    monkeypatch.setattr(
        runtime_state, "snapshot", lambda *args, **kwargs: original(root)
    )


def _same_size_preserved_mtime_edit(path: Path, new_text: str) -> None:
    """Rewrite *path* with same byte size and the original mtime restored."""
    before = path.stat()
    path.write_text(new_text, encoding="utf-8")
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    after = path.stat()
    assert after.st_size == before.st_size, "edit must keep the byte size"
    assert after.st_mtime_ns == before.st_mtime_ns, "edit must keep the mtime"


@pytest.fixture()
def restore_loaded():
    saved = runtime_state.loaded_snapshot()
    try:
        yield
    finally:
        runtime_state.set_loaded(saved)


# ---------------------------------------------------------------------------
# Fingerprint: content, not metadata
# ---------------------------------------------------------------------------


def test_same_size_mtime_preserved_edit_changes_fingerprint(tmp_path) -> None:
    """CA-01: content edit with identical size+mtime still moves the hash."""
    root = _make_package(tmp_path / "pkg")
    first = runtime_state.snapshot(root)
    _same_size_preserved_mtime_edit(root / "a.py", "A = 2\n")
    second = runtime_state.snapshot(root)

    assert first["files"] == second["files"] == 5
    assert first["fingerprint"] != second["fingerprint"]
    assert len(second["fingerprint"]) == 64


def test_server_info_reports_stale_after_same_mtime_edit(
    tmp_path, monkeypatch, restore_loaded
) -> None:
    """CA-01 through server.info: stale=true even though mtime/size are equal."""
    root = _make_package(tmp_path / "pkg")
    _patch_snapshot_to(monkeypatch, root)
    runtime_state.set_loaded(runtime_state.snapshot(root))

    fresh = server_info()
    assert fresh.fields["primed"] is True
    assert fresh.fields["stale"] is False

    _same_size_preserved_mtime_edit(root / "a.py", "A = 2\n")
    stale = server_info()
    assert stale.fields["primed"] is True
    assert stale.fields["stale"] is True
    assert stale.fields["fingerprint_loaded"] != stale.fields["fingerprint_disk"]
    assert any("CODE_STALE" in w for w in stale.fields["warnings"])


@pytest.mark.parametrize("asset", GOVERNED_ASSETS)
def test_governed_asset_change_changes_fingerprint(tmp_path, asset: str) -> None:
    """CA-02: every declared asset family is part of the fingerprint."""
    root = _make_package(tmp_path / "pkg")
    target = root / asset
    first = runtime_state.snapshot(root)
    _same_size_preserved_mtime_edit(target, target.read_text(encoding="utf-8").replace("v1", "v2"))
    second = runtime_state.snapshot(root)

    assert first["fingerprint"] != second["fingerprint"]


def test_server_info_reports_stale_when_governed_asset_changes(
    tmp_path, monkeypatch, restore_loaded
) -> None:
    """CA-02 through server.info: a non-.py governed asset triggers CODE_STALE."""
    root = _make_package(tmp_path / "pkg")
    _patch_snapshot_to(monkeypatch, root)
    runtime_state.set_loaded(runtime_state.snapshot(root))
    assert server_info().fields["stale"] is False

    asset = root / "templates" / "BLP_TEMPLATE.md"
    _same_size_preserved_mtime_edit(asset, "template v2\n")
    stale = server_info()
    assert stale.fields["stale"] is True
    assert any("CODE_STALE" in w for w in stale.fields["warnings"])


def test_excluded_surfaces_do_not_change_fingerprint(tmp_path) -> None:
    """ui/static, __pycache__ and undeclared twins stay out of the fingerprint."""
    root = _make_package(tmp_path / "pkg")
    before = runtime_state.snapshot(root)

    (root / "ui" / "static" / "app.js").write_text("console.log(2)\n", encoding="utf-8")
    (root / "ui" / "static" / "bundle.css").write_text("body{}\n", encoding="utf-8")
    (root / "__pycache__" / "a.cpython-312.pyc").write_bytes(b"\x00pyc2")
    (root / "__pycache__" / "b.cpython-312.pyc").write_bytes(b"\x00pyc3")
    (root / "guides.cortex.bak").write_text("backup v2\n", encoding="utf-8")
    (root / "identities" / "alfred.cortex.bak").write_text("backup v2\n", encoding="utf-8")
    (root / "templates" / "brain.cortex").write_text("changed\n", encoding="utf-8")
    (root / "notes.txt").write_text("changed\n", encoding="utf-8")
    after = runtime_state.snapshot(root)

    assert after["fingerprint"] == before["fingerprint"]
    assert after["files"] == before["files"] == 5


def test_files_count_covers_modules_and_assets(tmp_path) -> None:
    """Documented semantics: files counts every hashed governed file."""
    root = _make_package(tmp_path / "pkg")
    (root / "b.py").write_text("B = 2\n", encoding="utf-8")
    snap = runtime_state.snapshot(root)

    # 2 modules + 4 governed assets
    assert snap["files"] == 6
    assert snap["files"] > 2, "assets must be counted, not only .py modules"


# ---------------------------------------------------------------------------
# Determinism, reload and cost budget
# ---------------------------------------------------------------------------


def test_fingerprint_is_deterministic_and_order_independent(tmp_path) -> None:
    """CA-03: same tree -> same fingerprint, regardless of creation order."""
    payload = {
        "a.py": "A = 1\n",
        "guides.cortex": "guides v1\n",
        "skills/s.skill.md": "skill v1\n",
        "identities/alfred.cortex": "identity v1\n",
        "templates/BLP_TEMPLATE.md": "template v1\n",
    }

    def _write_tree(root: Path, order: list[str]) -> Path:
        for rel in order:
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(payload[rel], encoding="utf-8")
        return root

    first_root = _write_tree(tmp_path / "one", list(payload))
    second_root = _write_tree(tmp_path / "two", list(reversed(list(payload))))

    one = runtime_state.snapshot(first_root)
    again = runtime_state.snapshot(first_root)
    two = runtime_state.snapshot(second_root)

    assert one["fingerprint"] == again["fingerprint"]
    assert one["fingerprint"] == two["fingerprint"]
    assert one["files"] == two["files"] == 5


def test_reload_aligns_loaded_with_disk(tmp_path, monkeypatch, restore_loaded) -> None:
    """CA-03: priming with the fresh disk snapshot leaves stale=false."""
    root = _make_package(tmp_path / "pkg")
    _patch_snapshot_to(monkeypatch, root)
    runtime_state.set_loaded(runtime_state.snapshot(root))
    _same_size_preserved_mtime_edit(root / "a.py", "A = 2\n")
    assert server_info().fields["stale"] is True

    # server.reload ends by replacing the loaded snapshot with the disk one.
    runtime_state.set_loaded(runtime_state.snapshot(root))
    reloaded = server_info()
    assert reloaded.fields["primed"] is True
    assert reloaded.fields["stale"] is False
    assert reloaded.fields["fingerprint_loaded"] == reloaded.fields["fingerprint_disk"]
    assert reloaded.fields["files_loaded"] == reloaded.fields["files_disk"]
    assert reloaded.fields["warnings"] == []


def test_real_package_snapshot_cost_is_bounded() -> None:
    """CA-04: cold hash ~17 ms, warm (stat-signature cache) ~4 ms on this tree."""
    package = runtime_state.package_dir()
    module_count = sum(1 for _ in package.rglob("*.py"))
    runtime_state.clear_cache(package)

    t0 = time.perf_counter()
    cold = runtime_state.snapshot()
    cold_ms = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter()
    warm = runtime_state.snapshot()
    warm_ms = (time.perf_counter() - t0) * 1000

    assert warm == cold
    assert cold["files"] > module_count, "governed assets are hashed too"
    assert cold["files"] >= 250
    # Generous ceilings: the point is that the cost stays bounded, not a benchmark.
    assert cold_ms < 2000.0
    assert warm_ms < 500.0
    assert warm_ms <= cold_ms + 50.0
