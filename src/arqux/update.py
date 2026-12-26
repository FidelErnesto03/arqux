"""Comprobación de versiones y actualización de ArqUX (``arqux update``).

Flujo simple para un usuario común:

  * ``arqux update --check`` — consulta PyPI y dice si hay versión nueva
    (pensado también para cron; ``--quiet`` para salida mínima).
  * ``arqux update`` — actualización en una orden: resuelve la última versión
    en PyPI, descarga el wheel exacto, **verifica su sha256** y lo instala con
    el mismo instalador que gestiona la instalación (``uv tool`` o ``pip``).
  * ``arqux update --install-cron`` / ``--uninstall-cron`` — programa/quita
    una comprobación diaria en el crontab del usuario (línea marcada,
    idempotente).
  * ``cached_notice()`` — lee el último resultado guardado (sin red) para
    avisar desde ``arqux status``.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .constants import ARQUX_VERSION

PYPI_JSON_URL = "https://pypi.org/pypi/arqux/json"
CRON_MARKER = "# arqux-update-check"
DEFAULT_CRON_SCHEDULE = "17 9 * * *"

_VER_RE = re.compile(
    r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:\.?(a|b|rc|dev|post)(\d+))?$", re.IGNORECASE
)


# ---------------------------------------------------------------------------
# Versiones
# ---------------------------------------------------------------------------


def parse_version(version: str) -> tuple[int, int, int, int, int]:
    """Clave ordenable para las versiones habituales (1.2.0, 1.0.0.post1, 0.9.0rc1)."""
    m = _VER_RE.match(str(version or "").strip())
    if not m:
        nums = [int(x) for x in re.findall(r"\d+", str(version or ""))[:3]]
        while len(nums) < 3:
            nums.append(0)
        return (nums[0], nums[1], nums[2], 0, 0)
    major, minor, micro = (int(x) if x else 0 for x in m.group(1, 2, 3))
    tag = (m.group(4) or "").lower()
    num = int(m.group(5) or 0)
    rank = {"dev": -4, "a": -3, "b": -2, "rc": -1, "post": 1}.get(tag, 0)
    return (major, minor, micro, rank, num)


def is_newer(candidate: str, current: str) -> bool:
    """True cuando *candidate* es una versión posterior a *current*."""
    return parse_version(candidate) > parse_version(current)


def current_version() -> str:
    return str(ARQUX_VERSION)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# PyPI
# ---------------------------------------------------------------------------


def resolve_latest(timeout: float = 8.0) -> dict[str, str] | None:
    """Última versión estable de arqux en PyPI + wheel exacto (URL y sha256)."""
    try:
        with urllib.request.urlopen(PYPI_JSON_URL, timeout=timeout) as response:  # noqa: S310 — https fijo
            data = json.loads(response.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 — sin red / JSON inválido = sin resultado
        return None
    version = str((data.get("info") or {}).get("version") or "").strip()
    if not version:
        return None
    urls = data.get("urls") or []
    cands = [u for u in urls if str(u.get("filename", "")).startswith(f"arqux-{version}-")]
    wheels = [u for u in cands if str(u.get("filename", "")).endswith(".whl")]
    pool = wheels or cands
    if not pool:
        return None
    best = next((u for u in pool if str(u.get("filename", "")).endswith("py3-none-any.whl")), pool[0])
    sha = (best.get("digests") or {}).get("sha256")
    if not sha:
        return None
    return {
        "version": version,
        "url": str(best.get("url") or ""),
        "sha256": str(sha),
        "filename": str(best.get("filename") or ""),
    }


# ---------------------------------------------------------------------------
# Estado local (último chequeo) — sin red para leerlo
# ---------------------------------------------------------------------------


def state_path() -> Path:
    return Path.home() / ".arqux" / "update-check.json"


def read_state(path: Path | None = None) -> dict[str, Any]:
    p = path or state_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_state(data: dict[str, Any], path: Path | None = None) -> None:
    p = path or state_path()
    with contextlib.suppress(OSError):
        p.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.suppress(OSError):
            os.chmod(p.parent, 0o700)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, p)
        with contextlib.suppress(OSError):
            os.chmod(p, 0o600)


def run_check(timeout: float = 8.0) -> dict[str, Any]:
    """Consulta PyPI, guarda el resultado en el estado local y lo devuelve."""
    current = current_version()
    now = _now()
    latest = resolve_latest(timeout)
    if latest is None:
        state = dict(read_state())
        state["checked_at"] = now
        state.setdefault("current_version", current)
        write_state(state)
        return {"status": "unreachable", "current": current}
    available = is_newer(latest["version"], current)
    write_state(
        {
            "checked_at": now,
            "current_version": current,
            "latest_version": latest["version"],
            "update_available": available,
            "latest_url": latest["url"],
            "latest_sha256": latest["sha256"],
        }
    )
    return {
        "status": "update-available" if available else "up-to-date",
        "current": current,
        "latest": latest["version"],
        "url": latest["url"],
        "sha256": latest["sha256"],
    }


def cached_notice() -> str | None:
    """Aviso (sin red) si el último chequeo guardado detectó una versión nueva."""
    state = read_state()
    latest = str(state.get("latest_version") or "").strip()
    if not latest or not state.get("update_available"):
        return None
    current = current_version()
    if not is_newer(latest, current):
        return None
    return f"Actualización disponible: arqux {latest} (instalada {current}) — ejecuta: arqux update"


# ---------------------------------------------------------------------------
# Wheel: sha256, versión y descarga
# ---------------------------------------------------------------------------


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def wheel_version(path: str | Path) -> str | None:
    """Versión declarada en el METADATA del wheel (o del nombre como respaldo)."""
    p = Path(path)
    try:
        with zipfile.ZipFile(p) as zf:
            meta = next((n for n in zf.namelist() if n.endswith(".dist-info/METADATA")), None)
            if meta:
                for line in zf.read(meta).decode("utf-8", "replace").splitlines():
                    if line.lower().startswith("version:"):
                        return line.split(":", 1)[1].strip()
    except (OSError, zipfile.BadZipFile):
        pass
    m = re.match(r"arqux-([^-]+)-", p.name)
    return m.group(1) if m else None


# ---------------------------------------------------------------------------
# Plan y aplicación de la actualización
# ---------------------------------------------------------------------------


def plan_update(wheel: str | None = None, timeout: float = 8.0) -> dict[str, Any]:
    """Decide qué hacer: available | up-to-date | unreachable | invalid-wheel."""
    current = current_version()
    if wheel:
        p = Path(wheel).expanduser()
        if not p.is_file():
            return {"status": "invalid-wheel", "current": current, "message": f"no existe el wheel: {p}"}
        version = wheel_version(p)
        if not version:
            return {
                "status": "invalid-wheel",
                "current": current,
                "message": f"no se pudo leer la versión de {p.name}",
            }
        if not is_newer(version, current):
            return {"status": "up-to-date", "current": current, "latest": version}
        return {
            "status": "available",
            "current": current,
            "target": version,
            "wheel_path": str(p),
            "sha256": sha256_file(p),
            "source": "wheel",
        }

    latest = resolve_latest(timeout)
    if latest is None:
        return {"status": "unreachable", "current": current}
    if not is_newer(latest["version"], current):
        write_state(
            {
                "checked_at": _now(),
                "current_version": current,
                "latest_version": latest["version"],
                "update_available": False,
                "latest_url": latest["url"],
                "latest_sha256": latest["sha256"],
            }
        )
        return {"status": "up-to-date", "current": current, "latest": latest["version"]}
    return {
        "status": "available",
        "current": current,
        "target": latest["version"],
        "url": latest["url"],
        "sha256": latest["sha256"],
        "source": "pypi",
    }


def _uv_tool_managed() -> bool:
    prefix = str(Path(sys.prefix)).replace("\\", "/")
    if "uv/tools/arqux" in prefix:
        return True
    uv = shutil.which("uv")
    if not uv:
        return False
    try:
        out = subprocess.run([uv, "tool", "list"], capture_output=True, text=True, timeout=15).stdout
    except Exception:  # noqa: BLE001
        return False
    return bool(re.search(r"(?m)^arqux\s", out))


def _install_engine() -> tuple[str, list[str] | None]:
    """(método, prefijo del comando de instalación) o ('none', None)."""
    if shutil.which("uv") and _uv_tool_managed():
        return "uv", [shutil.which("uv") or "uv", "tool", "install", "--upgrade", "--from"]
    try:
        import importlib.util as _iu

        has_pip = _iu.find_spec("pip") is not None
    except Exception:  # noqa: BLE001
        has_pip = False
    if has_pip:
        return "pip", [sys.executable, "-m", "pip", "install", "--upgrade"]
    return "none", None


def verify_installed(
    target: str, *, runner: Callable[..., Any] = subprocess.run
) -> tuple[bool, str]:
    """Comprueba que ``arqux --version`` ya reporta la versión objetivo."""
    exe = shutil.which("arqux") or str(Path.home() / ".local" / "bin" / "arqux")
    try:
        proc = runner([exe, "--version"], capture_output=True, text=True, timeout=30)
    except Exception as exc:  # noqa: BLE001
        return False, f"no se pudo ejecutar {exe} --version: {exc}"
    out = (getattr(proc, "stdout", "") or "").strip()
    return out == f"arqux {target}", out or (getattr(proc, "stderr", "") or "").strip()


def apply_update(
    plan: dict[str, Any],
    *,
    timeout: float = 600.0,
    runner: Callable[..., Any] = subprocess.run,
) -> tuple[bool, str]:
    """Ejecuta el plan: verifica sha256, instala el wheel y verifica la versión."""
    if plan.get("status") != "available":
        return False, f"plan no aplicable: status={plan.get('status')}"
    target = str(plan.get("target") or "")
    tmpdir: str | None = None
    try:
        if plan.get("source") == "wheel":
            wheel = Path(plan["wheel_path"])
            expected = str(plan.get("sha256") or sha256_file(wheel))
        else:
            tmpdir = tempfile.mkdtemp(prefix="arqux-update-")
            wheel = Path(tmpdir) / "arqux.whl"
            with urllib.request.urlopen(plan["url"], timeout=180) as response, open(wheel, "wb") as fh:
                shutil.copyfileobj(response, fh)
            expected = str(plan["sha256"])
        actual = sha256_file(wheel)
        if actual != expected:
            return (
                False,
                f"INTEGRITY_MISMATCH: sha256 no coincide (esperado={expected} actual={actual}); no se instaló nada",
            )
        method, prefix = _install_engine()
        if method == "none" or prefix is None:
            return (
                False,
                f"No se pudo determinar el instalador automático. Ejecuta: uv tool install --upgrade arqux=={target}",
            )
        cmd = [*prefix, str(wheel), "arqux"] if method == "uv" else [*prefix, str(wheel)]
        proc = runner(cmd, capture_output=True, text=True, timeout=timeout)
        if getattr(proc, "returncode", 1) != 0:
            detail = (getattr(proc, "stderr", "") or getattr(proc, "stdout", "") or "").strip()[:300]
            return False, f"la instalación falló ({method}): {detail}"
        ok, detail = verify_installed(target, runner=runner)
        if not ok:
            return False, f"instalado pero la versión final no coincide: {detail}"
        return True, f"actualizado con {method} a arqux {target}"
    except Exception as exc:  # noqa: BLE001
        return False, f"error durante la actualización: {type(exc).__name__}: {exc}"
    finally:
        if tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Cron del usuario (comprobación diaria, línea marcada e idempotente)
# ---------------------------------------------------------------------------


def _crontab_read() -> tuple[bool, list[str]]:
    try:
        proc = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=15)
    except (FileNotFoundError, OSError):
        return False, []
    if proc.returncode != 0:
        return True, []
    return True, proc.stdout.splitlines()


def _crontab_write(lines: list[str]) -> bool:
    try:
        proc = subprocess.run(
            ["crontab", "-"],
            input="\n".join(lines).rstrip("\n") + "\n",
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (FileNotFoundError, OSError):
        return False
    return proc.returncode == 0


def _cron_line(arqux_bin: str, schedule: str = DEFAULT_CRON_SCHEDULE) -> str:
    return f"{schedule} {shlex.quote(arqux_bin)} update --check --quiet >/dev/null 2>&1 {CRON_MARKER}"


def install_cron(
    arqux_bin: str | None = None, schedule: str = DEFAULT_CRON_SCHEDULE
) -> dict[str, Any]:
    exe = arqux_bin or shutil.which("arqux") or str(Path.home() / ".local" / "bin" / "arqux")
    line = _cron_line(exe, schedule)
    available, lines = _crontab_read()
    if not available:
        return {"status": "crontab-unavailable", "line": line}
    marked = [ln for ln in lines if CRON_MARKER in ln]
    if marked == [line]:
        return {"status": "unchanged", "line": line}
    kept = [ln for ln in lines if CRON_MARKER not in ln]
    kept.append(line)
    ok = _crontab_write(kept)
    return {"status": "installed" if ok else "error", "line": line}


def remove_cron() -> dict[str, Any]:
    available, lines = _crontab_read()
    if not available:
        return {"status": "crontab-unavailable"}
    kept = [ln for ln in lines if CRON_MARKER not in ln]
    if kept == lines:
        return {"status": "unchanged"}
    ok = _crontab_write(kept)
    return {"status": "removed" if ok else "error"}
