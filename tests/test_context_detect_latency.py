"""BLP-011: contrato y presupuesto de latencia de context.detect."""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

from arqux.constants import ROLE_AUDITOR, ROLE_GOVERNOR
from arqux.handlers.context import detect_handler
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext, _context_fields_from_pointer


def _env(tmp_path: Path):
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    init_project(name="proj", path=str(proj), ctx=gov)
    return ws, proj, gov


def _p95(values: list[float]) -> float:
    ordered = sorted(values)
    idx = max(0, int(round(0.95 * (len(ordered) - 1))))
    return ordered[idx]


def test_context_detect_contract_and_local_latency_budget(tmp_path: Path):
    ws, proj, _ = _env(tmp_path)
    ctx = PermissionContext(agent_id="test", role=ROLE_GOVERNOR)

    t0 = time.perf_counter()
    cold = detect_handler(path=str(proj), ctx=ctx)
    cold_s = time.perf_counter() - t0
    assert cold.profile == "OUT-WORK"
    assert cold.fields["found"] is True
    assert cold.fields["kind"] == "project"
    assert cold.fields["path"].endswith(".arqux")
    assert cold.fields["start"] == str(proj.resolve())
    assert cold_s <= 2.0, f"cold context.detect too slow: {cold_s:.3f}s"

    samples = []
    for _ in range(12):
        t = time.perf_counter()
        out = detect_handler(path=str(proj), ctx=ctx)
        samples.append(time.perf_counter() - t)
        assert out.fields["found"] is True
    assert _p95(samples) <= 0.5, f"warm p95 too high: {_p95(samples):.3f}s"


def test_wrapper_context_detect_warm_p95_under_budget(tmp_path: Path, monkeypatch):
    from arqux.server import _wrap_handler

    ws, proj, _ = _env(tmp_path)
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "governor")
    wrapped = _wrap_handler("context.detect", detect_handler)

    samples = []
    for _ in range(8):
        t = time.perf_counter()
        result = asyncio.run(wrapped(path=str(proj)))
        samples.append(time.perf_counter() - t)
        assert "OUT-WORK" in result, result
    assert _p95(samples) <= 0.5, (
        f"wrapper warm p95 too high: {_p95(samples):.3f}s"
    )


def test_context_cache_invalidates_on_state_change(tmp_path: Path):
    ws, proj, gov = _env(tmp_path)
    (ws / ".arqux" / "identities").mkdir(parents=True, exist_ok=True)
    for name, display in (("alfred", "Alfred"), ("heimdall", "Heimdall")):
        (ws / ".arqux" / "identities" / f"{name}.cortex").write_text(
            f'$0\n\n$1: IDENTITY\n\nIDN:{name}{{name:"{display}", status:"current"}}\n',
            encoding="utf-8",
        )
    alf = PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR)
    assert context_set(
        project="proj", scope="CYCLE-01", blp="BLP-011", intent="new",
        path=str(ws), ctx=alf,
    ).profile == "OUT-WORK"
    first = _context_fields_from_pointer(proj)
    assert str(first.get("agent", "")).casefold() == "alfred"

    heim = PermissionContext(agent_id="heimdall", role=ROLE_AUDITOR)
    assert context_set(
        project="proj", scope="CYCLE-01", blp="BLP-011", intent="new",
        path=str(ws), ctx=heim,
    ).profile == "OUT-WORK"
    second = _context_fields_from_pointer(proj)
    assert str(second.get("agent", "")).casefold() == "heimdall"
