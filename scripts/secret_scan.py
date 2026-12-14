#!/usr/bin/env python3
"""L-SEC-02 secret scan — shared engine (audit R2/R3).

One scanner, two callers:
  - tests/test_release_secrets.py walks the versioned tree in pytest.
  - .github/workflows/release.yml runs THIS file over the unpacked sdist so
    the artifact PyPI receives is scanned, not just the repo.

Stdlib-only by design: the release job invokes it before the package venv
exists. Output NEVER contains the matched value — only field name and offset.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# High-confidence shapes: unambiguous credential material wherever it appears.
HIGH_CONFIDENCE = [
    re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
]

# Assignment of a credential-named field to a QUOTED LITERAL of real length.
# Matches a *literal*, not a reference: `api_key: str = ""`, env lookups and
# placeholders are filtered downstream in _is_real_credential.
_CREDENTIAL_ASSIGNMENT = re.compile(
    r"""\b(api[_-]?key|secret|password|passwd|token|credential)s?\b["']?\s*[:=]\s*"""
    r"""(?P<quote>["'])(?P<value>[^"'\n]{6,})(?P=quote)""",
    re.IGNORECASE,
)

# Values that are obviously not secrets.
_PLACEHOLDERS = {
    "...",
    "***",
    "xxxxx",
    "changeme",
    "change-me",
    "placeholder",
    "example",
    "redacted",
    "hex-secret",
    "your-key-here",
    "none",
    "null",
    "undefined",
    "todo",
    "fixme",
    # Fetch API RequestInit.credentials enum — a cookie mode, not a credential.
    "same-origin",
    "omit",
    "include",
}

# Substrings that mean the value is an indirection, not a literal.
_INDIRECTIONS = (
    "os.environ",
    "getenv",
    "config.",
    "options.",
    "settings.",
    "self.",
    "%s",
    "{",
    "}",
    "$(",
    "lambda",
    "Field(",
)


def _is_real_credential(
    value: str, text: str = "", value_end: int = -1
) -> bool:
    stripped = value.strip()
    if stripped.lower() in _PLACEHOLDERS:
        return False
    if any(marker in stripped for marker in _INDIRECTIONS):
        return False
    # JS/TS expression fragments: `key='secrets:'+name` is a key PREFIX
    # concatenated at runtime, and `'+frag'` is a codegen piece — neither is
    # a literal credential. Detect them by what surrounds the quoted value.
    if stripped.startswith(("+", ".")) or stripped.endswith(("+", ".")):
        return False
    return not (text and 0 <= value_end < len(text) and text[value_end] in "+.")


# Files that legitimately contain credential-shaped strings, each with the
# reason it is exempt. An exemption without a reason is a hole, so
# test_every_exemption_states_a_reason enforces that every entry has one.
EXEMPTIONS = {
    "tests/test_release_secrets.py": "defines the patterns used by this scanner",
    "scripts/secret_scan.py": "the scanner itself — it necessarily names the credential-shaped patterns it detects",
    "tests/test_security.py": "defines credential-shaped fixtures for the security suite",
    "tests/test_security_hmac.py": (
        "HMAC fixtures need deterministic key material to assert on; the values "
        "are literals like 's3kr3t'/'hunter2' with no external validity"
    ),
    "tests/test_memory_model.py": (
        "the subject under test is sanitize_payload() excluding secrets, so a "
        "hardcoded api_key is the fixture, not a leak"
    ),
    "extensions/cortex-viewer/src/test/suite/extension.test.ts": (
        "parser fixtures use sigil-shaped strings — `token: 'OBJ:item'` is a "
        "lexical token assertion, not a credential"
    ),
}

# Binary or generated-by-build trees: never release evidence, and scanning
# them only produces false positives from compiled artefacts.
SKIP_DIRS = {
    ".git", ".venv", ".venv-voice", "build", "dist", "out", "node_modules",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".cache",
}

# Web/UI suffixes included (audit R2): a token pasted into a docs page or the
# extension source is exactly the class of leak this gate exists to catch.
TEXT_SUFFIXES = {
    ".py", ".md", ".cortex", ".json", ".txt", ".toml", ".yml", ".yaml",
    ".cfg", ".ini", ".sh", ".cortex.md", "",
    ".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx", ".html", ".htm", ".css",
}


def _scan_text(text: str) -> list[str]:
    """Return the patterns that hit, plus any hardcoded credential literals."""
    hits = [p.pattern for p in HIGH_CONFIDENCE if p.search(text)]
    for match in _CREDENTIAL_ASSIGNMENT.finditer(text):
        if _is_real_credential(match.group("value"), text, match.end()):
            hits.append(
                f"credential literal assigned to {match.group(1)!r} "
                f"at offset {match.start('value')}"
            )
    return hits


def _read_if_text(path: Path) -> str | None:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\0" in raw[:8192]:  # binary
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def scan_tree(root: Path) -> tuple[int, dict[str, list[str]]]:
    """Walk `root`, return (files_scanned, {relpath: hits})."""
    offenders: dict[str, list[str]] = {}
    scanned = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if SKIP_DIRS & set(Path(rel).parts):
            continue
        if rel in EXEMPTIONS:
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        text = _read_if_text(path)
        if text is None:
            continue
        scanned += 1
        hits = _scan_text(text)
        if hits:
            offenders[rel] = hits
    return scanned, offenders


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: secret_scan.py <root>", file=sys.stderr)
        return 2
    root = Path(argv[1]).resolve()
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    scanned, offenders = scan_tree(root)
    print(f"secret-scan: {scanned} text files under {root}")
    if offenders:
        for rel, hits in sorted(offenders.items()):
            for hit in hits:
                print(f"  HIT {rel}: {hit}", file=sys.stderr)
        print(
            f"L-SEC-02 violation — {len(offenders)} file(s) carry "
            "credential-shaped strings",
            file=sys.stderr,
        )
        return 1
    print("secret-scan: clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
