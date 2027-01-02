"""Governed archival/retention for closed session entries (BLP-020)."""

from __future__ import annotations

import calendar
import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

from . import config as runtime_config
from . import coordination_store
from .brain_paths import brain_lock, brain_path
from .cortex_out import CortexOUT
from .permissions import PermissionContext
from .session_identity import _session_section, list_sessions
from .state import cortex_write, crud_delete, find_project_root

_SES_LINE_RE = re.compile(r"^SES:([A-Za-z0-9_.-]+)\{(.*)\}\s*$")
_FIELD_RE = re.compile(r'([A-Za-z0-9_]+):"((?:[^"\\]|\\.)*)"')


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def archive_dir(project_root: Path | str) -> Path:
    return brain_path(project_root).parent / "archive"


def index_path(project_root: Path | str) -> Path:
    return archive_dir(project_root) / "sessions-index.cortex"


def read_high_water(project_root: Path | str) -> int:
    path = index_path(project_root)
    if not path.exists():
        return 0
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return 0
    m = re.search(r'high_water:"SES(\d+)"', text)
    return int(m.group(1)) if m else 0


def _write_index(project_root: Path | str, high_water: str, archived: list[str]) -> None:
    path = index_path(project_root)
    lines = [
        "$0",
        "$0:format{cortex:1.0, encoding:UTF-8}",
        "",
        "$1: INDEX",
        f'ARQX:archive_index{{high_water:"{high_water}", archived:"{",".join(archived)}", updated_at:"{_now()}"}}',
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    result = cortex_write(path, "\n".join(lines) + "\n")
    if isinstance(result, dict) and result.get("error"):
        raise RuntimeError(str(result["error"]))


def _parse_ses_line(line: str) -> dict[str, Any] | None:
    m = _SES_LINE_RE.match(line.strip())
    if not m:
        return None
    attrs = {}
    for key, value in _FIELD_RE.findall(m.group(2)):
        attrs[key] = value.replace('\\"', '"').replace("\\\\", "\\")
    return {"session_id": m.group(1), **attrs}


def get_archived_session(project_root: Path | str, session_id: str) -> dict[str, Any] | None:
    directory = archive_dir(project_root)
    if not directory.exists():
        return None
    for path in sorted(directory.glob("sessions-*.cortex")):
        if path.name.startswith("sessions-backup-"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        prefix = f"SES:{session_id}{{"
        for line in text.splitlines():
            if line.strip().startswith(prefix):
                item = _parse_ses_line(line)
                if item:
                    item["archived"] = True
                    item["archive_file"] = path.name
                    return item
    return None


def _ses_lines_by_id(brain_text: str, section: str) -> dict[str, str]:
    lines: dict[str, str] = {}
    in_section = False
    for raw in brain_text.splitlines():
        line = raw.strip()
        if line.startswith(f"{section}:"):
            in_section = True
            continue
        if in_section and line.startswith("$") and not line.startswith(f"{section}:"):
            break
        if not in_section:
            continue
        m = _SES_LINE_RE.match(line)
        if m:
            lines[m.group(1)] = line
    return lines


def _parse_date(value: str) -> float:
    try:
        return float(calendar.timegm(time.strptime(str(value), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return 0.0


def _coordination_refs(project_root: Path | str, session_ids: list[str]) -> list[dict[str, Any]]:
    ids = set(session_ids)
    refs: list[dict[str, Any]] = []
    for a in coordination_store.list_assignments(project_root):
        if a.get("session_id") in ids and a.get("status") in ("requested", "open", "active", "blocked"):
            refs.append({"kind": "assignment", "id": a.get("assignment_id"), "status": a.get("status")})
    for r in coordination_store.list_runs(project_root):
        if r.get("session_id") in ids and r.get("status") in ("requested", "active", "paused", "stale", "lost"):
            refs.append({"kind": "run", "id": r.get("run_id"), "status": r.get("status")})
    for room in coordination_store.list_rooms(project_root):
        if room.get("session_id") in ids and room.get("state") == "open":
            refs.append({"kind": "room", "id": room.get("room_id"), "state": room.get("state")})
    return refs


def _plan(project_root: Path | str, *, older_than_days: int, session_refs: list[str]) -> tuple[dict[str, Any] | None, CortexOUT | None]:
    root = project_root
    dedup: dict[str, dict[str, Any]] = {}
    for s in list_sessions(root):
        dedup.setdefault(s["session_id"], s)
    sessions = list(dedup.values())
    by_id = {s["session_id"]: s for s in sessions}
    now = time.time()
    selected: list[dict[str, Any]] = []
    if session_refs:
        for sid in session_refs:
            if sid not in by_id:
                return None, CortexOUT.error(f"session {sid!r} not found in brain", code="SESSION_NOT_FOUND")
            item = by_id[sid]
            if item.get("state") != "closed":
                return None, CortexOUT.error(f"session {sid!r} is not closed", code="SESSION_NOT_CLOSED")
            selected.append(item)
    else:
        for item in sessions:
            if item.get("state") != "closed":
                continue
            closed_ts = _parse_date(str(item.get("closed") or item.get("date") or ""))
            if closed_ts and (now - closed_ts) >= older_than_days * 86400:
                selected.append(item)
    selected.sort(key=lambda s: s["session_id"])
    if not selected:
        return None, CortexOUT.error("no closed sessions match the retention filters", code="SESSION_NOT_FOUND")
    selected_ids = [s["session_id"] for s in selected]
    refs = _coordination_refs(root, selected_ids)
    if refs:
        return None, CortexOUT.error(
            "selected sessions have non-terminal coordination references; resolve them before archiving",
            code="SESSION_HAS_COORDINATION_REFS", references=refs,
        )
    bp = brain_path(root)
    brain_text = bp.read_text(encoding="utf-8")
    section = _session_section(bp)
    lines = _ses_lines_by_id(brain_text, section)
    selection_hashes = []
    timelog_refs = []
    for item in selected:
        sid = item["session_id"]
        selection_hashes.append({"session_id": sid, "sha256": hashlib.sha256((lines.get(sid) or json.dumps(item, sort_keys=True)).encode("utf-8")).hexdigest()})
        if item.get("timelog"):
            timelog_refs.append({"session_id": sid, "timelog": item.get("timelog")})
    brain_sha = hashlib.sha256(brain_text.encode("utf-8")).hexdigest()
    plan_core = {
        "operation": "session.retention",
        "brain_sha256": brain_sha,
        "selection": selection_hashes,
        "older_than_days": older_than_days,
        "session_refs": sorted(session_refs),
    }
    confirm_hash = hashlib.sha256(json.dumps(plan_core, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    archive_to = archive_dir(root) / f"sessions-{confirm_hash[:12]}.cortex"
    backup_to = archive_dir(root) / f"sessions-backup-{confirm_hash[:12]}.cortex"
    plan = {
        "selected": selected_ids,
        "count": len(selected_ids),
        "confirm_hash": confirm_hash,
        "archive_to": str(archive_to),
        "backup_to": str(backup_to),
        "timelog_refs": timelog_refs,
        "brain_sha256": brain_sha,
        "selection_hashes": selection_hashes,
        "older_than_days": older_than_days,
        "session_refs": sorted(session_refs),
        "lines": lines,
    }
    return plan, None


def retention(
    older_than_days: int | None = None,
    session_refs: str | None = None,
    dry_run: bool = True,
    confirm_hash: str = "",
    authorization_ref: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    ctx = ctx or PermissionContext.from_env(project_root=root)
    if ctx.role == "auditor":
        return CortexOUT.error("auditor is read-only", code="ROLE_READ_ONLY")
    if ctx.role != "governor":
        return CortexOUT.error("session.retention requires governor/Architect authority", code="NOT_AUTHORIZED")
    days = (
        int(older_than_days)
        if older_than_days is not None
        else int(runtime_config.get("session.retention_older_than_days", path=root))
    )
    refs = [s.strip() for s in str(session_refs or "").split(",") if s.strip()]
    plan, err = _plan(root, older_than_days=days, session_refs=refs)
    if err:
        return err
    if plan is None:
        return CortexOUT.error("no retention plan", code="NOT_FOUND")
    if dry_run:
        return CortexOUT.work(
            "session.retention preview ok",
            dry_run=True,
            selected=plan["selected"],
            count=plan["count"],
            archive_to=plan["archive_to"],
            backup_to=plan["backup_to"],
            confirm_hash=plan["confirm_hash"],
            timelog_refs=plan["timelog_refs"],
            older_than_days=plan["older_than_days"],
        )
    if not confirm_hash:
        return CortexOUT.error("preview confirmation required before apply", code="SESSION_RETENTION_PREVIEW_REQUIRED")
    if confirm_hash != plan["confirm_hash"]:
        return CortexOUT.error("confirm_hash does not match the current preview", code="SESSION_RETENTION_CONFIRM_MISMATCH")
    if not str(authorization_ref or "").strip():
        return CortexOUT.error("authorization_ref is required to apply retention", code="INVALID_ARGS")
    archive_to = Path(plan["archive_to"]).resolve()
    backup_to = Path(plan["backup_to"]).resolve()
    archive_root = archive_dir(root).resolve()
    if archive_to.parent != archive_root or backup_to.parent != archive_root:
        return CortexOUT.error("archive target escapes archive directory", code="SESSION_RETENTION_UNSAFE_PATH")
    if archive_to.name.startswith("sessions-backup-"):
        return CortexOUT.error("unsafe archive filename", code="SESSION_RETENTION_UNSAFE_PATH")

    bp = brain_path(root)
    with brain_lock(root):
        current_text = bp.read_text(encoding="utf-8")
        section = _session_section(bp)
        current_lines = _ses_lines_by_id(current_text, section)
        selected_ids = plan["selected"]
        if any(sid not in current_lines for sid in selected_ids):
            return CortexOUT.error("brain changed since preview; run preview again", code="SESSION_RETENTION_CONFIRM_MISMATCH")
        archive_root.mkdir(parents=True, exist_ok=True)
        backup_to.write_text(current_text, encoding="utf-8")
        if not archive_to.exists():
            archive_text = (
                "$0\n"
                "$0:format{cortex:1.0, encoding:UTF-8}\n"
                "\n"
                "$1: SESSIONS\n"
                + "\n".join(current_lines[sid] for sid in selected_ids)
                + "\n"
            )
            res = cortex_write(archive_to, archive_text)
            if isinstance(res, dict) and res.get("error"):
                return CortexOUT.error(str(res["error"]), code="SESSION_RETENTION_WRITE_FAILED")
        prior_high = read_high_water(root)
        current_high = max((int(sid[3:]) for sid in current_lines), default=0)
        high_water = f"SES{max(prior_high, current_high):03d}" if (prior_high or current_high) else ""
        for sid in selected_ids:
            crud_delete(bp, f"{section}/SES:{sid}", force=True)
        prior_archived: list[str] = []
        idx = index_path(root)
        if idx.exists():
            m = re.search(r'archived:"([^"]*)"', idx.read_text(encoding="utf-8"))
            if m and m.group(1):
                prior_archived = [x for x in m.group(1).split(",") if x]
        _write_index(root, high_water, sorted(set(prior_archived + selected_ids)))
    return CortexOUT.work(
        "session.retention apply ok",
        dry_run=False,
        archived=plan["selected"],
        count=plan["count"],
        archive_to=str(archive_to),
        backup_to=str(backup_to),
        timelog_refs=plan["timelog_refs"],
        high_water=high_water,
        authorization_ref=authorization_ref,
    )
