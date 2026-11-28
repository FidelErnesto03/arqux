"""BLP-006 H-01 — every write path signs, including the ones nobody exercised.

Heimdall's audit found the gap: the two original fixtures always seeded a
``WRK:current``, so all tests ran through the *update* path. The raw writer
(``_write_wrk_entry``) was never entered, and it was:
  * missing schema-required fields (survive) -> cortex_write rejected it,
  * missing authorship -> the verifier could never confirm it,
  * appending the entry outside ACTIVE_CONTEXT when the slot was empty,
so the write "succeeded" while being invisible to every section-based reader.

These tests drive all three paths on a REAL initialized brain.
"""

from __future__ import annotations

import re
from pathlib import Path

import arqux.handlers.cortex.checkpoint as cp
from arqux.handlers.project import init_project
from arqux.handlers.workspace import init_workspace
from arqux.permissions import ROLE_GOVERNOR, PermissionContext
from arqux.state import crud_read


def _fresh_project(tmp_path: Path) -> tuple[Path, PermissionContext]:
    ws = tmp_path / "ws"
    proj = ws / "proj"
    proj.mkdir(parents=True)
    gov = PermissionContext(agent_id="auditor", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    init_project(name="proj", path=str(proj), ctx=gov)
    return proj, gov


def _entry(proj: Path) -> str:
    text = (proj / ".arqux" / "brain.cortex").read_text(encoding="utf-8")
    found = re.search(r"^WRK:current\{[^}]*\}", text, re.MULTILINE)
    return found.group(0) if found else ""


def _section_entry(proj: Path) -> list[dict]:
    """The entry as a SECTION-AWARE reader sees it."""
    brain = proj / ".arqux" / "brain.cortex"
    return crud_read(brain, "$7/WRK:current").get("entries") or []


class TestRawWritePath:
    """The path that was never exercised before the audit."""

    def test_creation_when_slot_is_empty(self, tmp_path: Path) -> None:
        """No WRK:current at all: the entry must be created INSIDE the section."""
        proj, gov = _fresh_project(tmp_path)
        brain = proj / ".arqux" / "brain.cortex"
        brain.write_text(
            "\n".join(
                line for line in brain.read_text(encoding="utf-8").splitlines()
                if not line.strip().startswith("WRK:current")
            ),
            encoding="utf-8",
        )
        assert _entry(proj) == "", "precondition: no WRK:current"

        out = cp.checkpoint_handler("fcs:nuevo, obj:objetivo", path=str(proj), ctx=gov)

        assert out.profile == "OUT-WORK", out
        entry = _entry(proj)
        assert 'fcs:"nuevo"' in entry
        assert "agent:" in entry
        # The decisive part: a section-aware reader must SEE it.
        assert len(_section_entry(proj)) == 1, (
            "the entry landed outside ACTIVE_CONTEXT — invisible to readers"
        )

    def test_fallback_when_update_raises(self, tmp_path: Path, monkeypatch) -> None:
        """crud_update blows up: the raw path must still write and sign."""
        proj, gov = _fresh_project(tmp_path)

        def _boom(*_a, **_k):
            raise RuntimeError("simulated crud_update failure")

        monkeypatch.setattr(cp, "crud_update", _boom)

        out = cp.checkpoint_handler("fcs:respaldo, obj:objetivo", path=str(proj), ctx=gov)

        assert out.profile == "OUT-WORK", out
        entry = _entry(proj)
        assert 'fcs:"respaldo"' in entry
        assert "agent:" in entry
        assert len(_section_entry(proj)) == 1

    def test_raw_line_satisfies_the_schema(self, tmp_path: Path) -> None:
        """A rejected line means the handler lied. The write must be accepted."""
        proj, gov = _fresh_project(tmp_path)
        brain = proj / ".arqux" / "brain.cortex"
        brain.write_text(
            "\n".join(
                line for line in brain.read_text(encoding="utf-8").splitlines()
                if not line.strip().startswith("WRK:current")
            ),
            encoding="utf-8",
        )

        out = cp.checkpoint_handler("fcs:x, obj:y", path=str(proj), ctx=gov)

        # WRK_NOT_VERIFIED here would mean cortex_write rejected our own line.
        assert out.fields.get("code") != "WRK_NOT_VERIFIED", out
        entry = _entry(proj)
        for required in ("phase:", "blocked:", "survive:"):
            assert required in entry, f"schema field missing: {required}"


class TestWriteErrorIsSurfaced:
    """A discarded writer error is how 'ok' became meaningless."""

    def test_writer_error_reaches_the_caller(self, tmp_path: Path, monkeypatch) -> None:
        proj, gov = _fresh_project(tmp_path)

        def _rejecting_writer(*_a, **_k):
            return {"error": "Validation failed (simulated)", "diagnostics": "[]"}

        monkeypatch.setattr(cp, "_write_wrk_entry", _rejecting_writer)
        monkeypatch.setattr(
            cp, "crud_read",
            lambda *a, **k: {"entries": []},  # force the create path
        )

        out = cp.checkpoint_handler("fcs:x, obj:y", path=str(proj), ctx=gov)

        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "WRK_NOT_VERIFIED"
        assert "simulated" in str(out.fields.get("writer_error", ""))
