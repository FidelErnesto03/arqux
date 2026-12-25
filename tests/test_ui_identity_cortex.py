"""UI contract and governed server route for IDENTITY-CORTEX projection (BLP-015)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux.constants import ARQUX_DIR
from arqux.permissions import PermissionContext

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "src" / "arqux" / "ui" / "static"
IDENTITIES = ROOT / "src" / "arqux" / "identities"


def test_ui_identity_projection_is_present() -> None:
    app = (UI / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")
    for token in (
        "function identityPrfPanel(",
        "function identityCapabilitiesPanel(",
        "function identityLearningPanel(",
        "function identityConformancePanel(",
        "identityPrfPanel(d,c)",
        "identityCapabilitiesPanel(c)",
        "identityLearningPanel(c)",
        "identityConformancePanel(d,c)",
        "PRF_FIELDS",
        "identity_edit",
        "Nueva identidad",
        "identityCreatePanel",
        "saveIdentityCreate",
        "identityEntryRaw",
        "IDENTITY_EDITABLE_SIGILS",
        "Editar entrada",
        "archiveIdentity",
        "data-new-identity",
        "data-identity-archive",
        "Línea CORTEX de la entrada",
    ):
        assert token in app, f"missing UI projection token: {token}"
    assert "identidad:{AXM:'body'" not in app
    assert "Editar entrada" in app
    assert "Solo lectura: mutar vía identity.elevate con aprobación." in app


def test_backend_exposes_identity_edit_and_removes_identity_allowlist() -> None:
    src = (ROOT / "src" / "arqux" / "serve_ui.py").read_text(encoding="utf-8")
    assert '"/api/identity_edit"' in src
    assert "_identity_edit_payload" in src
    # Legacy identity entry editing must not expose AXM/LIM/IDN/DESC.
    assert '"identity": {"AXM": "body"' not in src


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch) -> Path:
    ws = tmp_path
    arqux = ws / ARQUX_DIR
    (arqux / "identities").mkdir(parents=True)
    (arqux / "brain.cortex").write_text(
        "$0\n\n$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        "$2: FOCUS\n\nFCS:current{what:\"test\", status:\"current\"}\n\n"
        "$8: LESSONS\n",
        encoding="utf-8",
    )
    for name in ("alfred", "heimdall"):
        (arqux / "identities" / f"{name}.cortex").write_text(
            (IDENTITIES / f"{name}.cortex").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    return ws


def _ctx() -> PermissionContext:
    return PermissionContext(agent_id="alfred", role="governor")


def test_identity_edit_payload_updates_prf_and_blocks_core(workspace: Path) -> None:
    from arqux.serve_ui import (
        _identity_contract_payload,
        _identity_edit_payload,
        _identity_entry_update_payload,
        _LockError,
    )

    ctx = _ctx()
    before = _identity_contract_payload(workspace, {"agent_id": "alfred"}, ctx)
    prf = next(e for e in before["entries"] if e["sigil"] == "PRF" and e["name"] == "profile")
    attrs = dict(prf["attrs"])
    new_tone = "warm, precise"
    attrs["tone"] = new_tone
    def q(v):
        return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'
    body = "PRF:profile{" + ", ".join(f"{k}:{q(v)}" for k, v in attrs.items()) + "}"
    result = _identity_edit_payload(workspace, {
        "agent_id": "alfred",
        "section": "$7",
        "content": body,
        "expected_sha256": before["sha256"],
        "confirm": True,
    }, ctx)
    assert result.get("status") == "section_written"
    after = _identity_contract_payload(workspace, {"agent_id": "alfred"}, ctx)
    prf_after = next(e for e in after["entries"] if e["sigil"] == "PRF" and e["name"] == "profile")
    assert prf_after["attrs"]["tone"] == new_tone

    # Legacy entry route is disabled for identity structure/AXM/LIM.
    with pytest.raises(_LockError):
        _identity_entry_update_payload(workspace, {
            "agent_id": "alfred", "sigil": "AXM", "name": "architect_first",
            "text": "changed", "expected_sha256": after["sha256"], "confirm": True,
        }, ctx)

    # Sealed identity (edit:false): executor is rejected; the governor role
    # may override the seal (BLP-010, PULSE-audited seal_override).
    hbefore = _identity_contract_payload(workspace, {"agent_id": "heimdall"}, ctx)
    hprf = next(e for e in hbefore["entries"] if e["sigil"] == "PRF")
    hattrs = dict(hprf["attrs"])
    hattrs["tone"] = "quiet"
    hbody = "PRF:profile{" + ", ".join(f"{k}:{q(v)}" for k, v in hattrs.items()) + "}"
    with pytest.raises(_LockError):
        _identity_edit_payload(workspace, {
            "agent_id": "heimdall",
            "section": "$7",
            "content": hbody,
            "expected_sha256": hbefore["sha256"],
            "confirm": True,
        }, PermissionContext(agent_id="jarvis", role="executor"))
    h_written = _identity_edit_payload(workspace, {
        "agent_id": "heimdall",
        "section": "$7",
        "content": hbody,
        "expected_sha256": hbefore["sha256"],
        "confirm": True,
    }, ctx)
    assert h_written.get("status") == "section_written"


def test_identity_edit_payload_crud_and_archive(workspace: Path) -> None:
    from arqux.serve_ui import _identity_contract_payload, _identity_edit_payload, _LockError

    ctx = _ctx()
    created = _identity_edit_payload(workspace, {
        "agent_id": "demo-crud",
        "create": True,
        "confirm": True,
        "metadata": {"name": "Demo CRUD", "role": "helper", "group": "demo", "purpose": "CRUD demo."},
    }, ctx)
    assert created.get("status") == "created"
    target = workspace / ARQUX_DIR / "identities" / "demo-crud.cortex"
    assert target.exists()

    before = _identity_contract_payload(workspace, {"agent_id": "demo-crud"}, ctx)
    updated = _identity_edit_payload(workspace, {
        "agent_id": "demo-crud",
        "confirm": True,
        "expected_sha256": before["sha256"],
        "metadata": {"name": "Demo CRUD 2", "role": "helper", "group": "demo", "purpose": "CRUD demo updated."},
    }, ctx)
    assert updated.get("status") == "written"
    assert 'name:"Demo CRUD 2"' in target.read_text(encoding="utf-8")

    archived = _identity_edit_payload(workspace, {
        "agent_id": "demo-crud", "archive": True, "confirm": True,
    }, ctx)
    assert archived.get("status") == "archived"
    assert not target.exists()
    assert Path(archived["archive_path"]).exists()

    # Sealed archive: executor rejected; governor may override (BLP-010).
    with pytest.raises(_LockError):
        _identity_edit_payload(workspace, {
            "agent_id": "heimdall", "archive": True, "confirm": True,
        }, PermissionContext(agent_id="jarvis", role="executor"))


def test_identity_edit_payload_standard_entry(workspace: Path) -> None:
    from arqux.serve_ui import _identity_contract_payload, _identity_edit_payload

    ctx = _ctx()
    before = _identity_contract_payload(workspace, {"agent_id": "alfred"}, ctx)
    prf = next(e for e in before["entries"] if e["sigil"] == "PRF" and e["name"] == "profile")
    attrs = dict(prf["attrs"])
    attrs["tone"] = "calm, precise"
    def q(v):
        return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'
    line = "PRF:profile{" + ", ".join(f"{k}:{q(v)}" for k, v in attrs.items()) + "}"
    res = _identity_edit_payload(workspace, {
        "agent_id": "alfred",
        "entry": {"sigil": "PRF", "name": "profile", "text": line},
        "expected_sha256": before["sha256"],
        "confirm": True,
    }, ctx)
    assert res.get("status") == "written"
    after = _identity_contract_payload(workspace, {"agent_id": "alfred"}, ctx)
    prf_after = next(e for e in after["entries"] if e["sigil"] == "PRF")
    assert prf_after["attrs"]["tone"] == "calm, precise"


def test_revision_change_triggers_natural_refresh_without_interval() -> None:
    app = (UI / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")
    assert "if(!recheck&&!busy())refreshLive(true)" in app
    assert "if(autoMs&&!recheck&&!busy())refreshLive(true)" not in app
    assert "setInterval(checkRevision,8000)" in app
