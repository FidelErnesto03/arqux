"""Declarative runtime-configuration schema (CYCLE-26 / BLP-024).

Single source of truth for every adjustable runtime parameter. The governed
store ``.arqux/config.cortex`` carries one ``CFG:<dotted.name>`` entry per
parameter with ``type``/``default``/``value``/bounds/``editable``/``locked``/
``hot_reload``/``env``/``description``; this module mirrors those declarations
in code so ``config.set`` can validate writes and the loader can resolve
``file > env runtime > default`` without trusting file-invented parameters.

Scope: flat global, universal for every session in the workspace (T-1.2).
Domains ``voice.*`` and ``comms.*`` are intentionally absent — they remain an
env-only exception (decision T-1.2). Secrets never appear here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "1.0.0"
CONFIG_FILENAME = "config.cortex"
KIND = "config"

_TYPES = ("int", "float", "bool", "str")


class ConfigSchemaError(ValueError):
    """Raised when a value violates the declarative schema."""


@dataclass(frozen=True)
class ParamSpec:
    """One adjustable runtime parameter."""

    name: str
    type: str
    default: Any
    minimum: float | None = None
    maximum: float | None = None
    max_length: int | None = None
    editable: bool = True
    locked: bool = False
    hot_reload: bool = True
    env: str = ""
    description: str = ""

    @property
    def domain(self) -> str:
        return self.name.split(".", 1)[0]


def _p(
    name: str,
    type_: str,
    default: Any,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
    max_length: int | None = None,
    editable: bool = True,
    locked: bool = False,
    hot_reload: bool = True,
    env: str = "",
    description: str = "",
) -> ParamSpec:
    return ParamSpec(
        name=name,
        type=type_,
        default=default,
        minimum=minimum,
        maximum=maximum,
        max_length=max_length,
        editable=editable,
        locked=locked,
        hot_reload=hot_reload,
        env=env,
        description=description,
    )


# ---------------------------------------------------------------------------
# Parameter registry — mirrors the CFG:* seed in templates/config.cortex.
# Order inside each domain is alphabetical by parameter name.
# ---------------------------------------------------------------------------

_PARAMS: tuple[ParamSpec, ...] = (
    # -- identity ---------------------------------------------------------
    _p("identity.max_bytes", "int", 12288, minimum=2048, maximum=1048576,
       description="Max bytes for .arqux/identities/<id>.cortex contract files"),
    _p("identity.max_lines", "int", 200, minimum=20, maximum=2000,
       description="Max lines for identity contract files"),
    # -- session ----------------------------------------------------------
    _p("session.max_ses_bytes", "int", 4096, minimum=512, maximum=65536,
       description="Max bytes per SES pulse entry"),
    _p("session.max_active_participants", "int", 32, minimum=1, maximum=256,
       description="Max active participants per session"),
    _p("session.retention_older_than_days", "int", 30, minimum=1, maximum=3650,
       description="Session retention horizon in days for hygiene sweeps"),
    # -- learning ---------------------------------------------------------
    _p("learning.max_candidates", "int", 10, minimum=1, maximum=100,
       description="Max learning candidates kept per scan"),
    _p("learning.min_sessions_for_lng", "int", 2, minimum=1, maximum=100,
       description="Min sessions before a pattern may become a lesson"),
    _p("learning.min_occurrences", "int", 2, minimum=1, maximum=100,
       description="Min occurrences required for lesson elevation"),
    _p("learning.min_confidence", "float", 0.7, minimum=0.0, maximum=1.0,
       description="Min confidence score for lesson elevation"),
    _p("learning.ttl_cycles", "int", 30, minimum=1, maximum=1000,
       description="Lesson time-to-live measured in cycles"),
    # -- loops ------------------------------------------------------------
    _p("loops.max_attempts_per_blueprint", "int", 3, minimum=1, maximum=20,
       description="Max execution attempts per blueprint"),
    _p("loops.max_blueprints_per_validation", "int", 5, minimum=1, maximum=50,
       description="Max blueprints validated per validation pass"),
    _p("loops.blueprints_per_window", "int", 3, minimum=1, maximum=20,
       description="Max blueprint claims per rate-limit window"),
    _p("loops.window_seconds", "int", 20, minimum=1, maximum=3600,
       description="Rate-limit window for blueprint claims in seconds"),
    _p("loops.max_verification_loops", "int", 3, minimum=1, maximum=20,
       description="Max verification loops per blueprint"),
    _p("loops.default_max_attempts", "int", 3, minimum=1, maximum=20,
       description="Default max attempts when a loop declares none"),
    _p("loops.max_retries", "int", 3, minimum=0, maximum=20,
       description="Max retries for transient loop failures"),
    _p("loops.max_ambiguous_candidates", "int", 20, minimum=1, maximum=200,
       description="Max ambiguous candidates surfaced per loop step"),
    _p("loops.claim_ttl_s", "int", 600, minimum=10, maximum=86400,
       description="Seconds a surfaced loop claim stays valid"),
    _p("loops.wake_claim_ttl_s", "int", 120, minimum=5, maximum=3600,
       description="Seconds a wake drain-claim marker stays valid"),
    _p("loops.max_text", "int", 500, minimum=50, maximum=100000,
       description="Max characters kept for loop text fields"),
    # -- pagination -------------------------------------------------------
    _p("pagination.default_limit", "int", 50, minimum=1, maximum=500,
       description="Default page size for list handlers"),
    _p("pagination.cortex_list_limit", "int", 50, minimum=1, maximum=500,
       description="Cortex entry list page size"),
    _p("pagination.handler_limit", "int", 50, minimum=1, maximum=500,
       description="handler.list page size"),
    # -- pulse ------------------------------------------------------------
    _p("pulse.keep_count", "int", 20, minimum=1, maximum=1000,
       description="Newest non-exempt PULSE entries always retained"),
    _p("pulse.keep_days", "int", 5, minimum=1, maximum=365,
       description="PULSE entries younger than N days always retained"),
    _p("pulse.sweep_at", "int", 40, minimum=5, maximum=100000,
       description="Auto-sweep triggers when total PULSE entries exceed this"),
    # -- remote -----------------------------------------------------------
    _p("remote.request_limit", "int", 65536, minimum=1024, maximum=16777216,
       description="Max bytes accepted for a remote request envelope"),
    _p("remote.reply_limit", "int", 262144, minimum=1024, maximum=67108864,
       description="Max bytes accepted for a remote reply envelope"),
    _p("remote.reply_timeout_s", "float", 10.0, minimum=0.5, maximum=120.0,
       description="Seconds to wait for a remote reply"),
    # -- rooms ------------------------------------------------------------
    _p("rooms.starting_grace_s", "float", 30.0, minimum=0.0, maximum=600.0,
       description="Grace seconds for a room in starting state"),
    _p("rooms.stop_grace_s", "float", 10.0, minimum=0.0, maximum=600.0,
       description="Grace seconds for a room in stopping state"),
    # -- bootstrap --------------------------------------------------------
    _p("bootstrap.identity_summary_cap", "int", 100, minimum=10, maximum=5000,
       description="Max characters of identity summary injected at bootstrap"),
    _p("bootstrap.lessons_top_n", "int", 5, minimum=1, maximum=50,
       description="Top N lessons surfaced at session bootstrap"),
    _p("bootstrap.lesson_min_chars", "int", 40, minimum=0, maximum=1000,
       description="Min chars for a lesson to surface at bootstrap"),
    _p("bootstrap.lessons_min_chars", "int", 40, minimum=0, maximum=1000,
       description="Min chars filter applied by the lessons handler"),
    # -- issues -----------------------------------------------------------
    _p("issues.title_max", "int", 120, minimum=10, maximum=500,
       description="Max characters for an issue title"),
    # -- timelog ----------------------------------------------------------
    _p("timelog.hygiene_stale_hours", "int", 8, minimum=1, maximum=168,
       description="Hours without progress before a timelog entry is stale"),
    _p("timelog.hygiene_max_elapsed_hours", "int", 12, minimum=1, maximum=720,
       description="Max elapsed hours a timelog entry may run before hygiene flags it"),
    # -- server -----------------------------------------------------------
    _p("server.max_error_description", "int", 60, minimum=10, maximum=2000,
       description="Max chars kept for error.description in OUT envelopes"),
    _p("server.max_error_hint", "int", 160, minimum=10, maximum=5000,
       description="Max chars kept for error.hint in OUT envelopes"),
    _p("server.max_error_expected", "int", 240, minimum=10, maximum=5000,
       description="Max chars kept for error.expected in OUT envelopes"),
    _p("server.max_error_contract", "int", 800, minimum=10, maximum=20000,
       description="Max chars kept for error.contract in OUT envelopes"),
    _p("server.max_error_reason", "int", 200, minimum=10, maximum=5000,
       description="Max chars kept for error.reason in OUT envelopes"),
    # -- portal (serve-ui process) ---------------------------------------
    _p("portal.snapshot_ttl_s", "float", 10.0, minimum=0.5, maximum=300.0,
       description="Seconds a portal snapshot stays fresh"),
    _p("portal.client_heartbeat_s", "float", 2.0, minimum=0.5, maximum=60.0,
       description="Seconds between portal client heartbeats"),
    _p("portal.client_stale_s", "float", 10.0, minimum=1.0, maximum=300.0,
       description="Seconds without heartbeat before a portal client is stale"),
    _p("portal.client_grace_s", "float", 15.0, minimum=0.0, maximum=3600.0,
       env="ARQUX_UI_CLIENT_GRACE",
       description="Grace seconds before a stale portal client is dropped"),
    _p("portal.max_prefs_bytes", "int", 262144, minimum=1024, maximum=10485760,
       description="Max bytes for persisted portal preferences"),
    # -- security ---------------------------------------------------------
    _p("security.max_clock_skew_s", "int", 300, minimum=0, maximum=3600,
       editable=False, locked=True,
       description="HMAC anti-replay clock skew tolerance in seconds; locked: governor plus review transport only"),
    # -- telemetry --------------------------------------------------------
    _p("telemetry.enabled", "bool", False, env="ARQUX_TELEMETRY",
       description="Opt-in handler telemetry toggle"),
    _p("telemetry.dir", "str", "", max_length=4096, env="ARQUX_TELEMETRY_DIR",
       description="Directory for telemetry records; empty uses the default location"),
    _p("telemetry.max_bytes", "int", 5242880, minimum=1024, maximum=104857600,
       env="ARQUX_TELEMETRY_MAX_BYTES",
       description="Max bytes retained by the telemetry store"),
    # -- onboarding -------------------------------------------------------
    _p("onboarding.video_url", "str", "", max_length=2048,
       env="ARQUX_ONBOARDING_VIDEO_URL",
       description="Optional onboarding video URL shown in the portal"),
)

PARAMS: dict[str, ParamSpec] = {p.name: p for p in _PARAMS}

# Domains rendered as grouped sections inside config.cortex.
SECTION_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("IDENTITY", ("identity",)),
    ("SESSION", ("session",)),
    ("LEARNING", ("learning",)),
    ("LOOPS", ("loops",)),
    (
        "PLATFORM",
        ("pagination", "pulse", "remote", "rooms", "bootstrap", "issues",
         "timelog", "server"),
    ),
    ("EDGE", ("portal", "security", "telemetry", "onboarding")),
)


def param_names() -> list[str]:
    return sorted(PARAMS)


def spec_for(name: str) -> ParamSpec | None:
    return PARAMS.get(name)


def is_known(name: str) -> bool:
    return name in PARAMS


# ---------------------------------------------------------------------------
# Validation / coercion
# ---------------------------------------------------------------------------


def _coerce(spec: ParamSpec, raw: Any) -> Any:
    t = spec.type
    if t == "bool":
        if isinstance(raw, bool):
            return raw
        if isinstance(raw, str):
            low = raw.strip().lower()
            if low in ("true", "1", "yes", "on"):
                return True
            if low in ("false", "0", "no", "off"):
                return False
        raise ConfigSchemaError(
            f"{spec.name}: expected bool, got {raw!r}")
    if t == "int":
        if isinstance(raw, bool):
            raise ConfigSchemaError(
                f"{spec.name}: expected int, got bool {raw!r}")
        if isinstance(raw, int):
            value = raw
        elif isinstance(raw, float) and raw.is_integer():
            value = int(raw)
        elif isinstance(raw, str):
            try:
                value = int(raw.strip())
            except ValueError as exc:
                raise ConfigSchemaError(
                    f"{spec.name}: expected int, got {raw!r}") from exc
        else:
            raise ConfigSchemaError(
                f"{spec.name}: expected int, got {type(raw).__name__}")
    elif t == "float":
        if isinstance(raw, bool):
            raise ConfigSchemaError(
                f"{spec.name}: expected float, got bool {raw!r}")
        if isinstance(raw, (int, float)):
            value = float(raw)
        elif isinstance(raw, str):
            try:
                value = float(raw.strip())
            except ValueError as exc:
                raise ConfigSchemaError(
                    f"{spec.name}: expected float, got {raw!r}") from exc
        else:
            raise ConfigSchemaError(
                f"{spec.name}: expected float, got {type(raw).__name__}")
    elif t == "str":
        if not isinstance(raw, str):
            raise ConfigSchemaError(
                f"{spec.name}: expected str, got {type(raw).__name__}")
        value = raw
    else:  # pragma: no cover - registry invariant
        raise ConfigSchemaError(f"{spec.name}: unknown schema type {t!r}")

    if t in ("int", "float"):
        if spec.minimum is not None and value < spec.minimum:
            raise ConfigSchemaError(
                f"{spec.name}: {value!r} below minimum {spec.minimum}")
        if spec.maximum is not None and value > spec.maximum:
            raise ConfigSchemaError(
                f"{spec.name}: {value!r} above maximum {spec.maximum}")
    if t == "str" and spec.max_length is not None and len(value) > spec.max_length:
        raise ConfigSchemaError(
            f"{spec.name}: length {len(value)} above max_length "
            f"{spec.max_length}")
    return value


def validate_value(name: str, raw: Any) -> Any:
    """Coerce and bounds-check *raw* for parameter *name*.

    Raises :class:`ConfigSchemaError` for unknown names or invalid values.
    """
    spec = spec_for(name)
    if spec is None:
        raise ConfigSchemaError(f"unknown config parameter: {name!r}")
    return _coerce(spec, raw)


def default_for(name: str) -> Any:
    spec = spec_for(name)
    if spec is None:
        raise ConfigSchemaError(f"unknown config parameter: {name!r}")
    return spec.default


# ---------------------------------------------------------------------------
# Seed rendering — produces the body of templates/config.cortex (the $INTEGRITY
# seal is injected by arqux.security.seal_cortex_text at write time).
# ---------------------------------------------------------------------------


def _scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return repr(value)


def _entry_line(spec: ParamSpec) -> str:
    # Sparse-override semantics: the seed carries NO ``value`` attribute — an
    # absent value means the parameter inherits env > default. ``config.set``
    # materializes ``value`` only for parameters explicitly overridden, which
    # keeps the runtime env alias reachable (precedence file > env > default).
    parts = [
        f'type:"{spec.type}"',
        f"default:{_scalar(spec.default)}",
    ]
    if spec.type in ("int", "float"):
        if spec.minimum is not None:
            parts.append(f"min:{_scalar(spec.minimum)}")
        if spec.maximum is not None:
            parts.append(f"max:{_scalar(spec.maximum)}")
    if spec.type == "str" and spec.max_length is not None:
        parts.append(f"max_len:{spec.max_length}")
    parts.append(f"editable:{'true' if spec.editable else 'false'}")
    parts.append(f"locked:{'true' if spec.locked else 'false'}")
    parts.append(f"hot_reload:{'true' if spec.hot_reload else 'false'}")
    parts.append(f'env:{_scalar(spec.env)}')
    parts.append(f'description:{_scalar(spec.description)}')
    return f"CFG:{spec.name}{{{', '.join(parts)}}}"


def render_seed() -> str:
    """Render the config.cortex seed body (no $INTEGRITY header)."""
    lines: list[str] = [
        "$0",
        "",
        'ARQX:arqx_contract{type:"attrs", weight:"B", focus:"value", fields:"value:any?", desc:"ArqUX ARQX entry", open:true}',
        "$0:format{cortex:1.0, encoding:UTF-8}",
        "",
        "# -- $0: GLOSSARY --",
        "# Sigil | Name | Type | Risk | Description",
        "# ARQX   | artifact   | attrs      | B | Semantic       | ArqUX artifact metadata",
        "# CFG    | config     | attrs      | M | Working        | Runtime configuration parameter",
        "# IDN    | identity   | attrs      | B | Semantic       | Identity descriptor",
        "",
        "# Canonical sigil declarations (codec-cortex 0.5.0+ compliance)",
        'ARQX:arqx_contract{type:"attrs", weight:"B", focus:"value", fields:"value:any?", desc:"ArqUX ARQX entry", open:true}',
        'IDN:idn_contract{type:"attrs", weight:"B", focus:"value", fields:"value:any?", desc:"Identity descriptor", layer:"Semantic", open:true}',
        'CFG:cfg_contract{type:"attrs", weight:"M", focus:"name", fields:"name:text|value:any?", desc:"Runtime configuration parameter", layer:"Working", open:true}',
        "",
        "",
        "$19: ARQUX METADATA",
        "",
        'ARQX:artifact{level:2, name:"config", usage:"runtime", kind:"native"}',
        "",
        "$1: FILE IDENTITY",
        "",
        'IDN:runtime_config{name:"arqux_runtime_config", version:"1.0.0", schema_version:"1.0.0", status:"current"}',
        "",
    ]
    section_index = 2
    for title, domains in SECTION_GROUPS:
        lines.append(f"${section_index}: {title}")
        lines.append("")
        first_domain = True
        for domain in domains:
            specs = [
                p for p in _PARAMS if p.domain == domain
            ]
            if not specs:
                continue
            if not first_domain:
                lines.append("")
            first_domain = False
            lines.append(f"# -- {domain} --")
            for spec in specs:
                lines.append(_entry_line(spec))
        lines.append("")
        lines.append("")
        section_index += 1
    return "\n".join(lines).rstrip() + "\n"
