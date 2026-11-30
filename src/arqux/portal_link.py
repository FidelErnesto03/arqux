"""Immutable entry point to the local portal: `arqux://portal`.

A URL without a port would need a privileged port (80/443) or editing the
system resolver (admin). Instead this module registers the `arqux` URL scheme
per OS and points it at `arqux ui`, which resolves the live port from
`.arqux/serve.url`/`serve.lock`. The link is identical everywhere; no IP or
port is exposed to the user.

Shortcuts are plain-text files (HTML, .desktop, .webloc, .url) so the fallback
works without privileges and without extra dependencies.
"""

from __future__ import annotations

import html
import os
import platform
import plistlib
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEME = "arqux"
SCHEME_URL = f"{SCHEME}://portal"
DESKTOP_NAME = "arqux-portal.desktop"


_LAUNCHER: list[str] | None = None


def _cli_prefix() -> list[str]:
    """Pick an `arqux` launcher that actually supports `ui` (env override wins)."""
    global _LAUNCHER
    if _LAUNCHER is not None:
        return _LAUNCHER
    override = os.environ.get("ARQUX_UI_LAUNCHER")
    candidates: list[list[str]] = []
    if override:
        candidates.append([override])
    exe = shutil.which("arqux")
    if exe:
        candidates.append([exe])
    candidates.append([sys.executable, "-m", "arqux"])
    for candidate in candidates:
        try:
            probe = subprocess.run(
                [*candidate, "ui", "--help"], capture_output=True, timeout=8
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if probe.returncode == 0:
            _LAUNCHER = candidate
            return candidate
    _LAUNCHER = [sys.executable, "-m", "arqux"]
    return _LAUNCHER


def _linux_exec() -> str:
    prefix = " ".join(f'"{part}"' for part in _cli_prefix())
    return f"{prefix} ui --open %u"


def _windows_exec() -> str:
    prefix = " ".join(f'"{part}"' for part in _cli_prefix())
    return f'{prefix} ui --open "%1"'


def _mac_exec() -> str:
    prefix = " ".join(shlex.quote(part) for part in _cli_prefix())
    return f'{prefix} ui --open "$@"'


def _home(home: Path | None) -> Path:
    return Path(home).expanduser() if home else Path.home()


def install_scheme(home: Path | None = None) -> dict[str, Any]:
    """Register `arqux://` with the current user. No administrator required."""
    base = _home(home)
    system = platform.system()
    if system == "Linux":
        data = Path(os.environ.get("XDG_DATA_HOME", base / ".local" / "share"))
        target = data / "applications" / DESKTOP_NAME
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=ArqUX Portal\n"
            "Comment=Abrir el portal local de ArqUX\n"
            f"Exec={_linux_exec()}\n"
            "Terminal=false\n"
            "NoDisplay=true\n"
            f"MimeType=x-scheme-handler/{SCHEME};\n"
            "Categories=Development;\n"
            "Icon=web-browser\n",
            encoding="utf-8",
        )
        os.chmod(target, 0o644)
        registered = False
        try:
            proc = subprocess.run(
                ["xdg-mime", "default", DESKTOP_NAME, f"x-scheme-handler/{SCHEME}"],
                check=False,
                capture_output=True,
                text=True,
            )
            registered = proc.returncode == 0
        except OSError:
            registered = False
        return {"ok": True, "platform": system, "handler": str(target), "registered": registered}

    if system == "Darwin":
        app = base / "Applications" / "ArqUX Portal.app"
        contents = app / "Contents"
        macos = contents / "MacOS"
        macos.mkdir(parents=True, exist_ok=True)
        launcher = macos / "launcher"
        launcher.write_text(
            "#!/bin/sh\n"
            f"exec {_mac_exec()}\n",
            encoding="utf-8",
        )
        os.chmod(launcher, 0o755)
        info = {
            "CFBundleName": "ArqUX Portal",
            "CFBundleIdentifier": "ai.arqux.portal",
            "CFBundleExecutable": "launcher",
            "CFBundlePackageType": "APPL",
            "CFBundleURLTypes": [
                {
                    "CFBundleURLName": "ArqUX Portal",
                    "CFBundleURLSchemes": [SCHEME],
                }
            ],
        }
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))
        register = (
            "/System/Library/Frameworks/CoreServices.framework/Frameworks/"
            "LaunchServices.framework/Support/lsregister"
        )
        registered = False
        if Path(register).is_file():
            proc = subprocess.run([register, "-f", str(app)], check=False, capture_output=True)
            registered = proc.returncode == 0
        return {"ok": True, "platform": system, "handler": str(app), "registered": registered}

    if system == "Windows":
        import winreg  # type: ignore[import-not-found]

        root = winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{SCHEME}")
        winreg.SetValueEx(root, None, 0, winreg.REG_SZ, "URL:ArqUX Portal")
        winreg.SetValueEx(root, "URL Protocol", 0, winreg.REG_SZ, "")
        cmd = winreg.CreateKey(root, r"shell\open\command")
        winreg.SetValueEx(cmd, None, 0, winreg.REG_SZ, _windows_exec())
        winreg.CloseKey(cmd)
        winreg.CloseKey(root)
        return {"ok": True, "platform": system, "handler": rf"HKCU\Software\Classes\{SCHEME}", "registered": True}

    return {"ok": False, "platform": system, "error": "unsupported-platform"}


def uninstall_scheme(home: Path | None = None) -> dict[str, Any]:
    base = _home(home)
    system = platform.system()
    if system == "Linux":
        data = Path(os.environ.get("XDG_DATA_HOME", base / ".local" / "share"))
        target = data / "applications" / DESKTOP_NAME
        target.unlink(missing_ok=True)
        return {"ok": True, "platform": system, "removed": str(target)}
    if system == "Darwin":
        app = base / "Applications" / "ArqUX Portal.app"
        if app.exists():
            import shutil

            shutil.rmtree(app)
        return {"ok": True, "platform": system, "removed": str(app)}
    if system == "Windows":
        import winreg  # type: ignore[import-not-found]

        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{SCHEME}\shell\open\command")
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{SCHEME}\shell\open")
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{SCHEME}\shell")
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{SCHEME}")
        except OSError:
            pass
        return {"ok": True, "platform": system, "removed": rf"HKCU\Software\Classes\{SCHEME}"}
    return {"ok": False, "platform": system, "error": "unsupported-platform"}


def write_shortcuts(workspace: Path, url: str | None, home: Path | None = None) -> list[str]:
    """Write portable and per-OS shortcuts that never hardcode IP/port."""
    written: list[str] = []
    target = url or SCHEME_URL
    landing = workspace / "Portal ArqUX.html"
    landing.write_text(
        "<!doctype html><html lang=\"es\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        "<title>Portal ArqUX</title>"
        + (f"<meta http-equiv=\"refresh\" content=\"0; url={html.escape(target, quote=True)}\">" if url else "")
        + "</head><body style=\"font:16px system-ui;display:grid;place-items:center;height:100vh;margin:0\">"
        "<main style=\"text-align:center;max-width:38rem;padding:2rem\">"
        "<h1 style=\"margin:0 0 .5rem\">Portal ArqUX</h1>"
        "<p style=\"color:#5f6b71\">Enlace estable al portal local. Resuelve el puerto activo sin exponerlo.</p>"
        f"<p><a href=\"{html.escape(SCHEME_URL, quote=True)}\" style=\"font-size:1.1rem\">{html.escape(SCHEME_URL)}</a></p>"
        + (f"<p><a href=\"{html.escape(url, quote=True)}\">Abrir portal activo</a></p>" if url else "")
        + "</main></body></html>",
        encoding="utf-8",
    )
    written.append(str(landing))

    system = platform.system()
    if system == "Linux":
        shortcut = workspace / "Portal ArqUX.desktop"
        shortcut.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=ArqUX Portal\n"
            f"Exec={_linux_exec()}\n"
            "Terminal=false\n"
            "Icon=web-browser\n",
            encoding="utf-8",
        )
        os.chmod(shortcut, 0o755)
        written.append(str(shortcut))
    elif system == "Darwin":
        shortcut = workspace / "Portal ArqUX.webloc"
        shortcut.write_bytes(
            plistlib.dumps({"URL": SCHEME_URL})
        )
        written.append(str(shortcut))
    elif system == "Windows":
        shortcut = workspace / "Portal ArqUX.url"
        shortcut.write_text(
            "[InternetShortcut]\n"
            f"URL={SCHEME_URL}\n",
            encoding="utf-8",
        )
        written.append(str(shortcut))
    return written
