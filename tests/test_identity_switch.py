"""Tests for identity.switch handler (BLP-011).

Covers AC-01..AC-07: happy path, IDENTITY_NOT_FOUND with live list,
dry_run without mutations, content CORTEX override, header with BLP,
PULSE audit and context preservation.
"""

from __future__ import annotations

from pathlib import Path

from arqux.constants import ARQUX_DIR
from arqux.handlers.identity import handler_schemas, switch
from arqux.handlers.session import context_get, context_set
from arqux.permissions import PermissionContext

_ALFRED = PermissionContext(agent_id="alfred", role="governor")

_META_BRAIN = """\
$0

# Sigil | Name | Type | Risk | Cognitive Layer | Description
# DOM   | dom   | attrs| M    | Semantic       | Project domain
# ARQX  | artifact|attrs| B   | Semantic       | Metadata

$0.1: ARQUX METADATA

ARQX:artifact{level:"3", name:"meta-brain", usage:"state", kind:"native"}

$2: PROJECTS

DOM:test-proj{name:"test-proj", path:"test-proj", domain:"test"}
"""

_BRAIN = """\
$0

# Sigil | Name | Type | Risk | Cognitive Layer | Description
# AUD   | aud   | attrs| M    | Semantic       | Audit pulse
# FCS   | focus | attrs| H    | Working        | Focus
# OBJ   | objective|attrs| H  | Working        | Objectives
# ARQX  | artifact|attrs| B   | Semantic       | Metadata

$0.1: ARQUX METADATA

ARQX:artifact{level:"0", name:"brain", usage:"state", kind:"native"}

$2: FOCUS

FCS:current{what:"test", priority:"medium", status:"current"}

$3: OBJECTIVES

OBJ:_{goal:"test session", status:"current", success:"pending"}

$6: PULSE
"""

_IDENTITY = """\
$0

$1: IDENTITY

IDN:{name}{{agent:"{name}", name:"{name}"}}

$3: AXIOMS

AXM:test{{name:"test", status:"current", body:"Test axiom"}}
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _bootstrap(tmp_path: Path, *, blp: str | None = None) -> tuple[Path, Path]:
    """Create a minimal governed workspace + project and set session context.

    Returns (ws_root, proj_root).
    """
    ws_root = tmp_path
    ws_arqux = tmp_path / ARQUX_DIR
    ws_arqux.mkdir(exist_ok=True)
    (ws_arqux / "meta-brain.cortex").write_text(_META_BRAIN, encoding="utf-8")
    (ws_arqux / "brain.cortex").write_text(_BRAIN, encoding="utf-8")

    identities = ws_arqux / "identities"
    identities.mkdir()
    for name in ("alfred", "jarvis", "heimdall", "seshat"):
        (identities / f"{name}.cortex").write_text(
            _IDENTITY.format(name=name), encoding="utf-8"
        )

    proj_root = tmp_path / "test-proj"
    proj_arqux = proj_root / ARQUX_DIR
    proj_arqux.mkdir(parents=True)
    (proj_arqux / "brain.cortex").write_text(_BRAIN, encoding="utf-8")

    out = context_set(
        project="test-proj", scope="CYCLE-01", blp=blp,
        path=str(ws_root), ctx=_ALFRED,
    )
    assert out.profile == "OUT-WORK", out.to_text()
    return ws_root, proj_root


def _ws_arqux(ws_root: Path) -> Path:
    return ws_root / ARQUX_DIR


# ---------------------------------------------------------------------------
# Registry smoke (R-05)
# ---------------------------------------------------------------------------


def test_identity_registry_exposes_switch() -> None:
    names = [s["name"] for s in handler_schemas]
    assert "identity.get" in names
    assert "identity.switch" in names


# ---------------------------------------------------------------------------
# AC-01 — happy path: contract + header, no direct reads by the agent
# ---------------------------------------------------------------------------


def test_switch_happy_path(tmp_path: Path) -> None:
    ws_root, proj_root = _bootstrap(tmp_path)
    result = switch("jarvis", path=str(proj_root), ctx=_ALFRED)

    assert result.profile == "OUT-WORK", result.to_text()
    assert result.fields["agent_id"] == "jarvis"
    assert result.fields["from_agent"] == "alfred"
    assert result.fields["header"] == "⬡ jarvis | test-proj | CYCLE-01"
    assert "jarvis" in result.fields["contract"]
    assert "alfred" in result.fields["available_identities"]
    assert result.fields["context_updated"] is True


# ---------------------------------------------------------------------------
# AC-02 — IDENTITY_NOT_FOUND with live available identities
# ---------------------------------------------------------------------------


def test_switch_without_path_uses_context_pointer(tmp_path: Path, monkeypatch) -> None:
    """E-2075: path is optional — the execution's context pointer resolves."""
    ws_root, _ = _bootstrap(tmp_path)
    monkeypatch.chdir(ws_root)
    result = switch("jarvis", ctx=_ALFRED)

    assert result.profile == "OUT-WORK", result.to_text()
    assert result.fields["agent_id"] == "jarvis"
    assert result.fields["header"] == "⬡ jarvis | test-proj | CYCLE-01"


def test_switch_not_found_lists_identities(tmp_path: Path) -> None:
    _, proj_root = _bootstrap(tmp_path)
    result = switch("noexiste", path=str(proj_root), ctx=_ALFRED)

    assert result.profile == "OUT-ERROR"
    assert result.fields.get("code") == "IDENTITY_NOT_FOUND"
    available = result.fields.get("available_identities", [])
    assert "alfred" in available
    assert "jarvis" in available


def test_switch_requires_agent_id(tmp_path: Path) -> None:
    _, proj_root = _bootstrap(tmp_path)
    result = switch(path=str(proj_root), ctx=_ALFRED)
    assert result.profile == "OUT-ERROR"
    assert result.fields.get("code") == "INVALID_ARGS"


# ---------------------------------------------------------------------------
# AC-03 — handoff record + PULSE identity_switch audit
# ---------------------------------------------------------------------------


def test_switch_registers_handoff_and_pulse(tmp_path: Path) -> None:
    ws_root, proj_root = _bootstrap(tmp_path)
    switch("jarvis", path=str(proj_root), ctx=_ALFRED)

    # GRADIENT-12: pending handoffs are HND:<to> entries in the brain's
    # ACTIVE_CONTEXT — the handoffs/ directory is retired.
    brain = (proj_root / ARQUX_DIR / "brain.cortex").read_text(encoding="utf-8")
    assert not (proj_root / ARQUX_DIR / "handoffs").exists()
    assert "HND:jarvis" in brain
    assert 'from:"alfred"' in brain
    assert 'to:"jarvis"' in brain

    # The audit pulse lives in the session timelog $5 EVENTS (GRADIENT-12).
    timelogs = list((proj_root / ARQUX_DIR / "timelog").glob("*.cortex"))
    assert timelogs, "no session timelog found"
    tl_text = "\n".join(t.read_text(encoding="utf-8") for t in timelogs)
    assert "identity_switch" in tl_text


# ---------------------------------------------------------------------------
# AC-04 + AC-07 — context.cortex updated, project/scope/BLP preserved
# ---------------------------------------------------------------------------


def test_switch_updates_context_preserving_scope(tmp_path: Path) -> None:
    ws_root, proj_root = _bootstrap(tmp_path, blp="BLP-011")
    before = context_get(path=str(proj_root), ctx=_ALFRED)

    result = switch("heimdall", path=str(proj_root), ctx=_ALFRED)
    assert result.fields["header"] == "⬡ heimdall | test-proj | CYCLE-01 | BLP-011"

    after = context_get(path=str(proj_root), ctx=_ALFRED)
    assert after.fields["agent"] == "heimdall"
    assert after.fields["project"] == before.fields["project"]
    assert after.fields["scope"] == before.fields["scope"]
    assert after.fields["blp"] == before.fields["blp"]
    assert after.fields["project_root"] == before.fields["project_root"]


# ---------------------------------------------------------------------------
# AC-05 — dry_run mutates nothing
# ---------------------------------------------------------------------------


def test_switch_dry_run_mutates_nothing(tmp_path: Path) -> None:
    ws_root, proj_root = _bootstrap(tmp_path)
    ws_arqux = _ws_arqux(ws_root)
    # The workspace context pointer lives in meta-brain ACTIVE_CONTEXT
    # (WRK:last_touch) — context.cortex is retired (GRADIENT-12).
    ctx_before = (ws_arqux / "meta-brain.cortex").read_text(encoding="utf-8")
    brain_before = (proj_root / ARQUX_DIR / "brain.cortex").read_text(encoding="utf-8")

    result = switch("jarvis", path=str(proj_root), ctx=_ALFRED, dry_run=True)

    assert result.profile == "OUT-WORK"
    assert result.fields["dry_run"] is True
    assert result.fields["context_updated"] is False
    assert result.fields["header"] == "⬡ jarvis | test-proj | CYCLE-01"
    assert (ws_arqux / "meta-brain.cortex").read_text(encoding="utf-8") == ctx_before
    assert (proj_root / ARQUX_DIR / "brain.cortex").read_text(encoding="utf-8") == brain_before
    assert not (proj_root / ARQUX_DIR / "handoffs").exists()


# ---------------------------------------------------------------------------
# AC-06 — content CORTEX override (meta-handler pattern)
# ---------------------------------------------------------------------------


def test_switch_content_cortex_overrides_agent(tmp_path: Path) -> None:
    _, proj_root = _bootstrap(tmp_path)
    result = switch(
        content='agent_id:seshat,summary:"sesion de prueba"',
        path=str(proj_root), ctx=_ALFRED,
    )

    assert result.profile == "OUT-WORK", result.to_text()
    assert result.fields["agent_id"] == "seshat"


# ---------------------------------------------------------------------------
# Reversibility — switch back to alfred (§13 Verificación 3)
# ---------------------------------------------------------------------------


def test_switch_is_reversible(tmp_path: Path) -> None:
    _, proj_root = _bootstrap(tmp_path)
    switch("jarvis", path=str(proj_root), ctx=_ALFRED)
    back = switch("alfred", path=str(proj_root), ctx=_ALFRED)

    assert back.profile == "OUT-WORK"
    assert back.fields["header"] == "⬡ alfred | test-proj | CYCLE-01"
    after = context_get(path=str(proj_root), ctx=_ALFRED)
    assert after.fields["agent"] == "alfred"


# ---------------------------------------------------------------------------
# I002 — repeated switches must never duplicate HND:<to> entries
# ---------------------------------------------------------------------------


def test_switch_repeated_targets_do_not_duplicate_hnd(tmp_path: Path) -> None:
    """I002: each switch to the same agent used to append a second HND:<to>,
    which then blocked every later brain write with I002_DUPLICATE_IDEA_ADDRESS."""
    _, proj_root = _bootstrap(tmp_path)
    brain_path = proj_root / ARQUX_DIR / "brain.cortex"

    for target in ("jarvis", "heimdall", "jarvis", "heimdall"):
        out = switch(target, path=str(proj_root), ctx=_ALFRED)
        assert out.profile == "OUT-WORK", out.to_text()

    brain = brain_path.read_text(encoding="utf-8")
    assert brain.count("HND:jarvis") == 1
    assert brain.count("HND:heimdall") == 1

    # The latest handoff for each target wins (pending handoff is state):
    # exactly one entry per target, addressed as $7/HND:<to>.
    from arqux.core.state._crud import crud_read

    for target in ("jarvis", "heimdall"):
        found = crud_read(brain_path, f"$7/HND:{target}")
        assert len(found["entries"]) == 1, f"HND:{target} duplicated"

    # The brain must stay addressable after the switches (the actual failure
    # mode of I002: later writes/read selectors fail with
    # I002_DUPLICATE_IDEA_ADDRESS). The fixture brain carries pre-existing
    # E032 errors, so check for duplicate diagnostics specifically.
    from arqux.core.state._crud import cortex_verify

    diags = cortex_verify(brain_path).get("diagnostics", [])
    assert not any("I002" in d or "Duplicate" in d for d in diags), diags


# ---------------------------------------------------------------------------
# Unbound context + handoff failure (characterization for the P3 refactor)
# ---------------------------------------------------------------------------


def _bootstrap_without_context(tmp_path: Path) -> Path:
    """Workspace + project with identities but NO bound session context.

    Bootstraps normally (canonical files), then removes the per-execution
    context pointer and the shared ``WRK:last_touch`` workspace pointer
    (and any legacy ``WRK:current`` entry).
    """
    import shutil

    ws_root, proj_root = _bootstrap(tmp_path)
    shutil.rmtree(ws_root / ARQUX_DIR / "contexts")
    meta_brain = ws_root / ARQUX_DIR / "meta-brain.cortex"
    kept = [
        line
        for line in meta_brain.read_text(encoding="utf-8").splitlines(keepends=True)
        if not line.startswith("WRK:last_touch") and not line.startswith("WRK:current")
    ]
    meta_brain.write_text("".join(kept), encoding="utf-8")
    return proj_root


def test_switch_without_session_context_returns_no_header(tmp_path: Path) -> None:
    """No OPEN session bound: the switch still records the handoff but reports
    ``header=None`` and ``context_updated=False`` (nothing to republish).

    A lost context document alone is no longer enough: if the session is still
    open under this execution, the switch recovers from it (issue 2026-12-01).
    This test closes the session so no membership exists to recover.
    """
    from arqux.session_identity import close_session, list_sessions

    proj_root = _bootstrap_without_context(tmp_path)
    for session in list_sessions(proj_root):
        if session.get("state") == "open":
            close_session(
                proj_root, session["session_id"],
                agent="alfred", summary="test: no open session",
            )

    result = switch("jarvis", path=str(proj_root), ctx=_ALFRED)

    assert result.profile == "OUT-WORK", result.to_text()
    assert result.fields["agent_id"] == "jarvis"
    assert result.fields["header"] is None
    assert result.fields["context_updated"] is False
    assert result.fields["context_owned"] is False
    assert result.fields["session_rebound"] is False
    # The handoff is still recorded even with nothing to republish.
    brain = (proj_root / ARQUX_DIR / "brain.cortex").read_text(encoding="utf-8")
    assert "HND:jarvis" in brain


def test_switch_handoff_failure_reports_actionable_error(
    tmp_path: Path, monkeypatch
) -> None:
    """A failed handoff aborts the switch with its code + remediation."""
    import importlib

    switch_mod = importlib.import_module("arqux.handlers.identity.switch")
    _, proj_root = _bootstrap(tmp_path)

    from arqux.cortex_out import CortexOUT

    monkeypatch.setattr(
        switch_mod,
        "handoff",
        lambda **kwargs: CortexOUT.error("boom", code="BRAIN_WRITE_ERROR"),
    )

    result = switch("jarvis", path=str(proj_root), ctx=_ALFRED)

    assert result.profile == "OUT-ERROR"
    assert result.fields["code"] == "BRAIN_WRITE_ERROR"
    assert result.fields["target_agent"] == "jarvis"
    assert "session.context_set" in result.fields["remediation"]
    assert "boom" in result.message


# ---------------------------------------------------------------------------
# issue 2026-12-01 — identity.switch leaves the session unbound (coverage limited)
# ---------------------------------------------------------------------------


def test_switch_recovers_context_from_open_session_bound_to_execution(
    tmp_path: Path,
) -> None:
    """A lost context document must not break a session still bound to this execution.

    The session is the authority on membership: when its per-execution context
    file is gone, the switch reconstructs project/scope/BLP from the open
    session instead of reporting ``header=None`` and unbound coverage.
    """
    proj_root = _bootstrap_without_context(tmp_path)

    result = switch("jarvis", path=str(proj_root), ctx=_ALFRED)

    assert result.profile == "OUT-WORK", result.to_text()
    assert result.fields["context_updated"] is True
    assert result.fields["session_rebound"] is True
    assert result.fields["header"] == "⬡ jarvis | test-proj | CYCLE-01"
    assert result.fields["warnings"] == []


def test_switch_warns_when_session_is_open_under_another_execution(
    tmp_path: Path,
) -> None:
    """After a restart the new execution must be told its work is unregistered.

    The session belongs to a different execution, so the switch cannot rebind
    it silently; it must surface TIMELOG_UNBOUND with the exact re-attach
    command and leave the session's membership untouched.
    """
    from arqux.execution import (
        bind_execution_key,
        mint_execution_key,
        reset_execution_key,
    )
    from arqux.session_identity import list_sessions

    ws_root, proj_root = _bootstrap(tmp_path)
    other = mint_execution_key()
    token = bind_execution_key(other)
    try:
        stranger = PermissionContext(
            agent_id="alfred", role="governor", execution_key=other
        )
        result = switch("jarvis", path=str(proj_root), ctx=stranger)
    finally:
        reset_execution_key(token)

    assert result.profile == "OUT-WORK", result.to_text()
    assert result.fields["context_updated"] is False
    assert result.fields["session_rebound"] is False
    warnings = result.fields["warnings"]
    assert any("TIMELOG_UNBOUND" in w for w in warnings), warnings
    assert any("intent='resumed'" in w for w in warnings), warnings
    # The other execution's session was never stolen by this switch.
    assert all(s.get("execution") != other for s in list_sessions(proj_root))


def test_resumed_relink_reports_execution_change(tmp_path: Path) -> None:
    """Re-attaching a session under a new execution must not be silent."""
    from arqux.execution import (
        authoritative_execution_key,
        bind_execution_key,
        mint_execution_key,
        reset_execution_key,
    )
    from arqux.handlers.session import context_set
    from arqux.session_identity import get_session

    ws_root, proj_root = _bootstrap(tmp_path)
    before = context_get(path=str(proj_root), ctx=_ALFRED)
    sid = before.fields["ses"]
    original = get_session(proj_root, sid)["execution"]
    assert original == authoritative_execution_key()

    other = mint_execution_key()
    token = bind_execution_key(other)
    try:
        ctx = PermissionContext(
            agent_id="alfred", role="governor", execution_key=other
        )
        out = context_set(
            project="test-proj", scope="CYCLE-01",
            intent="resumed", session_ref=sid,
            path=str(ws_root), ctx=ctx,
        )
    finally:
        reset_execution_key(token)

    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["execution"] == other
    assert out.fields["previous_execution"] == original
    assert out.fields["execution_rebound"] is True
    assert any("SESSION_EXECUTION_REBOUND" in w for w in out.fields["warnings"])
    assert get_session(proj_root, sid)["execution"] == other


def test_switch_chain_reports_active_previous_identity(tmp_path: Path) -> None:
    """BLP-002: from_agent follows the active context identity, not transport."""
    _, proj_root = _bootstrap(tmp_path)
    first = switch("jarvis", path=str(proj_root), ctx=_ALFRED)
    assert first.fields["from_agent"] == "alfred"

    second = switch("heimdall", path=str(proj_root), ctx=_ALFRED)
    assert second.profile == "OUT-WORK", second.to_text()
    assert second.fields["from_agent"] == "jarvis"
    assert "from=jarvis" in second.to_text()

    dry = switch("seshat", path=str(proj_root), ctx=_ALFRED, dry_run=True)
    assert dry.fields["from_agent"] == "heimdall"


def test_switch_recovers_from_open_session_for_from_agent(
    tmp_path: Path, monkeypatch
) -> None:
    """When the context document is gone, recovered session agent wins."""
    from arqux.cortex_out import CortexOUT

    switch_mod = __import__(
        "arqux.handlers.identity.switch", fromlist=["context_get"]
    )

    _, proj_root = _bootstrap(tmp_path)
    monkeypatch.setattr(
        switch_mod,
        "context_get",
        lambda path=None, ctx=None: CortexOUT.error("no context set", code="NOT_FOUND"),
    )
    monkeypatch.setattr(
        switch_mod,
        "_context_from_open_session",
        lambda start, ctx: {
            "agent": "heimdall",
            "project": "test-proj",
            "scope": "CYCLE-01",
            "blp": "",
            "ses": "SES999",
            "project_root": str(proj_root),
        },
    )
    out = switch("jarvis", path=str(proj_root), ctx=_ALFRED, dry_run=True)
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["from_agent"] == "heimdall"


def test_switch_without_context_falls_back_to_caller(tmp_path: Path) -> None:
    """No context and no recoverable session -> transport/effective fallback."""
    from arqux.constants import ARQUX_DIR

    ws_root = tmp_path
    (ws_root / ARQUX_DIR).mkdir(exist_ok=True)
    (ws_root / ARQUX_DIR / "meta-brain.cortex").write_text(_META_BRAIN, encoding="utf-8")
    identities = ws_root / ARQUX_DIR / "identities"
    identities.mkdir()
    for name in ("alfred", "jarvis"):
        (identities / f"{name}.cortex").write_text(
            _IDENTITY.format(name=name), encoding="utf-8"
        )
    proj_root = ws_root / "unbound-proj"
    (proj_root / ARQUX_DIR).mkdir(parents=True)
    (proj_root / ARQUX_DIR / "brain.cortex").write_text(_BRAIN, encoding="utf-8")
    out = switch("jarvis", path=str(proj_root), ctx=_ALFRED, dry_run=True)
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["from_agent"] == "alfred"
