"""BLP-006 — reopened sessions keep brain and timelog coherent, and a pending
close never fails open for ``until=session_end`` grants.

Covers CA-01 (reopen state open in both stores, visible to vault/portal),
CA-02 (cycles preserve intervals without double counting) and CA-03 (pending
close warns and the grant expires fail-closed from the brain SES state).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux import timelog_store, vault
from arqux.execution import mint_execution_key
from arqux.handlers.session import close, context_set
from arqux.permissions import PermissionContext
from arqux.session_identity import get_session, open_session
from arqux.timelog_control import union_seconds


def _ctx(key: str, agent: str = "test-governor") -> PermissionContext:
    return PermissionContext(agent_id=agent, role="governor", execution_key=key)


def _block(root: Path, sid: str) -> dict:
    session = get_session(root, sid)
    document = timelog_store.load(root, sid, opened_at=session.get("date", ""))
    return document["blocks"].get(f"session_{sid}", {})


def _open_via_handler(env):
    key = mint_execution_key()
    ctx = _ctx(key)
    out = context_set(project="test-proj", scope="CYCLE-TEST",
                      path=str(env.ws_root), ctx=ctx)
    assert out.profile == "OUT-WORK", out
    return key, ctx, out.fields["session_ref"]


@pytest.fixture
def vault_env(arqux_env, monkeypatch, tmp_path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    vault.init_vault(arqux_env.proj_root)
    vault.set_secret(arqux_env.proj_root, "TEST_A", "value-a")
    return arqux_env


class TestReopenCoherence:
    """CA-01: open->close->reopen leaves brain and timelog open."""

    def test_reopen_reports_open_in_brain_timelog_and_vault(self, arqux_env) -> None:
        from arqux.serve_ui import _project_sessions_payload

        key, ctx, sid = _open_via_handler(arqux_env)
        assert get_session(arqux_env.proj_root, sid)["state"] == "open"
        assert _block(arqux_env.proj_root, sid)["state"] == "open"

        closed = close(summary="first pass", path=str(arqux_env.proj_root), ctx=ctx)
        assert closed.profile == "OUT-WORK", closed
        assert get_session(arqux_env.proj_root, sid)["state"] == "closed"
        assert _block(arqux_env.proj_root, sid)["state"] == "closed"

        reopened = context_set(
            project="test-proj", scope="CYCLE-TEST", intent="resumed",
            session_ref=sid, path=str(arqux_env.ws_root), ctx=ctx,
        )
        assert reopened.profile == "OUT-WORK", reopened
        assert reopened.fields["session_ref"] == sid
        assert get_session(arqux_env.proj_root, sid)["state"] == "open"
        assert _block(arqux_env.proj_root, sid)["state"] == "open"
        assert vault._session_state(arqux_env.proj_root, sid) == "open"
        listed = {s["id"] for s in vault.open_sessions_in_scope(arqux_env.proj_root)}
        assert sid in listed
        payload = _project_sessions_payload(
            arqux_env.ws_root, {"project": "test-proj"}
        )
        assert sid in {s["id"] for s in payload["sessions"]}

    def test_reopen_from_another_execution_stays_coherent(self, arqux_env) -> None:
        key, ctx, sid = _open_via_handler(arqux_env)
        assert close(summary="done", path=str(arqux_env.proj_root),
                     ctx=ctx).profile == "OUT-WORK"

        other = _ctx(mint_execution_key())
        reopened = context_set(
            project="test-proj", scope="CYCLE-TEST", intent="resumed",
            session_ref=sid, path=str(arqux_env.ws_root), ctx=other,
        )
        assert reopened.profile == "OUT-WORK", reopened
        assert get_session(arqux_env.proj_root, sid)["state"] == "open"
        assert _block(arqux_env.proj_root, sid)["state"] == "open"
        assert get_session(arqux_env.proj_root, sid)["execution"] == other.execution_key


class TestIntervalPreservation:
    """CA-02: cycles preserve intervals and totals never double-count."""

    def test_full_handler_cycle_preserves_intervals_in_both_stores(self, arqux_env) -> None:
        key, ctx, sid = _open_via_handler(arqux_env)
        assert close(summary="cycle 1", path=str(arqux_env.proj_root),
                     ctx=ctx).profile == "OUT-WORK"
        reopened = context_set(
            project="test-proj", scope="CYCLE-TEST", intent="resumed",
            session_ref=sid, path=str(arqux_env.ws_root), ctx=ctx,
        )
        assert reopened.profile == "OUT-WORK", reopened
        reopened_block = _block(arqux_env.proj_root, sid)
        assert reopened_block["state"] == "open"
        assert reopened_block["intervals"].endswith("/]")
        assert reopened_block["intervals"].count("[") == 2

        assert close(summary="cycle 2", path=str(arqux_env.proj_root),
                     ctx=ctx).profile == "OUT-WORK"
        stored = get_session(arqux_env.proj_root, sid)
        assert stored["state"] == "closed"
        assert stored["intervals"].count("[") == 2
        assert "/]" not in stored["intervals"]
        final_block = _block(arqux_env.proj_root, sid)
        assert final_block["state"] == "closed"
        assert final_block["intervals"].count("[") == 2
        assert "/]" not in final_block["intervals"]
        # The current segment pair is the latest interval, not the first one.
        assert f'[{final_block["start"]}/{final_block["end"]}]' in final_block["intervals"]

    def test_reopen_preserves_intervals_and_totals_without_double_count(
        self, arqux_env
    ) -> None:
        session = open_session(
            arqux_env.proj_root, agent="test-governor", project="test-proj",
            execution=mint_execution_key(),
        )
        sid = session["session_id"]
        opened_at = session["date"]
        root = arqux_env.proj_root
        timelog_store.open_block(root, sid, operation_ref="T-1.1",
                                 start="2026-10-15T01:00:00Z")
        timelog_store.close_block(root, sid, operation_ref="T-1.1",
                                  end="2026-10-15T02:00:00Z")
        document = timelog_store.load(root, sid, opened_at=opened_at)
        assert "intervals" not in document["blocks"]["T_1.1"]

        timelog_store.reopen_block(root, sid, operation_ref="T-1.1",
                                   start="2026-10-15T03:00:00Z")
        reopened = timelog_store.load(root, sid, opened_at=opened_at)["blocks"]["T_1.1"]
        assert reopened["state"] == "open"
        assert reopened["end"] == ""
        assert reopened["start"] == "2026-10-15T03:00:00Z"
        assert reopened["intervals"] == (
            "[2026-10-15T01:00:00Z/2026-10-15T02:00:00Z]"
            "[2026-10-15T03:00:00Z/]"
        )
        # Repeating a reopen on an open block is an idempotent no-op.
        again = timelog_store.reopen_block(root, sid, operation_ref="T-1.1",
                                           start="2026-10-15T09:99:99Z")
        assert again["applied"] is False

        timelog_store.close_block(root, sid, operation_ref="T-1.1",
                                  end="2026-10-15T03:30:00Z")
        closed = timelog_store.load(root, sid, opened_at=opened_at)["blocks"]["T_1.1"]
        assert closed["state"] == "closed"
        assert closed["intervals"] == (
            "[2026-10-15T01:00:00Z/2026-10-15T02:00:00Z]"
            "[2026-10-15T03:00:00Z/2026-10-15T03:30:00Z]"
        )
        # 1h + 30m = 5400s: neither the pair alone (1800) nor pair+intervals (7200).
        total = union_seconds([{**closed, "block_id": "T_1.1"}])
        assert total["total_seconds"] == 5400
        assert total["interval_count"] == 2

        # A legacy single-interval block keeps its historical shape and total.
        timelog_store.open_block(root, sid, operation_ref="T-2.1",
                                 start="2026-10-15T04:00:00Z")
        timelog_store.close_block(root, sid, operation_ref="T-2.1",
                                  end="2026-10-15T05:00:00Z")
        full = timelog_store.load(root, sid, opened_at=opened_at)
        assert "intervals" not in full["blocks"]["T_2.1"]
        combined = union_seconds([
            {**block, "block_id": name} for name, block in full["blocks"].items()
        ])
        assert combined["total_seconds"] == 5400 + 3600
        assert combined["interval_count"] == 3

        # Serialization round-trips the additive attribute deterministically.
        text = timelog_store.serialize_document(full)
        once = timelog_store.serialize_document(timelog_store.parse_document(text))
        twice = timelog_store.serialize_document(timelog_store.parse_document(once))
        assert once == twice
        assert timelog_store.parse_document(text)["blocks"]["T_1.1"]["intervals"]
        assert 'intervals:"[' in text

    def test_open_block_on_a_closed_block_reopens_it(self, arqux_env) -> None:
        session = open_session(
            arqux_env.proj_root, agent="test-governor", project="test-proj",
            execution=mint_execution_key(),
        )
        sid, opened_at = session["session_id"], session["date"]
        root = arqux_env.proj_root
        timelog_store.open_block(root, sid, operation_ref="T-3.1",
                                 start="2026-10-15T01:00:00Z")
        timelog_store.close_block(root, sid, operation_ref="T-3.1",
                                  end="2026-10-15T02:00:00Z")
        result = timelog_store.open_block(root, sid, operation_ref="T-3.1",
                                          start="2026-10-15T03:00:00Z")
        assert result["applied"] is True
        block = timelog_store.load(root, sid, opened_at=opened_at)["blocks"]["T_3.1"]
        assert block["state"] == "open"
        assert block["intervals"].count("[") == 2


class TestPendingCloseFailClosed:
    """CA-03: pending close warns and session_end grants expire fail-closed."""

    @pytest.mark.parametrize("kind", ["timelog_error", "unknown_operation"])
    def test_pending_close_warns_and_grant_expires(self, vault_env, monkeypatch,
                                                   kind) -> None:
        env = vault_env
        key, ctx, sid = _open_via_handler(env)
        root = env.proj_root
        grant = vault.add_grant(root, "TEST_A", "alfred", purpose="session-bound",
                                until="session_end", session_ref=sid)
        assert vault.grant_status(grant, root) == "active"

        def boom(*_args, **_kwargs):
            if kind == "unknown_operation":
                raise timelog_store.UnknownOperation(f"session:{sid}")
            raise timelog_store.TimelogError("simulated timelog failure")

        monkeypatch.setattr(timelog_store, "close_block", boom)

        closed = close(summary="pending close", path=str(root), ctx=ctx)
        assert closed.profile == "OUT-WORK", closed
        lifecycle = closed.fields["lifecycle"]
        assert lifecycle["status"] == "pending"
        assert lifecycle.get("warning", "").startswith("TIMELOG_PENDING")
        assert any(w.startswith("TIMELOG_PENDING:")
                   for w in closed.fields["warnings"])
        # The brain closed while the timelog annotation stayed open (pending).
        assert get_session(root, sid)["state"] == "closed"
        assert _block(root, sid)["state"] == "open"

        # Fail-closed: the brain SES state expires the grant.
        assert vault._session_brain_closed(root, sid) is True
        assert vault.grant_status(grant, root) == "expired"
        assert vault.find_grant(root, "alfred", "TEST_A") is None
        assert vault.list_grants(root) == []
        assert sid not in {s["id"] for s in vault.open_sessions_in_scope(root)}
        # A new session_end grant is refused while timelog says open but brain closed.
        with pytest.raises(vault.VaultError) as exc:
            vault.add_grant(root, "TEST_A", "alfred", purpose="after pending",
                            until="session_end", session_ref=sid)
        assert exc.value.code == "VAULT_GRANT_INVALID"

    def test_legacy_without_brain_entry_falls_back_to_timelog(self, vault_env) -> None:
        env = vault_env
        root = env.proj_root
        assert vault._session_brain_closed(root, "SES999") is False
        timelog_dir = root / ".arqux" / "timelog"
        timelog_dir.mkdir(parents=True, exist_ok=True)
        (timelog_dir / "SES005_20260101_000000.cortex").write_text(
            'ACT:session_SES005{start:"2026-01-01T00:00:00Z",end:"",state:"open"}\n',
            encoding="utf-8",
        )
        assert vault._session_brain_closed(root, "SES005") is False
        grant = vault.add_grant(root, "TEST_A", "alfred", purpose="legacy",
                                until="session_end", session_ref="SES005")
        assert vault.grant_status(grant, root) == "active"


class TestReopenRollback:
    """R-02: a timelog that refuses to reopen rolls the brain entry back."""

    def test_failed_timelog_reopen_rolls_back_brain(self, arqux_env, monkeypatch) -> None:
        key, ctx, sid = _open_via_handler(arqux_env)
        assert close(summary="done", path=str(arqux_env.proj_root),
                     ctx=ctx).profile == "OUT-WORK"
        before = get_session(arqux_env.proj_root, sid)
        assert before["state"] == "closed"

        def boom(*_args, **_kwargs):
            raise timelog_store.TimelogError("simulated reopen failure")

        monkeypatch.setattr(timelog_store, "reopen_block", boom)
        reopened = context_set(
            project="test-proj", scope="CYCLE-TEST", intent="resumed",
            session_ref=sid, path=str(arqux_env.ws_root), ctx=ctx,
        )
        assert reopened.profile == "OUT-ERROR", reopened
        assert reopened.fields["code"] == "SESSION_TIMELOG_REOPEN_FAILED"
        after = get_session(arqux_env.proj_root, sid)
        assert after["state"] == "closed"
        assert after["closed"] == before["closed"]
        assert after["intervals"] == before["intervals"]
        assert _block(arqux_env.proj_root, sid)["state"] == "closed"
