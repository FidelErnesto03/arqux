"""BLP-001: ArqUX's own CORTEX writer (JSON/dict → .cortex text).

Serialises a JSON/dict document model into valid CORTEX 0.1 text without
any dependency on CODEC-CORTEX (``cortex.core`` or ``codec_cortex``).

The only external dependency is :func:`arqux.formats._serialise_attrs`,
which handles string escaping (``\\`` → ``\\\\``, ``"`` → ``\\"``),
booleans (``true``/``false``), integers/floats (unquoted), and skips
``None`` values.

JSON model (input)::

    {
        "glossary": {
            "header": "$0",          # optional, defaults to "$0"
            "comments": ["# ..."],   # comment lines
            "symbols": [...]         # optional glossary entries (serialized after comments)
        },
        "sections": [
            {
                "id": "$19",         # section identifier
                "title": "ARQUX METADATA",  # None for glossary-style
                "comments": [],      # optional comment lines
                "entries": [
                    {
                        "sigil": "ARQX",
                        "name": "artifact",
                        "attrs": {"level": "2", ...},  # attrs-type
                        # OR
                        "body": "multi-line text"       # cuerpo-type
                    }
                ]
            }
        ]
    }
"""

from __future__ import annotations

from typing import Any

from ..formats import _serialise_attrs
from .sigils import get_sigil

__all__ = ["write_cortex_from_json"]


def _coerce_list_values(attrs: dict[str, Any]) -> dict[str, Any]:
    """Pre-process attrs: convert list/tuple values to comma-separated strings.

    ``_serialise_attrs()`` in :mod:`arqux.formats` double-escapes JSON-encoded
    lists, causing the parser to receive a string like ``["a", "b"]`` instead
    of a clean value.  The CORTEX parser (``cortex.core``) does not support
    list syntax ``[…]`` in attrs bodies, so we convert lists/tuples to
    comma-separated strings **before** delegating to ``_serialise_attrs``.

    This is a documented CORTEX format limitation: list/tuple attr values
    do not round-trip as lists — they round-trip as comma-separated strings.
    """
    coerced: dict[str, Any] = {}
    for key, value in attrs.items():
        if isinstance(value, (list, tuple)):
            # Join items with ", " — each item stringified.
            coerced[key] = ", ".join(str(item) for item in value)
        else:
            coerced[key] = value
    return coerced


def _format_attrs_entry(sigil: str, name: str, attrs: dict[str, Any]) -> str:
    """Format a single-line attrs entry: ``SIGIL:name{key:"value", ...}``."""
    coerced = _coerce_list_values(attrs)
    body = _serialise_attrs(coerced)
    return f"{sigil}:{name}{{{body}}}"


def _format_entry(entry: dict[str, Any]) -> str:
    """Format a single entry dict into CORTEX text.

    Raises ``ValueError`` if the entry has both ``attrs`` and ``body``,
    or neither.

    Raises ``ValueError`` (OBS-001) if a cuerpo body contains a line that
    is exactly ``}`` — this breaks the CORTEX parser's depth-aware brace
    matching and would cause silent data loss on round-trip.
    """
    sigil = entry["sigil"]
    name = entry["name"]
    has_attrs = "attrs" in entry and entry["attrs"] is not None
    has_body = "body" in entry and entry["body"] is not None
    if has_attrs and has_body:
        raise ValueError(
            f"Entry {sigil}:{name} has both 'attrs' and 'body' — they are mutually exclusive"
        )
    if has_attrs:
        return _format_attrs_entry(sigil, name, entry["attrs"])
    if has_body:
        body = entry["body"]
        # OBS-001: A line that is exactly "}" breaks the parser's depth-aware
        # brace matching, truncating the cuerpo body at that point.
        for line in body.split("\n"):
            if line.strip() == "}":
                raise ValueError(
                    f"Entry {sigil}:{name} cuerpo body contains a line that is "
                    f"exactly '}}' — this breaks CORTEX parser round-trip. "
                    f"Escape it or restructure."
                )
        return f"{sigil}:{name}{{\n{body}\n}}"
    raise ValueError(f"Entry {sigil}:{name} has neither 'attrs' nor 'body'")


def _symbol_declaration(sigil: str, entries: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a strict CORTEX 0.1 glossary declaration for *sigil*.

    ArqUX historically emitted the glossary as comments only.  CODEC-CORTEX
    1.0 validates the executable glossary, so a writer round-trip must emit a
    declaration for every sigil used by an idea.  The declaration is inferred
    from the document model and enriched with the local sigil cache when
    available.  All fields are optional at the contract level: ArqUX brains
    are intentionally open records and may evolve without changing the
    declaration.
    """
    shapes = {"body" if "body" in entry and entry.get("body") is not None else "attrs"
              for entry in entries}

    definition = get_sigil(sigil) or {}
    # A single glossary contract may describe a sigil used in both forms.  In
    # that case cuerpo is the lossless CODEC-CORTEX contract: attrs entries
    # remain syntactically valid bodies, while a cuerpo entry cannot be parsed
    # as an attrs map.  Uniform attrs sigils retain their richer contract.
    shape = "body" if "body" in shapes else next(iter(shapes), definition.get("type", "attrs"))
    label = str(definition.get("name") or sigil.lower())
    risk = str(definition.get("risk") or "B")
    weight = risk if risk in {"B", "M", "H"} else "B"
    description = str(definition.get("description") or f"ArqUX {sigil} entry")

    if shape == "body":
        return {
            "sigil": sigil,
            "name": label,
            "attrs": {
                "type": "cuerpo",
                "weight": weight,
                "focus": "$body",
                "desc": description,
            },
        }

    fields: list[str] = []
    cached_fields = definition.get("fields") if definition else None
    if isinstance(cached_fields, str) and cached_fields:
        fields = [part.strip().split(":", 1)[0]
                  for part in cached_fields.replace("|", ",").split(",")
                  if part.strip()]
    if not fields:
        # Unknown/custom sigils and open ArqUX records use a generic contract.
        # Copying every payload key into the glossary creates false duplicate-
        # looking text on round-trip and is unnecessary for parsing.
        fields = ["value"]
    # An attrs declaration needs a focus that belongs to its contract.  An
    # empty attrs entry is legal in ArqUX, so provide one optional placeholder
    # rather than generating an invalid declaration.
    if not fields:
        fields = ["value"]
    contract = "|".join(f"{key}:any?" for key in fields)
    return {
        "sigil": sigil,
        "name": label,
        "attrs": {
            "type": "attrs",
            "weight": weight,
            "fields": contract,
            "focus": fields[0],
            "desc": description,
            # ArqUX brains are intentionally open records: entries may carry
            # fields beyond the declared contract. Without open:true the 1.0
            # parser rejects every real entry as I005_UNKNOWN_FIELD.
            "open": True,
        },
    }


def _generated_symbols(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return deterministic declarations for all sigils used by sections."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for section in sections:
        if not isinstance(section, dict):
            continue
        for entry in section.get("entries", []):
            if not isinstance(entry, dict):
                continue
            sigil = str(entry.get("sigil", ""))
            if sigil:
                grouped.setdefault(sigil, []).append(entry)
    return [_symbol_declaration(sigil, grouped[sigil]) for sigil in sorted(grouped)]


def _validate_document(doc: dict) -> None:
    """OBS-003: reject ``None`` / non-dict documents."""
    if doc is None:
        raise ValueError("Document cannot be None")
    if not isinstance(doc, dict):
        raise ValueError(f"Expected dict, got {type(doc).__name__}")


def _emit_glossary_header(
    lines: list[str], glossary: dict[str, Any], sections: list[Any]
) -> None:
    """Emit ``$0``, its dialect declaration and the glossary comments."""
    lines.append(glossary.get("header", "$0"))

    # Re-emit the dialect declaration verbatim (BLP-001 T-1.22). The reader keeps
    # it as ``format_decl`` on the ``$0`` section; without this the line is lost
    # on every write and a migrated artifact silently reverts to a bare ``$0``
    # (G010_FORMAT_REQUIRED). Placed as metadata of the glossary, not of the
    # entries, so it survives any mutation of ``$0`` contents.
    format_decl = glossary.get("format_decl")
    if not format_decl:
        for section in sections:
            # Validation of malformed sections happens further down; this lookup
            # must not raise first (test_section_none_raises_value_error).
            if isinstance(section, dict) and str(section.get("id", "")) == "$0":
                format_decl = section.get("format_decl")
                break
    if format_decl:
        if not str(format_decl).lstrip().startswith("$0:format"):
            format_decl = f"$0:format{{{format_decl}}}"
        lines.append(str(format_decl))
        lines.append("")
    else:
        # BLP-005: the pinned codec is now >=1.0 — every artifact the writer
        # emits must carry the dialect line (G010_FORMAT_REQUIRED). This was
        # previously strict-only because the 0.6.x pinned validator rejected
        # it (BUG-1); that constraint is gone with the new pin.
        lines.append("$0:format{cortex:1.0, encoding:UTF-8}")
        lines.append("")
    lines.append("")  # blank line after header
    for comment in glossary.get("comments", []):
        lines.append(comment)


def _emit_sigil_declarations(lines: list[str], glossary: dict[str, Any]) -> None:
    """Re-emit the sigil declarations kept by the reader (BLP-001 T-1.22/B).

    They are executable glossary metadata, not entries: dropping them on write
    left every artifact undeclared (I001_UNDECLARED_SYMBOL).
    """
    for declaration in glossary.get("declarations") or []:
        if not isinstance(declaration, dict):
            continue
        sigil = declaration.get("sigil")
        name = declaration.get("name")
        attrs = declaration.get("attrs")
        if sigil and name and isinstance(attrs, dict):
            lines.append(_format_entry({"sigil": sigil, "name": name, "attrs": attrs}))
            lines.append("")


def _split_glossary_symbols(
    symbols: list[Any], strict: bool
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Classify glossary symbols into emittable and legacy-migratable ones.

    Legacy ``GSIG:LNG{...}`` declarations are upgraded to executable 1.0
    declarations (or dropped when they name no target sigil); in strict mode
    non-declaration glossary data is set aside for a migrated section.
    """
    strict_symbols: list[dict[str, Any]] = []
    legacy_glossary_data: list[dict[str, Any]] = []
    for entry in symbols:
        if not isinstance(entry, dict):
            raise ValueError(
                f"Glossary symbol must be a dict, got {type(entry).__name__}"
            )
        attrs = entry.get("attrs")
        # BLP-005: ``GSIG:name{...}`` was the pre-1.0 declaration sigil — the
        # 1.0 grammar has no GSIG sigil, so re-emitting it verbatim produced
        # output that declared cortex:1.0 yet failed its own parse (G018/I001).
        # Conversion to an executable declaration is unconditional now that
        # every write declares the 1.0 dialect.
        if str(entry.get("sigil")) == "GSIG" and isinstance(attrs, dict):
            target = str(attrs.get("sigil") or entry.get("name") or "")
            if target:
                strict_symbols.append(_symbol_declaration(target, [entry]))
            continue
        if strict and isinstance(attrs, dict) and not {
            "type", "weight", "focus", "desc"
        }.issubset(attrs):
            legacy_glossary_data.append(entry)
            continue
        strict_symbols.append(entry)
    return strict_symbols, legacy_glossary_data


def _emit_symbols(lines: list[str], entries: list[dict[str, Any]]) -> None:
    """Emit glossary entries, each followed by a blank line (T-024)."""
    for entry in entries:
        lines.append(_format_entry(entry))
        lines.append("")  # blank line after each entry


def _collect_declared(
    glossary: dict[str, Any], strict_symbols: list[dict[str, Any]]
) -> set[str]:
    """Return the sigils already declared by the glossary."""
    declared: set[str] = set()
    # Declarations re-emitted above are already in the glossary. Recording them
    # here stops the strict pass from generating a second copy for the same sigil
    # (E008_DUPLICATE_ENTRY).
    for declaration in glossary.get("declarations") or []:
        if isinstance(declaration, dict) and declaration.get("sigil"):
            declared.add(str(declaration["sigil"]))
    for entry in strict_symbols:
        if not isinstance(entry, dict) or not isinstance(entry.get("attrs"), dict):
            continue
        attrs = entry["attrs"]
        if {"type", "weight", "focus", "desc"}.issubset(attrs):
            declared.add(str(entry.get("sigil")))
    return declared


def _emit_generated_declarations(
    lines: list[str], sections: list[Any], declared: set[str]
) -> None:
    """Emit a declaration for every section sigil not declared yet.

    CODEC-CORTEX validates that every sigil used outside the glossary has a
    strict declaration. BLP-005: under the 1.0 pin this is unconditional —
    non-strict output was unparseable under v1 without it. ``declared`` is
    updated so the strict recomputation pass stays idempotent.
    """
    for entry in _generated_symbols(sections):
        if entry["sigil"] in declared:
            continue
        lines.append(_format_entry(entry))
        lines.append("")
        declared.add(entry["sigil"])


def _with_legacy_glossary_section(
    sections: list[Any], legacy_glossary_data: list[dict[str, Any]], strict: bool
) -> list[Any]:
    """Insert the ``MIGRATED GLOSSARY DATA`` section when one is needed."""
    if not (strict and legacy_glossary_data):
        return sections
    sections = list(sections)
    used_ids = {
        int(str(section.get("id", "")).lstrip("$").split(".", 1)[0])
        for section in sections
        if str(section.get("id", "")).lstrip("$").split(".", 1)[0].isdigit()
    }
    sections.insert(0, {
        "id": f"${max(used_ids or {0}) + 1}",
        "title": "MIGRATED GLOSSARY DATA",
        "comments": ["# Entries moved from the legacy glossary during CODEC migration."],
        "entries": legacy_glossary_data,
    })
    return sections


def _normalise_metadata_sections(sections: list[Any]) -> list[Any]:
    """Coalesce legacy ``$0.1`` metadata into a single ``$19`` section.

    BLP-005: ``$0.1`` can never be emitted as a section header under the
    1.0 grammar — inside the glossary span it parses as a malformed
    declaration (G004). Normalizing legacy ``$0.1`` metadata into ``$19``
    (BLP-041) is therefore unconditional, not strict-only. ``$0.1`` and
    ``$19`` coalesce into a single metadata section regardless of order:
    the first one encountered wins the position, later ones merge in.
    GRADIENT-12 note: ``$19`` stays untouched here — the writer preserves
    existing document structure. Canonical placement of ``ARQX:artifact``
    inside ``$1 IDENTITY`` is the job of creators (templates,
    ``brain_from_model``, ``migrator``), not of the generic serializer.
    """
    normalized_sections: list[dict[str, Any]] = []
    metadata_section: dict[str, Any] | None = None
    for section in sections:
        if not isinstance(section, dict):
            # Leave malformed sections untouched — the structural validator
            # in the sections pass below raises the proper ValueError.
            normalized_sections.append(section)
            continue
        sid = str(section.get("id", ""))
        if sid in ("$0.1", "$19"):
            if metadata_section is None:
                metadata_section = {
                    "id": "$19",
                    # ``$0.1`` is being migrated → canonical title; a real
                    # ``$19`` keeps its own title (never alter user data).
                    "title": (
                        "ARQUX METADATA" if sid == "$0.1"
                        else section.get("title") or "ARQUX METADATA"
                    ),
                    "comments": list(section.get("comments", [])),
                    "entries": list(section.get("entries", [])),
                }
                normalized_sections.append(metadata_section)
            else:
                metadata_section.setdefault("entries", []).extend(
                    section.get("entries", []))
            continue
        normalized_sections.append(section)
    return normalized_sections


def _emit_section(lines: list[str], i: int, section: Any) -> None:
    """Validate and emit one numbered section with its entries."""
    # OBS-003: validate section structure
    if not isinstance(section, dict):
        raise ValueError(
            f"Section {i} must be a dict, got {type(section).__name__}"
        )
    if "id" not in section:
        raise ValueError(f"Section {i} missing required 'id' key")

    sid = section["id"]
    title = section.get("title")
    section_comments = section.get("comments", [])
    entries = section.get("entries", [])

    # Section separator: ensure two blank lines before each section.
    # The previous content may already end with one blank line (e.g.
    # the trailing blank after the last entry), so we top up to two.
    if lines and lines[-1] == "":
        lines.append("")  # one more → two total
    else:
        lines.append("")
        lines.append("")

    # Section header
    if title is not None:
        lines.append(f"{sid}: {title}")
    else:
        lines.append(sid)
    lines.append("")  # blank line after header

    # Comments within section
    for comment in section_comments:
        lines.append(comment)

    # Entries — each followed by a blank line
    for j, entry in enumerate(entries):
        # OBS-003: validate entry structure
        if not isinstance(entry, dict):
            raise ValueError(
                f"Entry {j} in section {sid} must be a dict, "
                f"got {type(entry).__name__}"
            )
        if "sigil" not in entry:
            raise ValueError(
                f"Entry {j} in section {sid} missing required 'sigil' key"
            )
        if "name" not in entry:
            raise ValueError(
                f"Entry {j} in section {sid} missing required 'name' key"
            )
        entry_text = _format_entry(entry)
        lines.append(entry_text)
        lines.append("")  # blank line after each entry


def _finalise_document(lines: list[str]) -> str:
    """Join the emitted lines, guaranteeing a trailing newline."""
    result = "\n".join(lines)
    if not result.endswith("\n"):
        result += "\n"
    return result


def write_cortex_from_json(doc: dict, *, strict: bool = False) -> str:
    """Serialize a JSON/dict document to CORTEX text.

    No dependency on CODEC-CORTEX. Uses ArqUX's own serialization
    primitives from :mod:`arqux.formats`.

    When ``strict`` is true, legacy glossary data and ``$0.1`` metadata are
    normalized into a document accepted by CODEC-CORTEX 1.0.0rc1. The
    default preserves ArqUX's historical JSON round-trip contract.

    Parameters
    ----------
    doc:
        The JSON/dict document model (see module docstring for schema).

    Returns
    -------
    str
        Valid CORTEX text string.

    Raises
    ------
    ValueError
        If *doc* is not a dict, or if any section/entry is malformed
        (missing required keys, wrong types).
    """
    # --- OBS-003: Input validation ---
    _validate_document(doc)

    lines: list[str] = []

    # --- Glossary ($0) ---
    glossary = doc.get("glossary", {})
    sections = doc.get("sections", [])

    _emit_glossary_header(lines, glossary, sections)
    _emit_sigil_declarations(lines, glossary)

    strict_symbols, legacy_glossary_data = _split_glossary_symbols(
        glossary.get("symbols", []), strict
    )
    _emit_symbols(lines, strict_symbols)

    declared = _collect_declared(glossary, strict_symbols)
    _emit_generated_declarations(lines, sections, declared)

    sections = _with_legacy_glossary_section(
        sections, legacy_glossary_data, strict
    )
    sections = _normalise_metadata_sections(sections)

    if strict:
        # Recompute declarations after legacy glossary data has been moved
        # into a numeric section. ``declared`` is shared with the first pass,
        # which makes the recomputation idempotent for sigils that were
        # genuinely added by the migration (see the history note in
        # ``_emit_generated_declarations``).
        _emit_generated_declarations(lines, sections, declared)

    # --- Sections ---
    for i, section in enumerate(sections):
        _emit_section(lines, i, section)

    # Ensure trailing newline
    return _finalise_document(lines)
