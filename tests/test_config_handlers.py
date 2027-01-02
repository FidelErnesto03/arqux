"""Tests for config.* handlers (CYCLE-26 / BLP-024 T-3.2).

Covers the governed-write contract: schema validation, sparse override +
reset, locked-parameter review transport, retroactive-limit guard,
PULSE evidence, role matrix, orphan/schema-version tolerance and the
(mtime_ns, size) hot-reload cache.
"""

from __future__ import annotations

import asyncio
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

import arqux.handlers.identity.behavior as behavior
from arqux.handlers import REGISTRY
from arqux.handlers.config.manage import (
    config_get,
    config_list,
    config_set,
    config_validate,
    review,
)
from arqux.handlers.handler import _tier_of
from arqux.handlers.project import init_project
from arqux.handlers.workspace import init_workspace
from arqux.permissions import (
    GOVERNOR_ONLY,
    MUTATING_HANDLERS,
    PermissionContext,
)

CTX = PermissionContext(agent_id="test-governor", role="governor")
EXECUTOR = PermissionContext(agent_id="test-executor", role="executor")
AUDITOR = PermissionContext(agent_id="test-auditor", role="auditor")
ANONYMOUS = PermissionContext(agent_id="anonymous", role="auditor")


def _make_env(tmp_path: Path) -> tuple[Path, Path]:
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    init_workspace(path=str(ws), ctx=CTX)
    init_project(name="proj", path=str(proj), ctx=CTX)
    return ws, proj


def _config_file(ws: Path) -> Path:
    return ws / ".arqux" / "config.cortex"


def _pulse_kinds(project: Path) -> list[str]:
    from arqux.pulse import read_pulse_from_brain

    return [str(e.get("kind") or "") for e in read_pulse_from_brain(project, limit=None)]


# ---------------------------------------------------------------------------
# Read-only surface (auditor-safe)
# ---------------------------------------------------------------------------


def test_config_list_get_validate_readonly_for_auditor(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    before = {
        p.relative_to(tmp_path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in tmp_path.rglob("*")
        if p.is_file()
    }

    listed = config_list(path=str(proj), ctx=AUDITOR)
    assert listed.profile == "OUT-WORK", listed.to_text()
    rows = {r["name"]: r for r in listed.fields["params"]}
    assert len(rows) == 52
    assert rows["loops.claim_ttl_s"]["value"] == 600
    assert rows["loops.claim_ttl_s"]["origin"] == "default"
    assert rows["loops.claim_ttl_s"]["editable"] is True
    assert rows["security.max_clock_skew_s"]["locked"] is True
    assert rows["security.max_clock_skew_s"]["editable"] is False
    assert listed.fields["schema_version"] == "1.0.0"

    got = config_get(name="pagination.default_limit", path=str(proj), ctx=AUDITOR)
    assert got.profile == "OUT-WORK"
    assert got.fields["value"] == 50 and got.fields["origin"] == "default"

    unknown = config_get(name="no.such.param", path=str(proj), ctx=AUDITOR)
    assert unknown.profile == "OUT-ERROR"
    assert unknown.fields["code"] == "UNKNOWN_PARAM"

    missing_name = config_get(name=None, path=str(proj), ctx=AUDITOR)
    assert missing_name.profile == "OUT-ERROR"
    assert missing_name.fields["code"] == "INVALID_ARGS"

    valid = config_validate(path=str(proj), ctx=AUDITOR)
    assert valid.profile == "OUT-WORK", valid.to_text()
    assert valid.fields["valid"] is True
    assert valid.fields["entries"] == 52
    assert valid.fields["known"] == 52
    assert valid.fields["errors"] == []

    after = {
        p.relative_to(tmp_path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in tmp_path.rglob("*")
        if p.is_file()
    }
    assert before == after, "read handlers must never write"


# ---------------------------------------------------------------------------
# Governed write: valid set / invalid rejection / reset / PULSE
# ---------------------------------------------------------------------------


def test_config_set_valid_persists_verifies_and_pulses(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    out = config_set(
        name="loops.claim_ttl_s", value=700, path=str(proj), ctx=EXECUTOR
    )
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["written"] is True
    assert out.fields["verified"] is True
    assert out.fields["value"] == 700
    assert out.fields["origin"] == "file"
    assert _config_file(ws).is_file()

    # Hot reload: the next read resolves the new value with no restart.
    got = config_get(name="loops.claim_ttl_s", path=str(proj), ctx=AUDITOR)
    assert got.fields["value"] == 700
    assert got.fields["origin"] == "file"
    assert got.fields["file_override"] is True

    # PULSE evidence landed in the project brain.
    from arqux.pulse import read_pulse_from_brain

    events = [
        e for e in read_pulse_from_brain(proj, limit=None)
        if e.get("kind") == "config_set"
    ]
    assert events, "config_set must record a PULSE event"
    assert "loops.claim_ttl_s" in events[-1].get("payload", "")
    assert "700" in events[-1].get("payload", "")


def test_config_set_rejections_write_nothing(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    cases = [
        ({"name": "no.such.param", "value": 1}, "UNKNOWN_PARAM"),
        ({"name": "loops.claim_ttl_s"}, "INVALID_ARGS"),
        ({"name": "loops.claim_ttl_s", "value": 700, "reset": True}, "INVALID_ARGS"),
        ({"name": "loops.claim_ttl_s", "value": "abc"}, "INVALID_VALUE"),
        ({"name": "loops.claim_ttl_s", "value": 5}, "INVALID_VALUE"),  # < min 10
        ({"name": "loops.claim_ttl_s", "value": 999999}, "INVALID_VALUE"),  # > max
        ({"name": "telemetry.enabled", "value": "maybe"}, "INVALID_VALUE"),
    ]
    for kwargs, code in cases:
        out = config_set(path=str(proj), ctx=EXECUTOR, **kwargs)
        assert out.profile == "OUT-ERROR", (kwargs, out.to_text())
        assert out.fields["code"] == code, (kwargs, out.fields)
    assert not _config_file(ws).exists(), "rejected sets must not create the file"
    got = config_get(name="loops.claim_ttl_s", path=str(proj), ctx=AUDITOR)
    assert got.fields["value"] == 600
    assert got.fields["origin"] == "default"


def test_config_set_reset_restores_inherited_value(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    config_set(name="loops.claim_ttl_s", value=700, path=str(proj), ctx=EXECUTOR)
    assert config_get(name="loops.claim_ttl_s", path=str(proj), ctx=AUDITOR).fields[
        "origin"
    ] == "file"

    reset = config_set(
        name="loops.claim_ttl_s", reset=True, path=str(proj), ctx=EXECUTOR
    )
    assert reset.profile == "OUT-WORK", reset.to_text()
    assert reset.fields["written"] is True
    assert reset.fields["origin"] == "env/default"
    assert reset.fields["value"] == 600

    got = config_get(name="loops.claim_ttl_s", path=str(proj), ctx=AUDITOR)
    assert got.fields["origin"] == "default"
    assert got.fields["file_override"] is False

    from arqux.config import file_values

    assert "loops.claim_ttl_s" not in file_values(str(proj))


@pytest.mark.parametrize(
    "name,value",
    [
        ("loops.claim_ttl_s", 777),
        ("remote.reply_timeout_s", 7.5),
        ("telemetry.enabled", True),
        ("onboarding.video_url", "https://example.com/demo.mp4"),
    ],
)
def test_config_set_roundtrip_types(
    tmp_path: Path, name: str, value: object
) -> None:
    ws, proj = _make_env(tmp_path)
    out = config_set(name=name, value=value, path=str(proj), ctx=EXECUTOR)
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["written"] is True
    got = config_get(name=name, path=str(proj), ctx=AUDITOR)
    assert got.fields["origin"] == "file"
    assert got.fields["value"] == value


def test_config_set_env_alias_precedence_survives_set_and_reset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws, proj = _make_env(tmp_path)
    monkeypatch.setenv("ARQUX_UI_CLIENT_GRACE", "42.5")
    name = "portal.client_grace_s"

    got = config_get(name=name, path=str(proj), ctx=AUDITOR)
    assert got.fields["origin"] == "env"
    assert got.fields["value"] == pytest.approx(42.5)

    config_set(name=name, value=20.0, path=str(proj), ctx=EXECUTOR)
    got = config_get(name=name, path=str(proj), ctx=AUDITOR)
    assert got.fields["origin"] == "file"
    assert got.fields["value"] == pytest.approx(20.0)

    config_set(name=name, reset=True, path=str(proj), ctx=EXECUTOR)
    got = config_get(name=name, path=str(proj), ctx=AUDITOR)
    assert got.fields["origin"] == "env"
    assert got.fields["value"] == pytest.approx(42.5)


# ---------------------------------------------------------------------------
# Role matrix (MUTATING deny / locked governor+review)
# ---------------------------------------------------------------------------


def test_config_set_auditor_and_anonymous_denied(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    for bad_ctx in (AUDITOR, ANONYMOUS):
        out = config_set(
            name="loops.claim_ttl_s", value=700, path=str(proj), ctx=bad_ctx
        )
        assert out.profile == "OUT-ERROR", bad_ctx.agent_id
        assert out.fields["code"] == "PERMISSION_DENIED"
    assert not _config_file(ws).exists()


def test_config_set_executor_allowed_on_editable(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    out = config_set(
        name="pagination.default_limit", value=100, path=str(proj), ctx=EXECUTOR
    )
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["written"] is True


def test_locked_param_requires_governor_and_review(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    name = "security.max_clock_skew_s"

    # Executor cannot even preview a locked parameter.
    denied = config_set(name=name, value=120, path=str(proj), ctx=EXECUTOR)
    assert denied.profile == "OUT-ERROR"
    assert denied.fields["code"] == "PERMISSION_DENIED"

    # Governor without review gets a non-writing preview.
    preview = config_set(name=name, value=120, path=str(proj), ctx=CTX)
    assert preview.profile == "OUT-WORK", preview.to_text()
    assert preview.fields["written"] is False
    assert preview.fields["requires_review"] is True
    assert preview.fields["destination"] == "config"
    assert preview.fields["preview_hash"]
    assert not _config_file(ws).exists()

    # Governor + review=true still previews; commit goes through review().
    reviewed = config_set(
        name=name, value=120, review=True, path=str(proj), ctx=CTX
    )
    assert reviewed.profile == "OUT-WORK"
    assert reviewed.fields["written"] is False
    assert not _config_file(ws).exists()


@pytest.mark.parametrize("decision,expected_code", [("approved", None), ("declined", "REVIEW_DECLINED")])
def test_locked_review_commit_and_decline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    decision: str,
    expected_code: str | None,
) -> None:
    ws, proj = _make_env(tmp_path)
    name = "security.max_clock_skew_s"
    args = {
        "name": name,
        "value": 120,
        "reset": False,
        "override": False,
        "review": True,
        "path": str(proj),
    }
    preview = config_set(name=name, value=120, review=True, path=str(proj), ctx=CTX)
    assert preview.fields["written"] is False

    async def fake_ask(message: str, subject: str | None = None) -> str:
        assert subject == "config"
        return decision

    monkeypatch.setattr(behavior, "_ask", fake_ask)
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "governor")

    out = asyncio.run(review(preview, CTX, args))
    if expected_code is None:
        assert out.profile == "OUT-WORK", out.to_text()
        assert out.fields["written"] is True
        assert out.fields["verified"] is True
        assert out.fields["value"] == 120
        assert out.fields["origin"] == "file"
        assert "config" in _pulse_kinds(proj) or "config_set" in _pulse_kinds(proj)
    else:
        assert out.profile == "OUT-ERROR"
        assert out.fields["code"] == expected_code
        assert not _config_file(ws).exists()


def test_review_commit_rejects_stale_preview(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws, proj = _make_env(tmp_path)
    args = {
        "name": "security.max_clock_skew_s",
        "value": 120,
        "reset": False,
        "override": False,
        "review": True,
        "path": str(proj),
    }
    preview = config_set(
        name="security.max_clock_skew_s", value=120, review=True,
        path=str(proj), ctx=CTX,
    )
    # Tamper with the live file after the preview: fingerprint must change.
    config_set(name="loops.claim_ttl_s", value=650, path=str(proj), ctx=EXECUTOR)

    async def fake_ask(message: str, subject: str | None = None) -> str:
        return "approved"

    monkeypatch.setattr(behavior, "_ask", fake_ask)
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "governor")
    out = asyncio.run(review(preview, CTX, args))
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "STALE_REVIEW"
    # The tampered param still holds its own value; skew was never written.
    assert config_get(
        name="security.max_clock_skew_s", path=str(proj), ctx=AUDITOR
    ).fields["origin"] == "default"


# ---------------------------------------------------------------------------
# Retroactive-limit guard (CA-12)
# ---------------------------------------------------------------------------


def test_retroactive_limit_requires_override_and_warns_in_pulse(
    tmp_path: Path,
) -> None:
    ws, proj = _make_env(tmp_path)
    name = "identity.max_bytes"
    # Seeded identities are 6-11KB; 2048 is the schema minimum → violation.
    denied = config_set(name=name, value=2048, path=str(proj), ctx=EXECUTOR)
    assert denied.profile == "OUT-ERROR"
    assert denied.fields["code"] == "RETROACTIVE_LIMIT"
    assert "override" in denied.message.lower() or "override" in str(
        denied.fields
    ).lower()
    assert not _config_file(ws).exists()

    applied = config_set(
        name=name, value=2048, override=True, path=str(proj), ctx=EXECUTOR
    )
    assert applied.profile == "OUT-WORK", applied.to_text()
    assert applied.fields["written"] is True
    assert applied.fields["retro_warning"]

    from arqux.pulse import read_pulse_from_brain

    events = [
        e for e in read_pulse_from_brain(proj, limit=None)
        if e.get("kind") == "config_set"
    ]
    assert events
    payload = events[-1].get("payload", "")
    assert "override=true" in payload
    assert "retro=" in payload and "identity" in payload

    # A ceiling above every existing artifact writes without override.
    ok = config_set(name=name, value=20000, path=str(proj), ctx=EXECUTOR)
    assert ok.profile == "OUT-WORK", ok.to_text()
    assert ok.fields["retro_warning"] == ""


# ---------------------------------------------------------------------------
# Concurrency, orphans, schema drift, hot reload
# ---------------------------------------------------------------------------


def test_concurrent_sets_serialize_under_file_lock(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)

    def _set(name: str, value: int):
        return config_set(name=name, value=value, path=str(proj), ctx=EXECUTOR)

    for _ in range(3):
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(_set, "loops.claim_ttl_s", 610 + _),
                pool.submit(_set, "pagination.default_limit", 60 + _),
            ]
            results = [f.result() for f in futures]
        assert all(r.profile == "OUT-WORK" for r in results), [
            r.to_text() for r in results
        ]
        assert all(r.fields["written"] is True for r in results)

    assert config_get(
        name="loops.claim_ttl_s", path=str(proj), ctx=AUDITOR
    ).fields["value"] in (610, 611, 612)
    assert config_get(
        name="pagination.default_limit", path=str(proj), ctx=AUDITOR
    ).fields["value"] in (60, 61, 62)
    # Both overrides coexist in the file — no lost update.
    from arqux.config import file_values

    overrides = file_values(str(proj))
    assert "loops.claim_ttl_s" in overrides
    assert "pagination.default_limit" in overrides


def test_orphan_and_unknown_schema_version_tolerated(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    # Seed the live file, then inject an orphan CFG + drift schema_version.
    config_set(name="loops.claim_ttl_s", value=700, path=str(proj), ctx=EXECUTOR)
    target = _config_file(ws)
    text = target.read_text(encoding="utf-8")
    anchor = "CFG:loops.claim_ttl_s{"
    idx = text.index(anchor)
    eol = text.index("\n", idx)
    injected = (
        text[:eol]
        + '\nCFG:bogus.orphan{type:"int", value:5, editable:true, locked:false,'
        ' hot_reload:true, description:"test orphan"}'
        + text[eol:]
    ).replace('schema_version:"1.0.0"', 'schema_version:"9.9.9"', 1)
    from arqux.cortex.atomic import atomic_write_text, config_write_scope

    with config_write_scope(target):
        atomic_write_text(injected, str(target))

    listed = config_list(path=str(proj), ctx=AUDITOR)
    assert "bogus.orphan" in listed.fields["orphans"]
    assert listed.fields["schema_version"] == "9.9.9"
    # Known params still resolve (tolerant forward load).
    assert config_get(
        name="loops.claim_ttl_s", path=str(proj), ctx=AUDITOR
    ).fields["value"] == 700

    valid = config_validate(path=str(proj), ctx=AUDITOR)
    assert valid.fields["valid"] is True
    assert "bogus.orphan" in valid.fields["orphans"]
    assert valid.fields["schema_supported"] is False
    assert any("schema_version" in w for w in valid.fields["warnings"])


def test_validate_flags_out_of_range_file_value(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    config_set(name="loops.claim_ttl_s", value=700, path=str(proj), ctx=EXECUTOR)
    target = _config_file(ws)
    text = target.read_text(encoding="utf-8")
    # Corrupt the stored value below the schema minimum (bypass config.set).
    text = text.replace('value:700', 'value:5', 1)
    from arqux.cortex.atomic import atomic_write_text, config_write_scope

    with config_write_scope(target):
        atomic_write_text(text, str(target))

    valid = config_validate(path=str(proj), ctx=AUDITOR)
    assert valid.fields["valid"] is False
    assert any("loops.claim_ttl_s" in e for e in valid.fields["errors"])
    # The loader fails closed on the same file.
    got = config_get(name="loops.claim_ttl_s", path=str(proj), ctx=AUDITOR)
    assert got.profile == "OUT-ERROR"
    assert got.fields["code"] == "CONFIG_INVALID"


def test_hot_reload_same_second_size_change(tmp_path: Path) -> None:
    ws, proj = _make_env(tmp_path)
    config_set(name="loops.claim_ttl_s", value=700, path=str(proj), ctx=EXECUTOR)
    config_set(name="loops.claim_ttl_s", value=701, path=str(proj), ctx=EXECUTOR)
    # Same digit count → same file size; mtime may collide within a second.
    # _write_change calls config.reload(), so the read must be fresh.
    got = config_get(name="loops.claim_ttl_s", path=str(proj), ctx=AUDITOR)
    assert got.fields["value"] == 701


# ---------------------------------------------------------------------------
# Anti-bypass: .arqux/config.cortex is read-only outside config.set (T-3.3)
# ---------------------------------------------------------------------------


def test_config_cortex_rejects_direct_governed_writes(tmp_path: Path) -> None:
    """guard_config_write covers cortex.write / entry ops / raw atomic writes."""
    from arqux.core.state._crud import cortex_write, crud_add
    from arqux.cortex.atomic import AtomicWriteError, atomic_write_text

    ws, proj = _make_env(tmp_path)
    config_set(name="loops.claim_ttl_s", value=700, path=str(proj), ctx=EXECUTOR)
    target = _config_file(ws)
    before = target.read_text(encoding="utf-8")

    # Raw atomic write is rejected before any byte lands.
    with pytest.raises(AtomicWriteError, match="config.set"):
        atomic_write_text(before.replace("700", "800", 1), str(target))

    # cortex_write (full-file governed path) propagates the guard error.
    with pytest.raises(AtomicWriteError, match="config.set"):
        cortex_write(target, before.replace("700", "800", 1))

    # Entry-level add reaches the atomic layer and returns an error dict —
    # CFG names are dotted, so selector-based update/delete cannot even
    # address them; add is the remaining entry-level bypass attempt.
    added = crud_add(
        target, "$1", "CFG", "injected.param",
        {"type": "int", "value": 1, "editable": True, "locked": False,
         "hot_reload": True, "description": "bypass attempt"},
    )
    assert "error" in added
    assert "config.set" in str(added["error"])
    assert "non_bypassable" in added
    assert target.read_text(encoding="utf-8") == before


def test_config_cortex_scope_is_exact_target_only(tmp_path: Path) -> None:
    """config_write_scope authorizes only the path it names."""
    from arqux.cortex.atomic import AtomicWriteError, atomic_write_text, config_write_scope

    ws, proj = _make_env(tmp_path)
    config_set(name="loops.claim_ttl_s", value=700, path=str(proj), ctx=EXECUTOR)
    target = _config_file(ws)
    other = ws / ".arqux" / "scratch.cortex"

    # A scope for a different file does not unlock config.cortex.
    with config_write_scope(other), pytest.raises(AtomicWriteError, match="config.set"):
        atomic_write_text("x", str(target))
    # ...but the scoped file itself writes fine.
    with config_write_scope(other):
        atomic_write_text("x", str(other))
    assert other.read_text(encoding="utf-8")

    # Non-config .cortex files are unaffected by the guard entirely.
    atomic_write_text("plain", str(other))
    assert "plain" in other.read_text(encoding="utf-8")


def test_config_set_still_writes_through_guard(tmp_path: Path) -> None:
    """The governed path itself is unaffected by guard_config_write."""
    ws, proj = _make_env(tmp_path)
    out = config_set(name="loops.claim_ttl_s", value=700, path=str(proj), ctx=EXECUTOR)
    assert out.profile == "OUT-WORK" and out.fields["written"] is True
    # First-seed materialization + override both pass the scoped guard.
    assert _config_file(ws).is_file()


# ---------------------------------------------------------------------------
# Registry / tier / permission contract
# ---------------------------------------------------------------------------


def test_config_handlers_registry_tier_and_permission_contract() -> None:
    for name in ("config.list", "config.get", "config.set", "config.validate"):
        assert name in REGISTRY
        assert _tier_of(name) == "FULL"
        assert name not in GOVERNOR_ONLY
    assert "config.set" in MUTATING_HANDLERS
    for name in ("config.list", "config.get", "config.validate"):
        assert name not in MUTATING_HANDLERS
    assert REGISTRY["config.set"].fn is config_set
    assert REGISTRY["config.list"].fn is config_list
    assert REGISTRY["config.get"].fn is config_get
    assert REGISTRY["config.validate"].fn is config_validate
