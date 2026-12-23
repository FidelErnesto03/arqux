"""Skill standard CORTEX editor parity (BLP-015 follow-up)."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_skill_cortex_conformance import VALID_SKILL

from arqux.constants import ARQUX_DIR
from arqux.handlers.skill import edit_skill
from arqux.permissions import PermissionContext

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "src" / "arqux" / "ui" / "static"
CTX = PermissionContext(agent_id="alfred", role="governor")


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    arqux = tmp_path / ARQUX_DIR
    (arqux / "skills").mkdir(parents=True)
    (arqux / "meta-brain.cortex").write_text("$0\n", encoding="utf-8")
    (arqux / "skills" / "demo.skill.md").write_text(
        VALID_SKILL.replace("demo-skill", "demo"), encoding="utf-8"
    )
    return tmp_path


def _skill_file(workspace: Path) -> Path:
    return workspace / ARQUX_DIR / "skills" / "demo.skill.md"


def test_skill_edit_entry_rewrites_one_line(workspace: Path) -> None:
    path = _skill_file(workspace)
    text = path.read_text(encoding="utf-8")
    old_line = next(l for l in text.splitlines() if l.startswith("AXM:rule_one{"))
    new_line = old_line.replace("Follow the standard and keep prose in English.", "Rule updated from standard editor.")
    result = edit_skill(
        "demo",
        entry={"sigil": "AXM", "name": "rule_one", "text": new_line},
        path=str(workspace),
        ctx=CTX,
    )
    assert result.fields.get("status") == "entry_written"
    updated = path.read_text(encoding="utf-8")
    assert new_line in updated
    assert "Rule updated from standard editor." in updated


def test_skill_edit_entry_rejects_invalid_line(workspace: Path) -> None:
    result = edit_skill(
        "demo",
        entry={"sigil": "AXM", "name": "rule_one", "text": "not a cortex line"},
        path=str(workspace),
        ctx=CTX,
    )
    assert result.fields.get("code") == "INVALID_ARGS"


def test_skill_edit_payload_entry(workspace: Path) -> None:
    from arqux.serve_ui import _LockError, _skill_edit_payload

    path = _skill_file(workspace)
    content = path.read_text(encoding="utf-8")
    old_line = next(l for l in content.splitlines() if l.startswith("IDN:demo{"))
    new_line = old_line.replace('description:"Demo skill used for conformance vectors of the SKILL-CORTEX 1.1 standard."', 'description:"Updated skill description for the standard editor."')
    import hashlib

    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    result = _skill_edit_payload(workspace, {
        "name": "demo",
        "entry": {"sigil": "IDN", "name": "demo", "text": new_line},
        "expected_sha256": digest,
        "confirm": True,
    }, CTX)
    assert result.get("status") == "entry_written"
    assert "Updated skill description" in path.read_text(encoding="utf-8")

    with pytest.raises(_LockError):
        _skill_edit_payload(workspace, {
            "name": "demo",
            "entry": {"sigil": "IDN", "name": "demo", "text": new_line},
            "expected_sha256": digest,
            "confirm": True,
        }, CTX)


def test_ui_skill_standard_editor_present() -> None:
    app = (UI / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")
    for token in (
        "function skillContractCard(",
        "function skillEditForm(",
        "function cortexEntryLine(",
        "skill_edit",
        "editable:true",
        "editableKind:'skill'",
        "Editar entrada",
        "Línea CORTEX de la entrada",
    ):
        assert token in app, f"missing skill editor token: {token}"
