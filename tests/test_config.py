"""Tests for the runtime configuration loader (CYCLE-26 / BLP-024)."""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

import pytest

from arqux import config, config_schema, template_store
from arqux.config import ConfigError


@pytest.fixture(autouse=True)
def _clean_config_caches():
    config.reload()
    yield
    config.reload()


def _make_workspace(tmp_path: Path) -> Path:
    """Minimal workspace root: .arqux/meta-brain.cortex marks the boundary."""
    arqux = tmp_path / ".arqux"
    arqux.mkdir(parents=True)
    (arqux / "meta-brain.cortex").write_text("$0\n", encoding="utf-8")
    return tmp_path


def _write_config(ws: Path, body: str) -> Path:
    path = ws / ".arqux" / "config.cortex"
    path.write_text(body, encoding="utf-8")
    return path


def _seed_with_value(param: str, value: str) -> str:
    """Render the packaged seed and inject ``value:<value>`` into *param*."""
    body = config_schema.render_seed()
    marker = f"CFG:{param}{{"
    idx = body.index(marker)
    brace = body.index("{", idx)
    # Insert value right after the opening brace.
    return body[: brace + 1] + f"value:{value}, " + body[brace + 1 :]


# ---------------------------------------------------------------------------
# Precedence: file > env > default
# ---------------------------------------------------------------------------


def test_default_when_nothing_set(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    res = config.resolve("identity.max_bytes", ws)
    assert res.value == 12288
    assert res.origin == "default"


def test_env_beats_default(tmp_path: Path, monkeypatch) -> None:
    ws = _make_workspace(tmp_path)
    monkeypatch.setenv("ARQUX_TELEMETRY_MAX_BYTES", "52428800")
    res = config.resolve("telemetry.max_bytes", ws)
    assert res.value == 52428800
    assert res.origin == "env"


def test_file_beats_env_and_default(tmp_path: Path, monkeypatch) -> None:
    ws = _make_workspace(tmp_path)
    _write_config(ws, _seed_with_value("identity.max_bytes", "9999"))
    monkeypatch.setenv("ARQUX_TELEMETRY_MAX_BYTES", "52428800")
    res = config.resolve("identity.max_bytes", ws)
    assert res.value == 9999
    assert res.origin == "file"


def test_sparse_seed_has_no_file_values(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    _write_config(ws, config_schema.render_seed())
    assert config.file_values(ws) == {}
    res = config.resolve("session.max_ses_bytes", ws)
    assert res.origin == "default"
    assert res.value == 4096


# ---------------------------------------------------------------------------
# Packaged fallback
# ---------------------------------------------------------------------------


def test_packaged_fallback_without_workspace_file(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)  # no config.cortex
    path = config.config_path(ws)
    assert path.name == "config.cortex"
    assert "templates" in path.parts
    res = config.resolve("loops.claim_ttl_s", ws)
    assert res.value == 600
    assert res.origin == "default"


# ---------------------------------------------------------------------------
# Cache: (mtime_ns, size) invalidation
# ---------------------------------------------------------------------------


def test_cache_invalidates_on_size_change(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    _write_config(ws, _seed_with_value("identity.max_bytes", "9999"))
    assert config.get("identity.max_bytes", ws) == 9999
    # Rewrite with a different-size value; no reload() call.
    _write_config(ws, _seed_with_value("identity.max_bytes", "12345"))
    assert config.get("identity.max_bytes", ws) == 12345


def test_cache_same_second_different_size(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    cfg = _write_config(ws, _seed_with_value("identity.max_bytes", "9999"))
    first = config.get("identity.max_bytes", ws)
    assert first == 9999
    # Same-second rewrite, different size -> must not serve stale value.
    _write_config(ws, _seed_with_value("identity.max_bytes", "12345"))
    os.utime(cfg, ns=(time.time_ns(), time.time_ns()))
    assert config.get("identity.max_bytes", ws) == 12345


def test_reload_clears_cache(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    _write_config(ws, _seed_with_value("identity.max_bytes", "9999"))
    assert config.get("identity.max_bytes", ws) == 9999
    _write_config(ws, _seed_with_value("identity.max_bytes", "5555"))
    # Force stale cache entry then reload.
    config.reload()
    assert config.get("identity.max_bytes", ws) == 5555


# ---------------------------------------------------------------------------
# Fail-mode
# ---------------------------------------------------------------------------


def test_invalid_file_value_fails_closed(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    _write_config(ws, _seed_with_value("pulse.keep_count", "99999"))
    with pytest.raises(ConfigError, match="CONFIG_INVALID"):
        config.get("pulse.keep_count", ws)


def test_invalid_file_type_fails_closed(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    _write_config(ws, _seed_with_value("identity.max_bytes", '"abc"'))
    with pytest.raises(ConfigError):
        config.get("identity.max_bytes", ws)


def test_invalid_env_value_fails_closed(tmp_path: Path, monkeypatch) -> None:
    ws = _make_workspace(tmp_path)
    monkeypatch.setenv("ARQUX_TELEMETRY_MAX_BYTES", "not-a-number")
    with pytest.raises(ConfigError, match="layer=env"):
        config.get("telemetry.max_bytes", ws)


def test_unknown_param_raises(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    with pytest.raises(ConfigError, match="unknown config parameter"):
        config.get("bogus.param", ws)


# ---------------------------------------------------------------------------
# Orphans and schema_version (forward tolerance)
# ---------------------------------------------------------------------------


def test_orphan_cfg_ignored_with_warning(tmp_path: Path, caplog) -> None:
    ws = _make_workspace(tmp_path)
    body = config_schema.render_seed().replace(
        "CFG:identity.max_lines{",
        'CFG:future.param{type:"int", default:1, value:5}\n'
        "CFG:identity.max_lines{",
        1,
    )
    _write_config(ws, body)
    with caplog.at_level(logging.WARNING, logger="arqux.config"):
        assert config.get("identity.max_bytes", ws) == 12288
    assert "future.param" in caplog.text
    assert config.orphans(ws) == ["future.param"]


def test_schema_version_mismatch_warns_but_loads(
    tmp_path: Path, caplog
) -> None:
    ws = _make_workspace(tmp_path)
    body = config_schema.render_seed().replace(
        'schema_version:"1.0.0"', 'schema_version:"9.9.9"', 1
    )
    _write_config(ws, body)
    with caplog.at_level(logging.WARNING, logger="arqux.config"):
        assert config.get("identity.max_bytes", ws) == 12288
    assert "schema_version" in caplog.text
    assert config.schema_version(ws) == "9.9.9"


# ---------------------------------------------------------------------------
# Type coercion roundtrip
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name,raw,expected",
    [
        ("identity.max_bytes", "16384", 16384),
        ("learning.min_confidence", "0.5", 0.5),
        ("remote.reply_timeout_s", 5, 5.0),
        ("telemetry.enabled", "true", True),
        ("telemetry.enabled", "1", True),
        ("telemetry.enabled", "false", False),
        ("onboarding.video_url", "https://example.com/v.mp4",
         "https://example.com/v.mp4"),
    ],
)
def test_value_coercion(name: str, raw: object, expected: object) -> None:
    assert config_schema.validate_value(name, raw) == expected


@pytest.mark.parametrize(
    "name,raw",
    [
        ("identity.max_bytes", True),       # bool is not int
        ("identity.max_bytes", 1.5),        # non-integral float
        ("learning.min_confidence", 1.5),   # above max
        ("identity.max_bytes", 100),        # below min
        ("telemetry.enabled", "maybe"),     # invalid bool
        ("onboarding.video_url", 42),       # str param rejects int
    ],
)
def test_value_rejection(name: str, raw: object) -> None:
    with pytest.raises(config_schema.ConfigSchemaError):
        config_schema.validate_value(name, raw)


def test_every_default_validates() -> None:
    """Schema self-check: every registered default passes its own rules."""
    for name, spec in config_schema.PARAMS.items():
        assert config_schema.validate_value(name, spec.default) == spec.default


def test_locked_and_editable_flags() -> None:
    spec = config_schema.spec_for("security.max_clock_skew_s")
    assert spec is not None
    assert spec.locked is True
    assert spec.editable is False
    editable = [p for p in config_schema.PARAMS.values() if p.editable]
    assert len(editable) == len(config_schema.PARAMS) - 1


def test_env_aliases_declared() -> None:
    aliases = {
        p.name: p.env for p in config_schema.PARAMS.values() if p.env
    }
    assert aliases == {
        "portal.client_grace_s": "ARQUX_UI_CLIENT_GRACE",
        "telemetry.enabled": "ARQUX_TELEMETRY",
        "telemetry.dir": "ARQUX_TELEMETRY_DIR",
        "telemetry.max_bytes": "ARQUX_TELEMETRY_MAX_BYTES",
        "onboarding.video_url": "ARQUX_ONBOARDING_VIDEO_URL",
    }


# ---------------------------------------------------------------------------
# Seed <-> schema consistency (CA-02)
# ---------------------------------------------------------------------------


def test_seed_matches_schema_params() -> None:
    from arqux.cortex.reader import cortex_to_dict

    doc = cortex_to_dict(config_schema.render_seed())
    names = {
        e["name"]
        for s in doc["sections"]
        for e in s.get("entries", [])
        if e.get("sigil") == "CFG" and e.get("name") != "cfg_contract"
    }
    assert names == set(config_schema.PARAMS)


def test_packaged_template_seed_matches_schema() -> None:
    res = template_store.resolve("config", source="packaged")
    from arqux.cortex.reader import cortex_to_dict

    doc = cortex_to_dict(res.content)
    names = {
        e["name"]
        for s in doc["sections"]
        for e in s.get("entries", [])
        if e.get("sigil") == "CFG" and e.get("name") != "cfg_contract"
    }
    assert names == set(config_schema.PARAMS)

def test_get_is_a_thin_wrapper_of_resolve(tmp_path: Path) -> None:
    """BLP-025 T-3.1: one read API — get must equal resolve().value for all params."""
    config.reload()
    for name in config_schema.param_names():
        assert config.get(name, path=tmp_path) == config.resolve(name, path=tmp_path).value, name
