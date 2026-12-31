"""Guide-coverage tests (REQ-014).

Every handler module (domain) must be covered by at least one GDE guide,
and the published handler→guide map (docs/{es,en}/referencia/handler-guides.md)
must match the packaged guides.cortex corpus.
"""

from __future__ import annotations

import re
from pathlib import Path

from arqux.handlers import REGISTRY
from arqux.handlers.handler import _load_guides
from arqux.handlers.project import init_project
from arqux.handlers.skill import get_skill
from arqux.handlers.workspace import init_workspace
from arqux.permissions import ROLE_GOVERNOR, PermissionContext

ROOT = Path(__file__).resolve().parent.parent


def _handler_to_guides() -> dict[str, set[str]]:
    h2g: dict[str, set[str]] = {}
    for guide in _load_guides():
        for handler in str(guide.get("handlers", "")).split(","):
            handler = handler.strip()
            if handler:
                h2g.setdefault(handler, set()).add(guide["topic"])
    return h2g


def _module_covered(module: str, h2g: dict[str, set[str]]) -> bool:
    return any(
        handler in h2g
        for handler in REGISTRY
        if handler.split(".")[0] == module
    )


def test_every_domain_has_a_guide() -> None:
    """No handler module without at least one covering GDE (REQ-014)."""
    h2g = _handler_to_guides()
    modules = sorted({name.split(".")[0] for name in REGISTRY})
    uncovered = [m for m in modules if not _module_covered(m, h2g)]
    assert not uncovered, f"domains without any GDE guide: {uncovered}"


def test_guides_reference_real_handlers() -> None:
    """A guide's handlers field must only name handlers that exist."""
    h2g = _handler_to_guides()
    phantom = sorted(set(h2g) - set(REGISTRY))
    assert not phantom, f"guides reference unknown handlers: {phantom}"


def test_published_map_matches_corpus() -> None:
    text = (ROOT / "docs" / "es" / "referencia" / "handler-guides.md").read_text(
        encoding="utf-8"
    )
    published: dict[str, str] = {}
    for line in text.splitlines():
        match = re.match(r"^\| `([\w.]+)` \| \w+ \| (.+) \|$", line)
        if match:
            published[match.group(1)] = match.group(2)

    missing = sorted(set(REGISTRY) - set(published))
    stale = sorted(set(published) - set(REGISTRY))
    assert not missing, f"handlers missing from the published map: {missing}"
    assert not stale, f"map rows for unknown handlers: {stale}"

    h2g = _handler_to_guides()
    for name in REGISTRY:
        module = name.split(".")[0]
        expected = h2g.get(name) or {
            t for h, ts in h2g.items() if h.split(".")[0] == module for t in ts
        }
        got = published[name]
        for topic in expected:
            assert topic in got, f"{name}: guide {topic} missing from the map"


def test_canonical_skill_and_canon_reference_machinery_session_scope(
    tmp_path: Path,
) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    proj = ws / "proj"
    proj.mkdir()
    init_project(name="proj", path=str(proj), ctx=gov)
    skills = proj / ".arqux" / "skills"
    skills.mkdir(parents=True, exist_ok=True)
    for name in ("arqux", "team"):
        (skills / f"{name}.skill.md").write_bytes(
            (ROOT / "src" / "arqux" / "skills" / f"{name}.skill.md").read_bytes()
        )

    out = get_skill(name="arqux", scope="project", path=str(proj))
    assert out.profile == "OUT-WORK", out.to_text()
    content = out.fields["content"]
    assert "SKL:machinery_session_scope" in content
    assert "skill.get('team')" in content
    assert "Operative machinery order" not in content
    assert "coordinacion-canon.md" in content and "sesion-canon.md" in content

    team = get_skill(name="team", scope="project", path=str(proj))
    assert team.profile == "OUT-WORK", team.to_text()
    doctrine = team.fields["content"]
    assert "assignment.accept" in doctrine and "run.activate" in doctrine
    assert "intent='new'" in doctrine and "SESSION_EXECUTION_REBOUND" in doctrine
    assert "coordinacion-canon.md" in doctrine and "sesion-canon.md" in doctrine

    for rel in (
        "docs/es/especificacion/coordinacion-canon.md",
        "docs/en/especificacion/coordinacion-canon.md",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "@name: coordinacion_canon_machinery_sequence" in text
        assert "### 6.1" in text
        assert "missing_step=assignment.accept" in text
        assert "missing_step=blueprint.claim" in text
        assert "skill.get('team')" in text

    for rel in (
        "docs/es/especificacion/sesion-canon.md",
        "docs/en/especificacion/sesion-canon.md",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "### 3.1" in text
        assert "SKL:machinery_session_scope" in text
        assert "SESSION_EXECUTION_REBOUND" in text
        assert "skill.get('team')" in text
