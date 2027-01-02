"""Tests for handler.how_to (BLP-012) — intent-based usage guides."""

from __future__ import annotations

import pytest

from arqux.handlers.handler import _load_guides, how_to

_TOPICS = {
    "sesion_boot", "cambiar_identidad", "ciclo_blueprint",
    "tarea_blueprint_checkbox", "reanudar_blueprint",
    "evidencia_pulse", "editar_skill_local",
    "checkpoint_wrk", "cerrar_sesion", "registro_tiempo", "respaldos",
    "loops_autonomos", "leer_evidencia", "lecciones", "ciclo_skill",
    "pausa_reanudacion", "recuperar_blueprint", "buscar_corpus",
    "registrar_issue", "sincronizar", "pares_handlers", "indicadores",
    "credenciales_vault", "blueprint_lifecycle",
    "que_es_arqux", "primer_proyecto", "what_is_arqux", "first_project",
    "sesion_compartida", "run_lease", "room_canal", "coordinacion_ui",
    "runtime_frescura", "plantillas", "criterio", "perfil_usuario",
    "configuracion",
}


# ---------------------------------------------------------------------------
# Corpus sanity (AC-05)
# ---------------------------------------------------------------------------


def test_corpus_loads_all_guides() -> None:
    guides = _load_guides()
    topics = {g["topic"] for g in guides}
    assert topics == _TOPICS


def test_guides_have_steps_example_handlers() -> None:
    for g in _load_guides():
        assert g.get("steps"), g["topic"]
        assert g.get("example"), g["topic"]
        assert g.get("handlers"), g["topic"]


# ---------------------------------------------------------------------------
# AC-03 — intent guides with usable handler references
# ---------------------------------------------------------------------------


def test_identity_intent_returns_identity_switch_guide() -> None:
    out = how_to("cambiar de identidad")
    assert out.profile == "OUT-WORK"
    assert out.fields["topic"] == "cambiar_identidad"
    assert "identity.switch" in out.fields["guide"]
    assert "identity.switch" in out.fields["example"]


def test_alias_matches() -> None:
    assert how_to("blueprint").fields.get("topic") == "ciclo_blueprint"
    assert how_to("checkpoint").fields.get("topic") == "checkpoint_wrk"
    assert how_to("editar skill").fields.get("topic") == "editar_skill_local"
    assert how_to("plantillas").fields.get("topic") == "plantillas"
    assert how_to("template").fields.get("topic") == "plantillas"


# ---------------------------------------------------------------------------
# AC-04 — no-match is actionable
# ---------------------------------------------------------------------------


def test_no_match_lists_topics_and_hints() -> None:
    out = how_to("desplegar a PyPI")
    assert out.profile == "OUT-ERROR"
    assert out.fields.get("code") == "GUIDE_NOT_FOUND"
    assert set(out.fields.get("available_topics", [])) == _TOPICS
    assert "handler.list" in out.fields.get("hint", "")


def test_missing_intent_returns_self_describing_help() -> None:
    """No intent → topic list + usage (self-describing help, not an error)."""
    out = how_to()
    assert out.profile == "OUT-WORK"
    assert set(out.fields.get("available_topics", [])) == _TOPICS
    assert "handler.how_to(intent=" in out.fields.get("usage", "")
    assert "handler.list" in out.fields.get("hint", "")


def test_missing_intent_via_empty_string_is_self_describing() -> None:
    out = how_to("")
    assert out.profile == "OUT-WORK"
    assert set(out.fields.get("available_topics", [])) == _TOPICS


# ---------------------------------------------------------------------------
# AC-07 — content CORTEX override
# ---------------------------------------------------------------------------


def test_content_cortex_overrides_intent() -> None:
    out = how_to(content='intent:"cambiar de identidad"')
    assert out.fields.get("topic") == "cambiar_identidad"


def test_how_to_name_returns_schema_description_and_tier() -> None:
    from arqux.handlers.handler import _tier_of

    out = how_to(name="evidence.record")
    assert out.profile == "OUT-WORK"
    assert out.fields["handler"] == "evidence.record"
    assert out.fields["name"] == "evidence.record"
    assert out.fields["description"]
    assert isinstance(out.fields["input_schema"], dict)
    assert "properties" in out.fields["input_schema"]
    assert out.fields["tier"] == _tier_of("evidence.record")
    assert out.fields["read_only"] is True
    # MCP-safe underscore spelling resolves to the same handler.
    assert how_to(name="evidence_record").fields["handler"] == "evidence.record"
    # Synonym param `handler` resolves too.
    assert how_to(handler="evidence.record").fields["handler"] == "evidence.record"


def test_how_to_topic_alias_and_precedence_conflicts() -> None:
    out = how_to(topic="cambiar de identidad")
    assert out.fields.get("topic") == "cambiar_identidad"

    conflict_topic = how_to(intent="blueprint", topic="checkpoint")
    assert conflict_topic.profile == "OUT-ERROR"
    assert conflict_topic.fields["code"] == "INVALID_ARGS"

    conflict_mode = how_to(name="evidence.record", intent="blueprint")
    assert conflict_mode.profile == "OUT-ERROR"
    assert conflict_mode.fields["code"] == "INVALID_ARGS"

    conflict_names = how_to(name="evidence.record", handler="task.list")
    assert conflict_names.profile == "OUT-ERROR"
    assert conflict_names.fields["code"] == "INVALID_ARGS"


def test_how_to_name_in_content_and_unknown_suggestions() -> None:
    from arqux.handlers import REGISTRY

    out = how_to(content='name:"evidence.record"')
    assert out.profile == "OUT-WORK"
    assert out.fields["handler"] == "evidence.record"

    missing = how_to(name="evidence.recrd")
    assert missing.profile == "OUT-ERROR"
    assert missing.fields["code"] == "NOT_FOUND"
    assert "evidence.record" in missing.fields.get("suggestions", [])
    assert missing.fields["total_handlers"] == len(REGISTRY)
    assert "handler.how_to(name=" in missing.fields["hint"]


def test_machinery_gdes_expose_cross_order_and_claim_precondition() -> None:
    guides = {g["topic"]: g for g in _load_guides()}
    shared = guides["sesion_compartida"]["steps"]
    assert "armado" not in shared  # guard against accidental placeholder edits
    assert "assignment.create" in shared and "assignment.accept" in shared
    assert "run.create" in shared and "run.activate" in shared
    assert "ASN_NOT_OPEN" in shared

    lease = guides["run_lease"]["steps"]
    assert "assignment.create->assignment.accept" in lease
    assert "ASN_NOT_OPEN" in lease and "sin assignment_id" in lease

    bp_steps = guides["ciclo_blueprint"]["steps"]
    assert "blueprint.claim" in bp_steps and "blueprint.task" in bp_steps
    assert "INVALID_STATE" in bp_steps and "claimed" in bp_steps
    assert "blueprint.claim" in guides["ciclo_blueprint"]["example"]

    # handlers lists stay stable (published map does not drift)
    assert "assignment.accept" in guides["sesion_compartida"]["handlers"]
    assert "run.activate" in guides["run_lease"]["handlers"]
    assert "blueprint.task" in guides["ciclo_blueprint"]["handlers"]


def test_how_to_resolves_mcp_safe_names_with_underscores_in_dotted_name() -> None:
    for safe, dotted in (
        ("room_set_mode", "room.set_mode"),
        ("handler_how_to", "handler.how_to"),
        ("cortex_restore_backup", "cortex.restore_backup"),
    ):
        out = how_to(name=safe)
        assert out.profile == "OUT-WORK", out.to_text()
        assert out.fields["handler"] == dotted


# ---------------------------------------------------------------------------
# BLP-009 — handler.how_to is NANO/LITE so error hints stay actionable
# ---------------------------------------------------------------------------


def test_how_to_is_nano_and_listed_in_nano_and_lite() -> None:
    from arqux.handlers.handler import (
        LITE_HANDLERS,
        NANO_HANDLERS,
        _tier_of,
        list_handlers,
    )
    from arqux.permissions import (
        CONDITIONAL_MUTATING,
        GOVERNOR_ONLY,
        MUTATING_HANDLERS,
    )

    assert _tier_of("handler.how_to") == "NANO"
    assert "handler.how_to" in NANO_HANDLERS
    assert "handler.how_to" in LITE_HANDLERS
    # Still read-only: never classified as mutating or governor-only.
    assert "handler.how_to" not in MUTATING_HANDLERS
    assert "handler.how_to" not in GOVERNOR_ONLY
    assert "handler.how_to" not in CONDITIONAL_MUTATING

    for tier in ("NANO", "LITE"):
        out = list_handlers(tier, limit=500)
        names = {
            entry["name"] if isinstance(entry, dict) else entry
            for block in out.values()
            if isinstance(block, dict)
            for entry in block.get("handlers", [])
        }
        assert "handler.how_to" in names, tier

    schema = how_to(name="handler.how_to")
    assert schema.profile == "OUT-WORK"
    assert schema.fields["tier"] == "NANO"
    assert "properties" in schema.fields["input_schema"]


@pytest.mark.asyncio()
async def test_invalid_args_hint_is_invocable_from_nano_lite() -> None:
    """The INVALID_ARGS hint emitted by call_tool resolves at the smallest tier."""
    pytest.importorskip("mcp")
    import re

    from mcp.types import CallToolRequest, CallToolRequestParams

    from arqux.server import build_server

    server = build_server()
    call_tool = server.request_handlers[CallToolRequest]
    request = CallToolRequest(
        method="tools/call",
        params=CallToolRequestParams(
            name="handler_list",
            arguments={"tier": "BOGUS"},
        ),
    )
    result = await call_tool(request)
    content = getattr(result, "content", None)
    if content is None and hasattr(result, "root"):
        content = result.root.content
    text = content[0].text
    assert "INVALID_ARGS" in text
    match = re.search(r"hint=(handler\.how_to\(name='handler\.list'\))", text)
    assert match, text

    # The hinted call resolves to a real schema from the NANO/LITE surface.
    out = how_to(name="handler.list")
    assert out.profile == "OUT-WORK"
    assert out.fields["tier"] == "NANO"
    assert "properties" in out.fields["input_schema"]
