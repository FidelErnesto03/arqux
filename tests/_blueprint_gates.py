"""Test-only helper: satisfy blueprint gates/sections for lifecycle tests.

Tests that exercise transitions (ready/claim/execute) must not fail on the
quality-gate or section-conformance contracts added later. Tests that verify a
rejection must call with ``ensure_sections=False`` or avoid the helper.
"""

from __future__ import annotations

import re
from pathlib import Path


def _ensure_section(
    body: str, section_id: int, content: str, pattern: str
) -> str:
    open_tag = f"<!-- BLP:{section_id} -->"
    close_tag = f"<!-- /BLP:{section_id} -->"
    start = body.find(open_tag)
    if start != -1:
        end = body.find(close_tag, start)
        if end != -1:
            block = body[start : end + len(close_tag)]
            if re.search(pattern, block):
                return body
            updated = block[: -len(close_tag)] + content + "\n" + close_tag
            return body[:start] + updated + body[end + len(close_tag) :]

    header = re.search(rf"(?m)^## §{section_id}:.*$", body)
    if header:
        next_header = re.search(r"(?m)^## §\d+:", body[header.end() :])
        end = header.end() + next_header.start() if next_header else len(body)
        block = body[header.start() : end]
        if re.search(pattern, block):
            return body
        updated = block.rstrip() + "\n" + content + "\n"
        return body[: header.start()] + updated + body[end:]

    return (
        body.rstrip()
        + f"\n\n{open_tag}\n## §{section_id}: Contenido\n\n"
        + content
        + f"\n{close_tag}\n"
    )


def satisfy_quality_gates(
    proj_root: Path | str,
    bp_id: str,
    cycle_id: str | None = None,
    *,
    ensure_sections: bool = True,
    ensure_gate_rows: bool | None = None,
) -> Path | None:
    """Satisfy the quality contract for lifecycle tests.

    ``ensure_sections=False, ensure_gate_rows=True`` is for tests that must
    reject a missing §12/§14 while keeping the §18 gate table coherent.
    ``ensure_gate_rows=False`` keeps an intentionally broken §18 table.
    """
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
    fm, body = parts[1], parts[2]
    for gate in QUALITY_GATES:
        if re.search(rf"(?m)^{re.escape(gate)}\s*:", fm):
            fm = re.sub(rf"(?m)^{re.escape(gate)}\s*:.*$", f"{gate}: true", fm)
        else:
            fm = fm.rstrip() + f"\n{gate}: true"

    if ensure_gate_rows is None:
        ensure_gate_rows = ensure_sections

    if ensure_sections:
        body = _ensure_section(
            body, 12, "- CA-01: criterio verificable",
            r"\b(?:AC|CA)-\d+\b",
        )
        body = _ensure_section(
            body, 14, "- [ ] **T-1.1:** tarea verificable",
            r"\bT-\d+(?:\.\d+)?\b",
        )

    if ensure_gate_rows:
        # Ensure §18 exists and every gate row is marked present.
        if "<!-- BLP:18 -->" not in body:
            rows = "\n".join(f"| {gate} | ✅ |" for gate in QUALITY_GATES)
            body = (
                body.rstrip()
                + "\n\n<!-- BLP:18 -->\n## §18: Contrato de Calidad\n\n"
                + "| Compuerta | Estado |\n|---|---|\n"
                + rows
                + "\n<!-- /BLP:18 -->\n"
            )
        else:
            for gate in QUALITY_GATES:
                pattern = rf"(?m)^\|\s*{re.escape(gate)}\s*\|[^\n]*$"
                if re.search(pattern, body):
                    body = re.sub(pattern, f"| {gate} | ✅ |", body)
                else:
                    close_tag = "<!-- /BLP:18 -->"
                    body = body.replace(
                        close_tag, f"| {gate} | ✅ |\n{close_tag}", 1
                    )

    bp_file.write_text("---" + fm + "---" + body, encoding="utf-8")
    return bp_file
