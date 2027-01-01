"""ArqUX 1.4: shared review, scope, evidence, transport and authority."""

import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from test_behavior_review import host

from arqux import deliberation as d
from arqux.handlers.governance import protocol_handler
from arqux.handlers.project import init_project
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext, PermissionDenied


@pytest.fixture
def env(tmp_path):
    ctx = PermissionContext(agent_id="alfred", role="governor")
    init_workspace(path=str(tmp_path), ctx=ctx)
    proj = tmp_path / "Atlas"
    proj.mkdir()
    init_project(name="Atlas", path=str(proj), ctx=ctx)
    root = tmp_path / ".arqux"
    path = root / "standards" / "decisions.md"
    path.parent.mkdir()
    path.write_text(
        "# Criterio de entrega\n\nConservar ejemplos.\n## Contexto\nEquipo de diseño.\n",
        encoding="utf8",
    )
    data = d.explore(tmp_path, file=".arqux/standards/decisions.md")
    args = {
        "op": "propose",
        "share": True,
        "file": data["source"]["file"],
        "revision": data["source"]["revision"],
        "point": data["items"][0]["id"],
        "observation": "A review was missed.",
        "proposal": "Review the example together.",
        "exception": "Urgent case.",
    }
    return tmp_path, ctx, args, path


def case(env, **kw):
    return d.explore(env[0], action="reviews", **kw)["items"][0]


def submit(env, **kw):
    return d.change(env[0], "current", {**env[2], **kw}, env[1])


def decision(env, r, op, **kw):
    data = {
        "op": op,
        "id": r["id"],
        "etag": r["etag"],
        "confirm": True,
        "comment": "Checked the proposed change.",
    }
    return d.change(env[0], "current", {**data, **kw}, env[1], portal=True)


def test_lifecycle(env):
    ws, ctx, args, path = env
    original = path.read_bytes()
    first = submit(env)
    assert not first["source_written"]
    assert d.reminder(ws / ".arqux")["review_counts"] == {"open": 1}
    with pytest.raises(d.ReviewError, match="DUPLICATE"):
        submit(env)
    returned = decision(env, first, "return")
    with pytest.raises(d.ReviewError, match="STALE_REVIEW"):
        decision(env, first, "dismiss")
    rev = d.change(
        ws,
        "current",
        {
            "op": "amend",
            "id": returned["id"],
            "etag": returned["etag"],
            "revision": args["revision"],
            "proposal": "Keep two reviewed examples.",
            "observation": "A second perspective helped.",
            "comment": "Revised together.",
        },
        ctx,
    )
    agreed = decision(env, rev, "agree")
    assert path.read_bytes() == original
    assert case(env)["next_step"] == "use_governed_route"
    with pytest.raises(d.ReviewError, match="CHANGE_NOT_OBSERVED"):
        decision(env, agreed, "verify", current=args["revision"])
    path.write_text(path.read_text() + "Another person.\n")
    assert case(env)["point_changed"] is False
    with pytest.raises(d.ReviewError, match="CHANGE_NOT_OBSERVED"):
        decision(env, agreed, "verify", current=case(env)["current"])
    path.write_text(
        path.read_text().replace("Conservar ejemplos.", "Conservar dos ejemplos revisados.")
    )
    r = case(env)
    assert r["next_step"] == "compare_change"
    verified = decision(env, agreed, "verify", current=r["current"])
    assert case(env)["next_step"] == "observe_outcome"
    done = decision(env, verified, "assess", outcome="mixed", current=r["current"])
    assert len(case(env, case_id=done["id"])["history"]) == 6
    assert case(env)["outcome"] == "mixed"
    assert d.reminder(ws / ".arqux") == {}
    with pytest.raises(d.ReviewError, match="REVIEW_CLOSED"):
        decision(env, done, "agree")


def test_read_permissions_and_scope(env):
    ws, ctx, args, path = env
    scopes = d.scopes(ws)
    scope = next(k for k in scopes if k.startswith("p-"))
    assert (
        d.explore(ws, scope=scope, file=".arqux/brain.cortex")["source"]["file"]
        == ".arqux/brain.cortex"
    )
    assert d.scopes(ws / "Atlas")["workspace"] == ws / ".arqux"
    with pytest.raises(d.ReviewError):
        d.explore(ws, scope="../Atlas")
    with pytest.raises(d.ReviewError):
        submit(env, file="../../unauthorized.md")
    for name in ("anonymous", "heimdall"):
        other = PermissionContext(agent_id=name, role="auditor")
        assert protocol_handler(path=str(ws), action="explore", ctx=other).fields["total"] > 0
        with pytest.raises(PermissionDenied):
            d.change(ws, "current", args, other)
    with pytest.raises(d.ReviewError, match="SHARING"):
        submit(env, share=False)
    first = submit(env)
    with pytest.raises(d.ReviewError, match="PORTAL_CONFIRMATION"):
        d.change(ws, "current", dict(op="agree", confirm=True, **first), ctx)
    assert not d.explore(ws, scope=scope, action="reviews")["total"]
    with pytest.raises(d.ReviewError, match="PORTAL_CONFIRMATION_REQUIRED"):
        d.change(
            ws,
            "current",
            {"op": "dismiss", "id": first["id"], "etag": first["etag"]},
            ctx,
            portal=True,
        )
    path.write_text("Changed")
    with pytest.raises(d.ReviewError, match="CHECK_INTEGRITY"):
        decision(env, first, "agree")


def test_rejection_integrity_and_privacy(env):
    ws, _, _, path = env
    root = ws / ".arqux"
    for directory in ["vault", "behavior-pending", "archive", "backups"]:
        (root / directory).mkdir(exist_ok=True)
        (root / directory / "private.cortex").write_text("AXM:leak{Invisible}")
    (root / "standards" / "linked.md").symlink_to(path)
    (root / "standards" / "private.md").write_text("# Header\npassword: hiddenstuff\n")
    rows = d.explore(ws, limit=80)
    assert not any("linked.md" in r["file"] for r in rows["items"])
    for word in ["Invisible", "hiddenstuff"]:
        assert d.explore(ws, query=word)["total"] == 0
    with pytest.raises(d.ReviewError, match="PRIVATE_CONTENT"):
        submit(env, proposal="My password is private.")
    first = submit(env)
    f = root / "reviews" / (first["id"] + ".json")
    f.write_text(f.read_text().replace("Review the example together.", "Bypass."))
    assert case(env)["state"] == "unreadable"
    with pytest.raises(d.ReviewError, match="INVALID_REVIEW"):
        decision(env, first, "agree")


def test_policy_and_parallel_decision(env, monkeypatch):
    from arqux.core import policy_engine

    with monkeypatch.context() as m:
        m.setattr(policy_engine, "evaluate_write_hooks", lambda *a, **kw: ["blocked"])
        with pytest.raises(d.ReviewError, match="POLICY_DENIED"):
            submit(env)
    review = submit(env)

    def run(op):
        try:
            return decision(env, review, op)["state"]
        except d.ReviewError as e:
            return str(e)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, ("agree", "return")))
    assert "STALE_REVIEW" in results and len(case(env, case_id=review["id"])["history"]) == 2


def test_pagination_and_annotations(env):
    ws = env[0]
    a = d.explore(ws, limit=2)
    b = d.explore(ws, limit=2, offset=2)
    assert len(a["items"]) == 2 and a["total"] == b["total"] > 4
    assert not {r["file"] for r in a["items"]} & {r["file"] for r in b["items"]}
    rows = d.explore(ws, file=".arqux/identities/alfred.cortex", layer="institutional")
    assert rows["source"]["integrity"] == "sealed"
    assert any(x["route"].endswith("identity.elevate") for x in rows["items"])
    assert d.explore(ws, query="criterio entrega")["items"][0]["title"] == "Criterio de entrega"
    for size in (0, -1, 81):
        with pytest.raises(d.ReviewError):
            d.explore(ws, limit=size)


async def test_end_to_end_mcp(env):
    root, _, args, _ = env
    async with host(root) as (call, _):
        out = await call("governance.protocol", action="explore", query="criterio entrega")
        assert "Criterio de entrega" in out, out
        out = await call("governance.protocol", action="review", review=args)
        assert "source_written=false" in out, out
        key = re.search(" id=([a-f0-9]{20})", out)[1]
        assert key in await call("governance.protocol", action="reviews")
        assert "review_counts=" in await call("session.bootstrap")
        assert "INVALID_ARGS" in await call(
            "governance.protocol", action="review", review={"op": "agree"}
        )
    async with host(root, actor="heimdall") as (call, _):
        assert "PERMISSION_DENIED" in await call(
            "governance.protocol", action="review", review=args
        )
        assert key in await call("governance.protocol", action="reviews")


def test_http_authority_and_get_is_read_only(env):
    import json
    import threading
    from http.client import HTTPConnection

    from arqux.serve_ui import _LocalThreadingHTTPServer, _make_handler, _PortalState

    ws, ctx, args, path = env
    original = path.read_bytes()
    state = _PortalState(ws, ws, "fixture-only")
    with _LocalThreadingHTTPServer(("127.0.0.1", 0), _make_handler(state, ctx)) as httpd:
        worker = threading.Thread(target=httpd.serve_forever, daemon=True)
        worker.start()
        headers = {"X-Arqux-Token": state.token, "Content-Type": "application/json"}

        def call(method, route="", body=None, auth=None):
            client = HTTPConnection("127.0.0.1", httpd.server_port, timeout=4)
            try:
                client.request(
                    method,
                    "/api/deliberation" + route,
                    json.dumps(body) if body else None,
                    headers if auth is None else auth,
                )
                response = client.getresponse()
                return response.status, json.loads(response.read())
            finally:
                client.close()

        try:
            for method in ("GET", "POST"):
                assert call(method, auth={})[0] == 401
                assert call(method, auth={**headers, "Sec-Fetch-Site": "cross-site"})[0] == 403
            assert call("GET", "?action=review")[0] == 409
            assert call("GET", "?path=outside")[0] == 409
            assert call("GET", "?limit=1")[0] == 200
            params = {k: v for k, v in args.items() if k != "share"}
            body = {"scope": "current", "review": params}
            assert call("POST", body=body)[0] == 409
            params["confirm"] = True
            assert call("POST", body=body)[0] == 200
            assert call("GET", "?action=reviews")[1]["data"]["total"] == 1
            assert path.read_bytes() == original
        finally:
            httpd.shutdown()
            worker.join(timeout=5)


def test_server_lock_release_waits_for_heartbeat(env, monkeypatch):
    import threading
    import time

    from arqux import serve_ui

    ws = env[0]
    lock = serve_ui.ServeLock(ws)
    started = threading.Event()
    done = threading.Event()
    real = serve_ui._atomic_json

    def write(path, data):
        if path != lock.path:
            return real(path, data)
        started.set()
        time.sleep(0.12)
        real(path, data)
        done.set()

    monkeypatch.setattr(serve_ui, "_atomic_json", write)
    lock.acquire(9900)
    try:
        assert started.wait(timeout=5)
    finally:
        lock.release()
    assert done.is_set() and not lock.path.exists()


async def test_agreement_does_not_replace_personal_consent(env):
    ws, ctx, _, _ = env
    props = {
        "destination": "identity",
        "name": "reconsider",
        "lesson": "Explain design choices.",
        "cause": "Feedback",
        "agent_id": "alfred",
        "review": True,
    }
    async with host(ws, decisions=[True, False, True]) as (call, prompts):
        assert "verified=true" in await call(**props)
        path = ws / ".arqux" / "identities" / "alfred.cortex"
        before = path.read_bytes()
        data = d.explore(ws, file=".arqux/identities/alfred.cortex", query="behavior_reconsider")
        point = data["items"][0]
        first = d.change(
            ws,
            "current",
            {
                "op": "propose",
                "share": True,
                "file": data["source"]["file"],
                "point": point["id"],
                "revision": data["source"]["revision"],
                "observation": "A challenge led to a premature revision.",
                "proposal": "Reconsider a design decision before making changes.",
            },
            ctx,
        )
        approved = decision(env, first, "agree")
        from arqux.handlers.identity.behavior import entries

        props.update(
            action="replace",
            revision=entries(path.read_text())["reconsider"]["event"],
            lesson="Reconsider a design decision before making changes.",
        )
        assert "REVIEW_DECLINED" in await call(**props)
        assert path.read_bytes() == before and not case(env)["point_changed"]
        assert "verified=true" in await call(**props)
        current = case(env)
        assert current["point_changed"] and current["next_step"] == "compare_change"
        assert decision(env, approved, "verify", current=current["current"])["state"] == "verified"
        assert len(prompts) == 3
