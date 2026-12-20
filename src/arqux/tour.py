"""Resumable guided tour state machine (BLP-004).

The tour only persists its own runtime state. It never seeds the workspace
guide and never reads or writes harness configuration. The MCP step is
agent-declared and auditable: ArqUX verifies its own side and stores the
declared handler evidence.
"""

from __future__ import annotations

import contextlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .connect import (
    _atomic_write_0600,
    resolve_identity,
    resolve_workspace,
    verify_contract,
)
from .constants import ARQUX_DIR
from .onboarding_i18n import msg, resolve_lang

TOUR_STATE_FILE = "tour.state.json"

TOUR_STEP_IDS = (
    "que_es_arqux",
    "workspace",
    "primer_proyecto",
    "ciclo",
    "blueprint",
    "brain",
    "evidencia",
    "sesion_identidad",
    "portal",
    "mcp",
    "cierre",
)

_STEP_DO = {
    "que_es_arqux": "Lee la explicación: ArqUX gobierna proyectos con ciclos, blueprints, evidencia y sesiones; tus proyectos son tuyos y privados.",
    "workspace": "Confirma que el workspace esté gobernado y que EMPIEZA-AQUI.md exista; si falta, ejecuta `arqux quickstart` (solo quickstart siembra la guía).",
    "primer_proyecto": "Crea o registra tu primer proyecto en un directorio tuyo, por ejemplo: `arqux project init name=mi-primer-proyecto`.",
    "ciclo": "Crea el primer ciclo con `arqux cycle create name=CYCLE-01`.",
    "blueprint": "Cuando necesites un trabajo guiado, crea un blueprint desde el ciclo; el agente te muestra el siguiente paso.",
    "brain": "El brain.cortex guarda el contexto compartido del proyecto; no se edita a mano, se lee y escribe por handlers.",
    "evidencia": "Cada avance queda registrado como evidencia; puedes consultarla con evidence.list o en el portal.",
    "sesion_identidad": "La identidad se resuelve por variables del proceso o por el archivo runtime del workspace; no dependas de una shell efímera.",
    "portal": "Abre el portal con `arqux ui --print-only --no-open`; el portal lee el workspace y no lo modifica.",
    "mcp": "El agente declara y demuestra la conexión MCP (por ejemplo respondiendo a workspace_status o handler.list); ArqUX verifica su lado con `arqux connect --verify`.",
    "cierre": "Cierre: portal, guía, tour y siguiente acción; el agente reporta qué mecanismo de su harness usó y cómo revertir cambios.",
}

_STEP_FALLBACK = {
    "workspace": "Ejecuta `arqux quickstart` y vuelve con `arqux tour next`.",
    "primer_proyecto": "El proyecto lo eliges tú: ninguna instalación trae proyectos de ejemplo de ArqUX.",
    "ciclo": "Usa exactamente CYCLE-01, no CICLO-01.",
    "sesion_identidad": "Exporta ARQUX_AGENT_ID/ARQUX_AGENT_ROLE o ejecuta `arqux connect --bind --agent-id alfred --role governor`.",
    "portal": "Si el portal no abre, usa la URL impresa por `arqux ui --print-only --no-open`.",
    "mcp": "Si tu harness no soporta MCP, trabaja en Nivel 1 con AGENTS.md y la terminal, y decláralo.",
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class TourStep:
    id: str
    order: int
    title_key: str
    why_key: str
    do: str
    verify: str
    fallback: str


def _steps() -> list[TourStep]:
    return [
        TourStep(
            id=step_id,
            order=index,
            title_key=f"tour_{step_id}_title",
            why_key=f"tour_{step_id}_why",
            do=_STEP_DO.get(step_id, ""),
            verify=step_id,
            fallback=_STEP_FALLBACK.get(step_id, ""),
        )
        for index, step_id in enumerate(TOUR_STEP_IDS)
    ]


def initial_state(lang: str) -> dict[str, Any]:
    return {
        "schema_version": "1",
        "step_index": 0,
        "completed": [],
        "started_at": _now(),
        "updated_at": _now(),
        "lang": lang,
        "attempts": {},
        "mcp_evidence": None,
    }


class Tour:
    def __init__(self, path: str | Path | None = None, lang: str | None = None) -> None:
        self.lang = resolve_lang(lang)
        self.root, self.arqux_dir = resolve_workspace(path)
        self.state_path = self.arqux_dir / TOUR_STATE_FILE
        self.steps = _steps()

    def load(self) -> dict[str, Any]:
        if not self.state_path.is_file():
            return initial_state(self.lang)
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return initial_state(self.lang)
        if not isinstance(data, dict) or "step_index" not in data:
            return initial_state(self.lang)
        data.setdefault("completed", [])
        data.setdefault("attempts", {})
        data.setdefault("mcp_evidence", None)
        data.setdefault("lang", self.lang)
        return data

    def save(self, state: dict[str, Any]) -> None:
        state["updated_at"] = _now()
        _atomic_write_0600(self.state_path, state)

    def reset(self) -> dict[str, Any]:
        with contextlib.suppress(OSError):
            self.state_path.unlink(missing_ok=True)
        return {"status": "reset", "path": str(self.state_path)}

    def _project_dirs(self) -> list[Path]:
        if not self.root.is_dir():
            return []
        dirs: list[Path] = []
        for child in sorted(self.root.iterdir()):
            if child.name == ARQUX_DIR or not child.is_dir():
                continue
            if (child / ARQUX_DIR).is_dir():
                dirs.append(child)
        return dirs

    def _verify(
        self, step_id: str, state: dict[str, Any]
    ) -> tuple[bool, str, dict[str, Any] | None]:
        if step_id in {"que_es_arqux", "cierre"}:
            return True, "informational step", None
        if step_id == "workspace":
            ok = self.arqux_dir.is_dir()
            return ok, str(self.arqux_dir), None
        if step_id == "primer_proyecto":
            projects = self._project_dirs()
            return (
                bool(projects),
                ", ".join(p.name for p in projects) or "no user project registered",
                None,
            )
        if step_id in {"ciclo", "blueprint", "brain", "evidencia"}:
            for project in self._project_dirs():
                arqux = project / ARQUX_DIR
                if step_id == "ciclo" and any((arqux / "cycles").glob("CYCLE-*")):
                    return True, str(arqux / "cycles"), None
                if step_id == "blueprint" and any((arqux / "cycles").rglob("BLP-*.md")):
                    return True, "blueprints found", None
                if step_id in {"brain", "evidencia"} and (arqux / "brain.cortex").is_file():
                    return True, str(arqux / "brain.cortex"), None
            return False, "project governance artifact not found", None
        if step_id == "sesion_identidad":
            identity = resolve_identity(self.root, self.arqux_dir)
            return identity is not None, identity.get("source") if identity else "NO_IDENTITY", None
        if step_id == "portal":
            serve_url = self.arqux_dir / "serve.url"
            if serve_url.is_file():
                return True, serve_url.read_text(encoding="utf-8").strip(), None
            return False, "start with arqux ui --print-only --no-open", None
        if step_id == "mcp":
            result = verify_contract(self.root, self.lang)
            identity = result.get("identity")
            if not result.get("ok") or identity is None:
                return False, result.get("error_code") or "verify_failed", result
            evidence = {
                "handler": "arqux connect --verify",
                "timestamp": _now(),
                "identity": {
                    "agent_id": identity.get("agent_id"),
                    "role": identity.get("role"),
                    "source": identity.get("source"),
                },
                "result": "ok",
                "verification": {
                    "handler_count": result.get("handler_count"),
                    "handler_count_baseline": result.get("handler_count_baseline"),
                },
            }
            return True, "mcp verified", evidence
        return False, "unknown step", None

    def status(self) -> dict[str, Any]:
        state = self.load()
        index = int(state.get("step_index", 0))
        current = self.steps[min(index, len(self.steps) - 1)]
        return {
            "schema_version": "1",
            "speaker": msg("speaker_alfred", self.lang),
            "tour": "arqux tour",
            "step_index": index,
            "steps_total": len(self.steps),
            "completed": state.get("completed", []),
            "attempts": state.get("attempts", {}),
            "current": {
                "id": current.id,
                "order": current.order,
                "do": current.do,
                "verify": current.verify,
                "fallback": current.fallback,
            },
            "mcp_evidence": state.get("mcp_evidence"),
            "state_path": str(self.state_path),
            "next_action": msg("next_action", self.lang),
        }

    def advance(self, mcp_evidence: dict[str, Any] | None = None) -> dict[str, Any]:
        state = self.load()
        index = int(state.get("step_index", 0))
        if index >= len(self.steps):
            return {
                "status": "completed",
                "message": msg("tour_completed", self.lang),
                **self.status(),
            }

        step = self.steps[index]
        ok, detail, evidence = self._verify(step.id, state)

        if step.id == "mcp" and ok:
            declared = mcp_evidence if isinstance(mcp_evidence, dict) else None
            state["mcp_evidence"] = declared or evidence

        if not ok:
            attempts = state.setdefault("attempts", {})
            attempts[step.id] = int(attempts.get(step.id, 0)) + 1
            self.save(state)
            error_code = (
                detail
                if detail in {"NO_IDENTITY", "CONNECT_LAUNCHER_NOT_FOUND", "CONNECT_VERIFY_FAILED"}
                else "STEP_NOT_READY"
            )
            return {
                "status": "blocked",
                "error_code": error_code,
                "step": step.id,
                "detail": detail,
                "message": msg(
                    "connect_no_identity" if error_code == "NO_IDENTITY" else "tour_blocked",
                    self.lang,
                ),
                "fallback": step.fallback,
                **self.status(),
            }

        completed = state.setdefault("completed", [])
        if step.id not in completed:
            completed.append(step.id)
        state["step_index"] = index + 1
        self.save(state)

        if state["step_index"] >= len(self.steps):
            return {
                "status": "completed",
                "message": msg("tour_completed", self.lang),
                **self.status(),
            }
        return {
            "status": "advanced",
            "step": step.id,
            "detail": detail,
            "message": msg("tour_step", self.lang),
            **self.status(),
        }
