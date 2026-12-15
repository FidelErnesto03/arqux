"""Canonical newline handling for ArqUX text artifacts.

ArqUX stores, hashes and compares CORTEX/governance text with LF line endings
on every platform. Windows' default text mode translates ``\\n`` to ``\\r\\n``
on write, which breaks byte-exact hashes, signatures and template comparisons;
writers of canonical text must therefore emit bytes or pass ``newline="\\n"``.
"""

from __future__ import annotations

from pathlib import Path


def to_lf(text: str) -> str:
    """Return *text* with all line endings normalized to LF."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def to_lf_bytes(data: bytes) -> bytes:
    """Return *data* (UTF-8 text bytes) with all line endings normalized to LF."""
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def write_text_lf(path: Path | str, text: str, *, encoding: str = "utf-8") -> None:
    """Write canonical LF text to *path* regardless of the host OS."""
    Path(path).write_bytes(to_lf(text).encode(encoding))
