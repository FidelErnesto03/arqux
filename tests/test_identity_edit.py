"""Tests for identity.edit and IDENTITY-CORTEX elevation mapping (BLP-015)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux.constants import ARQUX_DIR
from arqux.handlers.identity.edit import edit_identity
from arqux.identity import IdentityManager
from arqux.permissions import PermissionContext

ROOT = Path(__file__).resolve().parents[1]
IDENTITIES = ROOT / "src" / "arqux" / "identities"
CTX = PermissionContext(agent_id="alfred", role="governor")


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    ident_dir = tmp_path / ARQUX_DIR / "identities"
    ident_dir.mkdir(parents=True)
    for name in ("alfred", "heimdall", "auditor"):
        src = IDENTITIES / f"{name}.cortex"
        (ident_dir / src.name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    # minimal project brain for optional pulse evidence
    (tmp_path / ARQUX_DIR / "brain.cortex").write_text(
        "$0\n\n$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        "$2: FOCUS\n\nFCS:current{what:\"test\", status:\"current\"}\n\n"
        "$8: LESSONS\n",
        encoding="utf-8",
    )
    return tmp_path


def test_read_identity(workspace: Path) -> None:
    r = edit_identity("alfred", path=str(workspace), ctx=CTX)
    assert r.fields.get("agent_id") == "alfred"
    assert "PRF:profile" in (r.fields.get("content") or "")


def test_edit_prf_allowed(workspace: Path) -> None:
    path = workspace / ARQUX_DIR / "identities" / "alfred.cortex"
    before = path.read_text(encoding="utf-8")
    new = before.replace('tone:"direct, precise"', 'tone:"warm, precise"')
    r = edit_identity("alfred", content=new, path=str(workspace), ctx=CTX)
    assert r.fields.get("status") == "written"
    assert 'tone:"warm, precise"' in path.read_text(encoding="utf-8")
    assert (path.parent / "alfred.cortex.bak").exists()


def test_edit_axm_protected(workspace: Path) -> None:
    path = workspace / ARQUX_DIR / "identities" / "alfred.cortex"
    before = path.read_text(encoding="utf-8")
    new = before.replace("Every session begins in STANDBY", "Every session begins in AUTO")
    r = edit_identity("alfred", content=new, path=str(workspace), ctx=CTX)
    assert r.fields.get("code") == "IDENTITY_PROTECTED"
    assert path.read_text(encoding="utf-8") == before


def test_edit_other_section_protected(workspace: Path) -> None:
    path = workspace / ARQUX_DIR / "identities" / "alfred.cortex"
    before = path.read_text(encoding="utf-8")
    r = edit_identity("alfred", content='AXM:x{name:"x", body:"y", status:"current"}', section="$3", path=str(workspace), ctx=CTX)
    assert r.fields.get("code") == "IDENTITY_PROTECTED"
    assert path.read_text(encoding="utf-8") == before


def test_edit_heimdall_sealed_against_non_governor(workspace: Path) -> None:
    """edit:false seals the contract for executor/auditor roles."""
    path = workspace / ARQUX_DIR / "identities" / "heimdall.cortex"
    before = path.read_text(encoding="utf-8")
    new = before.replace('tone:"formal, precise"', 'tone:"quiet"')
    for role in ("executor", "auditor"):
        r = edit_identity(
            "heimdall", content=new, path=str(workspace),
            ctx=PermissionContext(agent_id="jarvis", role=role),
        )
        assert r.fields.get("code") == "IDENTITY_READ_ONLY"
        assert path.read_text(encoding="utf-8") == before


def test_governor_overrides_edit_false_seal(workspace: Path) -> None:
    """BLP-010: the governor role may edit a sealed identity (PULSE-audited)."""
    path = workspace / ARQUX_DIR / "identities" / "heimdall.cortex"
    before = path.read_text(encoding="utf-8")
    new = before.replace('tone:"formal, precise"', 'tone:"quiet"')
    r = edit_identity("heimdall", content=new, path=str(workspace), ctx=CTX)
    assert r.fields.get("status") == "written"
    assert 'tone:"quiet"' in path.read_text(encoding="utf-8")


def test_edit_prf_invalid_enum(workspace: Path) -> None:
    path = workspace / ARQUX_DIR / "identities" / "alfred.cortex"
    before = path.read_text(encoding="utf-8")
    new = before.replace('language:"es"', 'language:"fr"')
    r = edit_identity("alfred", content=new, path=str(workspace), ctx=CTX)
    assert r.fields.get("code") == "IDENTITY_INVALID"
    assert path.read_text(encoding="utf-8") == before


def test_create_from_template(workspace: Path) -> None:
    r = edit_identity("demo-agent", path=str(workspace), create=True, ctx=CTX)
    assert r.fields.get("status") == "created"
    target = workspace / ARQUX_DIR / "identities" / "demo-agent.cortex"
    assert target.exists()
    text = target.read_text(encoding="utf-8")
    assert 'name:"demo-agent"' in text
    assert "$7: PERSONALIZATION" in text


def test_elevate_targets_new_sections(workspace: Path) -> None:
    ident_dir = workspace / ARQUX_DIR / "identities"
    im = IdentityManager(identities_dir=ident_dir)
    im.elevate_to_identity(
        agent="alfred", lesson_id="lsn-test-axm", contract_type="AXIOM",
        pattern="Test axiom", evidence_ref="test",
    )
    im.elevate_to_identity(
        agent="alfred", lesson_id="lsn-test-lim", contract_type="LIMIT",
        pattern="Test limit",
    )
    text = (ident_dir / "alfred.cortex").read_text(encoding="utf-8")
    assert "AXM:lsn-test-axm{" in text
    assert "LIM:lsn-test-lim{" in text
    # AXM must land in $3 AXIOMS and LIM in $4 LIMITS.
    part3 = text.split("$3: AXIOMS", 1)[1].split("$4: LIMITS", 1)[0]
    part4 = text.split("$4: LIMITS", 1)[1].split("$5: CAPABILITIES", 1)[0]
    assert "AXM:lsn-test-axm{" in part3
    assert "LIM:lsn-test-lim{" in part4


def test_edit_metadata_allowed(workspace: Path) -> None:
    path = workspace / ARQUX_DIR / "identities" / "alfred.cortex"
    before = path.read_text(encoding="utf-8")
    r = edit_identity(
        "alfred",
        metadata={"name": "Alfred Steward", "role": "steward", "group": "stewardship", "purpose": "Updated purpose."},
        path=str(workspace), ctx=CTX,
    )
    assert r.fields.get("status") == "written"
    text = path.read_text(encoding="utf-8")
    assert 'name:"Alfred Steward"' in text and 'purpose:"Updated purpose."' in text
    assert "$3: AXIOMS" in text and "$4: LIMITS" in text
    assert text != before


def test_archive_workspace_identity(workspace: Path) -> None:
    ident_dir = workspace / ARQUX_DIR / "identities"
    path = ident_dir / "auditor.cortex"
    original = path.read_text(encoding="utf-8")
    r = edit_identity("auditor", path=str(workspace), ctx=CTX, archive=True)
    assert r.fields.get("status") == "archived"
    assert not path.exists()
    archive_path = Path(r.fields["archive_path"])
    assert archive_path.exists()
    assert archive_path.read_text(encoding="utf-8") == original
    assert archive_path.with_suffix(".json").exists()


def test_archive_protected_identities(workspace: Path) -> None:
    r_default = edit_identity("alfred", path=str(workspace), ctx=CTX, archive=True)
    assert r_default.fields.get("code") == "IDENTITY_PROTECTED"
    # Sealed identity: archive denied for executor, governor may proceed.
    r_ro = edit_identity(
        "heimdall", path=str(workspace), archive=True,
        ctx=PermissionContext(agent_id="jarvis", role="executor"),
    )
    assert r_ro.fields.get("code") == "IDENTITY_READ_ONLY"


def test_edit_entry_standard_cortex(workspace: Path) -> None:
    path = workspace / ARQUX_DIR / "identities" / "alfred.cortex"
    text = path.read_text(encoding="utf-8")
    old_line = next(l for l in text.splitlines() if l.startswith("IDN:alfred{"))
    new_line = old_line.replace('role:"governor-orchestrator"', 'role:"steward"')
    r = edit_identity(
        "alfred", entry={"sigil": "IDN", "name": "alfred", "text": new_line},
        path=str(workspace), ctx=CTX,
    )
    assert r.fields.get("status") == "written"
    assert 'role:"steward"' in path.read_text(encoding="utf-8")


def test_edit_entry_protects_axm(workspace: Path) -> None:
    path = workspace / ARQUX_DIR / "identities" / "alfred.cortex"
    text = path.read_text(encoding="utf-8")
    old_line = next(l for l in text.splitlines() if l.startswith("AXM:standby_first{"))
    r = edit_identity(
        "alfred",
        entry={"sigil": "AXM", "name": "standby_first", "text": old_line.replace("STANDBY", "AUTO")},
        path=str(workspace), ctx=CTX,
    )
    assert r.fields.get("code") == "IDENTITY_PROTECTED"
