"""Skill lifecycle tests (REQ-008 / issue 2026-11-22-req-008).

import → convert → record deviation (ADA) → evolve (dry-run) → evolve
(apply), with provenance preserved in originals/ and rollback by
re-converting from the original.
"""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from arqux.cli import cmd_skill_group
from arqux.handlers import workspace as workspace_handlers
from arqux.handlers.skill import convert_skill, evolve_skill, record_adaptation

SKILL_MD = """# Demo Skill

Validate inputs before any governed write.

## Steps

1. Check the schema.
2. Refuse empty payloads.
"""

ADA_ENTRY = ('ADA:primera{type:"adaptation", expected:"step 2 refuses empty '
             'payloads", actual:"we warn instead of refusing", '
             'reason:"the downstream tooling needs the payload anyway"}')


def _import_skill(arqux: Path) -> None:
    result = CliRunner().invoke(
        cmd_skill_group,
        ["import", "demo", "--source", "https://example.com/skill",
         "--content", SKILL_MD, "--arqux-root", str(arqux)],
    )
    assert result.exit_code == 0, result.output


def test_full_lifecycle(tmp_path: Path) -> None:
    workspace_handlers.init_workspace(path=str(tmp_path), ctx=None)
    arqux = tmp_path / ".arqux"
    _import_skill(arqux)

    # Provenance lives with the original.
    original = arqux / "skills" / "originals" / "demo.skill.md"
    assert original.exists()
    assert "example.com" in original.read_text(encoding="utf-8")

    # Convert keeps the original untouched.
    out = convert_skill(name="demo", path=str(tmp_path))
    assert "ok" in out.message
    converted = arqux / "skills" / "demo.skill.md"
    assert converted.exists()
    assert "ADAPTATIONS" in converted.read_text(encoding="utf-8")
    assert "Validate inputs before any governed write" in original.read_text(encoding="utf-8")

    # Record a deviation → ADA lands in $0: ADAPTATIONS.
    out = record_adaptation(
        name="demo",
        expected="step 2 refuses empty payloads",
        actual="we warn instead of refusing",
        reason="downstream needs the payload",
        path=str(tmp_path),
    )
    assert "ok" in out.message
    content = converted.read_text(encoding="utf-8")
    assert "ADA:" in content

    # Evolve: dry-run shows the proposal; apply marks it applied.
    ada_id = next(
        ln.split("{")[0]
        for ln in content.splitlines()
        if ln.startswith("ADA:") and 'status:"active"' in ln
    )
    dry = evolve_skill(name="demo", adaptation_id=ada_id, path=str(tmp_path))
    assert "dry" in _lower(dry) or "proposed" in _lower(dry) or "ok" in _lower(dry)
    applied = evolve_skill(name="demo", adaptation_id=ada_id, path=str(tmp_path),
                           apply=True)
    assert "applied" in _lower(applied)
    after = converted.read_text(encoding="utf-8")
    assert ADA_ENTRY.split("{")[0] in after or ada_id in after


def _lower(out: object) -> str:
    return str(getattr(out, "message", out)).lower()


def test_rollback_by_reconverting(tmp_path: Path) -> None:
    """Rollback = delete the converted copy and re-convert from originals/."""
    workspace_handlers.init_workspace(path=str(tmp_path), ctx=None)
    arqux = tmp_path / ".arqux"
    _import_skill(arqux)
    convert_skill(name="demo", path=str(tmp_path))
    converted = arqux / "skills" / "demo.skill.md"
    converted.unlink()

    convert_skill(name="demo", path=str(tmp_path))
    assert converted.exists()
    assert "Demo Skill" in converted.read_text(encoding="utf-8")


def test_cli_evolve_record_routes(tmp_path: Path) -> None:
    """The CLI exposes convert/evolve/record (REQ-008 acceptance)."""
    workspace_handlers.init_workspace(path=str(tmp_path), ctx=None)
    arqux = tmp_path / ".arqux"
    _import_skill(arqux)

    runner = CliRunner()

    result = runner.invoke(cmd_skill_group,
                           ["convert", "demo", "--arqux-root", str(arqux)])
    assert result.exit_code == 0, result.output

    result = runner.invoke(
        cmd_skill_group,
        ["record", "demo", "--expected", "E", "--actual", "A",
         "--reason", "R", "--arqux-root", str(arqux)],
    )
    assert result.exit_code == 0, result.output

    content = (arqux / "skills" / "demo.skill.md").read_text(encoding="utf-8")
    ada_id = next(
        ln.split("{")[0]
        for ln in content.splitlines()
        if ln.startswith("ADA:") and 'status:"active"' in ln
    )
    result = runner.invoke(cmd_skill_group,
                           ["evolve", "demo", ada_id, "--arqux-root", str(arqux)])
    assert result.exit_code == 0, result.output
    result = runner.invoke(cmd_skill_group,
                           ["evolve", "demo", ada_id, "--apply",
                            "--arqux-root", str(arqux)])
    assert result.exit_code == 0, result.output
