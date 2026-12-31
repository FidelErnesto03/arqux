"""BLP-018 — open_session(resumed) closes the ownership/state TOCTOU under lock.

The resumed branch of ``open_session`` re-reads the SES entry and performs the
bind/reopen inside ONE critical section: session lock (``.sessions.lock``) then
brain lock. ``close_session`` takes the same session lock first, so a close or
takeover cannot interleave between the state check and the bind.
"""

from __future__ import annotations

import multiprocessing as mp
import threading

import pytest

import arqux.session_identity as session_identity
from arqux.brain_paths import brain_lock_path
from arqux.concurrency import reentrant_file_lock
from arqux.core.state._crud import crud_delete, crud_update
from arqux.execution import mint_execution_key
from arqux.permissions import PermissionContext
from arqux.session_identity import (
    SessionOwnedByOther,
    _session_section,
    brain_path,
    close_session,
    get_session,
    lock_path,
    open_session,
)


def _open(arqux_env, *, agent: str = "test-governor", key: str | None = None):
    return open_session(
        arqux_env.proj_root, agent=agent, project="test-proj",
        execution=key or mint_execution_key(), scope="CYCLE-A",
    )


def _lock_held(path) -> bool:
    try:
        with reentrant_file_lock(path, timeout=0.2):
            return False
    except TimeoutError:
        return True


def _assert_consistent(stored: dict, *, expected_execution: str | None = None) -> None:
    assert stored["state"] in ("open", "closed")
    assert stored["intervals"].count("[") == stored["intervals"].count("]")
    if stored["state"] == "open":
        assert stored["intervals"].endswith("/]"), stored["intervals"]
    else:
        assert stored["closed"], stored
        assert not stored["intervals"].endswith("/]"), stored["intervals"]
    if expected_execution is not None:
        assert stored["execution"] == expected_execution


class TestResumedCriticalSection:
    def test_resumed_holds_session_and_brain_locks_during_bind(
        self, arqux_env, monkeypatch
    ):
        session = _open(arqux_env)
        key_b = mint_execution_key()
        entered, release = threading.Event(), threading.Event()
        original_bind = session_identity._bind

        def blocked_bind(*args, **kwargs):
            entered.set()
            release.wait(timeout=10)
            return original_bind(*args, **kwargs)

        monkeypatch.setattr(session_identity, "_bind", blocked_bind)
        outcome: dict = {}

        def worker() -> None:
            try:
                outcome["session"] = open_session(
                    arqux_env.proj_root, agent="test-governor", project="test-proj",
                    execution=key_b, scope="CYCLE-A", intent="resumed",
                    session_ref=session["session_id"],
                )
            except BaseException as exc:  # noqa: BLE001
                outcome["error"] = exc

        thread = threading.Thread(target=worker)
        thread.start()
        try:
            assert entered.wait(timeout=10), "resumed never reached _bind"
            assert _lock_held(lock_path(arqux_env.proj_root)), (
                "resumed did not hold .sessions.lock while binding"
            )
            assert _lock_held(brain_lock_path(arqux_env.proj_root)), (
                "resumed did not hold brain_lock while binding"
            )
        finally:
            release.set()
            thread.join(timeout=10)
        assert not thread.is_alive(), "resumed deadlocked on re-entrant locks"
        assert "error" not in outcome, outcome.get("error")
        assert outcome["session"]["state"] == "open"
        stored = get_session(arqux_env.proj_root, session["session_id"])
        _assert_consistent(stored, expected_execution=key_b)

    def test_close_waits_for_the_resumed_critical_section(
        self, arqux_env, monkeypatch
    ):
        session = _open(arqux_env)
        key_b = mint_execution_key()
        bind_entered, bind_release = threading.Event(), threading.Event()
        close_entered = threading.Event()
        original_bind = session_identity._bind
        original_close_locked = session_identity._close_locked

        def blocked_bind(*args, **kwargs):
            bind_entered.set()
            bind_release.wait(timeout=10)
            return original_bind(*args, **kwargs)

        def observed_close_locked(*args, **kwargs):
            close_entered.set()
            return original_close_locked(*args, **kwargs)

        monkeypatch.setattr(session_identity, "_bind", blocked_bind)
        monkeypatch.setattr(
            session_identity, "_close_locked", observed_close_locked,
        )
        outcome: dict = {}

        def resume_worker() -> None:
            try:
                outcome["session"] = open_session(
                    arqux_env.proj_root, agent="test-governor", project="test-proj",
                    execution=key_b, scope="CYCLE-A", intent="resumed",
                    session_ref=session["session_id"],
                )
            except BaseException as exc:  # noqa: BLE001
                outcome["resume_error"] = exc

        def close_worker() -> None:
            try:
                outcome["closed"] = close_session(
                    arqux_env.proj_root, session["session_id"],
                    agent="test-governor", summary="race close",
                )
            except BaseException as exc:  # noqa: BLE001
                outcome["close_error"] = exc

        resume = threading.Thread(target=resume_worker)
        close = threading.Thread(target=close_worker)
        resume.start()
        try:
            assert bind_entered.wait(timeout=10)
            close.start()
            assert not close_entered.wait(timeout=0.3), (
                "close entered while resume still held the critical section"
            )
            bind_release.set()
            resume.join(timeout=10)
            close.join(timeout=10)
        finally:
            bind_release.set()
            resume.join(timeout=5)
            if close.is_alive():
                close.join(timeout=5)
        assert not resume.is_alive() and not close.is_alive()
        assert "resume_error" not in outcome, outcome.get("resume_error")
        assert "close_error" not in outcome, outcome.get("close_error")
        assert outcome["session"]["state"] == "open"
        assert outcome["closed"]["state"] == "closed"
        stored = get_session(arqux_env.proj_root, session["session_id"])
        assert stored["state"] == "closed"
        assert stored["closed"]
        assert stored["execution"] == key_b
        assert "/]" not in stored["intervals"]


class TestRereadUnderLock:
    def test_resumed_rechecks_state_and_reopens_a_closed_session(self, arqux_env):
        session = _open(arqux_env)
        key_b = mint_execution_key()
        started = threading.Event()
        outcome: dict = {}

        def worker() -> None:
            started.set()
            try:
                outcome["session"] = open_session(
                    arqux_env.proj_root, agent="test-governor", project="test-proj",
                    execution=key_b, scope="CYCLE-A", intent="resumed",
                    session_ref=session["session_id"],
                )
            except BaseException as exc:  # noqa: BLE001
                outcome["error"] = exc

        # Hold the session lock: the resumed call cannot read state yet.
        with reentrant_file_lock(lock_path(arqux_env.proj_root)):
            thread = threading.Thread(target=worker)
            thread.start()
            assert started.wait(timeout=5)
            closed = close_session(
                arqux_env.proj_root, session["session_id"],
                agent="test-governor", summary="interleaved before lock",
            )
            assert closed["state"] == "closed"
        thread.join(timeout=10)
        assert not thread.is_alive()
        assert "error" not in outcome, outcome.get("error")
        assert outcome["session"]["state"] == "open"
        stored = get_session(arqux_env.proj_root, session["session_id"])
        assert stored["state"] == "open"
        assert stored["execution"] == key_b
        assert stored["intervals"].count("[") == 2
        assert stored["intervals"].endswith("/]")

    def test_resumed_rechecks_ownership_and_refuses_changed_owner(self, arqux_env):
        session = _open(arqux_env)
        key_b = mint_execution_key()
        started = threading.Event()
        outcome: dict = {}

        def worker() -> None:
            started.set()
            try:
                outcome["session"] = open_session(
                    arqux_env.proj_root, agent="other-agent", project="test-proj",
                    execution=key_b, scope="CYCLE-A", intent="resumed",
                    session_ref=session["session_id"],
                )
            except BaseException as exc:  # noqa: BLE001
                outcome["error"] = exc

        brain = brain_path(arqux_env.proj_root)
        section = _session_section(brain)
        with reentrant_file_lock(lock_path(arqux_env.proj_root)):
            thread = threading.Thread(target=worker)
            thread.start()
            assert started.wait(timeout=5)
            crud_update(
                brain, f"{section}/SES:{session['session_id']}",
                set_={"agent": "alfred"}, force=True,
            )
        thread.join(timeout=10)
        assert not thread.is_alive()
        assert isinstance(outcome.get("error"), SessionOwnedByOther), outcome
        stored = get_session(arqux_env.proj_root, session["session_id"])
        assert stored["agent"] == "alfred"
        assert stored["execution"] == session["execution"]

    def test_resumed_reports_not_found_when_entry_disappears_under_lock(
        self, arqux_env
    ):
        session = _open(arqux_env)
        key_b = mint_execution_key()
        started = threading.Event()
        outcome: dict = {}

        def worker() -> None:
            started.set()
            try:
                outcome["session"] = open_session(
                    arqux_env.proj_root, agent="test-governor", project="test-proj",
                    execution=key_b, scope="CYCLE-A", intent="resumed",
                    session_ref=session["session_id"],
                )
            except BaseException as exc:  # noqa: BLE001
                outcome["error"] = exc

        brain = brain_path(arqux_env.proj_root)
        section = _session_section(brain)
        with reentrant_file_lock(lock_path(arqux_env.proj_root)):
            thread = threading.Thread(target=worker)
            thread.start()
            assert started.wait(timeout=5)
            crud_delete(
                brain, f"{section}/SES:{session['session_id']}", force=True,
            )
        thread.join(timeout=10)
        assert not thread.is_alive()
        error = outcome.get("error")
        assert isinstance(error, ValueError), outcome
        assert str(error) == "SESSION_NOT_FOUND"


class TestConcurrentRace:
    def test_concurrent_resumed_and_close_stay_consistent(self, arqux_env):
        session = _open(arqux_env)
        sid = session["session_id"]
        errors: list[tuple[str, BaseException]] = []

        for i in range(7):
            key_b = mint_execution_key()
            barrier = threading.Barrier(2)

            def resume_worker(idx=i, key=key_b, gate=barrier) -> None:
                try:
                    gate.wait(timeout=5)
                    open_session(
                        arqux_env.proj_root, agent="test-governor",
                        project="test-proj", execution=key, scope="CYCLE-A",
                        intent="resumed", session_ref=sid,
                    )
                except BaseException as exc:  # noqa: BLE001
                    errors.append((f"resume-{idx}", exc))

            def close_worker(idx=i, gate=barrier) -> None:
                try:
                    gate.wait(timeout=5)
                    close_session(
                        arqux_env.proj_root, sid, agent="test-governor",
                        summary=f"race close {idx}",
                    )
                except BaseException as exc:  # noqa: BLE001
                    errors.append((f"close-{idx}", exc))

            threads = [
                threading.Thread(target=resume_worker),
                threading.Thread(target=close_worker),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=15)
                assert not thread.is_alive(), "resumed/close deadlocked"
        assert not errors, errors
        _assert_consistent(get_session(arqux_env.proj_root, sid))

    def test_concurrent_resumed_with_takeover_and_close_stay_consistent(
        self, arqux_env
    ):
        session = _open(arqux_env, agent="test-governor")
        sid = session["session_id"]
        errors: list[tuple[str, BaseException]] = []

        for i in range(5):
            key_b = mint_execution_key()
            barrier = threading.Barrier(2)

            def takeover_worker(idx=i, key=key_b, gate=barrier) -> None:
                try:
                    gate.wait(timeout=5)
                    open_session(
                        arqux_env.proj_root, agent="other-agent",
                        project="test-proj", execution=key, scope="CYCLE-A",
                        intent="resumed", session_ref=sid, takeover=True,
                        ctx=PermissionContext(
                            agent_id="alfred", role="governor",
                            execution_key=key,
                        ),
                    )
                except BaseException as exc:  # noqa: BLE001
                    errors.append((f"takeover-{idx}", exc))

            def close_worker(idx=i, gate=barrier) -> None:
                try:
                    gate.wait(timeout=5)
                    close_session(
                        arqux_env.proj_root, sid, agent="other-agent",
                        summary=f"takeover race {idx}",
                    )
                except BaseException as exc:  # noqa: BLE001
                    errors.append((f"close-{idx}", exc))

            threads = [
                threading.Thread(target=takeover_worker),
                threading.Thread(target=close_worker),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=15)
                assert not thread.is_alive(), "takeover/close deadlocked"
        assert not errors, errors
        _assert_consistent(get_session(arqux_env.proj_root, sid))


def _mp_resume_worker(project_root: str, sid: str, key: str, queue) -> None:  # pragma: no cover
    try:
        session = open_session(
            project_root, agent="test-governor", project="test-proj",
            execution=key, scope="CYCLE-A", intent="resumed", session_ref=sid,
        )
        queue.put(("resumed", session.get("state", ""), session.get("execution", "")))
    except BaseException as exc:  # noqa: BLE001
        queue.put(("resume-error", type(exc).__name__, str(exc)))


def _mp_close_worker(project_root: str, sid: str, queue) -> None:  # pragma: no cover
    try:
        session = close_session(
            project_root, sid, agent="test-governor", summary="mp race close",
        )
        queue.put(("closed", session.get("state", ""), session.get("execution", "")))
    except BaseException as exc:  # noqa: BLE001
        queue.put(("close-error", type(exc).__name__, str(exc)))


@pytest.mark.skipif(not hasattr(mp, "get_all_start_methods"), reason="no multiprocessing")
def test_resumed_and_close_across_processes_never_deadlock(arqux_env):
    session = _open(arqux_env)
    sid = session["session_id"]
    key_b = mint_execution_key()
    ctx = mp.get_context("spawn")
    queue = ctx.Queue()
    resume = ctx.Process(
        target=_mp_resume_worker,
        args=(str(arqux_env.proj_root), sid, key_b, queue),
    )
    closer = ctx.Process(
        target=_mp_close_worker,
        args=(str(arqux_env.proj_root), sid, queue),
    )
    resume.start()
    closer.start()
    results = [queue.get(timeout=30), queue.get(timeout=30)]
    for proc in (resume, closer):
        proc.join(timeout=30)
        assert proc.exitcode == 0, f"child exited with {proc.exitcode}"
    kinds = {row[0] for row in results}
    assert kinds == {"resumed", "closed"}, results
    stored = get_session(arqux_env.proj_root, sid)
    _assert_consistent(stored)


def test_worker_entrypoints_are_importable():
    """Spawn re-imports the module in the child; entrypoints stay module-level."""
    assert callable(_mp_resume_worker) and callable(_mp_close_worker)
