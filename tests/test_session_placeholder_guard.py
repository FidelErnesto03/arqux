"""BLP-008: sesiones sin placeholders y precisión de I002."""
from __future__ import annotations

from pathlib import Path

import pytest

from arqux.constants import ROLE_GOVERNOR
from arqux.core.state import cortex_verify
from arqux.execution import authoritative_execution_key
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.session_lifecycle import close
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext
from arqux.session_identity import open_session

_HEALTHY = """$0

$0:format{cortex:1.0, encoding:UTF-8}

IDN:idn_contract{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Actor identity", open:true}
FCS:fcs_contract{type:"attrs", weight:"H", fields:"value:any?", focus:"value", desc:"Active attention anchor", open:true}
OBJ:obj_contract{type:"attrs", weight:"H", fields:"value:any?", focus:"value", desc:"Active goal", open:true}
LNG:lng_contract{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Learned lesson", open:true}

$1: METADATA

IDN:test{name:"test", kind:"brain"}

$2: FOCUS

FCS:current{what:"test", priority:"high", status:"current", survive:"work"}

$3: OBJECTIVES

OBJ:main{goal:"exist", status:"current", success:"verified", survive:"work"}

$4: LESSONS

LNG:healthy{type:"process", cause:"c", lesson:"l", prevention:"p"}
"""


def _env(tmp_path: Path):
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    init_project(name="proj", path=str(proj), ctx=gov)
    return ws, proj, gov


def _open(proj: Path):
    return open_session(
        proj,
        agent="alfred",
        project="proj",
        execution=authoritative_execution_key(),
        scope="CYCLE-TEST",
        blp="BLP-008",
        intent="new",
    )


def _codes(result: dict) -> list[str]:
    import re

    codes = []
    for d in result.get("diagnostics", []) or []:
        m = re.match(r"\[([A-Z]\d+_[A-Z0-9_]+)\]", str(d))
        codes.append(m.group(1) if m else str(d))
    return codes


def test_close_rejects_unresolved_placeholder_summary_without_write(tmp_path: Path):
    ws, proj, gov = _env(tmp_path)
    _open(proj)
    brain = proj / ".arqux" / "brain.cortex"
    before = brain.read_bytes()
    out = close(summary="evidencia en runs/<run-id>/", path=str(proj), ctx=gov)
    assert out.profile == "OUT-ERROR", out.to_text()
    assert out.fields.get("code") == "SES_PLACEHOLDER_UNRESOLVED"
    assert brain.read_bytes() == before


def test_close_rejects_placeholders_in_decisions_and_gaps(tmp_path: Path):
    ws, proj, gov = _env(tmp_path)
    _open(proj)
    for kwargs in (
        {"summary": "ok", "decisions": "usar <decision>"},
        {"summary": "ok", "gaps": "<pendiente>"},
    ):
        out = close(path=str(proj), ctx=gov, **kwargs)
        assert out.profile == "OUT-ERROR"
        assert out.fields.get("code") == "SES_PLACEHOLDER_UNRESOLVED"


def test_structural_session_fields_reject_placeholder(tmp_path: Path):
    ws, proj, gov = _env(tmp_path)
    with pytest.raises(ValueError, match="SES_PLACEHOLDER_UNRESOLVED"):
        open_session(
            proj,
            agent="alfred",
            project="proj",
            execution=authoritative_execution_key(),
            scope="<scope>",
            blp="BLP-008",
            intent="new",
        )
    out = context_set(project="proj", scope="<scope>", path=str(ws), ctx=gov)
    assert out.profile == "OUT-ERROR"
    assert "SES_PLACEHOLDER_UNRESOLVED" in str(out.fields.get("code", ""))


def test_valid_session_close_still_works(tmp_path: Path):
    ws, proj, gov = _env(tmp_path)
    _open(proj)
    out = close(summary="sesión completada con evidencia concreta", path=str(proj), ctx=gov)
    assert out.profile == "OUT-WORK", out.to_text()


def test_escaped_literal_is_accepted_without_i002(tmp_path: Path):
    ws, proj, gov = _env(tmp_path)
    _open(proj)
    out = close(summary="patrón runs/&lt;run-id&gt;/ documentado", path=str(proj), ctx=gov)
    assert out.profile == "OUT-WORK", out.to_text()
    result = cortex_verify(proj / ".arqux" / "brain.cortex")
    assert "I002_PLACEHOLDER_VALUE" not in _codes(result), result["diagnostics"]


def test_i002_flags_structural_placeholder_but_not_prose_token(tmp_path: Path):
    brain = tmp_path / "brain.cortex"
    prose = _HEALTHY.replace(
        'IDN:test{name:"test", kind:"brain"}',
        'IDN:test{name:"test", kind:"brain", summary:"runs/<run-id>/ listo"}',
    )
    brain.write_text(prose, encoding="utf-8")
    assert "I002_PLACEHOLDER_VALUE" not in _codes(cortex_verify(brain))

    structural = _HEALTHY.replace(
        'FCS:current{what:"test", priority:"high", status:"current", survive:"work"}',
        'FCS:current{what:"test", priority:"<timestamp>", status:"current", survive:"work"}',
    )
    brain.write_text(structural, encoding="utf-8")
    assert "I002_PLACEHOLDER_VALUE" in _codes(cortex_verify(brain))
