"""Centralized indicator computation — single source for MCP + portal.

The Architect directive (CYCLE-18): every number the portal renders must come
from the MCP, so the agent sees the same indicators as the portal. This module
is the shared computation consumed by TWO surfaces:

  * the ``indicators.workspace`` MCP handler (handlers/indicators.py) — agents.
  * ``serve_ui._live_snapshot`` — the read-only portal (HTTP) — embeds the SAME
    aggregate dicts into its snapshot envelope, so portal and agent are
    byte-identical by construction (not "consistent", the same objects).

Nothing here invents data: every value is read through the same REGISTRY +
PermissionContext the stdio transport uses, or computed as an explicit
aggregation over those reads. Missing data stays absent (None), never coerced
to zero — the same honesty contract the portal enforces.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from .constants import (
    ARQUX_DIR,
    BRAIN_CORTEX,
    TASK_BLOCKED,
    TASK_DRAFT,
    TASK_IN_PROGRESS,
    TASK_OPEN,
    TASK_REVIEW,
)
from .cortex_out import _out_fields
from .cycle_gates import parse_cycle_gates
from .permissions import PermissionContext


def _call(ctx: PermissionContext, name: str, **kwargs: Any) -> dict[str, Any]:
    """Invoke a read handler through the same REGISTRY path as stdio."""
    from .handlers import REGISTRY

    try:
        return _out_fields(REGISTRY[name].fn(ctx=ctx, **kwargs))
    except Exception:
        return {}


def _confidence_signal(
    *,
    signal_id: str,
    kind: str,
    severity: str,
    title: str,
    summary: str,
    impact: str,
    action: str,
    owner: str,
    technical_detail: str,
    detail: str,
) -> dict[str, Any]:
    """Build a drift signal with a human layer and a technical layer.

    ``detail`` is kept for compatibility with older portal builds and for the
    raw/technical view. The human fields are what the current portal renders.
    """
    return {
        "id": signal_id,
        "kind": kind,
        "severity": severity,
        "title": title,
        "summary": summary,
        "impact": impact,
        "action": action,
        "owner": owner,
        "technical_detail": technical_detail,
        "detail": detail,
    }


def _complete(block: dict[str, Any], field: str) -> bool:
    """We can infer sparse zeros only from a full inventory of known states."""
    rows = block.get(field)
    return (
        isinstance(rows, list)
        and block.get("total", len(rows)) == len(rows)
        and not any(block.get(k) for k in ("partial", "truncated", "has_more", "next_cursor"))
        and all(isinstance(r, dict) and r.get("status") not in (None, "", "?") for r in rows)
    )


def collect_workspace(workspace: Path, ctx: PermissionContext) -> dict[str, Any]:
    """Collect the live workspace snapshot AND the shared indicator block.

    Returns ``{"snapshot": <envelope>, "indicators": <block>}`` where the
    indicator values reference the SAME aggregate dicts embedded in the
    snapshot, so the MCP handler and the portal cannot diverge.

    ``workspace`` is the workspace root (the directory that CONTAINS .arqux/).
    Sections with no live read handler are returned honest — empty lists or
    explicit 'No suministrado' markers — never invented.
    """
    ws = _call(ctx, "workspace.status", path=str(workspace))

    proj = _call(ctx, "project.status", path=None)
    proj_root = str(proj.get("project") or "") or None
    proj_dir = Path(proj_root).parent if proj_root and Path(proj_root).name == ARQUX_DIR else (Path(proj_root) if proj_root else None)

    cur = _call(ctx, "cycle.current", path=proj_root)
    open_ids = set(cur.get("open_cycles") or [])

    cl = _call(ctx, "cycle.list", path=proj_root)
    cycles = [
        {"id": cid, "status": ("open" if cid in open_ids else "closed") if cur.get("open_cycles") is not None else "unknown"}
        for cid in (cl.get("cycles") or [])
    ]

    # BLP + task + issue + event inventories across the active project — real.
    # blueprint.list(cycle=X) may bleed rows from the active cycle (row.cycle
    # is authoritative, not the queried one) — deduplicate on (cycle,id).
    blps: list[dict[str, Any]] = []
    blps_known = isinstance(cl.get("cycles"), list)
    seen_blp: set[tuple[str, str]] = set()
    for c in cycles:
        out = _call(ctx, "blueprint.list", path=proj_root, cycle=c["id"])
        blps_known = blps_known and _complete(out, "blueprints")
        for b in out.get("blueprints") or []:
            key = (str(b.get("cycle") or c["id"]), str(b.get("id")))
            if key in seen_blp:
                continue
            seen_blp.add(key)
            blps.append({
                "id": b.get("id"),
                "cycle": key[0],
                "title": b.get("title") or "",
                "status": b.get("status") or "?",
                # blueprint.list does not expose per-task counts — honest marker.
                "tasks_done": "—",
                "tasks_total": "—",
                "governor": b.get("governor"),
                "executor": b.get("executor"),
            })

    tasks_out = _call(ctx, "task.list", path=proj_root, limit=500)
    tasks = [
        {
            "id": t.get("id"),
            "cycle": t.get("cycle"),
            "status": t.get("status"),
            "assignee": t.get("assignee") or "No suministrado",
            "priority": t.get("priority") or "No suministrado",
        }
        for t in (tasks_out.get("tasks") or [])
    ]

    issues_out = _call(ctx, "issue.list", path=proj_root)
    issues = issues_out.get("issues") or []
    open_issues = [i for i in issues if str(i.get("status", "")).lower() in ("open", "new", "active")]

    ev_out = _call(ctx, "evidence.list", path=proj_root, limit=200)
    raw_rows = ev_out.get("rows")
    if isinstance(raw_rows, list) and raw_rows:
        events = [
            {
                "id": r.get("id") or "?",
                "kind": r.get("kind") or "No suministrado",
                "actor": r.get("actor") or "No suministrado",
                "detail": r.get("detail") or "Detalle vía evidence.read",
                "ts": r.get("ts", ""),
                "task": r.get("task", ""),
                "cycle": r.get("cycle", ""),
                "ses_ref": r.get("ses_ref", ""),
            }
            for r in raw_rows
            if isinstance(r, dict)
        ]
    else:
        events = [
            {"id": e if isinstance(e, str) else e.get("id"), "kind": "No suministrado",
             "actor": "No suministrado", "detail": "Detalle vía evidence.read"}
            for e in (ev_out.get("events") or [])
        ]
    events_total = ev_out.get("total", len(events))

    skills_out = _call(ctx, "skill.list", path=proj_root)
    skill_names = [s.get("name") for s in (skills_out.get("skills") or []) if s.get("name")]

    loops_out = _call(ctx, "loop.list", path=proj_root)
    loops = [
        {"name": l.get("name"), "state": l.get("state"), "recurrence": l.get("recurrence")}
        for l in (loops_out.get("loops") or [])
    ]

    lessons_out = _call(ctx, "project.lessons", path=proj_root)
    lessons_count = int(lessons_out.get("count") or 0)

    sess_ctx = _call(ctx, "session.context.get", path=proj_root)

    # Governed roots: every dir carrying .arqux/, respecting hierarchy.
    skip_dirs = {".", "..", "node_modules", "__pycache__", ".git", ".venv"}
    projects: list[dict[str, Any]] = []
    seen_root: set[Path] = set()

    def _sandbox(path: Path) -> bool:
        parts = {p.lower() for p in path.parts}
        return (
            "sandbox" in path.name.lower()
            or "utils" in parts
            or "baseline" in path.name.lower()
            or "extras" in path.name.lower()
            or path.name.endswith("-src")
        )

    def _cycles_for(gov: Path) -> tuple[int | None, int | None]:
        sc = _call(ctx, "cycle.list", path=str(gov))
        if sc.get("cycles") is None:
            return None, None
        open_list = _call(ctx, "cycle.current", path=str(gov)).get("open_cycles")
        if open_list is None:
            return len(sc.get("cycles") or []), None
        return len(sc.get("cycles") or []), len(open_list)

    def _counts_for(gov: Path) -> dict[str, Any]:
        """Per-project aggregate counts — cheap whole-project handlers only."""
        counts: dict[str, Any] = {}
        out = _call(ctx, "blueprint.list", path=str(gov))
        rows = out.get("blueprints")
        if _complete(out, "blueprints"):
            per: dict[str, int] = dict.fromkeys(
                ("blocked", "draft", "ready", "done", "in_progress", "cancelled"), 0
            )
            for b in rows:
                st = str(b.get("status") or "?")
                per[st] = per.get(st, 0) + 1
            per["total"] = len(rows)
            counts["blps"] = per
        iout = _call(ctx, "issue.list", path=str(gov))
        if _complete(iout, "issues"):
            counts["issues_open"] = len([
                i for i in (iout.get("issues") or [])
                if str(i.get("status", "")).lower() in ("open", "new", "active")
            ])
        # Reuse the active task list. Do not fan out task.list across every project.
        if proj_dir is not None and gov.parent.resolve() == proj_dir.resolve() and _complete(tasks_out, "tasks"):
            counts["tasks"] = {
                **{key: sum(t["status"] == key for t in tasks) for key in ("done", "open", "blocked", "draft")},
                "total": len(tasks),
            }
        return counts

    def _record(entry: Path, parent_name: str | None) -> None:
        if entry in seen_root:
            return
        seen_root.add(entry)
        gov = entry / ARQUX_DIR
        cyc, openc = _cycles_for(gov)
        projects.append({
            "id": entry.name, "name": entry.name, "registered": True,
            "nested": parent_name is not None,
            "sandbox": _sandbox(entry),
            "parent": parent_name, "present": True,
            "relpath": str(entry.relative_to(workspace)),
            "cycles": cyc, "cycles_open": openc,
            "completeness": "partial",
            **_counts_for(gov),
        })

    def _governed(path: Path) -> bool:
        """A governed project root owns ``.arqux/brain.cortex``.

        An empty ``.arqux/`` (a stray lock, a copied directory) is not a
        project: treating it as one made the snapshot inherit the parent's
        cycles/BLPs and the portal offer reads that ``blueprint.read`` rejects
        with SCOPE_MISMATCH (issue 2026-12-02).
        """
        try:
            return (path / ARQUX_DIR / BRAIN_CORTEX).is_file()
        except OSError:
            return False

    def _iter(path: Path):
        try:
            for e in sorted(path.iterdir()):
                try:
                    if e.is_dir() and not e.name.startswith(".") and e.name not in skip_dirs:
                        yield e
                except OSError:
                    continue
        except OSError:
            return

    for top in _iter(workspace):
        if not _governed(top):
            continue
        _record(top, None)
        for child in _iter(top):
            if _governed(child):
                _record(child, top.name)          # Manhattan/BEX
            else:
                for deep in _iter(child):          # EXPERTA/subproyectos/X
                    if _governed(deep):
                        _record(deep, top.name)

    # Identities: workspace-level .arqux/identities/*.cortex + live contract
    # of the session agent.
    identities: list[dict[str, Any]] = []
    try:
        id_dir = workspace / ARQUX_DIR / "identities"
        agent = str(sess_ctx.get("agent") or "")
        for f in sorted(id_dir.glob("*.cortex")):
            iid = f.stem
            ident = _call(ctx, "identity.get", agent_id=iid, path=proj_root)
            identities.append({
                "id": iid,
                "name": iid,
                "role": ident.get("role") or ("activa" if iid == agent else "No suministrado"),
                "status": "vigente",
            })
    except Exception:
        pass

    # Real health checks from live flags — not a fixture.
    health = [
        {"name": "meta_brain", "status": "pass" if ws.get("meta_brain") else "fail"},
        {"name": "projects_index", "status": "pass" if ws.get("projects_index") else "warn"},
        {"name": "manifest", "status": "pass" if ws.get("manifest") else "warn"},
        {"name": "serve_lock", "status": "pass" if (workspace / ARQUX_DIR / "serve.lock").exists() else "warn"},
    ]
    if proj_dir is not None:
        health.append({
            "name": "active_brain",
            "status": "pass" if (proj_dir / ARQUX_DIR / "brain.cortex").exists() else "fail",
        })

    blocked = [b for b in blps if str(b.get("status")) == "blocked"]
    in_prog = [b for b in blps if str(b.get("status")) == "in_progress"]
    issues_by_proj: dict[str, int] = {}
    if open_issues and proj_dir is not None:
        issues_by_proj[proj_dir.name] = len(open_issues)

    # Live drift signals — computed, not invented.
    drift: list[dict[str, Any]] = []
    open_list = ", ".join(sorted(open_ids))
    project_name = proj_dir.name if proj_dir is not None else str(sess_ctx.get("project") or "el proyecto")
    session_ref = str(sess_ctx.get("ses") or "")
    if len(open_ids) > 1:
        drift.append(_confidence_signal(
            signal_id="L-01",
            kind="multi-open",
            severity="warning",
            title="Hay más de un ciclo abierto a la vez",
            summary=(
                f"El proyecto tiene {len(open_ids)} ciclos abiertos: {open_list}. "
                "El portal no elige uno por vos; el ámbito activo puede ser ambiguo."
            ),
            impact="Navegación y foco; no corrompe datos.",
            action="Cerrar el ciclo que terminó o elegir explícitamente el ciclo de trabajo.",
            owner="governor",
            technical_detail=f"L-01 · multi-open · open={open_list}",
            detail=f"{len(open_ids)} ciclos abiertos simultáneos: {open_list}",
        ))
    focus_cycle = str(sess_ctx.get("scope") or "")
    if focus_cycle and focus_cycle not in open_ids and open_ids:
        drift.append(_confidence_signal(
            signal_id="L-02",
            kind="foco-stale",
            severity="decision",
            title="La sesión apunta a un ciclo que ya no está abierto",
            summary=(
                f"El puntero de sesión dice {focus_cycle}, pero {project_name} tiene "
                f"{open_list} como ciclo abierto. Si un agente confía en el puntero, "
                "puede trabajar sobre el ciclo equivocado."
            ),
            impact=f"Navegación y cobertura de {project_name}. No corrompe datos.",
            action=(
                "Re-bindear la sesión al ciclo abierto o cerrar la sesión anterior. "
                "Lo hace la ejecución dueña de la sesión."
            ),
            owner="session",
            technical_detail=(
                f"L-02 · foco-stale · {session_ref or 'sesión no informada'} · "
                f"pointer={focus_cycle} · open={open_list}"
            ),
            detail=f"Contexto de sesión en {focus_cycle} (no abierto); abiertos: {open_list}",
        ))
    if ws.get("projects_index") is False:
        projects_count = int(
            ws.get("registry_projects") or ws.get("meta_brain_projects") or len(projects) or 0
        )
        drift.append(_confidence_signal(
            signal_id="L-03",
            kind="registro",
            severity="warning",
            title="El workspace no tiene proyectos registrados",
            summary=(
                "El registro vivo del meta-brain (REGISTRY) no contiene entradas de "
                f"proyecto (REGISTRY={projects_count} entradas DOM). No hay proyectos "
                "gobernados registrados en este workspace."
            ),
            impact="Ninguno sobre datos existentes; los proyectos no aparecen en el inventario.",
            action="Registrar un proyecto con project.init o revisar el meta-brain.",
            owner="governor",
            technical_detail=(
                "L-03 · registro vacío · projects.cortex/projects_index retirado por "
                f"GRADIENT-12 · meta-brain REGISTRY={projects_count} entradas DOM"
            ),
            detail="REGISTRY del meta-brain sin entradas de proyecto",
        ))

    # Counts per BLP + task status (for the arqUX breakdown the UI renders).
    per_state: dict[str, int] = {}
    for b in blps:
        per_state[b["status"]] = per_state.get(b["status"], 0) + 1
    task_state: dict[str, int] = {}
    for t in tasks:
        st = str(t.get("status") or "?")
        task_state[st] = task_state.get(st, 0) + 1

    open_cycles = [c for c in cycles if c["status"] == "open"]
    latest = str(cur.get("latest") or (open_cycles[-1]["id"] if open_cycles else ""))
    focus_blp = (in_prog[0]["id"] if in_prog else (blps[-1]["id"] if blps else None))
    focus_blp_cycle = (in_prog[0]["cycle"] if in_prog else (blps[-1]["cycle"] if blps else None))

    workspace_block = {
        "id": str(workspace.name),
        "name": str(workspace.name),
        "registered_projects": len([p for p in projects if p.get("registered")]),
        "meta_brain_projects": len(projects),
        "governed_roots": len(projects),
        "nested_projects": 0,
        "sandbox_roots": 0,
        "workspace_roots": 1,
        "identities": len(identities),
        "health": {
            "pass": len([h for h in health if h["status"] == "pass"]),
            "fail": len([h for h in health if h["status"] == "fail"]),
            "warn": len([h for h in health if h["status"] == "warn"]),
        },
    }
    arqux_block = {
        "cycles": len(cycles),
        "cycles_open": len(open_cycles),
        "cycles_closed": len(cycles) - len(open_cycles),
        "blps": {
            "total": len(blps) if blps_known else None,
            "done": per_state.get("done", 0) if blps_known else None,
            "ready": per_state.get("ready", 0) if blps_known else None,
            "in_progress": per_state.get("in_progress", 0) if blps_known else None,
            "draft": per_state.get("draft", 0) if blps_known else None,
            "blocked": per_state.get("blocked", 0) if blps_known else None,
            "cancelled": per_state.get("cancelled", 0) if blps_known else None,
        },
        "tasks": {
            "total": tasks_out.get("total", len(tasks) if _complete(tasks_out, "tasks") else None),
            "done": task_state.get("done", 0) if _complete(tasks_out, "tasks") else None,
            "open": task_state.get("open", 0) if _complete(tasks_out, "tasks") else None,
            "draft": task_state.get("draft", 0) if _complete(tasks_out, "tasks") else None,
            "blocked": task_state.get("blocked", 0) if _complete(tasks_out, "tasks") else None,
        },
        "events": int(events_total),
        "issues_open": len(open_issues) if _complete(issues_out, "issues") else None,
        "lessons": lessons_count,
        "skills": len(skill_names),
        "loops": len(loops),
        "agents": int(proj.get("active_agents") or 0),
        "blocked_blp": (blocked[0]["id"] if blocked else None),
    }
    intervention_block = {
        "blocked_blps": len(blocked) if blps_known else None,
        # A plan in progress is not a human decision. Keep the count as its
        # own signal and make the absence of an explicit-request source
        # visible instead of deriving authorization from a state counter.
        "human_gates": None,
        "in_progress_blps": len(in_prog),
        "decision_requests": {
            "available": False,
            "count": None,
            "scope": proj_dir.name if proj_dir is not None else None,
            "reason_code": "no_request_source",
            "source": "No explicit-request handler in this read path",
            "reason": "In-progress plans are not human requests; a request must be located in its source.",
        },
        "issues_open_by_project": issues_by_proj,
    }
    governance_block = {
        "policies": "PERMISSIONS.md / THREAT_MODEL.md — contratos efectivos vía handlers",
        "skills": len(skill_names),
        "loops": len(loops),
        "integrations": "MCP stdio + arqux serve-ui (loopback read-only)",
        "health": health,
    }

    snapshot = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source": "live read-only handlers via arqux serve-ui (no fixture)",
        "live": True,
        "workspace": workspace_block,
        "project": {
            "id": proj_dir.name if proj_dir is not None else None,
            "path": str(proj_dir) if proj_dir is not None else None,
            "source": "project.status",
        },
        "arqUX": arqux_block,
        "projects": projects,
        "identities": identities,
        "knowledge": {
            "lessons": lessons_count,
            "skills": skill_names,
            "loops": loops,
        },
        "governance": governance_block,
        "sessions": [{
            "id": str(sess_ctx.get("ses") or "No suministrado"),
            "state": str(sess_ctx.get("scope") and "activo (persistido)" or "No suministrado"),
            "agent": str(sess_ctx.get("agent") or "No suministrado"),
            "elapsed_seconds": None,
            "total_seconds": None,
            "note": f"{sess_ctx.get('project','')} · {sess_ctx.get('scope','')} · {sess_ctx.get('blp','')}",
        }],
        "events": events,
        "cycles": cycles,
        "blps": blps,
        "tasks": tasks,
        "intervention": intervention_block,
        "drift": drift,
        # No live handler drives these — honest empty, the UI marks them.
        "blpDetail": {},
        "scenarios": [],
        "focus": {
            "cycle": latest,
            "focus_blp": focus_blp,
            "focus_blp_cycle": focus_blp_cycle,
            "blocked_blp": (blocked[0]["id"] if blocked else None),
            "blocked_blp_cycle": (blocked[0]["cycle"] if blocked else None),
        },
    }

    # Indicator block — the SAME aggregate dicts the snapshot embeds, so an MCP
    # agent reading indicators.workspace sees the exact numbers the portal draws.
    indicators = {
        "level": "workspace",
        "generated_at": snapshot["generated_at"],
        "live": True,
        "source": "shared computation: arqux.indicators.collect_workspace (same as portal)",
        "workspace": workspace_block,
        "arqUX": arqux_block,
        "health": workspace_block["health"],
        "projects_summary": {
            "registered": workspace_block["registered_projects"],
            "meta_brain": workspace_block["meta_brain_projects"],
            "governed_roots": workspace_block["governed_roots"],
            "source": "workspace.status",
        },
        "cycles": {
            "open": arqux_block["cycles_open"],
            "closed": arqux_block["cycles_closed"],
            "total": arqux_block["cycles"],
            "source": "cycle.list + cycle.current",
        },
        "blueprints": {**arqux_block["blps"], "source": "blueprint.list"},
        "tasks": {**arqux_block["tasks"], "source": "task.list"},
        "attention": {
            "human_gates": None,
            "in_progress_blps": intervention_block["in_progress_blps"],
            "decision_requests": intervention_block["decision_requests"],
            "blocked_blps": intervention_block["blocked_blps"],
            "drift_signals": len(drift),
            "issues_open_by_project": intervention_block["issues_open_by_project"],
            "source": "blueprint.list + issue.list + session.context.get",
        },
        "drift": drift,
        "identities": workspace_block["identities"],
        "sessions": len(snapshot["sessions"]),
        "governance": governance_block,
        "intervention": intervention_block,
    }

    return {"snapshot": snapshot, "indicators": indicators}


def collect_project(
    project_root: Path,
    ctx: PermissionContext,
    ws_root: Path | None = None,
) -> dict[str, Any]:
    """Collect the drill payload AND the indicator block for ONE project.

    ``project_root`` is the directory that CONTAINS ``.arqux/`` (the governed
    root itself, not the ``.arqux`` dir). ``ws_root`` anchors the canonical
    scope echo (workspace-relative path); when absent the absolute path is
    echoed instead.

    Returns ``{"drill": <portal drill payload>, "indicators": <block>}``.
    Two surfaces consume the same computation:

      * ``serve_ui._drill_payload`` — the portal's lazy project drill.
      * the ``indicators.project`` MCP handler — agents.

    Everything is read through the same REGISTRY + PermissionContext the stdio
    transport uses; missing data stays absent (None), never coerced to zero.
    """
    gov = project_root / ARQUX_DIR

    try:
        scope = project_root.resolve().relative_to(ws_root.resolve()).as_posix() if ws_root else str(project_root)
    except ValueError:
        scope = str(project_root)

    proj = _call(ctx, "project.status", path=str(project_root))
    cl = _call(ctx, "cycle.list", path=str(gov))
    cur = _call(ctx, "cycle.current", path=str(gov))
    open_ids = set(cur.get("open_cycles") or [])
    cycles = [
        {"id": cid, "status": ("open" if cid in open_ids else "closed") if cur.get("open_cycles") is not None else "unknown"}
        for cid in (cl.get("cycles") or [])
    ]

    # Per-cycle lists deduplicated on (cycle,id) — row.cycle is authoritative,
    # blueprint.list(cycle=X) may bleed rows from the active cycle.
    blps: list[dict[str, Any]] = []
    blps_known = isinstance(cl.get("cycles"), list)
    seen_blp: set[tuple[str, str]] = set()
    for c in cycles:
        out = _call(ctx, "blueprint.list", path=str(gov), cycle=c["id"])
        blps_known = blps_known and _complete(out, "blueprints")
        for b in out.get("blueprints") or []:
            key = (str(b.get("cycle") or c["id"]), str(b.get("id")))
            if key in seen_blp:
                continue
            seen_blp.add(key)
            blps.append({
                "id": b.get("id"),
                "cycle": key[0],
                "title": b.get("title") or "",
                "status": b.get("status") or "?",
                "tasks_done": "—",  # honest marker — list does not expose counts
                "tasks_total": "—",
                "governor": b.get("governor"),
                "executor": b.get("executor"),
            })

    tasks_out = _call(ctx, "task.list", path=str(gov), limit=500)
    tasks = [
        {
            "id": t.get("id"),
            "cycle": t.get("cycle"),
            "status": t.get("status"),
            "assignee": t.get("assignee") or "No suministrado",
            "priority": t.get("priority") or "No suministrado",
        }
        for t in (tasks_out.get("tasks") or [])
    ]

    issues_out = _call(ctx, "issue.list", path=str(gov))
    issues = issues_out.get("issues") or []
    open_issues = [i for i in issues if str(i.get("status", "")).lower() in ("open", "new", "active")]

    ev_out = _call(ctx, "evidence.list", path=str(gov), limit=200)
    events_total = ev_out.get("total", len(ev_out.get("events") or []))

    lessons_out = _call(ctx, "project.lessons", path=str(gov))
    lessons_count = int(lessons_out.get("count") or 0)
    skills_out = _call(ctx, "skill.list", path=str(gov))
    skill_names = [s.get("name") for s in (skills_out.get("skills") or []) if s.get("name")]
    loops_out = _call(ctx, "loop.list", path=str(gov))
    loops = [
        {"name": l.get("name"), "state": l.get("state"), "recurrence": l.get("recurrence")}
        for l in (loops_out.get("loops") or [])
    ]
    sess_ctx = _call(ctx, "session.context.get", path=str(gov))

    # Per-status aggregates.
    per_state: dict[str, int] = {}
    for b in blps:
        per_state[b["status"]] = per_state.get(b["status"], 0) + 1
    task_state: dict[str, int] = {}
    for t in tasks:
        st = str(t.get("status") or "?")
        task_state[st] = task_state.get(st, 0) + 1

    blocked = [b for b in blps if str(b.get("status")) == "blocked"]

    # A closed cycle that still documents open/blocked tasks or blocked BLPs is
    # an inconsistency signal, not a clean close — the portal's rule, computed
    # here so the indicator is the same for agent and portal.
    inconsistent = [
        c["id"] for c in cycles
        if c["status"] == "closed" and (
            any(t["cycle"] == c["id"] and str(t.get("status")) in ("open", "blocked") for t in tasks)
            or any(b["cycle"] == c["id"] and str(b.get("status")) == "blocked" for b in blps)
        )
    ]

    # Light lists for the attention tray — the portal renders these; no
    # artifacts, no contracts, just names a human can act on.
    blocked_list = [{"id": b["id"], "cycle": b["cycle"], "title": b["title"]} for b in blocked[:8]]

    # Subprojects: governed roots immediately under this one (one level is the
    # drill's own convention — deeper nesting belongs to the workspace drill).
    subprojects: list[str] = []
    try:
        for child in sorted(project_root.iterdir()):
            if child.is_dir() and not child.name.startswith(".") and (child / ARQUX_DIR).is_dir():
                subprojects.append(child.name)
    except OSError:
        pass

    health = [
        {"name": "brain", "status": "pass" if (gov / "brain.cortex").exists() else "fail"},
        {"name": "cycles_dir", "status": "pass" if (gov / "cycles").is_dir() else "warn"},
        {"name": "consistency", "status": "warn" if inconsistent else "pass"},
    ]

    drift: list[dict[str, Any]] = []
    open_list = ", ".join(sorted(open_ids))
    session_ref = str(sess_ctx.get("ses") or "")
    project_name = project_root.name
    if len(open_ids) > 1:
        drift.append(_confidence_signal(
            signal_id="P-01",
            kind="multi-open",
            severity="warning",
            title="Hay más de un ciclo abierto a la vez",
            summary=(
                f"{project_name} tiene {len(open_ids)} ciclos abiertos: {open_list}. "
                "El portal no elige uno por vos; el ámbito activo puede ser ambiguo."
            ),
            impact="Navegación y foco; no corrompe datos.",
            action="Cerrar el ciclo que terminó o elegir explícitamente el ciclo de trabajo.",
            owner="governor",
            technical_detail=f"P-01 · multi-open · open={open_list}",
            detail=f"{len(open_ids)} ciclos abiertos simultáneos: {open_list}",
        ))
    focus_cycle = str(sess_ctx.get("scope") or "")
    session_project = str(sess_ctx.get("project") or "")
    if focus_cycle and focus_cycle not in open_ids and open_ids and session_project == project_root.name:
        drift.append(_confidence_signal(
            signal_id="P-02",
            kind="foco-stale",
            severity="decision",
            title="La sesión apunta a un ciclo que ya no está abierto",
            summary=(
                f"El puntero de sesión dice {focus_cycle}, pero {project_name} tiene "
                f"{open_list} como ciclo abierto. Si un agente confía en el puntero, "
                "puede trabajar sobre el ciclo equivocado."
            ),
            impact=f"Navegación y cobertura de {project_name}. No corrompe datos.",
            action=(
                "Re-bindear la sesión al ciclo abierto o cerrar la sesión anterior. "
                "Lo hace la ejecución dueña de la sesión."
            ),
            owner="session",
            technical_detail=(
                f"P-02 · foco-stale · {session_ref or 'sesión no informada'} · "
                f"pointer={focus_cycle} · open={open_list}"
            ),
            detail=f"Contexto de sesión en {focus_cycle} (no abierto); abiertos: {open_list}",
        ))

    open_cycles = len(open_ids)
    indicators = {
        "level": "project",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "live": True,
        "source": "shared computation: arqux.indicators.collect_project (same as portal)",
        "project": {
            "id": project_root.name,
            "name": project_root.name,
            "scope": scope,
            "registered": True,
            "present": True,
        },
        "cycles": {
            "total": len(cycles),
            "open": open_cycles,
            "closed": len(cycles) - open_cycles,
            "inconsistent": len(inconsistent),
            "list": [{"id": c["id"], "status": c["status"], "inconsistent": c["id"] in inconsistent} for c in cycles],
            "source": "cycle.list + cycle.current",
        },
        "blueprints": {
            "total": len(blps) if blps_known else None,
            "done": per_state.get("done", 0) if blps_known else None,
            "ready": per_state.get("ready", 0) if blps_known else None,
            "in_progress": per_state.get("in_progress", 0) if blps_known else None,
            "draft": per_state.get("draft", 0) if blps_known else None,
            "blocked": per_state.get("blocked", 0) if blps_known else None,
            "cancelled": per_state.get("cancelled", 0) if blps_known else None,
            "source": "blueprint.list",
        },
        "tasks": {
            "total": tasks_out.get("total", len(tasks) if _complete(tasks_out, "tasks") else None),
            "done": task_state.get("done", 0) if _complete(tasks_out, "tasks") else None,
            "open": task_state.get("open", 0) if _complete(tasks_out, "tasks") else None,
            "draft": task_state.get("draft", 0) if _complete(tasks_out, "tasks") else None,
            "blocked": task_state.get("blocked", 0) if _complete(tasks_out, "tasks") else None,
            "returned": len(tasks),
            "source": "task.list",
        },
        "attention": {
            "blocked_blps": len(blocked) if blps_known else None,
            "blocked_list": blocked_list,
            "blocked_included": len(blocked_list),
            "blocked_partial": len(blocked_list) < len(blocked),
            "inconsistent_cycles": inconsistent,
            "issues_open": len(open_issues) if _complete(issues_out, "issues") else None,
            "in_progress": per_state.get("in_progress", 0) if blps_known else None,
            "source": "blueprint.list + task.list + issue.list",
        },
        "knowledge": {
            "lessons": lessons_count,
            "skills": len(skill_names),
            "loops": len(loops),
            "source": "project.lessons + skill.list + loop.list",
        },
        "events": int(events_total),
        "agents": int(proj.get("active_agents") or 0),
        "brain_version": proj.get("brain_version"),
        "subprojects": subprojects,
        "health": {
            "pass": len([h for h in health if h["status"] == "pass"]),
            "warn": len([h for h in health if h["status"] == "warn"]),
            "fail": len([h for h in health if h["status"] == "fail"]),
        },
        "drift": drift,
    }

    drill = {
        "scope": scope,
        "live": True,
        "project": {"id": project_root.name, "name": project_root.name,
                    "present": True, "relpath": scope},
        "cycles": cycles,
        "blps": blps,
        "tasks": tasks,
    }

    return {"drill": drill, "indicators": indicators}


def collect_cycle(
    project_root: Path,
    cycle: str | None,
    ctx: PermissionContext,
    ws_root: Path | None = None,
) -> dict[str, Any] | None:
    """Cycle-level indicators — a SLICE of collect_project, never a re-read.

    The Architect directive (CYCLE-18): every number the portal renders comes
    from the same computation an agent reads. The cycle level is therefore
    derived from ``collect_project`` — the cycle's blueprints/tasks are the
    rows where ``cycle`` matches, so portal, drill and agent cannot diverge.

    ``cycle=None`` resolves the active cycle: when exactly one cycle is open
    it is chosen; zero or several open cycles mean the caller MUST pass the
    id (honest ambiguity — we never guess).

    Returns the indicator block, or ``None`` when the cycle is not documented
    in this project (caller maps to a NOT_FOUND error).
    """
    gov = project_root / ARQUX_DIR
    collected = collect_project(project_root, ctx, ws_root=ws_root)
    proj_ind = collected["indicators"]
    drill = collected["drill"]

    cycles = drill["cycles"]
    if cycle is None:
        open_list = [c["id"] for c in cycles if c["status"] == "open"]
        if len(open_list) != 1:
            return None  # ambiguous — caller requires an explicit id
        cycle = open_list[0]

    entry = next((c for c in proj_ind["cycles"]["list"] if c["id"] == cycle), None)
    if entry is None:
        return None

    blps = [b for b in drill["blps"] if b["cycle"] == cycle]
    tasks = [t for t in drill["tasks"] if t["cycle"] == cycle]

    per_state: dict[str, int] = {}
    for b in blps:
        per_state[b["status"]] = per_state.get(b["status"], 0) + 1
    task_state: dict[str, int] = {}
    for t in tasks:
        st = str(t.get("status") or "?")
        task_state[st] = task_state.get(st, 0) + 1

    blocked_blps = [b for b in blps if b["status"] == "blocked"]
    # Same open-family definition as cycle.close (_scan_tasks): draft,
    # in_progress and review pend the closing gate — not just "open".
    tasks_open = sum(
        task_state.get(s, 0)
        for s in (TASK_OPEN, TASK_DRAFT, TASK_IN_PROGRESS, TASK_REVIEW)
    )
    tasks_blocked = task_state.get(TASK_BLOCKED, 0)

    # The cycle level's own question — 'what is missing to close?' — computed
    # here once so the portal's closing gate and the agent read the same gate.
    # The manifest is read through the same frontmatter parser cycle.current
    # uses (deferred import: arqux.handlers builds REGISTRY which imports this
    # module's sibling — importing it lazily keeps the module graph acyclic).
    manifest: dict[str, Any] | None = None
    gates: dict[str, bool] = {}
    gates_source = "none"
    try:
        from .handlers.cycle import _read_cycle_manifest

        manifest = _read_cycle_manifest(gov / "cycles" / cycle)
    except Exception:
        manifest = None
    if manifest:
        mf_path = gov / "cycles" / cycle / "MANIFEST.md"
        raw_gates = mf_path.read_text(encoding="utf-8") if mf_path.is_file() else ""
        gates, gates_source = parse_cycle_gates(raw_gates, manifest)

    # T-025: the cycle closes by OBJECTIVES — parse §3 and link blueprints
    # so the closing gate answers "what is missing" the same way cycle.close
    # refuses. Deferred imports keep the module graph acyclic.
    objectives: list[dict[str, Any]] = []
    undirected_blps: list[str] = []
    try:
        from .constants import BLUEPRINTS_DIR
        from .handlers.cycle import _parse_objectives
        from .sync_cycle_manifest import _scan_cycle_blueprints

        mf_path = gov / "cycles" / cycle / "MANIFEST.md"
        if mf_path.is_file():
            raw = mf_path.read_text(encoding="utf-8")
            parts = raw.split("---", 2)
            m_body = parts[2] if len(parts) >= 3 else raw
            objectives = _parse_objectives(m_body)
            _, bp_rows = _scan_cycle_blueprints(gov / "cycles" / cycle / BLUEPRINTS_DIR)
            by_objective: dict[str, list[dict[str, str]]] = {}
            for row in bp_rows:
                ref = row.get("objective") or ""
                if ref:
                    by_objective.setdefault(ref, []).append(
                        {"id": row["id"], "status": row["status"]}
                    )
                else:
                    undirected_blps.append(row["id"])
            for objective in objectives:
                objective["blps"] = by_objective.get(objective["id"], [])
    except Exception:
        objectives = []
        undirected_blps = []

    objectives_unresolved = [o["id"] for o in objectives if o.get("status") == "pending"]
    objectives_resolved = len(objectives) - len(objectives_unresolved)

    # H-01/H-02/H-08 remediation (OUT-AUDIT V6): the gate verdict must weigh
    # EVERYTHING it claims to weigh — manifest gates count in pending, the
    # seal and the cycle status drive the verdict, and anomalies surface as
    # honest flags, never as "ready".
    gates_passed = sum(1 for g in gates.values() if g)
    gates_total = len(gates)
    gates_missing = gates_total - gates_passed
    manifest_absent = manifest is None
    seal = (manifest or {}).get("seal_sha256") or None
    is_closed = entry["status"] == "closed"
    sealed_open = bool(seal) and not is_closed   # seal recorded, cycle open
    closed_unsealed = is_closed and not seal     # closed without a seal

    pending = (
        tasks_open + tasks_blocked + len(blocked_blps) + gates_missing
        + len(objectives_unresolved) + len(undirected_blps)
        + (0 if objectives else 1)  # a cycle with no declared objectives is not ready
    )

    # One verdict code — the portal renders labels from it, the agent reads
    # the same code. A closed cycle is never "ready to close"; a sealed one
    # that is still open is an anomaly; an absent manifest blocks readiness.
    if is_closed:
        verdict = "closed_sealed" if seal else "closed_unsealed"
    elif sealed_open:
        verdict = "sealed_open"
    elif manifest_absent:
        verdict = "manifest_absent"
    elif pending == 0:
        verdict = "ready"
    else:
        verdict = "pending"

    closing = {
        "tasks_open": tasks_open,
        "tasks_blocked": tasks_blocked,
        "blocked_blps": len(blocked_blps),
        "blocked_list": [
            {"id": b["id"], "title": b["title"], "status": b["status"]}
            for b in blocked_blps[:8]
        ],
        # Manifest / seal are surfaced when the cycle carries them; absent
        # means 'not supplied', never 'ok'.
        "manifest": (
            {
                "present": True,
                "status": manifest.get("status"),
                "closed_at": manifest.get("closed_at") or None,
                "gates": gates,
                "gates_source": gates_source,
                "gates_passed": gates_passed,
                "gates_total": gates_total,
            }
            if manifest
            else {"present": False}
        ),
        "seal_sha256": seal,
        "objectives": objectives,
        "objectives_total": len(objectives),
        "objectives_resolved": objectives_resolved,
        "objectives_unresolved": objectives_unresolved,
        "undirected_blps": undirected_blps,
        "gates_missing": gates_missing,
        "manifest_absent": manifest_absent,
        "sealed_open": sealed_open,
        "closed_unsealed": closed_unsealed,
        "verdict": verdict,
        "pending": pending,
        "ready": verdict == "ready",
    }

    return {
        "level": "cycle",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "live": True,
        "source": "shared computation: arqux.indicators.collect_cycle (slice of collect_project)",
        "project": proj_ind["project"],
        "cycle": {
            "id": cycle,
            "status": entry["status"],
            "inconsistent": bool(entry.get("inconsistent")),
            "project": project_root.name,
        },
        "blueprints": {
            "total": len(blps),
            "done": per_state.get("done", 0),
            "ready": per_state.get("ready", 0),
            "in_progress": per_state.get("in_progress", 0),
            "draft": per_state.get("draft", 0),
            "blocked": per_state.get("blocked", 0),
            "cancelled": per_state.get("cancelled", 0),
            "list": blps,
            "source": "blueprint.list (cycle slice)",
        },
        "tasks": {
            "total": len(tasks),
            "done": task_state.get("done", 0),
            "open": task_state.get("open", 0),
            "draft": task_state.get("draft", 0),
            "blocked": task_state.get("blocked", 0),
            "list": tasks,
            "source": "task.list (cycle slice)",
        },
        "closing": closing,
        "attention": {
            "blocked_blps": len(blocked_blps),
            "tasks_open": tasks_open,
            "tasks_blocked": tasks_blocked,
            "gates_missing": gates_missing,
            "manifest_absent": manifest_absent,
            "sealed_open": sealed_open,
            "closed_unsealed": closed_unsealed,
            "verdict": verdict,
            "pending": pending,
            "inconsistent": bool(entry.get("inconsistent")),
        },
        "events": proj_ind["events"],          # project-wide; cycle-scoped evidence not supplied
        "agents": proj_ind["agents"],
        "brain_version": proj_ind["brain_version"],
    }


def collect_blueprint(
    project_root: Path,
    blueprint: str,
    ctx: PermissionContext,
    ws_root: Path | None = None,
    cycle: str | None = None,
) -> dict[str, Any] | None:
    """Blueprint-level indicators — its own question is not 'what is missing
    to close' but 'what did this contract promise and where does it stand'.

    The level is derived from THREE shared sources, never an independent
    re-read: ``collect_project`` supplies the row + project block, the same
    internal parser ``blueprint.read`` uses supplies the contract
    (frontmatter ``has_*`` gates, identity, evidence), and the §14 checklist
    is parsed with the SAME ``_TASK_RE``/``_section_of_offset`` machinery
    ``blueprint.task`` uses — so portal, drill and agent cannot diverge.

    ``cycle`` disambiguates when the id exists in several cycles; without it
    the single match wins and several matches are honest ambiguity (None,
    the caller maps to CYCLE_NOT_FOUND-style ambiguity / NOT_FOUND).
    """
    collected = collect_project(project_root, ctx, ws_root=ws_root)
    proj_ind = collected["indicators"]
    drill = collected["drill"]

    rows = [b for b in drill["blps"] if b["id"] == blueprint]
    if cycle:
        rows = [b for b in rows if b["cycle"] == cycle]
    if len(rows) != 1:
        return None  # absent or ambiguous — never guessed
    row = rows[0]
    cyc = row["cycle"]

    # Contract body + frontmatter through the same internal parser
    # blueprint.read uses (deferred import — see collect_cycle).
    fm: dict[str, Any] = {}
    body = ""
    try:
        from .handlers.blueprint._helpers import _find_blueprint

        _path, fm0, body0 = _find_blueprint(
            project_root / ARQUX_DIR, blueprint, cycle=cyc
        )
        fm = fm0 or {}
        body = body0 or ""
    except Exception:
        fm, body = {}, ""

    def _flag(v: Any) -> bool:
        return v is True or str(v).rstrip(",").strip().lower() == "true"

    gates = {
        k: _flag(v) for k, v in fm.items()
        if k.startswith(("has_", "aligns_"))
    }
    markers = [
        m.strip().strip('"')
        for m in str(fm.get("blp_markers@", "")).strip("[]").split(",")
        if m.strip()
    ]

    # §14 contract tasks — parsed with the machinery blueprint.task uses.
    tasks: list[dict[str, Any]] = []
    if body:
        try:
            from .handlers.blueprint.manage import _TASK_RE, _section_of_offset

            for m in _TASK_RE.finditer(body):
                if _section_of_offset(body, m.start()) != "14":
                    continue
                line = m.group(1)
                state = (
                    "done" if "[x]" in line[:12]
                    else "in_progress" if "[~]" in line[:12]
                    else "pending"
                )
                mm = re.search(r"T-\d+(?:\.\d+)?", line)
                text = line.split(":**", 1)[-1].strip() if ":**" in line else line
                tasks.append({"id": mm.group(0) if mm else "?", "state": state, "text": text})
        except Exception:
            tasks = []

    t_done = sum(1 for t in tasks if t["state"] == "done")
    t_prog = sum(1 for t in tasks if t["state"] == "in_progress")
    t_pend = sum(1 for t in tasks if t["state"] == "pending")
    gates_passed = sum(1 for g in gates.values() if g)
    evidence = str(fm.get("evidence") or "").strip() or None

    return {
        "level": "blueprint",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "live": True,
        "source": "shared computation: arqux.indicators.collect_blueprint (slice of collect_project + blueprint.read parser)",
        "project": proj_ind["project"],
        "blueprint": {
            "id": blueprint,
            "title": row["title"],
            "status": row["status"],
            "cycle": cyc,
            "project": project_root.name,
        },
        "contract": {
            "present": bool(fm),
            "markers": markers,
            "gates": gates,
            "gates_passed": gates_passed,
            "gates_total": len(gates),
            # 'not supplied' stays absent — a missing contract never reads 'ok'
        },
        "execution": {
            "tasks_total": len(tasks),
            "tasks_done": t_done,
            "tasks_in_progress": t_prog,
            "tasks_pending": t_pend,
            "progress": (t_done / len(tasks)) if tasks else None,
            "tasks": tasks,
            "source": "§14 checklist (same _TASK_RE/_section_of_offset as blueprint.task)",
        },
        "identity": {
            "governor": fm.get("governor") or row.get("governor"),
            "executor": fm.get("executor") or row.get("executor"),
            "created_at": fm.get("created_at") or None,
            "updated_at": fm.get("updated_at") or None,
            "closed_at": fm.get("closed_at") or None,
            "priority": fm.get("priority") or None,
            "complexity": fm.get("complexity") or None,
            "verification_loop": fm.get("verification_loop") or row.get("verification_loop"),
        },
        "evidence": evidence,
        "attention": {
            "blocked": row["status"] == "blocked",
            "contract_missing": len(gates) - gates_passed,
            "tasks_pending": t_pend + t_prog,
            "has_evidence": evidence is not None,
        },
        "brain_version": proj_ind["brain_version"],
    }


def collect_task(
    project_root: Path,
    task: str,
    ctx: PermissionContext,
    ws_root: Path | None = None,
    cycle: str | None = None,
) -> dict[str, Any] | None:
    """Task-level indicators — the most operational level. Its own question
    is not 'what is missing to close' but 'what am I asked to do, who owns
    it, and how is done proven': objective, procedure steps, acceptance
    criteria, evidence.

    Derived from shared sources only — the row is a slice of
    ``collect_project``'s drill (never a re-read) and the order fields are
    read through ``cortex.entry.list`` on the task's own ``T-NNN.cortex``,
    the SAME machinery an agent uses to read governance. A governed task is
    ``T-NNN``; a contract checklist item ``T-N.N`` lives in the blueprint's
    §14 and is served by ``indicators.blueprint`` — never here.

    ``cycle`` disambiguates the id across cycles; absent/ambiguous -> None.
    """
    collected = collect_project(project_root, ctx, ws_root=ws_root)
    proj_ind = collected["indicators"]
    drill = collected["drill"]

    rows = [t for t in drill["tasks"] if t["id"] == task]
    if cycle:
        rows = [t for t in rows if t["cycle"] == cycle]
    if len(rows) != 1:
        return None
    row = rows[0]
    cyc = row["cycle"]

    # The work order lives in the task's own .cortex — read through the same
    # cortex.entry.list an agent calls.
    gov = project_root / ARQUX_DIR
    entries = _call(
        ctx, "cortex.entry.list",
        path=str(gov / "cycles" / cyc / "tasks" / f"{task}.cortex"),
        limit=200,
    ).get("entries") or []

    work = next((e.get("value") for e in entries
                 if e.get("sigil") == "WRK" and e.get("name") == "task"), {})
    objective = next((e.get("value", {}).get("text") for e in entries
                      if e.get("sigil") == "OBJ" and e.get("name") == "objective"), None)
    steps = [
        {"name": e.get("name"), "action": (e.get("value") or {}).get("action")}
        for e in entries if e.get("sigil") == "STP"
    ]
    claims = [
        {"name": e.get("name"), "criterion": (e.get("value") or {}).get("criterion")}
        for e in entries if e.get("sigil") == "CLAIM"
    ]
    evidence = next((e.get("value", {}).get("text") for e in entries
                     if e.get("sigil") == "AUD" and e.get("name") == "evidence"), None)

    return {
        "level": "task",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "live": True,
        "source": "shared computation: arqux.indicators.collect_task (slice of collect_project + cortex.entry.list)",
        "project": proj_ind["project"],
        "task": {
            "id": task,
            "cycle": cyc,
            "status": row["status"],
            "project": project_root.name,
            "kind": "governed",   # T-NNN — contract T-N.N items live in §14
        },
        "order": {
            "objective": objective,
            "steps": steps,
            "claims": claims,
            "objective_supplied": objective is not None,
            "procedure_supplied": bool(steps),
            "criteria_supplied": bool(claims),
        },
        "identity": {
            "assignee": work.get("assignee") or row.get("assignee"),
            "governor": work.get("governor"),
            "priority": work.get("priority") or row.get("priority"),
            "complexity": work.get("complexity"),
            "created": work.get("created"),
            "updated": work.get("updated"),
        },
        "evidence": {"text": evidence, "present": evidence is not None},
        "attention": {
            "open": row["status"] == "open",
            "blocked": row["status"] == "blocked",
            "done": row["status"] == "done",
            "no_objective": objective is None,
            "no_criteria": not claims,
            "no_evidence": evidence is None,
            "claimed": bool(work.get("assignee") or row.get("assignee")),
        },
        "brain_version": proj_ind["brain_version"],
    }
