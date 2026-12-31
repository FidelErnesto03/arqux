"""Regression for the 2026-12-11 Mesa_de_entrada_AI issues.

A full-section blueprint.update must refuse (ITEM_STATE_WOULD_BE_LOST) when it
would erase task/AC/precondition state or annotation notes unless force=true;
cross-agent edits while in_progress are flagged as a CROSS_AGENT_EDIT warning;
expected_hash rejects a stale write; and item-level ops (blueprint.task/ac
op=..., §3 precondition ops on blueprint.update) edit one item without
touching any other.

BLP-013: precondition needles resolve exact-unique or fail with AMBIGUOUS_ITEM
(candidates, no write) and only checkbox lines are candidates.
BLP-014: blueprint.ac op=add writes in the format §12 already uses (table or
checkbox) and refuses a mixed section.
BLP-015: blueprint.task/ac op=add validate the id shape before writing.
"""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.blueprint._helpers import (
    _AC_CHECKBOX_STATE_RE,
    _AC_ID_RE,
    _TASK_STATE_RE,
    _find_ac,
    _section,
    section_conformance,
)
from arqux.handlers.blueprint._read import read_blueprint
from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint
from arqux.handlers.blueprint.manage import task_blueprint, update_blueprint
from arqux.handlers.blueprint.review import _ac_state_from_line, ac_blueprint


def _bp_file(env) -> Path:
    return (
        env.proj_root / ".arqux" / "cycles" / env.cycle_id
        / "blueprints" / f"{env.bp_id}.md"
    )


def _prepare(env) -> None:
    bp_file = _bp_file(env)
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders

    for marker in _pending_placeholders(bp_file, env.proj_root):
        text = bp_file.read_text(encoding="utf-8")
        bp_file.write_text(text.replace(marker, "filled"), encoding="utf-8")
    from ._blueprint_gates import satisfy_quality_gates

    satisfy_quality_gates(env.proj_root, env.bp_id)
    out = ready_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    assert out.profile == "OUT-WORK", out
    out = claim_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    assert out.profile == "OUT-WORK", out


def _body(env) -> str:
    return _bp_file(env).read_text(encoding="utf-8").split("---", 2)[2]


def _text(env) -> str:
    return _bp_file(env).read_text(encoding="utf-8")


def _set_section(env, number: str, content: str) -> None:
    out = update_blueprint(
        env.bp_id, section=number, content=content,
        path=str(env.proj_root), ctx=env.gov_ctx,
    )
    assert out.profile == "OUT-WORK", out


class TestSectionStateGuard:
    def test_rewrite_erasing_task_state_is_refused(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out

        content = (
            "## §14: Tareas\n\n"
            "- [ ] **T-1.1:** Título cambiado\n"
            "- [ ] **T-1.2:** _Título — Descripción (depende de T-1.1)_\n"
            "- [ ] **T-2.1:** _Título — Descripción_"
        )
        refused = update_blueprint(
            arqux_env.bp_id, section="14", content=content,
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert refused.profile == "OUT-ERROR", refused
        assert refused.fields["code"] == "ITEM_STATE_WOULD_BE_LOST"
        assert refused.fields["lost"]
        # Disk untouched: the claim and its note still there.
        assert "- [~] **T-1.1" in _body(arqux_env)

        forced = update_blueprint(
            arqux_env.bp_id, section="14", content=content, force=True,
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert forced.profile == "OUT-WORK", forced
        assert forced.fields.get("forced_state_loss")

    def test_rewrite_that_preserves_state_is_allowed(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out

        old_section = _section(_body(arqux_env), 14)
        content = "\n".join(
            ln for ln in old_section.splitlines()
            if not ln.strip().startswith("<!--")
        )
        kept = update_blueprint(
            arqux_env.bp_id, section="14", content=content,
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert kept.profile == "OUT-WORK", kept
        assert "- [~] **T-1.1" in _body(arqux_env)

    def test_cross_agent_edit_is_flagged(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = update_blueprint(
            arqux_env.bp_id, note="nota cruzada", force=True,
            path=str(arqux_env.proj_root), ctx=arqux_env.exec_ctx,
        )
        assert out.profile == "OUT-WORK", out
        assert out.fields.get("cross_agent_edit") is True
        assert any("CROSS_AGENT_EDIT" in w for w in (out.fields.get("warnings") or []))

        warned = update_blueprint(
            arqux_env.bp_id, note="nota 2",
            path=str(arqux_env.proj_root), ctx=arqux_env.exec_ctx,
        )
        assert warned.profile == "OUT-WORK", warned
        assert any("CROSS_AGENT_EDIT" in w for w in (warned.fields.get("warnings") or []))


class TestRevisionToken:
    def test_expected_hash_rejects_stale_write(self, arqux_env) -> None:
        read = read_blueprint(
            arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        hash_before = read.fields["body_hash"]
        assert read.fields["section_hashes"]

        ok = update_blueprint(
            arqux_env.bp_id, note="n1",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
            expected_hash=hash_before,
        )
        assert ok.profile == "OUT-WORK", ok

        stale = update_blueprint(
            arqux_env.bp_id, note="n2",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
            expected_hash=hash_before,
        )
        assert stale.profile == "OUT-ERROR", stale
        assert stale.fields["code"] == "STALE_SECTION"


class TestTaskItemOps:
    def test_add_edit_remove_single_task(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        before = _body(arqux_env)

        add = task_blueprint(arqux_env.bp_id, "T-9.9", path=p, ctx=ctx,
                             op="add", title="Nueva tarea")
        assert add.profile == "OUT-WORK", add
        body = _body(arqux_env)
        assert "- [ ] **T-9.9:** Nueva tarea" in body
        assert "- [ ] **T-1.1:**" in body and body.count("T-1.1") == before.count("T-1.1")

        edit = task_blueprint(arqux_env.bp_id, "T-9.9", path=p, ctx=ctx,
                              op="edit", title="Tarea renombrada")
        assert edit.profile == "OUT-WORK", edit
        body = _body(arqux_env)
        assert "- [ ] **T-9.9:** Tarea renombrada" in body
        assert "- [ ] **T-1.1:**" in body

        remove = task_blueprint(arqux_env.bp_id, "T-9.9", path=p, ctx=ctx,
                                op="remove")
        assert remove.profile == "OUT-WORK", remove
        assert "T-9.9" not in _body(arqux_env)
        assert "- [ ] **T-1.1:**" in _body(arqux_env)

    def test_remove_claimed_task_is_refused(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out
        removed = task_blueprint(
            arqux_env.bp_id, "T-1.1", path=str(arqux_env.proj_root),
            ctx=arqux_env.gov_ctx, op="remove",
        )
        assert removed.profile == "OUT-ERROR", removed
        assert removed.fields["code"] == "ITEM_STATE_WOULD_BE_LOST"


class TestAcItemOps:
    def test_add_edit_remove_single_ac(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        before = _body(arqux_env)

        add = ac_blueprint(arqux_env.bp_id, "AC-99", path=p, ctx=ctx,
                           op="add", title="Criterio nuevo")
        assert add.profile == "OUT-WORK", add
        body = _body(arqux_env)
        assert "- [ ] **AC-99:** Criterio nuevo" in body
        assert body.count("CA-01") == before.count("CA-01")

        edit = ac_blueprint(arqux_env.bp_id, "CA-01", path=p, ctx=ctx,
                            op="edit", title="Criterio editado")
        assert edit.profile == "OUT-WORK", edit
        body = _body(arqux_env)
        assert "**CA-01:** Criterio editado" in body
        assert "**CA-02:**" in body

        remove = ac_blueprint(arqux_env.bp_id, "AC-99", path=p, ctx=ctx,
                              op="remove")
        assert remove.profile == "OUT-WORK", remove
        assert "AC-99" not in _body(arqux_env)
        assert "**CA-01:**" in _body(arqux_env)


class TestPreconditionOps:
    def test_add_check_edit_uncheck_remove_single_precondition(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx

        add = update_blueprint(arqux_env.bp_id, op="add", title="Servicio arriba",
                               path=p, ctx=ctx)
        assert add.profile == "OUT-WORK", add
        assert "- [ ] Servicio arriba" in _body(arqux_env)

        check = update_blueprint(arqux_env.bp_id, op="check",
                                 item_id="Servicio arriba", path=p, ctx=ctx)
        assert check.profile == "OUT-WORK", check
        assert "- [x] Servicio arriba" in _body(arqux_env)

        edit = update_blueprint(arqux_env.bp_id, op="edit",
                                item_id="Servicio arriba",
                                title="Servicio disponible", path=p, ctx=ctx)
        assert edit.profile == "OUT-WORK", edit
        assert "- [x] Servicio disponible" in _body(arqux_env)

        uncheck = update_blueprint(arqux_env.bp_id, op="uncheck",
                                   item_id="Servicio disponible", path=p, ctx=ctx)
        assert uncheck.profile == "OUT-WORK", uncheck
        assert "- [ ] Servicio disponible" in _body(arqux_env)

        remove = update_blueprint(arqux_env.bp_id, op="remove",
                                  item_id="Servicio disponible", path=p, ctx=ctx)
        assert remove.profile == "OUT-WORK", remove
        assert "Servicio disponible" not in _body(arqux_env)
        # Untouched items survive.
        assert "Precondición 1" in _body(arqux_env)

    def test_remove_checked_precondition_requires_force(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        update_blueprint(arqux_env.bp_id, op="add", title="PC dura", path=p, ctx=ctx)
        update_blueprint(arqux_env.bp_id, op="check", item_id="PC dura", path=p, ctx=ctx)

        refused = update_blueprint(arqux_env.bp_id, op="remove", item_id="PC dura",
                                   path=p, ctx=ctx)
        assert refused.profile == "OUT-ERROR", refused
        assert refused.fields["code"] == "ITEM_STATE_WOULD_BE_LOST"

        forced = update_blueprint(arqux_env.bp_id, op="remove", item_id="PC dura",
                                  path=p, ctx=ctx, force=True)
        assert forced.profile == "OUT-WORK", forced
        assert "PC dura" not in _body(arqux_env)


class TestSectionStateLossCoverage:
    def test_rewrite_erasing_ac_state_is_refused(self, arqux_env) -> None:
        _prepare(arqux_env)
        p = str(arqux_env.proj_root)
        verified = ac_blueprint(arqux_env.bp_id, "CA-01", "verified",
                                evidence="criterio verificado", path=p,
                                ctx=arqux_env.gov_ctx)
        assert verified.profile == "OUT-WORK", verified
        content = "## §12: Criterios de Aceptación\n\n- [ ] **CA-01:** cambiado"
        refused = update_blueprint(arqux_env.bp_id, section="12", content=content,
                                   path=p, ctx=arqux_env.gov_ctx)
        assert refused.profile == "OUT-ERROR", refused
        assert refused.fields["code"] == "ITEM_STATE_WOULD_BE_LOST"
        assert any(l.get("kind") == "ac_state" for l in refused.fields["lost"])

    def test_rewrite_erasing_checked_precondition_is_refused(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        assert update_blueprint(arqux_env.bp_id, op="add", title="PC verificada",
                                path=p, ctx=ctx).profile == "OUT-WORK"
        assert update_blueprint(arqux_env.bp_id, op="check",
                                item_id="PC verificada", path=p, ctx=ctx).profile == "OUT-WORK"
        old_section = _section(_body(arqux_env), 3)
        content = "\n".join(
            ln for ln in old_section.splitlines()
            if not ln.strip().startswith("<!--") and "PC verificada" not in ln
        )
        refused = update_blueprint(arqux_env.bp_id, section="3", content=content,
                                   path=p, ctx=ctx)
        assert refused.profile == "OUT-ERROR", refused
        assert refused.fields["code"] == "ITEM_STATE_WOULD_BE_LOST"
        assert any(l.get("kind") == "precondition" for l in refused.fields["lost"])


class TestCrossAgentItemOps:
    def test_task_op_by_non_executor_warns_cross_agent(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = task_blueprint(arqux_env.bp_id, "T-9.8", path=str(arqux_env.proj_root),
                             ctx=arqux_env.exec_ctx, op="add", title="Nueva tarea")
        assert out.profile == "OUT-WORK", out
        assert out.fields.get("cross_agent_edit") is True
        assert any("CROSS_AGENT_EDIT" in w
                   for w in (out.fields.get("warnings") or []))

    def test_ac_op_by_non_executor_warns_cross_agent(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = ac_blueprint(arqux_env.bp_id, "AC-98", path=str(arqux_env.proj_root),
                           ctx=arqux_env.exec_ctx, op="add", title="Criterio nuevo")
        assert out.profile == "OUT-WORK", out
        assert out.fields.get("cross_agent_edit") is True
        assert any("CROSS_AGENT_EDIT" in w
                   for w in (out.fields.get("warnings") or []))


class TestUpdateHardening:
    def test_section_and_op_together_are_supported(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = update_blueprint(
            arqux_env.bp_id, section="3", op="add", title="PC nueva",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out
        assert "PC nueva" in _section(_body(arqux_env), 3)

    def test_state_guard_reads_marker_content_with_noncanonical_header(
        self, arqux_env
    ) -> None:
        _prepare(arqux_env)
        first = update_blueprint(
            arqux_env.bp_id, section="3",
            content="## §3: Precondiciones\n\n- [x] PC X\n",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx, force=True,
        )
        assert first.profile == "OUT-WORK", first
        bp_file = _bp_file(arqux_env)
        text = bp_file.read_text(encoding="utf-8")
        bp_file.write_text(
            text.replace("## §3: Precondiciones", "## §3 — Precondiciones"),
            encoding="utf-8",
        )
        out = update_blueprint(
            arqux_env.bp_id, section="3", content="- [ ] otra\n",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "ITEM_STATE_WOULD_BE_LOST"

    def test_item_title_with_section_or_marker_is_rejected(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = update_blueprint(
            arqux_env.bp_id, op="add", title="PC\n## §18: Contrato de Calidad",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "INVALID_ARGS"
        out_task = task_blueprint(
            arqux_env.bp_id, "T-9.9", op="add",
            title="tarea\n## §18: Contrato de Calidad",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out_task.profile == "OUT-ERROR", out_task
        assert out_task.fields["code"] == "INVALID_ARGS"
        out_ac = ac_blueprint(
            arqux_env.bp_id, "AC-99", op="add",
            title="criterio\n## §18: Contrato de Calidad",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out_ac.profile == "OUT-ERROR", out_ac
        assert out_ac.fields["code"] == "INVALID_ARGS"

    def test_expected_hash_of_a_different_section_is_rejected(self, arqux_env) -> None:
        read = read_blueprint(
            arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        hashes = read.fields["section_hashes"]
        other_key = next(k for k in hashes if k != "3")
        out = update_blueprint(
            arqux_env.bp_id, section="3",
            content="## §3: Precondiciones\n\n- [ ] otra\n",
            expected_hash=hashes[other_key],
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "STALE_SECTION"


# ---------------------------------------------------------------------------
# BLP-013: precondition matcher fails closed on ambiguous needles
# ---------------------------------------------------------------------------


class TestPreconditionAmbiguity:
    _SHARED = (
        "## §3: Precondiciones\n\n"
        "- [ ] Servicio arriba\n"
        "- [ ] Servicio de base arriba"
    )

    def test_ambiguous_needle_rejected_for_every_op(self, arqux_env) -> None:
        _set_section(arqux_env, "3", self._SHARED)
        before = _text(arqux_env)
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        calls = (
            {"op": "check", "item_id": "Servicio"},
            {"op": "uncheck", "item_id": "Servicio"},
            {"op": "edit", "item_id": "Servicio", "title": "Servicio nuevo"},
            {"op": "remove", "item_id": "Servicio"},
        )
        for kwargs in calls:
            out = update_blueprint(arqux_env.bp_id, path=p, ctx=ctx, **kwargs)
            assert out.profile == "OUT-ERROR", out
            assert out.fields["code"] == "AMBIGUOUS_ITEM", out.fields
            candidates = out.fields["candidates"]
            assert [c["text"] for c in candidates] == [
                "Servicio arriba", "Servicio de base arriba",
            ]
            assert out.fields["missing_step"] == "item_id"
            assert out.fields["next_command"].startswith(
                f"blueprint.update(bp_id='{arqux_env.bp_id}', "
            )
            assert "item_id='Servicio arriba'" in out.fields["next_command"]
            assert _text(arqux_env) == before

    def test_duplicate_exact_preconditions_are_ambiguous(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        _set_section(arqux_env, "3", "## §3: Precondiciones\n\n- [ ] PC gemela")
        added = update_blueprint(arqux_env.bp_id, op="add", title="PC gemela",
                                 path=p, ctx=ctx)
        assert added.profile == "OUT-WORK", added
        before = _text(arqux_env)
        out = update_blueprint(arqux_env.bp_id, op="check", item_id="PC gemela",
                               path=p, ctx=ctx)
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "AMBIGUOUS_ITEM"
        assert [c["text"] for c in out.fields["candidates"]] == [
            "PC gemela", "PC gemela",
        ]
        assert _text(arqux_env) == before

    def test_unique_exact_match_wins_over_substring(self, arqux_env) -> None:
        _set_section(
            arqux_env, "3",
            "## §3: Precondiciones\n\n- [ ] PC uno\n- [ ] PC uno extendida",
        )
        out = update_blueprint(
            arqux_env.bp_id, op="check", item_id="PC uno",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out
        body = _body(arqux_env)
        assert "- [x] PC uno\n" in body
        assert "- [ ] PC uno extendida" in body

    def test_missing_needle_is_not_found(self, arqux_env) -> None:
        _set_section(arqux_env, "3", self._SHARED)
        before = _text(arqux_env)
        out = update_blueprint(
            arqux_env.bp_id, op="check", item_id="inexistente",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "NOT_FOUND"
        assert _text(arqux_env) == before

    def test_needle_only_in_prose_does_not_match(self, arqux_env) -> None:
        _set_section(
            arqux_env, "3",
            "## §3: Precondiciones\n\n"
            "Verificar el servicio de base antes de empezar.\n\n"
            "- [ ] PC distinta",
        )
        before = _text(arqux_env)
        out = update_blueprint(
            arqux_env.bp_id, op="check", item_id="Verificar el servicio de base",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "NOT_FOUND"
        assert _text(arqux_env) == before


# ---------------------------------------------------------------------------
# BLP-014: blueprint.ac op=add respects the §12 format (table or checkbox)
# ---------------------------------------------------------------------------

_LEGACY_TABLE_12 = (
    "## §12: Criterios de Aceptación\n\n"
    "| AC | Descripcion | Verificacion | Estado |\n"
    "|---|---|---|---|\n"
    "| AC-01 | Primer criterio | query | pending |\n"
    "| AC-02 | Segundo criterio | query | pending |"
)


class TestAcSectionFormat:
    def test_add_ac_appends_table_row_in_legacy_table(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        _set_section(arqux_env, "12", _LEGACY_TABLE_12)
        out = ac_blueprint(
            arqux_env.bp_id, "AC-99", path=p, ctx=ctx,
            op="add", title="Criterio nuevo",
        )
        assert out.profile == "OUT-WORK", out
        body = _body(arqux_env)
        assert "| AC-99 | Criterio nuevo |  | pending |" in body
        assert body.index("| AC-02 |") < body.index("| AC-99 |")
        # Header, separator and the pre-existing rows are untouched.
        assert "| AC | Descripcion | Verificacion | Estado |" in body
        assert "|---|---|---|---|" in body
        assert "| AC-01 | Primer criterio | query | pending |" in body
        assert "| AC-02 | Segundo criterio | query | pending |" in body
        # The new row is a valid table AC: AC-ID first, >=3 cells, pending state.
        found = _find_ac(body, "AC-99")
        assert found is not None and found[1] == "table"
        row = found[0]
        assert len(row.strip().strip("|").split("|")) >= 3
        assert _ac_state_from_line(row, "table") == "pending"
        assert _AC_ID_RE.search(_section(body, 12))

    def test_add_ac_table_respects_three_column_shape(self, arqux_env) -> None:
        _set_section(
            arqux_env, "12",
            "## §12: Criterios de Aceptación\n\n"
            "| AC | Criterio | Estado |\n"
            "|---|---|---|\n"
            "| AC-01 | Primero | pending |",
        )
        out = ac_blueprint(
            arqux_env.bp_id, "AC-77",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
            op="add", title="Nuevo",
        )
        assert out.profile == "OUT-WORK", out
        body = _body(arqux_env)
        assert "| AC-77 | Nuevo | pending |" in body
        found = _find_ac(body, "AC-77")
        assert found is not None and found[1] == "table"

    def test_add_ac_checkbox_section_is_unchanged(self, arqux_env) -> None:
        _set_section(
            arqux_env, "12",
            "## §12: Criterios de Aceptación\n\n- [ ] **CA-01:** Criterio uno",
        )
        out = ac_blueprint(
            arqux_env.bp_id, "AC-98",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
            op="add", title="Criterio nuevo",
        )
        assert out.profile == "OUT-WORK", out
        body = _body(arqux_env)
        assert "- [ ] **AC-98:** Criterio nuevo" in body
        found = _find_ac(body, "AC-98")
        assert found is not None and found[1] == "checkbox"
        assert "**CA-01:** Criterio uno" in body

    def test_edit_and_remove_table_rows_preserve_table(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        _set_section(arqux_env, "12", _LEGACY_TABLE_12)
        edit = ac_blueprint(
            arqux_env.bp_id, "AC-01", path=p, ctx=ctx,
            op="edit", title="Primer criterio editado",
        )
        assert edit.profile == "OUT-WORK", edit
        body = _body(arqux_env)
        assert "| AC-01 | Primer criterio editado | query | pending |" in body
        assert "| AC-02 | Segundo criterio | query | pending |" in body
        assert "| AC | Descripcion | Verificacion | Estado |" in body
        assert "|---|---|---|---|" in body
        remove = ac_blueprint(arqux_env.bp_id, "AC-02", path=p, ctx=ctx, op="remove")
        assert remove.profile == "OUT-WORK", remove
        body = _body(arqux_env)
        assert "AC-02" not in body
        assert "| AC-01 | Primer criterio editado | query | pending |" in body
        assert "| AC | Descripcion | Verificacion | Estado |" in body
        assert "|---|---|---|---|" in body

    def test_mixed_section_12_is_rejected_without_write(self, arqux_env) -> None:
        _set_section(
            arqux_env, "12",
            "## §12: Criterios de Aceptación\n\n"
            "- [ ] **AC-01:** Criterio checkbox\n"
            "| AC-02 | Criterio tabla | query | pending |",
        )
        before = _text(arqux_env)
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        add = ac_blueprint(
            arqux_env.bp_id, "AC-03", path=p, ctx=ctx, op="add", title="Nuevo",
        )
        assert add.profile == "OUT-ERROR", add
        assert add.fields["code"] == "INVALID_STATE"
        assert add.fields["reason"] == "mixed_section_12_format"
        assert add.fields["hint"]
        edit = ac_blueprint(
            arqux_env.bp_id, "AC-01", path=p, ctx=ctx, op="edit", title="Cambiado",
        )
        assert edit.profile == "OUT-ERROR", edit
        assert edit.fields["code"] == "INVALID_STATE"
        remove = ac_blueprint(arqux_env.bp_id, "AC-02", path=p, ctx=ctx, op="remove")
        assert remove.profile == "OUT-ERROR", remove
        assert remove.fields["code"] == "INVALID_STATE"
        assert _text(arqux_env) == before


# ---------------------------------------------------------------------------
# BLP-015: task_id/ac_id shape validation at op=add
# ---------------------------------------------------------------------------


class TestItemIdShapeValidation:
    def test_task_add_accepts_dotless_and_dotted_ids(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        for task_id in ("T-1", "T-3.1", "T-9.9"):
            out = task_blueprint(
                arqux_env.bp_id, task_id, path=p, ctx=ctx,
                op="add", title=f"tarea {task_id}",
            )
            assert out.profile == "OUT-WORK", out
        body = _body(arqux_env)
        for task_id in ("T-1", "T-3.1", "T-9.9"):
            assert f"- [ ] **{task_id}:** tarea {task_id}" in body
        tracked = {m.group("task_id") for m in _TASK_STATE_RE.finditer(body)}
        assert {"T-1", "T-3.1", "T-9.9"} <= tracked
        # edit/remove only look up the existing id (no re-validation gate).
        edit = task_blueprint(
            arqux_env.bp_id, "T-9.9", path=p, ctx=ctx, op="edit", title="renombrada",
        )
        assert edit.profile == "OUT-WORK", edit
        assert "- [ ] **T-9.9:** renombrada" in _body(arqux_env)
        remove = task_blueprint(arqux_env.bp_id, "T-9.9", path=p, ctx=ctx, op="remove")
        assert remove.profile == "OUT-WORK", remove
        assert "T-9.9" not in _body(arqux_env)

    def test_task_add_rejects_invalid_ids(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        before = _text(arqux_env)
        for bad in ("TAREA-X", "T-1.1.1", "t-1.1"):
            out = task_blueprint(
                arqux_env.bp_id, bad, path=p, ctx=ctx, op="add", title="tarea",
            )
            assert out.profile == "OUT-ERROR", out
            assert out.fields["code"] == "INVALID_ARGS"
            assert out.fields["field"] == "task_id"
            assert out.fields["expected"] and out.fields["example"]
            assert _text(arqux_env) == before

    def test_ac_add_accepts_ac_and_ca_ids(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        for ac_id in ("AC-07", "CA-07", "AC-98"):
            out = ac_blueprint(
                arqux_env.bp_id, ac_id, path=p, ctx=ctx,
                op="add", title=f"criterio {ac_id}",
            )
            assert out.profile == "OUT-WORK", out
        body = _body(arqux_env)
        assert "- [ ] **AC-07:** criterio AC-07" in body
        assert "- [ ] **CA-07:** criterio CA-07" in body
        assert "- [ ] **AC-98:** criterio AC-98" in body
        tracked = {m.group("ac_id") for m in _AC_CHECKBOX_STATE_RE.finditer(body)}
        assert {"AC-07", "CA-07", "AC-98"} <= tracked
        assert not any(
            p.startswith("§12") for p in section_conformance(body)
        )
        # edit/remove keep their lookup-only behavior.
        edit = ac_blueprint(
            arqux_env.bp_id, "AC-98", path=p, ctx=ctx, op="edit", title="editado",
        )
        assert edit.profile == "OUT-WORK", edit
        assert "**AC-98:** editado" in _body(arqux_env)
        remove = ac_blueprint(arqux_env.bp_id, "AC-98", path=p, ctx=ctx, op="remove")
        assert remove.profile == "OUT-WORK", remove
        assert "AC-98" not in _body(arqux_env)

    def test_ac_add_rejects_invalid_ids(self, arqux_env) -> None:
        p = str(arqux_env.proj_root)
        ctx = arqux_env.gov_ctx
        before = _text(arqux_env)
        for bad in ("criterio-suelto", "AC", "ac-1"):
            out = ac_blueprint(
                arqux_env.bp_id, bad, path=p, ctx=ctx, op="add", title="criterio",
            )
            assert out.profile == "OUT-ERROR", out
            assert out.fields["code"] == "INVALID_ARGS", out.fields
            assert out.fields["field"] == "ac_id"
            assert out.fields["expected"] and out.fields["example"]
            assert _text(arqux_env) == before
