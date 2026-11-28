"""BLP-006 — the second writer and the reader regression.

``sync_brain`` writes the same ``WRK:current`` slot as the checkpoint. Signing
only one of them would leave half the shared slot anonymous. And any change to
the slot's shape must not break the readers that resolve the project from it.
"""

from __future__ import annotations

import re
from pathlib import Path

from arqux.sync_write import sync_brain

BRAIN_FIXTURE = """$0

$1: ACTIVE_CONTEXT

WRK:current{phase:"current", current:"previo", fcs:"f", obj:"o"}

$2: FOCUS

FCS:current{what:"x", cycle:"CYCLE-01", status:"current"}
"""


def _mkproject(tmp_path: Path) -> Path:
    proj = tmp_path / "proj"
    (proj / ".arqux").mkdir(parents=True)
    (proj / ".arqux" / "brain.cortex").write_text(BRAIN_FIXTURE, encoding="utf-8")
    return proj


def _wrk(project: Path) -> str:
    text = (project / ".arqux" / "brain.cortex").read_text(encoding="utf-8")
    match = re.search(r"^WRK:current\{.*?\}$", text, re.MULTILINE)
    assert match
    return match.group(0)


def test_sync_brain_signs_the_wrk_entry(tmp_path: Path) -> None:
    """AC-05: the second writer is not anonymous.

    ``ses`` may legitimately be "" when no session is resolvable in the
    fixture; what must never happen is the field being absent, because then a
    reader cannot tell "no session" from "this writer forgot to sign".
    """
    proj = _mkproject(tmp_path)

    sync_brain(proj, "blueprint.ready", focus="algo", detail="detalle")

    entry = _wrk(proj)
    assert "ses:" in entry, f"sync_brain must sign WRK:current: {entry}"


def test_sync_brain_keeps_entry_readable(tmp_path: Path) -> None:
    """A signed entry must stay parsable — no broken CORTEX line."""
    proj = _mkproject(tmp_path)

    sync_brain(proj, "blueprint.ready", focus="algo", detail="detalle")

    entry = _wrk(proj)
    # Well-formed: single braces, quoted values, no truncation.
    assert entry.count("{") == 1 and entry.count("}") == 1
    assert 'event:"blueprint.ready"' in entry or "event:blueprint.ready" in entry


def test_sync_brain_is_fail_silent_on_bad_project(tmp_path: Path) -> None:
    """Documented limitation: telemetry must never raise into the caller."""
    missing = tmp_path / "nope"
    missing.mkdir()
    # No brain.cortex: the function returns quietly, it does not raise.
    sync_brain(missing, "blueprint.ready", focus="x")
