"""Source-install acceptance path: from a clean workspace to readable evidence.

This is the CLI path a person follows after installing the checkout. It does
not replace the PyPI quickstart; it proves the commands and identifiers the
README publishes (init -> project -> cycle -> manifest -> blueprint) plus the
evidence read path, all against a temporary workspace.
"""
from __future__ import annotations

import re
from pathlib import Path

from click.testing import CliRunner

from arqux.cli import main
from arqux.handlers.task import create_task

_MANIFEST = (
    "$1:{Proposito: validar el recorrido de adopcion.} "
    "$2:{Dentro: workspace, proyecto, ciclo y blueprint. Fuera: trabajo real.} "
    "$3:{- [x] **CYC-OBJ-1:** Crear un blueprint bajo gobierno — fixture [cumplido: fixture]} "
    "$4:{Regla: escrituras solo por handlers.} "
    "$5:{Puntos de control: ciclo y blueprint.} "
    "$6:{Indice de blueprints del ciclo.} "
    "$7:{Estado: prueba.} "
    "$8:{Regla: cierre con evidencia.} "
    "$9:{| Compuerta | Estado |\n|---|---|\n"
    "| has_clear_purpose | ✅ |\n| has_explicit_scope | ✅ |\n"
    "| has_measurable_objectives | ✅ |\n| has_operational_guidelines | ✅ |\n"
    "| has_control_points | ✅ |\n| aligns_with_project | ✅ |}"
)


def test_source_path_reaches_blueprint_and_evidence(
    tmp_path: Path, monkeypatch, governor_ctx
) -> None:
    ws = tmp_path / "ws"
    proj = ws / "demo"
    proj.mkdir(parents=True)
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "governor")
    runner = CliRunner()

    initialized = runner.invoke(main, ["init", "--path", str(ws)])
    assert initialized.exit_code == 0, initialized.output
    assert (ws / "AGENTS.md").exists()
    assert (ws / ".arqux" / "meta-brain.cortex").exists()

    monkeypatch.chdir(proj)
    registered = runner.invoke(main, ["project", "init", "name=demo"])
    assert registered.exit_code == 0, registered.output
    assert "DOM:demo" in (ws / ".arqux" / "meta-brain.cortex").read_text()

    cycle = runner.invoke(main, ["cycle", "create", "name=CICLO-01"])
    assert cycle.exit_code == 0, cycle.output
    match = re.search(r"cycle_id=(\S+)", cycle.output)
    assert match, cycle.output
    cycle_id = match.group(1)
    assert cycle_id != "CICLO-01"

    manifest = runner.invoke(
        main,
        ["call", "cycle.synthesize", f"cycle_id={cycle_id}",
         f"content={_MANIFEST}"],
    )
    assert manifest.exit_code == 0, manifest.output
    assert "sections_written=" in manifest.output

    blueprint = runner.invoke(main, ["call", "blueprint.create",
                                      'obj="Primer blueprint gobernado"'])
    assert blueprint.exit_code == 0, blueprint.output
    assert "blueprint_id=BLP-001" in blueprint.output

    task = create_task(obj="Registrar evidencia de aceptacion", path=str(proj),
                       ctx=governor_ctx)
    assert task.fields["task_id"] == "T-001"

    evidence = runner.invoke(
        main,
        ["call", "evidence.record", "task_id=T-001", "kind=artifact",
         "payload=aceptacion de instalacion", f"path={proj}"],
    )
    assert evidence.exit_code == 0, evidence.output

    listed = runner.invoke(
        main, ["evidence", "--path", str(proj), "list", "--task", "T-001"]
    )
    assert listed.exit_code == 0, listed.output
    assert "events=1" in listed.output

    event_id = re.search(r"events=(E-\d+)", listed.output)
    assert event_id, listed.output
    shown = runner.invoke(
        main, ["evidence", "--path", str(proj), "show", event_id.group(1)]
    )
    assert shown.exit_code == 0, shown.output
    assert "aceptacion de instalacion" in shown.output
