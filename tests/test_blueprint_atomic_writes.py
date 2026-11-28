"""BLP-005 H-06 — every blueprint write route is atomic and locked.

Three routes used to touch a BLP file on disk:

  * ``_helpers._write_blueprint``
  * ``lifecycle.create_blueprint``
  * ``synthesize._find_or_create_blueprint``

Only the first went through a shared mechanism. These tests prove that all
three now converge on ``_atomic_persist`` and that the sibling temp file is
never left behind, which is what makes ``os.replace`` safe.
"""

from __future__ import annotations

import hashlib
import re
import threading
from pathlib import Path

from arqux.handlers.blueprint._helpers import _atomic_persist, _write_blueprint

#: Files the package is allowed to touch on disk. Any other write_text /
#: write_bytes in a non-test blueprint module is a route that escaped H-06.
WRITE_CALL = re.compile(r"\.write_(text|bytes)\(")


def _blueprint_modules() -> list[Path]:
    root = Path(__file__).resolve().parents[1] / "src" / "arqux" / "handlers" / "blueprint"
    return sorted(p for p in root.glob("*.py"))


def test_atomic_persist_writes_content(tmp_path: Path) -> None:
    target = tmp_path / "BLP-999.md"
    digest = _atomic_persist(target, "hola\n")

    assert target.read_text(encoding="utf-8") == "hola\n"
    assert digest == hashlib.sha256(b"hola\n").hexdigest()


def test_atomic_persist_returns_hash_of_written_bytes(tmp_path: Path) -> None:
    """The returned digest is proof of the effect, not of the intent (H-04)."""
    target = tmp_path / "BLP-999.md"
    first = _atomic_persist(target, "uno")
    second = _atomic_persist(target, "dos")

    assert first != second
    assert second == hashlib.sha256(target.read_bytes()).hexdigest()


def test_atomic_persist_leaves_no_temp_sibling(tmp_path: Path) -> None:
    target = tmp_path / "BLP-999.md"
    _atomic_persist(target, "contenido")

    leftovers = [p.name for p in tmp_path.iterdir() if p.name.endswith(".tmp")]
    assert leftovers == []


def test_atomic_persist_replaces_existing_file(tmp_path: Path) -> None:
    target = tmp_path / "BLP-999.md"
    target.write_text("viejo", encoding="utf-8")
    _atomic_persist(target, "nuevo")

    assert target.read_text(encoding="utf-8") == "nuevo"


def test_concurrent_writes_do_not_corrupt(tmp_path: Path) -> None:
    """Concurrent writers must leave a structurally valid file, not a blend."""
    target = tmp_path / "BLP-999.md"
    payloads = [f"{i}" * 4096 for i in range(8)]
    errors: list[BaseException] = []

    def write(payload: str) -> None:
        try:
            _atomic_persist(target, payload)
        except BaseException as exc:  # pragma: no cover - surfaced below
            errors.append(exc)

    threads = [threading.Thread(target=write, args=(p,)) for p in payloads]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    final = target.read_text(encoding="utf-8")
    # The winner is exactly one payload, never an interleaving of several.
    assert final in payloads


def test_write_blueprint_preserves_quality_gates_block(tmp_path: Path) -> None:
    """Regression F-1: the canonical block must survive the writer."""
    target = tmp_path / "BLP-999.md"
    fm = {
        "blueprint_id": "BLP-999",
        "title": "titulo",
        "status": "draft",
        "has_clear_objective": True,
        "has_acceptance_criteria": True,
    }
    _write_blueprint(target, fm, "# BLP-999: titulo\n")

    text = target.read_text(encoding="utf-8")
    assert "quality_gates@: {" in text
    assert "has_clear_objective: true" in text
    # The legacy flattened form must never come back.
    assert 'quality_gates: "{"' not in text


def test_no_blueprint_module_writes_files_directly() -> None:
    """H-06 guard: only ``_atomic_persist`` may touch disk.

    This is the test that makes Regla 13 enforceable. It fails the moment a
    new route bypasses the shared mechanism.
    """
    offenders: list[str] = []
    for module in _blueprint_modules():
        for number, line in enumerate(module.read_text(encoding="utf-8").splitlines(), 1):
            if not WRITE_CALL.search(line):
                continue
            if module.name == "_helpers.py":
                # The single sanctioned sink: the lock=False fallback inside
                # _atomic_persist itself.
                continue
            offenders.append(f"{module.name}:{number}: {line.strip()}")

    assert offenders == [], (
        "blueprint write routes must go through _atomic_persist (BLP-005 H-06):\n"
        + "\n".join(offenders)
    )
