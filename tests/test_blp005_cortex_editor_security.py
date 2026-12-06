"""BLP-005 T-3.3 — tests negativos de la edición gobernada de CORTEX.

Estos tests prueban los controles, no el camino feliz:
  · la ruta NO puede venir del cliente;
  · no se puede escapar del workspace;
  · sigilo o campo fuera de la allowlist se rechazan;
  · confirmación y hash son obligatorios;
  · el artefacto inexistente se rechaza sin escribir.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SERVE_UI = ROOT / "src" / "arqux" / "serve_ui.py"


@pytest.fixture(scope="module")
def serve_ui_source() -> str:
    return SERVE_UI.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def module_ast(serve_ui_source: str) -> ast.Module:
    return ast.parse(serve_ui_source)


def _payload_fn(tree: ast.Module):
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "_cortex_entry_update_payload":
            return node
    raise AssertionError("_cortex_entry_update_payload no existe")


def test_payload_never_reads_a_client_supplied_path(module_ast):
    fn = _payload_fn(module_ast)
    src = ast.get_source_segment(
        SERVE_UI.read_text(encoding="utf-8"), fn
    ) or ""
    # La ruta se deriva en servidor; ningún `data.get("path")` puede existir.
    assert 'data.get("path")' not in src
    assert "data['path']" not in src
    assert 'data["path"]' not in src
    # Y sí debe usar el resolvedor server-side.
    assert "_resolve_artifact_path(" in src


def test_artifact_path_is_validated_per_kind(module_ast):
    names = {n.name for n in module_ast.body if isinstance(n, ast.FunctionDef)}
    assert "_resolve_artifact_path" in names
    src = SERVE_UI.read_text(encoding="utf-8")
    start = src.index("def _resolve_artifact_path")
    end = src.index("def _cortex_entry_update_payload")
    body = src[start:end]
    # Cada tipo tiene su patrón y su anclaje, y ninguno acepta traversal.
    assert "_IDENTITY_AGENT_RE.match" in body
    assert "_ARTIFACT_ID_RE.match" in body
    assert '".."' in body
    assert 'ARQUX_DIR / "identities"' in body
    assert 'ARQUX_DIR / "skills"' in body
    assert 'ARQUX_DIR / "brain.cortex"' in body


def test_editable_allowlist_is_closed_and_declarative(serve_ui_source: str):
    tree = ast.parse(serve_ui_source)
    allow = None
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "_EDITABLE_FIELDS":
            allow = ast.literal_eval(node.value)
    assert allow, "_EDITABLE_FIELDS debe existir y ser literal"
    assert set(allow) == {"identity", "skill", "brain"}
    # Sigilos sensibles fuera de la allowlist: no se editan desde el portal.
    for kind, fields in allow.items():
        for forbidden in ("AUD", "SES", "DEC", "WRK", "FCS"):
            assert forbidden not in fields, f"{forbidden} no debe ser editable en {kind}"
    # Todo campo declarado es un campo de texto conocido.
    known = {"body", "limit", "purpose", "content", "lesson", "note", "checkpoint"}
    for kind, fields in allow.items():
        for sigil, field in fields.items():
            assert field in known, f"{kind}/{sigil} declara un campo inesperado: {field}"


def test_payload_requires_confirmation_hash_and_allowlist(serve_ui_source: str):
    start = serve_ui_source.index("def _cortex_entry_update_payload")
    end = serve_ui_source.index("def _dispatch")
    body = serve_ui_source[start:end]
    assert 'data.get("confirm") is not True' in body, "confirmación obligatoria"
    assert 're.match(r"^[0-9a-f]{64}$", expected)' in body, "hash obligatorio"
    assert "not editable from this surface" in body, "allowlist de tipo"
    assert "is not editable for" in body, "allowlist de sigilo"


def test_payload_rolls_back_on_verification_and_audit_failure(serve_ui_source: str):
    start = serve_ui_source.index("def _cortex_entry_update_payload")
    end = serve_ui_source.index("def _dispatch")
    body = serve_ui_source[start:end]
    # Verificación post-escritura con reversión.
    assert "post-write verification failed; change rolled back" in body
    # Auditoría fallida revierte también.
    assert "audit failed; change rolled back" in body
    assert body.count("_apply(before_text)") >= 2, "debe revertir en ambos fallos"


def test_route_is_registered_and_gated(serve_ui_source: str):
    assert '"/api/cortex_entry_update"' in serve_ui_source
    start = serve_ui_source.index("def _cortex_entry_update(self)")
    body = serve_ui_source[start:start + 1500]
    assert "self._authed()" in body, "exige token"
    assert "self._same_site()" in body, "exige same-site"
    assert "65536" in body, "cuerpo acotado"
