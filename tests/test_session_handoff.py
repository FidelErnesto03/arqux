"""Tests for session.handoff identity preservation (BLP-fix T-004).

Validates AC-1 (handoff preserves the emitter's agent_id without
falling back to the default 'alfred'), AC-2 (coherence between
context.set and handoff identity), and that an explicit ctx agent is
respected end-to-end.
"""

from __future__ import annotations

import os
from pathlib import Path

from arqux.handlers import project, session, workspace
from arqux.permissions import ROLE_EXECUTOR, ROLE_GOVERNOR, PermissionContext


def _handoff_text(project_dir: Path, target_agent: str) -> str:
    """Read the serialized HND:<target> entry in brain ACTIVE_CONTEXT."""
    brain = project_dir / ".arqux" / "brain.cortex"
    text = brain.read_text(encoding="utf-8") if brain.exists() else ""
    return "\n".join(
        ln for ln in text.splitlines() if ln.startswith(f"HND:{target_agent}")
    )


def _setup_project(workspace_root: Path, ctx) -> Path:
    workspace.init_workspace(path=str(workspace_root), ctx=ctx)
    project_dir = workspace_root / "my-app"
    project_dir.mkdir(parents=True, exist_ok=True)
    project.init_project(name="my-app", path=str(project_dir), ctx=ctx)
    return project_dir


def _run_in_project(project_dir: Path, fn, *args, **kwargs):
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        return fn(*args, **kwargs)
    finally:
        os.chdir(cwd)


def _ctx(agent_id: str):
    return PermissionContext(agent_id=agent_id, role=ROLE_GOVERNOR)


def test_handoff_preserves_explicit_agent_id(workspace_root: Path, governor_ctx) -> None:
    """AC-1: handoff respects ctx.agent_id, never masks it as 'alfred'."""
    project_dir = _setup_project(workspace_root, governor_ctx)
    heimdall = _ctx("heimdall")

    result = _run_in_project(
        project_dir,
        session.handoff,
        target_agent="jarvis",
        content='target_agent:"jarvis", summary:"handoff test", blps:"", tasks:""',
        path=str(project_dir),
        ctx=heimdall,
    )
    assert result.profile == "OUT-WORK"
    # The serialized handoff must carry the emitter identity, not the default.
    handoff_text = _handoff_text(project_dir, "jarvis")
    assert 'from:"heimdall"' in handoff_text, handoff_text
    assert 'from:"alfred"' not in handoff_text, "identity masked as alfred"


def test_handoff_coherence_with_context_set(workspace_root: Path, governor_ctx) -> None:
    """AC-2: context.set and handoff agree on the active agent identity."""
    project_dir = _setup_project(workspace_root, governor_ctx)
    heimdall = _ctx("heimdall")

    # Set the session context as heimdall.
    cset = _run_in_project(
        project_dir,
        session.context_set,
        project="my-app",
        scope="WATCH",
        path=str(project_dir),
        ctx=heimdall,
    )
    assert cset.fields.get("agent") == "heimdall", cset.fields

    # Handoff from the same identity must preserve it.
    _run_in_project(
        project_dir,
        session.handoff,
        target_agent="jarvis",
        content='target_agent:"jarvis", summary:"x", blps:"", tasks:""',
        path=str(project_dir),
        ctx=heimdall,
    )
    assert 'from:"heimdall"' in _handoff_text(project_dir, "jarvis")


def test_handoff_executor_identity_preserved(workspace_root: Path, governor_ctx) -> None:
    """AC-1b: a non-default agent (executor) is preserved, not alfred."""
    project_dir = _setup_project(workspace_root, governor_ctx)
    jarvis = PermissionContext(agent_id="jarvis", role=ROLE_EXECUTOR)

    result = _run_in_project(
        project_dir,
        session.handoff,
        target_agent="heimdall",
        content='target_agent:"heimdall", summary:"y", blps:"", tasks:""',
        path=str(project_dir),
        ctx=jarvis,
    )
    assert 'from:"jarvis"' in _handoff_text(project_dir, "heimdall"), result.fields


def test_handoff_rejects_malformed_target_agent(workspace_root: Path, governor_ctx) -> None:
    """Workspace audit 2026-10-16: a multiline/payload target_agent must not
    corrupt the handoff filename — handoffs/heimdall\nsummary:... never again."""
    project_dir = _setup_project(workspace_root, governor_ctx)
    heimdall = _ctx("heimdall")

    for bad in (
        "heimdall\nsummary:x\nblps:\ntasks:",   # the observed corruption
        "../escape",                            # traversal
        "a/b",                                  # separator
        "with space",                           # whitespace
    ):
        result = _run_in_project(
            project_dir,
            session.handoff,
            target_agent=bad,
            content=f'target_agent:"{bad}", summary:"x", blps:"", tasks:""',
            path=str(project_dir),
            ctx=heimdall,
        )
        assert result.fields.get("code") == "INVALID_ARGS", (bad, result.fields)

    # The handoffs/ directory is retired — nothing may be written there.
    assert not (project_dir / ".arqux" / "handoffs").exists()


def test_handoff_accepts_canonical_agent_id(workspace_root: Path, governor_ctx) -> None:
    """A normal slug still reaches the handoff writer."""
    project_dir = _setup_project(workspace_root, governor_ctx)
    result = _run_in_project(
        project_dir,
        session.handoff,
        target_agent="jarvis",
        content='target_agent:"jarvis", summary:"ok", blps:"", tasks:""',
        path=str(project_dir),
        ctx=_ctx("heimdall"),
    )
    assert result.profile == "OUT-WORK", result.fields
    assert 'HND:jarvis' in _handoff_text(project_dir, "jarvis")


def _count_hnd_lines(project_dir: Path, target_agent: str) -> int:
    brain = project_dir / ".arqux" / "brain.cortex"
    text = brain.read_text(encoding="utf-8") if brain.exists() else ""
    return sum(
        1 for ln in text.splitlines() if ln.startswith(f"HND:{target_agent}")
    )


def test_handoff_concurrent_same_target_single_entry(
    workspace_root: Path, governor_ctx, monkeypatch
) -> None:
    """Issue 2026-11-20: N concurrent handoffs to the same target must
    produce exactly ONE HND:<to> entry. crud_read is slowed to widen the
    check-then-act window — without the brain sidecar lock every thread
    observes "no existing" and crud_add duplicates the address."""
    import threading
    import time

    import arqux.core.state._crud as crud_mod

    project_dir = _setup_project(workspace_root, governor_ctx)
    real_read = crud_mod.crud_read

    def slow_read(*args, **kwargs):
        try:
            return real_read(*args, **kwargs)
        finally:
            time.sleep(0.05)

    monkeypatch.setattr(crud_mod, "crud_read", slow_read)

    results = []

    def _go(i: int) -> None:
        results.append(
            session.handoff(
                target_agent="jarvis",
                content=(
                    f'target_agent:"jarvis", summary:"c{i}", blps:"", tasks:""'
                ),
                path=str(project_dir),
                ctx=_ctx("heimdall"),
            )
        )

    threads = [threading.Thread(target=_go, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert all(r.profile == "OUT-WORK" for r in results), [
        r.fields for r in results
    ]
    assert _count_hnd_lines(project_dir, "jarvis") == 1


def test_handoff_rolls_back_when_error_check_raises(
    workspace_root: Path, governor_ctx, monkeypatch
) -> None:
    """Issue 2026-11-20: cortex_error_diagnostics RAISING after the write
    (codec ParseError on I002/I006) must restore the previous brain bytes —
    the old code let the exception escape and kept the bad write."""
    import arqux.core.state._crud as crud_mod

    project_dir = _setup_project(workspace_root, governor_ctx)
    brain = project_dir / ".arqux" / "brain.cortex"
    before_bytes = brain.read_text(encoding="utf-8")
    calls = {"n": 0}

    def flaky_errors(path):
        calls["n"] += 1
        if calls["n"] == 2:  # post-write check
            raise RuntimeError("simulated codec ParseError I006")
        return []

    monkeypatch.setattr(crud_mod, "cortex_error_diagnostics", flaky_errors)

    result = session.handoff(
        target_agent="jarvis",
        content='target_agent:"jarvis", summary:"x", blps:"", tasks:""',
        path=str(project_dir),
        ctx=_ctx("heimdall"),
    )
    assert result.fields.get("code") == "WRITE_ERROR", result.fields
    assert brain.read_text(encoding="utf-8") == before_bytes
    assert _count_hnd_lines(project_dir, "jarvis") == 0


def test_handoff_new_i_code_diagnostic_rolls_back(
    workspace_root: Path, governor_ctx, monkeypatch
) -> None:
    """Issue 2026-11-20: a NEW codec I-code diagnostic (I002/I006 are
    errors) introduced by the write must roll back. The old _error_codes
    filtered "[I" prefixes and let it pass as ok."""
    import arqux.core.state._crud as crud_mod

    project_dir = _setup_project(workspace_root, governor_ctx)
    brain = project_dir / ".arqux" / "brain.cortex"
    before_bytes = brain.read_text(encoding="utf-8")
    calls = {"n": 0}

    def fake_errors(path):
        calls["n"] += 1
        if calls["n"] == 1:
            return []
        return ["[I002_DUPLICATE_IDEA_ADDRESS] duplicate entry (line 12)"]

    monkeypatch.setattr(crud_mod, "cortex_error_diagnostics", fake_errors)

    result = session.handoff(
        target_agent="jarvis",
        content='target_agent:"jarvis", summary:"x", blps:"", tasks:""',
        path=str(project_dir),
        ctx=_ctx("heimdall"),
    )
    assert result.fields.get("code") == "WRITE_ERROR", result.fields
    assert brain.read_text(encoding="utf-8") == before_bytes
    diagnostics = result.fields.get("diagnostics") or []
    assert any("I002" in str(d) for d in diagnostics), result.fields


def test_handoff_crud_error_result_aborts(
    workspace_root: Path, governor_ctx, monkeypatch
) -> None:
    """crud_add reporting {'error': ...} (atomic write failure surfaced
    as a dict, not an exception) must return WRITE_ERROR — a failed
    write is never ok (Heimdall F3 / AXM:silent_corruption)."""
    import arqux.state as state_mod

    project_dir = _setup_project(workspace_root, governor_ctx)
    brain = project_dir / ".arqux" / "brain.cortex"
    before_bytes = brain.read_text(encoding="utf-8")

    monkeypatch.setattr(
        state_mod,
        "crud_add",
        lambda *a, **k: {
            "error": "Atomic write failed: disk full",
            "non_bypassable": True,
        },
    )
    result = session.handoff(
        target_agent="jarvis",
        content='target_agent:"jarvis", summary:"x", blps:"", tasks:""',
        path=str(project_dir),
        ctx=_ctx("heimdall"),
    )
    assert result.fields.get("code") == "WRITE_ERROR", result.fields
    assert brain.read_text(encoding="utf-8") == before_bytes
    assert _count_hnd_lines(project_dir, "jarvis") == 0


def test_diagnostic_counts_multiset_semantics() -> None:
    """_diagnostic_counts: line numbers normalize away (a moved
    pre-existing diagnostic is not new), but occurrences count — a
    SECOND instance of a pre-existing message still diffs as new."""
    from arqux.handlers.session_handoff import _diagnostic_counts

    before = _diagnostic_counts(
        ["[E1] msg (line 1)", "[E1] msg (line 2)", "[E2] other (line ?)"]
    )
    shifted = _diagnostic_counts(
        [
            "[E1] msg (line 40)",
            "[E1] msg (line 41)",
            "[E2] other (line ?)",
        ]
    )
    assert not (shifted - before)

    extra = _diagnostic_counts(
        [
            "[E1] msg (line 1)",
            "[E1] msg (line 2)",
            "[E1] msg (line 3)",
            "[E2] other (line ?)",
        ]
    )
    diff = extra - before
    assert list(diff) == ["[E1] msg"], diff


def test_handoff_uses_effective_active_agent_over_transport(
    workspace_root: Path, governor_ctx
) -> None:
    """BLP-002: resolved active identity wins over stale transport actor."""
    project_dir = _setup_project(workspace_root, governor_ctx)
    ctx = _ctx("alfred")
    ctx.active_agent = "jarvis"

    result = _run_in_project(
        project_dir,
        session.handoff,
        target_agent="heimdall",
        content='target_agent:"heimdall", summary:"active agent", blps:"", tasks:""',
        path=str(project_dir),
        ctx=ctx,
    )
    assert result.profile == "OUT-WORK", result.to_text()
    assert result.fields["from_agent"] == "jarvis"
    assert 'from:"jarvis"' in _handoff_text(project_dir, "heimdall")
    assert result.fields["from_agent"] != "alfred"

    dry = _run_in_project(
        project_dir,
        session.handoff,
        target_agent="seshat",
        content='target_agent:"seshat", summary:"dry", blps:"", tasks:""',
        path=str(project_dir),
        ctx=ctx,
        dry_run=True,
    )
    assert dry.fields["from_agent"] == "jarvis"
