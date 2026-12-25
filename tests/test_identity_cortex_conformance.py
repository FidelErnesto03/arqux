"""IDENTITY-CORTEX 1.0 — executable conformance vectors and gate.

Normative source: docs/es/especificacion/identidad-canon.md.

Every code below is cited in §8 of the canon. Vectors are conformant and
non-conformant texts; the seven packaged identities must also pass the gate.
"""

from __future__ import annotations

import contextlib
import os
import re
import tempfile
from pathlib import Path

from arqux.core.state._crud import cortex_verify
from arqux.cortex.codec_compat import verify_text

ROOT = Path(__file__).resolve().parents[1]
IDENTITIES_DIR = ROOT / "src" / "arqux" / "identities"

SIGIL_LINE_RX = re.compile(r"^([A-Z][A-Z0-9_]*):([A-Za-z0-9_.-]+)\{", re.M)
COMMENT_SIGIL_RX = re.compile(r"^#\s*([A-Z][A-Z0-9_]*)\s*\|", re.M)
ENTRY_RX = re.compile(r"^([A-Z][A-Z0-9_]*):([A-Za-z0-9_.-]+)\{", re.M)

PROHIBITED = (
    ("absolute home path", re.compile(r"/home/")),
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("token literal", re.compile(r"\b(?:sk|ghp|gho|xox[baprs])-[A-Za-z0-9]{12,}\b")),
)

EXPECTED_SECTIONS = [
    ("1", "IDENTITY"),
    ("2", "PURPOSE"),
    ("3", "AXIOMS"),
    ("4", "LIMITS"),
    ("5", "CAPABILITIES"),
    ("6", "LEARNING"),
    ("7", "PERSONALIZATION"),
    ("8", "VALIDATION"),
]

REQUIRED_SECTION_SIGILS = {
    "1": {"ARQX", "IDN"},
    "2": {"DESC"},
    "3": {"AXM"},
    "4": {"LIM"},
    "5": {"KNW"},
    "6": {"SKL"},
    "7": {"PRF"},
    "8": {"SKL"},
}

SPANISH_STOPWORDS = frozenset({
    "que", "para", "con", "por", "del", "los", "las", "una", "uno", "unos",
    "unas", "más", "pero", "sobre", "cuando", "donde", "todo", "esta", "este",
    "entre", "desde", "hasta", "también", "según", "sus", "arquitecto",
    "sesión", "decisión", "regla", "tarea", "ciclo", "cerebro", "conocimiento",
    "evidencia", "siempre", "nunca", "cada", "como", "hay", "está", "están",
    "puede", "debe", "deben", "aquí", "así", "porque", "aunque", "mientras",
    "dentro", "fuera", "antes", "después", "durante", "mediante", "través",
    "parte", "forma", "caso", "ejemplo", "nota", "importante", "soy", "eres",
    "agente", "usuario", "trabajo", "proyecto", "documento", "texto",
})

ALLOWED_LITERALS = ()

VALID_IDENTITY = """\
$0
$0:format{cortex:1.0, encoding:UTF-8}
ARQX:arqx_contract{type:"attrs", weight:"M", focus:"value", fields:"value:any?", desc:"ArqUX artifact metadata", open:true}
IDN:idn_contract{type:"attrs", weight:"B", focus:"name", fields:"name:text|role:text|group:text|purpose:text|master:text|version:text|status:text", desc:"Agent identity descriptor", open:true}
AXM:axm_contract{type:"attrs", weight:"H", focus:"name", fields:"name:text|body:text|status:text", desc:"Non-negotiable behavioral axiom", open:true}
LIM:lim_contract{type:"attrs", weight:"M", focus:"name", fields:"name:text|limit:text|scope:text|severity:text|status:text", desc:"Hard limit", open:true}
DESC:desc_contract{type:"attrs", weight:"B", focus:"name", fields:"name:text|body:text|status:text", desc:"Mission description", open:true}
KNW:knw_contract{type:"attrs", weight:"B", focus:"name", fields:"name:text|topic:text|content:text|status:text", desc:"Capability domain", open:true}
SKL:skl_contract{type:"attrs", weight:"M", focus:"name", fields:"name:text|body:text|status:text", desc:"Learning and validation policy", open:true}
PRF:prf_contract{type:"attrs", weight:"B", focus:"name", fields:"name:text|tone:text|language:text|verbosity:text|autonomy:text|output_profile:text|escalation:text|skills:text|context_budget:text|status:text", desc:"Personalizable role profile", open:true}

$1: IDENTITY

ARQX:artifact{level:1, name:"demo-agent", usage:"identity", kind:"native"}
IDN:demo-agent{name:"Demo Agent", role:"executor", group:"demo", purpose:"Demo agent used for conformance vectors of the IDENTITY-CORTEX 1.0 standard.", master:"the Architect", default_agent:"false", version:"1.0.0", status:"current"}

$2: PURPOSE

DESC:purpose{name:"purpose", body:"Demonstrates a compliant identity contract for conformance vectors and structural validation.", status:"current"}

$3: AXIOMS

AXM:architect_first{name:"architect_first", body:"The human is \\"the Architect\\": sole source of direction, vision and approval. Execute, suggest, inform and report; never decide for the Architect.", status:"current"}

$4: LIMITS

LIM:no_auto_commit{name:"no_auto_commit", limit:"Never commit, push or publish without explicit authorization from the Architect.", scope:"workspace", severity:"blocking", status:"current"}

$5: CAPABILITIES

KNW:demo_capability{name:"demo_capability", topic:"demo", content:"Demonstrates a capability contract without duplicated dominio.", status:"current"}

$6: LEARNING

SKL:learning_policy{name:"learning_policy", body:"Record lessons in brain $8 via identity.record; propose elevation only with Architect approval via identity.elevate; never auto-elevate AXM, LIM or KNW.", status:"current"}

$7: PERSONALIZATION

PRF:profile{name:"profile", tone:"direct, precise", language:"es", verbosity:"normal", autonomy:"governed", output_profile:"OUT-WORK", escalation:"halt and report to the Architect on ambiguity or failure", skills:"arqux", context_budget:"12000", status:"current"}

$8: VALIDATION

SKL:identity_validation{name:"identity_validation", body:"Exact sections $1-$8, self-contained $0, valid codec and cortex.verify, <=12288 bytes and <=200 lines, English prose with citable literals.", status:"current"}
"""


def _strip_integrity_header(text: str) -> str:
    return re.sub(r"\A# \$INTEGRITY:[^\n]*\n?", "", text)


def _section_blocks(text: str) -> list[tuple[str, str, str]]:
    matches = [
        m for m in re.finditer(r"^\$(\d+)\s*:\s*(.*)$", text, re.M)
        if m.group(1) != "0"
    ]
    blocks: list[tuple[str, str, str]] = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        blocks.append((m.group(1), m.group(2).strip(), text[m.end():end]))
    return blocks


def _glossary(text: str) -> str:
    m = re.search(r"^\$1\s*:", text, re.M)
    return text[: m.start()] if m else text


def _declared_sigils(text: str) -> set[str]:
    glue = _glossary(text)
    return {m.group(1) for m in SIGIL_LINE_RX.finditer(glue)} | {
        m.group(1) for m in COMMENT_SIGIL_RX.finditer(glue)
    }


def _used_sigils(text: str) -> set[str]:
    glue = _glossary(text)
    return {m.group(1) for m in ENTRY_RX.finditer(text[len(glue):])}


def _strip_literals(text: str) -> str:
    t = text.replace('\\"', '"')
    t = re.sub(r"```.*?```", "", t, flags=re.S)
    t = re.sub(r"`[^`]*`", "", t)
    for literal in ALLOWED_LITERALS:
        t = re.sub(re.escape(literal), "", t, flags=re.I)
    return t


def _spanish_hits(text: str) -> list[str]:
    words = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", _strip_literals(text).lower())
    return [w for w in words if w in SPANISH_STOPWORDS]


def _arq_cortex_valid(text: str) -> bool:
    fd, tmp = tempfile.mkstemp(suffix=".cortex")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        return bool(cortex_verify(tmp).get("valid"))
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp)


def _attr(entry_text: str, key: str) -> str | None:
    m = re.search(rf"\b{key}:\s*\"((?:[^\"\\]|\\.)*)\"", entry_text)
    return m.group(1) if m else None


def conformance_errors(text: str, name: str) -> list[str]:
    """Return normative IDENTITY-CORTEX errors (empty = conformant)."""
    errors: list[str] = []
    raw = text
    body_text = _strip_integrity_header(text)

    # $0 wrapper: first non-empty line `$0`, next non-empty line `$0:format`.
    lines = [ln.strip() for ln in body_text.splitlines() if ln.strip()]
    if not lines or lines[0] != "$0" or len(lines) < 2 or not lines[1].startswith("$0:format{"):
        errors.append("IDENTITY_STRUCTURE")

    blocks = _section_blocks(body_text)
    if [(sid, title) for sid, title, _ in blocks] != EXPECTED_SECTIONS:
        errors.append("IDENTITY_STRUCTURE")

    for sid, _title, body in blocks:
        entries = list(ENTRY_RX.finditer(body))
        if not entries:
            errors.append("IDENTITY_STRUCTURE")
            continue
        sigils = {m.group(1) for m in entries}
        if not REQUIRED_SECTION_SIGILS.get(sid, set()).issubset(sigils):
            errors.append("IDENTITY_STRUCTURE")

    by_id = {sid: body for sid, _t, body in blocks}
    identity_body = by_id.get("1", "")
    art = re.search(r"ARQX:artifact\{([^}]*)\}", identity_body)
    if not art or not re.search(r"\blevel:\s*1\b", art.group(1)) or not re.search(
        r'\busage:\s*"(identity|profile)"', art.group(1)
    ):
        errors.append("IDENTITY_STRUCTURE")
    idn = re.search(r"IDN:[A-Za-z0-9_.-]+\{([^}]*)\}", identity_body)
    if not idn or not re.search(r"\bgroup:\s*\"", idn.group(1)):
        errors.append("IDENTITY_STRUCTURE")

    learning = by_id.get("6", "")
    if "SKL:learning_policy{" not in learning:
        errors.append("IDENTITY_STRUCTURE")
    validation = by_id.get("8", "")
    if "SKL:identity_validation{" not in validation:
        errors.append("IDENTITY_STRUCTURE")

    prf = re.search(r"PRF:profile\{([^}]*)\}", by_id.get("7", ""))
    if not prf:
        errors.append("IDENTITY_STRUCTURE")
    else:
        attrs = prf.group(1)
        for key in ("name", "tone", "language", "verbosity", "autonomy",
                    "output_profile", "escalation", "skills", "context_budget", "status"):
            if not re.search(rf"\b{key}:\s*", attrs):
                errors.append("IDENTITY_STRUCTURE")
        vals = {
            "language": {"es", "en"},
            "verbosity": {"brief", "normal", "detailed"},
            "autonomy": {"standby", "governed", "delegated"},
            "output_profile": {"OUT-MIN", "OUT-WORK", "OUT-AUDIT", "OUT-FULL", "OUT-ERROR"},
        }
        for key, allowed in vals.items():
            m = re.search(rf"\b{key}:\s*\"([^\"]+)\"", attrs)
            if not m or m.group(1) not in allowed:
                errors.append("IDENTITY_STRUCTURE")
    if re.search(r"\bdominio:\s*", body_text):
        errors.append("IDENTITY_STRUCTURE")

    used = _used_sigils(body_text)
    declared = _declared_sigils(body_text)
    if not used.issubset(declared):
        errors.append("IDENTITY_SIGIL_UNDECLARED")

    # Contract naming convention: declared core contracts use `_contract`.
    for m in SIGIL_LINE_RX.finditer(_glossary(body_text)):
        if not m.group(2).endswith("_contract"):
            errors.append("IDENTITY_STRUCTURE")
            break

    if len(_spanish_hits(body_text)) >= 2:
        errors.append("IDENTITY_LANGUAGE")

    n_bytes = len(raw.encode("utf-8"))
    n_lines = len(raw.splitlines())
    if n_bytes > 12288 or n_lines > 200:
        errors.append("IDENTITY_BUDGET")

    for _label, rx in PROHIBITED:
        if rx.search(raw):
            errors.append("IDENTITY_PROHIBITED")
            break

    if not verify_text(text).get("valid") or not _arq_cortex_valid(text):
        errors.append("IDENTITY_CODEC_INVALID")

    return errors


def test_valid_identity_vector_conforms() -> None:
    assert conformance_errors(VALID_IDENTITY, "demo-agent") == []


def test_structure_missing_section() -> None:
    bad = VALID_IDENTITY.replace("$5: CAPABILITIES\n\nKNW:demo_capability{name:\"demo_capability\", topic:\"demo\", content:\"Demonstrates a capability contract without duplicated dominio.\", status:\"current\"}\n\n", "")
    assert "IDENTITY_STRUCTURE" in conformance_errors(bad, "demo-agent")


def test_structure_wrong_title() -> None:
    bad = VALID_IDENTITY.replace("$2: PURPOSE", "$2: DESCRIPTION")
    assert "IDENTITY_STRUCTURE" in conformance_errors(bad, "demo-agent")


def test_structure_dominio_forbidden() -> None:
    bad = VALID_IDENTITY.replace(
        "KNW:demo_capability{name:\"demo_capability\", topic:\"demo\", content:\"Demonstrates a capability contract without duplicated dominio.\", status:\"current\"}",
        "KNW:demo_capability{name:\"demo_capability\", topic:\"demo\", content:\"Demonstrates a capability contract.\", dominio:\"Demonstrates a capability contract.\", status:\"current\"}",
    )
    assert "IDENTITY_STRUCTURE" in conformance_errors(bad, "demo-agent")


def test_undeclared_sigil() -> None:
    bad = VALID_IDENTITY.replace(
        "PRF:prf_contract{type:\"attrs\", weight:\"B\", focus:\"name\", fields:\"name:text|tone:text|language:text|verbosity:text|autonomy:text|output_profile:text|escalation:text|skills:text|context_budget:text|status:text\", desc:\"Personalizable role profile\", open:true}\n",
        "",
    )
    assert "IDENTITY_SIGIL_UNDECLARED" in conformance_errors(bad, "demo-agent")


def test_language_spanish_prose() -> None:
    bad = VALID_IDENTITY.replace(
        "Demonstrates a compliant identity contract for conformance vectors and structural validation.",
        "El agente debe seguir las reglas del proyecto y reportar al the Architect cuando hay dudas.",
    )
    assert "IDENTITY_LANGUAGE" in conformance_errors(bad, "demo-agent")


def test_budget_exceeded() -> None:
    bad = VALID_IDENTITY + ("# filler line for budget test\n" * 210)
    assert "IDENTITY_BUDGET" in conformance_errors(bad, "demo-agent")


def test_prohibited_path() -> None:
    bad = VALID_IDENTITY.replace(
        "Demonstrates a capability contract without duplicated dominio.",
        "Runs from /home/someone/private workspace.",
    )
    assert "IDENTITY_PROHIBITED" in conformance_errors(bad, "demo-agent")


def test_packaged_identities_conform() -> None:
    failures = []
    paths = sorted(IDENTITIES_DIR.glob("*.cortex"))
    assert len(paths) == 8, f"expected 8 packaged identities, found {len(paths)}"
    for path in paths:
        errors = conformance_errors(path.read_text(encoding="utf-8"), path.stem)
        if errors:
            failures.append((path.name, errors))
    assert not failures, f"IDENTITY-CORTEX conformance failures: {failures}"


def test_heimdall_sealed_canon_invariants() -> None:
    path = IDENTITIES_DIR / "heimdall.cortex"
    text = path.read_text(encoding="utf-8")
    assert "edit:false" in text
    # BLP-010: the seal stays (no_edit) but the canon now allows scoped writes.
    for name in ("no_edit", "canon_writes_only", "no_plan_mutation", "scoped_write"):
        assert name in text
    for stale in ("no_mutation", "read_only_by_default"):
        assert stale not in text


def test_identity_vs_profile_declared() -> None:
    """BLP-010: profiles carry usage:"profile"; personas carry profile:"<role>"."""
    profiles = {"governor", "executor", "auditor"}
    personas = {
        "alfred": "governor", "jarvis": "executor",
        "heimdall": "auditor", "seshat": "auditor", "hypatia": "auditor",
    }
    for path in IDENTITIES_DIR.glob("*.cortex"):
        text = path.read_text(encoding="utf-8")
        if path.stem in profiles:
            assert f'name:"{path.stem}", usage:"profile"' in text
        else:
            assert f'profile:"{personas[path.stem]}"' in text, path.stem
