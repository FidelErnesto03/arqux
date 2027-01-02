"""Local Workbench UI 0.10.0. Reads plus dedicated authenticated state, vault and contract routes.

Spec v0.31 §12.1-12.2 + ADR-002: a single process exposes the workbench UI
and a *read-only* dispatcher equivalent to the MCP stdio path. The allowlist below admits only read handlers, and every
request goes through the same REGISTRY + PermissionContext the stdio
transport uses, so HTTP and stdio return identical payloads.

Non-negotiables (§7 of BLP-007):
  - Two modes: `arqux serve-ui` runs the listener in the foreground; the
    first MCP stdio client of a workspace spawns a DETACHED supervised
    listener (`--watch-clients`). Other stdio clients only register a
    heartbeat and reuse it.
  - Client lifecycle: each stdio writes `.arqux/serve-clients/<pid>.json`
    (heartbeat 2 s, stale 10 s). The supervised listener exits after 15 s
    with no live client — surviving the exit of the client that started it
    while any other client remains.
  - Single listener: `.arqux/serve.lock` guarantees 0/1 (owner lock + stale
    recovery + traspaso). A second listener refuses.
  - No external traffic: loopback only; static assets carry the same CSP as
    the C1-A demo (connect-src 'none', script-src 'self').
  - stdout stays clean: every log line goes to stderr (RNF-01).
  - Read-only by default: /api/* outside the allowlist -> 403; mutation routes are explicit.
    In addition to personal state and vault routes, contract edits include:
      * /api/identity_entry_update — one identity main-text field.
      * /api/cortex_entry_update   — one entry of an editable CORTEX artifact
        (identity, skill, project brain). The artifact path is DERIVED on the
        server from a validated identifier; the client never sends a path.
        Both share the same chain: explicit confirmation, expected_sha256
        guard, post-write verification, rollback on any mismatch, and a PULSE
        audit that also rolls back when it fails. The editable sigil→field
        allowlist is ``_EDITABLE_FIELDS``.
"""

from __future__ import annotations

import contextlib
import json
import mimetypes
import os
import re
import secrets
import signal
import socketserver
import sys
import threading
import time
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from . import config as runtime_config
from .constants import ARQUX_DIR, PRODUCT_NAME_TITLE, PRODUCT_NAME_UPPER, ROLE_AUDITOR
from .cortex_out import _out_fields
from .cycle_gates import parse_cycle_gates as _parse_cycle_gates
from .indicators import collect_project, collect_workspace
from .permissions import PermissionContext, PermissionDenied
from .portal_preferences import portal_state


def _call(ctx: PermissionContext, name: str, **kwargs: Any) -> dict[str, Any]:
    """Invoke a read handler through the same REGISTRY path as stdio."""
    from .handlers import REGISTRY

    try:
        return _out_fields(REGISTRY[name].fn(ctx=ctx, **kwargs))
    except Exception:
        return {}


def _live_snapshot(workspace: Path, ctx: PermissionContext) -> dict[str, Any]:
    """Rebuild the FULL UI snapshot live from the read handlers.

    Architect directive (CYCLE-18): every number the portal draws comes from
    the MCP. The collection lives in ``arqux.indicators.collect_workspace`` —
    the SAME function that backs the ``indicators.workspace`` MCP handler — so
    agent and portal read identical aggregates by construction.

    Same top-level schema as ``SNAPSHOT/snapshot.json`` so the frontend can
    run ``buildData(live)`` and render every section with real data. Sections
    that have no live read handler are returned honest — empty lists or
    explicit 'No suministrado' markers — never invented.
    """
    bundle = _cached_workspace(workspace, ctx)
    snap = bundle["snapshot"]
    key = str(workspace.resolve())
    with _SNAPSHOT_LOCK:
        slot = _SNAPSHOT_CACHE.get(key)
        updating = key in _SNAPSHOT_REFRESHING or (slot is not None and slot[1] is not bundle)
    return {**snap, "_portal": {"generation": bundle.get("_generation"),
                                "revision": bundle.get("_revision"), "refreshing": updating}}


# --- Read-only allowlist -----------------------------------------------------
# HTTP tool name (underscores) -> REGISTRY handler name (dots).
# Only read handlers are admitted; writes are unreachable through /api.
# G-12: generic cortex readers may not reach these governance subtrees.
_DENIED_READ_PARTS = frozenset({
    "identities", "timelog", "handoffs", "issues", "keys", "serve-clients",
})

READ_ALLOWLIST: dict[str, str] = {
    "workspace_status": "workspace.status",
    "workspace_lessons": "workspace.lessons",
    # T-004: the same indicator block the snapshot embeds, served as a handler.
    "indicators_workspace": "indicators.workspace",
    # T-007: project level of the vision-by-indicators pattern.
    "indicators_project": "indicators.project",
    # T-008: cycle level — a slice of collect_project, never a re-read.
    "indicators_cycle": "indicators.cycle",
    # T-009: blueprint level — contract gates + §14 execution.
    "indicators_blueprint": "indicators.blueprint",
    # T-010: task level — the governed work order (T-NNN).
    "indicators_task": "indicators.task",
    "indicators_coordination": "indicators.coordination",
    "coordination_state": "__coordination_state__",
    "project_status": "project.status",
    "project_lessons": "project.lessons",
    "cycle_list": "cycle.list",
    "cycle_current": "cycle.current",
    "handler_list": "handler.list",
    "handler_how_to": "handler.how_to",
    "cortex_read": "cortex.read",
    "cortex_entry_list": "cortex.entry.list",
    "cortex_entry_get": "cortex.entry.get",
    "cortex_render": "cortex.render",
    "cortex_verify": "cortex.verify",
    "cortex_corpus_list": "cortex.corpus.list",
    "cortex_corpus_query": "cortex.corpus.query",
    "cortex_learn": "cortex.learn",
    "blueprint_list": "blueprint.list",
    "blueprint_read": "blueprint.read",
    "cycle_read": "cycle.read",
    "task_list": "task.list",
    "task_read": "task.read",
    "session_status": "session.status",
    "session_context_get": "session.context.get",
    "timelog_query": "timelog.query",
    "timelog_summary": "timelog.summary",
    "evidence_list": "evidence.list",
    "evidence_read": "evidence.read",
    "issue_list": "issue.list",
    "issue_read": "issue.read",
    "skill_list": "skill.list",
    "skill_get": "skill.get",
    "identity_get": "identity.get",
    # BLP-024: runtime configuration read (writes use /api/config_set).
    "config_list": "config.list",
    "config_get": "config.get",
    # BLP-009: project credential metadata, read-only for the portal.
    "secret_list": "secret.list",
    "secret_verify": "secret.verify",
    # BLP-001 CYCLE-24: credential kind catalog (metadata only).
    "secret_kinds": "secret.kinds",
    # BLP-010: policy metadata/read; editing uses a same-site POST, not here.
    "secret_policy_get": "secret.policy.get",
    "secret_policy_list": "secret.policy.list",
    # BLP-012 CYCLE-24: grant metadata read (values never exposed).
    "secret_grant_list": "secret.grant.list",
    "identity_contract": "__identity_contract__",  # curated contract: agent_id only
    "identity_relations": "__identity_relations__",  # participation + contract edges
    "loop_list": "loop.list",
    "snapshot": "__snapshot__",  # live aggregate, not a single REGISTRY handler
    "cycle_manifest": "__manifest__",  # read-only MANIFEST.md body for the cycle view
    "relations": "__relations__",  # derived, verified edges for the Relaciones view
    "rev": "__rev__",  # lightweight governance revision for client polling
    "tour": "__tour__",  # onboarding guide, tour state and neutral connect block
    # Session-scoped grants: open sessions of one project (state read from the
    # timelog — the same source vault's expiry check uses, NOT the brain SES
    # entry, which can diverge after reopen/close conflicts).
    "project_sessions": "__project_sessions__",
}

CSP = (
    "default-src 'self'; script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'self'; font-src 'self' data:; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'"
)

# Live snapshot cache (H-011). collect_workspace reads every project's
# blueprints/issues; under several open tabs it saturated the listener and
# each request took ~43 s. A short TTL plus single-flight keeps one
# computation per window and serves the rest from memory: the portal stays
# live, and generated_at still tells the truth (≤ TTL old).
_SNAPSHOT_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_SNAPSHOT_LOCK = threading.Lock()
_SNAPSHOT_REFRESHING: set[str] = set()


def _portal_collect(workspace: Path, ctx: PermissionContext) -> dict[str, Any]:
    # Never attribute changes during collection to the previous generation.
    before = _revision_payload(workspace)["rev"]
    data = collect_workspace(workspace, ctx)
    after = _revision_payload(workspace)["rev"]
    return {**data, "_generation": secrets.token_hex(12),
            "_revision": before if before == after else None}


def _cached_workspace(
    workspace: Path,
    ctx: PermissionContext,
    ttl: float | None = None,
) -> dict[str, Any]:
    """Return collect_workspace() with TTL + single-flight + stale-while-revalidate.

    The first request computes once while holding the lock (no stampede).
    Once a snapshot exists, requests are served from memory immediately; if it
    is older than the TTL, one background thread refreshes it while the caller
    gets the previous snapshot. This keeps the portal responsive under several
    tabs and avoids the 42-50 s saturation behind H-011.
    """
    if ttl is None:
        ttl = float(runtime_config.get("portal.snapshot_ttl_s", path=workspace))
    key = str(workspace.resolve())
    now = time.time()
    with _SNAPSHOT_LOCK:
        hit = _SNAPSHOT_CACHE.get(key)
        if hit is not None:
            if (now - hit[0]) > ttl and key not in _SNAPSHOT_REFRESHING:
                _SNAPSHOT_REFRESHING.add(key)

                def _refresh() -> None:
                    data: dict[str, Any] | None = None
                    try:
                        data = _portal_collect(workspace, ctx)
                    except Exception:  # noqa: BLE001 — keep serving the last good snapshot
                        data = None
                    with _SNAPSHOT_LOCK:
                        if data is not None:
                            _SNAPSHOT_CACHE[key] = (time.time(), data)
                        _SNAPSHOT_REFRESHING.discard(key)

                threading.Thread(
                    target=_refresh,
                    daemon=True,
                    name="arqux-snapshot-refresh",
                ).start()
            return hit[1]
        data = _portal_collect(workspace, ctx)
        _SNAPSHOT_CACHE[key] = (time.time(), data)
        return data


def _find_workspace(start: str | None) -> Path | None:
    """Return the workspace *root* (the parent of .arqux/), or None."""
    from .state import find_workspace_root

    root = find_workspace_root(start=start or os.getcwd())
    if root is None:
        return None
    root = Path(root)
    # find_workspace_root resolves to the .arqux/ dir itself.
    return root.parent if root.name == ARQUX_DIR else root


class _LockError(RuntimeError):
    pass


class ServeLock:
    """Owner lock guaranteeing a single UI listener per workspace (0/1).

    Writes `.arqux/serve.lock` with pid + port + heartbeat epoch. A stale
    lock (dead pid or heartbeat older than ``stale_after`` s) is reclaimed.
    """

    def __init__(self, workspace: Path, stale_after: float = 10.0):
        self.workspace = workspace
        self.stale_after = stale_after
        self.path = workspace / ARQUX_DIR / "serve.lock"
        self._hb: threading.Event | None = None
        self._writer: threading.Thread | None = None
        self.port: int | None = None

    def _read(self) -> dict[str, Any]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _pid_alive(self, pid: int) -> bool:
        return _pid_alive(pid)

    def acquire(self, port: int) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _attempt in range(4):
            info = self._read()
            pid = int(info.get("pid") or 0)
            hb = float(info.get("hb") or 0)
            alive = bool(pid and self._pid_alive(pid) and (time.time() - hb) <= self.stale_after)
            if info and alive:
                raise _LockError(
                    f"UI listener already running (pid={pid} port={info.get('port')}). "
                    "One portal per workspace — ADR-002 AC-SINGLE."
                )
            if info and not alive:
                # Stale lock (dead pid or expired heartbeat) — reclaim it.
                self.path.unlink(missing_ok=True)
            try:
                # O_EXCL so two racers cannot both create the file.
                fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                # Another process won between the stale check and create —
                # re-read to decide (live -> refuse, stale -> reclaim).
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"pid": os.getpid(), "port": port, "hb": time.time()}, fh)
            self.port = port
            self._start_heartbeat()
            return
        raise _LockError("could not acquire UI listener lock")

    def _start_heartbeat(self) -> None:
        self._hb = threading.Event()

        def beat() -> None:
            while not (self._hb and self._hb.wait(2.0)):
                try:
                    info = self._read()
                    if int(info.get("pid") or 0) == os.getpid():
                        info["hb"] = time.time()
                        _atomic_json(self.path, info)
                except Exception:
                    return

        self._writer = threading.Thread(target=beat, daemon=True, name="arqux-ui-lock")
        self._writer.start()

    def release(self) -> None:
        if self._hb:
            self._hb.set()
        # Never race the final heartbeat against removal of serve.lock.
        if self._writer and self._writer is not threading.current_thread():
            self._writer.join()
            self._writer = None
        try:
            info = self._read()
            if int(info.get("pid") or 0) == os.getpid():
                self.path.unlink(missing_ok=True)
        except Exception:
            pass


CLIENTS_DIR = "serve-clients"
AUTOSTART_PORT = int(os.environ.get("ARQUX_UI_PORT", "43100"))


def _pid_alive(pid: int) -> bool:
    if os.name == "nt":
        # os.kill(pid, 0) on Windows calls TerminateProcess, so probe the
        # process handle instead of treating signal 0 as an existence check.
        try:
            import ctypes

            process_query_limited_information = 0x1000
            still_active = 259
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel32.OpenProcess.restype = ctypes.c_void_p
            kernel32.OpenProcess.argtypes = [
                ctypes.c_uint32,
                ctypes.c_int,
                ctypes.c_uint32,
            ]
            kernel32.GetExitCodeProcess.restype = ctypes.c_int
            kernel32.GetExitCodeProcess.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_ulong),
            ]
            kernel32.CloseHandle.restype = ctypes.c_int
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            handle = kernel32.OpenProcess(process_query_limited_information, False, int(pid))
            if not handle:
                kernel32.GetLastError.restype = ctypes.c_ulong
                # ERROR_ACCESS_DENIED (5): the process exists but cannot be queried.
                return kernel32.GetLastError() == 5
            try:
                exit_code = ctypes.c_ulong()
                if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return False
                return exit_code.value == still_active
            finally:
                kernel32.CloseHandle(handle)
        except Exception as exc:
            sys.stderr.write(f"[arqux] Windows pid probe failed for {pid}: {exc}\n")
            return False
    try:
        os.kill(pid, 0)
    except (OSError, OverflowError):
        return False
    return True


def _clients_dir(workspace: Path) -> Path:
    return workspace / ARQUX_DIR / CLIENTS_DIR


def _atomic_json(path: Path, data: dict[str, Any]) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


class ClientLease:
    """Heartbeat registration of one stdio client in the workspace.

    The supervised portal exits only when no live client remains; a client is
    live while its pid exists and its heartbeat is fresh. Registration happens
    before the portal is ensured so a booting watchdog never sees zero clients
    by race.
    """

    def __init__(self, workspace: Path, heartbeat: float | None = None) -> None:
        self.workspace = workspace
        self.path = _clients_dir(workspace) / f"{os.getpid()}.json"
        if heartbeat is None:
            heartbeat = float(runtime_config.get("portal.client_heartbeat_s", path=workspace))
        self.heartbeat = heartbeat
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _beat(self) -> None:
        data = {"pid": os.getpid(), "started": self.started, "hb": time.time()}
        _atomic_json(self.path, data)

    def start(self) -> ClientLease:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.started = time.time()
        self._beat()
        def loop() -> None:
            while not self._stop.wait(self.heartbeat):
                try:
                    self._beat()
                except OSError:
                    return
        self._thread = threading.Thread(target=loop, daemon=True, name="arqux-ui-client-hb")
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=max(1.0, self.heartbeat * 2))
            self._thread = None
        with contextlib.suppress(OSError):
            self.path.unlink(missing_ok=True)


def live_clients(workspace: Path, now: float | None = None, stale: float | None = None, prune: bool = False) -> list[dict[str, Any]]:
    """Clients with a live pid and a fresh heartbeat; optionally prune stale files."""
    if stale is None:
        stale = float(runtime_config.get("portal.client_stale_s", path=workspace))
    moment = time.time() if now is None else now
    out: list[dict[str, Any]] = []
    directory = _clients_dir(workspace)
    try:
        files = list(directory.glob("*.json"))
    except OSError:
        return out
    for path in files:
        try:
            info = json.loads(path.read_text(encoding="utf-8"))
            pid = int(info.get("pid") or 0)
            hb = float(info.get("hb") or 0)
        except Exception:
            info, pid, hb = {}, 0, 0.0
        alive = pid > 0 and _pid_alive(pid) and (moment - hb) <= stale
        if alive:
            out.append(info)
        elif prune:
            with contextlib.suppress(OSError):
                path.unlink(missing_ok=True)
    return out


def portal_is_live(workspace: Path, stale: float = 10.0) -> dict[str, Any] | None:
    """Return serve.lock info when the recorded portal pid is alive and fresh."""
    try:
        info = json.loads((workspace / ARQUX_DIR / "serve.lock").read_text(encoding="utf-8"))
        pid = int(info.get("pid") or 0)
        hb = float(info.get("hb") or 0)
    except Exception:
        return None
    if pid > 0 and _pid_alive(pid) and (time.time() - hb) <= stale:
        return info
    return None


def _resolve_static(workspace: Path, static: str | None) -> Path:
    """Resolve the UI root: explicit override, else the packaged Workbench.

    The workspace is a data boundary, not a frontend trust boundary. Serving
    ``workspace/dist`` or a child project's ``dist`` would give foreign HTML
    the portal cookie/token; only ``--static``/``ARQUX_UI_STATIC`` may override
    the packaged UI.
    """
    if static:
        return Path(static).resolve()
    env = os.environ.get("ARQUX_UI_STATIC")
    packaged = Path(__file__).resolve().parent / "ui" / "static"
    candidates = [Path(env)] if env else []
    candidates.append(packaged)
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate.resolve()
    return packaged.resolve()


def serve_url_path(workspace: Path) -> Path:
    return workspace / ARQUX_DIR / "serve.url"


def write_serve_url(workspace: Path, port: int) -> str:
    url = f"http://127.0.0.1:{port}/"
    path = serve_url_path(workspace)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(url + "\n", encoding="utf-8")
        os.chmod(path, 0o644)
    except OSError:
        pass
    # Keep an installed portable landing page pointing at the live URL.
    if (workspace / "Portal ArqUX.html").exists():
        try:
            from .portal_link import write_shortcuts

            write_shortcuts(workspace, url)
        except Exception:
            pass
    return url


def portal_url(workspace: Path) -> str | None:
    info = portal_is_live(workspace)
    if info is None:
        return None
    port = info.get("port")
    return f"http://127.0.0.1:{port}/" if port else None


def wait_portal_url(workspace: Path, timeout: float = 8.0) -> str | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        url = portal_url(workspace)
        if url:
            return url
        time.sleep(0.1)
    return None


def stop_portal(workspace: Path, timeout: float = 5.0) -> bool:
    info = portal_is_live(workspace)
    if info is None:
        return False
    pid = int(info.get("pid") or 0)
    if pid <= 0:
        return False
    try:
        # Windows: os.kill(pid, SIGTERM) is TerminateProcess (hard kill; the
        # target's handlers/serve.lock cleanup do not run).
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    deadline = time.time() + timeout
    while time.time() < deadline:
        if portal_is_live(workspace) is None:
            return True
        time.sleep(0.1)
    return portal_is_live(workspace) is None


def ensure_ui_portal(path: str | None = None, port: int | None = None, static: str | None = None, supervised: bool = True) -> dict[str, Any]:
    """Register this stdio client and start the detached portal if none is live.

    Fire-and-forget: the child is session-detached, logs to .arqux/serve-ui.log
    and owns the single-listener lock. Never writes to stdout.
    """
    import subprocess

    workspace = _find_workspace(path)
    if workspace is None:
        return {"started": False, "reason": "no-workspace"}
    lease = ClientLease(workspace).start()
    live = portal_is_live(workspace)
    if live is not None:
        return {"started": False, "reason": "already-running", "port": live.get("port"), "lease": lease}

    static_root = _resolve_static(workspace, static)
    if not (static_root / "index.html").is_file():
        return {"started": False, "reason": "no-static", "static": str(static_root), "lease": lease}

    target_port = AUTOSTART_PORT if port is None else port
    cmd = [sys.executable, "-m", "arqux", "serve-ui", "--path", str(workspace), "--port", str(target_port)]
    if supervised:
        cmd.append("--watch-clients")
    cmd += ["--static", str(static_root)]
    log_path = workspace / ARQUX_DIR / "serve-ui.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(log_path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with contextlib.suppress(OSError):
        os.chmod(log_path, 0o600)
    log = os.fdopen(fd, "a", encoding="utf-8")
    popen_kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": log,
        "stderr": log,
        "close_fds": True,
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )
    else:
        popen_kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(cmd, cwd=str(workspace), **popen_kwargs)
    finally:
        log.close()
    return {"started": True, "reason": "spawned", "pid": proc.pid, "port": target_port, "log": str(log_path), "lease": lease}


def _drill_payload(workspace: Path, scope: str, ctx: PermissionContext) -> dict[str, Any]:
    """Hydrated detail for ONE governed project (lazy exploration drill).

    Returns {scope, project, cycles, blps, tasks} for <workspace>/<scope>/.arqux.
    Raises _LockError(NOT_FOUND) when scope is not a governed root — never an
    empty/silent payload. scope is anchored to the workspace like any path.

    T-007: delegates to ``arqux.indicators.collect_project`` — the SAME
    computation the ``indicators.project`` handler serves — so the portal's
    drill and the agent's indicator read cannot diverge.
    """
    name = _workspace_path(scope, workspace)
    proj_dir = Path(name)
    gov = proj_dir / ARQUX_DIR
    if not gov.is_dir():
        raise _LockError(f"not-found: '{scope}' is not a governed project root")

    return collect_project(proj_dir, ctx, ws_root=workspace)["drill"]


def _workspace_path(raw: Any, workspace: Path) -> str | None:
    """Resolve a query-supplied path against the governance boundary.

    Returns the resolved absolute path as str, or None when it escapes the
    workspace (H-01). A None/empty raw means 'not supplied'.
    """
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    try:
        cand = Path(str(raw)).expanduser()
        resolved = (workspace / cand).resolve() if not cand.is_absolute() else cand.resolve()
    except (OSError, RuntimeError):
        raise _LockError("path could not be resolved")
    root = workspace.resolve()
    if resolved != root and root not in resolved.parents:
        raise _LockError(f"path escapes workspace boundary: {raw!r}")
    return str(resolved)


_MANIFEST_CYCLE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,64}$")


def _parse_manifest_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Split MANIFEST.md into scalar frontmatter and body.

    Mirrors the handler parser (``handlers.cycle._read_cycle_manifest``) but
    skips ``{...}`` blocks (``quality_gates@``) instead of flattening them
    into fake keys — the portal shows the gates from ``indicators.cycle``,
    not from raw YAML. Returns ``({}, text)`` when no frontmatter exists.
    """
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    fm: dict[str, str] = {}
    in_block = False
    for line in parts[1].strip().splitlines():
        line = line.strip()
        if in_block:
            if line.endswith("}") or line == "}":
                in_block = False
            continue
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if value.endswith("{") or value == "{":
            in_block = True
            continue
        if len(value) >= 2 and value[0] == value[-1] == '"':
            value = value[1:-1]
        fm[key.strip()] = value
    return fm, parts[2].lstrip("\n")


def _relations_payload(workspace: Path, scope: str, ctx: PermissionContext) -> dict[str, Any]:
    """Read-only, derived relation edges for one project scope.

    Only edges that the governed readers already expose are emitted:
    project contains cycle, cycle contains blueprint, cycle contains task.
    No inference, no aliases, no cross-project links.
    """
    drill = _drill_payload(workspace, scope, ctx)
    canonical = str(drill.get("scope") or scope)
    edges: list[dict[str, Any]] = []
    nodes: dict[tuple[str, str], dict[str, str]] = {
        ("project", canonical): {"kind": "project", "id": canonical}
    }

    def add_node(kind: str, ident: Any) -> None:
        key = (kind, str(ident))
        nodes.setdefault(key, {"kind": kind, "id": str(ident)})

    for cycle in drill.get("cycles") or []:
        cid = str(cycle.get("id") or "")
        if not cid:
            continue
        add_node("cycle", cid)
        edges.append({
            "from": {"kind": "project", "id": canonical},
            "type": "contains",
            "to": {"kind": "cycle", "id": cid},
            "source": "cycle.list",
        })
    for blp in drill.get("blps") or []:
        bid, cid = str(blp.get("id") or ""), str(blp.get("cycle") or "")
        if not bid or not cid:
            continue
        add_node("blueprint", bid)
        edges.append({
            "from": {"kind": "cycle", "id": cid},
            "type": "contains",
            "to": {"kind": "blueprint", "id": bid},
            "source": "blueprint.list",
        })
    for task in drill.get("tasks") or []:
        tid, cid = str(task.get("id") or ""), str(task.get("cycle") or "")
        if not tid or not cid:
            continue
        add_node("task", tid)
        edges.append({
            "from": {"kind": "cycle", "id": cid},
            "type": "contains",
            "to": {"kind": "task", "id": tid},
            "source": "task.list",
        })
    return {
        "scope": canonical,
        "live": True,
        "nodes": list(nodes.values()),
        "edges": edges,
        "sources": ["cycle.list", "blueprint.list", "task.list"],
    }


def _revision_payload(workspace: Path) -> dict[str, Any]:
    """Lightweight revision of the whole governed workspace tree.

    Scans every ``.arqux`` directory under the workspace (workspace-level and
    nested projects) for governance files, excluding archives/backups/locks.
    Only relative paths feed the hash; no path or content is returned.
    """
    import hashlib
    import os

    root = workspace.resolve()
    digest = hashlib.sha256()
    files = 0
    seen: set[str] = set()
    skip_dirs = {
        ".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build",
        ".pytest_cache", ".mypy_cache", ".ruff_cache", "archive", "backups",
        "behavior-pending", "user-pending", "user-audit", "serve-clients", "contexts",
    }
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs and not d.startswith(".git"))
        base = Path(dirpath)
        try:
            rel_parts = base.relative_to(root).parts
        except ValueError:
            continue
        if ".arqux" not in rel_parts:
            continue
        for fname in sorted(filenames):
            if (
                fname.endswith((".lock", ".tmp", ".pyc"))
                or ".bak" in fname
                or fname.startswith("serve.")
                or fname == "portal-state.json"
            ):
                continue
            if not fname.endswith((".cortex", ".md", ".json", ".yaml", ".yml")):
                continue
            path = base / fname
            try:
                resolved = path.resolve()
                stat = resolved.stat()
                rel = resolved.relative_to(root).as_posix()
            except (OSError, ValueError):
                continue
            if rel in seen:
                continue
            seen.add(rel)
            digest.update(f"{rel}\0{stat.st_mtime_ns}\0{stat.st_size}\n".encode())
            files += 1
    return {"rev": digest.hexdigest()[:16], "files": files}

def _manifest_payload(workspace: Path, params: dict[str, Any]) -> dict[str, Any]:
    """Read-only ``MANIFEST.md`` body for one cycle (portal content card).

    The caller-supplied project path is anchored to the workspace boundary
    (H-01) and the cycle id is a plain identifier, so neither can traverse.
    A missing manifest is reported as ``present: false`` — the cycle simply
    may not declare one; that is not an error.
    """
    import hashlib

    cycle = str(params.get("cycle") or "").strip()
    if not _MANIFEST_CYCLE_RE.match(cycle):
        raise _LockError("cycle id is not a plain identifier")
    resolved = _workspace_path(params.get("path"), workspace) or str(workspace.resolve())
    root = Path(resolved)
    ws = workspace.resolve()
    candidates = (
        root / ARQUX_DIR / "cycles" / cycle / "MANIFEST.md",
        root / "cycles" / cycle / "MANIFEST.md",
    )
    for cand in candidates:
        try:
            target = cand.resolve()
        except OSError:
            continue
        if target != ws and ws not in target.parents:
            raise _LockError(f"manifest path escapes workspace boundary: {cand}")
        if not target.is_file():
            continue
        data = target.read_bytes()
        try:
            rel = target.relative_to(ws).as_posix()
        except ValueError:
            rel = str(target)
        text = data.decode("utf-8", errors="replace")
        frontmatter, body = _parse_manifest_frontmatter(text)
        gates, gates_source = _parse_cycle_gates(text)
        return {
            "cycle": cycle,
            "present": True,
            "path": rel,
            "content": text,
            "frontmatter": frontmatter,
            "body": body,
            "gates": gates,
            "gates_source": gates_source,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data),
            "mtime": target.stat().st_mtime,
        }
    return {"cycle": cycle, "present": False}


_IDENTITY_AGENT_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_IDENTITY_GLOSSARY_RE = re.compile(
    r"^#\s*([A-Z][A-Z0-9_]{1,9})\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([HMB])\s*\|\s*([^|]+?)\s*\|\s*(.+?)\s*$"
)


def _identity_glossary(content: str) -> dict[str, dict[str, str]]:
    """Read the sigil glossary declared in the CORTEX $0 comments."""
    out: dict[str, dict[str, str]] = {}
    for line in str(content or "").splitlines():
        match = _IDENTITY_GLOSSARY_RE.match(line)
        if not match:
            continue
        sigil, name, kind, risk, layer, desc = (part.strip() for part in match.groups())
        out[sigil] = {
            "name": name,
            "type": kind,
            "risk": risk,
            "layer": layer,
            "description": desc,
        }
    return out


def _hcortex_omissions(markdown: str) -> list[dict[str, str]]:
    """Extract the HCORTEX 'Omissions by profile' table."""
    marker = "Omissions by profile"
    if marker not in str(markdown or ""):
        return []
    tail = str(markdown).split(marker, 1)[1]
    rows: list[dict[str, str]] = []
    for line in tail.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 5:
            continue
        if cells[0].lower() in {"section", "---"} or set(cells[0]) <= {"-", ":", " "}:
            continue
        rows.append({
            "section": cells[0],
            "sigil": cells[1],
            "name": cells[2],
            "plevel": cells[3],
            "reason": "|".join(cells[4:]).strip(),
        })
    return rows


def _identity_contract_payload(
    workspace: Path, params: dict[str, Any], ctx: PermissionContext
) -> dict[str, Any]:
    """Project one identity contract into curated, HCORTEX and raw CORTEX.

    Scoped by ``agent_id`` only: the handler resolves the identity through
    ``identity.get`` and never accepts a caller-supplied path. The generic
    cortex readers keep denying ``identities/`` (G-12); this derived endpoint
    is the narrow, read-only exception for the identity detail.
    """
    from .handlers import REGISTRY

    if "path" in params:
        raise _LockError("identity_contract does not accept path")
    agent_id = str(params.get("agent_id") or "alfred").strip().casefold()
    if not _IDENTITY_AGENT_RE.match(agent_id):
        raise _LockError("agent_id is not a plain identifier")

    ctx.check("identity.get", agent_id=agent_id, path=str(workspace))
    identity = _out_fields(
        REGISTRY["identity.get"].fn(agent_id=agent_id, path=str(workspace), ctx=ctx)
    )
    content = identity.get("content")
    identity_path = identity.get("path")
    if not isinstance(content, str) or not identity_path:
        raise _LockError(f"identity not found or unreadable: {agent_id}")

    ctx.check("cortex.read", path=identity_path)
    parsed = _out_fields(
        REGISTRY["cortex.read"].fn(path=identity_path, mode="cortex", ctx=ctx)
    )
    hcortex = _out_fields(
        REGISTRY["cortex.read"].fn(path=identity_path, mode="hcortex", ctx=ctx)
    )
    glossary = _identity_glossary(content)
    sections: list[dict[str, Any]] = []
    flat: list[dict[str, Any]] = []
    for section in parsed.get("sections") or []:
        entries: list[dict[str, Any]] = []
        for raw_entry in section.get("entries") or []:
            sigil = str(raw_entry.get("sigil") or "")
            meta = glossary.get(sigil, {})
            entry = {
                "sigil": sigil,
                "name": raw_entry.get("name"),
                "attrs": raw_entry.get("value") or {},
                "risk": meta.get("risk"),
                "layer": meta.get("layer"),
                "type": meta.get("type"),
                "description": meta.get("description"),
            }
            entries.append(entry)
            flat.append({**entry, "section": section.get("id"), "section_title": section.get("title")})
        sections.append({
            "id": section.get("id"),
            "title": section.get("title"),
            "entries": entries,
        })

    return {
        "agent_id": identity.get("agent_id") or agent_id,
        "source": identity.get("source"),
        "path": identity_path,
        "size_bytes": identity.get("size_bytes") or len(content.encode("utf-8")),
        "sha256": __import__("hashlib").sha256(content.encode("utf-8")).hexdigest(),
        "content": content,
        "hcortex": hcortex.get("content") or "",
        "sections": sections,
        "entries": flat,
        "glossary": glossary,
        "omissions": _hcortex_omissions(hcortex.get("content") or ""),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _identity_relations_payload(
    workspace: Path, params: dict[str, Any], ctx: PermissionContext
) -> dict[str, Any]:
    """Participation of one identity, derived from declared session records.

    Source: ``SES:<id>{...}`` entries in each project's brain.cortex. Only
    sessions whose ``agent`` matches exactly are included; the project is the
    one that declared the session, never a guess from a note or name.
    """
    from .core.primitives import parse_attrs

    if "path" in params:
        raise _LockError("identity_relations does not accept path")
    agent_id = str(params.get("agent_id") or "alfred").strip().casefold()
    if not _IDENTITY_AGENT_RE.match(agent_id):
        raise _LockError("agent_id is not a plain identifier")

    contract = _identity_contract_payload(workspace, {"agent_id": agent_id}, ctx)
    sessions: dict[tuple[str, str], dict[str, Any]] = {}
    scanned = 0
    for project in sorted(workspace.iterdir(), key=lambda p: p.name.casefold()):
        if not project.is_dir():
            continue
        brain = project / ARQUX_DIR / "brain.cortex"
        if not brain.is_file():
            continue
        scanned += 1
        try:
            text = brain.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            match = re.match(r"^SES:([A-Za-z0-9_.-]+)\{(.*)\}\s*$", line.strip())
            if not match:
                continue
            try:
                attrs = parse_attrs("{" + match.group(2) + "}")
            except Exception:
                continue
            recorded_agent = str(attrs.get("agent") or "").strip().casefold()
            if recorded_agent != agent_id:
                continue
            project_id = project.name
            ses_id = match.group(1)
            if not re.match(r"^SES\d{3,}$", ses_id):
                continue
            key = (project_id, ses_id)
            if key in sessions:
                continue
            sessions[key] = {
                "id": ses_id,
                "project": project_id,
                "agent": attrs.get("agent") or agent_id,
                "state": attrs.get("state") or "",
                "scope": attrs.get("scope") or "",
                "date": attrs.get("date") or "",
                "timelog": attrs.get("timelog") or "",
            }

    rows = sorted(sessions.values(), key=lambda s: (str(s.get("date") or ""), s["id"]), reverse=True)
    project_map: dict[str, dict[str, Any]] = {}
    for session in rows:
        pid = session["project"]
        item = project_map.setdefault(pid, {
            "id": pid,
            "sessions": 0,
            "open": 0,
            "latest": "",
            "session_ids": [],
        })
        item["sessions"] += 1
        item["open"] += 1 if session.get("state") == "open" else 0
        item["session_ids"].append(session["id"])
        if not item["latest"] or str(session.get("date") or "") > item["latest"]:
            item["latest"] = str(session.get("date") or "")
    projects = sorted(project_map.values(), key=lambda p: (p["latest"], p["id"]), reverse=True)

    edges: list[dict[str, Any]] = []
    for project in projects:
        edges.append({
            "from": {"kind": "identity", "id": agent_id},
            "type": "participates_in",
            "to": {"kind": "project", "id": project["id"]},
            "source": "brain.cortex SES",
        })
    for session in rows:
        edges.append({
            "from": {"kind": "identity", "id": agent_id},
            "type": "opened",
            "to": {"kind": "session", "id": session["id"]},
            "source": "brain.cortex SES",
        })
    for section in contract.get("sections") or []:
        edges.append({
            "from": {"kind": "identity", "id": agent_id},
            "type": "has_contract",
            "to": {"kind": "section", "id": str(section.get("id") or "")},
            "source": "identity_contract",
        })

    return {
        "agent_id": contract.get("agent_id") or agent_id,
        "source": contract.get("source"),
        "sessions": rows,
        "projects": projects,
        "edges": edges,
        "contract": {
            "sections": len(contract.get("sections") or []),
            "entries": len(contract.get("entries") or []),
            "omissions": len(contract.get("omissions") or []),
        },
        "scanned_projects": scanned,
        "sources": ["identity_contract", "brain.cortex SES"],
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _skill_edit_payload(
    workspace: Path, data: dict[str, Any], ctx: PermissionContext
) -> dict[str, Any]:
    """Governed skill entry editing through skill.edit (BLP-015 parity)."""
    import hashlib as _hashlib

    from .handlers import REGISTRY

    if not isinstance(data, dict):
        raise _LockError("body must be a json object")
    if data.get("confirm") is not True:
        raise _LockError("explicit confirmation is required")
    if str(getattr(ctx, "agent_id", "") or "").strip().lower() in ("", "anonymous"):
        raise _LockError(
            "the portal has no resolved identity; a governed write cannot be "
            "audited without an actor"
        )
    name = str(data.get("name") or "").strip()
    if not name or "/" in name or ".." in name:
        raise _LockError("skill name is not a plain identifier")
    entry = data.get("entry")
    if not isinstance(entry, dict):
        raise _LockError("entry must be an object with sigil, name and text")
    sigil = str(entry.get("sigil") or "").strip().upper()
    ename = str(entry.get("name") or "").strip()
    text = entry.get("text")
    if not sigil or not ename or not isinstance(text, str) or "\n" in text.strip():
        raise _LockError("entry requires sigil, name and one-line text")
    expected = str(data.get("expected_sha256") or "").strip().lower()
    if expected:
        if not re.match(r"^[0-9a-f]{64}$", expected):
            raise _LockError("expected_sha256 is invalid")
        got = _out_fields(REGISTRY["skill.get"].fn(name=name, path=str(workspace), ctx=ctx))
        content = got.get("content")
        if not isinstance(content, str):
            raise _LockError(f"skill {name!r} not found")
        digest = _hashlib.sha256(content.encode("utf-8")).hexdigest()
        if digest != expected:
            raise _LockError("skill changed since it was read; reload before editing")
    handler = REGISTRY.get("skill.edit")
    if handler is None:
        raise _LockError("skill.edit handler is not registered")
    result = _out_fields(
        handler.fn(
            name=name,
            entry={"sigil": sigil, "name": ename, "text": text.strip()},
            path=str(workspace),
            ctx=ctx,
        )
    )
    if result.get("error") or result.get("code"):
        raise _LockError(f"skill.edit rejected: {result.get('code') or result.get('error')}")
    return result


def _identity_edit_payload(
    workspace: Path, data: dict[str, Any], ctx: PermissionContext
) -> dict[str, Any]:
    """Governed identity create/edit through identity.edit (BLP-015)."""
    from .handlers import REGISTRY

    if not isinstance(data, dict):
        raise _LockError("body must be a json object")
    if data.get("confirm") is not True:
        raise _LockError("explicit confirmation is required")
    if str(getattr(ctx, "agent_id", "") or "").strip().lower() in ("", "anonymous"):
        raise _LockError(
            "the portal has no resolved identity; a governed write cannot be "
            "audited without an actor"
        )
    agent_id = str(data.get("agent_id") or "").strip().casefold()
    if not _IDENTITY_AGENT_RE.match(agent_id):
        raise _LockError("agent_id is not a plain identifier")
    section = data.get("section")
    if section is not None:
        sid = str(section).lstrip("$")
        if sid not in ("1", "2", "7"):
            raise _LockError(
                "only $1/$2 metadata and $7 PRF are editable from this surface; use identity.elevate with approval for AXM/LIM"
            )
        section = "$" + sid
    content = data.get("content")
    if content is not None and not isinstance(content, str):
        raise _LockError("content must be a string")
    metadata = data.get("metadata")
    if metadata is not None and not isinstance(metadata, dict):
        raise _LockError("metadata must be an object")
    entry = data.get("entry")
    if entry is not None and not isinstance(entry, dict):
        raise _LockError("entry must be an object")
    archive = data.get("archive") is True
    if archive and (content is not None or section is not None or metadata is not None or entry is not None):
        raise _LockError("archive cannot be combined with content/section/metadata/entry")
    expected = str(data.get("expected_sha256") or "").strip().lower()
    if expected:
        if not re.match(r"^[0-9a-f]{64}$", expected):
            raise _LockError("expected_sha256 is invalid")
        before = _identity_contract_payload(workspace, {"agent_id": agent_id}, ctx)
        if before.get("sha256") != expected:
            raise _LockError("identity changed since it was read; reload before editing")
    handler = REGISTRY.get("identity.edit")
    if handler is None:
        raise _LockError("identity.edit handler is not registered")
    result = _out_fields(
        handler.fn(
            agent_id=agent_id,
            content=content,
            section=section,
            path=str(workspace),
            create=bool(data.get("create")),
            metadata=metadata,
            entry=entry,
            archive=archive,
            ctx=ctx,
        )
    )
    if result.get("error") or result.get("code"):
        detail = result.get("code") or result.get("error")
        errors = result.get("errors")
        raise _LockError(f"identity.edit rejected: {detail}" + (f" {errors}" if errors else ""))
    return result


def _config_set_payload(
    workspace: Path, data: dict[str, Any], ctx: PermissionContext
) -> dict[str, Any]:
    """Governed runtime-config write through config.set (BLP-024).

    The panel is an editable-only surface: locked parameters require the
    governor role plus the review transport, so they are refused here and
    only ever shown read-only in the UI.
    """
    from .config_schema import spec_for
    from .handlers import REGISTRY

    if not isinstance(data, dict):
        raise _LockError("body must be a json object")
    if str(getattr(ctx, "agent_id", "") or "").strip().lower() in ("", "anonymous"):
        raise _LockError(
            "the portal has no resolved identity; a governed write cannot be "
            "audited without an actor"
        )
    name = str(data.get("name") or "").strip()
    spec = spec_for(name)
    if spec is None:
        raise _LockError(f"unknown config parameter {name!r}")
    if spec.locked or not spec.editable:
        raise _LockError(
            f"{name} is locked: it requires the governor role and the review "
            "transport (config.set from a governed client)"
        )
    reset = data.get("reset") is True
    value = data.get("value")
    if not reset and value is None:
        raise _LockError("value is required unless reset=true")
    handler = REGISTRY.get("config.set")
    if handler is None:
        raise _LockError("config.set handler is not registered")
    result = _out_fields(
        handler.fn(
            name=name,
            value=None if reset else value,
            reset=reset,
            override=data.get("override") is True,
            path=str(workspace),
            ctx=ctx,
        )
    )
    if result.get("error") or result.get("code"):
        detail = result.get("code") or result.get("error")
        raise _LockError(f"config.set rejected: {detail}")
    return result


def _identity_entry_update_payload(
    workspace: Path, data: dict[str, Any], ctx: PermissionContext
) -> dict[str, Any]:
    """Disabled narrow entry editor for identities (BLP-015).

    Identity structure and AXM/LIM are governed by identity.edit /
    identity.elevate; legacy per-entry writes are no longer accepted here.
    """
    if not isinstance(data, dict):
        raise _LockError("body must be a json object")
    if str(getattr(ctx, "agent_id", "") or "").strip().lower() in ("", "anonymous"):
        raise _LockError(
            "the portal has no resolved identity; a governed write cannot be "
            "audited without an actor"
        )
    raise _LockError(
        "identity entry editing is disabled on this route; use /api/identity_edit (identity.edit)"
    )


def _identity_entry_update_payload_legacy(
    workspace: Path, data: dict[str, Any], ctx: PermissionContext
) -> dict[str, Any]:
    from .handlers import REGISTRY

    if not isinstance(data, dict):
        raise _LockError("body must be a json object")
    if data.get("confirm") is not True:
        raise _LockError("explicit confirmation is required")
    # Misma regla que la ruta general: sin actor resuelto no hay escritura.
    if str(getattr(ctx, "agent_id", "") or "").strip().lower() in ("", "anonymous"):
        raise _LockError(
            "the portal has no resolved identity; a governed write cannot be "
            "audited without an actor"
        )
    agent_id = str(data.get("agent_id") or "").strip().casefold()
    sigil = str(data.get("sigil") or "").strip().upper()
    name = str(data.get("name") or "").strip()
    text = data.get("text")
    if not _IDENTITY_AGENT_RE.match(agent_id):
        raise _LockError("agent_id is not a plain identifier")
    if sigil not in {"AXM", "LIM", "IDN", "DESC"}:
        raise _LockError(f"sigil {sigil!r} is not editable from this surface")
    if not re.match(r"^[A-Za-z0-9_.-]{1,80}$", name):
        raise _LockError("entry name is not a plain identifier")
    if not isinstance(text, str) or not (1 <= len(text) <= 8000):
        raise _LockError("text must be a non-empty string up to 8000 characters")
    expected = str(data.get("expected_sha256") or "").strip().lower()
    if not re.match(r"^[0-9a-f]{64}$", expected):
        raise _LockError("expected_sha256 is required")

    fields_by_sigil = {"AXM": "body", "LIM": "limit", "IDN": "purpose", "DESC": "body"}
    field = fields_by_sigil[sigil]

    before_contract = _identity_contract_payload(workspace, {"agent_id": agent_id}, ctx)
    if before_contract.get("sha256") != expected:
        raise _LockError("identity changed since it was read; reload before editing")
    target = next(
        (entry for entry in before_contract.get("entries") or []
         if entry.get("sigil") == sigil and entry.get("name") == name),
        None,
    )
    if target is None:
        raise _LockError(f"entry {sigil}:{name} not found in this identity")
    before_text = (target.get("attrs") or {}).get(field)
    if not isinstance(before_text, str):
        raise _LockError(f"entry {sigil}:{name} has no editable {field}")
    if before_text == text:
        raise _LockError("text is unchanged")

    identity_path = before_contract["path"]
    selector = f"{sigil}:{name}"

    def _apply(value: str) -> dict[str, Any]:
        payload = json.dumps({field: value}, ensure_ascii=False)[1:-1]
        ctx.check("cortex.entry.update", path=identity_path, selector=selector, set_=payload)
        return _out_fields(
            REGISTRY["cortex.entry.update"].fn(
                path=identity_path, selector=selector, set_=payload, ctx=ctx
            )
        )

    result = _apply(text)
    if result.get("error") or result.get("ok") is False:
        raise _LockError(f"entry update failed: {result.get('error') or 'unknown error'}")

    after_contract = _identity_contract_payload(workspace, {"agent_id": agent_id}, ctx)
    after_entry = next(
        (entry for entry in after_contract.get("entries") or []
         if entry.get("sigil") == sigil and entry.get("name") == name),
        None,
    )
    after_text = (after_entry.get("attrs") or {}).get(field) if after_entry else None
    if after_text != text:
        rollback = _apply(before_text)
        raise _LockError(
            "post-write verification failed; change rolled back"
            if not rollback.get("error") else
            "post-write verification failed and rollback also failed"
        )

    audit_payload = json.dumps({
        "agent_id": agent_id,
        "sigil": sigil,
        "name": name,
        "field": field,
        "before": before_text,
        "after": text,
        "sha256_before": before_contract.get("sha256"),
        "sha256_after": after_contract.get("sha256"),
        "reason": str(data.get("reason") or "")[:500],
    }, ensure_ascii=False)
    try:
        audit = _out_fields(
            REGISTRY["evidence.record"].fn(
                task_id="T-006",
                kind="decision",
                payload=audit_payload,
                path=str(workspace / "ARQUX"),
                ctx=ctx,
            )
        )
    except Exception as exc:
        _apply(before_text)
        raise _LockError(f"audit failed; change rolled back: {exc}") from exc
    if audit.get("error") or not audit.get("event_id"):
        rollback = _apply(before_text)
        raise _LockError(
            "audit failed; change rolled back"
            if not rollback.get("error") else
            "audit failed and rollback also failed"
        )

    return {
        "agent_id": agent_id,
        "sigil": sigil,
        "name": name,
        "field": field,
        "before": before_text,
        "after": text,
        "sha256_before": before_contract.get("sha256"),
        "sha256_after": after_contract.get("sha256"),
        "event_id": audit.get("event_id"),
        "bytes_written": result.get("bytes_written"),
        "file_bytes": result.get("file_bytes"),
        "warnings": result.get("warnings") or [],
    }


# --- BLP-005: gobernanza de edición para artefactos CORTEX --------------------
# Allowlist declarativa sigil→campo por tipo de artefacto. Derivada de los
# campos de texto medidos en artefacts reales (brain.cortex, cortex.skill.md,
# arqux-issues.skill.md). Solo se edita lo que aquí aparezca: un sigilo o un
# campo ausente se declara no editable y no se ofrece control en la UI.
_EDITABLE_FIELDS: dict[str, dict[str, str]] = {
    "identity": {},
    "skill": {
        "IDN": "body", "AXM": "body", "SKL": "body", "OUT": "body",
        "FMT": "body", "HDL": "body", "DESC": "body", "ADA": "body",
    },
    "brain": {
        "AXM": "body", "KNW": "content", "LNG": "lesson",
        "DESC": "body", "HND": "note", "LOOP": "checkpoint",
    },
}
_ARTIFACT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-/]{0,127}$")
# Tarea de auditoría de las ediciones del portal. Debe existir en el ciclo del
# proyecto; el cliente nunca la elige. Cambiar aquí si el ciclo de soporte cambia.
_AUDIT_TASK_ID = "T-018"


def _resolve_artifact_path(workspace: Path, kind: str, ident: str) -> Path:
    """Derive the artifact path on the server — the client never sends a path.

    ``ident`` is an artifact identifier, not a filesystem path: a project name
    for a brain, a skill name for a skill, an agent id for an identity. Every
    form is validated against its own pattern and anchored to the workspace.
    """
    if kind == "identity":
        agent = str(ident or "").strip().casefold()
        if not _IDENTITY_AGENT_RE.match(agent):
            raise _LockError("identity id is not a plain identifier")
        candidate = workspace / ARQUX_DIR / "identities" / f"{agent}.cortex"
        if not candidate.exists():
            raise _LockError(f"identity {agent!r} not found")
        return candidate
    if kind == "skill":
        name = str(ident or "").strip()
        if not _ARTIFACT_ID_RE.match(name) or "/" in name or ".." in name:
            raise _LockError("skill name is not a plain identifier")
        # Las skills viven en el workspace (`.arqux/skills`), no en el proyecto;
        # se prefiere la raíz del workspace y se cae al proyecto solo si no hay.
        candidates = [
            workspace / ARQUX_DIR / "skills" / f"{name}.skill.md",
            workspace / "ARQUX" / ARQUX_DIR / "skills" / f"{name}.skill.md",
        ]
        for candidate in candidates:
            if candidate.exists():
                return candidate
        raise _LockError(f"skill {name!r} not found")
    if kind == "brain":
        project = str(ident or "").strip()
        if not _ARTIFACT_ID_RE.match(project) or ".." in project:
            raise _LockError("project scope is not a plain identifier")
        candidate = workspace / project / ARQUX_DIR / "brain.cortex"
        if not candidate.exists():
            raise _LockError(f"brain for {project!r} not found")
        return candidate
    raise _LockError(f"artifact kind {kind!r} is not editable from this surface")


def _cortex_entry_update_payload(
    workspace: Path, data: dict[str, Any], ctx: PermissionContext
) -> dict[str, Any]:
    """Apply one confirmed edit to a CORTEX entry of an editable artifact.

    Same guarantees as ``_identity_entry_update_payload`` (the narrow identity
    exception this generalises): explicit confirmation, artifact hash guard,
    post-write verification, rollback on any mismatch, and a PULSE audit that
    also rolls back when it fails. The route is derived here, never supplied by
    the client.
    """
    import hashlib as _hashlib

    from .handlers import REGISTRY

    if not isinstance(data, dict):
        raise _LockError("body must be a json object")
    if data.get("confirm") is not True:
        raise _LockError("explicit confirmation is required")
    artifact = data.get("artifact") or {}
    if not isinstance(artifact, dict):
        raise _LockError("artifact must be an object")
    kind = str(artifact.get("kind") or "").strip().lower()
    ident = str(artifact.get("id") or "").strip()
    sigil = str(data.get("sigil") or "").strip().upper()
    name = str(data.get("name") or "").strip()
    text = data.get("text")
    expected = str(data.get("expected_sha256") or "").strip().lower()

    fields_by_sigil = _EDITABLE_FIELDS.get(kind)
    if not fields_by_sigil:
        raise _LockError(f"artifact kind {kind!r} is not editable from this surface")
    # Una escritura sin actor no es gobernable: el PULSE quedaría sin atribución.
    if str(getattr(ctx, "agent_id", "") or "").strip().lower() in ("", "anonymous"):
        raise _LockError(
            "the portal has no resolved identity; a governed write cannot be "
            "audited without an actor"
        )
    if sigil not in fields_by_sigil:
        raise _LockError(f"sigil {sigil!r} is not editable for {kind}")
    field = fields_by_sigil[sigil]
    if not re.match(r"^[A-Za-z0-9_.\-]{1,120}$", name):
        raise _LockError("entry name is not a plain identifier")
    if not isinstance(text, str) or not (1 <= len(text) <= 8000):
        raise _LockError("text must be a non-empty string up to 8000 characters")
    if not re.match(r"^[0-9a-f]{64}$", expected):
        raise _LockError("expected_sha256 is required")

    target_path = _resolve_artifact_path(workspace, kind, ident)
    before_bytes = target_path.read_bytes()
    before_sha = _hashlib.sha256(before_bytes).hexdigest()
    if before_sha != expected:
        raise _LockError("artifact changed since it was read; reload before editing")

    # La entrada debe existir y declarar ese campo como texto.
    parsed = _out_fields(
        REGISTRY["cortex.read"].fn(path=str(target_path), mode="cortex", ctx=ctx)
    )
    entries = [
        e for sec in (parsed.get("sections") or []) for e in (sec.get("entries") or [])
    ]
    target_entry = next(
        (e for e in entries if e.get("sigil") == sigil and e.get("name") == name), None
    )
    if target_entry is None:
        raise _LockError(f"entry {sigil}:{name} not found in this artifact")
    value = target_entry.get("value")
    before_text = value.get(field) if isinstance(value, dict) else None
    if not isinstance(before_text, str):
        raise _LockError(f"entry {sigil}:{name} has no editable {field}")
    if before_text == text:
        raise _LockError("text is unchanged")

    selector = f"{sigil}:{name}"

    def _apply(value_text: str) -> dict[str, Any]:
        payload = json.dumps({field: value_text}, ensure_ascii=False)[1:-1]
        ctx.check("cortex.entry.update", path=str(target_path), selector=selector, set_=payload)
        return _out_fields(
            REGISTRY["cortex.entry.update"].fn(
                path=str(target_path), selector=selector, set_=payload, ctx=ctx
            )
        )

    result = _apply(text)
    if result.get("error") or result.get("ok") is False:
        raise _LockError(f"entry update failed: {result.get('error') or 'unknown error'}")

    after_bytes = target_path.read_bytes()
    after_sha = _hashlib.sha256(after_bytes).hexdigest()
    after = _out_fields(
        REGISTRY["cortex.read"].fn(path=str(target_path), mode="cortex", ctx=ctx)
    )
    after_entries = [
        e for sec in (after.get("sections") or []) for e in (sec.get("entries") or [])
    ]
    after_entry = next(
        (e for e in after_entries if e.get("sigil") == sigil and e.get("name") == name), None
    )
    after_value = after_entry.get("value") if after_entry else None
    after_text = after_value.get(field) if isinstance(after_value, dict) else None
    if after_text != text:
        _apply(before_text)
        raise _LockError("post-write verification failed; change rolled back")

    audit_payload = json.dumps({
        "artifact_kind": kind,
        "artifact_id": ident,
        "sigil": sigil,
        "name": name,
        "field": field,
        "before": before_text,
        "after": text,
        "sha256_before": before_sha,
        "sha256_after": after_sha,
        "reason": str(data.get("reason") or "")[:500],
    }, ensure_ascii=False)
    audit_project = ident if kind == "brain" else "ARQUX"
    # ``evidence.record`` exige que la tarea exista en algún ciclo del proyecto.
    # El cliente no puede elegirla: se toma de la allowlist de auditoría y, si no
    # hay ninguna válida, la escritura se rechaza (nunca se audita a ciegas).
    audit_task = _AUDIT_TASK_ID
    try:
        audit = _out_fields(
            REGISTRY["evidence.record"].fn(
                task_id=audit_task,
                kind="decision",
                payload=audit_payload,
                path=str(workspace / audit_project),
                ctx=ctx,
            )
        )
    except Exception as exc:  # noqa: BLE001 — any audit failure must roll back
        _apply(before_text)
        raise _LockError(f"audit failed; change rolled back: {exc}") from exc
    if audit.get("error") or not audit.get("event_id"):
        _apply(before_text)
        raise _LockError("audit failed; change rolled back")

    return {
        "artifact": {"kind": kind, "id": ident},
        "sigil": sigil,
        "name": name,
        "field": field,
        "before": before_text,
        "after": text,
        "sha256_before": before_sha,
        "sha256_after": after_sha,
        "event_id": audit.get("event_id"),
        "bytes_written": result.get("bytes_written"),
        "file_bytes": result.get("file_bytes"),
        "warnings": result.get("warnings") or [],
    }


def _secret_write_payload(
    workspace: Path, data: dict[str, Any], action: str
) -> dict[str, Any]:
    """Portal-only credential write. Values travel in the POST body, never out.

    This is the Architect's local human surface (token + same-site), so it does
    not use an agent policy rule; the audit records only the credential name.
    """
    from .vault import VaultError, remove_secret_from_portal, set_secret_from_portal

    if not isinstance(data, dict):
        raise _LockError("body must be a json object")
    project = str(data.get("project") or "").strip()
    name = str(data.get("name") or "").strip()
    if not project:
        raise _LockError("project is required")
    if not name:
        raise _LockError("name is required")
    raw_root = _workspace_path(project, workspace)
    if raw_root is None:
        raise _LockError("project is required")
    root = Path(raw_root)
    if root == workspace.resolve() or not root.is_dir():
        raise _LockError(f"project {project!r} is not a project directory")
    if not (root / ARQUX_DIR / "vault" / "vault.enc").is_file():
        raise _LockError(f"vault is not initialized in {root.name}")
    try:
        if action == "remove":
            if data.get("confirm") is not True:
                raise _LockError("explicit confirmation is required")
            remove_secret_from_portal(root, name)
        elif action == "set":
            value = data.get("value")
            if value is not None and not isinstance(value, str):
                raise _LockError("value must be a string")
            raw_fields = data.get("fields")
            if raw_fields is not None and not isinstance(raw_fields, dict):
                raise _LockError("fields must be an object of field->value")
            raw_env_map = data.get("env_map")
            if raw_env_map is not None and not isinstance(raw_env_map, dict):
                raise _LockError("env_map must be an object of field->env_var")
            clear_fields = data.get("clear_fields")
            if clear_fields is not None and (
                not isinstance(clear_fields, list)
                or not all(isinstance(item, str) for item in clear_fields)
            ):
                raise _LockError("clear_fields must be a list of field names")
            tags = data.get("tags") or []
            if isinstance(tags, str):
                tags = [item.strip() for item in tags.split(",") if item.strip()]
            if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
                raise _LockError("tags must be a list of strings")
            set_secret_from_portal(
                root,
                name,
                value,
                kind=data.get("kind"),
                fields=raw_fields,
                env_map=raw_env_map,
                clear_fields=clear_fields,
                note=str(data.get("note") or ""),
                tags=tags,
                rotation_days=data.get("rotation_days"),
                expires_at=str(data.get("expires_at") or ""),
            )
        else:
            raise _LockError(f"unknown secret action {action!r}")
    except VaultError as exc:
        raise _LockError(f"{exc.code}: {exc.message}") from exc
    return {"project": root.name, "name": name, "action": action}


def _project_root_for_portal(workspace: Path, data: dict[str, Any]) -> Path:
    project = str(data.get("project") or "").strip()
    if not project:
        raise _LockError("project is required")
    raw_root = _workspace_path(project, workspace)
    if raw_root is None:
        raise _LockError("project is required")
    root = Path(raw_root)
    if root == workspace.resolve() or not root.is_dir():
        raise _LockError(f"project {project!r} is not a project directory")
    if not (root / ARQUX_DIR / "vault" / "vault.enc").is_file():
        raise _LockError(f"vault is not initialized in {root.name}")
    return root


def _project_sessions_payload(workspace: Path, data: dict[str, Any]) -> dict[str, Any]:
    """Open sessions of one project and its associated subprojects.

    A parent's credentials authorize its subprojects, so the session bound to
    a project grant may live in the project or in one of them. The effective
    state comes from the timelog record — the same source
    ``vault._session_state`` consults when expiring ``until=session_end``
    grants. The brain SES entry supplies metadata only, never the open/closed
    verdict.
    """
    from .vault import open_sessions_in_scope

    project = str(data.get("project") or "").strip()
    if not project:
        raise _LockError("project is required")
    raw_root = _workspace_path(project, workspace)
    if raw_root is None:
        raise _LockError("project is required")
    root = Path(raw_root)
    if root == workspace.resolve() or not root.is_dir():
        raise _LockError(f"project {project!r} is not a project directory")
    sessions = open_sessions_in_scope(root)
    return {"project": root.name, "sessions": sessions, "count": len(sessions)}


def _vault_init_payload(workspace: Path, data: dict[str, Any]) -> dict[str, Any]:
    """Human same-site vault initialization; fail-closed and audited.

    The master key never crosses HTTP; ``init_vault(require_tty=False)``
    refuses to regenerate a key when a vault already exists.
    """
    from .vault import VaultError, init_vault

    if not isinstance(data, dict):
        raise _LockError("body must be a json object")
    if data.get("confirm") is not True:
        raise _LockError("explicit confirmation is required")
    project = str(data.get("project") or "").strip()
    if not project:
        raise _LockError("project is required")
    raw_root = _workspace_path(project, workspace)
    if raw_root is None:
        raise _LockError("project is required")
    root = Path(raw_root)
    if root == workspace.resolve() or not root.is_dir():
        raise _LockError(f"project {project!r} is not a project directory")
    try:
        result = init_vault(root, require_tty=False, actor="portal")
    except VaultError as exc:
        raise _LockError(f"{exc.code}: {exc.message}") from exc
    return {
        "project": root.name,
        "initialized": True,
        "entries": result.get("entries", 0),
        "version": result.get("version"),
        "schema_version": result.get("schema_version"),
        "key_created": bool(result.get("key_created")),
    }


def _secret_bindings_payload(workspace: Path, data: dict[str, Any]) -> dict[str, Any]:
    """Human same-site binding profile write (metadata only, never values)."""
    from .vault import VaultError, remove_binding, set_binding

    root = _project_root_for_portal(workspace, data)
    binding_id = str(data.get("id") or "").strip()
    try:
        if data.get("remove") is True:
            if data.get("confirm") is not True:
                raise _LockError("explicit confirmation is required")
            result = remove_binding(root, binding_id, require_tty=False, actor="portal")
        else:
            credentials = data.get("credentials")
            result = set_binding(
                root, binding_id, credentials, require_tty=False, actor="portal"
            )
    except VaultError as exc:
        raise _LockError(f"{exc.code}: {exc.message}") from exc
    return {
        "project": root.name,
        "id": result.get("id", binding_id),
        "removed": bool(result.get("removed")),
        "credentials": [str(c.get("credential")) for c in result.get("credentials", [])],
    }


def _secret_policy_update_payload(workspace: Path, data: dict[str, Any]) -> dict[str, Any]:
    """Human same-site policy write; validates schema and revision."""
    import difflib

    from .vault import VaultError, policy_path, update_policy

    root = _project_root_for_portal(workspace, data)
    content = data.get("content")
    if not isinstance(content, str) or not content.strip():
        raise _LockError("content must be the full policy text")
    current_path = policy_path(root)
    current = current_path.read_text(encoding="utf-8") if current_path.exists() else ""
    diff = list(
        difflib.unified_diff(
            current.splitlines(), content.splitlines(),
            fromfile="vault-policy.cortex", tofile="candidate", lineterm="",
        )
    )[:200]
    try:
        result = update_policy(
            root,
            content,
            expected_revision=str(data.get("expected_revision") or ""),
            actor="portal",
            require_tty=False,
        )
    except VaultError as exc:
        raise _LockError(f"{exc.code}: {exc.message}") from exc
    return {
        "project": root.name,
        "revision": result["revision"],
        "previous_revision": result["previous_revision"],
        "rules": len(result["rules"]),
        "diff": diff,
    }


def _secret_grant_payload(workspace: Path, data: dict[str, Any]) -> dict[str, Any]:
    """Human same-site grant creation; audited, never touches values."""
    from .vault import VaultError, add_grant

    root = _project_root_for_portal(workspace, data)
    raw_binary = data.get("binary")
    if raw_binary is not None and not isinstance(raw_binary, str):
        raise _LockError("binary must be a string")
    binary = str(raw_binary or "").strip()
    if binary == "*" and data.get("confirm_open") is not True:
        raise _LockError("confirm_open is required for a wildcard grant")
    try:
        grant = add_grant(
            root,
            str(data.get("credential") or ""),
            str(data.get("agent") or ""),
            purpose=str(data.get("purpose") or ""),
            ttl_minutes=data.get("ttl_minutes") or 60,
            execution=str(data.get("execution") or ""),
            binary=binary,
            actor="portal",
            require_tty=False,
            until=str(data.get("until") or ""),
            session_ref=str(data.get("session_ref") or ""),
            session_project=str(data.get("session_project") or ""),
        )
    except VaultError as exc:
        raise _LockError(f"{exc.code}: {exc.message}") from exc
    return {
        "project": root.name,
        "id": grant["id"],
        "credential": grant["credential"],
        "agent": grant["agent"],
        "binary": grant["binary"],
        "expires_at": grant.get("expires_at"),
        "until": grant.get("until"),
        "session_ref": grant.get("session_ref"),
        "session_project": grant.get("session_project"),
    }


def _secret_grant_revoke_payload(workspace: Path, data: dict[str, Any]) -> dict[str, Any]:
    """Human same-site grant revocation; explicit confirmation and audit."""
    from .vault import VaultError, revoke_grant

    root = _project_root_for_portal(workspace, data)
    if data.get("confirm") is not True:
        raise _LockError("explicit confirmation is required")
    grant_id = str(data.get("grant_id") or "").strip()
    if not grant_id:
        raise _LockError("grant_id is required")
    try:
        grant = revoke_grant(root, grant_id, actor="portal", require_tty=False)
    except VaultError as exc:
        raise _LockError(f"{exc.code}: {exc.message}") from exc
    return {
        "project": root.name,
        "grant_id": grant["id"],
        "status": grant["status"],
    }


def _portal_context(workspace: Path) -> PermissionContext:
    """Resolve the portal's identity, never silently falling back to anonymous.

    The portal is a long-lived process, so an absent ``ARQUX_AGENT_ID`` used to
    leave every governed write audited as ``agent:"anonymous"`` — the change was
    recorded with before/after hashes but without an actor. Resolution order:

      1. ``ARQUX_AGENT_ID`` / ``ARQUX_AGENT_ROLE`` from the environment;
      2. the active identity of the workspace's project brain (who is governing);
      3. ``alfred`` — the framework's default identity and governor.

    ``anonymous`` is never chosen here: it is reserved for callers with no
    identity at all, and governed writes reject it explicitly.
    """
    env_id = os.environ.get(f"{PRODUCT_NAME_UPPER}_AGENT_ID", "").strip()
    if env_id and env_id != "anonymous":
        return PermissionContext.from_env()
    candidate = ""
    try:
        pointer = workspace / ARQUX_DIR / "session-context.json"
        if pointer.is_file():
            data = json.loads(pointer.read_text(encoding="utf-8"))
            candidate = str(data.get("agent") or data.get("agent_id") or "").strip()
    except (OSError, ValueError):
        candidate = ""
    if not candidate:
        candidate = "alfred"
    os.environ[f"{PRODUCT_NAME_UPPER}_AGENT_ID"] = candidate
    ctx = PermissionContext.from_env()
    sys.stderr.write(
        f"[{PRODUCT_NAME_TITLE}] serve-ui: identity resolved to {candidate!r} "
        f"(no ARQUX_AGENT_ID in the environment)\n"
    )
    return ctx


def _sanitize_tour_markdown(body: str, limit: int = 20000) -> tuple[str, bool]:
    """Escape/strip workspace guide content before serving it from /api/tour."""

    text = str(body or "")
    text = re.sub(
        r"(?is)<\s*(script|iframe|object|embed|link|style)[^>]*>.*?<\s*/\s*\1\s*>", "", text
    )
    text = re.sub(r"(?is)<\s*(script|iframe|object|embed|link|style)[^>]*>", "", text)
    text = re.sub(r"(?i)\son\w+\s*=\s*['\"][^'\"]*['\"]", "", text)
    text = re.sub(r"(?i)javascript:", "", text)
    truncated = len(text) > limit
    if truncated:
        text = text[:limit].rstrip() + "\n\n…(truncated)"
    text = text.replace("<", "&lt;").replace(">", "&gt;")
    return text, truncated


def _tour_payload(
    workspace: Path, params: dict[str, Any], ctx: PermissionContext | None = None
) -> dict[str, Any]:
    """Read-only onboarding payload: guide provenance, tour evidence and neutral connect."""

    import hashlib

    from .onboarding_i18n import msg, resolve_lang
    from .template_store import resolve

    lang = resolve_lang(str(params.get("lang") or "es"))
    root = Path(workspace)
    guide_path = root / "EMPIEZA-AQUI.md"

    body = ""
    sha256: str | None = None
    provenance = "missing"
    matches = False
    if guide_path.is_file():
        raw = guide_path.read_bytes()
        body = raw.decode("utf-8", errors="replace")
        sha256 = hashlib.sha256(raw).hexdigest()
        # Single resolver: the quickstart template is resolved through
        # template_store (workspace override > packaged), never read from the
        # package templates directory directly (CYCLE-26 / BLP-019 / BLP-020 R2).
        kind = "quickstart_es" if lang == "es" else "quickstart_en"
        try:
            resolved = resolve(kind, root=root)
            template_sha = hashlib.sha256(resolved.content.encode("utf-8")).hexdigest()
            matches = template_sha == sha256
            provenance = "seeded_by_kit" if matches else "preexisting_unverified"
        except Exception:  # noqa: BLE001 — resolver failure degrades to unverified
            matches = False
            provenance = "preexisting_unverified"

    body_md, truncated = _sanitize_tour_markdown(body)

    tour_state: dict[str, Any] = {}
    state_path = root / ARQUX_DIR / "tour.state.json"
    if state_path.is_file():
        try:
            tour_state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            tour_state = {}

    explanation_body = msg("data_not_authority", lang)
    try:
        from .handlers.handler import how_to

        outcome = how_to(intent="que es arqux", lang=lang, path=str(root))
        explanation_body = outcome.to_text() if hasattr(outcome, "to_text") else str(outcome)
    except Exception:  # noqa: BLE001 - portal must still render the guide
        pass

    payload: dict[str, Any] = {
        "schema_version": "1",
        "lang": lang,
        "guide": {
            "path": str(guide_path),
            "body_md": body_md,
            "provenance": provenance,
            "sha256": sha256,
            "matches_kit_template": matches,
            "sanitized": True,
            "truncated": truncated,
        },
        "tour": {
            "available": True,
            "step_index": tour_state.get("step_index", 0),
            "steps_total": 11,
            "command": "arqux tour",
            "mcp_evidence": tour_state.get("mcp_evidence"),
        },
        "explanation": {"topic": "que_es_arqux", "body": explanation_body},
        "bootstrap": {
            "url": "https://arqux.ai/bootstrap.md",
            "label": "Volver a la guía de instalación",
        },
        "connect": {
            "command": "arqux connect --json",
            "verify": "arqux connect --verify",
            "neutral": True,
            "next_action": msg("connect_next", lang),
        },
        "next_action": msg("next_tour", lang),
    }

    try:
        video_url = str(runtime_config.get("onboarding.video_url", path=workspace) or "").strip()
    except Exception:  # noqa: BLE001 — a config failure must not break the tour
        video_url = ""
    if video_url:
        payload["video"] = {"url": video_url, "label": "Introducción en 90 segundos"}
    return payload


_COORDINATION_ACTIONS: dict[str, str] = {
    "participant.add": "session.participant.add",
    "participant.remove": "session.participant.remove",
    "assignment.create": "assignment.create",
    "assignment.accept": "assignment.accept",
    "assignment.reject": "assignment.reject",
    "assignment.cancel": "assignment.cancel",
    "assignment.transfer": "assignment.transfer",
    "assignment.complete": "assignment.complete",
    "run.activate": "run.activate",
    "run.heartbeat": "run.heartbeat",
    "run.pause": "run.pause",
    "run.resume": "run.resume",
    "run.close": "run.close",
    "run.release": "run.release",
    "run.recover": "run.recover",
    "room.create": "room.create",
    "room.set_mode": "room.set_mode",
    "room.close": "room.close",
    "adapter.list": "adapter.list",
}


def _coordination_target(workspace: Path, raw: Any) -> str:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return str(workspace)
    raw_s = str(raw).strip()
    # The portal sends the registered project name (S.project.id), while the
    # project directory may be nested (e.g. ARQUX/subproyectos/PERSONAL-CORE).
    # Resolve names through the workspace registry before treating raw as a path.
    try:
        from .state import find_workspace_root, list_registered_projects

        ws_gov = find_workspace_root(start=str(workspace))
        if ws_gov is not None:
            for project in list_registered_projects(ws_gov):
                if str(project.get("name") or "").casefold() == raw_s.casefold():
                    candidate = Path(str(project["path"])).resolve()
                    root = workspace.resolve()
                    if candidate != root and root not in candidate.parents:
                        raise _LockError(f"project escapes workspace boundary: {raw_s!r}")
                    return str(candidate)
    except _LockError:
        raise
    except Exception:
        pass
    target = _workspace_path(raw, workspace)
    if target is None:
        raise _LockError("coordination target is missing")
    return target


def _coordination_state_payload(workspace: Path, params: dict[str, Any], ctx: PermissionContext) -> dict[str, Any]:
    """Read-only coordination snapshot for the portal (handlers only)."""
    from .handlers import REGISTRY

    target = _coordination_target(workspace, params.get("scope") or params.get("project"))
    def _one(name: str) -> dict[str, Any]:
        spec = REGISTRY[name]
        result = spec.fn(path=target, ctx=ctx)
        return _out_fields(result)
    ind = _one("indicators.coordination")
    assignments = _one("assignment.list")
    runs = _one("run.list")
    rooms = _one("room.list")
    adapters = _one("adapter.list")
    room_messages: dict[str, Any] = {}
    for room in rooms.get("rooms", []):
        room_id = str(room.get("room_id") or "")
        if not room_id:
            continue
        try:
            total = int(room.get("message_count") or 0)
            spec = REGISTRY["room.message_list"]
            result = spec.fn(
                room_ref=room_id,
                since_seq=max(0, total - 50),
                limit=50,
                path=target,
                ctx=ctx,
            )
            if getattr(result, "profile", "") != "OUT-WORK":
                continue
            fields = _out_fields(result)
            room_messages[room_id] = {
                "messages": fields.get("messages", []),
                "next_cursor": fields.get("next_cursor", 0),
                "has_more": bool(fields.get("has_more")),
            }
        except Exception:
            continue
    return {
        "indicators": ind,
        "assignments": assignments.get("assignments", []),
        "runs": runs.get("runs", []),
        "rooms": rooms.get("rooms", []),
        "adapters": adapters.get("adapters", []),
        "room_messages": room_messages,
    }


def _sanitize_error(message: Any) -> str:
    text = str(message or "request failed")
    text = re.sub(r"/[A-Za-z0-9_./-]{3,}", "<path>", text)
    text = re.sub(r"(?i)\b(?:Bearer\s+[A-Za-z0-9._-]+|(?:sk|ghp|tok)[-_A-Za-z0-9.]+)", "<redacted>", text)
    return text[:240]


def _coordination_action_payload(workspace: Path, data: dict[str, Any], ctx: PermissionContext) -> dict[str, Any]:
    """Governed UI action: closed action allowlist, server-side actor/role."""
    from .handlers import REGISTRY

    if not isinstance(data, dict):
        raise _LockError("body must be a json object")
    action = str(data.get("action") or "").strip()
    handler_name = _COORDINATION_ACTIONS.get(action)
    if not handler_name:
        raise _LockError("INVALID_ACTION: action is not in the coordination allowlist")
    if ctx.role == "auditor":
        raise PermissionDenied(ctx.agent_id, ctx.role, handler_name, "auditor is read-only")
    target = _coordination_target(workspace, data.get("scope") or data.get("project"))
    payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
    spec = REGISTRY[handler_name]
    allowed = set((spec.input_schema.get("properties") or {}).keys())
    params: dict[str, Any] = {}
    for key, value in payload.items():
        if key in ("ctx", "role", "agent_id", "path"):
            continue
        if key not in allowed:
            continue
        if not isinstance(value, (str, int, float, bool)) and value is not None:
            raise _LockError(f"INVALID_ARGS: payload field {key!r} must be scalar")
        if isinstance(value, str) and len(value) > 4096:
            raise _LockError(f"INVALID_ARGS: payload field {key!r} is too long")
        params[key] = value
    params["path"] = target
    required = list((spec.input_schema or {}).get("required") or [])
    missing = [k for k in required if k not in params]
    if missing:
        raise _LockError(f"INVALID_ARGS: missing {', '.join(missing)}")
    ctx.check(handler_name, **params)
    result = spec.fn(**params, ctx=ctx)
    fields = _out_fields(result)
    ok = getattr(result, "profile", "") == "OUT-WORK"
    out = {"ok": ok, "action": action, "fields": fields}
    if not ok:
        out["code"] = fields.get("code") or "ERROR"
        out["error"] = _sanitize_error(getattr(result, "message", ""))
    return out


def _dispatch(tool: str, params: dict[str, Any], path: str, ctx: PermissionContext) -> dict[str, Any]:
    """Route an /api/<tool> call through the same REGISTRY as MCP stdio."""
    from .handlers import REGISTRY

    name = READ_ALLOWLIST.get(tool)
    if name is None:
        raise _LockError(f"handler '{tool}' not exposed (read-only portal)")
    workspace = Path(path)
    if name == "__snapshot__":
        scope = params.get("scope")
        if scope:
            return _drill_payload(workspace, str(scope), ctx)
        return _live_snapshot(workspace, ctx)
    if name == "__manifest__":
        return _manifest_payload(workspace, params)
    if name == "__relations__":
        scope = str(params.get("scope") or "").strip()
        if not scope:
            raise _LockError("relations requires an explicit scope")
        return _relations_payload(workspace, scope, ctx)
    if name == "__identity_contract__":
        return _identity_contract_payload(workspace, params, ctx)
    if name == "__identity_relations__":
        return _identity_relations_payload(workspace, params, ctx)
    if name == "__rev__":
        rev = _revision_payload(workspace)
        key = str(workspace.resolve())
        with _SNAPSHOT_LOCK:
            hit = _SNAPSHOT_CACHE.get(key)
            if hit and hit[1].get("_revision") and hit[1]["_revision"] != rev["rev"]:
                _SNAPSHOT_CACHE.pop(key, None)
        return rev
    if name == "__tour__":
        return _tour_payload(workspace, params, ctx)
    if name == "__project_sessions__":
        return _project_sessions_payload(workspace, params)
    if name == "__coordination_state__":
        return _coordination_state_payload(workspace, params, ctx)
    spec = REGISTRY[name]
    kwargs = {k: v for k, v in params.items() if k != "_"}
    # G-01: the UI deep link carries the project scope, not a filesystem path.
    # Map scope -> <workspace>/<scope>/.arqux for the issue readers.
    if name in ("issue.read", "issue.list") and "scope" in kwargs and "path" not in kwargs:
        scope_root = _workspace_path(kwargs.pop("scope"), workspace)
        if scope_root:
            kwargs["path"] = str(Path(scope_root) / ARQUX_DIR)
    # Only handlers whose signature accepts `path` receive it; handler.list
    # and other registry-wide readers do not take a filesystem path.
    import inspect

    try:
        _sig = inspect.signature(spec.fn)
        _accepts_path = "path" in _sig.parameters or any(
            p.kind is inspect.Parameter.VAR_KEYWORD for p in _sig.parameters.values()
        )
    except (TypeError, ValueError):
        _accepts_path = True
    if not _accepts_path:
        kwargs.pop("path", None)
    elif "path" in kwargs:
        # H-01: every caller-supplied path is anchored to the workspace; an escape
        # is refused before the handler ever sees it.
        kwargs["path"] = _workspace_path(kwargs["path"], workspace)
    else:
        kwargs["path"] = path
    # G-12: the read-only cortex surfaces expose artifacts, not arbitrary
    # workspace files. Restrict them to governed document extensions so the
    # portal credential or unrelated state cannot be read through them.
    if name in ("cortex.read", "cortex.render"):
        allowed = {".cortex"} if name == "cortex.render" else {".cortex", ".md"}
        target = Path(str(kwargs.get("path") or ""))
        suffix = target.suffix.lower()
        if suffix not in allowed:
            raise _LockError(
                f"{name} only reads {', '.join(sorted(allowed))} files"
            )
        # G-12 (Option 2 reinforced): the workspace boundary stays, but the
        # generic cortex readers may not reach sensitive governance subtrees.
        parts = set(target.parts)
        if ARQUX_DIR in parts and parts & _DENIED_READ_PARTS:
            raise _LockError(f"{name} cannot read sensitive governance subtrees")
    ctx.check(name, **kwargs)
    # The portal is the Architect's read-only human surface: metadata reads are
    # allowed as auditor (names/status only, never values), independent of the
    # per-project MCP read_metadata rule. Writes use their own token+same-site
    # route and never pass through an agent policy.
    if name in ("secret.list", "secret.verify", "secret.grant.list") and getattr(ctx, "role", "") != ROLE_AUDITOR:
        ctx = replace(ctx, role=ROLE_AUDITOR)
    result = spec.fn(**kwargs, ctx=ctx)
    fields = dict(result) if isinstance(result, dict) else _out_fields(result)
    if name == "blueprint.read" and getattr(result, "message", ""):
        # The handler returns the BLP body as CortexOUT.message; the portal
        # exposes it read-only as `content` so the UI can render §12/§14.
        fields.setdefault("content", result.message)
    if name == "blueprint.read" and fields.get("absence_confirmed") is True:
        project_root = Path(fields.pop("project_root")).resolve()
        try:
            fields["project_scope"] = project_root.relative_to(workspace.resolve()).as_posix()
        except ValueError:
            fields["project_scope"] = None
            fields["scope_unavailable"] = True
    return fields


class _PortalState:
    def __init__(self, workspace: Path, static_root: Path, token: str):
        self.workspace = workspace
        self.static_root = static_root
        self.token = token
        self.started = time.time()


class _LocalThreadingHTTPServer(ThreadingHTTPServer):
    """Loopback portal server that never performs reverse DNS on bind.

    ``HTTPServer.server_bind`` calls ``socket.getfqdn(host)``; on macOS/CI that
    reverse lookup can block for seconds and delay the portal's ``serve.lock``.
    The portal only listens on 127.0.0.1, so the host string is enough.
    """

    daemon_threads = True
    allow_reuse_address = True

    def server_bind(self) -> None:
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = str(host)
        self.server_port = port


def _make_handler(state: _PortalState, ctx: PermissionContext):
    class PortalHandler(BaseHTTPRequestHandler):
        server_version = f"{PRODUCT_NAME_TITLE}UI/0.10.0"
        protocol_version = "HTTP/1.1"

        # Silence default logging -> stderr only (stdout stays clean).
        def log_message(self, fmt: str, *args: Any) -> None:
            # Request targets can carry a local document query. Never log their contents.
            sys.stderr.write(f"[ui] {self.address_string()} {getattr(self, 'command', '')}\n")

        def _send(
            self,
            code: int,
            body: bytes,
            ctype: str = "application/json",
            set_cookie: bool = False,
            etag: str = "",
        ) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            if etag:
                self.send_header("ETag", etag)
            if set_cookie:
                # Ambient session ticket. SameSite=Strict blocks cross-site
                # rides; HttpOnly keeps the token out of JavaScript. The SPA
                # redeems it server-side via /api/session, never by reading it.
                self.send_header(
                    "Set-Cookie",
                    f"arqux_ui={state.token}; Path=/; SameSite=Strict; HttpOnly",
                )
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: Any, set_cookie: bool = False) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), set_cookie=set_cookie)

        def _reject_too_large(self, message: str, length: int) -> None:
            # Drain a bounded portion of the request body so HTTP/1.1 clients
            # receive the 413 instead of a TCP reset (observed on macOS).
            remaining = min(max(length, 0), 1_048_576)
            with contextlib.suppress(Exception):
                while remaining > 0:
                    chunk = self.rfile.read(min(65_536, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
            if length > 1_048_576:
                self.close_connection = True
            self._json(413, {"error": message})

        def _same_site(self) -> bool:
            """True for a direct/same-origin page load (not a cross-site fetch).

            A foreign site embedding or fetching the portal sends
            Sec-Fetch-Site: cross-site and is denied the ambient credential —
            the CSRF barrier that replaces the user-visible token.
            """
            sfs = self.headers.get("Sec-Fetch-Site", "")
            return sfs in ("", "none", "same-origin", "same-site")

        def _authed(self) -> bool:
            # H-01/G-12: the credential travels only in the header (or is
            # redeemed from the SameSite cookie via /api/session). A token in
            # the URL leaks through history, referrers and logs, so it is not
            # accepted on any /api/* surface.
            token = self.headers.get("X-Arqux-Token", "")
            return secrets.compare_digest(token, state.token)

        def _session(self) -> None:
            """Ambient bootstrap: redeem the Strict cookie for the read token.

            Only reachable same-origin (cookie required + Sec-Fetch-Site gate),
            so a cross-site request can never mint or redeem a credential.
            """
            if not self._same_site():
                return self._json(403, {"error": "forbidden"})
            cookie = self.headers.get("Cookie", "")
            ticket = ""
            for part in cookie.split(";"):
                k, _, v = part.strip().partition("=")
                if k == "arqux_ui":
                    ticket = v
            if not ticket or not secrets.compare_digest(ticket, state.token):
                return self._json(401, {"error": "unauthorized"})
            return self._json(200, {"ok": True, "token": state.token})

        def _reject(self) -> None:
            self._json(401, {"error": "unauthorized", "hint": "X-Arqux-Token header required"})

        # Any non-GET write attempt is refused before routing — except the
        # single UI-state surface /api/portal-state and the narrow governed
        # identity-entry update (token, same-site, confirmed, audited).
        def _no_write(self) -> None:
            self._json(403, {"error": "read-only portal", "hint": "mutations are disabled in C1-B"})

        do_DELETE = _no_write  # noqa: N815
        do_PATCH = _no_write  # noqa: N815

        def _portal_state_file(self) -> Path:
            return state.workspace / ARQUX_DIR / "portal-state.json"

        def _read_portal_state(self) -> None:
            self._state_response()

        def _state_response(self, body: bytes | None = None) -> None:
            code, result, tag = portal_state(
                self._portal_state_file(), body, self.headers.get("If-Match")
            )
            self._send(code, json.dumps(result, ensure_ascii=False).encode(), etag=tag)

        def _write_portal_state(self) -> None:
            if not self._authed():
                return self._reject()
            # G-10/G-12: writes are same-site only (same barrier as /api/session).
            if not self._same_site():
                return self._json(403, {"error": "forbidden"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 262144:
                return self._reject_too_large("state too large or empty", length)
            self._state_response(self.rfile.read(length))

        def _identity_entry_update(self) -> None:
            """Narrow governed write: one confirmed identity main-text edit."""
            if not self._authed():
                return self._reject()
            if not self._same_site():
                return self._json(403, {"error": "forbidden"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 65536:
                return self._reject_too_large("body too large or empty", length)
            try:
                data = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            if not isinstance(data, dict):
                return self._json(400, {"error": "body must be a json object"})
            try:
                result = _identity_entry_update_payload(state.workspace, data, ctx)
            except PermissionDenied as exc:
                return self._json(403, {"error": "forbidden", "detail": str(exc)})
            except _LockError as exc:
                return self._json(400, {"error": "identity-update-rejected", "detail": str(exc)})
            except Exception as exc:  # noqa: BLE001 — surface a bounded local error
                return self._json(500, {"error": "identity-update-failed", "detail": str(exc)})
            self._json(200, {"ok": True, "data": result})

        def _skill_edit(self) -> None:
            """Governed skill entry edit through skill.edit (BLP-015 parity)."""
            if not self._authed():
                return self._reject()
            if not self._same_site():
                return self._json(403, {"error": "forbidden"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 65536:
                return self._reject_too_large("body too large or empty", length)
            try:
                data = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            if not isinstance(data, dict):
                return self._json(400, {"error": "body must be a json object"})
            try:
                result = _skill_edit_payload(state.workspace, data, ctx)
            except PermissionDenied as exc:
                return self._json(403, {"error": "forbidden", "detail": str(exc)})
            except _LockError as exc:
                return self._json(400, {"error": "skill-edit-rejected", "detail": str(exc)})
            except Exception as exc:  # noqa: BLE001
                return self._json(500, {"error": "skill-edit-failed", "detail": str(exc)})
            self._json(200, {"ok": True, "data": result})

        def _coordination_action(self) -> None:
            """Governed UI action: token + same-site + closed action allowlist."""
            if not self._authed():
                return self._reject()
            if not self._same_site():
                return self._json(403, {"error": "forbidden"})
            origin = self.headers.get("Origin", "")
            if origin:
                host = self.headers.get("Host", "")
                try:
                    from urllib.parse import urlparse as _urlparse

                    origin_host = _urlparse(origin).netloc
                except Exception:
                    origin_host = ""
                if origin_host != host:
                    return self._json(403, {"error": "forbidden"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 65536:
                return self._reject_too_large("body too large or empty", length)
            try:
                data = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            try:
                result = _coordination_action_payload(state.workspace, data, ctx)
            except PermissionDenied:
                return self._json(403, {"error": "ROLE_READ_ONLY", "detail": "auditor is read-only"})
            except _LockError as exc:
                return self._json(400, {"error": "coordination-action-rejected", "detail": _sanitize_error(str(exc))})
            except Exception:
                return self._json(500, {"error": "coordination-action-failed"})
            self._json(200, {"ok": True, "data": result})

        def _identity_edit(self) -> None:
            """Governed identity create/PRF edit through identity.edit (BLP-015)."""
            if not self._authed():
                return self._reject()
            if not self._same_site():
                return self._json(403, {"error": "forbidden"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 65536:
                return self._reject_too_large("body too large or empty", length)
            try:
                data = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            if not isinstance(data, dict):
                return self._json(400, {"error": "body must be a json object"})
            try:
                result = _identity_edit_payload(state.workspace, data, ctx)
            except PermissionDenied as exc:
                return self._json(403, {"error": "forbidden", "detail": str(exc)})
            except _LockError as exc:
                return self._json(400, {"error": "identity-edit-rejected", "detail": str(exc)})
            except Exception as exc:  # noqa: BLE001 — surface a bounded local error
                return self._json(500, {"error": "identity-edit-failed", "detail": str(exc)})
            self._json(200, {"ok": True, "data": result})

        def _config_set(self) -> None:
            """Governed runtime-config write through config.set (BLP-024)."""
            if not self._authed():
                return self._reject()
            if not self._same_site():
                return self._json(403, {"error": "forbidden"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 16384:
                return self._reject_too_large("body too large or empty", length)
            try:
                data = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            if not isinstance(data, dict):
                return self._json(400, {"error": "body must be a json object"})
            try:
                result = _config_set_payload(state.workspace, data, ctx)
            except PermissionDenied as exc:
                return self._json(403, {"error": "forbidden", "detail": str(exc)})
            except _LockError as exc:
                return self._json(400, {"error": "config-set-rejected", "detail": str(exc)})
            except Exception as exc:  # noqa: BLE001 — surface a bounded local error
                return self._json(500, {"error": "config-set-failed", "detail": str(exc)})
            self._json(200, {"ok": True, "data": result})

        def _cortex_entry_update(self) -> None:
            """Governed write for any editable CORTEX artifact (BLP-005)."""
            if not self._authed():
                return self._reject()
            if not self._same_site():
                return self._json(403, {"error": "forbidden"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 65536:
                return self._reject_too_large("body too large or empty", length)
            try:
                data = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            if not isinstance(data, dict):
                return self._json(400, {"error": "body must be a json object"})
            try:
                result = _cortex_entry_update_payload(state.workspace, data, ctx)
            except PermissionDenied as exc:
                return self._json(403, {"error": "forbidden", "detail": str(exc)})
            except _LockError as exc:
                return self._json(400, {"error": "cortex-update-rejected", "detail": str(exc)})
            except Exception as exc:  # noqa: BLE001 — surface a bounded local error
                return self._json(500, {"error": "cortex-update-failed", "detail": str(exc)})
            self._json(200, {"ok": True, "data": result})

        def _secret_write(self, action: str) -> None:
            """Token+same-site human write for credential add/edit/remove."""
            if not self._authed():
                return self._reject()
            if not self._same_site():
                return self._json(403, {"error": "forbidden"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 65536:
                return self._reject_too_large("body too large or empty", length)
            try:
                data = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            try:
                result = _secret_write_payload(state.workspace, data, action)
            except _LockError as exc:
                return self._json(400, {"error": "secret-write-rejected", "detail": str(exc)})
            except Exception as exc:  # noqa: BLE001 — bounded local error, never the value
                return self._json(500, {"error": "secret-write-failed", "detail": str(exc)})
            self._json(200, {"ok": True, "data": result})

        def _secret_set(self) -> None:
            return self._secret_write("set")

        def _secret_remove(self) -> None:
            return self._secret_write("remove")

        def _secret_governed_write(self, payload_fn) -> None:
            """Same auth/same-site/body gate for policy and grant writes."""
            if not self._authed():
                return self._reject()
            if not self._same_site():
                return self._json(403, {"error": "forbidden"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 262144:
                return self._reject_too_large("body too large or empty", length)
            try:
                data = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            try:
                result = payload_fn(state.workspace, data)
            except _LockError as exc:
                return self._json(400, {"error": "vault-write-rejected", "detail": str(exc)})
            except Exception as exc:  # noqa: BLE001 — bounded local error, never a value
                return self._json(500, {"error": "vault-write-failed", "detail": str(exc)})
            self._json(200, {"ok": True, "data": result})

        def _secret_policy_update(self) -> None:
            return self._secret_governed_write(_secret_policy_update_payload)

        def _secret_grant(self) -> None:
            return self._secret_governed_write(_secret_grant_payload)

        def _secret_grant_revoke(self) -> None:
            return self._secret_governed_write(_secret_grant_revoke_payload)

        def _vault_init_write(self) -> None:
            return self._secret_governed_write(_vault_init_payload)

        def _secret_bindings_write(self) -> None:
            return self._secret_governed_write(_secret_bindings_payload)

        def _deliberation(self, *, write: bool = False) -> None:
            from .deliberation import ReviewError, change, explore
            # Early denials may leave an unread body on the connection.
            if write:
                self.close_connection = True
            if not self._authed():
                return self._reject()
            if not self._same_site():
                return self._json(403,{"error":"forbidden"})
            try:
                if write:
                    if self.headers.get_content_type()!="application/json":
                        return self._json(415,{"error":"expected-json"})
                    n=int(self.headers.get("Content-Length","0"))
                    if not 0<n<=16384:
                        return self._reject_too_large("invalid review size",n)
                    body=json.loads(self.rfile.read(n))
                    if not isinstance(body,dict) or set(body)!={"scope","review"}:
                        raise ReviewError("INVALID_REQUEST")
                    result=change(state.workspace,body["scope"],body["review"],ctx,portal=True)
                else:
                    opts={key:values[-1] for key,values in parse_qs(urlparse(self.path).query).items()}
                    if set(opts)-{"scope","action","file","layer","query","offset","limit","case_id"}:
                        raise ReviewError("UNKNOWN_FIELD")
                    for k in ("offset","limit"):
                        if k in opts:
                            opts[k]=int(opts[k])
                    result=explore(state.workspace,**opts)
                return self._json(200,{"ok":True,"data":result})
            except PermissionDenied:
                return self._json(403,{"error":"permission-denied"})
            except ReviewError as exc:
                return self._json(409,{"error":str(exc)})
            except (TypeError,ValueError,OSError):
                return self._json(400,{"error":"unavailable"})

        def do_POST(self) -> None:  # noqa: N815
            route = unquote(urlparse(self.path).path)
            if route=="/api/deliberation":
                return self._deliberation(write=True)
            if route == "/api/portal-state":
                return self._write_portal_state()
            if route == "/api/vault_init":
                return self._vault_init_write()
            if route == "/api/secret_set":
                return self._secret_set()
            if route == "/api/secret_remove":
                return self._secret_remove()
            if route == "/api/secret_policy_update":
                return self._secret_policy_update()
            if route == "/api/secret_grant":
                return self._secret_grant()
            if route == "/api/secret_grant_revoke":
                return self._secret_grant_revoke()
            if route == "/api/secret_bindings":
                return self._secret_bindings_write()
            if route == "/api/skill_edit":
                return self._skill_edit()
            if route == "/api/coordination_action":
                return self._coordination_action()
            if route == "/api/identity_edit":
                return self._identity_edit()
            if route == "/api/config_set":
                return self._config_set()
            if route == "/api/identity_entry_update":
                return self._identity_entry_update()
            if route == "/api/cortex_entry_update":
                return self._cortex_entry_update()
            if route == "/api/plantuml/svg":
                if not self._authed():
                    return self._reject()
                return self._plantuml_post("svg")
            if route == "/api/plantuml/png":
                if not self._authed():
                    return self._reject()
                return self._plantuml_post("png")
            return self._no_write()

        def do_PUT(self) -> None:  # noqa: N815
            if unquote(urlparse(self.path).path) == "/api/portal-state":
                return self._write_portal_state()
            return self._no_write()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            route = unquote(parsed.path)
            if route == "/api/session":
                return self._session()
            if route == "/api/portal-state":
                if not self._authed():
                    return self._reject()
                return self._read_portal_state()
            if route.startswith("/api/plantuml/"):
                if not self._authed():
                    return self._reject()
                return self._plantuml(route)
            if route=="/api/deliberation":
                return self._deliberation()
            if route.startswith("/api/"):
                if not self._authed():
                    return self._reject()
                return self._api(route[len("/api/"):], parse_qs(parsed.query))
            if route == "/i18n/manifest.json":
                return self._i18n_manifest()
            return self._static(route)

        def _i18n_manifest(self) -> None:
            """BLP-009: read-only list of language packs under src/v5/i18n/.

            One file per language (convention): the filename is the short code,
            the pack declares meta {code,name,bcp47,dir,experimental}. Parsed
            from source — never executed. No governance data, no parameters.
            """
            i18n_dir = state.static_root / "src" / "v5" / "i18n"
            packs = []
            if i18n_dir.is_dir():
                for f in sorted(i18n_dir.glob("*.mjs")):
                    try:
                        src = f.read_text(encoding="utf-8")
                    except OSError:
                        continue
                    meta = {"code": f.stem, "file": f.name}
                    m = re.search(
                        r"export\s+const\s+meta\s*=\s*\{([^}]*)\}", src
                    )
                    if m:
                        for k, v in re.findall(
                            r"(\w+)\s*:\s*'([^']*)'", m.group(1)
                        ):
                            meta[k] = v
                        for k, v in re.findall(
                            r"(\w+)\s*:\s*(true|false)", m.group(1)
                        ):
                            meta[k] = v == "true"
                    meta.setdefault("name", f.stem)
                    meta.setdefault("bcp47", f.stem)
                    packs.append(meta)
            return self._json(200, {"locales": packs, "fallback": "es"})

        @staticmethod
        def _plantuml_normalize(source: str) -> str:
            """render_puml wraps with @startuml/@enduml; strip if already present."""
            s = str(source or "").strip()
            if "@startuml" in s:
                s = re.sub(r"(?ms)^@startuml[^\n]*\n?", "", s, count=1)
                s = re.sub(r"(?ms)\n?@enduml\s*$", "", s, count=1)
            return s.strip()

        def _plantuml_render(self, source: str, fmt: str) -> None:
            fmt = (fmt or "svg").lower()
            if fmt not in ("svg", "png"):
                return self._json(400, {"error": "bad-request", "detail": "format must be svg or png"})
            try:
                from .plantuml import render_puml
                ok, result = render_puml(self._plantuml_normalize(source), format=fmt)
            except Exception as exc:
                return self._json(500, {"error": "plantuml-error", "detail": str(exc)})
            if not ok:
                return self._json(422, {"error": "plantuml-render-failed", "detail": str(result)})
            try:
                out = Path(result)
                body = out.read_bytes()
            except Exception as exc:
                return self._json(500, {"error": "plantuml-read-failed", "detail": str(exc)})
            finally:
                with contextlib.suppress(Exception):
                    out = Path(result)
                    out.unlink(missing_ok=True)
                    if out.parent.name.startswith("arqux_puml_"):
                        out.parent.rmdir()
            ctype = "image/svg+xml" if fmt == "svg" else "image/png"
            self._send(200, body, ctype)

        def _plantuml(self, route: str) -> None:
            """Read-only local PlantUML render: /api/plantuml/<fmt>/<encoded>."""
            import base64 as _b64
            parts = route.strip("/").split("/")
            if len(parts) < 4:
                return self._json(400, {"error": "bad-request", "detail": "use /api/plantuml/<svg|png>/<encoded>"})
            fmt = parts[2].lower()
            encoded = "/".join(parts[3:])
            try:
                padded = encoded + "=" * (-len(encoded) % 4)
                source = _b64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
            except Exception:
                return self._json(400, {"error": "bad-request", "detail": "invalid plantuml encoding"})
            return self._plantuml_render(source, fmt)

        def _plantuml_post(self, fmt: str) -> None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 262144:
                return self._reject_too_large("plantuml source too large or empty", length)
            try:
                payload = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            source = payload.get("source") if isinstance(payload, dict) else None
            if not isinstance(source, str) or not source.strip():
                return self._json(400, {"error": "missing source"})
            return self._plantuml_render(source, fmt)

        def _api(self, tool: str, qs: dict[str, list[str]]) -> None:
            tool = tool.strip("/")
            params: dict[str, Any] = {}
            for k, vals in qs.items():
                raw = vals[-1]
                try:
                    params[k] = json.loads(raw)
                except (json.JSONDecodeError, ValueError):
                    params[k] = raw
            try:
                fields = _dispatch(tool, params, str(state.workspace), ctx)
                self._json(200, {"tool": tool, "ok": True, "data": fields})
            except _LockError as exc:
                self._json(403, {"error": "not-exposed", "detail": str(exc)})
            except PermissionDenied as exc:
                self._json(403, {"error": "permission-denied", "detail": exc.reason})
            except Exception as exc:  # surface handler error as data, not crash
                self._json(500, {"error": "handler-error", "detail": str(exc)})

        def _static(self, route: str) -> None:
            if route in ("", "/"):
                route = "/index.html"
            rel = route.lstrip("/")
            target = (state.static_root / rel).resolve()
            root = state.static_root.resolve()
            if root not in target.parents and target != root:
                return self._json(403, {"error": "forbidden"})
            if not target.is_file():
                return self._json(404, {"error": "not-found", "path": rel})
            body = target.read_bytes()
            # The offline build freezes connect-src 'none'. Served by the
            # portal the page is same-origin with /api, so lift the meta CSP
            # to allow same-origin reads (still no external traffic).
            if target.name == "index.html":
                body = body.replace(
                    b"connect-src 'none'", b"connect-src 'self'", 1
                )
            ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            # Ambient auth ticket on the app shell so the SPA can bootstrap a
            # live read on ANY open (new tab / reload / bookmark) — no URL token
            # the user has to carry (Architect directive: always real data).
            set_cookie = target.name == "index.html" and self._same_site()
            self._send(200, body, ctype, set_cookie=set_cookie)

    return PortalHandler


def rotate_workspace_token(workspace: Path) -> str:
    """Invalidate and regenerate the portal token for *workspace*."""
    token_file = workspace / ARQUX_DIR / "serve.token"
    with contextlib.suppress(FileNotFoundError):
        token_file.unlink()
    return _workspace_token(workspace)


def _workspace_token(workspace: Path) -> str:
    """Stable per-workspace bootstrap credential (survives restarts).

    Persists in <workspace>/.arqux/serve.token (0600, gitignored). Reusing a
    healthy token keeps ?token= URLs / bookmarks valid across restarts — the
    alternative (ephemeral per boot) silently expired open tabs. Any reader of
    this file already has the workspace, so reusing it does not widen access.
    """
    token_file = workspace / ARQUX_DIR / "serve.token"
    try:
        existing = token_file.read_text(encoding="utf-8").strip()
    except OSError:
        existing = ""
    # Require enough entropy to reuse; a weak/absent file is regenerated.
    if existing and len(existing) >= 24 and " " not in existing:
        return existing
    fresh = secrets.token_urlsafe(24)
    try:
        token_file.parent.mkdir(parents=True, exist_ok=True)
        # Write with owner-only perms; the token is the only auth to /api.
        fd = os.open(str(token_file), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(fresh + "\n")
    except OSError:
        pass  # non-fatal: still serve with the in-memory token
    return fresh


def run_ui_server(
    path: str | None = None,
    static: str | None = None,
    port: int = 0,
    token: str | None = None,
    watch_clients: bool = False,
    client_grace: float | None = None,
    rotate_token: bool = False,
) -> int:
    """Start the embedded local UI portal. Returns exit code."""
    workspace = _find_workspace(path)
    if workspace is None:
        sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] serve-ui: no governed workspace (.arqux/) found\n")
        return 1

    static_root = _resolve_static(workspace, static)
    if not (static_root / "index.html").is_file():
        sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] serve-ui: frontend dist not found at {static_root}\n")
        return 1

    token = token or (rotate_workspace_token(workspace) if rotate_token else _workspace_token(workspace))
    ctx = _portal_context(workspace)
    state = _PortalState(workspace, static_root, token)
    handler = _make_handler(state, ctx)

    try:
        httpd = _LocalThreadingHTTPServer(("127.0.0.1", port), handler)
    except OSError as exc:
        if port == 0:
            sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] serve-ui: cannot bind: {exc}\n")
            return 1
        sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] serve-ui: port {port} busy ({exc}); using an ephemeral port\n")
        httpd = _LocalThreadingHTTPServer(("127.0.0.1", 0), handler)
    actual_port = httpd.server_address[1]
    lock = ServeLock(workspace)
    try:
        lock.acquire(actual_port)
    except _LockError as exc:
        sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] serve-ui: {exc}\n")
        httpd.server_close()
        return 2

    url = write_serve_url(workspace, actual_port)
    # URL + token on stderr only — stdout stays clean for MCP framing (RNF-01).
    sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] Local UI portal (governed actions)\n")
    sys.stderr.write(f"  url     : {url}\n")
    sys.stderr.write(f"  token   : (en {ARQUX_DIR}/serve.token, 0600)\n")
    sys.stderr.write(f"  static  : {static_root}\n")
    sys.stderr.write(f"  handlers: {len(READ_ALLOWLIST)} read-only via REGISTRY (same as stdio)\n")
    sys.stderr.write("  Ctrl+C / EOF to stop (<=5s)\n")

    stop = threading.Event()
    grace = (
        float(runtime_config.get("portal.client_grace_s", path=workspace))
        if client_grace is None
        else client_grace
    )

    if watch_clients:
        def _watch() -> None:
            empty_since: float | None = None
            while not stop.wait(2.0):
                live = live_clients(workspace, prune=True)
                if live:
                    empty_since = None
                    continue
                if empty_since is None:
                    empty_since = time.time()
                elif time.time() - empty_since >= grace:
                    sys.stderr.write(
                        f"[{PRODUCT_NAME_TITLE}] UI portal: no stdio clients for {grace:.0f}s — stopping\n"
                    )
                    stop.set()
                    threading.Thread(target=httpd.shutdown, daemon=True).start()
                    return
        threading.Thread(target=_watch, daemon=True, name="arqux-ui-watchdog").start()
        sys.stderr.write(
            f"  clients : supervised (exit after {grace:.0f}s with no live stdio)\n"
        )

    def _sig(_sig: int, _frm: Any) -> None:
        stop.set()
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    try:
        signal.signal(signal.SIGINT, _sig)
        signal.signal(signal.SIGTERM, _sig)
    except (ValueError, RuntimeError):
        # Signals only bind in the main thread; in tests/subprocesses the
        # server is stopped via httpd.shutdown()/serve.lock release.
        pass

    try:
        httpd.serve_forever(poll_interval=0.2)
    finally:
        httpd.server_close()
        lock.release()
        with contextlib.suppress(OSError):
            serve_url_path(workspace).unlink(missing_ok=True)
        sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] UI portal stopped\n")
    return 0
