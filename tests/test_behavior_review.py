"""1.4.0 — reviewed agent guidance through a real isolated MCP stdio transport."""

import json
import os
import re
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client

import arqux.config as runtime_config
from arqux.cortex.atomic import AtomicWriteError, atomic_write_text
from arqux.handlers.identity import behavior
from arqux.handlers.project import init_project
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext
from arqux.security import verify_cortex

BASE = {
    "destination": "identity",
    "name": "celebrations",
    "lesson": 'Acknowledge a "celebration" before reporting tasks.',
    "cause": "New Year greeting",
    "when": "A shared milestone",
    "exception": "Handle urgent incidents first.",
    "review": True,
}


@pytest.fixture
def ws(tmp_path):
    ctx = PermissionContext(agent_id="alfred", role="governor")
    assert init_workspace(path=str(tmp_path), ctx=ctx).profile == "OUT-MIN"
    return tmp_path


def target(root, agent="alfred"):
    return root / ".arqux" / "identities" / (agent + ".cortex")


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

        async def call(tool="identity.record", **kwargs):
            args = {"path": str(root), **kwargs}
            result = await cli.call_tool(tool.replace(".", "_"), args)
            return result.content[0].text

        yield call, prompts


async def test_reversible(ws):
    original = target(ws).read_text()
    data = {**BASE, "agent_id": "alfred"}
    async with host(ws, decisions=[False, "decline", "cancel", True, True, True]) as (
        call,
        prompts,
    ):
        assert "written=false" in await call(**{**data, "review": False})
        assert not prompts
        for _ in range(3):
            out = await call(**data)
            assert "REVIEW_DECLINED" in out, out
            assert target(ws).read_text() == original
        assert not (ws / ".arqux" / "behavior-audit").exists()
        out = await call(**data)
        assert "written=true" in out, out
        event = re.search(r"event=([0-9a-f]+)", out)[1]
        assert BASE["lesson"] in prompts[-1] and BASE["exception"] in prompts[-1]
        assert verify_cortex(target(ws))
        assert "ALREADY_CURRENT" in await call(**data)
        assert "NAME_CONFLICT" in await call(**{**data, "lesson": "Other"})
        assert "STALE_REVISION" in await call(**data, action="replace", revision="old")
        assert len(prompts) == 4
        assert "guidance_total=1" in await call("identity.get", agent_id="alfred")
        assert "celebrations" in await call("session.bootstrap")
        revised = {**data, "lesson": "Ask if it is time to resume work."}
        out = await call(**revised, action="replace", revision=event)
        assert "written=true" in out, out
        rev = re.search(r"event=([0-9a-f]+)", out)[1]
        assert BASE["lesson"] in prompts[-1] and revised["lesson"] in prompts[-1]
        assert "STALE_REVISION" in await call(**revised, action="retire", revision=event)
        out = await call(
            **{**revised, "when": "", "exception": "", "cause": "No longer useful"},
            action="retire",
            revision=rev,
        )
        assert "written=true" in out, out
        assert "\nSKL:behavior_" not in target(ws).read_text()
        receipts = list((ws / ".arqux" / "behavior-audit").glob("*.json"))
        assert len(receipts) == 3
        for r in receipts:
            assert json.loads(r.read_text())["state"] == "applied"
            assert "New Year greeting" not in r.read_text()
        assert len(prompts) == 6


async def test_standby_and_all_agents(ws):
    async with host(ws, decisions=[True] * 5) as (call, prompts):
        for who in ("alfred", "jarvis", "heimdall", "hypatia", "seshat"):
            if who != "alfred":
                assert "OUT-WORK" in await call("identity.switch", agent_id=who)
                assert "IDENTITY_MISMATCH" in await call(**BASE, agent_id="alfred")
            before = behavior._sections(target(ws, who).read_text())
            out = await call(**BASE, agent_id=who)
            assert "written=true" in out and f"agent={who}" in out, out
            after = behavior._sections(target(ws, who).read_text())
            assert [s for s in before if before[s] != after[s]] == ["6"]
            assert "SKL:learning_policy" in after["6"]
            assert "celebrations" in await call("identity.get", agent_id=who)
            if who in ("alfred", "jarvis"):
                assert "celebrations" in await call("session.bootstrap")
        assert len(prompts) == 5
    for project in ("beta", "gamma"):
        p = ws / project
        p.mkdir()
        assert (
            init_project(
                name=project, path=str(p), ctx=PermissionContext(agent_id="alfred", role="governor")
            ).profile
            == "OUT-WORK"
        )
    async with host(ws, actor="heimdall", decisions=[True]) as (call, prompts):
        for project in ("beta", "gamma"):
            out = await call("identity.get", agent_id="heimdall", path=str(ws / project))
            assert "guidance_total=1" in out, out[:500]
        out = await call(**{**BASE, "agent_id": "heimdall", "name": "independent"})
        assert "written=true" in out, out
        assert "PERMISSION_DENIED" in await call(lesson="test", cause="test", prevention="test")
        assert "PERMISSION_DENIED" in await call(
            "identity.edit", agent_id="heimdall", section="$6", content="x"
        )


async def test_session_switch_and_attribution(ws):
    async with host(ws, decisions=[True]) as (call, prompts):
        p = ws / "alpha"
        p.mkdir()
        assert "OUT-WORK" in await call("project.init", path=str(p), name="alpha")
        assert "SES" in await call(
            "session.context.set", path=str(p), project="alpha", scope="project"
        )
        assert "session_rebound=true" in await call(
            "identity.switch", agent_id="jarvis", path=str(p)
        )
        assert "agent_id=jarvis" in await call("session.bootstrap", path=str(p))
        out = await call(path=str(p), **BASE, agent_id="jarvis")
        assert "agent=jarvis" in out and "written=true" in out, out
        assert "\nSKL:behavior_" not in target(ws).read_text()
        assert not list((p / ".arqux").glob("identities/*.cortex"))
        resumed = await call("session.resume", path=str(p))
        assert "guidance_total=1" in resumed, resumed
        brain = p / ".arqux" / "brain.cortex"
        assert "celebrations" not in brain.read_text()
        out = await call(
            path=str(p),
            lesson="Project decision",
            cause="Context",
            prevention="Test",
            agent_id="jarvis",
        )
        assert "destination=brain" in out, out
        assert 'agent:"jarvis"' in brain.read_text()


async def test_no_consent_or_spoof(ws):
    before = target(ws).read_bytes()
    async with host(ws) as (call, _):
        out = await call(**BASE, agent_id="alfred")
        assert "HUMAN_REVIEW_UNAVAILABLE" in out, out
        assert "OUT-ERROR" in await call(**BASE, agent_id="alfred", approve=True)
    async with host(ws, strict=True, decisions=[]) as (call, prompts):
        assert "PERMISSION_DENIED" in await call(**BASE, agent_id="alfred")
        assert not prompts
    assert target(ws).read_bytes() == before


async def test_concurrent_review(ws):
    def change():
        path = target(ws)
        atomic_write_text(
            path.read_text().replace('tone:"direct, precise"', 'tone:"new tone"'), str(path)
        )
        return True

    async with host(ws, decisions=[change]) as (call, _):
        out = await call(**BASE, agent_id="alfred")
        assert "STALE_REVIEW" in out, out
        assert "\nSKL:behavior_" not in target(ws).read_text()


@pytest.mark.parametrize("who", ["alfred", "jarvis", "heimdall", "hypatia", "seshat"])
def test_data_boundaries(ws, who, monkeypatch):
    monkeypatch.setenv("ARQUX_AGENT_ID", who)
    ctx = PermissionContext.from_env()
    opts = {**BASE, "agent_id": who, "path": str(ws)}
    plan = behavior._plan(ctx, opts, "a" * 20)
    assert behavior.entries(plan.after)["celebrations"]["body"] == BASE["lesson"]
    with pytest.raises(AtomicWriteError):
        atomic_write_text(plan.after, str(plan.path))
    for k, v in [
        ("name", "../a"),
        ("lesson", "a\nAXM:test{}"),
        ("cause", "a\u202eb"),
        ("when", " " * 4 + "a" * 190),
        ("agent_id", "unknown"),
    ]:
        with pytest.raises(behavior.Invalid):
            behavior._plan(ctx, {**opts, k: v}, "a" * 20)
    assert plan.path.read_text() == plan.before


def test_rollback_on_verification_failure(ws, monkeypatch):
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    opts = {**BASE, "agent_id": "alfred", "path": str(ws)}
    plan = behavior._plan(PermissionContext.from_env(), opts, "b" * 20)

    def fail(*args, **kwargs):
        raise OSError("simulated readback failure")

    monkeypatch.setattr(behavior, "verify_cortex", fail)
    with pytest.raises(behavior.Invalid):
        behavior._commit(plan, opts)
    assert target(ws).read_text() == plan.before
    receipt = next((ws / ".arqux" / "behavior-audit").glob("*.json"))
    assert json.loads(receipt.read_text())["state"] == "rolled_back"


def test_capacity_integrity_and_policy(ws, monkeypatch):
    from arqux.core import policy_engine

    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    opts = {**BASE, "agent_id": "alfred", "path": str(ws)}
    ctx = PermissionContext.from_env()
    with monkeypatch.context() as m:
        real_get = runtime_config.get
        ceiling = len(target(ws).read_text(encoding="utf-8").encode("utf-8"))

        def tight(name, path=None):
            if name == "identity.max_bytes":
                return ceiling
            return real_get(name, path=path)

        m.setattr(runtime_config, "get", tight)
        assert behavior.preview(ctx, opts).fields["code"] == "CAPACITY_REACHED"
    with monkeypatch.context() as m:
        m.setattr(policy_engine, "evaluate_write_hooks", lambda *args, **kw: ["blocked"])
        assert behavior.preview(ctx, opts).fields["code"] == "POLICY_DENIED"
    path = target(ws)
    path.write_text(path.read_text() + "# changed\n")
    assert behavior.preview(ctx, opts).fields["code"] == "INVALID_INTEGRITY"


async def test_isolation(ws):
    async with host(ws, decisions=[True]) as (one, _), host(ws, decisions=[True]) as (two, _):
        assert "standby=true" in await one("identity.switch", agent_id="jarvis")
        assert "IDENTITY_MISMATCH" in await two(**BASE, agent_id="jarvis")
        assert "written=true" in await one(**BASE, agent_id="jarvis")
        assert "written=true" in await two(**{**BASE, "name": "new_year"}, agent_id="alfred")
        assert "behavior_celebrations" not in target(ws).read_text()
        assert "behavior_new_year" not in target(ws, "jarvis").read_text()


def test_profile_is_not_an_agent(ws, monkeypatch):
    monkeypatch.setenv("ARQUX_AGENT_ID", "auditor")
    ctx = PermissionContext.from_env()
    opts = {**BASE, "agent_id": "auditor", "path": str(ws)}
    assert behavior.preview(ctx, opts).fields["code"] == "INVALID_IDENTITY"


@pytest.mark.parametrize(
    ("returncode", "decision"), [(23, "approved"), (24, "declined"), (1, "unavailable")]
)
async def test_desktop_transport(monkeypatch, returncode, decision):
    from arqux.handlers.identity import review_window

    class Process:
        async def communicate(self, raw):
            assert raw.decode() == "Prueba de revisión"
            self.returncode = returncode

    async def spawn(*args, **kwargs):
        assert "-I" in args
        return Process()

    monkeypatch.setenv("ARQUX_BEHAVIOR_REVIEW", "desktop")
    monkeypatch.setattr(review_window.asyncio, "create_subprocess_exec", spawn)
    assert await behavior._ask("Prueba de revisión") == decision


def test_two_plans_same_snapshot(ws, monkeypatch):
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    opts = {**BASE, "agent_id": "alfred", "path": str(ws)}
    other = {**opts, "name": "second"}
    ctx = PermissionContext.from_env()
    first = behavior._plan(ctx, opts, "1" * 20)
    second = behavior._plan(ctx, other, "2" * 20)
    assert behavior._commit(first, opts).fields["verified"]
    with pytest.raises(behavior.Invalid) as err:
        behavior._commit(second, other)
    assert err.value.code == "STALE_REVIEW"
    assert target(ws).read_text() == first.after


def test_controlled_rejection_of_shadow(ws, monkeypatch):
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    ctx = PermissionContext.from_env()
    project = ws / "alpha"
    project.mkdir()
    init_project(name="alpha", path=str(project), ctx=ctx)
    p = target(project)
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(target(ws).read_bytes())
    opts = {**BASE, "agent_id": "alfred", "path": str(project)}
    assert behavior.preview(ctx, opts).fields["code"] == "IDENTITY_SHADOWED"


def event_of(out):
    assert "written=true" in out and "verified=true" in out, out
    return re.search(r"event=([0-9a-f]+)", out)[1]


GUIDANCE = {"destination": "identity", "agent_id": "alfred", "review": True}
REFLECT = {"view": "reflection", "agent_id": "alfred"}


async def test_joint_reformulation_and_deferral(ws):
    before = target(ws).read_bytes()
    request = {
        **GUIDANCE,
        "name": "critique",
        "lesson": "Revise every challenged decision.",
        "cause": "User asked why.",
    }
    async with host(
        ws,
        decisions=[
            {"approve": True, "correction": "Defiende tu criterio si sigue siendo válido."},
            False,
            True,
        ],
    ) as (call, prompts):
        out = await call(
            "identity.get", **REFLECT, situation="User asked why.", interpretation=request["lesson"]
        )
        assert "written=false" in out and "hypothesis=" in out, out
        assert not prompts and not (ws / ".arqux" / "behavior-pending").exists()
        out = await call(**request)
        assert "REFORMULATE" in out and "Defiende tu criterio" in out, out
        assert not (ws / ".arqux" / "behavior-audit").exists()
        defer = {
            **request,
            "action": "defer",
            "retain_days": 5,
            "lesson": "Explain a challenged choice first.",
        }
        assert "REVIEW_DECLINED" in await call(**defer)
        assert not (ws / ".arqux" / "behavior-pending").exists()
        event = event_of(await call(**defer))
        assert len(prompts) == 3
        assert target(ws).read_bytes() == before
        assert "Explain a challenged" not in await call("session.bootstrap")
        assert "Explain a challenged" not in await call("identity.get", agent_id="alfred")
        assert (
            "Explain a challenged"
            not in (ws / ".arqux" / "behavior-audit" / (event + ".json")).read_text()
        )
    async with host(ws, actor="jarvis") as (call, _):
        assert "IDENTITY_MISMATCH" in await call("identity.get", **REFLECT)
        assert "Explain a challenged" not in await call(
            "identity.get", view="reflection", agent_id="jarvis"
        )
    async with host(ws, decisions=[True]) as (call, prompts):
        assert event in await call("identity.get", **REFLECT)
        applied = event_of(
            await call(
                **{
                    **request,
                    "pending": event,
                    "lesson": "Explain first, revise when evidence warrants it.",
                }
            )
        )
        assert event in prompts[0] and "Explain first" in prompts[0]
        assert not list((ws / ".arqux" / "behavior-pending").glob("*.json"))
        assert applied in await call("identity.get", agent_id="alfred")
        assert "STALE_HYPOTHESIS" in await call(**request, pending=event)
        assert len(prompts) == 1


async def test_batch_relevance_consolidation_and_assessment(ws):
    base = {
        **GUIDANCE,
        "name": "reason",
        "lesson": "Explain a decision.",
        "when": "technical critique",
        "cause": "Correction",
    }
    extra = [
        {
            "name": "listen",
            "lesson": "Listen before defending a decision.",
            "when": "technical critique",
            "cause": "Feedback",
        },
        {
            "name": "urgent",
            "lesson": "Respond to incidents first.",
            "when": "critical outage",
            "cause": "Issue",
        },
        {
            "name": "follow",
            "lesson": "Summarize outcomes.",
            "when": "project closure",
            "cause": "Recall",
        },
    ]
    async with host(ws, decisions=[False, True, True, True, True]) as (call, prompts):
        before = target(ws).read_bytes()
        assert "REVIEW_DECLINED" in await call(**base, changes=extra)
        assert target(ws).read_bytes() == before
        rev = event_of(await call(**base, changes=extra))
        assert len(prompts) == 2 and all(o["lesson"] in prompts[1] for o in extra)
        after = target(ws).read_text()
        assert len(behavior.entries(after)) == 4
        assert (
            behavior.summary(after, limit=1, situation="critical outage")["guidance"][0]["name"]
            == "urgent"
        )
        assert (
            behavior.summary(after, limit=1, situation="technical critique")["guidance"][0]["name"]
            == "reason"
        )
        report = await call(
            "identity.get",
            **REFLECT,
            situation="technical critique",
            interpretation="Never explain a decision.",
        )
        assert "possible_overlap" in report and '"possible_tension": true' in report, report
        assess = {
            **GUIDANCE,
            "action": "assess",
            "name": "reason",
            "revision": rev,
            "cause": "Counterexample seen",
            "outcome": "contradicted",
        }
        event_of(await call(**assess))
        assert target(ws).read_text() == after
        report = await call("identity.get", **REFLECT)
        assert "reconsider=reason" in report and '"contradicted": 1' in report, report
        assert "Counterexample seen" not in report
        merge = {
            **base,
            "action": "consolidate",
            "sources": {"reason": rev, "listen": rev},
            "lesson": "Listen before explaining the decision.",
            "exception": "Act first in a crisis.",
        }
        assert "STALE_REVISION" in await call(
            **{**merge, "sources": {"reason": rev, "listen": "old"}}
        )
        assert "OVERLAPPING_CHANGES" in await call(**merge, changes=[extra[0]])
        newrev = event_of(await call(**merge))
        assert all(x in prompts[-1] for x in (base["lesson"], extra[0]["lesson"], merge["lesson"]))
        assert len(target(ws).read_bytes()) < len(after.encode())
        assert len(behavior.entries(target(ws).read_text())) == 3
        assert "STALE_REVISION" in await call(**assess)
        event_of(await call(**{**assess, "revision": newrev, "outcome": "helped"}))
        report = await call("identity.get", **REFLECT, situation="crisis")
        assert (
            "reconsider=reason" not in report
            and '"helped": 1' in report
            and '"check_exception": true' in report
        ), report
        assert '"action": "consolidate"' in report and len(prompts) == 5


async def test_expiry_and_discard(ws, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from arqux.handlers.identity import reflection
    from arqux.handlers.identity.get import get_handler

    request = {
        **GUIDANCE,
        "action": "defer",
        "name": "pause",
        "lesson": "Check if a pause helps.",
        "cause": "Reflection",
    }
    folder = ws / ".arqux" / "behavior-pending"
    async with host(ws, decisions=[True, True, True]) as (call, prompts):
        for d in (0, 31):
            assert "INVALID_ARGS" in await call(**request, retain_days=d)
        event = event_of(await call(**request, retain_days=1))
        event_of(
            await call(
                **GUIDANCE, name="pause", cause="Misinterpretation", action="discard", pending=event
            )
        )
        assert not list(folder.glob("*.json"))
        event = event_of(await call(**request, retain_days=2))
        assert len(prompts) == 3
    monkeypatch.setattr(reflection, "_now", lambda: datetime.now(timezone.utc) + timedelta(days=3))
    out = get_handler(
        **REFLECT, path=str(ws), ctx=PermissionContext(agent_id="alfred", role="governor")
    )
    assert out.fields["pending_not_guidance"] == [] and not list(folder.glob("*.json"))
    assert "pause" not in target(ws).read_text()


async def test_bad_batch_never_applies_partial_change(ws):
    before = target(ws).read_bytes()
    async with host(ws, decisions=[]) as (call, prompts):
        for bad in (
            {"name": "bad", "lesson": "x", "cause": "y", "agent_id": "jarvis"},
            {"name": "bad", "lesson": "x", "cause": "y", "approve": True},
            {"name": "bad", "lesson": "x", "cause": "y", "action": "assess"},
            {"name": "bad", "lesson": "x", "cause": "y", "action": "defer", "retain_days": 1},
        ):
            out = await call(**BASE, agent_id="alfred", changes=[bad])
            assert "OUT-ERROR" in out, out
        assert target(ws).read_bytes() == before and not prompts


async def test_desktop_correction(monkeypatch):
    from arqux.handlers.identity import review_window

    class Process:
        async def communicate(self, raw):
            self.returncode = 25
            return ("Una corrección".encode(), None)

    async def spawn(*args, **kwargs):
        return Process()

    monkeypatch.setattr(review_window.asyncio, "create_subprocess_exec", spawn)
    assert await review_window.desktop_review("Review") == "correction:Una corrección"
