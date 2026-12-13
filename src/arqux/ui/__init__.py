"""Bundled ArqUX Workspace UI.

The compiled Workbench is shipped with the framework so ``arqux ui`` works
without an external ``ARQUX_UI_STATIC`` path. The framework version is 1.0.0;
this UI build is the 0.7 line (V7/C1-B).
"""

from __future__ import annotations

from pathlib import Path

UI_VERSION = "0.7"
UI_BUILD = "V7/C1-B"
__ui_version__ = UI_VERSION
STATIC_DIR = Path(__file__).resolve().parent / "static"

__all__ = ["STATIC_DIR", "UI_BUILD", "UI_VERSION", "__ui_version__"]
