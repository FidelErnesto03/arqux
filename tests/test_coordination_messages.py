from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from test_coordination_runs import setup

from arqux import coordination_store
from arqux.handlers.coordination import (
    room_close,
    room_create,
    room_list,
    room_message_list,
    room_message_send,
    room_read,
    run_activate,
    run_create,
    session_participant_add,
)
from arqux.handlers.cortex.read_write import verify_handler
from arqux.permissions import PermissionContext


def _run(proj: Path, ses: str, gov: PermissionContext, owner: str, room_id: str, scope: str = "scope") -> str:
    created = run_create(ses, owner, room_id=room_id, scope=scope, path=str(proj), ctx=gov)
    assert created.profile == "OUT-WORK", created
    run_id = created.fields["run_id"]
    activated = run_activate(run_id, lease_seconds=120, path=str(proj), ctx=PermissionContext(agent_id=owner, role="executor"))
    assert activated.profile == "OUT-WORK", activated
    return run_id


def _room(proj: Path, ses: str, gov: PermissionContext, **kwargs) -> str:
    created = room_create(ses, topic="messages", path=str(proj), ctx=gov, **kwargs)
    assert created.profile == "OUT-WORK", created
    return created.fields["room_id"]


def test_store_message_roundtrip_legacy_and_concurrent_append(tmp_path: Path) -> None:
    legacy = (
        "$0\n$0:format{cortex:1.0, encoding:UTF-8}\n\n$1: ASSIGNMENTS\n\n"
        "$2: RUNS\n\n$3: ROOMS\n"
        'ROOM:ROOM001{room_id:"ROOM001",session_id:"SES001",state:"open"}\n'
    )
    parsed = coordination_store._parse_document(legacy)
    assert parsed["messages"] == []
    assert parsed["rooms"][0]["room_id"] == "ROOM001"

    proj, ses, gov = setup(tmp_path)
    rid = _room(proj, ses, gov, addressing="open", max_consecutive=10, max_msgs_per_min=120)

    def append(index: int) -> int:
        value = {"ok": False, "seq": 0}

        def mut(doc):
            messages = doc.setdefault("messages", [])
            seq = len([m for m in messages if m.get("room_id") == rid]) + 1
            messages.append({
                "message_id": f"{rid}-{seq:04d}",
                "room_id": rid,
                "seq": seq,
                "ts": "2026-12-23T00:00:00Z",
                "identity_id": "jarvis",
                "session_id": ses,
                "run_id": "",
                "scope": "scope",
                "kind": "message",
                "body": f"m{index}",
                "mentions": [],
                "reply_to": 0,
                "client_msg_id": f"c{index}",
            })
            value["ok"] = True
            value["seq"] = seq
            return True

        coordination_store.mutate(proj, mut)
        return value["seq"]

    with ThreadPoolExecutor(max_workers=10) as pool:
        seqs = list(pool.map(append, range(50)))
    assert sorted(seqs) == list(range(1, 51))
    messages = coordination_store.list_messages(proj, rid)
    assert len(messages) == 50
    assert sorted(int(m["seq"]) for m in messages) == list(range(1, 51))
    assert verify_handler(str(coordination_store.coordination_path(proj))).fields["valid"] is True


def test_message_send_idempotency_list_and_roles(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    heimdall = PermissionContext(agent_id="heimdall", role="auditor")
    outsider = PermissionContext(agent_id="outsider", role="executor")
    rid = _room(proj, ses, gov)
    jarvis_run = _run(proj, ses, gov, "jarvis", rid, scope="scope")
    (proj / ".arqux" / "identities" / "observer1.cortex").write_text("stub", encoding="utf-8")
    assert session_participant_add(ses, "observer1", "observer", path=str(proj), ctx=gov).profile == "OUT-WORK"
    observer = PermissionContext(agent_id="observer1", role="executor")

    sent = room_message_send(
        rid, "  Hola\r\nmundo\t ", client_msg_id="m-1", mentions="", kind="message",
        run_id=jarvis_run, path=str(proj), ctx=jarvis,
    )
    assert sent.profile == "OUT-WORK", sent
    assert sent.fields["seq"] == 1
    assert sent.fields["message_id"] == f"{rid}-0001"
    assert sent.fields["deduped"] is False
    assert sent.fields["header"] == "⬡ jarvis | proj | scope"
    assert sent.fields["body"] == "Hola mundo"

    duplicate = room_message_send(
        rid, "Hola mundo", client_msg_id="m-1", mentions="", kind="message",
        run_id=jarvis_run, path=str(proj), ctx=jarvis,
    )
    assert duplicate.profile == "OUT-WORK"
    assert duplicate.fields["seq"] == 1 and duplicate.fields["deduped"] is True
    conflict = room_message_send(
        rid, "otro cuerpo", client_msg_id="m-1", mentions="", kind="message",
        run_id=jarvis_run, path=str(proj), ctx=jarvis,
    )
    assert conflict.fields["code"] == "ROOM_IDEMPOTENCY_CONFLICT"

    listed = room_message_list(rid, path=str(proj), ctx=heimdall)
    assert listed.profile == "OUT-WORK"
    assert listed.fields["count"] == 1
    assert listed.fields["messages"][0]["reply_header"] is None
    assert room_message_list(rid, path=str(proj), ctx=outsider).fields["code"] == "NOT_AUTHORIZED"
    assert room_message_send(
        rid, "x", client_msg_id="obs-1", run_id=jarvis_run, path=str(proj), ctx=observer
    ).fields["code"] == "ROLE_READ_ONLY"
    assert room_message_send(
        rid, "x", client_msg_id="aud-1", run_id=jarvis_run, path=str(proj), ctx=heimdall
    ).fields["code"] == "ROLE_READ_ONLY"
    assert room_read(rid, path=str(proj), ctx=gov).fields["room"]["message_count"] == 1
    assert room_list(session_ref=ses, path=str(proj), ctx=gov).fields["rooms"][0]["message_count"] == 1

    assert room_message_send(
        rid, "otra vez", client_msg_id="m-2", mentions="seshat",
        run_id=jarvis_run, path=str(proj), ctx=jarvis,
    ).fields["code"] == "ROOM_CONSECUTIVE_LIMIT"


def test_message_run_membership_governor_and_closed_room(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    heimdall = PermissionContext(agent_id="heimdall", role="auditor")
    rid = _room(proj, ses, gov)

    seeded = room_message_send(rid, "inicio", client_msg_id="gov-1", path=str(proj), ctx=gov)
    assert seeded.profile == "OUT-WORK", seeded
    assert seeded.fields["seq"] == 1 and seeded.fields["run_id"] == ""
    assert room_message_send(
        rid, "sin run", client_msg_id="j-1", reply_to=1, path=str(proj), ctx=jarvis
    ).fields["code"] == "RUN_REQUIRED"
    assert room_message_send(
        rid, "run inexistente", client_msg_id="j-2", reply_to=1, run_id="RUN999", path=str(proj), ctx=jarvis
    ).fields["code"] == "RUN_NOT_FOUND"

    jarvis_run = _run(proj, ses, gov, "jarvis", rid, scope="scope")
    coordination_store.update_run(proj, jarvis_run, lambda item: item.update({"lease_until": "2000-01-01T00:00:00Z"}))
    assert room_message_send(
        rid, "lease vencido", client_msg_id="j-3", reply_to=1, run_id=jarvis_run, path=str(proj), ctx=jarvis
    ).fields["code"] == "RUN_LEASE_EXPIRED"
    coordination_store.update_run(proj, jarvis_run, lambda item: item.update({"status": "closed"}))

    jarvis_run2 = _run(proj, ses, gov, "jarvis", rid, scope="scope")
    coordination_store.update_run(proj, jarvis_run2, lambda item: item.update({"lease_until": "2099-01-01T00:00:00Z"}))
    assert room_message_send(
        rid, "bien", client_msg_id="j-4", reply_to=1, run_id=jarvis_run2, path=str(proj), ctx=jarvis
    ).profile == "OUT-WORK"
    listed = room_message_list(rid, path=str(proj), ctx=heimdall)
    assert listed.fields["messages"][1]["reply_header"] == "⬡ alfred | proj | CYCLE-X"

    assert room_close(rid, "done", path=str(proj), ctx=gov).profile == "OUT-WORK"
    assert room_message_send(
        rid, "cerrada", client_msg_id="j-5", reply_to=1, run_id=jarvis_run2, path=str(proj), ctx=jarvis
    ).fields["code"] == "ROOM_CLOSED"
    assert room_message_list(rid, path=str(proj), ctx=heimdall).fields["state"] == "closed"


def test_room_rules_addressing_hops_rate_total_and_body(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    seshat = PermissionContext(agent_id="seshat", role="executor")
    rid = _room(proj, ses, gov, max_consecutive=10, max_hops=2, max_body_chars=50)
    jarvis_run = _run(proj, ses, gov, "jarvis", rid, scope="scope")
    seshat_run = _run(proj, ses, gov, "seshat", rid, scope="scope")

    first = room_message_send(rid, "uno", client_msg_id="h-1", run_id=jarvis_run, path=str(proj), ctx=jarvis)
    assert first.profile == "OUT-WORK"
    assert room_message_send(
        rid, "sin direccionar", client_msg_id="h-2", run_id=seshat_run, path=str(proj), ctx=seshat
    ).fields["code"] == "ROOM_ADDRESSING_REQUIRED"
    assert room_message_send(
        rid, "x" * 51, client_msg_id="h-3", mentions="jarvis", run_id=seshat_run, path=str(proj), ctx=seshat
    ).fields["code"] == "ROOM_BODY_TOO_LONG"
    second = room_message_send(
        rid, "dos", client_msg_id="h-4", reply_to=1, run_id=seshat_run, path=str(proj), ctx=seshat
    )
    assert second.profile == "OUT-WORK" and second.fields["seq"] == 2
    third = room_message_send(
        rid, "tres", client_msg_id="h-5", reply_to=2, run_id=jarvis_run, path=str(proj), ctx=jarvis
    )
    assert third.profile == "OUT-WORK" and third.fields["seq"] == 3
    assert room_message_send(
        rid, "cuatro", client_msg_id="h-6", reply_to=3, run_id=seshat_run, path=str(proj), ctx=seshat
    ).fields["code"] == "ROOM_HOP_LIMIT"

    rate_room = _room(proj, ses, gov, max_msgs_per_min=1, max_consecutive=10)
    r1 = _run(proj, ses, gov, "jarvis", rate_room, scope="scope")
    r2 = _run(proj, ses, gov, "seshat", rate_room, scope="scope")
    assert room_message_send(rate_room, "a", client_msg_id="r-1", run_id=r1, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    assert room_message_send(rate_room, "b", client_msg_id="r-2", reply_to=1, run_id=r2, path=str(proj), ctx=seshat).fields["code"] == "ROOM_RATE_LIMITED"

    total_room = _room(proj, ses, gov, max_total=1, max_consecutive=10)
    t1 = _run(proj, ses, gov, "jarvis", total_room, scope="scope")
    t2 = _run(proj, ses, gov, "seshat", total_room, scope="scope")
    assert room_message_send(total_room, "a", client_msg_id="t-1", run_id=t1, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    assert room_message_send(total_room, "b", client_msg_id="t-2", reply_to=1, run_id=t2, path=str(proj), ctx=seshat).fields["code"] == "ROOM_FULL"

    assert room_create(ses, path=str(proj), ctx=gov, addressing="bad").fields["code"] == "INVALID_ARGS"
    custom = room_create(ses, path=str(proj), ctx=gov, max_hops=3, addressing="open")
    assert custom.fields["room"]["rules"]["max_hops"] == 3
    assert custom.fields["room"]["rules"]["addressing"] == "open"
    assert room_create(ses, path=str(proj), ctx=gov, max_total=0).fields["code"] == "INVALID_ARGS"


def test_mediated_handoff_and_authority_mediator(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    seshat = PermissionContext(agent_id="seshat", role="executor")
    rid = _room(proj, ses, gov, conversation_mode="mediated", mediator="jarvis", max_consecutive=10)
    jarvis_run = _run(proj, ses, gov, "jarvis", rid, scope="scope")
    seshat_run = _run(proj, ses, gov, "seshat", rid, scope="scope")

    first = room_message_send(rid, "abro", client_msg_id="med-1", run_id=jarvis_run, path=str(proj), ctx=jarvis)
    assert first.profile == "OUT-WORK"
    assert room_message_send(
        rid, "sin permiso", client_msg_id="med-2", mentions="jarvis", reply_to=1,
        run_id=seshat_run, path=str(proj), ctx=seshat,
    ).fields["code"] == "ROOM_MEDIATED_DENIED"
    handoff = room_message_send(
        rid, "turno seshat", client_msg_id="med-3", kind="handoff", mentions="seshat",
        run_id=jarvis_run, path=str(proj), ctx=jarvis,
    )
    assert handoff.profile == "OUT-WORK" and handoff.fields["seq"] == 2
    reply = room_message_send(
        rid, "recibo", client_msg_id="med-4", reply_to=2,
        run_id=seshat_run, path=str(proj), ctx=seshat,
    )
    assert reply.profile == "OUT-WORK" and reply.fields["seq"] == 3
    assert room_message_send(
        rid, "otra", client_msg_id="med-5", reply_to=2,
        run_id=seshat_run, path=str(proj), ctx=seshat,
    ).fields["code"] == "ROOM_MEDIATED_DENIED"
    assert room_message_send(
        rid, "handoff doble", client_msg_id="med-6", kind="handoff", mentions="seshat,jarvis",
        run_id=jarvis_run, path=str(proj), ctx=jarvis,
    ).fields["code"] == "ROOM_HANDOFF_TARGET_INVALID"
    assert room_message_send(
        rid, "handoff con reply", client_msg_id="med-7", kind="handoff", mentions="seshat", reply_to=1,
        run_id=jarvis_run, path=str(proj), ctx=jarvis,
    ).fields["code"] == "ROOM_HANDOFF_TARGET_INVALID"

    authority_room = _room(proj, ses, gov, conversation_mode="mediated", mediator="", max_consecutive=10)
    a_jarvis_run = _run(proj, ses, gov, "jarvis", authority_room, scope="scope")
    assert room_message_send(
        authority_room, "no mediado", client_msg_id="a-1", mentions="jarvis",
        run_id=a_jarvis_run, path=str(proj), ctx=jarvis,
    ).fields["code"] == "ROOM_MEDIATED_DENIED"
    gov_handoff = room_message_send(
        authority_room, "turno", client_msg_id="a-2", kind="handoff", mentions="jarvis",
        path=str(proj), ctx=gov,
    )
    assert gov_handoff.profile == "OUT-WORK", gov_handoff
    assert room_message_send(
        authority_room, "respondo", client_msg_id="a-3", reply_to=gov_handoff.fields["seq"],
        run_id=a_jarvis_run, path=str(proj), ctx=jarvis,
    ).profile == "OUT-WORK"


def test_room_close_and_message_send_race_is_deterministic(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    jarvis_run = _run(proj, ses, gov, "jarvis", _room(proj, ses, gov), scope="scope")
    for index in range(5):
        rid = _room(proj, ses, gov, addressing="open", max_consecutive=10)
        owned_run = _run(proj, ses, gov, "jarvis", rid, scope="scope")
        with ThreadPoolExecutor(max_workers=2) as pool:
            sent = pool.submit(
                room_message_send,
                rid,
                "race",
                client_msg_id=f"race-{index}",
                run_id=owned_run,
                path=str(proj),
                ctx=jarvis,
            )
            closed = pool.submit(room_close, rid, "race close", path=str(proj), ctx=gov)
            send_out = sent.result()
            close_out = closed.result()
        assert close_out.profile == "OUT-WORK"
        if send_out.profile == "OUT-WORK":
            listed = room_message_list(rid, path=str(proj), ctx=gov)
            assert listed.fields["count"] == 1
        else:
            assert send_out.fields["code"] == "ROOM_CLOSED"
    assert verify_handler(str(coordination_store.coordination_path(proj))).fields["valid"] is True
    assert jarvis_run
