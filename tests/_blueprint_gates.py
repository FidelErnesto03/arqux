"""Test-only helper: satisfy blueprint quality gates for lifecycle tests.

Tests that exercise transitions (ready/claim/execute) must not fail on the
quality-gate contract added later. Tests that verify the gate itself should
NOT use this helper.
"""

from __future__ import annotations

import re
from pathlib import Path


def satisfy_quality_gates(proj_root: Path | str, bp_id: str, cycle_id: str | None = None) -> Path | None:
    from arqux.handlers.blueprint._helpers import QUALITY_GATES

    root = Path(proj_root)
    candidates = list(root.glob(f".arqux/cycles/*/blueprints/{bp_id}.md"))
    if not candidates and cycle_id:
        candidates = [
            root / ".arqux" / "cycles" / cycle_id / "blueprints" / f"{bp_id}.md"
        ]
    if not candidates:
        return None
    bp_file = candidates[0]
    text = bp_file.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    fm = parts[1]
    for gate in QUALITY_GATES:
        if re.search(rf"(?m)^{re.escape(gate)}\s*:", fm):
            fm = re.sub(rf"(?m)^{re.escape(gate)}\s*:.*$", f"{gate}: true", fm)
        else:
            fm = fm.rstrip() + f"\n{gate}: true"
    bp_file.write_text("---" + fm + "---" + parts[2], encoding="utf-8")
    return bp_file
