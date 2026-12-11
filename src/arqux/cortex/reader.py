"""BLP-004: CORTEX text → dict JSON model converter.

ARQUX's own parser is the single authority (CODEC-CORTEX is a
format convention, not an implementation — T-028).

The returned dict matches the input model expected by
:mod:`arqux.cortex.writer` (BLP-001)::

    {
        "glossary": {"header": "$0", "comments": [...], "symbols": [...]},
        "sections": [
            {
                "id": "$N",
                "title": "...",
                "entries": [
                    {"sigil": "LNG", "name": "test", "attrs": {...}},
                    {"sigil": "AXM", "name": "rule1", "body": "multi-line text"}
                ],
                "comments": [...]
            }
        ]
    }
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

__all__ = ["cortex_structure_problems", "cortex_to_dict"]


# ---------------------------------------------------------------------------
# Parser ownership
# ---------------------------------------------------------------------------
# ARQUX's own parser (_parse_fallback) is the single authority. External
# codec-cortex packages are convention-only and are never preferred — an
# installed codec must not silently diverge from ARQUX parse semantics.


# ---------------------------------------------------------------------------
# Regex fallback patterns
# ---------------------------------------------------------------------------

# Section header:  $0  or  $1: TITLE  or  $19: ARQUX METADATA
_SECTION_RE = re.compile(
    r"^(?P<id>\$\d+(?:\.\d+)?)(?:\s*:\s*(?P<title>.+))?$"
)

# Single-line attrs entry:  SIGIL:name{key:"value", ...}
_ATTRS_INLINE_RE = re.compile(
    r"^(?P<sigil>[A-Z][A-Z0-9_]*)\s*:\s*(?P<name>[^\s{]+)\s*\{(?P<body>.*)\}\s*$"
)

# Multi-line entry start:  SIGIL:name{  (attrs may begin on the same line;
# the writer emits single-line opens whose quoted values re-wrap)
_ENTRY_START_RE = re.compile(
    r"^(?P<sigil>[A-Z][A-Z0-9_]*)\s*:\s*(?P<name>[^\s{]+)\s*\{"
)

# GSIG/GCON declarations in glossary — skip in fallback
_GSIG_RE = re.compile(r"^GSIG:|GCON:")

# CODEC-CORTEX 0.1 format declaration.  It is metadata for the dispatcher,
# not a second ArqUX section.
_FORMAT_DECL_RE = re.compile(r"^\$0:format\s*\{")

# Comment line
_COMMENT_RE = re.compile(r"^#")


# ---------------------------------------------------------------------------
# Regex fallback path (no CODEC-CORTEX)
# ---------------------------------------------------------------------------


def _is_escaped(text: str, pos: int) -> bool:
    """True when ``text[pos]`` is preceded by an odd run of backslashes."""
    n = 0
    j = pos - 1
    while j >= 0 and text[j] == "\\":
        n += 1
        j -= 1
    return n % 2 == 1


def _balanced_quotes(text: str) -> bool:
    """True when every unescaped ``"`` in *text* is paired."""
    return sum(1 for p, ch in enumerate(text) if ch == '"' and not _is_escaped(text, p)) % 2 == 0


@dataclass
class _FallbackState:
    """Accumulators threaded through the regex fallback scanner.

    ``unplaced_entries``/``unplaced_comments`` count content the model cannot
    represent (entries/comments outside any section). They are the loss signal
    that lets writers refuse a truncating round-trip: issue
    2026-12-10-cortex-write-trunca-silenciosamente-cortex-sin-s.
    """

    glossary_comments: list[str] = field(default_factory=list)
    glossary_symbols: list[dict[str, Any]] = field(default_factory=list)
    glossary_header: str = "$0"
    glossary_format_decl: str | None = None
    glossary_declarations: list[dict[str, Any]] = field(default_factory=list)
    sections: list[dict[str, Any]] = field(default_factory=list)
    current_section: dict[str, Any] | None = None
    current_comments: list[str] = field(default_factory=list)
    unplaced_entries: int = 0
    unplaced_comments: int = 0


def _open_section(st: _FallbackState, m: re.Match[str]) -> None:
    """Open the section a ``$N`` header introduces, closing the previous one."""
    sid = m.group("id")
    title = m.group("title")
    title = title.strip() if title else None

    # First section ($0) is glossary
    if sid == "$0" and not st.sections and st.current_section is None:
        st.glossary_header = sid
        # Comments before $0 are glossary comments
        st.glossary_comments = list(st.current_comments)
        st.current_comments = []
        st.current_section = {
            "id": sid,
            "title": None,  # glossary has no title in our model
            "entries": [],
            "comments": [],
        }
        # Don't add glossary to sections — handled separately
        # But we still need to track it for entry collection
        return

    # Close previous section
    if st.current_section is not None:
        if st.current_section.get("id") == "$0":
            # Comments accumulated after $0 header are glossary comments
            st.glossary_comments.extend(st.current_comments)
            # T-024: glossary entries round-trip as symbols
            st.glossary_symbols.extend(st.current_section.get("entries", []))
        else:
            # Append any pending comments to the section
            st.current_section["comments"].extend(st.current_comments)
            if st.current_section not in st.sections:
                st.sections.append(st.current_section)
    else:
        # Comments before the first numbered section have no home in the
        # model and would be dropped by the writer — count them as loss.
        st.unplaced_comments += len(st.current_comments)
        st.current_comments = []

    st.current_section = {
        "id": sid,
        "title": title,
        "entries": [],
        "comments": [],
    }
    st.sections.append(st.current_section)
    st.current_comments = []


def _consume_inline_entry(stripped: str, st: _FallbackState) -> bool:
    """Consume a single-line ``SIGIL:name{...}`` entry.

    Returns True when the line was handled by this branch.

    Quote-parity guard: a match whose quotes are unbalanced is really a
    multiline entry whose first fragment ends in `}` inside an open
    string — fall through to the depth scanner instead of truncating.
    """
    m = _ATTRS_INLINE_RE.match(stripped)
    if not (m and st.current_section is not None and _balanced_quotes(stripped)):
        return False

    sigil = m.group("sigil")
    name = m.group("name")
    body = m.group("body").strip()
    attrs = _parse_attrs_fallback(body)
    if attrs is not None:
        # Strict CODEC-CORTEX symbol declarations are executable
        # glossary metadata. They MUST round-trip (BLP-001 T-1.22/B):
        # the writer regenerates the document from this model, so
        # dropping them meant every governance write erased the
        # declarations and the artifact fell back to I001
        # UNDECLARED_SYMBOL. They are kept in a dedicated list, not as
        # ordinary glossary entries, so callers that iterate entries do
        # not see them as data.
        if st.current_section.get("id") == "$0" and {
            "type", "weight", "focus", "desc"
        }.issubset(attrs):
            st.glossary_declarations.append({
                "sigil": sigil, "name": name, "attrs": attrs,
            })
            return True
        st.current_section["entries"].append({
            "sigil": sigil, "name": name, "attrs": attrs,
        })
    else:
        # Can't parse attrs — treat as body
        st.current_section["entries"].append({
            "sigil": sigil, "name": name, "body": body,
        })
    return True


def _scan_multiline_entry(
    lines: list[str], i: int, stripped: str, m: re.Match[str]
) -> tuple[str, int]:
    """Consume a multi-line entry body, returning ``(body, next_index)``.

    Content may follow the opening brace on the same line; the entry
    closes when brace depth returns to 0, tracked outside quoted strings —
    quotes may stay open across physical lines.
    """
    body_lines = [stripped[m.end():]]
    i += 1
    depth = 1
    in_str = False
    done = False
    while i <= len(lines) and not done:
        line_txt = body_lines[-1]
        for pos, ch in enumerate(line_txt):
            if ch == '"' and not _is_escaped(line_txt, pos):
                in_str = not in_str
            elif not in_str and ch == "{":
                depth += 1
            elif not in_str and ch == "}":
                depth -= 1
                if depth == 0:
                    body_lines[-1] = line_txt[:pos].rstrip()
                    done = True
                    break
        if not done:
            if i >= len(lines):
                break
            body_lines.append(lines[i])
            i += 1
    return "\n".join(body_lines).strip("\n"), i


def _append_multiline_entry(
    st: _FallbackState, sigil: str, name: str, body: str
) -> None:
    """Append a multiline entry — as attrs when the body is an attrs map."""
    attrs = _parse_attrs_fallback(body)
    if attrs is not None and attrs:
        st.current_section["entries"].append({
            "sigil": sigil, "name": name, "attrs": attrs,
        })
    else:
        st.current_section["entries"].append({
            "sigil": sigil, "name": name, "body": body,
        })


def _finalise_fallback(st: _FallbackState) -> None:
    """Attach trailing comments and flush a trailing glossary section."""
    if st.current_comments:
        if st.current_section is not None and st.current_section.get("id") == "$0":
            st.glossary_comments.extend(st.current_comments)
        elif st.sections:
            st.sections[-1]["comments"].extend(st.current_comments)
        else:
            # No section at all: these comments would be dropped on rewrite.
            st.unplaced_comments += len(st.current_comments)

    # T-024: glossary entries at end-of-input round-trip as symbols
    if st.current_section is not None and st.current_section.get("id") == "$0":
        st.glossary_symbols.extend(st.current_section.get("entries", []))


def _parse_fallback(text: str) -> dict:
    """Regex-based fallback parser for CORTEX text.

    Best-effort: handles common patterns but may not cover all edge cases.
    """
    lines = text.split("\n")
    st = _FallbackState()
    i = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Skip empty lines
        if not stripped:
            i += 1
            continue

        # Comment line
        if _COMMENT_RE.match(stripped):
            st.current_comments.append(stripped)
            i += 1
            continue

        # CODEC-CORTEX's format declaration belongs to the existing glossary
        # and must not reopen $0 as a regular section in the ArqUX fallback.
        #
        # It must not be DISCARDED either (BLP-001 T-1.22): the writer regenerates
        # the document from this model, so dropping the line meant every
        # governance write silently reverted a migrated artifact from
        # ``$0:format{cortex:1.0}`` to a bare ``$0`` and the file fell back to
        # G010_FORMAT_REQUIRED. The declaration is preserved as glossary
        # metadata and re-emitted verbatim.
        if _FORMAT_DECL_RE.match(stripped):
            st.glossary_format_decl = stripped
            i += 1
            continue

        # Section header
        m = _SECTION_RE.match(stripped)
        if m:
            _open_section(st, m)
            i += 1
            continue

        # GSIG/GCON declarations — parse as ordinary entries so they round-trip
        # (BLP-020: skipping them silently destroyed the glossary on every
        # rewrite, the same corruption vector as T-032).
        if _consume_inline_entry(stripped, st):
            i += 1
            continue

        # Multi-line entry start:  SIGIL:name{  — an entry outside any section
        # has no home in the model; count it instead of dropping it silently.
        m = _ENTRY_START_RE.match(stripped)
        if m:
            if st.current_section is None:
                st.unplaced_entries += 1
                i += 1
                continue
            body, i = _scan_multiline_entry(lines, i, stripped, m)
            _append_multiline_entry(st, m.group("sigil"), m.group("name"), body)
            continue

        # Unrecognized line — skip
        i += 1

    _finalise_fallback(st)

    return {
        "glossary": {
            "header": st.glossary_header,
            "comments": st.glossary_comments,
            "symbols": st.glossary_symbols,
            "format_decl": st.glossary_format_decl,
            "declarations": st.glossary_declarations,
        },
        "sections": st.sections,
        # Content the model cannot represent. Callers that regenerate the
        # document MUST refuse the write unless this is zero (or explicit
        # force): otherwise entries outside sections vanish silently.
        "unplaced": {
            "entries": st.unplaced_entries,
            "comments": st.unplaced_comments,
        },
    }


# Full-body attrs pair: the WHOLE comma-delimited segment must be `key: value`.
# A body that merely contains a `word: value` fragment inside prose is NOT an
# attrs map — classifying it as one silently truncates the prose on the next
# write (kernel incident 2026-11-13: AXM:brain_first lost ~700 bytes).
_ATTR_PAIR_FULL_RE = re.compile(
    r"^\s*(?P<key>[A-Za-z_][A-Za-z0-9_]*)\s*:\s*"
    r'(?P<val>"(?:[^"\\]|\\.)*"'
    r"|true|false|null|-?\d+\.?\d*|[A-Za-z0-9_.\-]+)\s*$",
    re.DOTALL,
)


def _split_top_level_commas(body: str) -> list[str]:
    """Split *body* on commas outside quotes and ``[]{}()`` nesting."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    quote: str | None = None
    i = 0
    while i < len(body):
        c = body[i]
        if quote:
            buf.append(c)
            if c == "\\" and i + 1 < len(body):
                buf.append(body[i + 1])
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c in "\"'":
            quote = c
            buf.append(c)
            i += 1
            continue
        if c in "[{(":
            depth += 1
        elif c in "]})":
            depth = max(0, depth - 1)
        if c == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(c)
        i += 1
    parts.append("".join(buf))
    return parts


def _parse_attrs_fallback(body: str) -> dict | None:
    """Parse *body* as attrs only when the WHOLE body is a valid attrs map.

    Returns a dict of attrs, or ``None`` when the body is cuerpo/prose.
    Every top-level comma-delimited segment must match ``key: value`` in
    full; a single prose segment disqualifies the entry. This is the
    invariant that prevents a cuerpo from being re-interpreted (and
    truncated) as attrs on a later read-modify-write.
    """
    if not body.strip():
        return {}

    parts = [part for part in _split_top_level_commas(body) if part.strip()]
    if not parts:
        return None

    attrs: dict[str, Any] = {}
    for part in parts:
        m = _ATTR_PAIR_FULL_RE.match(part)
        if not m:
            return None
        attrs[m.group("key")] = _coerce_attr_value(m.group("val"))

    return attrs


def _coerce_attr_value(raw: str) -> Any:
    """Convert a raw attr value string to its Python type."""
    if raw.startswith('"') and raw.endswith('"'):
        # Unquote and unescape
        inner = raw[1:-1]
        return inner.replace('\\"', '"').replace("\\\\", "\\")
    if raw == "true":
        return True
    if raw == "false":
        return False
    # Try int
    try:
        return int(raw)
    except ValueError:
        pass
    # Try float
    try:
        return float(raw)
    except ValueError:
        pass
    return raw


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def cortex_to_dict(text: str) -> dict:
    """Parse CORTEX text and convert to ArqUX JSON dict model.

    ARQUX's own parser is the single authority — installed codec
    packages are never preferred (CODEC-CORTEX is a convention,
    not an implementation — T-028).

    Returns dict matching :mod:`arqux.cortex.writer` input model::

        {
            "glossary": {"header": "$0", "comments": [...], "symbols": [...]},
            "sections": [
                {"id": "$N", "title": "...", "entries": [...], "comments": [...]}
            ]
        }

    Parameters
    ----------
    text:
        CORTEX text string.

    Returns
    -------
    dict
        The JSON dict model.

    Raises
    ------
    ValueError
        If *text* is not a string.
    """
    if not isinstance(text, str):
        raise ValueError(f"Expected str, got {type(text).__name__}")

    # Handle empty / whitespace-only text
    if not text.strip():
        return {
            "glossary": {"header": "$0", "comments": [], "symbols": []},
            "sections": [],
            "unplaced": {"entries": 0, "comments": 0},
        }

    # ARQUX's own parser is the single authority (CODEC-CORTEX is a
    # convention, not an implementation — see reader module docstring).
    return _parse_fallback(text)


def cortex_structure_problems(text: str) -> list[str]:
    """Return the lines of *text* that no CORTEX construct can explain.

    Section-agnostic structural check used by recovery paths
    (``cortex.restore_backup``) for artifacts the strict codec rejects but
    ArqUX considers well-formed — e.g. sectionless policy files such as
    ``EXPERTA/.arqux/vault-policy.cortex`` (issue
    2026-12-10-cortex-write-trunca-silenciosamente-cortex-sin-s).

    Every non-blank line must be a comment, a section header, a ``$0:format``
    declaration or an entry (single- or multi-line, consumed with the same
    brace/quote-aware scanner the parser uses). An empty list means the text
    is structurally CORTEX.
    """
    if not isinstance(text, str):
        raise ValueError(f"Expected str, got {type(text).__name__}")

    problems: list[str] = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue
        if (
            _COMMENT_RE.match(stripped)
            or _FORMAT_DECL_RE.match(stripped)
            or _SECTION_RE.match(stripped)
            or _GSIG_RE.match(stripped)
        ):
            i += 1
            continue
        m = _ENTRY_START_RE.match(stripped)
        if m:
            _body, i = _scan_multiline_entry(lines, i, stripped, m)
            continue
        problems.append(f"line {i + 1}: unrecognized content {stripped[:60]!r}")
        i += 1
    return problems
