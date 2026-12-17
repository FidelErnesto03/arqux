"""T-0.1 guards for blueprint.frontmatter.update across cycles."""

from __future__ import annotations

from pathlib import Path


def _mark_status(bp_path: Path, status: str) -> None:
    text = bp_path.read_text(encoding="utf-8")
    text = text.replace('status: "draft"', f'status: "{status}"', 1)
    bp_path.write_text(text, encoding="utf-8")


def _second_cycle(arqux_env) -> str:
    from arqux.handlers.cycle import create_cycle, synthesize_cycle

    result = create_cycle(
        name="CYCLE-SECOND", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    cycle_id = result.fields["cycle_id"]
    synthesize_cycle(
        cycle_id=cycle_id,
        content=(
            "$1:{Second cycle purpose}"
            "$2:{Second cycle scope}"
            "$3:{- [ ] **CYC-OBJ-1:** second objective}"
            "$4:{Second guideline}"
            "$5:{Second checkpoint}"
            "$6:{Second index}"
            "$7:{Metrics}"
            "$8:{Second rule}"
            "$9:{| Compuerta | Estado |\n|---|---|\n| has_clear_purpose | ✅ |\n"
            "| has_explicit_scope | ✅ |\n| has_measurable_objectives | ✅ |\n"
            "| has_operational_guidelines | ✅ |\n| has_control_points | ✅ |\n"
            "| aligns_with_project | ✅ |}"
        ),
        path=str(arqux_env.proj_root),
        ctx=arqux_env.gov_ctx,
    )
    return cycle_id


def test_frontmatter_update_requires_target_cycle_when_ambiguous(arqux_env) -> None:
    from arqux.handlers.blueprint.lifecycle import create_blueprint
    from arqux.handlers.blueprint.manage import update_frontmatter

    second_id = _second_cycle(arqux_env)
    created = create_blueprint(
        obj="second BLP", cycle=second_id, objective="CYC-OBJ-1",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert created.profile == "OUT-WORK"

    ambiguous = update_frontmatter(
        "BLP-001", priority="high",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert ambiguous.profile == "OUT-ERROR"
    assert ambiguous.fields.get("code") == "AMBIGUOUS_BLUEPRINT"
    assert set(ambiguous.fields.get("candidates") or []) == {
        arqux_env.cycle_id, second_id,
    }

    targeted = update_frontmatter(
        "BLP-001", priority="high", target_cycle=arqux_env.cycle_id,
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert targeted.profile == "OUT-WORK", targeted.to_text()
    assert targeted.fields.get("cycle") == arqux_env.cycle_id


def test_frontmatter_update_rejects_cycle_change_on_done_blueprint(arqux_env) -> None:
    from arqux.handlers.blueprint.lifecycle import create_blueprint
    from arqux.handlers.blueprint.manage import update_frontmatter

    second_id = _second_cycle(arqux_env)
    created = create_blueprint(
        obj="other BLP", cycle=second_id, objective="CYC-OBJ-1",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert created.profile == "OUT-WORK"
    done_path = Path(created.fields["path"])
    _mark_status(done_path, "done")

    refused = update_frontmatter(
        created.fields["blueprint_id"],
        target_cycle=second_id,
        cycle=arqux_env.cycle_id,
        path=str(arqux_env.proj_root),
        ctx=arqux_env.gov_ctx,
    )
    assert refused.profile == "OUT-ERROR"
    assert refused.fields.get("code") == "BLUEPRINT_IMMUTABLE"
    assert f'cycle: "{second_id}"' in done_path.read_text(encoding="utf-8")
