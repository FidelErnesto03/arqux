#!/usr/bin/env python3
"""Deterministic ROOM harness stub for the live pilot (BLP-025).

Contract mirror of ``arqux room-worker``'s harness invocation
(room_worker.py:291-300): reads one JSON payload from stdin (identity,
room_id, session_ref, run_id, rules, cursor, messages window, trigger),
prints a deterministic text answer to stdout, exit 0.

Side channel for verification: when ARQUX_PILOT_MARKER is set, writes a JSON
dump of the child env (identity/role/execution key/envelope refs) so tests can
assert the isolated environment the host gave the real worker.
"""

from __future__ import annotations

import json
import os
import sys

_ENV_KEYS = (
    "ARQUX_AGENT_ID",
    "ARQUX_AGENT_ROLE",
    "ARQUX_EXECUTION_KEY",
    "ARQUX_ROOM_REF",
    "ARQUX_IDENTITY",
    "ARQUX_RUN_ID",
    "ARQUX_SESSION_REF",
    "ARQUX_CURSOR",
    "ARQUX_PROJECT_ROOT",
    "ARQUX_ENVELOPE_PATH",
    "ARQUX_ENVELOPE_SHA256",
)


def main() -> int:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except ValueError:
        print("harness stub: invalid stdin JSON", file=sys.stderr)
        return 2

    marker = os.environ.get("ARQUX_PILOT_MARKER", "")
    if marker:
        env_dump = {k: os.environ.get(k, "") for k in _ENV_KEYS}
        env_dump["payload_keys"] = sorted(payload.keys())
        try:
            with open(marker, "w", encoding="utf-8") as handle:
                json.dump(env_dump, handle)
        except OSError as exc:
            print(f"harness stub: marker write failed: {exc}", file=sys.stderr)
            return 3

    trigger = payload.get("trigger") or {}
    seq = int(trigger.get("seq") or 0)
    identity = str(payload.get("identity") or "?")
    body = str(trigger.get("body") or "").strip().replace("\n", " ")[:120]
    print(f"ack {seq} from {identity}: {body}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
