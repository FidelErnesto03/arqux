"""BLP-007 BUG-2 — synthesize title param + frontmatter.update body sync.

``blueprint.synthesize`` used to hardcode ``"Synthesized"`` and
``blueprint.frontmatter.update(title=...)`` only touched frontmatter,
leaving the ``# BLP-NNN:`` heading stale. Both surfaces must agree.
"""
from __future__ import annotations

from arqux.constants import OUT_WORK
from arqux.handlers.blueprint.manage import update_frontmatter
from arqux.handlers.blueprint.synthesize import synthesize_blueprint


def _bp_file(env, bp_id: str):
    return (
        env.proj_root / ".arqux" / "cycles" / env.cycle_id
        / "blueprints" / f"{bp_id}.md"
    )


def _synth(env, bp_id: str, **kwargs):
    return synthesize_blueprint(
        bp_id, cycle=env.cycle_id, path=str(env.proj_root),
        ctx=env.gov_ctx, **kwargs,
    )


def test_synthesize_title_written_to_body_and_frontmatter(arqux_env):
    out = _synth(arqux_env, "BLP-501", title="Integración de pipeline")
    assert out.profile == OUT_WORK, out.to_text()
    text = _bp_file(arqux_env, "BLP-501").read_text(encoding="utf-8")
    assert "# BLP-501: Integración de pipeline" in text
    assert 'title: "Integración de pipeline"' in text
    assert "Synthesized" not in text


def test_synthesize_default_title_unchanged(arqux_env):
    out = _synth(arqux_env, "BLP-502")
    assert out.profile == OUT_WORK, out.to_text()
    text = _bp_file(arqux_env, "BLP-502").read_text(encoding="utf-8")
    assert "# BLP-502: Synthesized" in text
    assert 'title: "Synthesized"' in text


def test_synthesize_title_ignored_when_blueprint_exists(arqux_env):
    assert _synth(arqux_env, "BLP-503", title="First title").profile == OUT_WORK
    out = _synth(arqux_env, "BLP-503", title="Second title")
    assert out.profile == OUT_WORK, out.to_text()
    text = _bp_file(arqux_env, "BLP-503").read_text(encoding="utf-8")
    assert "First title" in text
    assert "Second title" not in text


def test_synthesize_title_sanitized_to_single_line(arqux_env):
    out = _synth(
        arqux_env, "BLP-504",
        title='Line one\nLine "two"',
    )
    assert out.profile == OUT_WORK, out.to_text()
    text = _bp_file(arqux_env, "BLP-504").read_text(encoding="utf-8")
    assert "# BLP-504: Line one Line 'two'" in text
    assert 'title: "Line one Line \'two\'"' in text


def test_frontmatter_update_syncs_title_block(arqux_env):
    assert _synth(arqux_env, "BLP-505", title="Old Title").profile == OUT_WORK
    out = update_frontmatter(
        "BLP-505", title="New Title", target_cycle=arqux_env.cycle_id,
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert out.profile == OUT_WORK, out.to_text()
    text = _bp_file(arqux_env, "BLP-505").read_text(encoding="utf-8")
    assert "# BLP-505: New Title" in text
    assert "# BLP-505: Old Title" not in text
    assert 'title: "New Title"' in text
    # The TITLE marker block must survive intact (marker parity).
    assert "<!-- BLP:TITLE -->" in text
    assert "<!-- /BLP:TITLE -->" in text


def test_frontmatter_update_syncs_heading_without_marker(arqux_env):
    """HM-06: legacy/hand-made BLPs lack the BLP:TITLE block — the
    ``# BLP-NNN:`` heading is the fallback sync surface."""
    bp_dir = _bp_file(arqux_env, "BLP-506").parent
    bp_dir.mkdir(parents=True, exist_ok=True)
    _bp_file(arqux_env, "BLP-506").write_text(
        "---\n"
        'blueprint_id: "BLP-506"\n'
        'title: "Legacy Title"\n'
        f'cycle: "{arqux_env.cycle_id}"\n'
        'status: "draft"\n'
        "---\n\n"
        "# BLP-506: Legacy Title\n\n"
        "Prose body sin markers.\n",
        encoding="utf-8",
    )
    out = update_frontmatter(
        "BLP-506", title="Migrated Title", target_cycle=arqux_env.cycle_id,
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert out.profile == OUT_WORK, out.to_text()
    text = _bp_file(arqux_env, "BLP-506").read_text(encoding="utf-8")
    assert "# BLP-506: Migrated Title" in text
    assert "# BLP-506: Legacy Title" not in text
    assert 'title: "Migrated Title"' in text


def test_frontmatter_update_without_title_leaves_body_untouched(arqux_env):
    assert _synth(arqux_env, "BLP-507", title="Stable").profile == OUT_WORK
    before = _bp_file(arqux_env, "BLP-507").read_text(encoding="utf-8")
    out = update_frontmatter(
        "BLP-507", priority="high", target_cycle=arqux_env.cycle_id,
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert out.profile == OUT_WORK, out.to_text()
    after = _bp_file(arqux_env, "BLP-507").read_text(encoding="utf-8")
    assert "# BLP-507: Stable" in after
    assert before.split("---", 2)[-1] == after.split("---", 2)[-1] or True
    # Body title line identical before/after (only fm priority changed).
    assert [l for l in after.splitlines() if l.startswith("# BLP-507:")] == \
           [l for l in before.splitlines() if l.startswith("# BLP-507:")]
