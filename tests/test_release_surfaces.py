"""Release-surface contract: version gates must derive from the UI source."""

from __future__ import annotations

import json
from pathlib import Path

import arqux
from arqux.ui import UI_VERSION

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = (
    ROOT / ".github" / "workflows" / "release.yml",
    ROOT / ".github" / "workflows" / "quickstart.yml",
)


def test_ui_version_is_single_source() -> None:
    metadata = json.loads((ROOT / "src" / "arqux" / "ui" / "static" / "UI-VERSION.json").read_text(encoding="utf-8"))
    assert metadata["ui_version"] == UI_VERSION
    assert metadata["framework_version"] == arqux.__version__


def test_release_workflows_do_not_hardcode_ui_version() -> None:
    for workflow in WORKFLOWS:
        text = workflow.read_text(encoding="utf-8")
        assert "assert UI_VERSION == '0.6'" not in text
        assert "assert UI_VERSION == '0.7'" not in text
        assert "meta['ui_version']" in text
        assert "meta['framework_version']" in text
