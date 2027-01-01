"""CLI entry point.

Commands:
    arqux serve              — start the MCP server on stdio.
    arqux init               — initialize .arqux/ in the current directory.
    arqux status             — print workspace/project/cycle status.
    arqux update             — check PyPI and update ArqUX (sha256 verified).
    arqux call <handler>     — call any handler directly (no MCP required).
    arqux cortex-verify <p>  — verify SHA-256 integrity of a .cortex file.
    arqux setup-plantuml     — download plantuml.jar.
    arqux serve-plantuml     — start PlantUML render server.
    arqux --version

Patches applied (vs 0.4.2):
    - P1-A: arqux call unknown.handler exits 1 (was 0)
    - P1-B: arqux call with handler error exits 1 (was 0)
    - P1-C: arqux status does not silently swallow TypeError
    - P1-Q: new arqux cortex-verify command
"""

from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path
from typing import Any

import click

from . import __version__
from .constants import PRODUCT_NAME
from .core.state._project import CortexParseError
from .cortex_out import _out_fields  # noqa: F401 — canonical home, re-exported


def _call_handler(name: str, raw_args: list[str]) -> str:
    """Dispatch a handler by name with key=value arguments.

    Returns the handler's CORTEX-OUT message as a string.
    """
    from .constants import OUT_ERROR, PERMISSION_DENIED
    from .cortex_out import CortexOUT
    from .handlers import REGISTRY
    from .permissions import PermissionContext, PermissionDenied

    if name not in REGISTRY:
        # Try MCP-safe name (underscores → dots)
        dotted = name.replace("_", ".")
        if dotted in REGISTRY:
            name = dotted
        else:
            available = "\n".join(f"  {n}" for n in sorted(REGISTRY.keys()))
            return f"ERROR: unknown handler '{name}'. Available:\n{available}"

    spec = REGISTRY[name]
    # CYCLE-14 / BLP-001: the CLI is a transport too. Bind an execution key when
    # none was supplied, or session mutations (context.set/close) refuse with
    # SESSION_BINDING_REQUIRED. Each invocation is its own execution; continuity
    # across invocations requires an explicit ARQUX_EXECUTION_KEY.
    from .execution import authoritative_execution_key, bind_execution_key, mint_execution_key

    if authoritative_execution_key() is None:
        bind_execution_key(mint_execution_key("cli"))
    ctx = PermissionContext.from_env()

    # Parse key=value arguments. A value of @path reads the payload from a
    # file and @- reads it from stdin — the natural way to pass multiline
    # CORTEX content through a shell (issue: arqux call ergonomics).
    kwargs: dict[str, Any] = {}
    for arg in raw_args:
        if "=" in arg:
            key, val = arg.split("=", 1)
            if val.startswith("@"):
                if val == "@-":
                    val = sys.stdin.read()
                else:
                    try:
                        val = Path(val[1:]).read_text(encoding="utf-8")
                    except OSError as exc:
                        return f"ERROR: cannot read {val[1:]!r}: {exc}"
                kwargs[key] = val
                continue
            # Try JSON parsing for complex values
            try:
                kwargs[key] = json.loads(val)
            except (json.JSONDecodeError, ValueError):
                kwargs[key] = val
        else:
            # Positional: use as first required param's value
            req = spec.input_schema.get("required", [])
            if req:
                kwargs[req[0]] = arg

    # Add path if not provided
    if "path" not in kwargs:
        kwargs["path"] = str(Path.cwd())

    from .security import verify_transport_hmac

    if name in ("identity.record", "session.bootstrap", "session.resume"):
        from .permissions import apply_active_identity_role
        apply_active_identity_role(ctx,handler=name,path=kwargs.get("path"))
    hmac_ok, hmac_reason = verify_transport_hmac(ctx, name, kwargs)
    if not hmac_ok:
        return CortexOUT.profile(
            OUT_ERROR,
            f"ERROR code={PERMISSION_DENIED} handler={name} reason={hmac_reason}",
        ).to_text()

    # T-020 audit (C-2): enforce role checks on the CLI path — mirror
    # server._wrap_handler semantics (ctx.check with the effective call
    # kwargs so CONDITIONAL_MUTATING is judged on bound defaults;
    # PermissionDenied → clean OUT-ERROR, not a traceback).
    try:
        ctx.check(name, **kwargs)
    except PermissionDenied as exc:
        return CortexOUT.profile(
            OUT_ERROR,
            f"ERROR code={PERMISSION_DENIED} handler={name} reason={exc.reason}",
        ).to_text()

    # Call handler
    try:
        result = spec.fn(**kwargs, ctx=ctx)
    except TypeError as e:
        return (
            f"ERROR: {e}. Expected params: {list(spec.input_schema.get('properties', {}).keys())}"
        )

    if hasattr(result, "to_text"):
        return result.to_text()
    if hasattr(result, "message"):
        return str(result.message)
    return str(result)


# REQ-017: `arqux --help` groups commands by intent instead of alphabetical.
_INTENT_GROUPS: dict[str, tuple[str, ...]] = {
    "Bootstrap & status (lectura)": (
        "init",
        "status",
        "project",
        "cycle",
        "context",
        "lessons",
    ),
    "Read / audit (lectura)": ("evidence", "task", "issue", "corpus", "call", "remote", "template"),
    "Governed writes (escritura)": (
        "blueprint",
        "migrate",
        "cortex-migrate",
        "cortex-seal",
        "migrate-dialect",
        "skill",
    ),
    "Autonomy (autonomía)": ("loop", "loop-watch", "protocol"),
    "Sessions & runtime (sesiones)": (
        "serve",
        "serve-ui",
        "ui",
        "session-bridge",
        "comms-serve",
        "comms-doctor",
        "voice-serve",
        "voice-doctor",
        "voice-daemon",
    ),
    "Diagnosis & maintenance (diagnóstico)": (
        "validate",
        "render-diagram",
        "setup-plantuml",
        "viewer",
        "doctor",
        "update",
    ),
}


class _IntentGroup(click.Group):
    """click.Group whose help lists commands grouped by intent (REQ-017)."""

    def invoke(self, ctx: click.Context) -> Any:
        # Audit R1: a strict-parser failure is a governed condition, not a
        # crash — translate it at the CLI boundary into a short actionable
        # error (path + failure class + remediation), non-zero exit, no
        # traceback. The parser itself stays strict.
        try:
            return super().invoke(ctx)
        except CortexParseError as exc:
            from .cortex.diagnostics import classify_cortex_failure

            diag = classify_cortex_failure(exc)
            raise click.ClickException(
                f"{diag['code']} kind={diag['kind']} "
                f"path={diag['path'] or 'unknown'}\n"
                f"{exc}\nremediation: {diag['remediation']}"
            ) from exc

    def format_commands(self, ctx: click.Context, formatter: click.HelpFormatter) -> None:
        commands: list[tuple[str, click.Command]] = []
        for name in self.list_commands(ctx):
            cmd = self.get_command(ctx, name)
            if cmd is None or cmd.hidden:
                continue
            commands.append((name, cmd))

        grouped: set[str] = set()
        commands_map = dict(commands)
        for title, names in _INTENT_GROUPS.items():
            rows = [commands_map[n] for n in names if n in commands_map]
            if not rows:
                continue
            grouped.update(cmd.name for cmd in rows)
            with formatter.section(title):
                formatter.write_dl(
                    [
                        (cmd.name, cmd.get_short_help_str(limit=formatter.width) or "")
                        for cmd in sorted(rows, key=lambda c: c.name)
                    ]
                )
        rest = [(n, c) for n, c in commands if n not in grouped]
        if rest:
            with formatter.section("Other"):
                formatter.write_dl(
                    [
                        (n, c.get_short_help_str(limit=formatter.width) or "")
                        for n, c in sorted(rest)
                    ]
                )


@click.group(cls=_IntentGroup)
@click.version_option(version=__version__, prog_name=PRODUCT_NAME, message="%(prog)s %(version)s")
def main():
    """ArqUX — governance framework for projects run by AI agents."""
    pass


@main.command("init")
@click.option("--path", default=None, help="Path to initialize.")
@click.option("--verbose", is_flag=True, help="Use OUT-AUDIT profile.")
@click.option("--force", is_flag=True, help="Re-run init on an already governed workspace.")
def cmd_init(path: str | None, verbose: bool, force: bool):
    """Initialize .arqux/ in the current directory.

    REQ-06: on an already governed workspace, init aborts without --force
    and never overwrites .arqux/*.cortex.
    """
    from .handlers.workspace import init_workspace
    from .state import find_workspace_root

    if not force and find_workspace_root(start=path) is not None:
        raise click.ClickException(
            "workspace is already governed (.arqux/ present) — init aborted. "
            "Pass --force to re-run init; existing .cortex files are never overwritten."
        )

    result = init_workspace(path=path, verbose=verbose)
    click.echo(result.to_text())
    if getattr(result, "profile", "") == "OUT-ERROR":
        raise SystemExit(1)


@main.command("status")
@click.option("--path", default=None, help="Path to check.")
@click.option("--verbose", is_flag=True, help="Verbose output.")
@click.option("--dashboard", is_flag=True, help="Show visual workspace dashboard.")
@click.option("--json", "as_json", is_flag=True, help="Emit machine-readable JSON (REQ-006).")
def cmd_status(path: str | None, verbose: bool, dashboard: bool, as_json: bool):
    """Print workspace + project + cycle status."""
    from .handlers.cycle import current_cycle
    from .handlers.project import status as pr_status
    from .handlers.workspace import status as ws_status

    if dashboard:
        from .dashboard import build_dashboard

        result = build_dashboard(path=path, fmt="rich")
        click.echo(result.to_text())
        return

    ws = ws_status(verbose=verbose, path=path)
    if as_json:
        payload: dict[str, Any] = {"workspace": _out_fields(ws)}
        with contextlib.suppress(Exception):
            payload["project"] = _out_fields(pr_status(path=path))
        with contextlib.suppress(Exception):
            payload["cycle"] = _out_fields(current_cycle(path=path))
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return

    click.echo(ws.to_text())

    # P1-C FIX: do not pass verbose to pr_status (it does not accept it).
    try:
        pr = pr_status(path=path)
        click.echo(pr.to_text())
    except Exception as e:
        if verbose:
            click.echo(f"[project status unavailable: {e}]", err=True)

    try:
        cy = current_cycle(path=path)
        click.echo(cy.to_text())
    except Exception as e:
        if verbose:
            click.echo(f"[cycle status unavailable: {e}]", err=True)

    # Aviso de actualización: lee el último chequeo guardado (sin red).
    from .update import cached_notice

    notice = cached_notice()
    if notice:
        click.echo(notice)


@main.command("update")
@click.option("--check", "do_check", is_flag=True, help="Solo comprueba si hay versión nueva (no instala).")
@click.option("--yes", "-y", "assume_yes", is_flag=True, help="Actualiza sin pedir confirmación.")
@click.option("--wheel", "wheel_path", default=None, help="Instala desde un wheel local concreto (avanzado).")
@click.option(
    "--install-cron",
    "do_install_cron",
    is_flag=True,
    help="Programa la comprobación diaria de versiones (crontab del usuario).",
)
@click.option("--uninstall-cron", "do_remove_cron", is_flag=True, help="Quita la comprobación diaria programada.")
@click.option("--quiet", is_flag=True, help="Salida mínima (pensada para cron).")
def cmd_update(
    do_check: bool,
    assume_yes: bool,
    wheel_path: str | None,
    do_install_cron: bool,
    do_remove_cron: bool,
    quiet: bool,
):
    """Comprueba si hay versión nueva de ArqUX y actualiza con una orden (sha256 verificado)."""
    from . import update as upd

    if do_install_cron:
        result = upd.install_cron()
        if result["status"] == "crontab-unavailable":
            click.echo(
                "No hay `crontab` en este sistema: programa a mano `arqux update --check --quiet` una vez al día.",
                err=True,
            )
            sys.exit(1)
        if result["status"] == "unchanged":
            click.echo("La comprobación diaria ya estaba programada (sin cambios).")
        elif result["status"] == "installed":
            click.echo("Comprobación diaria programada (crontab del usuario):")
            click.echo(f"  {result['line']}")
        else:
            click.echo("No se pudo escribir el crontab del usuario.", err=True)
            sys.exit(1)
        return

    if do_remove_cron:
        result = upd.remove_cron()
        if result["status"] == "crontab-unavailable":
            click.echo("No hay `crontab` en este sistema.", err=True)
            sys.exit(1)
        click.echo(
            "Comprobación diaria quitada."
            if result["status"] == "removed"
            else "No había comprobación diaria programada."
        )
        return

    if do_check:
        result = upd.run_check()
        if result["status"] == "unreachable":
            if not quiet:
                click.echo("No se pudo consultar PyPI (¿sin conexión?). Inténtalo de nuevo más tarde.")
            return
        if result["status"] == "update-available":
            click.echo(
                f"Actualización disponible: arqux {result['current']} → {result['latest']}. Ejecuta: arqux update"
            )
        elif not quiet:
            click.echo(f"arqux {result['current']} está al día (última: {result['latest']}).")
        return

    plan = upd.plan_update(wheel_path)
    if plan["status"] == "invalid-wheel":
        click.echo(plan.get("message") or "wheel inválido", err=True)
        sys.exit(1)
    if plan["status"] == "unreachable":
        click.echo("No se pudo consultar PyPI (¿sin conexión?). Inténtalo de nuevo más tarde.", err=True)
        sys.exit(1)
    if plan["status"] == "up-to-date":
        click.echo(f"arqux {plan['current']} ya está en la última versión (objetivo: {plan.get('latest')}).")
        return
    if not assume_yes:
        if not sys.stdin.isatty():
            click.echo("Se necesita confirmación: ejecuta `arqux update --yes`.", err=True)
            sys.exit(1)
        if not click.confirm(f"Actualizar arqux {plan['current']} → {plan['target']}?", default=False):
            click.echo("Cancelado; no se cambió nada.")
            return
    ok, detail = upd.apply_update(plan)
    if not ok:
        click.echo(f"No se pudo actualizar: {detail}", err=True)
        sys.exit(1)
    click.echo(
        f"Actualizado: {detail}. Si tu harness mantiene abierto el servidor MCP, "
        "reinicia la sesión para usar la versión nueva."
    )


@main.command("room-worker")
@click.option("--room", required=True, help="ROOM reference (for example ROOM001).")
@click.option("--identity", required=True, help="Verified agent identity for this worker.")
@click.option("--session", required=True, help="Shared session reference (SESxxx).")
@click.option("--harness-cmd", required=True, help="Harness CLI command (stdin JSON, stdout text).")
@click.option("--run-id", default="", help="Preexisting requested|active RUN reference.")
@click.option("--project", default=None, help="Project path (defaults to cwd discovery).")
@click.option("--cursor-file", default=None, help="Optional cursor file path.")
@click.option("--once", is_flag=True, help="Run one polling cycle and exit.")
@click.option("--cycles", default=1, type=int, show_default=True, help="Polling cycles when --once is not set.")
@click.option("--poll-interval", default=1.0, type=float, show_default=True, help="Idle polling interval in seconds.")
@click.option("--backoff-max", default=5.0, type=float, show_default=True, help="Maximum idle polling interval.")
@click.option("--context-window", default=30, type=int, show_default=True, help="Messages window sent to the harness.")
@click.option("--harness-timeout", default=120.0, type=float, show_default=True, help="Harness execution timeout in seconds.")
@click.option("--lease-seconds", default=900, type=int, show_default=True, help="RUN lease seconds (at least 2x harness timeout).")
def cmd_room_worker(
    room: str,
    identity: str,
    session: str,
    harness_cmd: str,
    run_id: str,
    project: str | None,
    cursor_file: str | None,
    once: bool,
    cycles: int,
    poll_interval: float,
    backoff_max: float,
    context_window: int,
    harness_timeout: float,
    lease_seconds: int,
):
    """Run a harness-agnostic ROOM worker using a preexisting RUN."""
    from .room_worker import WorkerError, run_worker

    try:
        result = run_worker(
            room,
            identity,
            session,
            harness_cmd,
            run_id=run_id,
            project=project,
            cursor_file=cursor_file,
            once=once,
            cycles=cycles,
            poll_interval=poll_interval,
            backoff_max=backoff_max,
            harness_timeout=harness_timeout,
            lease_seconds=lease_seconds,
            context_window=context_window,
        )
    except WorkerError as exc:
        click.echo(f"ERROR code={exc.code} {exc.message}", err=True)
        raise SystemExit(1)
    click.echo(json.dumps(result, ensure_ascii=False, indent=2))


@main.command("room-host")
@click.argument("sub", required=True)
@click.option("--room", default="", help="ROOM reference (for example ROOM001).")
@click.option("--identity", default="", help="Verified agent identity for the worker.")
@click.option("--session", default="", help="Shared session reference (derived from the RUN if omitted).")
@click.option("--run-id", default="", help="Preexisting requested|active RUN reference.")
@click.option("--harness-cmd", default="", help="Harness CLI command (stdin JSON, stdout text).")
@click.option("--envelope", default="", help="Delegation envelope fields as JSON or @file.")
@click.option("--lease-seconds", default=900, type=int, show_default=True, help="RUN lease seconds (at least 2x harness timeout).")
@click.option("--harness-timeout", default=120.0, type=float, show_default=True, help="Harness execution timeout in seconds.")
@click.option("--cycles", default=1, type=int, show_default=True, help="Worker polling cycles (forwarded to room-worker).")
@click.option("--once", is_flag=True, help="Forward --once to the worker (single polling cycle).")
@click.option("--poll-interval", default=1.0, type=float, show_default=True, help="Worker idle polling interval in seconds.")
@click.option("--backoff-max", default=5.0, type=float, show_default=True, help="Worker maximum idle polling interval.")
@click.option("--context-window", default=30, type=int, show_default=True, help="Worker messages window sent to the harness.")
@click.option("--stop-grace", default=10.0, type=float, show_default=True, help="Grace seconds between SIGTERM and SIGKILL on stop.")
@click.option("--force", is_flag=True, help="Override non-terminal assignment blockers on stop.")
@click.option("--project", default=None, help="Project path (defaults to cwd discovery).")
def cmd_room_host(
    sub: str,
    room: str,
    identity: str,
    session: str,
    run_id: str,
    harness_cmd: str,
    envelope: str,
    lease_seconds: int,
    harness_timeout: float,
    cycles: int,
    once: bool,
    poll_interval: float,
    backoff_max: float,
    context_window: int,
    stop_grace: float,
    force: bool,
    project: str | None,
):
    """Governed ROOM host: start|status|stop|collect a room worker."""
    from .delegation import DelegationError
    from .room_host import HostError, collect, start, status, stop

    action = str(sub or "").strip().casefold()
    try:
        if action == "start":
            if not room or not identity:
                raise HostError("INVALID_ARGS", "start requires --room and --identity")
            if not harness_cmd:
                raise HostError("INVALID_ARGS", "start requires --harness-cmd")
            envelope_fields: dict[str, Any] = {}
            if envelope:
                raw = envelope
                try:
                    if raw.startswith("@"):
                        raw = Path(raw[1:]).read_text(encoding="utf-8")
                    parsed = json.loads(raw)
                except (OSError, ValueError) as exc:
                    raise HostError(
                        "INVALID_ARGS", f"--envelope is not valid JSON or @file: {exc}"
                    ) from exc
                if not isinstance(parsed, dict):
                    raise HostError("INVALID_ARGS", "--envelope must be a JSON object")
                envelope_fields = parsed
            result = start(
                room,
                identity,
                harness_cmd,
                run_id=run_id,
                session=session,
                envelope_fields=envelope_fields or None,
                lease_seconds=lease_seconds,
                harness_timeout=harness_timeout,
                stop_grace=stop_grace,
                cycles=cycles,
                once=once,
                poll_interval=poll_interval,
                backoff_max=backoff_max,
                context_window=context_window,
                project=project,
            )
        elif action == "status":
            if not room or not identity:
                raise HostError("INVALID_ARGS", "status requires --room and --identity")
            result = status(room, identity, project=project)
        elif action == "stop":
            if not room or not identity:
                raise HostError("INVALID_ARGS", "stop requires --room and --identity")
            result = stop(room, identity, run_id=run_id, force=force, project=project)
        elif action == "collect":
            if not room or not identity:
                raise HostError("INVALID_ARGS", "collect requires --room and --identity")
            result = collect(room, identity, project=project)
        else:
            raise HostError(
                "INVALID_ARGS", "sub must be one of start|status|stop|collect"
            )
    except (HostError, DelegationError) as exc:
        click.echo(f"ERROR code={exc.code} {exc.message}", err=True)
        raise SystemExit(1)
    click.echo(json.dumps(result, ensure_ascii=False, indent=2))


@main.command("serve")
@click.option("--verbose", is_flag=True, help="Verbose startup.")
def cmd_serve(verbose: bool):
    """Start the MCP server on stdio."""
    from .server import run_server

    run_server(verbose=verbose)


@main.command("serve-ui")
@click.option("--path", default=None, help="Workspace root (defaults to cwd).")
@click.option("--static", default=None, help="Override frontend dist/ directory.")
@click.option("--port", default=0, type=int, help="Port (0 = ephemeral).")
@click.option("--token", default=None, help="Bootstrap token (generated if omitted).")
@click.option(
    "--rotate-token", is_flag=True, help="Regenerate the workspace portal token before serving."
)
@click.option(
    "--watch-clients/--no-watch-clients",
    default=False,
    help="Exit after a grace period with no live stdio clients.",
)
@click.option(
    "--client-grace",
    default=None,
    type=float,
    help="Seconds without clients before exit (default 15).",
)
def cmd_serve_ui(
    path: str | None,
    static: str | None,
    port: int,
    token: str | None,
    rotate_token: bool,
    watch_clients: bool,
    client_grace: float | None,
):
    """Start the embedded read-only UI portal (C1-B).

    Serves the workbench frontend and a read-only dispatcher equivalent to
    the MCP stdio path — same REGISTRY, same PermissionContext, so HTTP and
    stdio return identical payloads. One listener per workspace (owner lock,
    ADR-002); no mutations exposed.
    """
    from .serve_ui import run_ui_server

    sys.exit(
        run_ui_server(
            path=path,
            static=static,
            port=port,
            token=token,
            watch_clients=watch_clients,
            client_grace=client_grace,
            rotate_token=rotate_token,
        )
    )


@main.command("ui")
@click.option("--path", default=None, help="Workspace root (defaults to cwd).")
@click.option(
    "--port", default=None, type=int, help="Preferred port (defaults to ARQUX_UI_PORT or 43100)."
)
@click.option("--open/--no-open", "open_browser", default=True, help="Open the default browser.")
@click.option(
    "--print-only", is_flag=True, help="Print the resolved URL and do not open a browser."
)
@click.option(
    "--stop", "stop_portal", is_flag=True, help="Stop the live portal for this workspace."
)
@click.option(
    "--install",
    "install_scheme",
    is_flag=True,
    help="Register arqux:// and write portal shortcuts.",
)
@click.option("--uninstall", "uninstall_scheme", is_flag=True, help="Remove the arqux:// handler.")
@click.argument("target", required=False)
def cmd_ui(
    path: str | None,
    port: int | None,
    open_browser: bool,
    print_only: bool,
    stop_portal: bool,
    install_scheme: bool,
    uninstall_scheme: bool,
    target: str | None,
):
    """Open the local portal without knowing its IP or port.

    Resolves the live URL from .arqux/serve.url (or the lock), starts the portal
    detached when needed, and opens the browser. Also registers the immutable
    arqux://portal entry point and shortcut files.
    """
    import webbrowser

    from .portal_link import SCHEME_URL, write_shortcuts
    from .portal_link import install_scheme as register_scheme
    from .portal_link import uninstall_scheme as remove_scheme
    from .serve_ui import _find_workspace, ensure_ui_portal, wait_portal_url
    from .serve_ui import stop_portal as stop_live_portal

    workspace = _find_workspace(path)
    if workspace is None:
        click.echo("arqux ui: no governed workspace (.arqux/) found", err=True)
        sys.exit(2)

    if stop_portal:
        stopped = stop_live_portal(workspace)
        click.echo("Portal detenido." if stopped else "No había un portal vivo.")
        return

    if uninstall_scheme:
        result = remove_scheme()
        click.echo(
            f"arqux:// {'desregistrado' if result.get('ok') else 'no modificado'} ({result.get('platform')})."
        )
        return

    result = ensure_ui_portal(path=str(workspace), port=port, supervised=False)
    if result.get("reason") in {"no-workspace", "no-static"}:
        click.echo(
            f"arqux ui: {result.get('reason')} {result.get('static') or ''}".strip(), err=True
        )
        sys.exit(1)
    url = wait_portal_url(workspace)
    if not url:
        click.echo("arqux ui: portal no disponible; revisa .arqux/serve-ui.log", err=True)
        sys.exit(1)

    if install_scheme:
        scheme = register_scheme()
        files = write_shortcuts(workspace, url)
        click.echo(
            f"Entrada {SCHEME_URL}: {scheme.get('handler')} (registrada={scheme.get('registered')})"
        )
        for item in files:
            click.echo(f"  atajo: {item}")

    click.echo(url)
    if open_browser and not print_only:
        webbrowser.open(url)


@main.command("loop-watch")
@click.option("--path", default=".", help="Project root to watch.")
@click.option("--interval", default=60.0, type=float, help="Seconds between ticks.")
@click.option("--once", is_flag=True, help="Single tick (tests/manual check).")
def cmd_loop_watch(path: str, interval: float, once: bool):
    """Watch autonomous loops: detect stalls, queue WAKEs, mark stalled."""
    from .loop_watch import run

    sys.exit(run(path, interval=interval, once=once))


@main.command("voice-serve")
def cmd_voice_serve():
    """Start the arqux-voice MCP server on stdio (unfinished prototype; Linux/PipeWire; requires arqux[voice])."""
    try:
        from .voice.server import run
    except ImportError as exc:
        click.echo(
            f"ERROR: voice extra not installed ({exc}). Run: pip install 'arqux[voice]'", err=True
        )
        sys.exit(1)
    run()


@main.command("voice-doctor")
def cmd_voice_doctor():
    """Check the voice prototype environment (unfinished prototype; Linux/PipeWire)."""
    try:
        from .voice.doctor import run
    except ImportError as exc:
        click.echo(
            f"ERROR: voice extra not installed ({exc}). Run: pip install 'arqux[voice]'", err=True
        )
        sys.exit(1)
    run()


@main.group("voice-daemon")
def cmd_voice_daemon():
    """Control the unfinished voice prototype daemon (Linux/PipeWire only; not a supported capability)."""


@cmd_voice_daemon.command("start")
@click.option("--foreground", is_flag=True, help="Keep the daemon attached to this terminal.")
@click.option("--name", default="arqux-voice-daemon", show_default=True)
@click.option("--mode", type=click.Choice(["solo", "meet"]), default="solo", show_default=True)
@click.option("--agent", default="alfred", show_default=True)
@click.option("--lang", default="es", show_default=True)
@click.option("--mic", default=None, help="PipeWire input selector.")
def cmd_voice_daemon_start(
    foreground: bool, name: str, mode: str, agent: str, lang: str, mic: str | None
):
    """Start listening independently from MCP/agent processes."""
    try:
        from .voice.daemon import start_daemon

        result = start_daemon(
            name=name, mode=mode, agent=agent, lang=lang, mic=mic, foreground=foreground
        )
        click.echo(json.dumps(result, ensure_ascii=False, default=str))
    except ImportError as exc:
        click.echo(
            f"ERROR: voice extra not installed ({exc}). Run: pip install 'arqux[voice]'", err=True
        )
        raise click.exceptions.Exit(1) from exc
    except Exception as exc:  # noqa: BLE001
        click.echo(f"ERROR: {exc}", err=True)
        raise click.exceptions.Exit(1) from exc


@cmd_voice_daemon.command("status")
def cmd_voice_daemon_status():
    """Show daemon and persistent meeting status."""
    try:
        from .voice.daemon import daemon_status

        click.echo(json.dumps(daemon_status(), ensure_ascii=False, default=str))
    except ImportError as exc:
        click.echo(f"ERROR: voice extra not installed ({exc})", err=True)
        raise click.exceptions.Exit(1) from exc


@cmd_voice_daemon.command("stop")
def cmd_voice_daemon_stop():
    """Stop the daemon and release audio devices."""
    try:
        from .voice.daemon import stop_daemon

        click.echo(json.dumps(stop_daemon(), ensure_ascii=False, default=str))
    except ImportError as exc:
        click.echo(f"ERROR: voice extra not installed ({exc})", err=True)
        raise click.exceptions.Exit(1) from exc


@cmd_voice_daemon.command("restart")
@click.option("--name", default="arqux-voice-daemon", show_default=True)
@click.option("--mode", type=click.Choice(["solo", "meet"]), default="solo", show_default=True)
@click.option("--agent", default="alfred", show_default=True)
@click.option("--lang", default="es", show_default=True)
@click.option("--mic", default=None, help="PipeWire input selector.")
def cmd_voice_daemon_restart(name: str, mode: str, agent: str, lang: str, mic: str | None):
    """Restart the persistent daemon with a fresh voice session."""
    try:
        from .voice.daemon import start_daemon, stop_daemon

        stop_daemon()
        result = start_daemon(name=name, mode=mode, agent=agent, lang=lang, mic=mic)
        click.echo(json.dumps(result, ensure_ascii=False, default=str))
    except ImportError as exc:
        click.echo(f"ERROR: voice extra not installed ({exc})", err=True)
        raise click.exceptions.Exit(1) from exc


@main.group("session-bridge")
def cmd_session_bridge():
    """Control the independent canonical ArqUX host-session bridge."""


@cmd_session_bridge.command("serve")
@click.option(
    "--socket",
    "socket_path",
    default=None,
    help="Unix socket path; defaults to ARQUX_HOST_BRIDGE_SOCKET or XDG_RUNTIME_DIR.",
)
@click.option("--request-timeout", default=90.0, type=float, show_default=True)
def cmd_session_bridge_serve(socket_path: str | None, request_timeout: float):
    """Run the host bridge broker in the foreground."""
    try:
        from .host_bridge import HostSessionBridge, host_bridge_socket_path, serve_host_bridge

        path = socket_path or str(host_bridge_socket_path())
        serve_host_bridge(path, HostSessionBridge(request_timeout_s=request_timeout))
    except Exception as exc:  # noqa: BLE001
        click.echo(f"ERROR: {exc}", err=True)
        raise click.exceptions.Exit(1) from exc


@main.command("comms-serve")
def cmd_comms_serve():
    """Start the arqux-comms MCP server on stdio (requires arqux[comms])."""
    try:
        from .comms.server import run
    except ImportError as exc:
        click.echo(
            f"ERROR: comms extra not installed ({exc}). Run: pip install 'arqux[comms]'", err=True
        )
        sys.exit(1)
    run()


@main.command("comms-doctor")
def cmd_comms_doctor():
    """Check the comms extension environment (deps, token, egress)."""
    try:
        from .comms.doctor import run
    except ImportError as exc:
        click.echo(
            f"ERROR: comms extra not installed ({exc}). Run: pip install 'arqux[comms]'", err=True
        )
        sys.exit(1)
    run()


@main.command("call")
@click.argument("handler")
@click.argument("args", nargs=-1)
def cmd_call(handler: str, args: tuple[str, ...]):
    """Call any Arqux handler directly (no MCP required).

    Examples:
        arqux call workspace.status
        arqux call blueprint.create obj="OAuth2 endpoint" cycle=CYCLE-01
        arqux call identity.record lesson="Verify P0" cause="Missing evidence" prevention="Check results"
        arqux call blueprint.list status=done cycle=CYCLE-01
    """
    result = _call_handler(handler, list(args))
    click.echo(result)
    # P1-A/P1-B FIX: non-zero exit code on ERROR.
    if isinstance(result, str) and (result.startswith("ERROR") or "OUT-ERROR" in result):
        sys.exit(1)


# CYCLE-23 / BLP-002 / ADR-005: explicit remote mode. The `remote` group is
# resolved by click dispatch before `_call_handler` ever runs — remote
# arguments see no @file expansion, no @- stdin read and no cwd injection.


@main.group("remote")
def cmd_remote():
    """Typed remote reads against an admitted Server authority."""


@cmd_remote.command("read")
@click.argument("operation", type=click.Choice(["context", "task"]))
@click.option("--profile", required=True, help="Approved remote profile name.")
@click.option("--space", default=None, help="Remote space id (overrides profile default).")
@click.option("--project", default=None, help="Remote project id (overrides profile default).")
@click.option("--agent", default=None, help="Acting agent id (overrides profile default).")
@click.option("--cycle", "cycle_id", default=None, help="Task's cycle (task only).")
@click.option("--blueprint", "blueprint_id", default=None, help="Task's blueprint (task only).")
@click.option("--task", "task_id", default=None, help="Task id (task only).")
def cmd_remote_read(
    operation: str,
    profile: str,
    space: str | None,
    project: str | None,
    agent: str | None,
    cycle_id: str | None,
    blueprint_id: str | None,
    task_id: str | None,
):
    """Read one remote view (context or a qualified task) and exit.

    Example:
        arqux remote read context --profile banco --space E1 --project P1 --agent Alfred
    """
    from .remote.cli import read_once
    from .remote.views import remote_error

    params = (
        {}
        if operation == "context"
        else {"cycle": cycle_id, "blueprint": blueprint_id, "task": task_id}
    )
    if operation == "task" and not all(params.values()):
        click.echo(remote_error("INVALID_ARGUMENT").to_text())
        sys.exit(1)
    out = read_once(
        operation,
        {k: v for k, v in params.items() if v is not None},
        profile=profile,
        space=space,
        project=project,
        agent=agent,
    )
    click.echo(out.to_text())
    if out.profile == "OUT-ERROR":
        sys.exit(1)


@cmd_remote.command("serve")
@click.option("--profile", required=True, help="Approved remote profile name.")
@click.option("--space", default=None, help="Remote space id (overrides profile default).")
@click.option("--project", default=None, help="Remote project id (overrides profile default).")
@click.option("--agent", default=None, help="Acting agent id (overrides profile default).")
def cmd_remote_serve(profile: str, space: str | None, project: str | None, agent: str | None):
    """Serve the remote read catalog over MCP stdio."""
    from .remote.cli import serve

    out = serve(profile=profile, space=space, project=project, agent=agent)
    if out is not None:
        click.echo(out.to_text())
        if out.profile == "OUT-ERROR":
            sys.exit(1)


def _group_dispatch(prefix: str, sub: str, args: tuple[str, ...]) -> None:
    """Forward ``arqux <prefix> <sub> k=v...`` to the ``<prefix>.<sub>`` handler.

    First-level sugar for the handler surface: ``arqux cycle create name=X``
    is ``arqux call cycle.create name=X``. Unknown subcommands fall through
    to the registry's own 'unknown handler' message with the full list.
    """
    result = _call_handler(f"{prefix}.{sub.replace('-', '_')}", list(args))
    click.echo(result)
    if isinstance(result, str) and (result.startswith("ERROR") or "OUT-ERROR" in result):
        sys.exit(1)


@main.command(
    "project", context_settings={"ignore_unknown_options": True, "allow_extra_args": True}
)
@click.argument("sub")
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
def cmd_project(sub: str, args: tuple[str, ...]):
    """First-level shortcut for project.* handlers.

    Examples:
        arqux project status
        arqux project init name=DEMO
        arqux project lessons
    """
    _group_dispatch("project", sub, args)


@main.command(
    "blueprint", context_settings={"ignore_unknown_options": True, "allow_extra_args": True}
)
@click.argument("sub")
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
def cmd_blueprint(sub: str, args: tuple[str, ...]):
    """First-level shortcut for blueprint.* handlers.

    Exception paths included (REQ-010):
        arqux blueprint fail bp_id=BLP-001 reason='obstacle'
        arqux blueprint cancel bp_id=BLP-001 reason='obsolete'
        arqux blueprint block-for-architect bp_id=BLP-001
        arqux blueprint re-delegate bp_id=BLP-001
    """
    _group_dispatch("blueprint", sub, args)


@main.command("cycle", context_settings={"ignore_unknown_options": True, "allow_extra_args": True})
@click.argument("sub")
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
def cmd_cycle(sub: str, args: tuple[str, ...]):
    """First-level shortcut for cycle.* handlers.

    Examples:
        arqux cycle current
        arqux cycle create name=CYCLE-15
        arqux cycle synthesize cycle_id=CYCLE-14 content=@manifest.cortex
    """
    _group_dispatch("cycle", sub, args)


# === BLP-019: governed template surface ====================================


def _template_state_label(entry: dict[str, Any]) -> str:
    if entry.get("error"):
        return "faltante"
    if entry.get("override") and entry.get("differs_from_packaged"):
        return "obsoleto"
    if entry.get("missing_in_workspace"):
        return "faltante"
    if entry.get("override"):
        return "override"
    return "ok"


def _emit_template_result(out: Any, as_json: bool) -> None:
    if as_json:
        click.echo(json.dumps(out.fields, ensure_ascii=False, indent=2, default=str))
    elif out.profile == "OUT-ERROR":
        click.echo(out.to_text())
    else:
        click.echo(out.message)
    if out.profile == "OUT-ERROR":
        sys.exit(1)


@main.group("template")
def cmd_template_group():
    """Governed template consultation (list/get/refresh)."""
    pass


@cmd_template_group.command("list")
@click.option("--path", default=".", show_default=True, help="Project or workspace root (defaults to cwd).")
@click.option("--include-legacy", is_flag=True, default=False, help="Include legacy kinds (brain_md, brain_yaml).")
@click.option("--json", "as_json", is_flag=True, default=False, help="Machine-readable JSON output.")
def cmd_template_list(path: str, include_legacy: bool, as_json: bool):
    """List governance templates with source, state, short hash and size."""
    from .handlers.template import template_list

    out = template_list(path=path, include_legacy=include_legacy)
    if as_json or out.profile == "OUT-ERROR":
        _emit_template_result(out, as_json)
        return
    entries = out.fields.get("entries", [])
    click.echo(out.message)
    click.echo(f"{'KIND':<22} {'FUENTE':<10} {'ESTADO':<10} {'SHA8':<8} {'SIZE':>7}")
    click.echo(f"{'-' * 22} {'-' * 10} {'-' * 10} {'-' * 8} {'-' * 7}")
    for entry in entries:
        kind = str(entry.get("kind", ""))
        source = str(entry.get("effective_source", entry.get("source", "")))
        state = _template_state_label(entry)
        sha8 = str(entry.get("effective_sha256", ""))[:8]
        size = entry.get("size", 0)
        click.echo(f"{kind:<22} {source:<10} {state:<10} {sha8:<8} {size:>7}")
    warnings = out.fields.get("warnings") or []
    if warnings:
        click.echo("")
        click.echo("Avisos:")
        for warning in warnings:
            click.echo(f"  - {warning}")


@cmd_template_group.command("get")
@click.argument("kind")
@click.option(
    "--source",
    type=click.Choice(["auto", "project", "workspace", "packaged"]),
    default="auto",
    show_default=True,
    help="Explicit template source or auto (canonical precedence).",
)
@click.option("--summary", is_flag=True, default=False, help="Metadata only (include_content=false).")
@click.option("--path", default=".", show_default=True, help="Project or workspace root (defaults to cwd).")
@click.option("--json", "as_json", is_flag=True, default=False, help="Machine-readable JSON output.")
def cmd_template_get(kind: str, source: str, summary: bool, path: str, as_json: bool):
    """Read one governance template (full content or --summary metadata)."""
    from .handlers.template import template_get

    out = template_get(kind=kind, source=source, include_content=not summary, path=path)
    if as_json or out.profile == "OUT-ERROR":
        _emit_template_result(out, as_json)
        return
    fields = out.fields
    click.echo(out.message)
    click.echo(f"KIND: {fields.get('kind', '')}")
    click.echo(f"FUENTE: {fields.get('source', '')}")
    click.echo(f"SHA256: {fields.get('effective_sha256', '')}")
    click.echo(f"MARCADORES: {fields.get('markers_count', 0)}")
    click.echo(
        "SIGUIENTES: " + ", ".join(fields.get("next_handlers") or []) or "-"
    )
    click.echo(f"TAMAÑO: {fields.get('size', 0)}")
    warnings = fields.get("warnings") or []
    if warnings:
        click.echo("AVISOS:")
        for warning in warnings:
            click.echo(f"  - {warning}")
    if not summary and fields.get("content") is not None:
        click.echo("")
        click.echo(fields["content"])
    elif summary:
        click.echo("(contenido omitido: include_content=false)")


@cmd_template_group.command("refresh")
@click.argument("kind", required=False, default="")
@click.option("--dry-run", "dry_run_flag", is_flag=True, default=False, help="Preview only (default).")
@click.option("--apply", "apply_flag", is_flag=True, default=False, help="Apply materialization (dry_run=false).")
@click.option("--force", is_flag=True, default=False, help="Replace a divergent workspace override.")
@click.option("--path", default=".", show_default=True, help="Workspace or project root (defaults to cwd).")
@click.option("--json", "as_json", is_flag=True, default=False, help="Machine-readable JSON output.")
def cmd_template_refresh(
    kind: str,
    dry_run_flag: bool,
    apply_flag: bool,
    force: bool,
    path: str,
    as_json: bool,
):
    """Preview (default) or apply materialization of workspace templates."""
    if apply_flag and dry_run_flag:
        click.echo("ERROR: use either --dry-run or --apply, not both", err=True)
        sys.exit(2)
    from .handlers.template import template_refresh

    out = template_refresh(
        kind=kind,
        dry_run=not apply_flag,
        force=force,
        path=path,
    )
    if as_json or out.profile == "OUT-ERROR":
        _emit_template_result(out, as_json)
        return
    fields = out.fields
    click.echo(out.message)
    click.echo(f"MODO: {fields.get('mode', '')}")
    click.echo(f"WORKSPACE: {fields.get('workspace', '')}")
    click.echo(f"{'KIND':<22} {'ESTADO':<32} {'DEST':<50}")
    click.echo(f"{'-' * 22} {'-' * 32} {'-' * 50}")
    for entry in fields.get("entries", []):
        click.echo(
            f"{str(entry.get('kind', '')):<22} "
            f"{str(entry.get('status', '')):<32} "
            f"{str(entry.get('dest', '')):<50}"
        )
    click.echo("ESCRITAS: " + (", ".join(fields.get("written") or []) or "-"))
    click.echo("PRESERVADAS: " + (", ".join(fields.get("preserved") or []) or "-"))
    if fields.get("pulse_event"):
        click.echo(f"PULSE: {fields['pulse_event']}")
    warnings = fields.get("warnings") or []
    if warnings:
        click.echo("AVISOS:")
        for warning in warnings:
            click.echo(f"  - {warning}")


@main.command("sync-harnesses")
@click.option(
    "--path", type=click.Path(exists=True), default=None, help="Project root. Defaults to cwd."
)
@click.option(
    "--force", is_flag=True, help="Overwrite drifted/foreign projections after backing them up."
)
@click.option("--dry-run", is_flag=True, help="Report what would change without writing.")
def cmd_sync_harnesses(path: str | None, force: bool, dry_run: bool):
    """Render the governance kernel into AGENTS.md, CLAUDE.md, GEMINI.md and
    .opencode/instructions.md with a shared source_hash header (REQ-07).

    Drifted projections are blocked by default. Use --force to overwrite them;
    the previous content is preserved under .arqux/backups/harnesses/.
    """
    from .adapters.harness import sync_harnesses

    root = Path(path) if path else Path.cwd()
    result = sync_harnesses(root, force=force, dry_run=dry_run)
    click.echo(f"source {result['source']}")
    click.echo(f"source_hash:{result['source_hash']}")
    for target, status in result["statuses"].items():
        click.echo(f"  {status:<14} {target}")
    for backup in result["backups"]:
        click.echo(f"  backup         {backup}")
    if result["blocked"]:
        click.echo(
            "DRIFT_DETECTED: projections differ from the source; review the diff "
            "with `arqux drift-check` and rerun with --force to overwrite "
            "(a backup is created).",
            err=True,
        )
        sys.exit(1)


@main.command("drift-check")
@click.option(
    "--path", type=click.Path(exists=True), default=None, help="Project root. Defaults to cwd."
)
def cmd_drift_check(path: str | None):
    """Detect manual edits to harness projections (REQ-07).

    Exit codes:
        0 — every projection matches its source render
        1 — DRIFT_DETECTED (missing or modified), diff printed
    """
    from .adapters.harness import drift_report

    root = Path(path) if path else Path.cwd()
    dirty = False
    for d in drift_report(root):
        if d.status == "ok":
            click.echo(f"OK {d.target}")
        elif d.status == "source":
            click.echo(f"SOURCE {d.target}")
        else:
            dirty = True
            click.echo(f"DRIFT_DETECTED {d.target} ({d.status})", err=True)
            if d.diff:
                click.echo(d.diff, err=True)
    if dirty:
        sys.exit(1)


@main.command("wake")
@click.option(
    "--identity", required=True, help="Agent identity/role (see .arqux/identities/*.cortex)."
)
@click.option(
    "--path", type=click.Path(exists=True), default=None, help="Project root. Defaults to cwd."
)
def cmd_wake(identity: str, path: str | None):
    """Ultra-dense boot payload for LLM agents (REQ-08): valid cortex:1.0
    with registry state, enforce rules and the in-progress task."""
    from .state import find_workspace_root
    from .wake import available_identities, wake_payload

    root = Path(path) if path else Path.cwd()
    ws_root = find_workspace_root(start=str(root))
    if ws_root is None:
        raise click.ClickException("no governed workspace found (.arqux/ missing)")
    ws_root = ws_root.parent  # find_workspace_root returns the .arqux dir

    known = available_identities(ws_root)
    if identity not in known:
        click.echo(
            f"unknown identity '{identity}'. Valid contracts: "
            + (", ".join(known) if known else "(none — .arqux/identities/ is empty)"),
            err=True,
        )
        sys.exit(1)

    project_root = root if (root / ".arqux" / "brain.cortex").exists() else None
    click.echo(wake_payload(identity, ws_root, project_root))


@main.command("review")
@click.option("--cycle", "cycle_id", required=True, help="Cycle id (e.g. CYCLE-01).")
@click.option(
    "--path", type=click.Path(exists=True), default=None, help="Project root. Defaults to cwd."
)
def cmd_review(cycle_id: str, path: str | None):
    """Render a cycle to HCORTEX Markdown for human review / PR (REQ-09)."""
    from .review import review_report

    root = Path(path) if path else Path.cwd()
    try:
        click.echo(review_report(root, cycle_id))
    except FileNotFoundError as e:
        raise click.ClickException(str(e))


@main.command("from-hcortex")
@click.argument("md_path", type=click.Path(exists=True))
@click.option(
    "--out", type=click.Path(), default=None, help="Output .cortex path. Defaults to <name>.cortex."
)
def cmd_from_hcortex(md_path: str, out: str | None):
    """Recompile an HCORTEX report back to .cortex (REQ-09).

    Exit codes: 0 — recompiled with loss_count == 0; 1 — errors or loss > 0.
    """
    from .review import from_hcortex

    result = from_hcortex(Path(md_path))
    if result["errors"]:
        click.echo(f"FAIL: {'; '.join(result['errors'])}", err=True)
        sys.exit(1)
    out_path = Path(out) if out else Path(md_path).with_suffix(".cortex")
    from .newlines import write_text_lf

    write_text_lf(out_path, result["text"])
    click.echo(
        f"recompiled {out_path} entries={result['entries']} loss_count={result['loss_count']}"
    )
    if result["loss_count"]:
        sys.exit(1)


@main.group("policy")
def cmd_policy():
    """Cryptographic signing of policies and evidence bundles (REQ-12)."""


@cmd_policy.command("keygen")
@click.argument("key_path", type=click.Path())
def cmd_policy_keygen(key_path: str):
    """Generate an Ed25519 keypair file (seed+public hex, mode 0600)."""
    from .signing import generate_keypair

    result = generate_keypair(Path(key_path))
    click.echo(f"key_id:{result['key_id']} created {key_path}")


@cmd_policy.command("sign")
@click.argument("doc", type=click.Path(exists=True))
@click.option(
    "--key",
    "key_path",
    required=True,
    type=click.Path(exists=True),
    help="Keypair file produced by `arqux policy keygen`.",
)
def cmd_policy_sign(doc: str, key_path: str):
    """Append an Ed25519 SIG:signature entry to a .cortex document."""
    from .signing import sign_document

    result = sign_document(Path(doc), Path(key_path))
    click.echo(
        f"signed {doc} key_id:{result['key_id']} payload_sha256:{result['payload_sha256'][:16]}"
    )


@cmd_policy.command("verify")
@click.argument("doc", type=click.Path(exists=True))
@click.option(
    "--key",
    "key_path",
    default=None,
    type=click.Path(exists=True),
    help="Keypair file; defaults to lookup in .arqux/keys/.",
)
def cmd_policy_verify(doc: str, key_path: str | None):
    """Verify a document's SIG:signature entry (REQ-12).

    Exit codes: 0 — SIGNATURE_VALID; 1 — ERR_INVALID_SIGNATURE / no sig.
    """
    from .signing import verify_document

    public_hex = None
    if key_path:
        from .signing import load_keypair

        _, pub = load_keypair(Path(key_path))
        public_hex = pub.hex()
    result = verify_document(Path(doc), public_hex)
    if result["valid"]:
        click.echo(f"SIGNATURE_VALID key_id:{result['key_id']}")
    else:
        click.echo(f"{result['error']}: {result['detail']}", err=True)
        sys.exit(1)


@main.group("evidence")
@click.option(
    "--path",
    "ev_path",
    type=click.Path(exists=True),
    default=".",
    show_default=True,
    help="Project root (defaults to cwd).",
)
@click.pass_context
def cmd_evidence(ctx: click.Context, ev_path: str):
    """Evidence operations: export, show and list."""
    ctx.ensure_object(dict)
    ctx.obj["path"] = ev_path


@cmd_evidence.command("export")
@click.option(
    "--out",
    "out_path",
    required=True,
    type=click.Path(),
    help="Output bundle path (e.g. bundle.cortex).",
)
@click.option(
    "--path",
    type=click.Path(exists=True),
    default=None,
    help="Project root override; defaults to the group --path.",
)
@click.option(
    "--redact-private", is_flag=True, help="Strip visibility:private entries from the bundle."
)
@click.option(
    "--allow-raw", is_flag=True, help="Include private-marked entries verbatim (audit use)."
)
@click.pass_context
def cmd_evidence_export(
    ctx: click.Context, out_path: str, path: str | None, redact_private: bool, allow_raw: bool
):
    """Pack execution spans (identity, files, timestamps, sha256) into a
    bundle.cortex. Blocks when private-marked fields exist and neither
    --redact-private nor --allow-raw is given."""
    from .evidence_export import export_bundle

    root = Path(path) if path else Path(ctx.obj.get("path") or ".")
    if allow_raw and redact_private:
        raise click.ClickException("--allow-raw and --redact-private are exclusive")
    try:
        result = export_bundle(
            root,
            Path(out_path),
            allow_raw=allow_raw,
            redact_private=redact_private,
        )
    except PermissionError as e:
        click.echo(f"EXPORT_BLOCKED: {e}", err=True)
        sys.exit(1)
    click.echo(
        f"bundle {result['path']} spans={result['spans']} "
        f"events={result['events']} redacted={result['redacted']}"
    )


@main.command("push-delta")
@click.option("--workspace", "ws_id", required=True, help="Pushing workspace id.")
@click.option(
    "--delta",
    "delta_path",
    required=True,
    type=click.Path(exists=True),
    help=".cortex file with the rule delta to apply.",
)
@click.option(
    "--base",
    type=int,
    required=True,
    help="Journal version the delta is based on (optimistic lock).",
)
@click.option(
    "--path",
    type=click.Path(exists=True),
    default=None,
    help="Workspace root holding the journal. Defaults to cwd.",
)
def cmd_push_delta(ws_id: str, delta_path: str, base: int, path: str | None):
    """Apply a .cortex policy delta to the authoritative journal (REQ-13).

    Exit codes: 0 — applied; 1 — ERR_CONFLICT_VERSION or empty delta.
    """
    from .journal import push_delta

    root = Path(path) if path else Path.cwd()
    result = push_delta(root, ws_id, Path(delta_path).read_text(encoding="utf-8"), base)
    if not result["applied"]:
        click.echo(f"{result['error']}: {result['detail']}", err=True)
        sys.exit(1)
    click.echo(f"applied delta from {ws_id}: version={result['version']} rules={result['rules']}")


@main.command("pull-policy")
@click.option(
    "--path",
    type=click.Path(exists=True),
    default=None,
    help="Workspace root holding the journal. Defaults to cwd.",
)
def cmd_pull_policy(path: str | None):
    """Print the authoritative journal policy section (REQ-13)."""
    from .journal import pull_policy

    root = Path(path) if path else Path.cwd()
    click.echo(pull_policy(root))


@main.command("cortex-verify")
@click.argument("path", type=click.Path(exists=True))
def cmd_cortex_verify(path: str):
    """Verify SHA-256 integrity of a .cortex file (P1-Q).

    Exit codes:
        0 — integrity verified
        1 — tamper detected or no $INTEGRITY header
    """
    from .security import TamperError, verify_cortex

    try:
        verify_cortex(path)
        # REQ-03: seal.cortex additionally recomputes each artifact hash;
        # drift is a tamper failure (ERR_HASH_MISMATCH, exit != 0).
        if path.endswith("seal.cortex"):
            from .core.state._crud import _seal_hash_errors

            mismatches = _seal_hash_errors(Path(path))
            if mismatches:
                click.echo(f"FAIL: {'; '.join(mismatches)}", err=True)
                sys.exit(1)
        click.echo(f"OK: {path} integrity verified")
    except TamperError as e:
        click.echo(f"FAIL: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"ERROR: {type(e).__name__}: {e}", err=True)
        sys.exit(1)


@main.command("cortex-seal")
@click.argument("path", type=click.Path(exists=True))
@click.option("--apply", is_flag=True, help="Write the seals; default is a dry-run report.")
@click.option("--check", is_flag=True, help="Verify seals and exit 1 on any failure.")
def cmd_cortex_seal(path: str, apply: bool, check: bool):
    """Seal or verify SHA-256 integrity of every .cortex under PATH.

    PATH may be a project root (its .arqux/ is sealed), a .arqux directory
    or any tree. The default is a non-mutating report; --apply rewrites only
    the files whose seal is missing or stale.
    """
    from .security import check_cortex_tree, seal_cortex_tree

    if check:
        result = check_cortex_tree(path)
        click.echo(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        if result["failed"]:
            sys.exit(1)
        return
    result = seal_cortex_tree(path, dry_run=not apply)
    click.echo(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    if result["failed"]:
        sys.exit(1)


@main.command("doctor")
@click.option("--fix", is_flag=True, help="Apply automatic repairs.")
def cmd_doctor(fix: bool):
    """Diagnose workspace/project health and optionally repair (BLP-007)."""
    from .doctor import run_all

    result = run_all(fix=fix)
    click.echo(result.to_text())


@main.command("quickstart")
@click.option("--path", default=None, help="Directory to bootstrap (default: cwd)")
@click.option("--lang", default=None, type=click.Choice(["es", "en"]), help="Guide language.")
def cmd_quickstart(path: str | None, lang: str | None):
    """Interactive workspace onboarding for new agents (BLP-008/BLP-004)."""
    from .quickstart import quickstart as qs

    result = qs(path=path, lang=lang)
    click.echo(result.to_text())


@main.command("preflight")
@click.option("--json", "as_json", is_flag=True, help="Emit the stable JSON contract.")
@click.option("--path", default=None, help="Workspace path (default: cwd).")
@click.option("--lang", default=None, type=click.Choice(["es", "en"]))
def cmd_preflight(as_json: bool, path: str | None, lang: str | None):
    """Read-only machine/product preflight with a remediation plan (BLP-004)."""
    import json

    from .onboarding_i18n import resolve_lang
    from .preflight import format_human, run_preflight

    lang = resolve_lang(lang)
    try:
        report = run_preflight(path=path, lang=lang)
    except Exception as exc:  # noqa: BLE001 - CLI boundary reports actionable error
        click.echo(f"preflight error: {exc}", err=True)
        sys.exit(3)

    if as_json:
        click.echo(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        click.echo(format_human(report, lang))
    sys.exit(2 if report.get("missing") else 0)


@main.command("connect")
@click.option("--json", "as_json", is_flag=True, help="Emit the neutral JSON contract.")
@click.option("--path", default=None, help="Workspace path (default: cwd).")
@click.option("--agent-id", default=None, help="Agent id for --bind.")
@click.option("--role", default=None, help="Role for --bind (governor|executor|auditor).")
@click.option("--verify", "do_verify", is_flag=True, help="Verify the ArqUX side.")
@click.option("--bind", "do_bind", is_flag=True, help="Persist runtime identity in the workspace.")
@click.option("--lang", default=None, type=click.Choice(["es", "en"]))
def cmd_connect(
    as_json: bool,
    path: str | None,
    agent_id: str | None,
    role: str | None,
    do_verify: bool,
    do_bind: bool,
    lang: str | None,
):
    """Neutral connection contract, ArqUX verification and runtime identity (BLP-004)."""
    import json

    from .connect import (
        bind_identity,
        build_contract,
        resolve_identity,
        resolve_workspace,
        verify_contract,
    )
    from .onboarding_i18n import resolve_lang

    lang = resolve_lang(lang)

    if do_bind:
        if not agent_id:
            _, arqux_dir = resolve_workspace(path)
            existing = resolve_identity(None, arqux_dir)
            if existing:
                agent_id = existing.get("agent_id")
                role = role or existing.get("role")
        result = bind_identity(agent_id or "", role or "governor", path=path, lang=lang)
        if as_json:
            click.echo(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            click.echo(result.get("message") or result.get("status"))
        sys.exit(0 if result.get("status") in ("bound", "unchanged") else 1)

    if do_verify:
        result = verify_contract(path=path, lang=lang)
        if as_json:
            click.echo(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            click.echo(
                ("OK " if result.get("ok") else "FAIL ") + str(result.get("next_action", ""))
            )
            for check in result.get("checks", []):
                mark = "x" if check.get("ok") else " "
                click.echo(f"  [{mark}] {check.get('id')}: {check.get('detail')}")
        sys.exit(0 if result.get("ok") else 1)

    contract = build_contract(path=path, lang=lang)
    if as_json:
        click.echo(json.dumps(contract, ensure_ascii=False, indent=2))
    else:
        identity = contract.get("identity", {}).get("resolved") or {}
        click.echo("Contrato neutral de conexión / Neutral connection contract")
        click.echo(f"launcher: {contract.get('launcher', {}).get('path')}")
        click.echo(f"workspace: {contract.get('workspace', {}).get('path')}")
        click.echo(
            f"identity: {identity.get('agent_id', 'NO_IDENTITY')} ({identity.get('source', 'none')})"
        )
        click.echo(contract.get("next_action", ""))
    sys.exit(0)


def _tour_echo(result: dict, as_json: bool, lang: str) -> None:
    import json

    if as_json:
        click.echo(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        return
    current = result.get("current") or {}
    speaker = result.get("speaker") or "Alfred"
    total = result.get("steps_total") or len(result.get("completed", [])) + 1 or 11
    index = int(result.get("step_index") or 0)
    click.echo(f"{speaker} — Tour {min(index + 1, total)}/{total}: {current.get('id', '')}")
    if result.get("message"):
        click.echo(str(result["message"]))
    if current.get("do"):
        click.echo(str(current["do"]))
    if result.get("fallback"):
        click.echo(str(result["fallback"]))
    if result.get("mcp_evidence"):
        click.echo("mcp_evidence: " + json.dumps(result["mcp_evidence"], ensure_ascii=False))


@main.group("tour", invoke_without_command=True)
@click.pass_context
def tour_group(ctx: click.Context):
    """Resumable guided tour (BLP-004)."""
    if ctx.invoked_subcommand is None:
        from .onboarding_i18n import resolve_lang
        from .tour import Tour

        lang = resolve_lang(None)
        _tour_echo(Tour(lang=lang).status(), False, lang)


@tour_group.command("next")
@click.option("--json", "as_json", is_flag=True)
@click.option("--lang", default=None, type=click.Choice(["es", "en"]))
def tour_next(as_json: bool, lang: str | None):
    from .onboarding_i18n import resolve_lang
    from .tour import Tour

    lang = resolve_lang(lang)
    result = Tour(lang=lang).advance()
    _tour_echo(result, as_json, lang)
    sys.exit(1 if result.get("status") == "blocked" else 0)


@tour_group.command("status")
@click.option("--json", "as_json", is_flag=True)
@click.option("--lang", default=None, type=click.Choice(["es", "en"]))
def tour_status(as_json: bool, lang: str | None):
    from .onboarding_i18n import resolve_lang
    from .tour import Tour

    lang = resolve_lang(lang)
    _tour_echo(Tour(lang=lang).status(), as_json, lang)
    sys.exit(0)


@tour_group.command("reset")
@click.option("--json", "as_json", is_flag=True)
@click.option("--lang", default=None, type=click.Choice(["es", "en"]))
def tour_reset(as_json: bool, lang: str | None):
    from .onboarding_i18n import resolve_lang
    from .tour import Tour

    lang = resolve_lang(lang)
    result = Tour(lang=lang).reset()
    if as_json:
        import json

        click.echo(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        click.echo(result.get("status", "reset"))
    sys.exit(0)


@main.command("setup-plantuml")
@click.option("--force", is_flag=True, help="Force re-download.")
def cmd_setup_plantuml(force: bool):
    """Install plantuml.jar to ~/.arqux/bin/."""
    from .plantuml import setup_plantuml as sp

    ok, msg = sp(force=force)
    click.echo(msg)
    sys.exit(0 if ok else 1)


@main.command("serve-plantuml")
@click.option("--port", type=int, default=9876, help="Port to listen on.")
def cmd_serve_plantuml(port: int):
    """Start PlantUML rendering server."""
    from .plantuml_server import start_server

    srv = start_server(port=port)
    import time

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        srv.shutdown()


@main.command("render-diagram")
@click.argument("puml_file")
@click.option("--format", "fmt", default="svg", type=click.Choice(["svg", "png"]))
@click.option("--output", "-o", default=None, help="Output directory.")
def cmd_render_diagram(puml_file: str, fmt: str, output: str | None):
    """Render a PUML file to SVG/PNG."""
    from pathlib import Path

    from .plantuml import render_puml

    source = Path(puml_file).read_text(encoding="utf-8")
    out_dir = Path(output) if output else None
    ok, result = render_puml(source, format=fmt, output_dir=out_dir)
    click.echo(result)
    sys.exit(0 if ok else 1)


@main.command("handlers")
def cmd_handlers():
    """List all available handlers."""
    from .handlers import list_handlers

    for name in sorted(list_handlers()):
        click.echo(name)


# === BLP-011: backup / restore =============================================


@main.command("backup")
def cmd_backup():
    """Create a timestamped .tar.gz backup of .arqux/ with sha256 (BLP-011)."""
    from .backup import backup as do_backup

    result = do_backup()
    click.echo(result.to_text())


@main.command("restore")
@click.argument("backup_file", type=click.Path(exists=True))
def cmd_restore(backup_file: str):
    """Restore .arqux/ from a backup file (BLP-011)."""
    from .backup import restore as do_restore

    result = do_restore(backup_file)
    click.echo(result.to_text())


# === BLP-035: migrate ======================================================


@main.command("migrate")
@click.argument("path", type=click.Path(exists=True))
@click.option("--level", type=int, required=True, help="0=PACKAGE, 1=BEHAVIORAL, 2=SKILL, 3=BRAIN")
@click.option("--name", required=True, help="Canonical artifact name")
@click.option("--usage", required=True, help="state|skill|identity|lesson|config")
@click.option("--kind", default="native", help="native|inherited|adapted")
@click.option("--agent", default=None, help="Optional agent name (lessons)")
@click.option("--source", default=None, help="Optional upstream source URL")
@click.option("--upstream-version", default=None, help="Optional upstream version")
def cmd_migrate(
    path: str,
    level: int,
    name: str,
    usage: str,
    kind: str,
    agent: str | None,
    source: str | None,
    upstream_version: str | None,
):
    """Inject ARQX:artifact into a .cortex file (BLP-041). Idempotent."""
    from .migrator import migrate_file

    migrated = migrate_file(
        path,
        level=level,
        name=name,
        usage=usage,
        kind=kind,
        agent=agent,
        source=source,
        upstream_version=upstream_version,
    )
    click.echo(f"{'MIGRATED' if migrated else 'ALREADY_HAS_METADATA'}: {path}")


@main.command("cortex-migrate")
@click.argument("path", type=click.Path(exists=True))
@click.option("--apply", is_flag=True, help="Write changes; default is dry-run.")
@click.option("--no-backup", is_flag=True, help="Do not retain the atomic-write backup.")
def cmd_cortex_migrate(path: str, apply: bool, no_backup: bool):
    """Inspect or migrate legacy CORTEX files for CODEC-CORTEX 1.0.0.

    A file or directory may be supplied. The default is a non-mutating
    preview; --apply performs atomic writes after CODEC verification.
    Exits non-zero when any row fails (unparseable source, invalid target)
    so a batch result is never reported as a blanket success.
    """
    from .cortex.migration import migrate_file, migrate_tree

    target = Path(path)
    kwargs = {"dry_run": not apply, "keep_backup": not no_backup}
    results = (
        migrate_tree(target, **kwargs) if target.is_dir() else [migrate_file(target, **kwargs)]
    )
    click.echo(json.dumps(results, ensure_ascii=False, indent=2, default=str))
    failed = [
        r
        for r in results
        if r.get("status") in {"unparseable", "unreadable", "error"}
        or r.get("codec", {}).get("target_valid") is False
    ]
    click.echo(
        f"summary: {len(results)} file(s), {len(failed)} failure(s)",
        err=True,
    )
    if failed:
        raise click.exceptions.Exit(1)


@main.command("migrate-dialect")
@click.argument("root", type=click.Path(exists=True))
@click.option("--apply", is_flag=True, help="Write changes; default is dry-run.")
def cmd_migrate_dialect(root: str, apply: bool):
    """Repair G010 artifacts: add $0:format + missing sigil declarations.

    Scans ROOT recursively for .cortex files missing the dialect line or
    the executable declarations for sigils they use. The default is a
    non-mutating per-file report; --apply writes each fix atomically (with
    .bak and sidecar lock) after verifying byte-level loss=0 and a
    successful CODEC re-parse.
    """
    import re as _re

    from .cortex.atomic import atomic_write_text
    from .handlers.cortex.migrate import (
        _SIGIL_DECLARED_RE,
        _SIGIL_USE_RE,
        add_dialect_transform,
    )

    # Data entries only — contract declarations carry ``type:`` and must not
    # count on either side of the loss gate.
    pattern_entry = _re.compile(
        r"^([A-Z][A-Z0-9_]{1,9}:[\w.\-]+)\{(?![^}\n]*\btype\s*:)", _re.MULTILINE
    )
    scanned = migrated = failed = 0
    for path in sorted(Path(root).rglob("*.cortex")):
        name = path.name
        if name.endswith(".bak") or ".tmp" in name:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if not _re.search(r"^\$0\b[^\n]*$", text, _re.MULTILINE):
            continue  # not a CORTEX artifact in the $0 shape
        scanned += 1
        if _re.search(r"^\$0:format\s*\{", text, _re.MULTILINE) and not (
            {m.group(1) for m in _SIGIL_USE_RE.finditer(text)}
            - {m.group(1) for m in _SIGIL_DECLARED_RE.finditer(text)}
        ):
            continue  # healthy
        try:
            migrated_text = add_dialect_transform(text)
        except ValueError as exc:
            failed += 1
            click.echo(f"SKIP {path} ({exc})")
            continue
        # loss=0 gate: the entry set must be identical before and after.
        before = sorted(pattern_entry.findall(text))
        after = sorted(pattern_entry.findall(migrated_text))
        if before != after:
            failed += 1
            click.echo(f"LOSS {path} — entry set changed, refusing")
            continue
        if not apply:
            missing_fmt = "$0:format" not in text
            added = len(migrated_text.splitlines()) - len(text.splitlines())
            click.echo(
                f"WOULD_MIGRATE {path} "
                f"(format={'missing' if missing_fmt else 'ok'}, +{added} lines)"
            )
            migrated += 1
            continue
        # CODEC verification before the write (AXM:silent_corruption).
        from .core.state import _HAS_CODEC_CORTEX, _cc_parser

        if _HAS_CODEC_CORTEX and _cc_parser is not None:
            try:
                _cc_parser.parse_cortex(migrated_text, path=str(path))
            except Exception as exc:  # noqa: BLE001
                failed += 1
                click.echo(f"VERIFY_FAIL {path} ({exc})")
                continue
        atomic_write_text(migrated_text, str(path))
        click.echo(f"MIGRATED {path}")
        migrated += 1
    mode = "applied" if apply else "dry-run"
    click.echo(
        f"migrate-dialect {mode}: scanned={scanned} "
        f"{'migrated' if apply else 'would_migrate'}={migrated} failed={failed}"
    )


# === BLP-035: validate =====================================================


@main.command("validate")
@click.argument("path", type=click.Path(exists=True))
@click.option("--strict", is_flag=True, help="Fail on warnings too")
def cmd_validate(path: str, strict: bool):
    """Validate a .cortex file: ARQX:artifact + structural + semantic (BLP-035/036/037)."""
    from .formats import read_cortex_artifact
    from .validators import ValidatorFactory

    artifact = read_cortex_artifact(path)
    click.echo(f"File: {path}")
    click.echo(f"Level: {artifact.metadata.level.name} ({artifact.metadata.level.value})")
    click.echo(f"Name:  {artifact.metadata.name}")
    click.echo(f"Usage: {artifact.metadata.usage.value}")
    click.echo(f"Kind:  {artifact.metadata.kind.value}")
    if artifact.warnings:
        click.echo(f"Metadata warnings: {', '.join(artifact.warnings)}")

    result = ValidatorFactory.validate(artifact)
    click.echo(f"\nValidation: {'PASS' if result.is_valid else 'FAIL'}")
    for err in result.errors:
        click.echo(f"  [{err.severity.upper()}] {err.code}: {err.message}")
    for w in result.warnings:
        click.echo(f"  [WARN] {w.code}: {w.message}")

    if not result.is_valid or (strict and (result.errors or result.warnings)):
        sys.exit(1)


# === BLP-038: elevate ======================================================


@main.command("elevate")
@click.option("--source", required=True, help="Source container path")
@click.option("--target", required=True, help="Target container path/section")
@click.option(
    "--type",
    "contract_type",
    required=True,
    help="AXIOM|LIMIT (behavioral), CNST|CLAIM (procedural), KNW (contextual)",
)
@click.option("--lesson-id", required=True, help="Lesson sigil name to elevate")
@click.option(
    "--line", default="behavioral", type=click.Choice(["behavioral", "procedural", "contextual"])
)
@click.option("--agent", default=None, help="Agent name (required for behavioral)")
@click.option("--apply", is_flag=True, help="Apply the elevation (default is dry-run)")
def cmd_elevate(
    source: str,
    target: str,
    contract_type: str,
    lesson_id: str,
    line: str,
    agent: str | None,
    apply: bool,
):
    """Elevate a lesson via the unified motor (BLP-038).

    Default is dry-run. Pass --apply to actually write.
    """
    from .learning import elevate

    try:
        result = elevate(
            source=source,
            target=target,
            contract_type=contract_type,
            lesson_id=lesson_id,
            line=line,
            agent=agent,
            dry_run=not apply,
            apply=apply,
        )
        click.echo(json.dumps(result, indent=2, default=str))
    except Exception as exc:
        click.echo(f"ERROR: {type(exc).__name__}: {exc}", err=True)
        sys.exit(1)


# === BLP-039: identity =====================================================


@main.group("identity")
def cmd_identity_group():
    """Manage agent identities (BLP-039)."""
    pass


@cmd_identity_group.command("resolve")
@click.argument("name")
@click.option("--identities-dir", default=None, help="Override identities directory")
def cmd_identity_resolve(name: str, identities_dir: str | None):
    """Resolve an agent identity by name."""
    from .identity import IdentityManager

    im = IdentityManager(identities_dir=identities_dir) if identities_dir else IdentityManager()
    try:
        ctx = im.bind_to_session(name)
        click.echo(f"Agent: {ctx.agent}")
        click.echo(f"Identity: {ctx.identity.path}")
        click.echo(f"Level: {ctx.identity.metadata.level.name}")
        axm = ctx.contracts_by_type("AXM")
        lim = ctx.contracts_by_type("LIM")
        click.echo(f"AXM contracts: {len(axm)}")
        for c in axm:
            click.echo(f"  - {c.get('name', '?')}: {c.get('body', '')[:80]}")
        click.echo(f"LIM contracts: {len(lim)}")
        for c in lim:
            click.echo(f"  - {c.get('name', '?')}: {c.get('body', '')[:80]}")
    except Exception as exc:
        click.echo(f"ERROR: {type(exc).__name__}: {exc}", err=True)
        sys.exit(1)


@cmd_identity_group.command("elevate")
@click.option("--agent", required=True, help="Agent name (e.g. jarvis)")
@click.option("--lesson-id", required=True, help="Lesson sigil name (e.g. lsn-042)")
@click.option("--type", "contract_type", required=True, type=click.Choice(["AXIOM", "LIMIT"]))
@click.option("--pattern", default="", help="Lesson pattern (becomes AXM/LIM body)")
@click.option("--evidence-ref", default="", help="Optional evidence reference")
@click.option("--identities-dir", default=None, help="Override identities directory")
def cmd_identity_elevate(
    agent: str,
    lesson_id: str,
    contract_type: str,
    pattern: str,
    evidence_ref: str,
    identities_dir: str | None,
):
    """Inject an AXM/LIM into an agent's identity (BLP-039 / BLP-038)."""
    from .identity import IdentityManager

    im = IdentityManager(identities_dir=identities_dir) if identities_dir else IdentityManager()
    try:
        result = im.elevate_to_identity(
            agent=agent,
            lesson_id=lesson_id,
            contract_type=contract_type,
            pattern=pattern,
            evidence_ref=evidence_ref,
        )
        click.echo(json.dumps(result, indent=2))
    except Exception as exc:
        click.echo(f"ERROR: {type(exc).__name__}: {exc}", err=True)
        sys.exit(1)


@cmd_identity_group.command("list")
@click.option("--identities-dir", default=None, help="Override identities directory")
def cmd_identity_list(identities_dir: str | None):
    """List known agent identities."""
    from .identity import IdentityManager

    im = IdentityManager(identities_dir=identities_dir) if identities_dir else IdentityManager()
    for name in im.list_identities():
        click.echo(name)


# === BLP-040: skill ========================================================


@main.group("skill")
def cmd_skill_group():
    """Manage skills with provenance (BLP-040)."""
    pass


@cmd_skill_group.command("import")
@click.argument("name")
@click.option("--source", required=True, help="Upstream source URL/path")
@click.option("--content", default=None, help="Inline content (alternative to --from-file)")
@click.option("--from-file", default=None, help="Read content from file")
@click.option("--upstream-version", default=None, help="Upstream version tag")
@click.option("--arqux-root", default=None, help="Override .arqux/ root path")
def cmd_skill_import(
    name: str,
    source: str,
    content: str | None,
    from_file: str | None,
    upstream_version: str | None,
    arqux_root: str | None,
):
    """Import a third-party skill (BLP-040)."""
    from .skill_store import SkillRepository

    if content is None and from_file:
        content = Path(from_file).read_text(encoding="utf-8")
    if content is None:
        click.echo("ERROR: provide --content or --from-file", err=True)
        sys.exit(1)

    root = Path(arqux_root) if arqux_root else Path.cwd() / ".arqux"
    repo = SkillRepository(root)
    result = repo.import_skill(
        source=source,
        name=name,
        content=content,
        upstream_version=upstream_version,
    )
    click.echo(json.dumps(result, indent=2))


@cmd_skill_group.command("list")
@click.option("--arqux-root", default=None, help="Override .arqux/ root path")
def cmd_skill_list(arqux_root: str | None):
    """List all skills with provenance (BLP-040)."""
    from .skill_store import SkillRepository

    root = Path(arqux_root) if arqux_root else Path.cwd() / ".arqux"
    repo = SkillRepository(root)
    skills = repo.list_all()
    if not skills:
        click.echo("(no skills found)")
        return
    for s in skills:
        click.echo(f"{s['name']:30s}  {s['kind']:10s}  {s['store']:10s}  {s['path']}")


@cmd_skill_group.command("convert")
@click.argument("name")
@click.option("--arqux-root", default=None, help="Override .arqux/ root path")
def cmd_skill_convert(name: str, arqux_root: str | None):
    """Convert an imported skill to CORTEX ultra-dense (original kept in originals/)."""
    from .handlers.skill import convert_skill

    _loop_out(convert_skill(name=name, path=arqux_root))


@cmd_skill_group.command("evolve")
@click.argument("name")
@click.argument("adaptation_id")
@click.option("--apply", is_flag=True, help="Apply the evolution; default is dry-run.")
@click.option("--arqux-root", default=None, help="Override .arqux/ root path")
def cmd_skill_evolve(name: str, adaptation_id: str, apply: bool, arqux_root: str | None):
    """Apply an approved ADA to a skill (dry-run shows the proposed change)."""
    from .handlers.skill import evolve_skill

    _loop_out(evolve_skill(name=name, adaptation_id=adaptation_id, path=arqux_root, apply=apply))


@cmd_skill_group.command("record")
@click.argument("name")
@click.option("--expected", required=True, help="What the skill said to do.")
@click.option("--actual", required=True, help="What was actually done.")
@click.option("--reason", required=True, help="Why the deviation occurred.")
@click.option("--arqux-root", default=None, help="Override .arqux/ root path")
def cmd_skill_record(name: str, expected: str, actual: str, reason: str, arqux_root: str | None):
    """Record a deviation (ADA) when a skill does not match the real context."""
    from .handlers.skill import record_adaptation

    _loop_out(
        record_adaptation(
            name=name, expected=expected, actual=actual, reason=reason, path=arqux_root
        )
    )


@cmd_skill_group.command("resolve")
@click.argument("name")
@click.option("--arqux-root", default=None, help="Override .arqux/ root path")
def cmd_skill_resolve(name: str, arqux_root: str | None):
    """Resolve a skill by priority: Adapted > Original > Native (BLP-040)."""
    from .skill_store import SkillRepository

    root = Path(arqux_root) if arqux_root else Path.cwd() / ".arqux"
    repo = SkillRepository(root)
    try:
        contract = repo.resolve(name)
        click.echo(f"Name:   {contract.declaration.name}")
        click.echo(f"Kind:   {contract.declaration.kind}")
        click.echo(f"Path:   {contract.path}")
        if contract.original_ref:
            click.echo(f"Original: {contract.original_ref}")
        if contract.warnings:
            click.echo(f"Warnings: {', '.join(contract.warnings)}")
    except Exception as exc:
        click.echo(f"ERROR: {type(exc).__name__}: {exc}", err=True)
        sys.exit(1)


# === REQ-005: loop ==========================================================


@main.group("loop")
@click.option(
    "--path",
    "loop_path",
    type=click.Path(exists=True),
    default=".",
    show_default=True,
    help="Project root (defaults to cwd).",
)
@click.pass_context
def cmd_loop(ctx: click.Context, loop_path: str):
    """Autonomous loop lifecycle against the brain §LOOPS registry."""
    ctx.ensure_object(dict)
    ctx.obj["path"] = loop_path


def _loop_out(out: Any) -> None:
    text = out.to_text() if hasattr(out, "to_text") else str(out)
    click.echo(text)
    if "OUT-ERROR" in text:
        sys.exit(1)


@cmd_loop.command("list")
@click.pass_context
def cmd_loop_list(ctx: click.Context):
    """List registered loops (name, state, recurrence, next)."""
    from .handlers import loops as loops_handlers

    _loop_out(loops_handlers.loop_list(path=ctx.obj["path"]))


@cmd_loop.command("register")
@click.argument("name")
@click.option("--phases", default="", help="Comma-separated phase names.")
@click.option(
    "--recurrence",
    default="on_bootstrap",
    show_default=True,
    help="on_bootstrap|every_bootstrap|cooldown:<n>h|on_heartbeat.",
)
@click.option("--max-stall", default="60", show_default=True, help="Stall budget in minutes.")
@click.option("--expected-duration", default="", help="Expected per-phase duration.")
@click.option("--owner", default="", help="Owner agent id.")
@click.option("--session", default="", help="Owning session ref.")
@click.pass_context
def cmd_loop_register(
    ctx: click.Context,
    name: str,
    phases: str,
    recurrence: str,
    max_stall: str,
    expected_duration: str,
    owner: str,
    session: str,
):
    """Register a loop (state armed)."""
    from .handlers import loops as loops_handlers

    phase_list = [p.strip() for p in phases.split(",") if p.strip()]
    _loop_out(
        loops_handlers.loop_register(
            path=ctx.obj["path"],
            name=name,
            phases=phase_list,
            recurrence=recurrence,
            max_stall=max_stall,
            expected_duration=expected_duration,
            owner=owner,
            session=session,
        )
    )


def _loop_transition(ctx: click.Context, fn_name: str, name: str, **kwargs: Any) -> None:
    from .handlers import loops as loops_handlers

    fn = getattr(loops_handlers, fn_name)
    _loop_out(fn(path=ctx.obj["path"], name=name, **kwargs))


@cmd_loop.command("activate")
@click.argument("name")
@click.option("--claimant", default="", help="Claiming execution id.")
@click.pass_context
def cmd_loop_activate(ctx: click.Context, name: str, claimant: str):
    """Arm a registered loop for dispatch (armed|paused|stalled → active)."""
    _loop_transition(ctx, "loop_activate", name, claimant=claimant)


@cmd_loop.command("deactivate")
@click.argument("name")
@click.option("--claimant", default="", help="Claiming execution id.")
@click.pass_context
def cmd_loop_deactivate(ctx: click.Context, name: str, claimant: str):
    """Silence an active loop (→ paused) without removing it."""
    _loop_transition(ctx, "loop_deactivate", name, claimant=claimant)


@cmd_loop.command("advance")
@click.argument("name")
@click.option("--checkpoint", default="", help="Checkpoint note for this phase.")
@click.option("--next", "next_", default="", help="What the next phase should do.")
@click.option("--claimant", default="", help="Claiming execution id.")
@click.pass_context
def cmd_loop_advance(ctx: click.Context, name: str, checkpoint: str, next_: str, claimant: str):
    """Advance the loop to the next phase (index+1, checkpoint persisted)."""
    _loop_transition(
        ctx, "loop_advance", name, checkpoint=checkpoint, next_=next_, claimant=claimant
    )


@cmd_loop.command("complete")
@click.argument("name")
@click.option("--summary", default="", help="Closing summary.")
@click.option("--claimant", default="", help="Claiming execution id.")
@click.pass_context
def cmd_loop_complete(ctx: click.Context, name: str, summary: str, claimant: str):
    """Close an active loop (→ done)."""
    _loop_transition(ctx, "loop_complete", name, summary=summary, claimant=claimant)


@cmd_loop.command("remove")
@click.argument("name")
@click.option("--claimant", default="", help="Claiming execution id.")
@click.pass_context
def cmd_loop_remove(ctx: click.Context, name: str, claimant: str):
    """Tombstone a loop (requires deactivate first if active)."""
    _loop_transition(ctx, "loop_remove", name, claimant=claimant)


@cmd_loop.command("wake")
@click.argument("name")
@click.option("--checkpoint", default="", help="Checkpoint to carry into the wake.")
@click.pass_context
def cmd_loop_wake(ctx: click.Context, name: str, checkpoint: str):
    """Manually queue a WAKE — the next governed call surfaces pending_loop."""
    from .handlers import loops as loops_handlers

    _loop_out(loops_handlers.loop_wake(path=ctx.obj["path"], name=name, checkpoint=checkpoint))


@cmd_loop.command("suggest")
@click.argument("name", required=False)
@click.pass_context
def cmd_loop_suggest(ctx: click.Context, name: str | None):
    """Suggest a recurrence from the observed pattern (read-only)."""
    from .handlers import loops as loops_handlers

    _loop_out(loops_handlers.loop_suggest(path=ctx.obj["path"], name=name or ""))


# === REQ-006: read paths (evidence / task / issue / context) =================


@cmd_evidence.command("show")
@click.argument("event_id")
@click.pass_context
def cmd_evidence_show(ctx: click.Context, event_id: str):
    """Read a single evidence event by ID."""
    from .handlers.evidence import read_evidence

    _loop_out(read_evidence(event_id=event_id, path=ctx.obj["path"]))


@cmd_evidence.command("list")
@click.option("--task", "task_id", default=None, help="Filter by task id.")
@click.option("--cycle", "cycle", default=None, help="Filter by cycle.")
@click.option("--since", default=None, help="ISO timestamp lower bound.")
@click.option("--limit", default=100, show_default=True, type=int)
@click.option("--offset", default=0, show_default=True, type=int)
@click.pass_context
def cmd_evidence_list(
    ctx: click.Context,
    task_id: str | None,
    cycle: str | None,
    since: str | None,
    limit: int,
    offset: int,
):
    """List evidence events (paginated)."""
    from .handlers.evidence import list_evidence

    _loop_out(
        list_evidence(
            path=ctx.obj["path"],
            task_id=task_id,
            cycle=cycle,
            since=since,
            limit=limit,
            offset=offset,
        )
    )


@main.group("task")
@click.option(
    "--path",
    "task_path",
    type=click.Path(exists=True),
    default=".",
    show_default=True,
    help="Project root (defaults to cwd).",
)
@click.pass_context
def cmd_task(ctx: click.Context, task_path: str):
    """Read governed tasks."""
    ctx.ensure_object(dict)
    ctx.obj["path"] = task_path


@cmd_task.command("show")
@click.argument("task_id")
@click.option(
    "--format", "fmt", type=click.Choice(["cortex", "hcortex"]), default="cortex", show_default=True
)
@click.pass_context
def cmd_task_show(ctx: click.Context, task_id: str, fmt: str):
    """Read a task artifact (CORTEX or HCORTEX)."""
    from .handlers.task import read_task

    _loop_out(read_task(task_id=task_id, format=fmt, path=ctx.obj["path"]))


@main.group("issue")
@click.option(
    "--path",
    "issue_path",
    type=click.Path(exists=True),
    default=".",
    show_default=True,
    help="Project root (defaults to cwd).",
)
@click.pass_context
def cmd_issue(ctx: click.Context, issue_path: str):
    """Read tracked issues."""
    ctx.ensure_object(dict)
    ctx.obj["path"] = issue_path


@cmd_issue.command("show")
@click.argument("issue_id")
@click.option(
    "--channel", type=click.Choice(["local", "github"]), default="local", show_default=True
)
@click.pass_context
def cmd_issue_show(ctx: click.Context, issue_id: str, channel: str):
    """Read one issue verbatim (local registry or the GitHub mirror)."""
    from .handlers.issue import read_issue

    _loop_out(read_issue(issue_id=issue_id, channel=channel, path=ctx.obj["path"]))


@main.group("context")
@click.option(
    "--path",
    "ctx_path",
    type=click.Path(exists=True),
    default=".",
    show_default=True,
    help="Workspace root (defaults to cwd).",
)
@click.pass_context
def cmd_context(ctx: click.Context, ctx_path: str):
    """Session context pointer operations."""
    ctx.ensure_object(dict)
    ctx.obj["path"] = ctx_path


@cmd_context.command("get")
@click.pass_context
def cmd_context_get(ctx: click.Context):
    """Read the current session context pointer and header."""
    from .handlers.session_context import context_get

    _loop_out(context_get(path=ctx.obj["path"]))


# === REQ-007: lessons ========================================================


@main.command("lessons")
@click.option(
    "--workspace",
    "scope",
    flag_value="workspace",
    default=False,
    help="List lessons elevated to the meta-brain.",
)
@click.option(
    "--project",
    "scope",
    flag_value="project",
    default=True,
    help="List lessons local to the project (default).",
)
@click.option(
    "--project-filter", default=None, help="Workspace scope: filter lessons by source project."
)
@click.option("--path", default=None, help="Workspace/project root (defaults to cwd).")
def cmd_lessons(scope: str, project_filter: str | None, path: str | None):
    """List learned lessons: --project (brain §LESSONS) or --workspace (meta-brain)."""
    if scope == "workspace":
        from .handlers.workspace import lessons as ws_lessons

        _loop_out(ws_lessons(project=project_filter or "", path=path))
    else:
        from .handlers.project import lessons as pr_lessons

        _loop_out(pr_lessons(path=path))


# === REQ-009: protocol pause / resume =======================================


@main.group("protocol")
def cmd_protocol():
    """Governance session lifecycle (adopt, pause, resume, release)."""


@cmd_protocol.command("pause")
def cmd_protocol_pause():
    """Suspend governance for this session without losing state."""
    from .handlers.protocol import pause

    _loop_out(pause())


@cmd_protocol.command("resume")
def cmd_protocol_resume():
    """Resume governance after a pause."""
    from .handlers.protocol import resume

    _loop_out(resume())


@cmd_protocol.command("adopt")
@click.argument("agent_id")
@click.option("--role", type=click.Choice(["governor", "executor", "auditor"]), required=True)
@click.option("--path", default=None, help="Workspace root (defaults to cwd).")
def cmd_protocol_adopt(agent_id: str, role: str, path: str | None):
    """Onboard an agent with a role."""
    from .handlers.protocol import adopt

    _loop_out(adopt(agent_id=agent_id, role=role, path=path))


@cmd_protocol.command("release")
@click.argument("agent_id")
@click.option("--path", default=None, help="Workspace root (defaults to cwd).")
def cmd_protocol_release(agent_id: str, path: str | None):
    """Fully detach an agent (clean exit, no orphans)."""
    from .handlers.protocol import release

    _loop_out(release(agent_id=agent_id, path=path))


@cmd_protocol.command("unbind")
@click.argument("agent_id")
@click.option("--path", default=None, help="Project root (defaults to cwd).")
def cmd_protocol_unbind(agent_id: str, path: str | None):
    """Release an agent binding from the current project."""
    from .handlers.project import unbind

    _loop_out(unbind(agent_id=agent_id, path=path))


# === REQ-011: corpus query and diagram rendering ============================


@main.group("corpus")
@click.option(
    "--path",
    "corpus_path",
    type=click.Path(exists=True),
    default=".",
    show_default=True,
    help="Root to scan (defaults to cwd).",
)
@click.pass_context
def cmd_corpus(ctx: click.Context, corpus_path: str):
    """Cross-project .cortex corpus queries."""
    ctx.ensure_object(dict)
    ctx.obj["path"] = corpus_path


@cmd_corpus.command("list")
@click.pass_context
def cmd_corpus_list(ctx: click.Context):
    """List .cortex files across the corpus root."""
    from .handlers.cortex_corpus import corpus_list_handler

    _loop_out(corpus_list_handler(path=ctx.obj["path"]))


@cmd_corpus.command("query")
@click.argument("pattern")
@click.pass_context
def cmd_corpus_query(ctx: click.Context, pattern: str):
    """Query corpus .cortex files by path substring/pattern."""
    from .handlers.cortex_corpus import corpus_query_handler

    _loop_out(corpus_query_handler(pattern=pattern, path=ctx.obj["path"]))


# === REQ-013: local handler telemetry =======================================


@main.group("metrics")
@click.option("--path", "metrics_path", default=None, help="Project root for the telemetry dir.")
@click.pass_context
def cmd_metrics(ctx: click.Context, metrics_path: str | None):
    """Local telemetry reports (opt-in via ARQUX_TELEMETRY=1)."""
    ctx.ensure_object(dict)
    ctx.obj["path"] = metrics_path


@cmd_metrics.command("handlers")
@click.option("--limit", default=20, show_default=True, type=int, help="Top handlers to show.")
@click.option(
    "--export", "export_file", default=None, help="Write the full report as JSON to this file."
)
@click.pass_context
def cmd_metrics_handlers(ctx: click.Context, limit: int, export_file: str | None):
    """Top handlers, error counts and latencies from handlers.jsonl."""
    import json as _json

    from .telemetry import report

    data = report(ctx.obj["path"], limit=limit)
    click.echo(_json.dumps(data, ensure_ascii=False, indent=2))
    if export_file:
        Path(export_file).write_text(
            _json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        click.echo(f"exported: {export_file}")


# ---------------------------------------------------------------------------
# vault — governed per-project credential safe (BLP-009)
# ---------------------------------------------------------------------------


def _vault_root(path: str | None):
    from .vault import VaultError, project_root

    try:
        return project_root(path)
    except VaultError as exc:
        raise click.ClickException(str(exc)) from exc


def _vault_call(fn, *args, **kwargs):
    from .vault import VaultError

    try:
        return fn(*args, **kwargs)
    except VaultError as exc:
        raise click.ClickException(str(exc)) from exc


@main.group()
def vault():
    """Governed per-project credential vault (BLP-009)."""


@vault.command("init")
@click.option("--path", default=None, help="Project root.")
@click.option("--reinit-empty", is_flag=True, help="Reset an existing non-empty vault (TTY).")
def vault_init(path: str | None, reinit_empty: bool):
    """Initialize the project vault, master key, index and deny-all policy."""
    import json as _json

    root = _vault_root(path)
    result = _vault_call(_vault_init, root, reinit_empty=reinit_empty)
    click.echo(_json.dumps(result, ensure_ascii=False, indent=2))


@vault.command("migrate")
@click.option("--path", default=None, help="Project root.")
def vault_migrate(path: str | None):
    """Migrate legacy single-value entries to the typed v2 shape (idempotent)."""
    import json as _json

    root = _vault_root(path)
    result = _vault_call(_vault_migrate, root)
    click.echo(_json.dumps(result, ensure_ascii=False, indent=2))


@vault.command("set")
@click.argument("key")
@click.option("--path", default=None, help="Project root.")
@click.option(
    "--kind",
    default=None,
    help="Credential kind (token, user_password, client_secret, private_key, certificate, connection_string, or registered).",
)
@click.option("--stdin", "from_stdin", is_flag=True, help="Read the token value from stdin.")
@click.option(
    "--stdin-json",
    "from_stdin_json",
    is_flag=True,
    help="Read typed fields as a JSON object from stdin (requires --kind).",
)
@click.option("--from-env", "env_var", default=None, help="Read the token value from this env var.")
@click.option("--env-map", "env_maps", multiple=True, help="FIELD=ENV_VAR mapping (repeatable).")
@click.option(
    "--clear-field",
    "clear_fields",
    multiple=True,
    help="Optional field to remove on edit (repeatable).",
)
@click.option("--note", default="", help="Non-secret note.")
@click.option("--tag", "tags", multiple=True, help="Non-secret tag (repeatable).")
@click.option("--rotation-days", default=None, type=int, help="Rotation hint in days.")
@click.option("--expires-at", default="", help="Expiry date YYYY-MM-DD.")
def vault_set(
    key: str,
    path,
    kind,
    from_stdin,
    from_stdin_json,
    env_var,
    env_maps,
    clear_fields,
    note,
    tags,
    rotation_days,
    expires_at,
):
    """Add or update a credential (TTY; values never in argv)."""
    import getpass
    import json as _json
    import os

    from .vault import CREDENTIAL_KINDS

    root = _vault_root(path)
    fields = None
    value = None
    if from_stdin_json:
        if not kind:
            raise click.ClickException("--stdin-json requires --kind")
        try:
            fields = _json.loads(sys.stdin.read() or "{}")
        except ValueError as exc:
            raise click.ClickException(f"invalid JSON fields: {exc}") from exc
        if not isinstance(fields, dict):
            raise click.ClickException("--stdin-json expects a JSON object")
    elif kind not in (None, "token"):
        spec = CREDENTIAL_KINDS.get(kind)
        if spec is None:
            raise click.ClickException(f"unknown kind {kind!r}")
        fields = {}
        for field in spec["required"] + spec["optional"]:
            entered = getpass.getpass(f"{field} for {key}: ")
            if entered or field in spec["required"]:
                fields[field] = entered
    elif env_var:
        value = os.environ.get(env_var, "")
    elif from_stdin:
        value = sys.stdin.read().rstrip("\n")
    else:
        value = getpass.getpass(f"Value for {key}: ")
    env_map = {}
    for item in env_maps:
        field, sep, env_name = item.partition("=")
        if sep and field and env_name:
            env_map[field.strip()] = env_name.strip()
    _vault_call(
        _vault_set,
        root,
        key,
        value,
        kind=kind,
        fields=fields,
        env_map=env_map or None,
        clear_fields=list(clear_fields) or None,
        note=note,
        tags=list(tags),
        rotation_days=rotation_days,
        expires_at=expires_at,
    )
    click.echo(f"secret.set ok name={key} kind={kind or 'preserved/token'}")


@vault.command("list")
@click.option("--path", default=None, help="Project root.")
@click.option("--json", "as_json", is_flag=True, help="Emit JSON.")
def vault_list(path: str | None, as_json: bool):
    """List credential metadata (never values)."""
    import json as _json

    root = _vault_root(path)
    index = _vault_call(_vault_read_index, root)
    if as_json:
        click.echo(_json.dumps(index, ensure_ascii=False, indent=2))
        return
    rows = index.get("entries", [])
    if not rows:
        click.echo("no credentials")
        return
    for row in rows:
        flag = " disabled" if row.get("disabled") else ""
        click.echo(f"{row.get('name')}\t{row.get('updated', '')}{flag}")


@vault.command("get")
@click.argument("key")
@click.option("--path", default=None, help="Project root.")
@click.option("--field", default=None, help="Field to reveal (typed credentials).")
@click.option("--reveal", is_flag=True, help="Reveal the value (human TTY only).")
def vault_get(key: str, path: str | None, field: str | None, reveal: bool):
    """Show metadata, or reveal the value with --reveal (TTY)."""
    import json as _json

    root = _vault_root(path)
    if reveal:
        value = _vault_call(_vault_reveal, root, key, field=field)
        click.echo(value)
        return
    index = _vault_call(_vault_read_index, root)
    row = next((item for item in index.get("entries", []) if item.get("name") == key), None)
    if row is None:
        raise click.ClickException("VAULT_SECRET_NOT_FOUND: credential not found")
    click.echo(_json.dumps(row, ensure_ascii=False, indent=2))


@vault.command("remove")
@click.argument("key")
@click.option("--path", default=None, help="Project root.")
def vault_remove(key: str, path: str | None):
    """Remove a credential (TTY)."""
    root = _vault_root(path)
    _vault_call(_vault_remove, root, key)
    click.echo(f"secret.remove ok name={key}")


@vault.command("rotate")
@click.argument("key")
@click.option("--path", default=None, help="Project root.")
@click.option(
    "--stdin-json",
    "from_stdin_json",
    is_flag=True,
    help="Read secret fields as a JSON object from stdin.",
)
@click.option(
    "--generate/--no-generate", default=True, help="Generate a random token (token kind only)."
)
def vault_rotate(key: str, path: str | None, from_stdin_json: bool, generate: bool):
    """Rotate secret material preserving kind and non-secret fields (TTY)."""
    import getpass
    import json as _json

    from .vault import CREDENTIAL_KINDS

    root = _vault_root(path)
    if from_stdin_json:
        try:
            payload = _json.loads(sys.stdin.read() or "{}")
        except ValueError as exc:
            raise click.ClickException(f"invalid JSON fields: {exc}") from exc
        if not isinstance(payload, dict) or not payload:
            raise click.ClickException(
                "--stdin-json expects a non-empty JSON object of secret fields"
            )
        _vault_call(_vault_rotate, root, key, fields=payload)
        click.echo(f"secret.rotate ok name={key} fields={','.join(sorted(payload))}")
        return
    index = _vault_call(_vault_read_index, root)
    row = next((item for item in index.get("entries", []) if item.get("name") == key), None)
    if row is None:
        raise click.ClickException("VAULT_SECRET_NOT_FOUND: credential not found")
    kind = str(row.get("kind") or "token")
    if kind == "token":
        value = None if generate else getpass.getpass(f"New value for {key}: ")
        _vault_call(_vault_rotate, root, key, value)
        click.echo(f"secret.rotate ok name={key} fields=token")
        return
    spec = CREDENTIAL_KINDS.get(kind, {})
    meta = spec.get("fields") or {}
    secret_fields = [
        field
        for field in list(spec.get("required", ())) + list(spec.get("optional", ()))
        if bool((meta.get(field) or {}).get("secret"))
    ]
    fields = {}
    for field in secret_fields:
        entered = getpass.getpass(f"New {field} for {key}: ")
        if entered:
            fields[field] = entered
    if not fields:
        raise click.ClickException(
            "VAULT_FIELD_MISSING: rotating a typed credential requires at least one new secret value "
            "(use --stdin-json for multi-field bundles)"
        )
    _vault_call(_vault_rotate, root, key, fields=fields)
    click.echo(f"secret.rotate ok name={key} fields={','.join(sorted(fields))}")


@vault.command("import")
@click.argument("source", type=click.Path(exists=True, dir_okay=False))
@click.option("--path", default=None, help="Project root.")
@click.option("--kind", default=None, help="Only 'token' is supported for flat dotenv imports.")
@click.option("--keep-original", is_flag=True, help="Keep the plaintext source.")
@click.option("--overwrite", is_flag=True, help="Overwrite existing entries.")
def vault_import(
    source: str, path: str | None, kind: str | None, keep_original: bool, overwrite: bool
):
    """Import a KEY=VALUE file, encrypt the original and remove plaintext (TTY)."""
    import json as _json

    root = _vault_root(path)
    result = _vault_call(
        _vault_import,
        root,
        Path(source),
        kind=kind,
        keep_original=keep_original,
        overwrite=overwrite,
    )
    click.echo(_json.dumps(result, ensure_ascii=False, indent=2))


@vault.command("exec", context_settings={"ignore_unknown_options": True, "allow_extra_args": True})
@click.option("--path", default=None, help="Project root.")
@click.option("--only", default=None, help="Comma-separated name prefixes.")
@click.option("--keys", default=None, help="Comma-separated exact names.")
@click.option(
    "--bind",
    "bind_specs",
    multiple=True,
    help="Bind spec: NAME or NAME:FIELD=ENV,FIELD2=ENV2 (repeatable).",
)
@click.option("--binding", default=None, help="Named binding profile from bindings.cortex.")
@click.option(
    "--explain",
    is_flag=True,
    help="Show the plan (decision and variable names) without decrypting or executing.",
)
@click.argument("cmd", nargs=-1, type=click.UNPROCESSED)
def vault_exec(
    path: str | None,
    only: str | None,
    keys: str | None,
    bind_specs: tuple[str, ...],
    binding: str | None,
    explain: bool,
    cmd: tuple[str, ...],
):
    """Run a command with selected credentials in its environment."""
    import json as _json

    root = _vault_root(path)
    selection: list[str] = []
    if only or keys:
        selection = _vault_call(_vault_expand, root, only=only, keys=keys)
    if explain:
        from .vault import explain_execution

        plan = _vault_call(
            explain_execution,
            root,
            list(cmd),
            keys=selection or None,
            bind_specs=list(bind_specs) or None,
            binding=binding,
        )
        click.echo(_json.dumps(plan, ensure_ascii=False, indent=2))
        if plan.get("decision") != "allowed":
            raise SystemExit(1)
        return
    code = _vault_call(
        _vault_exec,
        root,
        selection,
        list(cmd),
        bind_specs=list(bind_specs) or None,
        binding=binding,
    )
    raise SystemExit(code)


@vault.command("proxy")
@click.option("--path", default=None, help="Project root.")
@click.option("--bind", "credential", required=True, help="Credential name whose field feeds the token.")
@click.option("--field", default="", help="Field carrying the token (default: token/api_key/secret/... or first).")
@click.option("--allow-host", required=True, help="Upstream host[:port] the proxy forwards to.")
@click.option(
    "--header",
    "header_templates",
    multiple=True,
    help="Header template; {SECRET} marks where the token goes. "
         "Default: 'Authorization: Bearer {SECRET}'. Repeatable.",
)
@click.option("--scheme", type=click.Choice(["http", "https"]), default="https", help="Upstream scheme.")
@click.option("--port", default=0, type=int, help="Local listen port (0 = random).")
def vault_proxy(path, credential, field, allow_host, header_templates, scheme, port):
    """Local secret broker: injects the credential into requests to --allow-host.

    Clients call http://127.0.0.1:<port>/<path>; the token stays inside the
    broker process — never in the client's env or argv.
    """
    root = _vault_root(path)
    code = _vault_call(
        _vault_proxy_run,
        root,
        credential,
        allow_host=allow_host,
        field=field,
        header_templates=list(header_templates) or None,
        scheme=scheme,
        port=port,
    )
    raise SystemExit(code)


@vault.group("binding")
def vault_binding():
    """Declarative credential bindings (metadata only; no values)."""


@vault_binding.command("add")
@click.argument("binding_id")
@click.option("--path", default=None, help="Project root.")
@click.option(
    "--credential",
    "credentials",
    multiple=True,
    required=True,
    help="CREDENTIAL or CREDENTIAL=FIELD:ENV[,FIELD2:ENV2] (repeatable).",
)
def vault_binding_add(binding_id: str, path: str | None, credentials: tuple[str, ...]):
    """Create/replace a binding profile (TTY)."""
    import json as _json

    from .vault import set_binding

    root = _vault_root(path)
    specs = []
    for raw in credentials:
        name, sep, raw_map = raw.partition("=")
        if not sep:
            raise click.ClickException(
                f"binding credential {raw!r} requires CREDENTIAL=FIELD:ENV[,FIELD2:ENV2]"
            )
        field_map = {}
        for item in raw_map.split(","):
            field, colon, env_name = item.partition(":")
            if not colon or not field or not env_name:
                raise click.ClickException(f"invalid field mapping {item!r}; expected FIELD:ENV")
            field_map[field.strip()] = env_name.strip()
        specs.append({"credential": name.strip(), "fields": field_map})
    result = _vault_call(set_binding, root, binding_id, specs, require_tty=True, actor="architect")
    click.echo(_json.dumps(result, ensure_ascii=False, indent=2))


@vault_binding.command("list")
@click.option("--path", default=None, help="Project root.")
def vault_binding_list(path: str | None):
    """List binding profiles (metadata only)."""
    import json as _json

    from .vault import list_bindings

    root = _vault_root(path)
    click.echo(_json.dumps(_vault_call(list_bindings, root), ensure_ascii=False, indent=2))


@vault_binding.command("remove")
@click.argument("binding_id")
@click.option("--path", default=None, help="Project root.")
def vault_binding_remove(binding_id: str, path: str | None):
    """Remove a binding profile (TTY)."""
    import json as _json

    from .vault import remove_binding

    root = _vault_root(path)
    result = _vault_call(remove_binding, root, binding_id, require_tty=True, actor="architect")
    click.echo(_json.dumps(result, ensure_ascii=False, indent=2))


@vault.command("request")
@click.argument("key")
@click.option("--path", default=None, help="Project root.")
@click.option("--reason", default="", help="Why the credential is needed.")
@click.option("--ttl", "ttl_minutes", default=10, type=int, help="TTL in minutes.")
def vault_request(key: str, path: str | None, reason: str, ttl_minutes: int):
    """Create a single-use request for the Architect to fulfill."""
    import json as _json

    root = _vault_root(path)
    payload = _vault_call(_vault_request, root, key, reason=reason, ttl_minutes=ttl_minutes)
    click.echo(_json.dumps(payload, ensure_ascii=False, indent=2))
    click.echo(f"Ask the Architect to run: arqux vault fulfill {payload['id']}")


@vault.command("fulfill")
@click.argument("vrq")
@click.option("--path", default=None, help="Project root.")
def vault_fulfill(vrq: str, path: str | None):
    """Fulfill a pending request (Architect TTY)."""
    root = _vault_root(path)
    result = _vault_call(_vault_fulfill, root, vrq)
    click.echo(f"secret.grant ok name={result['key']} state={result['state']}")


@vault.command("disable")
@click.argument("key")
@click.option("--path", default=None, help="Project root.")
@click.option("--enable", is_flag=True, help="Re-enable the credential.")
def vault_disable(key: str, path: str | None, enable: bool):
    """Kill switch: disable (or re-enable) one credential (TTY)."""
    root = _vault_root(path)
    _vault_call(_vault_disable, root, key, not enable)
    click.echo(f"secret.disable ok name={key} disabled={not enable}")


@vault.command("verify")
@click.option("--path", default=None, help="Project root.")
def vault_verify(path: str | None):
    """Deep verification: key, ciphertext, index, policy, usage and integrity."""
    import json as _json

    root = _vault_root(path)
    result = _vault_call(_vault_verify, root)
    click.echo(_json.dumps(result, ensure_ascii=False, indent=2))
    if not result.get("ok"):
        raise SystemExit(1)


@vault.group("grant")
def vault_grant():
    """Explicit Architect grants (TTY; precedence over allowlists)."""


@vault_grant.command("add")
@click.argument("credential")
@click.option("--path", default=None, help="Project root.")
@click.option("--agent", required=True, help="Agent allowed to use the credential.")
@click.option("--purpose", required=True, help="Why the grant exists.")
@click.option("--ttl-minutes", default=60, type=int, help="Grant lifetime in minutes.")
@click.option("--until", default="", help="Lifetime boundary: 'session_end' ties the grant to a session instead of minutes.")
@click.option("--session", "session_ref", default="", help="SES ref for --until session_end (auto: the single open session of the project or a subproject, or the one matching --execution).")
@click.option("--session-project", "session_project", default="", help="Project owning the session when --session is given (the project or a subproject).")
@click.option("--execution", default="", help="Bind to this execution key (optional).")
@click.option("--binary", default="", help="Binary path/name this grant may use (optional); '*' = open grant (any non-shell binary).")
def vault_grant_add(credential, path, agent, purpose, ttl_minutes, until, session_ref, session_project, execution, binary):
    """Create a grant for one project credential."""
    import json as _json

    root = _vault_root(path)
    result = _vault_call(
        _vault_add_grant,
        root,
        credential,
        agent,
        purpose=purpose,
        ttl_minutes=ttl_minutes,
        execution=execution,
        binary=binary,
        until=until,
        session_ref=session_ref,
        session_project=session_project,
    )
    click.echo(_json.dumps(result, ensure_ascii=False, indent=2))
    if result.get("binary") == "*":
        click.echo(
            "Warning: open grant (binary '*') authorizes any non-shell binary, "
            "including interpreters that can read the injected token. Keep a short TTL "
            "and revoke it when no longer needed; prefer a specific binary or policy allowlist.",
            err=True,
        )


@vault_grant.command("revoke")
@click.argument("grant_id")
@click.option("--path", default=None, help="Project root.")
def vault_grant_revoke(grant_id, path):
    """Revoke one grant by id."""
    import json as _json

    root = _vault_root(path)
    result = _vault_call(_vault_revoke_grant, root, grant_id)
    click.echo(_json.dumps(result, ensure_ascii=False, indent=2))


@vault_grant.command("list")
@click.option("--path", default=None, help="Project root.")
@click.option("--all", "include_revoked", is_flag=True, help="Include revoked/expired grants.")
def vault_grant_list(path, include_revoked):
    """List active grants (metadata only; no values)."""
    import json as _json

    root = _vault_root(path)
    grants = _vault_call(_vault_list_grants, root, include_revoked=include_revoked)
    click.echo(_json.dumps(grants, ensure_ascii=False, indent=2))


@vault.group("policy")
def vault_policy():
    """Policy inspection and governed editing."""


@vault_policy.command("get")
@click.option("--path", default=None, help="Project root.")
def vault_policy_get(path: str | None):
    """Print the policy rules and revision (read-only)."""
    import json as _json

    root = _vault_root(path)
    document = _vault_call(_vault_read_policy_document, root)
    click.echo(_json.dumps(document, ensure_ascii=False, indent=2))


@vault_policy.command("diff")
@click.option("--path", default=None, help="Project root.")
@click.option("--file", "file_path", required=True, help="Candidate policy file to compare.")
def vault_policy_diff(path: str | None, file_path: str):
    """Show a unified diff between the live policy and a candidate file."""
    import difflib

    root = _vault_root(path)
    from .vault import policy_path

    current = policy_path(root).read_text(encoding="utf-8") if policy_path(root).exists() else ""
    candidate = Path(file_path).read_text(encoding="utf-8")
    diff = difflib.unified_diff(
        current.splitlines(), candidate.splitlines(), fromfile="live", tofile=file_path, lineterm=""
    )
    click.echo("\n".join(diff))


@vault_policy.command("edit")
@click.option("--path", default=None, help="Project root.")
@click.option("--file", "file_path", default=None, help="New policy content (else stdin).")
@click.option("--expected-revision", default="", help="Reject if the live policy changed.")
def vault_policy_edit(path: str | None, file_path: str | None, expected_revision: str):
    """Validate and write a new policy (TTY; optimistic concurrency)."""
    import json as _json

    root = _vault_root(path)
    content = Path(file_path).read_text(encoding="utf-8") if file_path else sys.stdin.read()
    result = _vault_call(_vault_update_policy, root, content, expected_revision=expected_revision)
    click.echo(_json.dumps(result, ensure_ascii=False, indent=2))


@vault_policy.command("check")
@click.option("--path", default=None, help="Project root.")
@click.option("--explain", is_flag=True, help="Simulate one decision and show per-rule reasons.")
@click.option("--agent", default=None, help="Actor to evaluate (defaults to ARQUX_AGENT_ID).")
@click.option("--key", default=None, help="Credential name to evaluate.")
@click.option("--action", default="exec", show_default=True, help="exec, request or reveal.")
@click.option("--binary", default=None, help="Binary for an exec decision.")
def vault_policy_check(
    path: str | None,
    explain: bool,
    agent: str | None,
    key: str | None,
    action: str,
    binary: str | None,
):
    """Validate the vault policy and report the number of active rules."""
    root = _vault_root(path)
    rules = _vault_call(_vault_load_policy, root)
    if not explain:
        click.echo(f"vault.policy ok rules={len(rules)}")
        return
    import os

    from .vault import explain_authorization

    actor = (agent or os.environ.get("ARQUX_AGENT_ID", "")).strip()
    if not actor:
        click.echo("error: --agent or ARQUX_AGENT_ID is required with --explain", err=True)
        raise SystemExit(2)
    result = _vault_call(explain_authorization, root, actor, key, action, binary=binary)
    click.echo(
        json.dumps(
            {
                "project": root.name,
                "actor": actor,
                "action": action,
                "key": key,
                "binary": binary,
                "rules": rules,
                **result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if result.get("decision") != "allow":
        raise SystemExit(1)


@vault_policy.command("add")
@click.option("--path", default=None, help="Project root.")
@click.option("--name", required=True, help="Rule name [A-Za-z0-9_.-]+.")
@click.option("--agent", required=True, help="Agent id, or * for any agent.")
@click.option("--project", default=None, help="Project name; defaults to this project.")
@click.option("--allow", required=True, help="Comma-separated actions: exec,request,reveal,...")
@click.option("--keys", default="", help="Comma-separated key names or prefixes.")
@click.option("--binaries", default="", help="Comma-separated absolute binaries for exec.")
@click.option(
    "--max-per-day", default=0, type=int, show_default=True, help="Daily quota (0 = none)."
)
@click.option("--expires-at", default="", help="Rule expiry YYYY-MM-DD.")
@click.option("--human-only", is_flag=True, help="Allow reveal only for a human TTY.")
@click.option("--read-metadata", is_flag=True, help="Allow read_metadata for this actor.")
def vault_policy_add(
    path: str | None,
    name: str,
    agent: str,
    project: str | None,
    allow: str,
    keys: str,
    binaries: str,
    max_per_day: int,
    expires_at: str,
    human_only: bool,
    read_metadata: bool,
):
    """Add or replace one policy rule (Architect TTY only)."""
    root = _vault_root(path)
    result = _vault_call(
        _vault_add_policy_rule,
        root,
        name=name,
        agent=agent,
        project=project,
        allow=allow,
        keys=keys,
        binaries=binaries,
        max_per_day=max_per_day,
        expires_at=expires_at,
        human_only=human_only,
        read_metadata=read_metadata,
    )
    click.echo(f"vault.policy rule={result['name']} ok rules={result['rules']}")


def _vault_init(*args, **kwargs):
    from .vault import init_vault

    return init_vault(*args, **kwargs)


def _vault_migrate(*args, **kwargs):
    from .vault import migrate_vault

    return migrate_vault(*args, **kwargs)


def _vault_add_grant(*args, **kwargs):
    from .vault import add_grant

    return add_grant(*args, **kwargs)


def _vault_revoke_grant(*args, **kwargs):
    from .vault import revoke_grant

    return revoke_grant(*args, **kwargs)


def _vault_list_grants(*args, **kwargs):
    from .vault import list_grants

    return list_grants(*args, **kwargs)


def _vault_update_policy(*args, **kwargs):
    from .vault import update_policy

    return update_policy(*args, **kwargs)


def _vault_read_policy_document(*args, **kwargs):
    from .vault import read_policy_document

    return read_policy_document(*args, **kwargs)


def _vault_add_policy_rule(*args, **kwargs):
    from .vault import add_policy_rule

    return add_policy_rule(*args, **kwargs)


def _vault_set(*args, **kwargs):
    from .vault import set_secret

    return set_secret(*args, **kwargs)


def _vault_remove(*args, **kwargs):
    from .vault import remove_secret

    return remove_secret(*args, **kwargs)


def _vault_rotate(*args, **kwargs):
    from .vault import rotate_secret

    return rotate_secret(*args, **kwargs)


def _vault_reveal(*args, **kwargs):
    from .vault import reveal_secret

    return reveal_secret(*args, **kwargs)


def _vault_read_index(*args, **kwargs):
    from .vault import read_index

    return read_index(*args, **kwargs)


def _vault_import(*args, **kwargs):
    from .vault import import_dotenv

    return import_dotenv(*args, **kwargs)


def _vault_expand(*args, **kwargs):
    from .vault import expand_key_selection

    return expand_key_selection(*args, **kwargs)


def _vault_exec(*args, **kwargs):
    from .vault import exec_with_secrets

    return exec_with_secrets(*args, **kwargs)


def _vault_proxy_run(*args, **kwargs):
    from .vault import run_secret_proxy

    return run_secret_proxy(*args, **kwargs)


def _vault_request(*args, **kwargs):
    from .vault import request_secret

    return request_secret(*args, **kwargs)


def _vault_fulfill(*args, **kwargs):
    from .vault import fulfill_request

    return fulfill_request(*args, **kwargs)


def _vault_disable(*args, **kwargs):
    from .vault import disable_secret

    return disable_secret(*args, **kwargs)


def _vault_verify(*args, **kwargs):
    from .vault import verify_vault

    return verify_vault(*args, **kwargs)


def _vault_load_policy(*args, **kwargs):
    from .vault import load_policy

    return load_policy(*args, **kwargs)
