"""Guard: acceptance-criterion ids must be the canonical AC-NN.

``blueprint.ac`` locates criteria only as ``- [ ] **AC-NN:** ...`` (checkbox)
or ``| AC-NN | ...`` (table). The template used to teach ``CA-NN``, which made
every criterion invisible to the verifier — BLP-024 closed on task evidence
only. This guard pins the template and every non-terminal blueprint to the
canonical prefix so the drift cannot come back.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "src" / "arqux" / "templates" / "BLP_TEMPLATE.md"
CYCLES = ROOT / ".arqux" / "cycles"

AC_ITEM = re.compile(r"^- \[[ ~x]\] \*\*(AC|CA)-(\d+)(?:\s*\([^)]*\))?:\*\*", re.MULTILINE)


def _section_12(text: str) -> str:
    start = text.find("## §12")
    if start < 0:
        return ""
    end = text.find("<!-- /BLP:12 -->", start)
    return text[start:end if end > 0 else len(text)]


def test_template_uses_canonical_ac_ids():
    text = TEMPLATE.read_text(encoding="utf-8")
    ids = AC_ITEM.findall(_section_12(text))
    assert ids, "template §12 must declare at least one criterion"
    assert all(prefix == "AC" for prefix, _ in ids), "template must use AC-NN, not CA-NN"


def test_template_ac_ids_are_parseable_by_the_verifier():
    from arqux.handlers.blueprint._helpers import _find_ac

    body = _section_12(TEMPLATE.read_text(encoding="utf-8"))
    for prefix, num in AC_ITEM.findall(body):
        ac_id = f"{prefix}-{num}"
        assert _find_ac(body, ac_id) is not None, f"verifier cannot locate {ac_id}"


#: Blueprints created before the template fix (2027-01-02) are history: the
#: guard protects new work, it does not rewrite old artifacts.
CUTOFF = "2027-01-02"


def _candidates() -> list[Path]:
    """Non-terminal blueprints created after the template fix."""
    out: list[Path] = []
    for path in sorted(CYCLES.glob("*/blueprints/BLP-*.md")):
        text = path.read_text(encoding="utf-8")
        status = re.search(r'^status:\s*"?([a-z_]+)"?', text, re.MULTILINE)
        if status and status.group(1) in ("done", "cancelled"):
            continue
        created = re.search(r'^created_at:\s*"?([0-9T:Z-]*)"?', text, re.MULTILINE)
        if not created or not created.group(1) or created.group(1)[:10] < CUTOFF:
            continue
        out.append(path)
    return out


@pytest.mark.parametrize(
    "path", _candidates(), ids=lambda p: f"{p.parent.parent.name}/{p.name}"
)
def test_open_blueprints_use_canonical_ac_ids(path: Path):
    ids = AC_ITEM.findall(_section_12(path.read_text(encoding="utf-8")))
    assert ids, f"{path.name}: §12 declares no criteria"
    offenders = [f"{prefix}-{num}" for prefix, num in ids if prefix != "AC"]
    assert not offenders, f"{path.name}: non-canonical criterion ids {offenders}"
