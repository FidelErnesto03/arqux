"""BLP-005 — atribución de las escrituras gobernadas del portal.

Hallazgo OUT-AUDIT de Heimdall: las ediciones quedaban auditadas como
``agent:"anonymous"`` porque el proceso del portal corría sin identidad.
Estos tests fijan el control:

  · el portal resuelve su identidad y nunca acepta `anonymous` implícito;
  · ambas rutas de escritura rechazan la operación sin actor;
  · el evento de auditoría lleva el agente resuelto, no un fallback.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SERVE_UI = ROOT / "src" / "arqux" / "serve_ui.py"
SOURCE = SERVE_UI.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def module() -> ast.Module:
    return ast.parse(SOURCE)


def _fn(tree: ast.Module, name: str) -> ast.FunctionDef:
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(f"{name} no existe")


def test_portal_resolves_identity_instead_of_anonymous(module):
    fn = _fn(module, "_portal_context")
    src = ast.get_source_segment(SOURCE, fn) or ""
    # Orden de resolución declarado y documentado.
    assert "AGENT_ID" in src, "considera el entorno"
    assert "session-context.json" in src, "consulta la identidad activa"
    assert '"alfred"' in src, "tiene un default explícito, no vacío"
    # Nunca devuelve un contexto sin identidad.
    assert 'candidate = "alfred"' in src
    assert "return PermissionContext.from_env()" in src


def test_boot_uses_the_resolver_not_a_bare_from_env(module):
    """El arranque resuelve identidad; solo el resolver llama a from_env."""
    resolver = _fn(module, "_portal_context")
    resolver_src = ast.get_source_segment(SOURCE, resolver) or ""
    assert "PermissionContext.from_env()" in resolver_src, (
        "el resolver termina en from_env con la identidad ya fijada"
    )
    # Fuera del resolver no puede haber un `ctx = PermissionContext.from_env()`
    # suelto: sería un arranque sin identidad resuelta.
    rest = SOURCE.replace(resolver_src, "")
    assert "ctx = PermissionContext.from_env()" not in rest, (
        "el arranque no debe llamar from_env directamente"
    )
    assert "ctx = _portal_context(workspace)" in SOURCE


@pytest.mark.parametrize(
    "name", ["_cortex_entry_update_payload", "_identity_entry_update_payload"]
)
def test_both_write_routes_refuse_an_unattributed_write(module, name):
    fn = _fn(module, name)
    src = ast.get_source_segment(SOURCE, fn) or ""
    assert 'in ("", "anonymous")' in src, f"{name} debe rechazar anonymous"
    assert "cannot be " in src and "audited without an actor" in src


def test_rejection_happens_before_any_write(module):
    """El guard de identidad debe preceder a la primera mutación."""
    for name in ("_cortex_entry_update_payload", "_identity_entry_update_payload"):
        fn = _fn(module, name)
        src = ast.get_source_segment(SOURCE, fn) or ""
        guard = src.index('in ("", "anonymous")')
        for write_op in ("_apply(", 'REGISTRY["cortex.entry.update"]', 'REGISTRY["evidence.record"]'):
            if write_op in src:
                assert guard < src.index(write_op), (
                    f"{name}: el guard de identidad debe ir antes de {write_op}"
                )


def test_anonymous_context_is_actually_rejected_at_runtime(monkeypatch):
    """Prueba de comportamiento: con contexto anónimo la escritura no ocurre."""
    import sys

    sys.path.insert(0, str(ROOT / "src"))
    from arqux.permissions import PermissionContext
    from arqux.serve_ui import _cortex_entry_update_payload, _LockError

    ctx = PermissionContext.from_env()
    ctx.agent_id = "anonymous"  # simula el defecto observado
    data = {
        "artifact": {"kind": "brain", "id": "ARQUX"},
        "sigil": "KNW",
        "name": "x",
        "text": "cambio",
        "confirm": True,
        "expected_sha256": "0" * 64,
    }
    with pytest.raises(_LockError) as exc:
        _cortex_entry_update_payload(Path("/tmp"), data, ctx)
    assert "audited without an actor" in str(exc.value)


def test_resolver_picks_a_real_identity(monkeypatch):
    import sys

    sys.path.insert(0, str(ROOT / "src"))
    from arqux.serve_ui import _portal_context

    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    ctx = _portal_context(Path("/home/vatrox/workspace"))
    assert ctx.agent_id and ctx.agent_id != "anonymous", (
        f"el portal no puede quedar sin identidad: {ctx.agent_id!r}"
    )
