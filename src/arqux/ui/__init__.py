"""Bundled ArqUX Workspace UI.

The compiled Workbench is shipped with the framework so ``arqux ui`` works
without an external ``ARQUX_UI_STATIC`` path. The framework version is 1.0.2;
this UI build is the 0.8.0 line (V8).
"""

from __future__ import annotations

from pathlib import Path

UI_VERSION = "0.8.0"
UI_BUILD = "V8"
__ui_version__ = UI_VERSION
STATIC_DIR = Path(__file__).resolve().parent / "static"

__all__ = ["STATIC_DIR", "UI_BUILD", "UI_VERSION", "__ui_version__"]
