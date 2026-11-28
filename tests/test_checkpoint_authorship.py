"""BLP-006 — WRK:current must carry the authorship of its writer.

A shared working-memory slot that cannot say who wrote it lets one session
inherit another's state silently. These tests pin the three guarantees:

  * the entry is signed with agent + session (AC-01)
  * displacing another session's state is declared, not silenced (AC-02/03)
  * a lone session produces no spurious warning (AC-08)
"""

from __future__ import annotations

import re
from pathlib import Path

from arqux.handlers.cortex.checkpoint import checkpoint_handler
from arqux.permissions import ROLE_GOVERNOR, PermissionContext

BRAIN_FIXTURE = """$0

$1: ACTIVE_CONTEXT

WRK:current{phase:"current", current:"previo", fcs:"foco previo", obj:"objetivo previo"}

$2: DONE
"""


def _brain(project: Path) -> Path:
    return project / ".arqux" / "brain.cortex"


def _mkproject(tmp_path: Path) -> Path:
    proj = tmp_path / "proj"
    (proj / ".arqux").mkdir(parents=True)
    _brain(proj).write_text(BRAIN_FIXTURE, encoding="utf-8")
    return proj


def _wrk(project: Path) -> str:
    text = _brain(project).read_text(encoding="utf-8")
    match = re.search(r"^WRK:current\{.*?\}$", text, re.MULTILINE)
    assert match, "WRK:current must exist"
    return match.group(0)


def test_checkpoint_signs_entry_with_agent_and_ses(tmp_path: Path) -> None:
    """AC-01: the stored entry names its writer."""
    proj = _mkproject(tmp_path)
    ctx = PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR)

    out = checkpoint_handler("fcs:mi foco, obj:mi objetivo", path=str(proj), ctx=ctx)

    assert out.profile == "OUT-WORK", out
    assert out.fields["agent"] == "alfred"
    assert out.fields["verified"] is True
    entry = _wrk(proj)
    assert 'agent:"alfred"' in entry or "agent:alfred" in entry
    assert "ses:" in entry


def test_no_warning_when_alone(tmp_path: Path) -> None:
    """AC-08: a single session must not produce noise."""
    proj = _mkproject(tmp_path)
    ctx = PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR)

    out = checkpoint_handler("fcs:a, obj:b", path=str(proj), ctx=ctx)

    assert out.profile == "OUT-WORK", out
    assert "warning" not in out.fields


def test_displacing_another_session_is_declared(tmp_path: Path, monkeypatch) -> None:
    """AC-02/AC-03: the write happens, but it stops being silent."""
    proj = _mkproject(tmp_path)
    brain = _brain(proj)
    # Seed an entry owned by a different session.
    text = brain.read_text(encoding="utf-8")
    text = text.replace(
        'obj:"objetivo previo"}',
        'obj:"objetivo previo", ses:"SES-OTHER", updated:"2026-01-01T00:00:00Z"}',
    )
    brain.write_text(text, encoding="utf-8")

    ctx = PermissionContext(agent_id="heimdall", role=ROLE_GOVERNOR)

    # The fixture brain has no session registry, so current_session_ref returns
    # "" — pin a concrete session to make the displacement observable.
    import arqux.handlers.cortex.checkpoint as cp

    monkeypatch.setattr(cp, "_resolve_writer_identity", lambda root, ctx: ("heimdall", "SES-MINE"))

    out = checkpoint_handler("fcs:mi foco, obj:mi objetivo", path=str(proj), ctx=ctx)

    assert out.profile == "OUT-WORK", out  # the write must not be blocked
    assert out.fields["previous_owner"] == "SES-OTHER"
    assert out.fields["previous_updated"] == "2026-01-01T00:00:00Z"
    assert "warning" in out.fields
    assert "SES-OTHER" in out.fields["warning"]
    # And the stored entry is now signed by this session.
    assert "SES-MINE" in _wrk(proj)


def test_legacy_entry_without_signature_still_readable(tmp_path: Path) -> None:
    """AC-06: historical entries have no agent/ses and must not break reads."""
    proj = _mkproject(tmp_path)  # fixture entry has no agent/ses
    ctx = PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR)

    out = checkpoint_handler("fcs:nuevo, obj:nuevo", path=str(proj), ctx=ctx)

    assert out.profile == "OUT-WORK", out
    # No previous owner recorded -> no displacement claim invented.
    assert "previous_owner" not in out.fields


def test_checkpoint_rejects_unverified_write(tmp_path: Path, monkeypatch) -> None:
    """AC-04: an ok from the writer is not evidence; the re-read decides."""
    proj = _mkproject(tmp_path)
    ctx = PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR)

    import arqux.handlers.cortex.checkpoint as cp

    # A writer that reports success but stores nothing.
    monkeypatch.setattr(cp, "crud_update", lambda *a, **k: None)
    monkeypatch.setattr(cp, "_write_wrk_entry", lambda *a, **k: None)

    out = checkpoint_handler("fcs:x, obj:y", path=str(proj), ctx=ctx)

    assert out.profile == "OUT-ERROR", out
    assert out.fields["code"] == "WRK_NOT_VERIFIED"
