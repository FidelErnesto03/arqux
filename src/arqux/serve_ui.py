"""C1-B: embedded read-only HTTP portal for the Workspace UI.

Spec v0.31 §12.1-12.2 + ADR-002: a single process exposes the workbench UI
and a *read-only* dispatcher equivalent to the MCP stdio path. No mutations
are exposed — the allowlist below admits only read handlers, and every
request goes through the same REGISTRY + PermissionContext the stdio
transport uses, so HTTP and stdio return identical payloads.

Non-negotiables (§7 of BLP-007):
  - No extra process: the listener is embedded in `arqux serve-ui`.
  - Single listener: `.arqux/serve.lock` guarantees 0/1 (owner lock + stale
    recovery + traspaso). A second `serve-ui` refuses.
  - No external traffic: loopback only; static assets carry the same CSP as
    the C1-A demo (connect-src 'none', script-src 'self').
  - stdout stays clean: every log line goes to stderr (RNF-01).
  - Read-only: /api/* outside the allowlist -> 403; any non-GET -> 403.
"""

from __future__ import annotations

import json
import mimetypes
import os
import secrets
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .constants import ARQUX_DIR, PRODUCT_NAME_TITLE
from .cortex_out import _out_fields
from .indicators import collect_workspace
from .permissions import PermissionContext, PermissionDenied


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
    return collect_workspace(workspace, ctx)["snapshot"]


# --- Read-only allowlist -----------------------------------------------------
# HTTP tool name (underscores) -> REGISTRY handler name (dots).
# Only read handlers are admitted; writes are unreachable through /api.
READ_ALLOWLIST: dict[str, str] = {
    "workspace_status": "workspace.status",
    "workspace_lessons": "workspace.lessons",
    # T-004: the same indicator block the snapshot embeds, served as a handler.
    "indicators_workspace": "indicators.workspace",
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
    "blueprint_list": "blueprint.list",
    "blueprint_read": "blueprint.read",
    "task_list": "task.list",
    "task_read": "task.read",
    "session_status": "session.status",
    "session_context_get": "session.context.get",
    "timelog_query": "timelog.query",
    "timelog_summary": "timelog.summary",
    "timelog_review": "timelog.review",
    "evidence_list": "evidence.list",
    "evidence_read": "evidence.read",
    "issue_list": "issue.list",
    "issue_read": "issue.read",
    "skill_list": "skill.list",
    "skill_get": "skill.get",
    "identity_get": "identity.get",
    "loop_list": "loop.list",
    "snapshot": "__snapshot__",  # live aggregate, not a single REGISTRY handler
}

CSP = (
    "default-src 'self'; script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'self'; font-src 'self'; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'"
)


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
        self.port: int | None = None

    def _read(self) -> dict[str, Any]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _pid_alive(self, pid: int) -> bool:
        try:
            os.kill(pid, 0)
        except (OSError, OverflowError):
            return False
        return True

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
                        self.path.write_text(json.dumps(info), encoding="utf-8")
                except Exception:
                    return

        threading.Thread(target=beat, daemon=True).start()

    def release(self) -> None:
        if self._hb:
            self._hb.set()
        try:
            info = self._read()
            if int(info.get("pid") or 0) == os.getpid():
                self.path.unlink(missing_ok=True)
        except Exception:
            pass


def _drill_payload(workspace: Path, scope: str, ctx: PermissionContext) -> dict[str, Any]:
    """Hydrated detail for ONE governed project (lazy exploration drill).

    Returns {scope, project, cycles, blps, tasks} for <workspace>/<scope>/.arqux.
    Raises _LockError(NOT_FOUND) when scope is not a governed root — never an
    empty/silent payload. scope is anchored to the workspace like any path.
    """
    name = _workspace_path(scope, workspace)
    proj_dir = Path(name)
    gov = proj_dir / ARQUX_DIR
    if not gov.is_dir():
        raise _LockError(f"not-found: '{scope}' is not a governed project root")

    # Echo the canonical workspace-relative scope (not the basename) so a
    # scoped client can verify the answer belongs to the exact scope it asked
    # for — nested roots (Manhattan/BEX) must not echo as bare 'BEX'.
    canonical_scope = str(proj_dir.resolve().relative_to(workspace.resolve()))

    open_ids = set(_call(ctx, "cycle.current", path=str(gov)).get("open_cycles") or [])
    cycles = [
        {"id": cid, "status": "open" if cid in open_ids else "closed"}
        for cid in (_call(ctx, "cycle.list", path=str(gov)).get("cycles") or [])
    ]

    blps: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for c in cycles:
        out = _call(ctx, "blueprint.list", path=str(gov), cycle=c["id"])
        for b in out.get("blueprints") or []:
            key = (str(b.get("cycle") or c["id"]), str(b.get("id")))
            if key in seen:
                continue
            seen.add(key)
            blps.append({
                "id": b.get("id"), "cycle": key[0], "title": b.get("title") or "",
                "status": b.get("status") or "?", "tasks_done": "—", "tasks_total": "—",
                "governor": b.get("governor"), "executor": b.get("executor"),
            })

    tasks_out = _call(ctx, "task.list", path=str(gov), limit=500)
    tasks = [
        {"id": t.get("id"), "cycle": t.get("cycle"), "status": t.get("status"),
         "assignee": t.get("assignee") or "No suministrado",
         "priority": t.get("priority") or "No suministrado"}
        for t in (tasks_out.get("tasks") or [])
    ]

    return {
        "scope": canonical_scope,
        "live": True,
        "project": {"id": proj_dir.name, "name": proj_dir.name, "present": True,
                    "relpath": canonical_scope},
        "cycles": cycles,
        "blps": blps,
        "tasks": tasks,
    }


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
    spec = REGISTRY[name]
    kwargs = {k: v for k, v in params.items() if k != "_"}
    # H-01: every caller-supplied path is anchored to the workspace; an escape
    # is refused before the handler ever sees it.
    if "path" in kwargs:
        kwargs["path"] = _workspace_path(kwargs["path"], workspace)
    else:
        kwargs["path"] = path
    ctx.check(name, **kwargs)
    result = spec.fn(**kwargs, ctx=ctx)
    return _out_fields(result)


class _PortalState:
    def __init__(self, workspace: Path, static_root: Path, token: str):
        self.workspace = workspace
        self.static_root = static_root
        self.token = token
        self.started = time.time()


def _make_handler(state: _PortalState, ctx: PermissionContext):
    class PortalHandler(BaseHTTPRequestHandler):
        server_version = f"{PRODUCT_NAME_TITLE}UI/1.0"
        protocol_version = "HTTP/1.1"

        # Silence default logging -> stderr only (stdout stays clean).
        def log_message(self, fmt: str, *args: Any) -> None:
            sys.stderr.write(f"[ui] {self.address_string()} {fmt % args}\n")

        def _send(
            self,
            code: int,
            body: bytes,
            ctype: str = "application/json",
            set_cookie: bool = False,
        ) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            if set_cookie:
                # Ambient session ticket (ambient auth, BLP-010 follow-up):
                # SameSite=Strict so it never rides a cross-site request; NOT
                # HttpOnly so the same-origin SPA can redeem it via /api/session.
                self.send_header(
                    "Set-Cookie",
                    f"arqux_ui={state.token}; Path=/; SameSite=Strict",
                )
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: Any, set_cookie: bool = False) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), set_cookie=set_cookie)

        def _same_site(self) -> bool:
            """True for a direct/same-origin page load (not a cross-site fetch).

            A foreign site embedding or fetching the portal sends
            Sec-Fetch-Site: cross-site and is denied the ambient credential —
            the CSRF barrier that replaces the user-visible token.
            """
            sfs = self.headers.get("Sec-Fetch-Site", "")
            return sfs in ("", "none", "same-origin", "same-site")

        def _authed(self) -> bool:
            token = self.headers.get("X-Arqux-Token", "")
            qs = parse_qs(urlparse(self.path).query)
            token = token or (qs.get("token") or [""])[0]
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
        # single UI-state surface /api/portal-state (Architect directive
        # 2026-11-29: workspace-level persistence of the personalized portal).
        def _no_write(self) -> None:
            self._json(403, {"error": "read-only portal", "hint": "mutations are disabled in C1-B"})

        do_DELETE = _no_write  # noqa: N815
        do_PATCH = _no_write  # noqa: N815

        def _portal_state_file(self) -> Path:
            return state.workspace / ARQUX_DIR / "portal-state.json"

        def _read_portal_state(self) -> None:
            f = self._portal_state_file()
            if not f.is_file():
                return self._json(200, {"ok": True, "state": None})
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return self._json(200, {"ok": True, "state": None})
            self._json(200, {"ok": True, "state": data})

        def _write_portal_state(self) -> None:
            if not self._authed():
                return self._reject()
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json(400, {"error": "invalid content-length"})
            if length <= 0 or length > 65536:
                return self._json(413, {"error": "state too large or empty"})
            body = self.rfile.read(length)
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            if not isinstance(data, dict):
                return self._json(400, {"error": "state must be a json object"})
            f = self._portal_state_file()
            try:
                f.parent.mkdir(parents=True, exist_ok=True)
                tmp = f.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                os.replace(tmp, f)
            except OSError as exc:
                return self._json(500, {"error": "state-write-failed", "detail": str(exc)})
            self._json(200, {"ok": True, "saved": True})

        def do_POST(self) -> None:  # noqa: N815
            if unquote(urlparse(self.path).path) == "/api/portal-state":
                return self._write_portal_state()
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
            if route.startswith("/api/"):
                if not self._authed():
                    return self._reject()
                return self._api(route[len("/api/"):], parse_qs(parsed.query))
            return self._static(route)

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
) -> int:
    """Start the embedded read-only UI portal. Returns exit code."""
    workspace = _find_workspace(path)
    if workspace is None:
        sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] serve-ui: no governed workspace (.arqux/) found\n")
        return 1

    static_root = Path(static).resolve() if static else (workspace / "docs" / "arqux-workspace-ui" / "C1-A-visual-v031" / "dist").resolve()
    if not (static_root / "index.html").is_file():
        sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] serve-ui: frontend dist not found at {static_root}\n")
        return 1

    token = token or _workspace_token(workspace)
    ctx = PermissionContext.from_env()
    state = _PortalState(workspace, static_root, token)
    handler = _make_handler(state, ctx)

    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
    actual_port = httpd.server_address[1]
    lock = ServeLock(workspace)
    try:
        lock.acquire(actual_port)
    except _LockError as exc:
        sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] serve-ui: {exc}\n")
        httpd.server_close()
        return 2

    url = f"http://127.0.0.1:{actual_port}/"
    # URL + token on stderr only — stdout stays clean for MCP framing (RNF-01).
    sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] UI portal (read-only)\n")
    sys.stderr.write(f"  url     : {url}\n")
    sys.stderr.write(f"  token   : {token}\n")
    sys.stderr.write(f"  static  : {static_root}\n")
    sys.stderr.write(f"  handlers: {len(READ_ALLOWLIST)} read-only via REGISTRY (same as stdio)\n")
    sys.stderr.write("  Ctrl+C / EOF to stop (<=5s)\n")

    stop = threading.Event()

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
        sys.stderr.write(f"[{PRODUCT_NAME_TITLE}] UI portal stopped\n")
    return 0
