"""GrantStore: explicit Architect grants (BLP-010 T-2.2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux import vault


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    vault.init_vault(arqux_env.proj_root)
    vault.set_secret(arqux_env.proj_root, "TEST_A", "value-a")
    return arqux_env


def test_add_list_find_revoke(env) -> None:
    root = env.proj_root
    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="hour logging",
                            ttl_minutes=30, binary="/bin/echo")
    assert grant["id"].startswith("GRT-")
    assert grant["binary"] == vault._binary_real("/bin/echo")
    assert vault.grants_path(root).is_file()

    grants = vault.load_grants(root)
    assert len(grants) == 1
    assert grants[0]["credential"] == "TEST_A"

    found = vault.find_grant(root, "alfred", "TEST_A", binary="/bin/echo")
    assert found and found["id"] == grant["id"]
    assert vault.find_grant(root, "other", "TEST_A") is None
    assert vault.find_grant(root, "alfred", "OTHER") is None

    revoked = vault.revoke_grant(root, grant["id"])
    assert revoked["status"] == "revoked"
    assert vault.list_grants(root) == []


def test_shell_grant_rejected(env) -> None:
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(env.proj_root, "TEST_A", "alfred", purpose="x", binary="/bin/sh")
    assert exc.value.code == "VAULT_GRANT_SHELL_DENIED"


def test_grant_requires_existing_credential_and_purpose(env) -> None:
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(env.proj_root, "NOPE", "alfred", purpose="x")
    assert exc.value.code == "VAULT_SECRET_NOT_FOUND"
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(env.proj_root, "TEST_A", "alfred", purpose=" ")
    assert exc.value.code == "VAULT_GRANT_INVALID"


def test_expired_grant_is_not_found(env, monkeypatch) -> None:
    root = env.proj_root
    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="x", ttl_minutes=1)
    monkeypatch.setattr(vault, "_now", lambda: "2099-01-01T00:00:00Z")
    assert vault.find_grant(root, "alfred", "TEST_A") is None
    assert all(g["id"] != grant["id"] for g in vault.list_grants(root))


def test_grant_write_refreshes_integrity(env) -> None:
    from arqux.integrity import check_integrity

    root = env.proj_root
    vault.add_grant(root, "TEST_A", "alfred", purpose="x")
    check = check_integrity(root)
    assert "vault/grants.cortex" not in [str(x) for x in check.get("changed", [])]


def test_portal_grant_payload_is_human_same_site(env) -> None:
    from arqux.serve_ui import _secret_grant_payload

    result = _secret_grant_payload(
        env.ws_root,
        {
            "project": "test-proj",
            "credential": "TEST" + "_A",
            "agent": "alfred",
            "purpose": "portal grant",
            "ttl_minutes": 5,
        },
    )
    assert result["credential"] == "TEST_A"
    assert result["agent"] == "alfred"
    assert result["id"].startswith("GRT-")


def _write_timelog_session(root: Path, ses: str, state: str) -> None:
    """Minimal timelog record carrying the session state vault evaluates."""
    tl = root / ".arqux" / "timelog"
    tl.mkdir(parents=True, exist_ok=True)
    (tl / f"{ses}_20260101_000000.cortex").write_text(
        f'ACT:session_{ses}{{start:"2026-01-01T00:00:00Z",end:"",state:"{state}"}}\n',
        encoding="utf-8",
    )


def test_session_grant_requires_open_explicit_session(env) -> None:
    """until=session_end + explicit ref: closed/unknown sessions are refused."""
    root = env.proj_root
    _write_timelog_session(root, "SES002", "closed")
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(root, "TEST_A", "alfred", purpose="x",
                        until="session_end", session_ref="SES002")
    assert exc.value.code == "VAULT_GRANT_INVALID"
    assert "SES002" in exc.value.message
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(root, "TEST_A", "alfred", purpose="x",
                        until="session_end", session_ref="SES999")
    assert exc.value.code == "VAULT_GRANT_INVALID"


def test_session_grant_auto_and_open_ref(env) -> None:
    """until=session_end resolves the open session, explicit or auto."""
    root = env.proj_root
    _write_timelog_session(root, "SES005", "open")
    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="x",
                            until="session_end", session_ref="SES005")
    assert grant["session_ref"] == "SES005"
    assert "expires_at" not in grant
    auto = vault.add_grant(root, "TEST_A", "alfred", purpose="y",
                           until="session_end")
    assert auto["session_ref"] == "SES005"


def test_portal_grant_payload_session_scope(env) -> None:
    """Session-scoped grant via the portal payload (no expires_at key)."""
    from arqux.serve_ui import _secret_grant_payload

    _write_timelog_session(env.proj_root, "SES007", "open")
    result = _secret_grant_payload(
        env.ws_root,
        {
            "project": "test-proj",
            "credential": "TEST" + "_A",
            "agent": "alfred",
            "purpose": "session-scoped",
            "until": "session_end",
            "session_ref": "SES007",
        },
    )
    assert result["session_ref"] == "SES007"
    assert result["until"] == "session_end"
    assert result["expires_at"] is None
    _write_timelog_session(env.proj_root, "SES008", "closed")
    with pytest.raises(Exception) as exc:
        _secret_grant_payload(
            env.ws_root,
            {
                "project": "test-proj",
                "credential": "TEST" + "_A",
                "agent": "alfred",
                "purpose": "dead session",
                "until": "session_end",
                "session_ref": "SES008",
            },
        )
    assert "VAULT_GRANT_INVALID" in str(exc.value)


def test_project_sessions_payload_lists_only_open(env) -> None:
    """The dropdown source: open sessions by timelog, not brain state."""
    from arqux.serve_ui import _project_sessions_payload

    _write_timelog_session(env.proj_root, "SES001", "open")
    _write_timelog_session(env.proj_root, "SES002", "closed")
    result = _project_sessions_payload(env.ws_root, {"project": "test-proj"})
    ids = [s["id"] for s in result["sessions"]]
    assert "SES001" in ids
    assert "SES002" not in ids


def test_session_grant_with_multiple_open_sessions_resolves_by_execution(env) -> None:
    """Concurrent sessions: no silent binding to another agent's open session."""
    from arqux.execution import mint_execution_key
    from arqux.session_identity import open_session

    s1 = open_session(env.proj_root, agent="alfred", project="test-proj",
                      execution=mint_execution_key())
    s2 = open_session(env.proj_root, agent="jarvis", project="test-proj",
                      execution=mint_execution_key())
    _write_timelog_session(env.proj_root, s1["session_id"], "open")
    _write_timelog_session(env.proj_root, s2["session_id"], "open")

    # Ambiguous (two open sessions, no session_ref/execution) fails closed.
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(env.proj_root, "TEST_A", "alfred", purpose="x",
                        until="session_end")
    assert exc.value.code == "VAULT_GRANT_INVALID"

    # Matching execution resolves that execution's own session.
    grant = vault.add_grant(env.proj_root, "TEST_A", "alfred", purpose="x",
                            until="session_end", execution=s1["execution"])
    assert grant["session_ref"] == s1["session_id"]

    # Explicit session_ref still works.
    explicit = vault.add_grant(env.proj_root, "TEST_A", "alfred", purpose="z",
                               until="session_end", session_ref=s2["session_id"])
    assert explicit["session_ref"] == s2["session_id"]


def _init_subproject(env, name: str) -> Path:
    from arqux.handlers.project import init_project

    sub_root = env.proj_root / "subproyectos" / name
    sub_root.mkdir(parents=True)
    init_project(name=name, path=str(sub_root), ctx=env.gov_ctx)
    return sub_root


def test_session_grant_binds_to_subproject_session(env) -> None:
    """Parent credentials cover subprojects: session_end may bind a subproject session."""
    root = env.proj_root
    sub_root = _init_subproject(env, "sub-proj")
    _write_timelog_session(sub_root, "SES003", "open")

    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="x", until="session_end")
    assert grant["session_ref"] == "SES003"
    assert grant["session_project"] == "sub-proj"
    assert vault.grant_status(grant, root) == "active"

    _write_timelog_session(sub_root, "SES003", "closed")
    assert vault.grant_status(grant, root) == "expired"


def test_session_grant_scope_ambiguity_and_session_project(env) -> None:
    """Same SES ref open in parent and subproject: explicit session_project disambiguates."""
    root = env.proj_root
    sub_root = _init_subproject(env, "sub-proj")
    _write_timelog_session(root, "SES001", "open")
    _write_timelog_session(sub_root, "SES001", "open")

    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(root, "TEST_A", "alfred", purpose="x", until="session_end")
    assert exc.value.code == "VAULT_GRANT_INVALID"
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(root, "TEST_A", "alfred", purpose="x", until="session_end",
                        session_ref="SES001")
    assert exc.value.code == "VAULT_GRANT_INVALID"
    assert "session_project" in exc.value.message

    picked = vault.add_grant(root, "TEST_A", "alfred", purpose="x", until="session_end",
                             session_ref="SES001", session_project="sub-proj")
    assert picked["session_ref"] == "SES001"
    assert picked["session_project"] == "sub-proj"


def test_project_scope_includes_only_registered_subprojects(env) -> None:
    """Registered subprojects share the vault scope; unregistered dirs do not."""
    root = env.proj_root
    _init_subproject(env, "sub-proj")
    rogue = root / "rogue"
    (rogue / ".arqux").mkdir(parents=True)
    (rogue / ".arqux" / "brain.cortex").write_text("$0\n", encoding="utf-8")
    assert vault.project_in_scope(root, root.name) is True
    assert vault.project_in_scope(root, "sub-proj") is True
    assert vault.project_in_scope(root, "rogue") is False
    assert vault.project_in_scope(root, "") is False


def test_project_sessions_payload_lists_subproject_open_sessions(env) -> None:
    from arqux.serve_ui import _project_sessions_payload

    _write_timelog_session(env.proj_root, "SES001", "open")
    sub_root = _init_subproject(env, "sub-proj")
    _write_timelog_session(sub_root, "SES002", "open")
    result = _project_sessions_payload(env.ws_root, {"project": "test-proj"})
    by_id = {s["id"]: s for s in result["sessions"]}
    assert by_id["SES001"]["project"] == env.proj_root.name
    assert by_id["SES002"]["project"] == "sub-proj"


def test_resolve_exec_actor_accepts_associated_subproject_context(env, monkeypatch) -> None:
    root = env.proj_root
    execution = "exec-test-key"
    _init_subproject(env, "sub-proj")
    path = root / ".arqux" / "contexts" / f"exec-{execution}-test.cortex"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        'CTX:x{agent:"test-executor", project:"sub-proj", ses:"SES-TEST"}\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", execution)
    actor, is_human = vault.resolve_exec_actor(root)
    assert actor == "test-executor" and is_human is False


def test_session_ref_rejects_glob_and_traversal(env) -> None:
    root = env.proj_root
    _write_timelog_session(root, "SES001", "open")
    for bad in ("SES*", "*", "../other/SES900", "/etc/host", "SES01", "SES001;rm"):
        with pytest.raises(vault.VaultError) as exc:
            vault.add_grant(
                root, "TEST_A", "alfred", purpose="x",
                until="session_end", session_ref=bad,
            )
        assert exc.value.code == "VAULT_GRANT_INVALID"


def test_subproject_scope_uses_registered_name_not_dirname(env) -> None:
    from arqux.handlers.project import init_project

    root = env.proj_root
    sub_dir = root / "subproyectos" / "folder_name"
    sub_dir.mkdir(parents=True)
    init_project(name="sub-named", path=str(sub_dir), ctx=env.gov_ctx)
    _write_timelog_session(sub_dir, "SES004", "open")
    assert vault.project_in_scope(root, "sub-named") is True
    assert vault.project_in_scope(root, "folder_name") is False
    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="x", until="session_end")
    assert grant["session_ref"] == "SES004"
    assert grant["session_project"] == "sub-named"
