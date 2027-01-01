"""Bundled ArqUX Workspace UI.

The compiled Workbench is shipped with the framework so ``arqux ui`` works
without an external ``ARQUX_UI_STATIC`` path. The framework version is 1.4.0;
this UI build is the 0.10.0 line (V10).
"""

from __future__ import annotations

import json
from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parent / "static"
_metadata = json.loads((STATIC_DIR / "UI-VERSION.json").read_text(encoding="utf-8"))
UI_VERSION = _metadata["ui_version"]
UI_BUILD = _metadata["ui_build"]
__ui_version__ = UI_VERSION

__all__ = ["STATIC_DIR", "UI_BUILD", "UI_VERSION", "__ui_version__"]
