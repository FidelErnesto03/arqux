"""BLP-023 — user.record end-to-end through a real isolated MCP stdio transport.

Mirrors tests/test_behavior_review.py: preview → elicitation → locked
commit, plus namespace isolation between ``user-*`` and ``behavior-*``.
"""

import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client

from arqux.handlers.project import init_project
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext

BASE = {
    "user": "vatrox",
    "name": "tone",
    "lesson": "The Architect prefers terse Spanish answers.",
    "cause": "Observed preference",
    "when": "Any reply",
    "exception": "When detail is requested",
    "agent_id": "alfred",
    "review": True,
}


@pytest.fixture
def ws(tmp_path):
    ctx = PermissionContext(agent_id="alfred", role="governor")
    assert init_workspace(path=str(tmp_path), ctx=ctx).profile == "OUT-MIN"
    return tmp_path


def target(root, user="vatrox"):
    return root / ".arqux" / "users" / (user + ".cortex")


@asynccontextmanager
async def host(root, actor="alfred", decisions=None, strict=False):
    env = {
        "HOME": str(root),
        "ARQUX_AGENT_ID": actor,
        "ARQUX_UI_AUTOSTART": "0",
        "ARQUX_AGENT_ROLE": {"alfred": "governor", "jarvis": "executor"}.get(actor, "auditor"),
        "ARQUX_STRICT_SECURITY": "1" if strict else "0",
        "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")
        if not os.getenv("TEST_WHEEL")
        else "",
    }
    cfg = StdioServerParameters(
        command=sys.executable, args=["-m", "arqux.server"], cwd=str(root), env=env
    )
    prompts = []

    async def ask(ctx, params):
        prompts.append(params.message)
        decision = decisions.pop(0)
        if callable(decision):
            decision = decision()
        if isinstance(decision, dict):
            return types.ElicitResult(action="accept", content=decision)
        if decision in ("decline", "cancel"):
            return types.ElicitResult(action=decision)
        return types.ElicitResult(action="accept", content={"approve": decision})

    async with (
        stdio_client(cfg) as streams,
        ClientSession(*streams, elicitation_callback=ask if decisions is not None else None) as cli,
    ):
        await cli.initialize()

        async def call(tool="user.record", **kwargs):
            args = {"path": str(root), **kwargs}
            result = await cli.call_tool(tool.replace(".", "_"), args)
            return result.content[0].text

        yield call, prompts


async def test_add_commit_and_receipt(ws):
    async with host(ws, decisions=[True]) as (call, prompts):
        out = await call(**BASE)
        assert "written" in out.lower() or "verified" in out.lower()
        content = target(ws).read_text()
        assert "SKL:behavior_tone{" in content
        assert 'usage:"user-profile"' in content
        # Proposal shown to the human before approval.
        assert prompts and "user:vatrox" in prompts[0]
        # Audit receipt carries proposer agent + subject separately.
        receipts = list((ws / ".arqux" / "user-audit").glob("*.json"))
        assert len(receipts) == 1
        row = json.loads(receipts[0].read_text())
        assert row["agent"] == "alfred" and row["subject"] == "vatrox"
        assert row["state"] == "applied"


async def test_declined_writes_nothing(ws):
    async with host(ws, decisions=[False]) as (call, _):
        out = await call(**BASE)
        assert "REVIEW_DECLINED" in out or "No change" in out
        assert not target(ws).exists()


async def test_unavailable_review_is_non_writing(ws):
    async with host(ws, decisions=None) as (call, _):
        out = await call(**BASE)
        assert "HUMAN_REVIEW_UNAVAILABLE" in out or "unavailable" in out.lower()
        assert not target(ws).exists()


async def test_user_pending_namespace_isolated(ws):
    args = dict(BASE, action="defer", retain_days=5,
                lesson="Tentative read: user dislikes long prose")
    async with host(ws, decisions=[True]) as (call, _):
        await call(**args)
    pending_dir = ws / ".arqux" / "user-pending"
    assert pending_dir.is_dir()
    notes = list(pending_dir.glob("vatrox.*.json"))
    assert len(notes) == 1
    # The identity namespace stays untouched.
    assert not (ws / ".arqux" / "behavior-pending").exists() or not list(
        (ws / ".arqux" / "behavior-pending").glob("vatrox.*.json")
    )


async def test_replace_and_retire_flow(ws):
    async with host(ws, decisions=[True, True]) as (call, prompts):
        await call(**BASE)
        # Replace needs the current event — read it via user.get.
        got = await call(tool="user.get", user="vatrox")
        assert "behavior_tone" in got
        import re

        event = re.search(r'event:"([0-9a-f]+)"', got).group(1)
        out = await call(
            **dict(
                BASE,
                action="replace",
                revision=event,
                lesson="The Architect prefers structured Spanish answers.",
            )
        )
        assert "written" in out.lower() or "verified" in out.lower()
        content = target(ws).read_text()
        assert "structured Spanish" in content
        assert "terse Spanish" not in content


async def test_batch_changes_one_review(ws):
    batch = dict(BASE, changes=[
        {"action": "add", "name": "format", "lesson": "Prefer markdown tables.",
         "cause": "Observed", "when": "Comparisons", "exception": "Prose requests"},
        {"action": "add", "name": "language", "lesson": "Respond in Spanish.",
         "cause": "Observed", "when": "Any reply", "exception": "Other languages"},
    ])
    async with host(ws, decisions=[True]) as (call, prompts):
        out = await call(**batch)
        assert "verified" in out.lower() or "written" in out.lower()
        content = target(ws).read_text()
        for name in ("tone", "format", "language"):
            assert f"SKL:behavior_{name}" in content
        # One human decision covered the whole batch.
        assert len(prompts) == 1


async def test_project_context_still_works(ws):
    project = ws / "demo"
    ctx = PermissionContext(agent_id="alfred", role="governor")
    assert init_project(path=str(project), name="demo", ctx=ctx).profile in ("OUT-MIN", "OUT-WORK")
    async with host(project, decisions=[True]) as (call, _):
        out = await call(**BASE)
        assert "verified" in out.lower() or "written" in out.lower()
    # Profile stays workspace-level even when invoked from a project.
    assert target(ws).exists()
    assert not (project / ".arqux" / "users").exists()
