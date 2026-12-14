"""CYCLE-21/BLP-006 — CODE policy hooks on every governed write path.

Audit H-01: ``evaluate_hooks`` only ran inside ``cortex.write``. This suite
proves the gate now covers the crud funnel (entry.add/update/delete/move),
cortex.patch, cycle.update, blueprint.update/task, cortex.migrate and
skill.edit — evaluating the DELTA each write introduces, never the whole
document (corpus false-positive regression included).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint
from arqux.handlers.blueprint.manage import task_blueprint, update_blueprint
from arqux.handlers.cortex.entries import (
    entry_add_handler,
    entry_delete_handler,
    entry_move_handler,
    entry_update_handler,
)
from arqux.handlers.cortex.migrate import migrate_handler
from arqux.handlers.cortex.patch import patch_handler
from arqux.handlers.cortex.read_write import write_handler
from arqux.handlers.cycle import update_cycle_section
from arqux.handlers.skill import edit_skill

SECRET = "sk-" + "A1" * 20  # real token shape (isolated, boundary-clean)

# A governance slug that trips the raw ``sk-`` pattern — ``task:"<slug>"``
# contains ``sk-`` followed by 20+ word chars. It lives verbatim in
# .arqux/brain.cortex AUD entries today.
SLUG_EVIDENCE = (
    'issue.update 2026-11-20-task-update-degrada-el-cuerpo-blk-duplica-action'
    '.issue.md status=open->open'
)


def _brain(env) -> Path:
    return env.proj_root / ".arqux" / "brain.cortex"


def _write_policy(env, rules: str) -> None:
    (env.proj_root / ".arqux" / "learn-policies.cortex").write_text(
        f"$0\n\n$5: RULES\n\n{rules}\n", encoding="utf-8"
    )


def _seed_lesson(env) -> Path:
    """Ensure an updatable LNG entry exists in $8 (LESSONS)."""
    brain = _brain(env)
    out = entry_add_handler(
        str(brain), section="$8", sigil="LNG", name="seed",
        value='lesson:"seed", cause:"t", prevention:"p", type:"process"',
        ctx=env.gov_ctx,
    )
    assert out.profile == "OUT-WORK", out.message
    return brain


def _notes_file(env) -> Path:
    """A non-brain governed .cortex (skips brain-level codec validation)."""
    f = env.proj_root / ".arqux" / "notes.cortex"
    f.write_text(
        "$0\n\n$2: STUFF\n\nOK:first{one}\n\n$3: MORE\n\nOK:second{two}\n",
        encoding="utf-8",
    )
    return f


# ---------------------------------------------------------------------------
# CA-01: cortex.entry.update blocked (mandatory test from the audit)
# ---------------------------------------------------------------------------


def test_entry_update_with_secret_is_blocked(arqux_env) -> None:
    brain = _seed_lesson(arqux_env)
    before = brain.read_bytes()

    result = entry_update_handler(
        str(brain), "$8/LNG:seed",
        set_=f'note:"{SECRET}"',
        ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    diags = " ".join(result.fields.get("diagnostics") or [])
    assert "POLICY_BLOCK" in diags or "POLICY" in result.message
    assert brain.read_bytes() == before


def test_entry_update_replace_body_with_secret_is_blocked(arqux_env) -> None:
    brain = _seed_lesson(arqux_env)
    before = brain.read_bytes()

    result = entry_update_handler(
        str(brain), "$8/LNG:seed",
        replace_body=f"leak {SECRET} here",
        ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    assert brain.read_bytes() == before


# ---------------------------------------------------------------------------
# CA-02: add/delete/move run the gate
# ---------------------------------------------------------------------------


def test_entry_add_with_secret_is_blocked(arqux_env) -> None:
    brain = _brain(arqux_env)
    result = entry_add_handler(
        str(brain), section="$8", sigil="LNG", name="leak",
        value=f'lesson:"{SECRET}", cause:"t", prevention:"p", type:"process"',
        ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    assert "leak" not in brain.read_text(encoding="utf-8")


def test_entry_delete_and_move_pass_gate_on_clean_ops(arqux_env) -> None:
    notes = _notes_file(arqux_env)

    moved = entry_move_handler(
        str(notes), "$2/OK:first", "$3", ctx=arqux_env.gov_ctx,
    )
    assert moved.profile == "OUT-WORK", moved.message

    deleted = entry_delete_handler(
        str(notes), "$3/OK:first", ctx=arqux_env.gov_ctx,
    )
    assert deleted.profile == "OUT-WORK", deleted.message


def test_delete_on_file_with_preexisting_secret_still_works(arqux_env) -> None:
    """Delta-only: pre-existing flagged content must not deadlock deletes."""
    notes = arqux_env.proj_root / ".arqux" / "notes.cortex"
    notes.write_text(
        "$0\n\n$2: STUFF\n\n"
        f'LEG:old{{body:"{SECRET}"}}\n\n'
        "$3: MORE\n\nOK:second{two}\n",
        encoding="utf-8",
    )
    deleted = entry_delete_handler(
        str(notes), "$3/OK:second", ctx=arqux_env.gov_ctx,
    )
    assert deleted.profile == "OUT-WORK", deleted.message


# ---------------------------------------------------------------------------
# CA-03: cortex.patch / cycle.update / blueprint.update
# ---------------------------------------------------------------------------


def test_cortex_patch_with_secret_body_fails_selector(arqux_env) -> None:
    notes = _notes_file(arqux_env)
    before = notes.read_bytes()
    result = patch_handler(
        str(notes),
        f'$3/OK:second{{leak {SECRET} inside}}',
        ctx=arqux_env.gov_ctx,
    )
    assert result.fields["patched"] == []
    assert result.fields["failed"]
    assert "POLICY_BLOCK" in result.fields["failed"][0]["reason"]
    assert notes.read_bytes() == before


def test_cortex_patch_clean_body_applies(arqux_env) -> None:
    notes = _notes_file(arqux_env)
    result = patch_handler(
        str(notes),
        '$3/OK:second{patched body}',
        ctx=arqux_env.gov_ctx,
    )
    assert result.fields["patched"], result.message


def test_cycle_update_with_secret_is_blocked(arqux_env) -> None:
    mf = arqux_env.proj_root / ".arqux" / "cycles" / arqux_env.cycle_id / "MANIFEST.md"
    before = mf.read_bytes()
    result = update_cycle_section(
        arqux_env.cycle_id, 4, f"1. regla con secreto {SECRET}",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    assert "POLICY_BLOCK" in (result.fields.get("code") or "") or "POLICY" in result.message
    assert mf.read_bytes() == before


def test_blueprint_update_with_secret_is_blocked(arqux_env) -> None:
    bp_path = (
        arqux_env.proj_root / ".arqux" / "cycles" / arqux_env.cycle_id
        / "blueprints" / f"{arqux_env.bp_id}.md"
    )
    before = bp_path.read_bytes()
    result = update_blueprint(
        arqux_env.bp_id,
        section="2",
        content=f"## §2: Objetivo\n\nmeter {SECRET} en el blueprint",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    assert "POLICY" in result.message or "POLICY_BLOCK" in (result.fields.get("code") or "")
    assert bp_path.read_bytes() == before


def test_blueprint_task_evidence_with_secret_is_blocked(arqux_env) -> None:
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders
    from tests._blueprint_gates import satisfy_quality_gates

    bp_path = (
        arqux_env.proj_root / ".arqux" / "cycles" / arqux_env.cycle_id
        / "blueprints" / f"{arqux_env.bp_id}.md"
    )
    for marker in _pending_placeholders(bp_path, arqux_env.proj_root):
        text = bp_path.read_text(encoding="utf-8")
        bp_path.write_text(text.replace(marker, "filled"), encoding="utf-8")
    satisfy_quality_gates(arqux_env.proj_root, arqux_env.bp_id, arqux_env.cycle_id)
    ready_blueprint(arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    claim_blueprint(arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    result = task_blueprint(
        arqux_env.bp_id, "T-1.1", "completed",
        evidence=f"done with token {SECRET}",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    assert "POLICY" in result.message or "POLICY_BLOCK" in (result.fields.get("code") or "")


# ---------------------------------------------------------------------------
# CA-04: cortex.migrate / skill.edit
# ---------------------------------------------------------------------------


def test_cortex_migrate_with_secret_is_blocked(arqux_env) -> None:
    src = arqux_env.proj_root / ".arqux" / "legacy-src.cortex"
    src.write_text(
        f'$0\n\n$2: FOCUS\n\nFCS:old{{what:"{SECRET}", priority:"low", status:"current", survive:"work"}}\n',
        encoding="utf-8",
    )
    target = arqux_env.proj_root / ".arqux" / "migrated.cortex"
    result = migrate_handler(
        str(src), str(target), "resigilar", ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    assert not target.exists()


def test_skill_edit_with_secret_is_blocked(arqux_env) -> None:
    result = edit_skill(
        name="evil-skill",
        content=f"# skill\n\n{SECRET}\n",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    assert "POLICY" in result.message or "POLICY_BLOCK" in (result.fields.get("code") or "")
    assert not (arqux_env.proj_root / ".arqux" / "skills" / "evil-skill.skill.md").exists()


def test_skill_edit_clean_body_writes(arqux_env) -> None:
    result = edit_skill(
        name="clean-skill",
        content="# skill\n\nplain body\n",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-WORK", result.message


# ---------------------------------------------------------------------------
# CA-05: false-positive regression (corpus slugs must not block)
# ---------------------------------------------------------------------------


def test_task_slug_with_embedded_sk_writes_fine(arqux_env) -> None:
    brain = _brain(arqux_env)
    result = entry_add_handler(
        str(brain), section="$8", sigil="LNG", name="slug_proof",
        value=f'lesson:"{SLUG_EVIDENCE}", cause:"audit", prevention:"delta-only gate", type:"process"',
        ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-WORK", result.message


@pytest.mark.parametrize("bad_token", [
    "task-update-degrada-el-cuerpo-blk",      # sk- inside 'task-...'
    "ugh" "p_" "mitokenlargosuficiente123",   # ghp_ inside word — split so the source tree carries no credential shape
    "BAKIA1234567890ABCDE",                   # AKIA inside word
    "floxbox-mitokenlargo1234",               # xox- inside word
])
def test_embedded_token_shapes_do_not_flag(bad_token: str) -> None:
    from arqux.core.policy_engine import _check_secret_pattern

    assert _check_secret_pattern(f'note:"{bad_token}"') == []


@pytest.mark.parametrize("real_token", [
    SECRET,
    "ghp_" + "a1" * 20,
    "AKIA" + "Z" * 16,
    'api_key: "x9' + "b7" * 10 + '"',
    "-----BEGIN " "PRIVATE KEY-----",         # split — the tree must not carry the PEM marker shape
])
def test_real_secret_shapes_still_flag(real_token: str) -> None:
    from arqux.core.policy_engine import _check_secret_pattern

    assert _check_secret_pattern(f'note:"{real_token}"'), real_token


# ---------------------------------------------------------------------------
# CA-06: force bypass is explicit
# ---------------------------------------------------------------------------


def test_force_true_is_the_only_bypass(arqux_env) -> None:
    brain = _seed_lesson(arqux_env)
    result = entry_update_handler(
        str(brain), "$8/LNG:seed",
        set_=f'note:"{SECRET}"', force=True,
        ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-WORK", result.message
    assert SECRET in brain.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Operation-name scoping (canonical ops respect on: globs)
# ---------------------------------------------------------------------------


def test_on_glob_scopes_rules_to_operations(arqux_env) -> None:
    _write_policy(
        arqux_env,
        'RUL:only_cycles{name:"only_cycles", on:"cycle.update", check:"secret_pattern", when:"pre", enforce:"CODE"}',
    )
    brain = _brain(arqux_env)
    # entry.add introduces a secret but the rule only watches cycle.update.
    ok = entry_add_handler(
        str(brain), section="$8", sigil="LNG", name="off_scope",
        value=f'lesson:"{SECRET}", cause:"t", prevention:"p", type:"process"',
        ctx=arqux_env.gov_ctx,
    )
    assert ok.profile == "OUT-WORK", ok.message

    blocked = update_cycle_section(
        arqux_env.cycle_id, 4, f"regla {SECRET}",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert blocked.profile == "OUT-ERROR"


def test_on_entry_glob_catches_add_but_not_cycle(arqux_env) -> None:
    _write_policy(
        arqux_env,
        'RUL:only_entries{name:"only_entries", on:"cortex.entry.*", check:"secret_pattern", when:"pre", enforce:"CODE"}',
    )
    brain = _brain(arqux_env)
    blocked = entry_add_handler(
        str(brain), section="$8", sigil="LNG", name="in_scope",
        value=f'lesson:"{SECRET}", cause:"t", prevention:"p", type:"process"',
        ctx=arqux_env.gov_ctx,
    )
    assert blocked.profile == "OUT-ERROR"

    ok = update_cycle_section(
        arqux_env.cycle_id, 4, f"regla con {SECRET}",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert ok.profile == "OUT-WORK", ok.message


# ---------------------------------------------------------------------------
# Regression: cortex.write unchanged
# ---------------------------------------------------------------------------


def test_cortex_write_still_blocks_secret(arqux_env) -> None:
    target = arqux_env.proj_root / ".arqux" / "block-target.cortex"
    result = write_handler(
        str(target),
        f'$0\n\n$2: FOCUS\n\nFCS:x{{what:"{SECRET}", priority:"h", status:"c", survive:"w"}}\n',
        ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    assert not target.exists()


def test_write_outside_arqux_has_no_policy(tmp_path: Path) -> None:
    """Paths without .arqux ancestry resolve no policy root — same contract
    as cortex.write today."""
    from arqux.core.policy_engine import evaluate_write_hooks

    loose = tmp_path / "loose.cortex"
    assert evaluate_write_hooks(loose, "cortex.entry.add", SECRET) == []
