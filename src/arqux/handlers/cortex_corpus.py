"""Corpus-level cortex handlers (BLP-006 / gap 2.6)."""
from __future__ import annotations

import os
from pathlib import Path

from ..cortex_out import CortexOUT

# Never descend into dependency/build/VCS trees: rglob walked them and made
# corpus queries take minutes (173 s for a 104-file match). Pruning keeps the
# same .cortex results in well under a second.
_SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    "site-packages",
    "dist",
    "build",
    ".next",
    ".cache",
    ".tox",
    "target",
    ".npm",
    ".nvm",
}


def _cortex_files(root: Path):
    """Yield *.cortex under root, pruning dependency/build/VCS directories."""
    for dirpath, dirs, files in os.walk(root, onerror=lambda _exc: None):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for name in files:
            if name.endswith(".cortex"):
                yield Path(dirpath) / name


def corpus_list_handler(
    path: str | None = None,
    *,
    ctx=None,
) -> CortexOUT:
    """List .cortex files across a corpus/root (minimal cross-corpus query)."""
    root = Path(path or ".").resolve()
    if not root.exists():
        return CortexOUT.error(f"Path not found: {root}", code="NOT_FOUND")
    files = sorted(str(p) for p in _cortex_files(root))
    return CortexOUT.work(
        "cortex.corpus.list ok",
        root=str(root),
        count=len(files),
        files=files[:500],
    )


def corpus_query_handler(
    pattern: str,
    path: str | None = None,
    *,
    ctx=None,
) -> CortexOUT:
    """Query corpus files by simple path substring (minimal transversal query)."""
    root = Path(path or ".").resolve()
    matches = []
    if root.exists():
        needle = str(pattern)
        for p in _cortex_files(root):
            sp = str(p)
            if needle in sp:
                matches.append(sp)
    return CortexOUT.work(
        "cortex.corpus.query ok",
        root=str(root),
        pattern=pattern,
        count=len(matches),
        matches=sorted(matches)[:500],
    )

handler_schemas = [
    {
        "name": "cortex.corpus.list",
        "fn": corpus_list_handler,
        "description": "List .cortex files in a corpus/root directory.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Root path to scan (default cwd)."}},
            "required": [],
        },
    },
    {
        "name": "cortex.corpus.query",
        "fn": corpus_query_handler,
        "description": "Query corpus .cortex files by path substring/pattern.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string", "description": "Substring to match in file paths."},
                "path": {"type": "string", "description": "Root path to scan (default cwd)."},
            },
            "required": ["pattern"],
        },
    },
]
