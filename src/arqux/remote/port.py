"""Typed IPC-1 port and stdio transport (CYCLE-23 / BLP-001 / ADR-005).

``ReadPort`` owns one bound remote execution:

    describe -> connect -> bind -> {context | task}* -> close

Every call re-validates the authoritative execution key — a key change
without a new link is a ``BINDING_CONFLICT``, never a silent handover.
Only ``Fault`` crosses the boundary: transport loss, closed executions and
malformed replies all surface as controlled codes.

``StdioTransport`` is the typed exchange against a Connector subprocess:
one request in flight, UTF-8 JSONL, requests <= 64 KiB, replies <= 256 KiB,
10 s reply window, duplicate keys refused. It carries no credential logic —
spawning the verified binary is the caller's job (``remote.cli``).
"""

from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import threading
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from .. import config as runtime_config
from ..cortex_out import CortexOUT
from ..execution import authoritative_execution_key
from .catalog import (
    API_VERSION,
    FATAL_CODES,
    IPC_VERSION,
    MATRIX_REQUIRED,
    READ,
    TRUST_LEVELS,
    effective_operations,
    valid_request,
)
from .target import Destination, identifier
from .views import Fault, remote_error, remote_work, require, trace_of, validator


def _unique(pairs: list) -> dict:
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("duplicate keys")
    return out


class ReadPort:
    """One bound remote read execution over an injected typed exchange."""

    def __init__(
        self,
        target: Destination,
        exchange: Callable[[dict], dict],
    ) -> None:
        self._target = target
        self._exchange = exchange
        self._key = authoritative_execution_key()
        require(self._key, "SESSION_BINDING_REQUIRED")
        require(all(identifier(v) for v in vars(target).values()), "INVALID_DESTINATION")
        self._closed = True
        desc = self._ask("describe")
        require(
            set(desc) == {"protocol", "profile", "trust"}
            and type(desc["protocol"]) is int
            and desc["protocol"] == IPC_VERSION
            and desc["profile"] == target.server
            and desc["trust"] in TRUST_LEVELS,
            "PROTOCOL_INCOMPATIBLE",
        )
        hello = self._ask("connect", "Info")
        require(
            hello["server"] == target.server and API_VERSION in hello["versions"],
            "PROTOCOL_INCOMPATIBLE",
        )
        bound = self._ask(
            "bind", "Binding", space=target.space, project=target.project, agent=target.agent
        )
        require(
            all(bound[k] == getattr(target, k) for k in ("space", "project", "agent", "person")),
            "BINDING_CONFLICT",
        )
        require(bound["matrix"] == MATRIX_REQUIRED, "PROTOCOL_INCOMPATIBLE")
        self._policy = bound["policy"]
        self._execution = bound["execution"]
        self.capabilities = effective_operations(bound["capabilities"])
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed

    def _ask(self, op: str, model: str | None = None, **args: Any) -> dict:
        require(authoritative_execution_key() == self._key, "BINDING_CONFLICT")
        try:
            msg = self._exchange(dict(op=op, **args))
        except (OSError, ValueError, EOFError, RecursionError):
            self._closed = True
            raise Fault("TRANSPORT_UNKNOWN") from None
        require(type(msg) is dict)
        if "error" in msg:
            code = msg["error"]
            require(
                set(msg) <= {"error", "status", "trace"}
                and isinstance(code, str)
                and re.fullmatch(r"[A-Z_]{1,64}", code)
            )
            if code in FATAL_CODES:
                self._closed = True
            raise Fault(code, trace_of(msg.get("trace")))
        require(set(msg) == {"result"} and type(msg["result"]) is dict)
        obj = msg["result"]
        if model:
            require(validator(model).is_valid(obj))
        return obj

    def read(self, op: str, params: Mapping[str, Any]) -> CortexOUT:
        try:
            require(not self._closed, "EXECUTION_CLOSED")
            require(
                isinstance(op, str) and op in READ and READ[op] in self.capabilities,
                "CAPABILITY_UNAVAILABLE",
            )
            fields = set() if op == "context" else {"cycle", "blueprint", "task"}
            require(
                type(params) is dict
                and set(params) == fields
                and all(identifier(v) for v in params.values()),
                "INVALID_ARGUMENT",
            )
            result = self._ask(op, op.title(), **params)
            if op == "context":
                require(result["policy"] == self._policy, "BINDING_CONFLICT")
            require(all(result[k] == v for k, v in params.items()), "BINDING_CONFLICT")
            return remote_work(
                server=self._target.server,
                space=self._target.space,
                project=self._target.project,
                view=op,
                payload=result,
            )
        except Fault as exc:
            if exc.args[0] in ("INVALID_REMOTE_RESPONSE", "BINDING_CONFLICT"):
                self._closed = True
            return remote_error(exc.args[0], exc.args[1] if len(exc.args) > 1 else None)

    def close(self) -> CortexOUT:
        """Ask the remote close, then expire the local association.

        A peer that does not answer leaves the close *pending* — the link
        expires server-side — but never blocks the caller.
        """
        if self._closed:
            return remote_error("EXECUTION_CLOSED")
        self._closed = True
        try:
            closed = self._ask("close", "Closed")
            require(closed["execution"] == self._execution, "BINDING_CONFLICT")
            return remote_work(
                server=self._target.server,
                space=self._target.space,
                project=self._target.project,
                view="close",
                payload=closed,
            )
        except Fault as exc:
            return remote_error(exc.args[0], exc.args[1] if len(exc.args) > 1 else None)


class StdioTransport:
    """IPC-1 JSONL exchange against a spawned Connector subprocess.

    One request in flight (the port itself serialises), replies collected on
    a daemon reader so a wedged child cannot deadlock the caller.
    """

    def __init__(
        self,
        argv: Sequence[str],
        *,
        cwd: str | None = None,
        env: Mapping[str, str] | None = None,
        timeout: float | None = None,
    ) -> None:
        child_env = dict(os.environ) if env is None else dict(env)
        child_env["PYTHONUTF8"] = "1"
        self._timeout = (
            float(timeout)
            if timeout is not None
            else float(runtime_config.get("remote.reply_timeout_s", path=cwd))
        )
        self._request_limit = int(runtime_config.get("remote.request_limit", path=cwd))
        self._reply_limit = int(runtime_config.get("remote.reply_limit", path=cwd))
        self._proc = subprocess.Popen(
            list(argv),
            cwd=cwd,
            env=child_env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self._stdin = self._proc.stdin
        self._stdout = self._proc.stdout
        if self._stdin is None or self._stdout is None:
            raise Fault("TRANSPORT_UNKNOWN")
        self._inbox: queue.Queue = queue.Queue(maxsize=3)
        self._reader = threading.Thread(target=self._collect, daemon=True)
        self._reader.start()

    def _collect(self) -> None:
        for line in iter(lambda: self._stdout.readline(self._reply_limit + 1), b""):
            self._inbox.put_nowait(line)
        self._inbox.put_nowait(None)

    def exchange(self, message: dict) -> dict:
        """Send one validated request and return the decoded reply."""
        if not valid_request(message):
            raise Fault("INVALID_ARGUMENT")
        line = json.dumps(message, ensure_ascii=False).encode() + b"\n"
        if len(line) > self._request_limit:
            raise Fault("INVALID_ARGUMENT")
        self._stdin.write(line)
        self._stdin.flush()
        try:
            reply = self._inbox.get(timeout=self._timeout)
        except queue.Empty:
            raise TimeoutError() from None
        if not reply or len(reply) > self._reply_limit or not reply.endswith(b"\n"):
            raise EOFError()
        return json.loads(reply, object_pairs_hook=_unique)

    def close(self) -> None:
        """Terminate the child and drain the reader; never raises."""
        try:
            if self._stdin:
                self._stdin.close()
        except OSError:
            pass
        try:
            self._proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            self._proc.wait()
        self._reader.join(timeout=1)
