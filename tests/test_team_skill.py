"""BLP-005: specialized SKILL team for concurrent work between identities."""

from __future__ import annotations

import re
from pathlib import Path

from arqux.constants import ROLE_GOVERNOR
from arqux.cortex.codec_compat import verify_text
from arqux.handlers.handler import _load_guides
from arqux.handlers.project import init_project
from arqux.handlers.skill import edit_skill, get_skill, list_skills
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext
from arqux.skill_store import SkillRepository
from tests.test_skill_cortex_conformance import conformance_errors

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "arqux" / "skills" / "team.skill.md"
DEP = ROOT / ".arqux" / "skills" / "team.skill.md"
ARQX_SRC = ROOT / "src" / "arqux" / "skills" / "arqux.skill.md"
ARQX_DEP = ROOT / ".arqux" / "skills" / "arqux.skill.md"

SECTIONS = (
    "$1: ACTIVATION",
    "$2: PURPOSE",
    "$3: PROCEDURE",
    "$4: RULES",
    "$5: LIMITS",
    "$6: VALIDATION",
    "$7: ROUTING",
    "$8: REFERENCE",
)

DOCTRINE_TOKENS = (
    "assignment.create",
    "assignment.accept",
    "ASN_NOT_OPEN",
    "missing_step=assignment.accept",
    "run.create",
    "run.activate",
    "run.heartbeat",
    "RUN_LEASE_EXPIRED",
    "RUN_HAS_ACTIVE_ASSIGNMENT",
    "RUN_IDENTITY_BUSY",
    "room.create",
    "room.message_send",
    "session.participant.add",
    "session.context_set",
    "intent='new'",
    "intent='resumed'",
    "SESSION_EXECUTION_REBOUND",
    "takeover",
    "TIMELOG_UNBOUND",
    "blueprint.claim",
    "blueprint.task",
    "INVALID_STATE",
    "missing_step=blueprint.claim",
    "coordinacion-canon.md",
    "sesion-canon.md",
    "handler.how_to",
    "sesion_compartida",
    "run_lease",
    "ciclo_blueprint",
)


def _deploy_skills(tmp_path: Path, names: tuple[str, ...] = ("team", "arqux")) -> Path:
    """Create a clean governed project with packaged skills deployed locally."""
    ws = tmp_path / "ws"
    ws.mkdir()
    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    proj = ws / "proj"
    proj.mkdir()
    init_project(name="proj", path=str(proj), ctx=gov)
    skills = proj / ".arqux" / "skills"
    skills.mkdir(parents=True, exist_ok=True)
    for name in names:
        src = ROOT / "src" / "arqux" / "skills" / f"{name}.skill.md"
        (skills / f"{name}.skill.md").write_bytes(src.read_bytes())
    return proj


def test_team_packaged_skill_is_conformant_and_native() -> None:
    assert SRC.exists()
    if DEP.exists():
        assert DEP.read_bytes() == SRC.read_bytes()
    text = SRC.read_text(encoding="utf-8")
    assert len(text.encode("utf-8")) <= 20480
    assert text.count("$0:format") == 1
    assert 'IDN:team{name:"team"' in text
    for section in SECTIONS:
        assert section in text
    assert "LIM:" in text
    assert conformance_errors(text, "team") == []
    assert verify_text(text).get("valid") is True
    assert not (ROOT / ".arqux" / "skills" / "originals" / "team.skill.md").exists()
    assert not (ROOT / ".arqux" / "skills" / "equipo.skill.md").exists()
    assert not (ROOT / "src" / "arqux" / "skills" / "equipo.skill.md").exists()


def test_team_doctrine_carries_concurrency_protocol() -> None:
    text = SRC.read_text(encoding="utf-8")
    for token in DOCTRINE_TOKENS:
        assert token in text, token
    assert "work_kind=mutate" in text
    assert "auditor" in text
    assert "governor or Architect" in text
    assert "one own SES" in text


def test_team_discovery_list_get_and_packaged_repository(tmp_path: Path) -> None:
    proj = _deploy_skills(tmp_path, ("team",))
    listed = list_skills(path=str(proj))
    assert listed.profile == "OUT-WORK", listed.to_text()
    entries = {entry["name"]: entry for entry in listed.fields["skills"]}
    assert "team" in entries
    assert "equipo" not in entries
    assert entries["team"]["imported"] is False

    got = get_skill(name="team", scope="project", path=str(proj))
    assert got.profile == "OUT-WORK", got.to_text()
    assert got.fields["content"] == SRC.read_text(encoding="utf-8")

    # Packaged native resolution in an otherwise empty .arqux root.
    empty_root = tmp_path / "empty" / ".arqux"
    empty_root.mkdir(parents=True)
    contract = SkillRepository(empty_root).resolve("team")
    assert contract.kind == "native"
    assert Path(contract.path).resolve() == SRC.resolve()


def test_arqux_pointer_is_multiline_valid_and_preserves_procedure_entries(
    tmp_path: Path,
) -> None:
    if ARQX_DEP.exists():
        assert ARQX_DEP.read_bytes() == ARQX_SRC.read_bytes()
    proj = _deploy_skills(tmp_path, ("arqux",))
    got = get_skill(name="arqux", scope="project", path=str(proj))
    assert got.profile == "OUT-WORK", got.to_text()
    content = got.fields["content"]
    assert conformance_errors(content, "arqux") == []
    assert verify_text(content).get("valid") is True

    block = re.search(r"SKL:machinery_session_scope\{\n(.*?)\n\}", content, re.S)
    assert block is not None
    pointer = block.group(1)
    assert "skill.get('team')" in pointer
    assert "coordinacion-canon.md" in pointer and "sesion-canon.md" in pointer
    assert "Operative machinery order" not in content
    assert "timelog_native" in content
    assert "SKL:boot_sequence" in content
    assert "RTE:handlers" in content


def test_edit_skill_creates_team_in_clean_project_without_originals(
    tmp_path: Path,
) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    proj = ws / "proj"
    proj.mkdir()
    init_project(name="proj", path=str(proj), ctx=gov)

    out = edit_skill(
        name="team",
        content=SRC.read_text(encoding="utf-8"),
        scope="project",
        path=str(proj),
        ctx=gov,
    )
    assert out.profile == "OUT-WORK", out.to_text()
    deployed = proj / ".arqux" / "skills" / "team.skill.md"
    assert deployed.exists()
    assert deployed.read_bytes() == SRC.read_bytes()
    assert not (proj / ".arqux" / "skills" / "originals" / "team.skill.md").exists()

    listed = list_skills(path=str(proj))
    entries = {entry["name"]: entry for entry in listed.fields["skills"]}
    assert entries["team"]["imported"] is False
    fetched = get_skill(name="team", scope="project", path=str(proj))
    assert fetched.fields["content"] == SRC.read_text(encoding="utf-8")


def test_guides_reference_team_without_handler_drift() -> None:
    guides = {guide["topic"]: guide for guide in _load_guides()}
    for topic in ("sesion_compartida", "run_lease", "ciclo_blueprint"):
        guide = guides[topic]
        assert "skill.get('team')" in guide["steps"]
        assert "skill.get('team')" in guide["example"]
        assert guide["handlers"].strip()
