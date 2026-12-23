"""SKILL-CORTEX 1.0 — executable conformance vectors and gate.

Normative source: docs/es/especificacion/habilidad-canon.md.

The checker in this module is the machine gate for the standard. Every code
below is cited in §9 of the canon. Vectors are conformant and non-conformant
texts; the real packaged skills must also pass the gate.
"""

from __future__ import annotations

import re
from pathlib import Path

from arqux.core.state._crud import cortex_verify
from arqux.cortex.codec_compat import verify_text

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / "src" / "arqux" / "skills"

NAME_RX = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SIGIL_LINE_RX = re.compile(r"^([A-Z][A-Z0-9_]*):([A-Za-z0-9_.-]+)\{", re.M)
COMMENT_SIGIL_RX = re.compile(r"^#\s*([A-Z][A-Z0-9_]*)\s*\|", re.M)
SECTION_RX = re.compile(r"^\$(\d+)\s*:", re.M)
ENTRY_RX = re.compile(r"^([A-Z][A-Z0-9_]*):([A-Za-z0-9_.-]+)\{", re.M)
BODY_ATTR_RX = re.compile(r"\bbody:\s*[\"']")
CAMPOS_CONTRACT_RX = re.compile(
    r"^([A-Z][A-Z0-9_]*):[A-Za-z0-9_.-]+\{[^\n]*type:\s*\"?([a-z]+)\"?", re.M
)

PROHIBITED = (
    ("absolute home path", re.compile(r"/home/")),
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("token literal", re.compile(r"\b(?:sk|ghp|gho|xox[baprs])-[A-Za-z0-9]{12,}\b")),
)

VALID_SKILL = """\
$0
$0:format{cortex:1.0, encoding:UTF-8}
IDN:idn_contract{type:"attrs", weight:"B", focus:"name", fields:"name:text|description:text|version:text|license:text", desc:"Skill activation identity", open:true}
AXM:axm_contract{type:"attrs", weight:"H", focus:"rule", fields:"rule:text", desc:"Non-negotiable rule", open:true}
LIM:lim_contract{type:"attrs", weight:"H", focus:"limit", fields:"limit:text|severity:text|scope:text|status:text", desc:"Hard limit", open:true}
SKL:skl_contract{type:"attrs", weight:"M", focus:"action", fields:"action:text", desc:"Procedure step", open:true}

$1: ACTIVATION
IDN:demo-skill{name:"demo-skill", description:"Demo skill used for conformance vectors of the SKILL-CORTEX 1.1 standard.", version:"1.0.0", license:"Apache-2.0"}

$2: PURPOSE
AXM:purpose{rule:"Demo skill for conformance vectors and structural validation."}

$3: PROCEDURE
SKL:step_one{action:"Call handler.how_to for the exact handler recipe"}

$4: RULES
AXM:rule_one{rule:"Follow the standard and keep prose in English."}

$5: LIMITS
LIM:no_auto_commit{limit:"Never commit without Architect approval", severity:"blocking", scope:"demo-skill", status:"current"}

$6: VALIDATION
AXM:validation_rule{rule:"Verify with cortex.verify before completing"}

$7: ROUTING
AXM:routing_rule{rule:"Route handler recipes through handler.how_to."}

$8: REFERENCE
AXM:reference_note{rule:"Reference tables and examples live in this section."}
"""

EXPECTED_SECTIONS = [
    ("1", "ACTIVATION"),
    ("2", "PURPOSE"),
    ("3", "PROCEDURE"),
    ("4", "RULES"),
    ("5", "LIMITS"),
    ("6", "VALIDATION"),
    ("7", "ROUTING"),
    ("8", "REFERENCE"),
]

SPANISH_STOPWORDS = frozenset({
    "que", "para", "con", "por", "del", "los", "las", "una", "uno", "unos",
    "unas", "más", "pero", "sobre", "cuando", "donde", "todo", "esta", "este",
    "entre", "desde", "hasta", "también", "según", "sus", "arquitecto",
    "sesión", "decisión", "regla", "tarea", "ciclo", "cerebro", "conocimiento",
    "evidencia", "siempre", "nunca", "cada", "como", "hay", "está", "están",
    "puede", "debe", "deben", "aquí", "así", "porque", "aunque", "mientras",
    "dentro", "fuera", "antes", "después", "durante", "mediante", "través",
    "parte", "forma", "caso", "ejemplo", "nota", "importante",
})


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


ALLOWED_LITERALS = (
    "Alfred, para", "Alfred, sube/baja el volumen", "Alfred, más despacio",
    "más rápido", "suspende la escucha", "pausa la escucha",
    "escucha en silencio", "modo silencio", "solo escucha",
    "ya puedes responder", "responde otra vez", "sal del silencio",
    "apaga el micrófono", "borra lo último", "cancela lo pendiente",
    "reanuda", "continúa", "sigue", "la escucha", "silencio", "detente",
    "repite", "estado", "resumen", "anota", "decisión", "tarea",
    "¿me escuchas?", "¿sigues ahí?", "termina", "cierra la sesión", "voz",
    "SES real", "inicio UTC original", "NO arranca cronometros", "Arquitecto",
)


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


def _glossary(text: str) -> str:
    """Return the `$0` span (everything before the first `$1` section)."""
    m = re.search(r"^\$1\s*:", text, re.M)
    return text[: m.start()] if m else text


def _declared_sigils(text: str) -> set[str]:
    glue = _glossary(text)
    return {m.group(1) for m in SIGIL_LINE_RX.finditer(glue)} | {
        m.group(1) for m in COMMENT_SIGIL_RX.finditer(glue)
    }


def _used_sigils(text: str) -> set[str]:
    glue = _glossary(text)
    body = text[len(glue) :]
    return {m.group(1) for m in ENTRY_RX.finditer(body)}


def _fields(entry_text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for key in ("name", "description", "version", "license"):
        m = re.search(rf"\b{key}:\s*\"((?:[^\"\\]|\\.)*)\"", entry_text)
        if m:
            out[key] = m.group(1)
    return out


def _arq_cortex_valid(text: str) -> bool:
    """ArqUX level-aware validator (cortex.verify), beyond the codec parser."""
    import os
    import tempfile

    fd, tmp = tempfile.mkstemp(suffix=".skill.md")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        return bool(cortex_verify(tmp).get("valid"))
    finally:
        import contextlib

        with contextlib.suppress(OSError):
            os.unlink(tmp)


def conformance_errors(text: str, name: str) -> list[str]:
    """Return the normative error codes for a skill document (empty = conformant)."""
    errors: list[str] = []

    if not NAME_RX.match(name) or len(name) > 64:
        errors.append("SKILL_NAME_MISMATCH")

    if not re.search(r"\$0:format\{[^}]*cortex:1\.0", text):
        errors.append("SKILL_FMT_MISSING")

    # Activation entry: IDN:<name>{...} with required fields.
    activation = None
    for m in re.finditer(r"^IDN:([A-Za-z0-9_.-]+)\{([^\n]*)\}", text, re.M):
        if m.group(1) == name:
            activation = m.group(0)
            break
    if activation is None:
        other = re.search(r"^IDN:([A-Za-z0-9_.-]+)\{[^\n]*description:", text, re.M)
        if other:
            errors.append("SKILL_NAME_MISMATCH")
        errors.append("SKILL_ACTIVATION")
    else:
        fields = _fields(activation)
        desc = fields.get("description", "")
        if fields.get("name") != name:
            errors.append("SKILL_NAME_MISMATCH")
        if (
            not fields.get("version")
            or not fields.get("license")
            or not (20 <= len(desc) <= 1024)
        ):
            errors.append("SKILL_ACTIVATION")

    undeclared = _used_sigils(text) - _declared_sigils(text)
    if undeclared:
        errors.append("SKILL_SIGIL_UNDECLARED")

    # One dialect: a `cuerpo` contract may not receive attribute `body:"..."` entries.
    glue = _glossary(text)
    cuerpo_sigils = {s for s, t in CAMPOS_CONTRACT_RX.findall(glue) if t == "cuerpo"}
    for m in ENTRY_RX.finditer(text):
        if m.group(1) in cuerpo_sigils:
            line = text[m.start() : text.find("\n", m.start()) if "\n" in text[m.start() :] else len(text)]
            if BODY_ATTR_RX.search(line):
                errors.append("SKILL_DIALECT_MIXED")
                break

    body = text[len(glue) :]
    if not re.search(r"^LIM:[A-Za-z0-9_.-]+\{", body, re.M):
        errors.append("SKILL_LIMITS_MISSING")

    blocks = _section_blocks(text)
    bad_layout = [(i, t) for i, t, _ in blocks] != EXPECTED_SECTIONS or any(
        not re.search(r"^[A-Z][A-Z0-9_]*:[A-Za-z0-9_.-]+\{", sec_body, re.M)
        for _, _, sec_body in blocks
    )
    if bad_layout:
        errors.append("SKILL_STRUCTURE")

    val_block = next(
        (sec_body for sid, title, sec_body in blocks if title == "VALIDATION"), ""
    )
    if not re.search(r"^[A-Z][A-Z0-9_]*:[A-Za-z0-9_.-]+\{", val_block, re.M):
        errors.append("SKILL_VALIDATION_MISSING")

    if len(_spanish_hits(text)) >= 2:
        errors.append("SKILL_LANGUAGE")

    n_bytes = len(text.encode("utf-8"))
    n_lines = len(text.splitlines())
    if name == "arqux":
        if n_bytes > 16384 or n_lines > 200:
            errors.append("SKILL_BUDGET")
    elif n_bytes > 20480:
        errors.append("SKILL_BUDGET")

    for _, rx in PROHIBITED:
        if rx.search(text):
            errors.append("SKILL_PROHIBITED")
            break

    if not verify_text(text).get("valid") or not _arq_cortex_valid(text):
        errors.append("SKILL_CODEC_INVALID")

    return errors


# ---------------------------------------------------------------------------
# Vectors
# ---------------------------------------------------------------------------


def test_vector_conformant_skill_passes() -> None:
    assert conformance_errors(VALID_SKILL, "demo-skill") == []


def test_vector_name_mismatch() -> None:
    assert "SKILL_NAME_MISMATCH" in conformance_errors(VALID_SKILL, "Bad_Name")
    assert "SKILL_NAME_MISMATCH" in conformance_errors(VALID_SKILL, "other-skill")


def test_vector_format_missing() -> None:
    text = VALID_SKILL.replace("$0:format{cortex:1.0, encoding:UTF-8}\n", "")
    assert "SKILL_FMT_MISSING" in conformance_errors(text, "demo-skill")


def test_vector_activation_missing_or_incomplete() -> None:
    no_activation = re.sub(r"^IDN:demo-skill\{[^\n]*\}\n", "", VALID_SKILL, flags=re.M)
    assert "SKILL_ACTIVATION" in conformance_errors(no_activation, "demo-skill")
    no_license = VALID_SKILL.replace(', license:"Apache-2.0"', "")
    assert "SKILL_ACTIVATION" in conformance_errors(no_license, "demo-skill")
    short_desc = VALID_SKILL.replace(
        "Demo skill used for conformance vectors of the SKILL-CORTEX 1.1 standard.",
        "short",
    )
    assert "SKILL_ACTIVATION" in conformance_errors(short_desc, "demo-skill")


def test_vector_undeclared_sigil() -> None:
    text = VALID_SKILL.replace(
        "$6: VALIDATION",
        "$6: VALIDATION\nZZZ:mystery{note:\"not declared in glossary\"}",
    )
    assert "SKILL_SIGIL_UNDECLARED" in conformance_errors(text, "demo-skill")


def test_vector_mixed_dialect() -> None:
    text = VALID_SKILL.replace(
        "AXM:axm_contract{type:\"attrs\", weight:\"H\", focus:\"rule\", fields:\"rule:text\", desc:\"Non-negotiable rule\", open:true}",
        "AXM:axm_contract{type:\"cuerpo\", weight:\"H\", focus:\"body\", desc:\"Non-negotiable rule\", open:true}",
    ).replace(
        'AXM:validation_rule{rule:"Verify with cortex.verify before completing"}',
        'AXM:validation_rule{body:"Verify with cortex.verify before completing"}',
    )
    assert "SKILL_DIALECT_MIXED" in conformance_errors(text, "demo-skill")


def test_vector_limits_and_validation_missing() -> None:
    no_lim = re.sub(r"^LIM:no_auto_commit\{[^\n]*\}\n", "", VALID_SKILL, flags=re.M)
    assert "SKILL_LIMITS_MISSING" in conformance_errors(no_lim, "demo-skill")
    no_validation = VALID_SKILL.replace(
        'AXM:validation_rule{rule:"Verify with cortex.verify before completing"}\n',
        "",
    )
    assert "SKILL_VALIDATION_MISSING" in conformance_errors(no_validation, "demo-skill")


def test_vector_budget_exceeded() -> None:
    padding = "\n" + ("# " + "x" * 120 + "\n") * 200
    long_text = VALID_SKILL + padding
    assert "SKILL_BUDGET" in conformance_errors(long_text, "demo-skill")
    assert "SKILL_BUDGET" in conformance_errors(long_text, "arqux")


def test_vector_prohibited_content() -> None:
    text = VALID_SKILL.replace(
        "Call handler.how_to for the exact handler recipe",
        "Read /home/architect/private/secrets before proceeding",
    )
    assert "SKILL_PROHIBITED" in conformance_errors(text, "demo-skill")


def test_vector_codec_invalid() -> None:
    bad = VALID_SKILL + "\n$9: BROKEN\nAXM:broken{unclosed\n"
    assert "SKILL_CODEC_INVALID" in conformance_errors(bad, "demo-skill")


def test_vector_structure_missing_or_wrong_section() -> None:
    missing = VALID_SKILL.replace(
        "$8: REFERENCE\nAXM:reference_note{rule:\"Reference tables and examples live in this section.\"}\n",
        "",
    )
    assert "SKILL_STRUCTURE" in conformance_errors(missing, "demo-skill")
    wrong_title = VALID_SKILL.replace("$2: PURPOSE", "$2: §2: PURPOSE")
    assert "SKILL_STRUCTURE" in conformance_errors(wrong_title, "demo-skill")
    extra = VALID_SKILL + "\n$9: EXTRA\nAXM:extra_rule{rule:\"Extra section not allowed.\"}\n"
    assert "SKILL_STRUCTURE" in conformance_errors(extra, "demo-skill")


def test_vector_structure_empty_section() -> None:
    empty = VALID_SKILL.replace(
        "$2: PURPOSE\nAXM:purpose{rule:\"Demo skill for conformance vectors and structural validation.\"}\n",
        "$2: PURPOSE\n",
    )
    assert "SKILL_STRUCTURE" in conformance_errors(empty, "demo-skill")


def test_vector_language_spanish_prose() -> None:
    text = VALID_SKILL.replace(
        'AXM:rule_one{rule:"Follow the standard and keep prose in English."}',
        'AXM:rule_one{rule:"Esto es una regla para el agente que debe cumplir con la norma y la evidencia."}',
    )
    assert "SKILL_LANGUAGE" in conformance_errors(text, "demo-skill")


# ---------------------------------------------------------------------------
# Gate: real packaged skills
# ---------------------------------------------------------------------------


def test_protected_native_skill_cannot_be_imported_or_converted(arqux_env) -> None:
    from arqux.handlers.skill import convert_skill, import_skill
    from arqux.skill_store import SkillRepository

    out = import_skill(
        source="test", name="arqux", content="$0\nnot a real skill\n",
        path=str(arqux_env.ws_root),
    )
    assert "PROTECTED_SKILL" in out.to_text()

    out = convert_skill(name="arqux", path=str(arqux_env.ws_root))
    assert "PROTECTED_SKILL" in out.to_text()

    repo = SkillRepository(arqux_env.ws_root / ".arqux")
    try:
        repo.import_skill("test", "arqux", "$0\nnot a real skill\n")
    except ValueError as exc:
        assert "protected native skill" in str(exc)
    else:
        raise AssertionError("SkillRepository.import_skill accepted protected arqux")


def test_packaged_skills_conform() -> None:
    files = sorted(SKILLS_DIR.glob("*.skill.md"))
    assert files, "no packaged skills found"
    failures: dict[str, list[str]] = {}
    for path in files:
        name = path.name[: -len(".skill.md")]
        errors = conformance_errors(path.read_text(encoding="utf-8"), name)
        if errors:
            failures[name] = errors
    assert not failures, f"SKILL-CORTEX 1.0 conformance failures: {failures}"
