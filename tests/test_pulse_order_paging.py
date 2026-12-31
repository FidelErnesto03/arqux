"""BLP-017 — deterministic PULSE order/pagination and session-anchored compaction.

The merged stream (legacy brain ``PULSE`` entries + session timelog ``$5 EVENTS``)
is ordered by the total key ``(ts_key, seq)``: events without timestamp sort
first (historical order) and ``seq`` — the event's position in the merged
stream — breaks every timestamp tie. Because the key is total, ``limit``/
``offset`` pages partition the stream without gaps or duplicates.

Compaction selects by session anchors: ``ses_ref`` membership, or — in the
deprecated positional rule — only entries that are unlabelled or declare the
session being compacted. A pulse from an interleaved concurrent session is
never retouched.
"""

from __future__ import annotations

_NO_DATE = object()


def _bootstrap_project(tmp_path, name: str = "pulse-order-test"):
    """Create a workspace + project with a cycle (no session timelogs)."""
    from arqux.handlers.cycle import create_cycle
    from arqux.handlers.project import init_project
    from arqux.handlers.workspace import init_workspace

    ws = tmp_path / "ws"
    ws.mkdir()
    init_workspace(path=str(ws))
    proj = ws / name
    proj.mkdir()
    init_project(name=name, path=str(proj))
    create_cycle(name="CYCLE-PULSE-ORD", path=str(proj))
    return proj


def _add_brain_pulse(
    proj,
    event_id: str,
    *,
    date: object = _NO_DATE,
    kind: str = "note",
    agent: str = "test",
    ses_ref: str = "",
    payload: str | None = None,
) -> None:
    """Write a legacy brain PULSE entry with an explicit (or absent) date."""
    from arqux.core.state._crud import crud_add, crud_section_id_for_title

    brain = proj / ".arqux" / "brain.cortex"
    section = crud_section_id_for_title(brain, "PULSE", fallback="$11")
    body = payload or event_id
    value: dict[str, str] = {
        "event": event_id,
        "task": "-",
        "kind": kind,
        "agent": agent,
        "result": body,
        "evidence": body,
    }
    if date is not _NO_DATE:
        value["date"] = str(date)
    if ses_ref:
        value["ses_ref"] = ses_ref
    crud_add(
        brain, section, "AUD", event_id.replace("-", "_"), value,
        create_section=True, section_title="PULSE", force=True,
    )


# ---------------------------------------------------------------------------
# CA-01 — total deterministic order (ts_key, seq) + stable limit/offset paging
# ---------------------------------------------------------------------------


class TestDeterministicOrder:
    def test_empty_ts_sorts_first_and_ties_follow_stream_order(self, tmp_path) -> None:
        from arqux.pulse import read_pulse_from_brain

        proj = _bootstrap_project(tmp_path)
        # Stream order: A 10:00, B empty ts, C 10:00, D 09:00, E missing ts, F 10:00
        _add_brain_pulse(proj, "E-0001", date="2026-12-11T10:00:00Z")
        _add_brain_pulse(proj, "E-0002", date="")
        _add_brain_pulse(proj, "E-0003", date="2026-12-11T10:00:00Z")
        _add_brain_pulse(proj, "E-0004", date="2026-12-11T09:00:00Z")
        _add_brain_pulse(proj, "E-0005", date=_NO_DATE)
        _add_brain_pulse(proj, "E-0006", date="2026-12-11T10:00:00Z")

        events = read_pulse_from_brain(proj, limit=None)
        # Empty timestamps first (in stream order), then real ts; equal ts keep
        # the merged stream order as tie-break.
        assert [e["id"] for e in events] == [
            "E-0002", "E-0005", "E-0004", "E-0001", "E-0003", "E-0006",
        ]
        assert [e["ts"] for e in events] == [
            "", "", "2026-12-11T09:00:00Z",
            "2026-12-11T10:00:00Z", "2026-12-11T10:00:00Z", "2026-12-11T10:00:00Z",
        ]

        # The order is total and repeatable: same stream -> same sequence.
        again = read_pulse_from_brain(proj, limit=None)
        assert [e["id"] for e in again] == [e["id"] for e in events]
        assert len({e["id"] for e in events}) == len(events)

    def test_limit_offset_pages_partition_the_stream(self, tmp_path) -> None:
        from arqux.pulse import read_pulse_from_brain

        proj = _bootstrap_project(tmp_path)
        stream = [
            ("E-0001", "2026-12-11T10:00:00Z"),
            ("E-0002", ""),
            ("E-0003", "2026-12-11T10:00:00Z"),
            ("E-0004", "2026-12-11T09:00:00Z"),
            ("E-0005", _NO_DATE),
            ("E-0006", "2026-12-11T10:00:00Z"),
            ("E-0007", "2026-12-11T09:00:00Z"),
        ]
        for eid, date in stream:
            _add_brain_pulse(proj, eid, date=date)

        full = [e["id"] for e in read_pulse_from_brain(proj, limit=None)]
        assert len(full) == len(set(full)) == 7

        pages = [read_pulse_from_brain(proj, limit=3, offset=o) for o in (0, 3, 6)]
        assert [len(page) for page in pages] == [3, 3, 1]
        seen = [e["id"] for page in pages for e in page]
        # Consecutive pages: no gaps, no duplicates, same total order.
        assert seen == full
        assert read_pulse_from_brain(proj, limit=3, offset=99) == []

    def test_legacy_and_timelog_events_share_one_total_order(
        self, arqux_env, monkeypatch,
    ) -> None:
        from arqux import pulse as pulse_mod
        from arqux.execution import mint_execution_key
        from arqux.session_identity import open_session

        key = mint_execution_key()
        session = open_session(arqux_env.proj_root, agent="test-governor",
                               project="test-proj", execution=key)
        sid = session["session_id"]

        times = iter([
            "2026-12-11T10:00:00Z",  # legacy L1
            "2026-12-11T09:00:00Z",  # legacy L2
            "2026-12-11T09:00:00Z",  # timelog T1 — ties with L2
            "2026-12-11T08:30:00Z",  # timelog T2
        ])
        monkeypatch.setattr(pulse_mod, "_now_iso", lambda: next(times))

        pulse_mod.append_pulse_to_brain(
            arqux_env.proj_root, event_id="E-0001", task_id="-", kind="note",
            agent="test", payload="L1",
        )
        pulse_mod.append_pulse_to_brain(
            arqux_env.proj_root, event_id="E-0002", task_id="-", kind="note",
            agent="test", payload="L2",
        )
        t1 = pulse_mod.record_pulse(
            arqux_env.proj_root, task_id="-", kind="note", agent="test",
            payload="T1", ses_ref=sid,
        )
        t2 = pulse_mod.record_pulse(
            arqux_env.proj_root, task_id="-", kind="note", agent="test",
            payload="T2", ses_ref=sid,
        )

        events = pulse_mod.read_pulse_from_brain(arqux_env.proj_root, limit=None)
        # Tie at 09:00 is broken by merged stream order (legacy before timelog).
        assert [e["id"] for e in events] == [t2, "E-0002", t1, "E-0001"]
        assert [e["ts"] for e in events] == [
            "2026-12-11T08:30:00Z",
            "2026-12-11T09:00:00Z",
            "2026-12-11T09:00:00Z",
            "2026-12-11T10:00:00Z",
        ]

        p1 = [e["id"] for e in pulse_mod.read_pulse_from_brain(
            arqux_env.proj_root, limit=2, offset=0)]
        p2 = [e["id"] for e in pulse_mod.read_pulse_from_brain(
            arqux_env.proj_root, limit=2, offset=2)]
        assert p1 + p2 == [t2, "E-0002", t1, "E-0001"]
        assert set(p1).isdisjoint(p2)

    def test_since_excludes_timestampless_events(self, tmp_path) -> None:
        from arqux.pulse import read_pulse_from_brain

        proj = _bootstrap_project(tmp_path)
        _add_brain_pulse(proj, "E-0001", date="")
        _add_brain_pulse(proj, "E-0002", date="2026-12-11T10:00:00Z")

        events = read_pulse_from_brain(
            proj, since="2026-12-11T00:00:00Z", limit=None,
        )
        assert [e["id"] for e in events] == ["E-0002"]


# ---------------------------------------------------------------------------
# CA-03 — read contract (fields) preserved
# ---------------------------------------------------------------------------


class TestReadContract:
    def test_returned_entry_fields_are_unchanged(self, tmp_path) -> None:
        from arqux.pulse import read_pulse_from_brain

        proj = _bootstrap_project(tmp_path)
        _add_brain_pulse(proj, "E-0001", date="", ses_ref="SES001")

        events = read_pulse_from_brain(proj, limit=None)
        assert len(events) == 1
        assert set(events[0]) == {
            "ts", "id", "task", "kind", "agent", "payload", "cycle", "ses_ref",
        }
        assert events[0]["ts"] == ""
        assert events[0]["ses_ref"] == "SES001"


# ---------------------------------------------------------------------------
# CA-02 — compaction by session anchors, concurrent session untouched
# ---------------------------------------------------------------------------


class TestAnchorCompaction:
    def test_membership_compaction_leaves_interleaved_session_untouched(
        self, tmp_path,
    ) -> None:
        from arqux.pulse import (
            append_pulse_to_brain,
            compact_session_pulse,
            read_pulse_from_brain,
        )

        proj = _bootstrap_project(tmp_path)
        # Interleave two concurrent sessions pulse by pulse.
        for i in range(1, 6):
            append_pulse_to_brain(
                proj, event_id=f"SES001-E{i:04d}", task_id="-", kind="note",
                agent="test", payload=f"mine-{i}", ses_ref="SES001",
            )
            append_pulse_to_brain(
                proj, event_id=f"SES002-E{i:04d}", task_id="-", kind="note",
                agent="test", payload=f"theirs-{i}", ses_ref="SES002",
            )
        for i in range(1, 3):
            append_pulse_to_brain(
                proj, event_id=f"E-{i:04d}", task_id="-", kind="note",
                agent="test", payload=f"legacy-{i}",
            )
        append_pulse_to_brain(
            proj, event_id="SES001-E0099", task_id="-", kind="session",
            agent="test", payload="close A", ses_ref="SES001",
        )

        result = compact_session_pulse(
            proj, session_id="SES001-E0099", agent_id="test", ses_ref="SES001",
        )
        assert result.get("compacted") is True, result
        assert result["selection"] == "membership"
        assert result.get("pruned") == 5
        assert "warning" not in result

        events = read_pulse_from_brain(proj, limit=None)
        remaining = {
            e["id"] for e in events if e.get("kind") != "pulse_compact"
        }
        foreign = {f"SES002-E{i:04d}" for i in range(1, 6)}
        legacy = {"E-0001", "E-0002"}
        assert foreign <= remaining
        assert legacy <= remaining
        assert "SES001-E0099" in remaining
        assert {f"SES001-E{i:04d}" for i in range(1, 6)}.isdisjoint(remaining)
        meta = [e for e in events if e.get("kind") == "pulse_compact"]
        assert meta and meta[0]["id"] == result["meta_event"]
        assert "pulse.compact ok" in meta[0]["payload"]

    def test_deprecated_positional_compaction_spares_foreign_session(
        self, tmp_path,
    ) -> None:
        from arqux.pulse import (
            append_pulse_to_brain,
            compact_session_pulse,
            read_pulse_from_brain,
        )

        proj = _bootstrap_project(tmp_path)
        for i in (1, 2):
            append_pulse_to_brain(
                proj, event_id=f"SES001-E{i:04d}", task_id="-", kind="note",
                agent="test", payload=f"mine-{i}", ses_ref="SES001",
            )
        # Concurrent session interleaved inside the positional window.
        for i in (1, 2, 3):
            append_pulse_to_brain(
                proj, event_id=f"SES002-E{i:04d}", task_id="-", kind="note",
                agent="test", payload=f"theirs-{i}", ses_ref="SES002",
            )
        for i in range(1, 6):
            append_pulse_to_brain(
                proj, event_id=f"E-{i:04d}", task_id="-", kind="note",
                agent="test", payload=f"legacy-{i}",
            )
        append_pulse_to_brain(
            proj, event_id="SES001-E0099", task_id="-", kind="session",
            agent="test", payload="close A", ses_ref="SES001",
        )

        prunable = {f"SES001-E{i:04d}" for i in (1, 2)} | {
            f"E-{i:04d}" for i in range(1, 6)
        }
        foreign = {f"SES002-E{i:04d}" for i in (1, 2, 3)}

        dry = compact_session_pulse(
            proj, session_id="SES001-E0099", agent_id="test", dry_run=True,
        )
        assert dry.get("dry_run") is True
        assert dry["selection"] == "positional"
        assert "deprecated" in dry["warning"] and "ses_ref" in dry["warning"]
        assert set(dry["entries_to_prune"]) == prunable
        assert foreign.isdisjoint(dry["entries_to_prune"])

        result = compact_session_pulse(
            proj, session_id="SES001-E0099", agent_id="test",
        )
        assert result.get("compacted") is True, result
        assert result["selection"] == "positional"
        assert "deprecated" in result["warning"]
        assert result.get("pruned") == 7

        events = read_pulse_from_brain(proj, limit=None)
        remaining = {
            e["id"] for e in events if e.get("kind") != "pulse_compact"
        }
        assert foreign <= remaining
        assert prunable.isdisjoint(remaining)
        assert "SES001-E0099" in remaining

    def test_unlabelled_close_never_prunes_labelled_pulses(self, tmp_path) -> None:
        from arqux.pulse import (
            append_pulse_to_brain,
            compact_session_pulse,
            read_pulse_from_brain,
        )

        proj = _bootstrap_project(tmp_path)
        for i in range(1, 6):
            append_pulse_to_brain(
                proj, event_id=f"E-{i:04d}", task_id="-", kind="note",
                agent="test", payload=f"legacy-{i}",
            )
        for i in (1, 2, 3):
            append_pulse_to_brain(
                proj, event_id=f"SES002-E{i:04d}", task_id="-", kind="note",
                agent="test", payload=f"theirs-{i}", ses_ref="SES002",
            )
        append_pulse_to_brain(
            proj, event_id="E-0099", task_id="-", kind="session",
            agent="test", payload="close unlabelled",
        )

        result = compact_session_pulse(proj, session_id="E-0099", agent_id="test")
        assert result.get("compacted") is True, result
        assert result["selection"] == "positional"
        assert "warning" in result
        assert result.get("pruned") == 5

        events = read_pulse_from_brain(proj, limit=None)
        remaining = {
            e["id"] for e in events if e.get("kind") != "pulse_compact"
        }
        assert {f"SES002-E{i:04d}" for i in (1, 2, 3)} <= remaining
        assert {f"E-{i:04d}" for i in range(1, 6)}.isdisjoint(remaining)
        assert "E-0099" in remaining


# ---------------------------------------------------------------------------
# BLP-020 / R4 — handler pulse.compact relays the deprecation warning
# ---------------------------------------------------------------------------


class TestHandlerPulseCompactWarning:
    def test_ok_without_ses_ref_relays_warning_and_keeps_fields(self, tmp_path) -> None:
        from arqux.handlers.session import pulse_compact

        proj = _bootstrap_project(tmp_path)
        for i in range(1, 7):
            _add_brain_pulse(proj, f"E-{i:04d}", date="2026-12-11T10:00:00Z")
        _add_brain_pulse(proj, "E-0007", date="2026-12-11T10:01:00Z", kind="session")

        out = pulse_compact(session_id="E-0007", path=str(proj))
        assert out.profile == "OUT-WORK", out
        assert "pulse.compact ok" in out.message
        assert out.fields["pruned"] == 6
        assert out.fields["entry_count"] == 6
        assert out.fields["lng_name"] == "session_E_0007"
        assert out.fields["meta_event"]
        assert out.fields["dry_run"] is False
        assert "BLP-017" in out.fields["warning"]
        assert "deprecated" in out.fields["warning"]

    def test_dry_run_without_ses_ref_relays_warning(self, tmp_path) -> None:
        from arqux.handlers.session import pulse_compact

        proj = _bootstrap_project(tmp_path)
        for i in range(1, 7):
            _add_brain_pulse(proj, f"E-{i:04d}", date="2026-12-11T10:00:00Z")
        _add_brain_pulse(proj, "E-0007", date="2026-12-11T10:01:00Z", kind="session")

        out = pulse_compact(session_id="E-0007", dry_run=True, path=str(proj))
        assert out.profile == "OUT-WORK", out
        assert out.fields["dry_run"] is True
        assert out.fields["entry_count"] == 6
        assert len(out.fields["entries_to_prune"]) == 6
        assert "deprecated" in out.fields["warning"]

    def test_skip_without_ses_ref_relays_warning(self, tmp_path) -> None:
        from arqux.handlers.session import pulse_compact

        proj = _bootstrap_project(tmp_path)
        for i in (1, 2):
            _add_brain_pulse(proj, f"E-{i:04d}", date="2026-12-11T10:00:00Z")
        _add_brain_pulse(proj, "E-0003", date="2026-12-11T10:01:00Z", kind="session")

        out = pulse_compact(session_id="E-0003", path=str(proj))
        assert out.profile == "OUT-WORK", out
        assert "pulse.compact skip" in out.message
        assert out.fields["entry_count"] == 2
        assert out.fields["dry_run"] is False
        assert "deprecated" in out.fields["warning"]

    def test_with_ses_ref_omits_warning(self, tmp_path) -> None:
        from arqux.handlers.session import pulse_compact

        proj = _bootstrap_project(tmp_path)
        for i in range(1, 7):
            _add_brain_pulse(
                proj, f"SES001-E{i:04d}", date="2026-12-11T10:00:00Z",
                ses_ref="SES001",
            )
        _add_brain_pulse(
            proj, "SES001-E0099", date="2026-12-11T10:01:00Z", kind="session",
            ses_ref="SES001",
        )

        out = pulse_compact(
            session_id="SES001-E0099", ses_ref="SES001", path=str(proj),
        )
        assert out.profile == "OUT-WORK", out
        assert out.fields["pruned"] == 6
        assert "warning" not in out.fields
