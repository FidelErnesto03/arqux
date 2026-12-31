"""BLP-007 BUG-4 — session-binding warnings on project bootstrap and
governance writes (cortex.entry.add/update, issue.create).

Covers the EXPERTA issue 2026-11-30: work proceeded for hours with no
session bound because project bootstrap was silent and writes were
ungated. The fix reuses ``timelog_capture.observe`` +
``unbound_warning`` — no parallel mechanism.
"""

from __future__ import annotations

from pathlib import Path

from arqux.execution import mint_execution_key
from arqux.handlers.cortex import entry_add_handler, entry_update_handler
from arqux.handlers.issue import create_issue
from arqux.handlers.session import bootstrap
from arqux.permissions import PermissionContext
from arqux.session_identity import open_session

_CONTEXT = PermissionContext(agent_id="test-governor", role="governor")

_SAMPLE = """$0

$0:format{cortex:1.0, encoding:UTF-8}

# -- $0: TEST GLOSSARY --
# Sigil | Name | Type | Risk | Cognitive Layer | Description
# FCS   | focus      | attrs      | H | Working        | Active attention anchor
FCS:fcs_contract{type:"attrs", weight:"H", fields:"value:any?", focus:"value", desc:"Active attention anchor", open:true}

$1: TEST

FCS:primary{what:"Test focus", priority:"high", status:"current", survive:"work"}
"""


def _warnings_of(result) -> list[str]:
    w = result.fields.get("warnings") or []
    return list(w)


# ---------------------------------------------------------------------------
# T-4.1 — session.bootstrap at project level warns when unbound
# ---------------------------------------------------------------------------


def test_bootstrap_project_warns_timeplot_unbound(arqux_env) -> None:
    """Project bootstrap with no bound session surfaces TIMELOG_UNBOUND."""
    result = bootstrap(path=str(arqux_env.proj_root), ctx=_CONTEXT)
    assert result.profile == "OUT-WORK"
    warnings = _warnings_of(result)
    assert any("TIMELOG_UNBOUND" in w for w in warnings), warnings
    assert any("session.context_set" in w or "session.open" in w for w in warnings)


def test_bootstrap_project_no_warning_when_bound(arqux_env) -> None:
    """A bound session registers the bootstrap and stays silent."""
    key = mint_execution_key()
    open_session(arqux_env.proj_root, agent="test-governor",
                 project="test-proj", execution=key, scope="CYCLE-TEST")
    ctx = PermissionContext(agent_id="test-governor", role="governor",
                            execution_key=key)
    result = bootstrap(path=str(arqux_env.proj_root), ctx=ctx)
    warnings = _warnings_of(result)
    assert not any("TIMELOG_UNBOUND" in w for w in warnings), warnings
    lifecycle = result.fields.get("lifecycle") or {}
    assert lifecycle.get("status") == "applied"


# ---------------------------------------------------------------------------
# T-4.3 — cortex.entry.add / entry.update warn when unbound
# ---------------------------------------------------------------------------


def test_entry_add_warns_when_unbound(arqux_env, tmp_path: Path) -> None:
    f = arqux_env.proj_root / "scratch.cortex"
    f.write_text(_SAMPLE)
    result = entry_add_handler(
        str(f), "$1", "FCS", "extra", '{"value":"x"}', ctx=_CONTEXT,
    )
    assert result.profile == "OUT-WORK"
    warnings = _warnings_of(result)
    assert any("TIMELOG_UNBOUND" in w and "cortex.entry.add" in w for w in warnings), warnings


def test_entry_update_warns_when_unbound(arqux_env, tmp_path: Path) -> None:
    f = arqux_env.proj_root / "scratch.cortex"
    f.write_text(_SAMPLE)
    entry_add_handler(str(f), "$1", "FCS", "extra", '{"value":"x"}', ctx=_CONTEXT)
    result = entry_update_handler(
        str(f), "FCS:primary", set_="status:done", ctx=_CONTEXT,
    )
    assert result.profile == "OUT-WORK"
    warnings = _warnings_of(result)
    assert any("TIMELOG_UNBOUND" in w and "cortex.entry.update" in w for w in warnings), warnings


def test_entry_add_no_warning_when_bound(arqux_env, tmp_path: Path) -> None:
    key = mint_execution_key()
    open_session(arqux_env.proj_root, agent="test-governor",
                 project="test-proj", execution=key, scope="CYCLE-TEST")
    ctx = PermissionContext(agent_id="test-governor", role="governor",
                            execution_key=key)
    f = arqux_env.proj_root / "scratch.cortex"
    f.write_text(_SAMPLE)
    result = entry_add_handler(
        str(f), "$1", "FCS", "extra", '{"value":"x"}', ctx=ctx,
    )
    assert result.profile == "OUT-WORK"
    warnings = _warnings_of(result)
    assert not any("TIMELOG_UNBOUND" in w for w in warnings), warnings


# ---------------------------------------------------------------------------
# T-4.3 — issue.create warns when unbound
# ---------------------------------------------------------------------------


def test_issue_create_warns_when_unbound(arqux_env) -> None:
    result = create_issue(
        severity="low", desc="blp007 test issue", path=str(arqux_env.proj_root),
        ctx=_CONTEXT,
    )
    assert result.profile == "OUT-WORK"
    warnings = _warnings_of(result)
    assert any("TIMELOG_UNBOUND" in w and "issue.create" in w for w in warnings), warnings


def test_issue_create_no_warning_when_bound(arqux_env) -> None:
    key = mint_execution_key()
    open_session(arqux_env.proj_root, agent="test-governor",
                 project="test-proj", execution=key, scope="CYCLE-TEST")
    ctx = PermissionContext(agent_id="test-governor", role="governor",
                            execution_key=key)
    result = create_issue(
        severity="low", desc="blp007 test issue bound", path=str(arqux_env.proj_root),
        ctx=ctx,
    )
    assert result.profile == "OUT-WORK"
    warnings = _warnings_of(result)
    assert not any("TIMELOG_UNBOUND" in w for w in warnings), warnings


def test_require_bound_session_remediation_new_vs_resumed_same_identity(arqux_env) -> None:
    from arqux.timelog_capture import require_bound_session

    other_exec = mint_execution_key()
    mine = mint_execution_key()
    sid = open_session(
        arqux_env.proj_root,
        agent="test-governor",
        project="test-proj",
        execution=other_exec,
        scope="CYCLE-TEST",
    )["session_id"]
    ctx = PermissionContext(
        agent_id="test-governor", role="governor", execution_key=mine
    )
    rejection = require_bound_session(
        arqux_env.proj_root, ctx, action="task.complete"
    )
    assert rejection is not None
    assert rejection["code"] == "SESSION_UNBOUND"
    assert rejection["missing_step"] == "session_binding"
    remediation = rejection["remediation"]
    assert "session.context_set(project='test-proj', scope='<scope>', intent='new')" in remediation
    assert f"intent='resumed', session_ref='{sid}'" in remediation
    assert "takeover=true" not in remediation
    assert rejection["next_command"] == remediation


def test_require_bound_session_takeover_for_foreign_identity(arqux_env) -> None:
    from arqux.timelog_capture import require_bound_session

    other_exec = mint_execution_key()
    mine = mint_execution_key()
    sid = open_session(
        arqux_env.proj_root,
        agent="another-agent",
        project="test-proj",
        execution=other_exec,
        scope="CYCLE-TEST",
    )["session_id"]
    ctx = PermissionContext(
        agent_id="test-governor", role="governor", execution_key=mine
    )
    rejection = require_bound_session(
        arqux_env.proj_root, ctx, action="task.complete"
    )
    assert rejection is not None
    remediation = rejection["remediation"]
    assert "session.context_set(project='test-proj', scope='<scope>', intent='new')" in remediation
    assert f"open session(s) under other executions: {sid}" in remediation
    assert "takeover=true" in remediation
    assert "intent='resumed'" not in remediation
