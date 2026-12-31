"""server.info tri-state freshness contract (CYCLE-26 / BLP-010).

An unprimed process (no ``build_server`` / ``server.reload`` in this process)
must report the *unknown* state as unknown: ``primed=false``, ``stale=null`` and
``CODE_STATE_UNPRIMED`` — never ``stale=false``, which would read as "fresh".
"""

from __future__ import annotations

import pytest

from arqux import runtime_state
from arqux.handlers.runtime import server_info


@pytest.fixture()
def restore_loaded():
    """Preserve the process-level loaded snapshot around each test."""
    saved = runtime_state.loaded_snapshot()
    try:
        yield
    finally:
        runtime_state.set_loaded(saved)


def test_server_info_unprimed_reports_unknown_state(restore_loaded) -> None:
    """CA-01: no build_server -> primed=false, stale=null, CODE_STATE_UNPRIMED."""
    runtime_state.set_loaded({})
    out = server_info()

    assert out.profile == "OUT-WORK"
    fields = out.fields
    assert fields["primed"] is False
    assert fields["stale"] is None
    assert fields["stale"] is not False, "unprimed state must not report fresh"
    assert fields["fingerprint_loaded"] == ""
    assert fields["files_loaded"] == 0
    assert fields["fingerprint_disk"]
    assert fields["files_disk"] > 0
    assert fields["version_installed"]
    assert any("CODE_STATE_UNPRIMED" in w for w in fields["warnings"])
    assert not any("CODE_STALE" in w for w in fields["warnings"])


def test_server_info_with_empty_fingerprint_is_also_unprimed(restore_loaded) -> None:
    """The guard is empty snapshot *or* empty fingerprint (real contract shape)."""
    runtime_state.set_loaded({"version": "9.9.9", "source": "/tmp/x", "files": 0})
    fields = server_info().fields

    assert fields["primed"] is False
    assert fields["stale"] is None
    assert any("CODE_STATE_UNPRIMED" in w for w in fields["warnings"])
    assert fields["version_loaded"] == "9.9.9"


def test_server_info_never_primes_state(restore_loaded) -> None:
    """Read-only NANO: calling server.info must not prime the loaded snapshot."""
    runtime_state.set_loaded({})
    assert server_info().fields["primed"] is False
    assert runtime_state.loaded_snapshot() == {}
    # A second call is still honestly unprimed (no lazy priming side effect).
    assert server_info().fields["primed"] is False
    assert runtime_state.loaded_snapshot() == {}


def test_server_info_primed_fresh_reports_stale_false(restore_loaded) -> None:
    """CA-02: after priming with the disk snapshot, stale=false and no warning."""
    real = runtime_state.snapshot()
    runtime_state.set_loaded(real)
    fields = server_info().fields

    assert fields["primed"] is True
    assert fields["stale"] is False
    assert fields["warnings"] == []
    assert fields["fingerprint_loaded"] == fields["fingerprint_disk"] == real["fingerprint"]
    assert fields["files_loaded"] == fields["files_disk"] == real["files"]


def test_server_info_primed_stale_reports_code_stale(restore_loaded) -> None:
    """CA-02: a different loaded fingerprint flips stale=true + CODE_STALE."""
    real = runtime_state.snapshot()
    runtime_state.set_loaded({**real, "fingerprint": "0" * 64})
    fields = server_info().fields

    assert fields["primed"] is True
    assert fields["stale"] is True
    assert fields["fingerprint_loaded"] == "0" * 64
    assert fields["fingerprint_disk"] == real["fingerprint"]
    assert any("CODE_STALE" in w for w in fields["warnings"])
    assert not any("CODE_STATE_UNPRIMED" in w for w in fields["warnings"])


def test_server_info_documents_tri_state_contract() -> None:
    """CA-03: the nullable stale contract is documented in the handler itself."""
    import arqux.handlers.runtime as runtime_handlers

    doc = (runtime_handlers.__doc__ or "") + (server_info.__doc__ or "")
    assert "primed" in doc
    assert "CODE_STATE_UNPRIMED" in doc
    assert "CODE_STALE" in doc
    assert "stale=null" in doc or "``stale=null``" in doc
