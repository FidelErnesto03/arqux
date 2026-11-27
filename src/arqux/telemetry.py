"""Local opt-in handler telemetry (REQ-013, issue 2026-11-22-req-013).

When ``ARQUX_TELEMETRY=1``, every MCP handler call appends one JSON line to
``<telemetry-dir>/handlers.jsonl``:

    {"ts": ..., "handler": ..., "duration_ms": ..., "status": ...,
     "agent_id": ..., "role": ...}

NO arguments, NO payloads, NO prompt content — only the fact that a
handler ran, how long it took and whether it succeeded. Disabled by
default: telemetry on/off never changes handler behavior. The directory
defaults to ``<cwd>/.arqux/telemetry`` (override with
``ARQUX_TELEMETRY_DIR``); ``handlers.jsonl`` rotates to ``.1`` when it
exceeds ``ARQUX_TELEMETRY_MAX_BYTES`` (default 5 MiB).
"""

from __future__ import annotations

import contextlib
import json
import math
import os
import time
from collections import Counter
from pathlib import Path
from typing import Any

ENV_ENABLED = "ARQUX_TELEMETRY"
ENV_DIR = "ARQUX_TELEMETRY_DIR"
ENV_MAX_BYTES = "ARQUX_TELEMETRY_MAX_BYTES"

DEFAULT_MAX_BYTES = 5 * 1024 * 1024
RECORD_FIELDS = ("ts", "handler", "duration_ms", "status", "agent_id", "role")


def enabled() -> bool:
    """True when telemetry is explicitly opted in (env toggle only)."""
    return os.environ.get(ENV_ENABLED) == "1"


def telemetry_dir(root: str | Path | None = None) -> Path:
    override = os.environ.get(ENV_DIR)
    if override:
        return Path(override)
    base = Path(root) if root else Path.cwd()
    return base / ".arqux" / "telemetry"


def _max_bytes() -> int:
    with contextlib.suppress(TypeError, ValueError):
        return int(os.environ.get(ENV_MAX_BYTES, ""))
    return DEFAULT_MAX_BYTES


def record(
    handler: str,
    duration_ms: float,
    status: str,
    agent_id: str = "",
    role: str = "",
    root: str | Path | None = None,
) -> None:
    """Append one telemetry line. Best-effort: never raises, never blocks."""
    if not enabled():
        return
    try:
        directory = telemetry_dir(root)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "handlers.jsonl"
        if path.exists() and path.stat().st_size > _max_bytes():
            with contextlib.suppress(OSError):
                os.replace(path, path.with_suffix(".jsonl.1"))
        entry = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "handler": handler,
            "duration_ms": round(float(duration_ms), 3),
            "status": status,
            "agent_id": agent_id,
            "role": role,
        }
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001 — telemetry must never break a call
        pass


def load_events(root: str | Path | None = None) -> list[dict[str, Any]]:
    """Read every telemetry event (rotated file included)."""
    directory = telemetry_dir(root)
    events: list[dict[str, Any]] = []
    for path in (directory / "handlers.jsonl.1", directory / "handlers.jsonl"):
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            with contextlib.suppress(json.JSONDecodeError):
                events.append(json.loads(line))
    return events


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, math.ceil(pct / 100 * len(ordered)) - 1)
    return ordered[idx]


def report(
    root: str | Path | None = None,
    *,
    limit: int = 20,
) -> dict[str, Any]:
    """Aggregate the telemetry record: top handlers, errors, latencies."""
    events = load_events(root)
    calls = Counter(str(e.get("handler", "")) for e in events)
    errors = Counter(
        str(e.get("handler", "")) for e in events
        if str(e.get("status", "")) != "ok"
    )
    latencies: dict[str, list[float]] = {}
    for e in events:
        latencies.setdefault(str(e.get("handler", "")), []).append(
            float(e.get("duration_ms", 0) or 0)
        )
    top = [
        {
            "handler": handler,
            "calls": calls[handler],
            "errors": errors.get(handler, 0),
            "avg_ms": round(sum(latencies[handler]) / len(latencies[handler]), 3),
            "p95_ms": _percentile(latencies[handler], 95),
        }
        for handler, _ in calls.most_common(limit)
    ]
    return {
        "total_calls": len(events),
        "distinct_handlers": len(calls),
        "total_errors": sum(errors.values()),
        "top": top,
    }
