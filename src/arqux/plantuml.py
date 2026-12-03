"""PlantUML integration for Arqux.

Renders PUML blocks from HCORTEX documents (BLP-NNN.md, MANIFEST.md) to
PNG/SVG images. Used by the Blueprint workflow for diagram validation
during cross-verification.

Requirements:
    Java runtime (java) + plantuml.jar in PATH or ~/.arqux/bin/plantuml.jar.
    Install: arqux setup-plantuml

Usage:
    from arqux.plantuml import render_puml, is_available

    if is_available():
        svg = render_puml(puml_source, format="svg")
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

_PLANTUML_JAR = "plantuml.jar"
_BIN_DIR = Path.home() / ".arqux" / "bin"
_PLANTUML_URL = "https://github.com/plantuml/plantuml/releases/download/v1.2024.5/plantuml-1.2024.5.jar"
_PLANTUML_SHA256 = "3c551212da4aa421a2c2940b8cfae26951b3591f75d5b93e33775e930641c7db"


def is_available() -> bool:
    """Check if PlantUML is available for rendering."""
    java = shutil.which("java")
    if not java:
        return False
    for candidate in (_BIN_DIR / _PLANTUML_JAR, Path("plantuml.jar")):
        if candidate.exists():
            return True
    return shutil.which("plantuml") is not None


def _find_jar() -> Path | None:
    """Find the plantuml.jar file."""
    for candidate in (_BIN_DIR / _PLANTUML_JAR, Path("plantuml.jar")):
        if candidate.exists():
            return candidate
    # Check if `plantuml` CLI is available
    cli = shutil.which("plantuml")
    if cli:
        return Path(cli)
    return None


def render_puml(puml_source: str, format: str = "svg", output_dir: Path | None = None) -> tuple[bool, str]:
    """Render a PUML source block to an image.

    Args:
        puml_source: The PUML source text (body of the @startuml/@enduml block).
        format: Output format ("svg" or "png").
        output_dir: Directory for output. Uses temp directory if not specified.

    Returns:
        (success: bool, output_path_or_error: str)
    """
    jar = _find_jar()
    if jar is None:
        return False, "plantuml.jar not found. Run: arqux setup-plantuml"

    java = shutil.which("java")
    if not java:
        return False, "java not found. Install a Java runtime (JRE 8+)."

    out_dir = output_dir or Path(tempfile.mkdtemp(prefix="arqux_puml_"))
    out_dir.mkdir(parents=True, exist_ok=True)

    # Normalize the source: accept bodies with or without @startuml/@enduml
    # wrappers and preserve an optional type/name argument (@startuml sequence).
    # PlantUML names the output after that argument, so the lookup below must
    # try it before falling back to the input basename ("diagram").
    src = str(puml_source or "").strip()
    dtype = ""
    m = re.search(r"(?m)^\s*@startuml\s+([A-Za-z][A-Za-z0-9_-]*)", src)
    if m:
        dtype = m.group(1)
    if "@startuml" in src:
        src = re.sub(r"(?ms)^\s*@startuml[^\n]*\n?", "", src, count=1)
        src = re.sub(r"(?ms)\n?@enduml\s*$", "", src, count=1)
    src = src.strip()

    # Write PUML source to temp file
    puml_file = out_dir / "diagram.puml"
    header = f"@startuml {dtype}" if dtype else "@startuml"
    puml_file.write_text(f"{header}\n{src}\n@enduml", encoding="utf-8")

    # Run plantuml (headless: avoid X11 dependency on servers/CI)
    cmd = [
        java,
        "-Djava.awt.headless=true",
        "-jar",
        str(jar),
        f"-t{format}",
        "-output",
        str(out_dir),
        str(puml_file),
    ]
    env = os.environ.copy()
    env.setdefault("JAVA_TOOL_OPTIONS", "-Djava.awt.headless=true")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60, env=env)
        if result.returncode != 0:
            return False, f"PlantUML error: {result.stderr.strip()[:200]}"
        # Find the output file: PlantUML names it after the @startuml argument
        # when present (e.g. "sequence"), else after the input basename.
        stems = [dtype, "diagram"] if dtype else ["diagram"]
        for stem in dict.fromkeys(stems):
            candidate = out_dir / f"{stem}.{format}"
            if candidate.exists():
                return True, str(candidate)
        # Fallback for auto-created temp dirs: accept whatever was produced.
        if output_dir is None:
            produced = sorted(out_dir.glob(f"*.{format}"), key=lambda f: f.stat().st_mtime)
            if produced:
                return True, str(produced[-1])
        return False, f"Output file not found. PlantUML output: {result.stdout.strip()[:200]}"
    except subprocess.TimeoutExpired:
        return False, "PlantUML rendering timed out (60s)"
    except Exception as e:
        return False, f"PlantUML error: {e}"


def render_blueprint_diagrams(blueprint_path: Path, output_dir: Path = None) -> dict[str, str]:
    """Extract and render all PUML diagrams from a Blueprint HCORTEX document.

    Args:
        blueprint_path: Path to BLP-NNN.md
        output_dir: Output directory for rendered images

    Returns:
        Dict mapping section names to rendered image paths.
    """
    import re

    if not blueprint_path.exists():
        return {}

    content = blueprint_path.read_text(encoding="utf-8")

    # Match: §N: TITLE followed by ```puml ... @startuml ... @enduml ... ```
    section_pattern = re.compile(
        r'## (§\d+:\s*[^\n]+)\n.*?```puml\s*\n(.*?@enduml.*?)```', re.DOTALL
    )
    results = {}
    out_dir = output_dir or blueprint_path.parent / "diagrams"
    out_dir.mkdir(parents=True, exist_ok=True)

    for m in section_pattern.finditer(content):
        section_title = m.group(1).strip().replace("§", "").replace(":", "_").replace(" ", "_")
        puml_body = m.group(2).strip()
        # Remove @startuml/@enduml wrappers if they exist
        puml_body = re.sub(r'@startuml.*?\n', '', puml_body)
        puml_body = re.sub(r'@enduml', '', puml_body)

        ok, path = render_puml(puml_body, format="svg", output_dir=out_dir)
        if ok:
            results[section_title] = path

    return results


def setup_plantuml(force: bool = False) -> tuple[bool, str]:
    """Download and verify plantuml.jar into ~/.arqux/bin/."""
    _BIN_DIR.mkdir(parents=True, exist_ok=True)
    jar_path = _BIN_DIR / _PLANTUML_JAR

    if jar_path.exists() and not force:
        digest = hashlib.sha256(jar_path.read_bytes()).hexdigest()
        if not _PLANTUML_SHA256 or digest == _PLANTUML_SHA256:
            return True, f"plantuml.jar already installed and verified at {jar_path}"
        return False, (
            f"plantuml.jar at {jar_path} does not match the pinned sha256; "
            "run setup_plantuml(force=True) to replace it"
        )

    import urllib.request

    fd, tmp_name = tempfile.mkstemp(prefix="plantuml-", suffix=".jar", dir=_BIN_DIR)
    tmp_path = Path(tmp_name)
    digest = hashlib.sha256()
    try:
        print(f"Downloading plantuml.jar from {_PLANTUML_URL}...")
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(
            _PLANTUML_URL, timeout=60
        ) as response:
            while chunk := response.read(256 * 1024):
                out.write(chunk)
                digest.update(chunk)
        actual = digest.hexdigest()
        if _PLANTUML_SHA256 and actual != _PLANTUML_SHA256:
            raise ValueError(
                f"sha256 mismatch: expected {_PLANTUML_SHA256}, got {actual}"
            )
        tmp_path.chmod(0o644)
        os.replace(tmp_path, jar_path)
        return True, f"plantuml.jar installed and verified at {jar_path}"
    except Exception as e:
        with contextlib.suppress(OSError):
            tmp_path.unlink()
        return False, f"Failed to download plantuml.jar: {e}. Please install manually from https://plantuml.com/download"
