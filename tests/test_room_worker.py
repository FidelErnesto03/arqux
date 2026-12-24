from __future__ import annotations

import shlex
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from test_coordination_runs import setup

from arqux import coordination_store
from arqux.handlers.coordination import (
    room_create,
    room_message_list,
    room_message_send,
    run_create,
    session_participant_add,
)
from arqux.permissions import PermissionContext
from arqux.room_worker import WorkerError, run_worker


def _stub_harness(tmp_path: Path) -> str:
    script = tmp_path / "stub_harness.py"
    script.write_text(
        "import json, sys\n"
        "data = json.load(sys.stdin)\n"
        "trigger = data.get('trigger') or {}\n"
        "print('reply:' + data.get('identity', '') + ':' + str(trigger.get('body', '')))\n",
        encoding="utf-8",
    )
    return f"{sys.executable} {shlex.quote(str(script))}"


def _room(proj: Path, ses: str, gov: PermissionContext, **kwargs) -> str:
    created = room_create(ses, topic="worker", path=str(proj), ctx=gov, **kwargs)
    assert created.profile == "OUT-WORK", created
    return created.fields["room_id"]


def _requested_run(proj: Path, ses: str, gov: PermissionContext, owner: str, room_id: str) -> str:
    created = run_create(ses, owner, room_id=room_id, scope="scope", path=str(proj), ctx=gov)
    assert created.profile == "OUT-WORK", created
    return created.fields["run_id"]


def test_worker_requires_authenticated_identity_and_run(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    seshat = PermissionContext(agent_id="seshat", role="executor")
    rid = _room(proj, ses, gov)
    harness = _stub_harness(tmp_path)
    with pytest.raises(WorkerError) as run_exc:
        run_worker(rid, "jarvis", ses, harness, path=str(proj), ctx=jarvis, once=True, harness_timeout=5, lease_seconds=60)
    assert run_exc.value.code == "RUN_REQUIRED"
    with pytest.raises(WorkerError) as ctx_exc:
        run_worker(rid, "jarvis", ses, harness, path=str(proj), ctx=seshat, once=True, harness_timeout=5, lease_seconds=60)
    assert ctx_exc.value.code == "ACTOR_MISMATCH"
    run_id = _requested_run(proj, ses, gov, "jarvis", rid)
    with pytest.raises(WorkerError) as mismatch_exc:
        run_worker(rid, "jarvis", ses, harness, run_id="RUN999", path=str(proj), ctx=jarvis, once=True, harness_timeout=5, lease_seconds=60)
    assert mismatch_exc.value.code == "RUN_NOT_FOUND"
    assert run_id.startswith("RUN")


def test_worker_stub_activates_run_replies_cursor_and_restart(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    rid = _room(proj, ses, gov)
    run_id = _requested_run(proj, ses, gov, "jarvis", rid)
    seeded = room_message_send(
        rid, "hola", client_msg_id="seed-1", mentions="jarvis", path=str(proj), ctx=gov
    )
    assert seeded.profile == "OUT-WORK", seeded
    harness = _stub_harness(tmp_path)
    cursor_file = tmp_path / "jarvis.cursor"
    first = run_worker(
        rid, "jarvis", ses, harness, run_id=run_id, path=str(proj),
        cursor_file=str(cursor_file), ctx=jarvis, once=True,
        harness_timeout=5, lease_seconds=60,
    )
    assert first["ok"] is True, first
    assert first["published"] == 1
    assert int(cursor_file.read_text(encoding="utf-8")) == 1
    messages = room_message_list(rid, path=str(proj), ctx=gov).fields["messages"]
    assert [m["seq"] for m in messages] == [1, 2]
    assert messages[1]["identity_id"] == "jarvis"
    assert messages[1]["reply_to"] == 1
    assert messages[1]["body"] == "reply:jarvis:hola"
    assert messages[1]["run_id"] == run_id
    assert coordination_store.get_run(proj, run_id)["status"] == "active"

    second = run_worker(
        rid, "jarvis", ses, harness, run_id=run_id, path=str(proj),
        cursor_file=str(cursor_file), ctx=jarvis, once=True,
        harness_timeout=5, lease_seconds=60,
    )
    assert second["ok"] is True
    assert second["published"] == 0 and second["processed"] == 0
    assert len(room_message_list(rid, path=str(proj), ctx=gov).fields["messages"]) == 2


def test_worker_skips_nonaddressed_and_handles_custom_identity(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    custom = "hypatia_fixture"
    (proj / ".arqux" / "identities" / f"{custom}.cortex").write_text("stub", encoding="utf-8")
    assert session_participant_add(ses, custom, "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    custom_ctx = PermissionContext(agent_id=custom, role="executor")
    rid = _room(proj, ses, gov, max_consecutive=10)
    jarvis_run = _requested_run(proj, ses, gov, "jarvis", rid)
    custom_run = _requested_run(proj, ses, gov, custom, rid)
    harness = _stub_harness(tmp_path)
    assert room_message_send(rid, "para nadie", client_msg_id="seed-2", path=str(proj), ctx=gov).profile == "OUT-WORK"
    skipped = run_worker(
        rid, "jarvis", ses, harness, run_id=jarvis_run, path=str(proj),
        ctx=jarvis, once=True, harness_timeout=5, lease_seconds=60,
    )
    assert skipped["published"] == 0

    assert room_message_send(
        rid, "para custom", client_msg_id="seed-3", mentions=custom, path=str(proj), ctx=gov
    ).profile == "OUT-WORK"
    reply = run_worker(
        rid, custom, ses, harness, run_id=custom_run, path=str(proj),
        ctx=custom_ctx, once=True, harness_timeout=5, lease_seconds=60,
    )
    assert reply["ok"] is True and reply["published"] == 1, reply
    messages = room_message_list(rid, path=str(proj), ctx=gov).fields["messages"]
    assert any(m["identity_id"] == custom and m["body"] == f"reply:{custom}:para custom" for m in messages)


def test_two_workers_concurrent_with_distinct_identities_and_leases(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    seshat = PermissionContext(agent_id="seshat", role="executor")
    rid = _room(proj, ses, gov, max_consecutive=10)
    jarvis_run = _requested_run(proj, ses, gov, "jarvis", rid)
    seshat_run = _requested_run(proj, ses, gov, "seshat", rid)
    room_message_send(
        rid, "pregunta a ambos", client_msg_id="seed-4", mentions="jarvis,seshat",
        path=str(proj), ctx=gov,
    )
    harness = _stub_harness(tmp_path)

    def work(identity: str, run_id: str, ctx: PermissionContext):
        return run_worker(
            rid, identity, ses, harness, run_id=run_id, path=str(proj),
            cursor_file=str(tmp_path / f"{identity}.cursor"), ctx=ctx,
            once=True, harness_timeout=5, lease_seconds=60,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda pair: work(*pair), [("jarvis", jarvis_run, jarvis), ("seshat", seshat_run, seshat)]))
    assert all(item["ok"] for item in results), results
    assert sum(item["published"] for item in results) == 2
    messages = room_message_list(rid, path=str(proj), ctx=gov).fields["messages"]
    replies = [m for m in messages if m["seq"] > 1]
    assert [m["seq"] for m in replies] == [2, 3]
    assert {m["identity_id"] for m in replies} == {"jarvis", "seshat"}
    assert all(m["reply_to"] == 1 for m in replies)
    assert len({m["client_msg_id"] for m in replies}) == 2


def test_worker_mediated_requires_handoff_and_lease_expiry_fails(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    rid = _room(proj, ses, gov, conversation_mode="mediated", mediator="jarvis", max_consecutive=10)
    jarvis_run = _requested_run(proj, ses, gov, "jarvis", rid)
    harness = _stub_harness(tmp_path)
    room_message_send(rid, "normal", client_msg_id="med-seed", path=str(proj), ctx=gov)
    skipped = run_worker(
        rid, "jarvis", ses, harness, run_id=jarvis_run, path=str(proj),
        ctx=jarvis, once=True, harness_timeout=5, lease_seconds=60,
    )
    assert skipped["published"] == 0

    exp_room = _room(proj, ses, gov)
    exp_run = _requested_run(proj, ses, gov, "jarvis", exp_room)
    from arqux.handlers.coordination import run_activate

    assert run_activate(exp_run, lease_seconds=60, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    coordination_store.update_run(proj, exp_run, lambda item: item.update({"lease_until": "2000-01-01T00:00:00Z"}))
    with pytest.raises(WorkerError) as lease_exc:
        run_worker(
            exp_room, "jarvis", ses, harness, run_id=exp_run, path=str(proj),
            ctx=jarvis, once=True, harness_timeout=5, lease_seconds=60,
        )
    assert lease_exc.value.code == "RUN_LEASE_EXPIRED"
