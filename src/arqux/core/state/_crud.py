"""CRUD operations on .cortex files via ArqUX's own CORTEX components.

BLP-005: Replaces CODEC-CORTEX mutations/transactions with ArqUX's
own reader, CRUD, and atomic writer modules.
"""

from __future__ import annotations

import re
from pathlib import Path

from ...cortex.atomic import atomic_write_json
from ...cortex.crud import (
    add_entry as _ax_add_entry,
)
from ...cortex.crud import (
    delete_entry as _ax_delete_entry,
)
from ...cortex.crud import (
    list_entries as _ax_list_entries,
)
from ...cortex.crud import (
    move_entry as _ax_move_entry,
)
from ...cortex.crud import (
    select_entries as _ax_select_entries,
)
from ...cortex.crud import (
    update_entry as _ax_update_entry,
)

# --- ArqUX CORTEX components (BLP-001..004) ---------------------------------
from ...cortex.reader import cortex_to_dict
from ...cortex.writer import _format_entry, write_cortex_from_json
from . import (
    _cc_parser,
    _cc_renderer,
    _cc_validator,
)

# --- CODEC-CORTEX dependency ------------------------------------------------


def requires_codec_cortex() -> None:
    """Raise RuntimeError if CODEC-CORTEX is not available.

    BLP-005: Most write/mutation operations no longer require
    CODEC-CORTEX (they use ArqUX's own components).  This check is
    retained for read/verify/render functions that still delegate to
    CODEC-CORTEX's parser/validator/renderer.
    """
    from ...state import _HAS_CODEC_CORTEX as _cc_available

    if not _cc_available:
        raise RuntimeError(
            "CODEC-CORTEX is required. Install with: pip install codec-cortex>=1.0,<1.1"
        )


#: Attribute signature of a CODEC-CORTEX glossary declaration. An entry in
#: $0 carrying all of these is structural metadata — the declaration of a
#: sigil — not working memory.
_DECLARATION_FIELDS = frozenset({"type", "weight", "focus", "desc"})

#: Diagnostics that only fire because the fallback codec (0.6.2) does not
#: recognise ArqUX's spelling of a glossary declaration.
#:
#: - E033: "$0 must not contain operational entries" — raised against the
#:   declarations themselves.
#: - E032: "critical sigil incomplete" — also raised against the declaration
#:   ``FCS:focus{type,weight,focus,desc}``, because the validator reads the
#:   declaration's own fields as if they were the entry's. The real entries
#:   (``FCS:current{what,priority,status,survive}``) are complete; only the
#:   declaration trips the rule.
_DIALECT_FALSE_POSITIVES = frozenset({
    "E033_ZERO_SECTION_MEMORY_ENTRY",
    "E032_CRITICAL_SIGIL_INCOMPLETE",
})


def _is_glossary_declaration(entry: object) -> bool:
    """True when *entry* declares a sigil rather than storing working state.

    The fallback validator flags every non-``GSIG/GTYP/GMIC/GCON`` entry in
    $0 as operational memory (E033). ArqUX declares its glossary as
    ``SIGIL:name{type,weight,focus,desc}``, which is the same concept spelled
    differently — and the spelling is the one CODEC-CORTEX's own writer
    produces. Treating it as working memory would make every brain in the
    workspace unverifiable.

    A real operational entry (an FCS or OBJ actually parked in $0) has no
    such declaration shape, so it is still reported. The distinction is
    structural, not a blanket suppression.
    """
    value = getattr(entry, "value", None)
    if not isinstance(value, dict):
        return False
    return set(value) >= _DECLARATION_FIELDS


#: `LNG:` values that ArqUX uses to record a session summary rather than a
#: behavioral lesson. codec-cortex models LNG as the lesson triple
#: (cause/lesson/prevention) and has no notion of a session record filed under
#: it, so it demands a lesson triple from entries that actually carry a
#: session_id, a summary and a date. brain.cortex has three of these
#: (``session_E_1113/1405/1500``).
_SESSION_RECORD_TYPES = frozenset({"session"})


def _drop_for(
    doc: object,
    diagnostics: list[dict],
    declarations: set[tuple[str, str]] | None = None,
) -> list[dict]:
    """Remove dialect-mismatch diagnostics from *diagnostics*.

    Two structurally-scoped exemption sets are applied:

    - glossary declarations found in ``$0`` (the caller resolves those, since
      it needs to know they exist before scanning every section);
    - ``LNG:`` entries typed as session records, wherever they live.
    """
    if not diagnostics:
        return diagnostics
    drop: set[tuple[str, str]] = set(declarations or ())
    drop |= {
        (getattr(e, "sigil", ""), getattr(e, "name", ""))
        for s in getattr(doc, "sections", [])
        for e in getattr(s, "entries", [])
        if _is_session_record(e)
    }
    if not drop:
        return diagnostics
    return [
        d for d in diagnostics
        if not (
            d.get("code") in _DIALECT_FALSE_POSITIVES
            and (d.get("sigil"), d.get("entry")) in drop
        )
    ]


def _is_session_record(entry: object) -> bool:
    """True when a ``LNG:`` entry is a session summary, not a lesson.

    Scoped by the entry's own ``type`` attribute, so a real lesson that merely
    mentions a session is still validated. Suppressing those would hide the
    genuinely incomplete lesson that E032 exists to catch.
    """
    value = getattr(entry, "value", None)
    if not isinstance(value, dict):
        return False
    return str(value.get("type", "")).casefold() in _SESSION_RECORD_TYPES


def filter_dialect_false_positives(doc: object, diagnostics: list[dict]) -> list[dict]:
    """Drop diagnostics the fallback codec raises against ArqUX's own dialect.

    ArqUX does not modify codec-cortex: the fix travels with ArqUX, the same
    way the SchemaResolver shim above neutralises the ``name`` attribute
    mismatch. Two exemption sets are applied: glossary declarations found in
    $0, and LNG entries typed as session records.
    """
    if not diagnostics:
        return diagnostics

    # BLP-046: the parser can emit more than one section with id "$0" (the
    # header block plus the generated sigil-declaration block). Scanning only
    # the first one silently disabled the shim whenever the declarations
    # landed in the second.
    zero_sections = [
        s for s in getattr(doc, "sections", []) if getattr(s, "id", "") == "$0"
    ]
    if not zero_sections:
        # No $0 means no glossary declarations, but session records may still
        # live in $5/$6 and must be exempted.
        return drop_identity_lesson_e023(doc, _drop_for(doc, diagnostics))

    declarations = {
        (getattr(e, "sigil", ""), getattr(e, "name", ""))
        for zero in zero_sections
        for e in getattr(zero, "entries", [])
        if _is_glossary_declaration(e)
    }
    if not declarations:
        return drop_identity_lesson_e023(doc, _drop_for(doc, diagnostics))

    return drop_identity_lesson_e023(
        doc, _drop_for(doc, diagnostics, declarations)
    )


#: Section titles that identify an identity contract's curated behavioral-
#: lessons section (same resolution rule as handlers/cortex/learning.py).
_IDENTITY_LESSONS_TITLE = re.compile(r"^(BEHAVIORAL\s+)?LESSONS$", re.IGNORECASE)


def _declares_identity_usage_doc(doc: object) -> bool:
    """True when the parsed artifact declares ``usage:"identity"`` or ``"profile"``.

    BLP-010: role baseline contracts (executor/governor/auditor) declare
    ``usage:"profile"`` — same contract treatment as agent identities.
    BLP-023: user profile artifacts declare ``usage:"user-profile"``.
    """
    for s in getattr(doc, "sections", []):
        for e in getattr(s, "entries", []):
            if getattr(e, "sigil", "") != "ARQX":
                continue
            value = getattr(e, "value", None)
            if isinstance(value, dict) and str(value.get("usage", "")).casefold() in ("identity", "profile", "user-profile"):
                return True
    return False


def drop_identity_lesson_e023(doc: object, diagnostics: list[dict]) -> list[dict]:
    """Drop E023 raised against curated behavioral lessons in an identity.

    BLP-020 (Architect policy 2026-11-02): an ``LNG`` entry typed
    ``behavioral`` inside the section titled ``(BEHAVIORAL )?LESSONS`` of a
    ``usage:"identity"`` artifact is contract content, not live state — the
    codec's level-kind validator cannot see the section's declared role, so
    the exemption travels with ArqUX. E023 is scoped exactly: the diag must
    name sigil ``LNG`` and a lessons section; an LNG anywhere else in the
    contract, and any other live-state sigil, is still reported.
    """
    if not diagnostics or not _declares_identity_usage_doc(doc):
        return diagnostics
    lesson_sections = {
        getattr(s, "id", "")
        for s in getattr(doc, "sections", [])
        if _IDENTITY_LESSONS_TITLE.match(str(getattr(s, "title", "") or "").strip())
    }
    if not lesson_sections:
        return diagnostics
    behavioral_names = {
        getattr(e, "name", "")
        for s in getattr(doc, "sections", [])
        if getattr(s, "id", "") in lesson_sections
        for e in getattr(s, "entries", [])
        if getattr(e, "sigil", "") == "LNG"
        and isinstance(getattr(e, "value", None), dict)
        and str(e.value.get("type", "")).casefold() == "behavioral"
    }
    if not behavioral_names:
        return diagnostics
    return [
        d for d in diagnostics
        if not (
            d.get("code") == "E023_LEVEL1_LIVE_STATE"
            and d.get("sigil") == "LNG"
            and d.get("section") in lesson_sections
            and d.get("entry") in behavioral_names
        )
    ]


def requires_capability(capability: str) -> None:
    """Raise RuntimeError naming the specific missing capability.

    ``requires_codec_cortex()`` answers "is any codec present?", which is
    true under CODEC-CORTEX 1.0.0rc1 even though that candidate ships no
    validator and no HCORTEX read renderer.  Call sites that need one of
    those two use this instead so the failure says WHICH capability is
    absent and WHICH api shape was detected, instead of surfacing later as
    an AttributeError on None.
    """
    from ...state import (
        _CODEC_CORTEX_API,
        _CODEC_CORTEX_MISSING,
        codec_cortex_diagnostics,
    )

    if capability in _CODEC_CORTEX_MISSING:
        diag = codec_cortex_diagnostics()
        raise RuntimeError(
            f"CODEC-CORTEX does not provide '{capability}'. "
            f"Detected api={_CODEC_CORTEX_API or 'none'!r}, "
            f"missing={list(_CODEC_CORTEX_MISSING)}, "
            f"diagnostics={diag}. The pinned line (codec-cortex>=1.0,<1.1) "
            f"binds parse/canonicalization only; governance semantics "
            f"(validate/selectors/render/learning) are native to ArqUX."
        )


# --- Generic .cortex file operations -----------------------------------------


def cortex_read(path: str | Path) -> dict:
    """Parse a .cortex file into its AST representation.

    Returns a dict with:
        path: str
        sections: list of {id, title, entries, comments}
        glossary: {sigils, types, micro, contracts}
        content: str (raw text)

    Raises RuntimeError if CODEC-CORTEX is not available.
    """
    requires_codec_cortex()
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(str(path))
    text = path.read_text(encoding="utf-8")
    doc = _cc_parser.parse_cortex(text, path=str(path))
    return {
        "path": str(path),
        # ``$0`` is the glossary, not a content section. Under codec v1 the
        # model already excludes it; under the legacy binding it appears (and
        # may appear twice — once for the format decl). Filter it in both
        # paths so the section model is stable across codec APIs.
        "sections": [
            {
                "id": s.id,
                "title": s.title,
                "entries": [{"sigil": e.sigil, "name": e.name, "value": e.value} for e in s.entries],
                "comment_count": len(s.comments or []),
            }
            for s in doc.sections
            if str(s.id) != "$0"
        ],
        "glossary": {
            "sigil_count": len(doc.glossary.sigils) if doc.glossary else 0,
            "type_count": len(doc.glossary.types) if doc.glossary else 0,
        } if doc.glossary else {},
        "content": text,
        "size_bytes": len(text),
    }


def cortex_write(
    path: str | Path,
    content: str,
    *,
    force: bool = False,
) -> dict:
    """Parse *content* as CORTEX text and atomically write to *path*.

    BLP-005: Uses ArqUX's own reader (cortex_to_dict) and atomic
    writer (atomic_write_json) instead of CODEC-CORTEX transactions.

    Validates before writing (if CODEC-CORTEX validator is available).
    Returns the write result dict.
    """
    path = str(Path(path).resolve())

    # Parse content to dict using ArqUX reader.
    doc = cortex_to_dict(content)

    # Fail-closed loss gate (issue
    # 2026-12-10-cortex-write-trunca-silenciosamente-cortex-sin-s): entries or
    # comments outside any section have no representation in the model, so
    # regenerating the document would silently delete them — the exact vector
    # that reduced a 356-byte vault-policy to 42 bytes while reporting ok.
    # Applies to every .cortex artifact, not only brains.
    unplaced = doc.get("unplaced") or {}
    lost_entries = int(unplaced.get("entries") or 0)
    lost_comments = int(unplaced.get("comments") or 0)
    if (lost_entries or lost_comments) and not force:
        return {
            "path": path,
            "error": (
                f"Content is lossy: {lost_entries} entry(ies) and "
                f"{lost_comments} comment(s) sit outside any section and would "
                f"be dropped. Use force=True to override."
            ),
            "diagnostics": [
                f"[E_LOSS] unplaced_entries={lost_entries} "
                f"unplaced_comments={lost_comments}"
            ],
        }

    # Optional validation via CODEC-CORTEX (if available).
    # T-027: brain-level validation applies to BRAINS only (see
    # _read_and_mutate below for rationale).
    from ...constants import BRAIN_CORTEX, META_BRAIN_CORTEX
    if Path(path).name in (BRAIN_CORTEX, META_BRAIN_CORTEX):
        # codec-cortex is a core dependency since 1.0.0 — a missing codec on
        # a brain write is a broken install, not a degradable case: fail
        # closed instead of writing an unvalidated brain.
        requires_codec_cortex()
        requires_capability("validate")
        try:
            ast_doc = _cc_parser.parse_cortex(content, path=path)
        except Exception as exc:
            # silent_corruption: content the strict parser cannot read must
            # never be written and reported as valid — a parse failure is a
            # hard stop, not a skippable diagnostic.
            if not force:
                return {
                    "path": path,
                    "error": f"Content is not parseable under codec-cortex 1.0 ({exc}). Use force=True to override.",
                    "diagnostics": [f"[PARSE] {exc}"],
                }
        else:
            try:
                diags = _cc_validator.validate(ast_doc)
                diags = filter_dialect_false_positives(ast_doc, diags)
                errors = [d for d in diags if d.get("severity") == "error"]
                if errors and not force:
                    return {
                        "path": path,
                        "error": f"Validation failed ({len(errors)} errors). Use force=True to override.",
                        "diagnostics": [f"[{d.get('code','?')}] {d.get('message','')} (line {d.get('line','?')})" for d in errors],
                    }
            except Exception as exc:
                # silent_corruption: a validator that cannot run must not be
                # treated as approval. Fail closed unless force is explicit.
                if not force:
                    return {
                        "path": path,
                        "error": f"Validator unavailable or failed ({exc}). Use force=True to override.",
                        "diagnostics": [f"[VALIDATION_UNAVAILABLE] {exc}"],
                    }

        # REQ-04: loss-report gate — a brain write must round-trip through
        # our own serializer with loss_count == 0 (no entry dropped when
        # re-parsed). Same brains-only scope as the strict-parse gate.
        loss = _roundtrip_loss_count(content)
        if loss and not force:
            return {
                "path": path,
                "error": f"Round-trip loss detected ({loss} entries would be dropped). Use force=True to override.",
                "diagnostics": [f"[E_LOSS] loss_count={loss}"],
            }

    # REQ-10: CODE-enforced policy hooks on governed writes. Rules whose
    # `on:` glob matches this operation run pre-write; violations block.
    blocked = _policy_gate(path, "cortex.write", content, force=force)
    if blocked is not None:
        return blocked

    result = atomic_write_json(doc, path)
    return {
        "path": result.path,
        "bytes_written": result.bytes_written,
        "backup": result.backup,
        "diagnostics": [],
        "dry_run": result.dry_run,
    }


def _roundtrip_loss_count(text: str) -> int | None:
    """Count entries lost across the codec's own C14N round-trip.

    REQ-04 ``loss-report``: parse *text* with ``codec_cortex.dispatcher``,
    canonicalize (C14N-1.0), re-parse, and compare ``(section, symbol,
    name)`` keys. Returns the number of source ideas absent after the
    round-trip, or ``None`` when the source cannot be measured (the
    strict-parse gate reports that case). Raises ``RuntimeError`` when the
    codec is unavailable — it is a core dependency since 1.0.0, so absence
    means a broken install, not a degradable case.
    """
    try:
        from codec_cortex import dispatcher as _disp
    except ImportError as exc:
        raise RuntimeError(
            "CODEC-CORTEX is required. Install with: pip install codec-cortex>=1.0,<1.1"
        ) from exc
    try:
        doc1 = _disp.parse_cortex(text)
        keys1 = {
            (s.id, i.symbol, i.name)
            for s in doc1.sections
            for i in s.ideas
        }
        canon = _disp.canonicalize(doc1)
        doc2 = _disp.parse_cortex(canon)
        keys2 = {
            (s.id, i.symbol, i.name)
            for s in doc2.sections
            for i in s.ideas
        }
    except Exception:
        return None
    return len(keys1 - keys2)


#: Placeholder markers left in entry values by templates (``<timestamp>``,
#: ``<workspace-root>`` ...). Family I reports them aggregated, never per
#: entry — the W001 signal-noise lesson applies to info codes too.
_INFO_PLACEHOLDER_RE = re.compile(r"<[a-zA-Z][a-zA-Z0-9_-]*>")
# BLP-008: known template tokens remain I002 even inside free-text fields;
# arbitrary `<token>` in prose (e.g. runs/<run-id>/) is not structural noise.
_KNOWN_TEMPLATE_PLACEHOLDERS = frozenset({
    "timestamp", "workspace-root", "project", "project-name", "agent",
    "agent-id", "date", "cycle", "blp", "task", "summary", "scope", "name",
    "email", "url",
})
_FREE_TEXT_FIELDS = frozenset({
    "summary", "output", "outcome", "input", "lesson", "content", "current",
    "what", "description", "detail", "evidence", "cause", "prevention", "note",
    "message",
})


def _text_has_placeholder(value: object, *, free_text: bool) -> bool:
    text = str(value or "")
    if not text:
        return False
    if _INFO_PLACEHOLDER_RE.fullmatch(text.strip()):
        return True
    for match in _INFO_PLACEHOLDER_RE.finditer(text):
        token = match.group(0)[1:-1].lower()
        if not free_text or token in _KNOWN_TEMPLATE_PLACEHOLDERS:
            return True
    return False


def _entry_has_placeholder(value: object) -> bool:
    if isinstance(value, dict):
        for key, item in value.items():
            free_text = str(key).casefold() in _FREE_TEXT_FIELDS
            values = item if isinstance(item, (list, tuple)) else [item]
            for nested in values:
                if isinstance(nested, dict):
                    if _entry_has_placeholder(nested):
                        return True
                elif _text_has_placeholder(nested, free_text=free_text):
                    return True
        return False
    if isinstance(value, (list, tuple)):
        return any(_entry_has_placeholder(item) for item in value)
    return _text_has_placeholder(value, free_text=False)


def _info_diagnostics(doc: object) -> list[str]:
    """ArqUX-native informational diagnostics (family I, BLP-006).

    Appended to the cortex.verify report alongside codec diagnostics.
    Contract: informational codes NEVER affect ``valid`` — only codec
    ``severity == "error"`` diagnostics invalidate. Findings are
    aggregated per file (counts + first occurrences), not per entry.
    """
    from ...constants import (
        I001_CODEC_BACKEND_INFO,
        I002_PLACEHOLDER_VALUE,
        I003_EMPTY_SECTION,
    )
    from ...cortex.codec_compat import codec_info

    out: list[str] = []
    info = codec_info()
    out.append(
        f"[{I001_CODEC_BACKEND_INFO}] codec backend="
        f"{info.package or 'none'}/{info.parser or 'none'} "
        f"version={info.version or 'unknown'}"
    )

    placeholder_names: list[str] = []
    empty_sections: list[str] = []
    for section in getattr(doc, "sections", None) or []:
        entries = (
            getattr(section, "entries", None)
            or getattr(section, "ideas", None)
            or []
        )
        section_id = str(getattr(section, "id", "?"))
        if not entries and section_id != "$0":
            empty_sections.append(section_id)
        for entry in entries:
            value = getattr(entry, "value", "")
            if _entry_has_placeholder(value):
                sigil = getattr(entry, "sigil", "?")
                name = getattr(entry, "name", "?")
                placeholder_names.append(f"{sigil}:{name}")

    if placeholder_names:
        shown = ", ".join(placeholder_names[:5])
        extra = (
            f" (+{len(placeholder_names) - 5} more)"
            if len(placeholder_names) > 5
            else ""
        )
        out.append(
            f"[{I002_PLACEHOLDER_VALUE}] {len(placeholder_names)} "
            f"entrie(s) con valores placeholder: {shown}{extra}"
        )
    if empty_sections:
        shown = ", ".join(empty_sections[:8])
        extra = (
            f" (+{len(empty_sections) - 8} more)"
            if len(empty_sections) > 8
            else ""
        )
        out.append(
            f"[{I003_EMPTY_SECTION}] {len(empty_sections)} "
            f"seccion(es) sin entradas: {shown}{extra}"
        )
    return out


def cortex_verify(path: str | Path) -> dict:
    """Verify a .cortex file using CODEC-CORTEX validator.

    Returns a dict with path, valid (bool), diagnostics.

    Raises RuntimeError if CODEC-CORTEX is not available.
    """
    requires_codec_cortex()
    requires_capability("validate")
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    doc = _cc_parser.parse_cortex(text, path=str(path))
    diags = _cc_validator.validate(doc)
    diags = filter_dialect_false_positives(doc, diags)
    errors = [d for d in diags if d.get("severity") == "error"]
    diagnostics = [
        f"[{d.get('code','?')}] {d.get('message','')} (line {d.get('line','?')})"
        for d in diags
    ]
    diagnostics.extend(_info_diagnostics(doc))
    hash_errors = _seal_hash_errors(path) if path.name == "seal.cortex" else []
    diagnostics.extend(hash_errors)
    # REQ-10: learn-policies.cortex rule entries must declare enforce levels.
    policy_errors: list[str] = []
    if path.name == "learn-policies.cortex":
        from ..policy_engine import validate_policy_text

        policy_errors = validate_policy_text(text)
        diagnostics.extend(e for e in policy_errors if not e.startswith("[PARSE]"))
    # REQ-04: report the round-trip loss_count alongside the structural
    # diagnostics; a positive count is an integrity error on brains.
    loss_count = _roundtrip_loss_count(text)
    if loss_count:
        diagnostics.append(f"[E_LOSS] loss_count={loss_count} (line ?)")
    return {
        "path": str(path),
        "valid": len(errors) == 0 and not hash_errors and not policy_errors and not loss_count,
        "diagnostics": diagnostics,
        "sections": len(doc.sections),
        "entries": sum(len(s.entries) for s in doc.sections),
        "loss_count": loss_count,
    }


def cortex_error_diagnostics(path: str | Path) -> list[str]:
    """Error-severity diagnostics for *path*, formatted like cortex_verify.

    Same pipeline as :func:`cortex_verify` (strict parse → level-policy
    validate → dialect false-positive filter) restricted to channels that
    can invalidate: codec ``severity == "error"`` diagnostics, seal hash
    drift, learn-policy enforce levels and round-trip ``loss_count``.
    Informational/warning diagnostics are excluded on purpose — guarded
    writers diff these lists around a mutation and info content (counts,
    name lists) legitimately changes without being an error (issue
    2026-11-20: diffing the flattened diagnostics let a valid handoff
    roll back on a shifted I002_PLACEHOLDER_VALUE message).
    """
    requires_codec_cortex()
    requires_capability("validate")
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    doc = _cc_parser.parse_cortex(text, path=str(path))
    diags = _cc_validator.validate(doc)
    diags = filter_dialect_false_positives(doc, diags)
    diagnostics = [
        f"[{d.get('code', '?')}] {d.get('message', '')} (line {d.get('line', '?')})"
        for d in diags
        if d.get("severity") == "error"
    ]
    if path.name == "seal.cortex":
        diagnostics.extend(_seal_hash_errors(path))
    if path.name == "learn-policies.cortex":
        from ..policy_engine import validate_policy_text

        # Unlike cortex_verify's display list, include the "[PARSE]"
        # pseudo-diagnostics too: they count toward ``valid`` there, so a
        # guarded writer's diff must see them (Heimdall F1, issue
        # 2026-11-20).
        diagnostics.extend(validate_policy_text(text))
    loss_count = _roundtrip_loss_count(text)
    if loss_count:
        diagnostics.append(f"[E_LOSS] loss_count={loss_count} (line ?)")
    return diagnostics


def _seal_hash_errors(seal_path: Path) -> list[str]:
    """Recompute the SHA-256 of every artifact listed in a ``seal.cortex``.

    REQ-03: ``cycle.close`` seals each cycle artifact; drift is reported
    as ``ERR_HASH_MISMATCH`` (severity error) when a file changed or the
    seal references a missing artifact.
    """
    import hashlib
    import re

    errors: list[str] = []
    text = seal_path.read_text(encoding="utf-8")
    for match in re.finditer(
        r'^HSH:[A-Za-z0-9_]+\{file:"([^"]+)",\s*sha256:"([0-9a-f]{64})"\}',
        text,
        re.MULTILINE,
    ):
        rel, recorded = match.group(1), match.group(2)
        artifact = seal_path.parent / rel
        if not artifact.exists():
            errors.append(
                f"[ERR_HASH_MISMATCH] seal artifact missing: {rel} (line ?)"
            )
            continue
        actual = hashlib.sha256(artifact.read_bytes()).hexdigest()
        if actual != recorded:
            errors.append(
                f"[ERR_HASH_MISMATCH] {rel}: recorded={recorded[:12]}… "
                f"actual={actual[:12]}… (line ?)"
            )
    return errors


def cortex_render(path: str | Path, profile: str | None = None) -> str:
    """Render a .cortex file to HCORTEX READ markdown.

    ``profile`` selects the HCORTEX reading profile (MIN, RECOVERY, WORK,
    FULL). ``None`` keeps the renderer default (WORK, P0-P2), which omits
    every P3-P5 entry. Pass ``"FULL"`` to project the complete content.

    Returns the rendered markdown text.

    Raises RuntimeError if CODEC-CORTEX is not available.
    """
    requires_codec_cortex()
    requires_capability("render_hcortex_read")
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    doc = _cc_parser.parse_cortex(text, path=str(path))
    if profile is None:
        return _cc_renderer.render_hcortex_read(doc)
    return _cc_renderer.render_hcortex_read(doc, profile=profile)


# --- _cortex_crud -- partial file mutation via ArqUX CRUD (BLP-005) ---------


def _policy_gate(
    path: Path | str,
    operation: str,
    content: str,
    *,
    force: bool,
) -> dict | None:
    """REQ-10 (CYCLE-21/BLP-006): CODE policy hooks on governed write deltas.

    Called BEFORE the mutation with the delta the write introduces — the
    serialized new entry, the incoming ``set_``/``replace_body`` — never the
    whole document: scanning the full artifact would re-flag pre-existing
    content and deadlock governance (the corpus's own ``task:"<slug>"`` AUD
    entries trip the raw ``sk-`` token pattern).

    ``force=True`` is the explicit bypass, mirroring ``cortex.write``.
    """
    from ..policy_engine import evaluate_write_hooks

    violations = evaluate_write_hooks(path, operation, content, when="pre")
    if violations and not force:
        return {
            "path": str(path),
            "error": (
                f"Policy hook blocked the write ({len(violations)} violation(s)). "
                "Use force=True to override."
            ),
            "diagnostics": violations,
        }
    return None


def _entry_delta(sigil: str, name: str, value: str | dict) -> str:
    """Serialize the entry an add/update introduces — the policy delta."""
    if isinstance(value, dict):
        return _format_entry({"sigil": sigil, "name": name, "attrs": value})
    return _format_entry({"sigil": sigil, "name": name, "body": value})


def _read_and_mutate(
    path: Path,
    mutate_fn,
    *,
    force: bool = False,
    dry_run: bool = False,
) -> dict:
    """Read a .cortex file, apply *mutate_fn* on the dict, and write.

    BLP-005: Uses ArqUX's reader (cortex_to_dict) to parse, applies
    *mutate_fn* on the JSON dict model, and writes atomically via
    atomic_write_json.

    *mutate_fn* receives the parsed dict and returns it (modified).
    """
    from ...concurrency import reentrant_file_lock

    # CYCLE-14 / BLP-001: this is the read-modify-write of every governed
    # artifact. Without exclusion two processes both read the old text and the
    # second write silently discards the first one (measured: ~55% of
    # concurrent cortex.entry.add calls lost). The lock is reentrant, so
    # callers that already hold the brain lock are not blocked by it.
    with reentrant_file_lock(path.with_name(path.name + ".lock")):
        text = path.read_text(encoding="utf-8")
        doc = cortex_to_dict(text)
        doc = mutate_fn(doc)
        return _write_mutated(path, doc, force=force, dry_run=dry_run)


def _write_mutated(path: Path, doc: dict, *, force: bool, dry_run: bool) -> dict:
    """Validate and write a mutated document. Caller holds the artifact lock."""

    # Optional validation via CODEC-CORTEX (if available).
    # T-027: brain-level validation applies to BRAINS only. Issue/task/
    # artifact .cortex files are governed by their own handlers (issue.*,
    # task.*, ...) with artifact-specific rules; running the brain
    # validator on them produced false positives (E024/E032 on issue
    # files) that trained operators to reach for force=True — eroding
    # the safety net (issue 2026-09-29 / 2026-09-21).
    from ...constants import BRAIN_CORTEX, META_BRAIN_CORTEX
    from ...state import _HAS_CODEC_CORTEX as _cc_available
    if (
        path.name in (BRAIN_CORTEX, META_BRAIN_CORTEX)
        and _cc_available
        and _cc_validator is not None
    ):
        try:
            # Re-serialize to text for CODEC validation.
            cortex_text = write_cortex_from_json(doc)
            ast_doc = _cc_parser.parse_cortex(cortex_text, path=str(path))
        except Exception as exc:
            # silent_corruption: if our own serialization does not re-parse,
            # the write must not proceed as if validated (t009).
            if not force:
                return {
                    "error": f"Serialized content is not parseable under codec-cortex 1.0 ({exc}). Use force=True to override.",
                    "diagnostics": [f"[PARSE] {exc}"],
                }
        else:
            try:
                diags = _cc_validator.validate(ast_doc)
                diags = filter_dialect_false_positives(ast_doc, diags)
                errors = [d for d in diags if d.get("severity") == "error"]
                if errors and not force:
                    return {
                        "error": f"Validation failed ({len(errors)} errors). Use force=True to override.",
                        "diagnostics": [f"[{d.get('code','?')}] {d.get('message','')}" for d in errors],
                    }
            except Exception as exc:
                # silent_corruption: a validator that cannot run must not be
                # treated as approval. Fail closed unless force is explicit.
                if not force:
                    return {
                        "error": f"Validator unavailable or failed ({exc}). Use force=True to override.",
                        "diagnostics": [f"[VALIDATION_UNAVAILABLE] {exc}"],
                    }

    if dry_run:
        return {"dry_run": True, "path": str(path), "diagnostics": []}
    try:
        # BLP-005: the pin is codec-cortex>=1.0 — write_cortex_from_json now
        # emits the 1.0 dialect ($0:format + executable declarations) in both
        # modes, so the original BUG-1 constraint (0.6.x validator rejecting
        # the dialect line) no longer exists. ``strict=False`` keeps only its
        # remaining role: skip migration normalization of legacy glossary data.
        result = atomic_write_json(doc, str(path), strict=False)
    except Exception as e:
        return {"error": f"Atomic write failed: {e}", "non_bypassable": True}

    # file_bytes must describe the artifact as it exists after the replace,
    # not the serialized text in memory — when a concurrent writer is racing
    # this write the on-disk truth wins (issue 2026-11-17). Falls back to the
    # in-memory byte count if stat fails (e.g. exotic filesystems).
    try:
        file_bytes = path.stat().st_size
    except OSError:
        file_bytes = result.bytes_written

    return {
        "path": str(path),
        "bytes_written": result.bytes_written,
        "file_bytes": file_bytes,
        "backup": result.backup,
        "diagnostics": [],
    }


def crud_section_id_for_title(
    path: str | Path,
    title: str,
    *,
    fallback: str | None = None,
) -> str | None:
    """Resolve a section id by its *title* in the target .cortex file.

    Title-based resolution (vigente): writers must target the section that
    exists under its canonical title, not a hard-coded ``$N`` — section
    numbering legitimately drifts between layouts (legacy vs GRADIENT-12).
    Returns *fallback* when the file or the titled section is missing.
    """
    p = Path(path)
    want = str(title or "").strip().upper()
    if not p.exists() or not want:
        return fallback
    try:
        doc = cortex_to_dict(p.read_text(encoding="utf-8"))
    except Exception:
        return fallback
    for sec in doc.get("sections") or []:
        if not isinstance(sec, dict):
            continue
        if str(sec.get("title") or "").strip().upper() == want:
            sid = str(sec.get("id") or "").strip()
            if sid:
                return sid if sid.startswith("$") else f"${sid}"
    return fallback


def crud_read(path: str | Path, selector: str) -> dict:
    """Read entries matching *selector* from a .cortex file.

    BLP-005: Uses ArqUX's reader + select_entries.

    Supports both ``$N/SIGIL:name`` (ArqUX format) and ``SIGIL:name``
    (legacy CODEC format without section prefix). When no section
    prefix is given, all sections are searched.

    Returns a dict with ``entries`` (list of matched entries).
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(str(path))
    text = path.read_text(encoding="utf-8")
    doc = cortex_to_dict(text)

    # T-022: reject the deprecated '_' name before the legacy-selector
    # fallback can swallow the deprecation error.
    import re as _re

    if _re.search(r"(?:^|/)[A-Za-z][A-Za-z0-9]*:_$", selector.strip()):
        raise ValueError(
            f"Selector name '_' is deprecated and rejected (T-022): {selector!r}. "
            f"Use the exact entry name or '*'."
        )

    # Try ArqUX selector format first ($N/SIGIL:name).
    try:
        entries = _ax_select_entries(doc, selector)
    except ValueError:
        # Fallback: legacy CODEC selector without section prefix (SIGIL:name).
        # Search all sections for matching sigil/name.
        entries = _select_all_sections(doc, selector)

    return {
        "path": str(path),
        "selector": selector,
        "entries": [
            {"sigil": e.get("sigil"), "name": e.get("name"), "section": e.get("section"), "value": e.get("attrs") or e.get("body")}
            for e in entries
        ],
    }


def crud_add(
    path: str | Path,
    section: str,
    sigil: str,
    name: str,
    value: str | dict,
    *,
    create_section: bool = False,
    section_title: str | None = None,
    force: bool = False,
    dry_run: bool = False,
) -> dict:
    """Add an entry to a .cortex file.

    BLP-005: Uses ArqUX's add_entry + atomic_write_json.

    Returns the write result dict.
    """
    p = Path(path)

    # Parse value: if it's a string that looks like attrs, try to parse it.
    parsed_value = _parse_value(value)

    # BLP-006: policy gate on the delta this add introduces.
    blocked = _policy_gate(p, "cortex.entry.add", _entry_delta(sigil, name, parsed_value), force=force)
    if blocked is not None:
        return blocked

    def _add(doc):
        _ax_add_entry(
            doc, section, sigil, name, parsed_value,
            create_section=create_section,
            section_title=section_title,
        )
        return doc

    result = _read_and_mutate(p, _add, force=force, dry_run=dry_run)
    if "error" not in result:
        # Mirror the entry model add_entry appended so entry_text is the
        # exact serialized form the writer put on disk (quoting included).
        if isinstance(parsed_value, dict):
            entry = {"sigil": sigil, "name": name, "attrs": parsed_value}
        else:
            entry = {"sigil": sigil, "name": name, "body": parsed_value}
        result["entry_text"] = _format_entry(entry)
    return result


def crud_update(
    path: str | Path,
    selector: str,
    *,
    set_: dict | None = None,
    replace_body: str | None = None,
    append: bool = False,
    force: bool = False,
    dry_run: bool = False,
) -> dict:
    """Update an entry selected by *selector* in a .cortex file.

    BLP-005: Uses ArqUX's update_entry + atomic_write_json.
    Note: ArqUX's update_entry does NOT have a ``force`` parameter.

    Supports both ``$N/SIGIL:name`` (ArqUX format) and ``SIGIL:name``
    (legacy CODEC format without section prefix).

    For attrs entries use ``set_`` (dict of key/value pairs to merge).
    For cuerpo/bloque entries use ``replace_body``.
    """
    p = Path(path)

    # BLP-006: policy gate on the incoming material (set_ pairs and/or the
    # replacement/append body). Deleting or moving entries introduces no
    # content — their delta is empty by construction.
    delta_parts = []
    if set_:
        delta_parts.append(", ".join(f"{k}:{v}" for k, v in set_.items()))
    if replace_body is not None:
        delta_parts.append(str(replace_body))
    blocked = _policy_gate(p, "cortex.entry.update", "\n".join(delta_parts), force=force)
    if blocked is not None:
        return blocked

    def _update(doc):
        resolved = _resolve_legacy_selector(doc, selector, allow_deprecated=force)
        _ax_update_entry(
            doc, resolved,
            set_=set_, replace_body=replace_body, append=append,
            allow_deprecated=force,
        )
        return doc

    return _read_and_mutate(p, _update, force=force, dry_run=dry_run)


def crud_replace_attrs(
    path: str | Path,
    selector: str,
    value: dict,
    *,
    force: bool = False,
    dry_run: bool = False,
) -> dict:
    """Replace an attrs entry's full value in one locked read-modify-write.

    BLP-009: ``crud_update`` merges ``set_`` (correct for incremental
    updates); a workspace pointer that changes project must drop stale keys.
    This helper deletes and re-adds the matched entry inside the same
    document mutation and atomic write.
    """
    p = Path(path)
    if not isinstance(value, dict):
        raise ValueError(f"value must be dict, got {type(value).__name__}")
    delta = ", ".join(f"{k}:{v}" for k, v in value.items())
    blocked = _policy_gate(p, "cortex.entry.update", delta, force=force)
    if blocked is not None:
        return blocked

    def _replace(doc):
        resolved = _resolve_legacy_selector(doc, selector, allow_deprecated=force)
        m = re.match(r"^(\$\d+)/([A-Za-z][A-Za-z0-9]*):([A-Za-z0-9_]+)$", resolved)
        if not m:
            raise ValueError(f"cannot replace attrs entry: {selector!r}")
        section, sigil, name = m.groups()
        _ax_delete_entry(doc, resolved, allow_deprecated=force)
        _ax_add_entry(doc, section, sigil, name, dict(value), create_section=False)
        return doc

    return _read_and_mutate(p, _replace, force=force, dry_run=dry_run)


def crud_delete(
    path: str | Path,
    selector: str,
    *,
    force: bool = False,
    dry_run: bool = False,
) -> dict:
    """Delete an entry matching *selector* from a .cortex file.

    BLP-005: Uses ArqUX's delete_entry + atomic_write_json.
    Note: ArqUX's delete_entry does NOT have a ``force`` parameter.

    Supports both ``$N/SIGIL:name`` (ArqUX format) and ``SIGIL:name``
    (legacy CODEC format without section prefix).
    """
    p = Path(path)

    # BLP-006: the hook still runs (uniform route coverage); a delete
    # introduces no content, so its delta is empty.
    blocked = _policy_gate(p, "cortex.entry.delete", "", force=force)
    if blocked is not None:
        return blocked

    def _delete(doc):
        resolved = _resolve_legacy_selector(doc, selector, allow_deprecated=force)
        _ax_delete_entry(doc, resolved, allow_deprecated=force)
        return doc

    return _read_and_mutate(p, _delete, force=force, dry_run=dry_run)


def crud_move(
    path: str | Path,
    selector: str,
    to_section: str,
    *,
    force: bool = False,
    dry_run: bool = False,
) -> dict:
    """Move an entry from its current section to *to_section*.

    BLP-005: Uses ArqUX's move_entry + atomic_write_json.

    Supports both ``$N/SIGIL:name`` (ArqUX format) and ``SIGIL:name``
    (legacy CODEC format without section prefix).
    """
    p = Path(path)

    # BLP-006: uniform route coverage; a move introduces no new content.
    blocked = _policy_gate(p, "cortex.entry.move", "", force=force)
    if blocked is not None:
        return blocked

    def _move(doc):
        resolved = _resolve_legacy_selector(doc, selector, allow_deprecated=force)
        _ax_move_entry(doc, resolved, to_section, allow_deprecated=force)
        return doc

    return _read_and_mutate(p, _move, force=force, dry_run=dry_run)


def crud_list(
    path: str | Path,
    *,
    section: str | None = None,
    sigil: str | None = None,
) -> dict:
    """List entries in a .cortex file, optionally filtered by section or sigil.

    BLP-005: Uses ArqUX's reader + list_entries.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(str(path))
    text = path.read_text(encoding="utf-8")
    doc = cortex_to_dict(text)
    entries = _ax_list_entries(doc, section=section, sigil=sigil)

    return {
        "path": str(path),
        "entries": [
            {"sigil": e.get("sigil"), "name": e.get("name"), "section": e.get("section"), "value": e.get("attrs") or e.get("body")}
            for e in entries
        ],
    }


# --- Helpers ----------------------------------------------------------------


def _resolve_legacy_selector(doc: dict, selector: str, *,
                             allow_deprecated: bool = False) -> str:
    """Convert a legacy CODEC selector (``SIGIL:name``) to ArqUX format.

    If *selector* is already in ``$N/SIGIL:name`` format, return as-is.
    If *selector* is in legacy ``SIGIL:name`` format, find the section
    containing the matching entry and return ``$N/SIGIL:name``.

    For wildcard selectors (``SIGIL:*``), returns the first section
    that contains entries with that sigil.

    The legacy ``SIGIL:_`` form is rejected with ValueError (T-022).

    Raises ``ValueError`` if no matching section is found or the
    selector uses '_'.
    """
    import re
    if not isinstance(selector, str):
        raise ValueError(f"Invalid selector: {selector!r}")
    # Already in $N/ format?
    if selector.strip().startswith("$"):
        return selector
    # Parse SIGIL:name or SIGIL:*
    m = re.match(r"^([A-Za-z][A-Za-z0-9]*):(.+)$", selector.strip())
    if not m:
        raise ValueError(f"Invalid selector: {selector!r}")
    sigil = m.group(1)
    name = m.group(2)

    if name == "_":
        raise ValueError(
            f"Selector name '_' is deprecated and rejected (T-022): {selector!r}. "
            f"Use the exact entry name or 'SIGIL:*'."
        )

    # The glossary pseudo-section ($0) holds sigil declarations such as
    # GSIG:* — they are not numbered sections but are valid targets.
    glossary = doc.get("glossary")
    if isinstance(glossary, dict):
        for entry in glossary.get("symbols", []):
            if entry.get("sigil") != sigil:
                continue
            if name == "*" or entry.get("name") == name:
                return f"$0/{sigil}:{name}"

    for sec in doc.get("sections", []):
        for entry in sec.get("entries", []):
            if entry.get("sigil") != sigil:
                continue
            if name == "*" or entry.get("name") == name:
                return f"{sec['id']}/{sigil}:{name}"
    raise ValueError(f"No entries match selector {selector!r}")


def _select_all_sections(doc: dict, selector: str) -> list[dict]:
    """Search all sections for entries matching a legacy CODEC selector.

    Handles selectors without a section prefix:
    - ``SIGIL:name`` → match entries with this sigil and name in any section.
    - ``SIGIL:*`` → match all entries with this sigil in any section.

    The legacy ``SIGIL:_`` form is rejected with ValueError (T-022).

    Returns a list of entry dicts annotated with ``section`` info.
    """
    import re
    if not isinstance(selector, str):
        return []
    # Parse SIGIL:name or SIGIL:*
    m = re.match(r"^([A-Za-z][A-Za-z0-9]*):(.+)$", selector.strip())
    if not m:
        return []
    sigil = m.group(1)
    name = m.group(2)

    if name == "_":
        raise ValueError(
            f"Selector name '_' is deprecated and rejected (T-022): {selector!r}. "
            f"Use the exact entry name or 'SIGIL:*'."
        )

    results: list[dict] = []
    glossary = doc.get("glossary")
    if isinstance(glossary, dict):
        for entry in glossary.get("symbols", []):
            if entry.get("sigil") != sigil:
                continue
            if name == "*" or name.endswith("*") and str(entry.get("name", "")).startswith(name[:-1]) or entry.get("name") == name:
                results.append({
                    "sigil": entry.get("sigil"),
                    "name": entry.get("name"),
                    "section": "$0",
                    "attrs": entry.get("attrs"),
                    "body": entry.get("body"),
                })
    for sec in doc.get("sections", []):
        sec_id = sec.get("id", "")
        for entry in sec.get("entries", []):
            if entry.get("sigil") != sigil:
                continue
            if name == "*" or name.endswith("*") and str(entry.get("name", "")).startswith(name[:-1]) or entry.get("name") == name:
                results.append({
                    "sigil": entry.get("sigil"),
                    "name": entry.get("name"),
                    "section": sec_id,
                    "attrs": entry.get("attrs"),
                    "body": entry.get("body"),
                })
    return results


def _parse_value(value: str | dict) -> str | dict:
    """Parse a value into the form expected by add_entry.

    If *value* is a dict, return it as-is (attrs entry).
    If *value* is a string that looks like attrs (``key:val, key2:val2``),
    attempt to parse it into a dict.
    Otherwise, return the string as-is (cuerpo body entry).
    """
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        # Try to parse as attrs: "key:val, key2:val2"
        # This is a best-effort parse — if it doesn't look like attrs,
        # treat it as a cuerpo body string.
        stripped = value.strip()
        if not stripped:
            return value
        # Heuristic: if it contains key:value pairs with commas, try parsing.
        if ":" in stripped and not stripped.startswith("{"):
            try:
                from ...formats import _parse_attrs
                parsed = _parse_attrs(stripped)
                if parsed:
                    return parsed
            except Exception:
                pass
        return value
    return value


# --- Backward-compatibility alias -------------------------------------------


# BLP-005: _parse_and_mutate was the old name (CODEC-CORTEX era).
# Renamed to _read_and_mutate to reflect the new ArqUX-based implementation.
# Alias kept for backward compatibility with imports in __init__.py / state.py.
_parse_and_mutate = _read_and_mutate
