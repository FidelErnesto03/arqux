"""Durable coordination store: <.arqux>/coordination.cortex (BLP-017/018)."""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .brain_paths import brain_path
from .concurrency import reentrant_file_lock
from .state import cortex_write

ASSIGNMENT_FIELDS = (
    "assignment_id",
    "session_id",
    "title",
    "objective",
    "scope",
    "owner_agent",
    "requested_by",
    "status",
    "work_kind",
    "reason",
    "evidence_refs",
    "transferred_from",
    "owner_run",
    "run_id",
    "lease_until",
    "operation_ref",
    "created_at",
    "updated_at",
    "closed_at",
    "revision",
)

RUN_FIELDS = (
    "run_id",
    "identity_id",
    "session_id",
    "room_id",
    "role",
    "assignment_id",
    "adapter",
    "scope",
    "status",
    "lease_until",
    "heartbeat_at",
    "started_at",
    "ended_at",
    "context_ref",
    "capabilities",
    "created_by",
    "operation_ref",
    "allow_parallel",
    "reason",
    "evidence",
    "updated_at",
    "revision",
)

ROOM_FIELDS = (
    "room_id",
    "session_id",
    "topic",
    "participants",
    "roles",
    "conversation_mode",
    "mediator",
    "state",
    "channel_ref",
    "anchors",
    "addressing",
    "max_consecutive",
    "max_hops",
    "max_msgs_per_min",
    "max_body_chars",
    "quiet_after_s",
    "max_total",
    "created_by",
    "created_at",
    "closed_at",
    "revision",
)

ROOM_RULE_DEFAULTS: dict[str, str] = {
    "addressing": "mention_or_reply",
    "max_consecutive": "1",
    "max_hops": "2",
    "max_msgs_per_min": "12",
    "max_body_chars": "4000",
    "quiet_after_s": "90",
    "max_total": "200",
}

MSG_FIELDS = (
    "message_id",
    "room_id",
    "seq",
    "ts",
    "identity_id",
    "session_id",
    "run_id",
    "scope",
    "kind",
    "body",
    "mentions",
    "reply_to",
    "client_msg_id",
)

_ASN_LINE_RE = re.compile(r"^ASN:([A-Za-z0-9_.-]+)\{(.*)\}\s*$")
_RUN_LINE_RE = re.compile(r"^RUN:([A-Za-z0-9_.-]+)\{(.*)\}\s*$")
_ROOM_LINE_RE = re.compile(r"^ROOM:([A-Za-z0-9_.-]+)\{(.*)\}\s*$")
_MSG_LINE_RE = re.compile(r"^MSG:([A-Za-z0-9_.-]+)\{(.*)\}\s*$")
_FIELD_RE = re.compile(r'([A-Za-z0-9_]+):"((?:[^"\\]|\\.)*)"')
_GLOSSARY = """$0
$0:format{cortex:1.0, encoding:UTF-8}

# -- $0: COORDINATION LOCAL GLOSSARY --
ASN:assignment{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Formal assignment", open:true}
RUN:run{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Logical RUN instance and lease", open:true}
ROOM:room{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Conversation room/channel", open:true}
MSG:message{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"ROOM transcript message", open:true}
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def coordination_path(project_root: Path | str) -> Path:
    return brain_path(project_root).parent / "coordination.cortex"


def _lock_path(path: Path) -> Path:
    return path.with_name(path.name + ".lock")


def normalize_message_body(text: Any) -> str:
    value = "" if text is None else str(text)
    for char in value:
        if ord(char) < 32 and char not in "\r\n\t":
            raise ValueError("control character not allowed in message body")
    return re.sub(r"\s+", " ", value).strip()


def _escape(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        value = ",".join(str(v) for v in value)
    return str("" if value is None else value).replace("\\", "\\\\").replace('"', "'").replace("\n", " ").strip()


def _serialize(
    assignments: list[dict[str, Any]],
    runs: list[dict[str, Any]] | None = None,
    rooms: list[dict[str, Any]] | None = None,
    messages: list[dict[str, Any]] | None = None,
) -> str:
    lines = [_GLOSSARY.rstrip("\n"), "", "$1: ASSIGNMENTS"]
    for item in assignments:
        attrs = ",".join(f'{key}:"{_escape(item.get(key, ""))}"' for key in ASSIGNMENT_FIELDS)
        lines.append(f'ASN:{item["assignment_id"]}{{{attrs}}}')
    if runs:
        lines.extend(["", "$2: RUNS"])
        for item in runs:
            attrs = ",".join(f'{key}:"{_escape(item.get(key, ""))}"' for key in RUN_FIELDS)
            lines.append(f'RUN:{item["run_id"]}{{{attrs}}}')
    if rooms:
        lines.extend(["", "$3: ROOMS"])
        for item in rooms:
            attrs = ",".join(f'{key}:"{_escape(item.get(key, ""))}"' for key in ROOM_FIELDS)
            lines.append(f'ROOM:{item["room_id"]}{{{attrs}}}')
    if messages:
        lines.extend(["", "$4: ROOM_MESSAGES"])
        for item in messages:
            attrs = ",".join(f'{key}:"{_escape(item.get(key, ""))}"' for key in MSG_FIELDS)
            lines.append(f'MSG:{item["message_id"]}{{{attrs}}}')
    return "\n".join(lines) + "\n"


def _parse_item(
    identifier: str,
    attrs: str,
    list_field: str | None = None,
    int_fields: tuple[str, ...] = (),
) -> dict[str, Any]:
    item: dict[str, Any] = {identifier: ""}
    for key, value in _FIELD_RE.findall(attrs):
        item[key] = value.replace('\\"', '"').replace("\\\\", "\\")
    if list_field is not None:
        raw = str(item.get(list_field) or "")
        item[list_field] = [r.strip() for r in raw.split(",") if r.strip()]
    for key in int_fields:
        if key in item:
            try:
                item[key] = int(item[key])
            except (TypeError, ValueError):
                item[key] = 0
    if "revision" in item:
        try:
            item["revision"] = int(item["revision"])
        except (TypeError, ValueError):
            item["revision"] = 1
    return item


def _parse_document(text: str) -> dict[str, list[dict[str, Any]]]:
    doc: dict[str, list[dict[str, Any]]] = {
        "assignments": [], "runs": [], "rooms": [], "messages": [],
    }
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("$1"):
            section = "assignments"
            continue
        if line.startswith("$2"):
            section = "runs"
            continue
        if line.startswith("$3"):
            section = "rooms"
            continue
        if line.startswith("$4"):
            section = "messages"
            continue
        if line.startswith("$0") or line.startswith("<!--"):
            section = ""
            continue
        if not section:
            continue
        if section == "assignments":
            m = _ASN_LINE_RE.match(line)
            if m:
                item = _parse_item("assignment_id", m.group(2), "evidence_refs")
                item["assignment_id"] = m.group(1)
                doc["assignments"].append(item)
        elif section == "runs":
            m = _RUN_LINE_RE.match(line)
            if m:
                item = _parse_item("run_id", m.group(2), "capabilities")
                item["run_id"] = m.group(1)
                doc["runs"].append(item)
        elif section == "rooms":
            m = _ROOM_LINE_RE.match(line)
            if m:
                item = _parse_item("room_id", m.group(2), "participants")
                item["room_id"] = m.group(1)
                anchors = str(item.get("anchors") or "")
                item["anchors"] = [a.strip() for a in anchors.split(",") if a.strip()]
                roles_raw = str(item.get("roles") or "")
                item["roles"] = [r.strip() for r in roles_raw.split(",") if r.strip()]
                doc["rooms"].append(item)
        elif section == "messages":
            m = _MSG_LINE_RE.match(line)
            if m:
                item = _parse_item("message_id", m.group(2), "mentions", ("seq", "reply_to"))
                item["message_id"] = m.group(1)
                doc["messages"].append(item)
    return doc


def _parse(text: str) -> list[dict[str, Any]]:
    return _parse_document(text)["assignments"]


def _load_document(path: Path) -> dict[str, list[dict[str, Any]]]:
    if not path.exists():
        return {"assignments": [], "runs": [], "rooms": [], "messages": []}
    return _parse_document(path.read_text(encoding="utf-8"))


def _write_document(path: Path, doc: dict[str, list[dict[str, Any]]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    result = cortex_write(
        path,
        _serialize(
            doc.get("assignments", []),
            doc.get("runs", []),
            doc.get("rooms", []),
            doc.get("messages", []),
        ),
    )
    if isinstance(result, dict) and result.get("error"):
        raise RuntimeError(str(result["error"]))


def mutate(
    project_root: Path | str,
    mutator: Callable[[dict[str, list[dict[str, Any]]]], bool],
) -> dict[str, list[dict[str, Any]]]:
    path = coordination_path(project_root)
    with reentrant_file_lock(_lock_path(path)):
        doc = _load_document(path)
        if mutator(doc):
            _write_document(path, doc)
        return doc


def list_assignments(project_root: Path | str) -> list[dict[str, Any]]:
    path = coordination_path(project_root)
    if not path.exists():
        return []
    with reentrant_file_lock(_lock_path(path)):
        return _load_document(path)["assignments"]


def get_assignment(project_root: Path | str, assignment_ref: str) -> dict[str, Any] | None:
    for item in list_assignments(project_root):
        if item.get("assignment_id") == assignment_ref:
            return item
    return None


def list_runs(project_root: Path | str) -> list[dict[str, Any]]:
    path = coordination_path(project_root)
    if not path.exists():
        return []
    with reentrant_file_lock(_lock_path(path)):
        return _load_document(path)["runs"]


def get_run(project_root: Path | str, run_ref: str) -> dict[str, Any] | None:
    for item in list_runs(project_root):
        if item.get("run_id") == run_ref:
            return item
    return None


def _next_id(items: list[dict[str, Any]], id_key: str, prefix: str) -> str:
    highest = 0
    pattern = re.compile(rf"^{prefix}(\d+)$")
    for item in items:
        m = pattern.match(str(item.get(id_key) or ""))
        if m:
            highest = max(highest, int(m.group(1)))
    return f"{prefix}{highest + 1:03d}"


def create_assignment(
    project_root: Path | str,
    *,
    session_id: str,
    title: str,
    objective: str,
    scope: str,
    owner_agent: str,
    requested_by: str,
    work_kind: str,
    operation_ref: str = "",
) -> tuple[dict[str, Any], bool]:
    path = coordination_path(project_root)
    with reentrant_file_lock(_lock_path(path)):
        doc = _load_document(path)
        assignments = doc["assignments"]
        if operation_ref:
            for existing in assignments:
                if existing.get("operation_ref") == operation_ref:
                    return existing, False
        now = _now()
        item = {
            "assignment_id": _next_id(assignments, "assignment_id", "ASN"),
            "session_id": session_id, "title": title, "objective": objective,
            "scope": scope, "owner_agent": owner_agent, "requested_by": requested_by,
            "status": "requested", "work_kind": work_kind, "reason": "",
            "evidence_refs": [], "transferred_from": "", "owner_run": "",
            "run_id": "", "lease_until": "", "operation_ref": operation_ref,
            "created_at": now, "updated_at": now, "closed_at": "", "revision": 1,
        }
        assignments.append(item)
        _write_document(path, doc)
        return item, True


def update_assignment(
    project_root: Path | str,
    assignment_id: str,
    mutator: Callable[[dict[str, Any]], None],
) -> dict[str, Any] | None:
    path = coordination_path(project_root)
    with reentrant_file_lock(_lock_path(path)):
        doc = _load_document(path)
        target = next((a for a in doc["assignments"] if a.get("assignment_id") == assignment_id), None)
        if target is None:
            return None
        before = dict(target)
        mutator(target)
        target["updated_at"] = _now()
        target["revision"] = int(before.get("revision") or 1) + 1
        _write_document(path, doc)
        return target


def create_run(
    project_root: Path | str,
    *,
    identity_id: str,
    session_id: str,
    room_id: str = "",
    role: str = "member",
    assignment_id: str = "",
    adapter: str = "handoff",
    scope: str = "",
    context_ref: str = "",
    capabilities: list[str] | None = None,
    created_by: str = "",
    operation_ref: str = "",
) -> tuple[dict[str, Any], bool]:
    path = coordination_path(project_root)
    with reentrant_file_lock(_lock_path(path)):
        doc = _load_document(path)
        runs = doc["runs"]
        if operation_ref:
            for existing in runs:
                if existing.get("operation_ref") == operation_ref:
                    return existing, False
        now = _now()
        item = {
            "run_id": _next_id(runs, "run_id", "RUN"),
            "identity_id": identity_id, "session_id": session_id, "room_id": room_id,
            "role": role, "assignment_id": assignment_id, "adapter": adapter,
            "scope": scope, "status": "requested", "lease_until": "",
            "heartbeat_at": "", "started_at": "", "ended_at": "",
            "context_ref": context_ref, "capabilities": list(capabilities or []),
            "created_by": created_by, "operation_ref": operation_ref,
            "allow_parallel": "false", "reason": "", "updated_at": now, "revision": 1,
        }
        runs.append(item)
        _write_document(path, doc)
        return item, True


def update_run(
    project_root: Path | str,
    run_id: str,
    mutator: Callable[[dict[str, Any]], None],
) -> dict[str, Any] | None:
    path = coordination_path(project_root)
    with reentrant_file_lock(_lock_path(path)):
        doc = _load_document(path)
        target = next((r for r in doc["runs"] if r.get("run_id") == run_id), None)
        if target is None:
            return None
        before = dict(target)
        mutator(target)
        target["updated_at"] = _now()
        target["revision"] = int(before.get("revision") or 1) + 1
        _write_document(path, doc)
        return target


def list_rooms(project_root: Path | str) -> list[dict[str, Any]]:
    path = coordination_path(project_root)
    if not path.exists():
        return []
    with reentrant_file_lock(_lock_path(path)):
        return _load_document(path)["rooms"]


def get_room(project_root: Path | str, room_ref: str) -> dict[str, Any] | None:
    for item in list_rooms(project_root):
        if item.get("room_id") == room_ref:
            return item
    return None


def list_messages(project_root: Path | str, room_id: str) -> list[dict[str, Any]]:
    path = coordination_path(project_root)
    if not path.exists():
        return []
    with reentrant_file_lock(_lock_path(path)):
        items = _load_document(path)["messages"]
    return sorted(
        (item for item in items if item.get("room_id") == room_id),
        key=lambda item: int(item.get("seq") or 0),
    )


def create_room(
    project_root: Path | str,
    *,
    session_id: str,
    topic: str = "",
    participants: list[str] | None = None,
    roles: list[str] | None = None,
    conversation_mode: str = "collaborative",
    mediator: str = "",
    channel_ref: str = "",
    rules: dict[str, Any] | None = None,
    created_by: str = "",
) -> tuple[dict[str, Any], bool]:
    path = coordination_path(project_root)
    with reentrant_file_lock(_lock_path(path)):
        doc = _load_document(path)
        rooms = doc["rooms"]
        now = _now()
        item: dict[str, Any] = {
            "room_id": _next_id(rooms, "room_id", "ROOM"),
            "session_id": session_id,
            "topic": topic,
            "participants": list(participants or []),
            "roles": list(roles or []),
            "conversation_mode": conversation_mode,
            "mediator": mediator,
            "state": "open",
            "channel_ref": channel_ref,
            "anchors": [],
            "created_by": created_by,
            "created_at": now,
            "closed_at": "",
            "revision": 1,
        }
        supplied = dict(rules or {})
        for key, default in ROOM_RULE_DEFAULTS.items():
            item[key] = str(supplied.get(key, default))
        rooms.append(item)
        _write_document(path, doc)
        return item, True


def update_room(
    project_root: Path | str,
    room_id: str,
    mutator: Callable[[dict[str, Any]], None],
) -> dict[str, Any] | None:
    path = coordination_path(project_root)
    with reentrant_file_lock(_lock_path(path)):
        doc = _load_document(path)
        target = next((r for r in doc["rooms"] if r.get("room_id") == room_id), None)
        if target is None:
            return None
        before = dict(target)
        mutator(target)
        target["revision"] = int(before.get("revision") or 1) + 1
        _write_document(path, doc)
        return target
