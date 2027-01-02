"""BLP-023 — privacy/exclusion surfaces: backup, integrity baseline, UI digest."""

import tarfile
from pathlib import Path

import pytest

from arqux.backup import backup
from arqux.handlers.user.profile import _commit_user, _plan_user
from arqux.handlers.workspace import init_workspace
from arqux.integrity import should_track
from arqux.permissions import PermissionContext
from arqux.serve_ui import _revision_payload


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "governor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "test-exec-privacy")
    monkeypatch.setenv("ARQUX_STRICT_SECURITY", "0")
    ctx = PermissionContext(agent_id="alfred", role="governor")
    assert init_workspace(path=str(tmp_path), ctx=ctx).profile == "OUT-MIN"
    return tmp_path


@pytest.fixture
def governed(ws):
    """Workspace with a committed profile + pending note + audit receipt."""
    args = {
        "path": str(ws),
        "agent_id": "alfred",
        "user": "vatrox",
        "name": "tone",
        "lesson": "Terse Spanish.",
        "cause": "Observed",
        "when": "Any reply",
        "exception": "Detail",
        "action": "add",
    }
    plan = _plan_user(PermissionContext.from_env(), args, "f" * 20)
    _commit_user(plan, args)
    # A pending hypothesis and its audit receipt.
    defer = dict(args, action="defer", retain_days=5,
                 lesson="Tentative hypothesis", name="maybe_tone")
    dplan = _plan_user(PermissionContext.from_env(), defer, "0" * 20)
    _commit_user(dplan, defer)
    return ws


class TestBackupExclusion:
    def test_user_dirs_absent_from_tarball(self, governed, tmp_path):
        out = backup(path=str(governed), ctx=PermissionContext(agent_id="alfred", role="governor"))
        assert out.profile != "OUT-ERROR", out.message
        tar_path = Path(out.fields["backup"])
        with tarfile.open(tar_path, "r:gz") as tar:
            names = tar.getnames()
        joined = "\n".join(names)
        assert "/users/" not in joined and "/user-pending/" not in joined
        assert "/user-audit/" not in joined
        # Governance content still backs up.
        assert any("identities" in n for n in names)


class TestIntegrityBaseline:
    def test_users_cortex_not_tracked(self, governed):
        target = governed / ".arqux" / "users" / "vatrox.cortex"
        assert target.exists()
        assert should_track(target) is False

    def test_user_pending_and_audit_not_tracked(self, governed):
        for path in (governed / ".arqux").rglob("*"):
            if path.is_file() and ("user-pending" in path.parts or "user-audit" in path.parts):
                assert should_track(path) is False

    def test_identities_still_tracked(self, governed):
        identity = governed / ".arqux" / "identities" / "alfred.cortex"
        assert should_track(identity) is True


class TestServeUiDigest:
    def test_pending_and_audit_excluded_from_digest(self, governed):
        before = _revision_payload(governed)
        # Drop a sentinel file into each excluded namespace.
        (governed / ".arqux" / "user-pending" / "sentinel.json").write_text("{}")
        (governed / ".arqux" / "user-audit" / "sentinel.json").write_text("{}")
        after = _revision_payload(governed)
        assert before == after
