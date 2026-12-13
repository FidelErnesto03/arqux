"""BLP-012 AC-01 (boot e2e) and AC-06 (provenance in two domains)."""

from __future__ import annotations

from pathlib import Path

import pytest
from _governance_paths import has_workspace

from arqux.core.protocol import ENVELOPE_KEYS, ManualIndex
from arqux.handlers.blueprint._helpers import _write_blueprint
from arqux.handlers.governance import protocol_handler
from arqux.handlers.issue import create_issue
from arqux.handlers.workspace import status as workspace_status

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_boot_reaches_a_legal_next_step(tmp_path) -> None:
    boot = workspace_status(path=str(ROOT))
    assert boot.fields["manual_index"]
    assert any("governance.protocol" in a for a in boot.fields["next_actions"])

    manual = ManualIndex().get("arqux_operation_manual")
    assert manual is not None
    assert manual["steps"]

    bp_dir = tmp_path / ".arqux" / "cycles" / "CYCLE-01" / "blueprints"
    bp_dir.mkdir(parents=True)
    (tmp_path / ".arqux" / "brain.cortex").write_text("$0\n", encoding="utf-8")
    (bp_dir / "BLP-001.md").write_text(
        "---\ntitle: fixture\nstatus: draft\ncycle: CYCLE-01\ngovernor: alfred\n---\n\n"
        "# BLP-001: fixture\n",
        encoding="utf-8",
    )

    view = protocol_handler(
        domain="blueprint", id="BLP-001", cycle="CYCLE-01", path=str(tmp_path)
    )
    assert set(ENVELOPE_KEYS).issubset(view.fields)
    assert view.fields["next_legal"]
    assert view.fields["commands"]


def test_provenance_is_recorded_in_two_domains(tmp_path) -> None:
    arqux = tmp_path / ".arqux"
    (arqux / "issues").mkdir(parents=True)
    (arqux / "brain.cortex").write_text("$0\n", encoding="utf-8")

    out = create_issue("low", "fixture de procedencia", path=str(tmp_path))
    assert out.profile == "OUT-WORK"
    issue_file = next((arqux / "issues").glob("*.issue.md"))
    issue_text = issue_file.read_text(encoding="utf-8")
    assert "last_writer@" in issue_text
    assert "handler:issue.create" in issue_text

    bp_file = tmp_path / "BLP-001.md"
    _write_blueprint(bp_file, {"status": "draft"}, "cuerpo", handler="blueprint.update")
    bp_text = bp_file.read_text(encoding="utf-8")
    assert "last_writer@" in bp_text
    assert "handler:blueprint.update" in bp_text
