"""Inner smoke executed by Windows Python inside the Bottles/Wine bottle.

Invoked by ``scripts/windows_wine_smoke.sh`` as ``C:\\Python312\\python.exe
C:\\warqx\\smoke.py``. Uses only the installed wheel + the repo snapshot copied
to ``C:\\warqx\\repo``; prints ``WARQX_WINDOWS_SMOKE_PASS`` at the end.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ["ARQUX_AGENT_ID"] = "alfred"
os.environ["ARQUX_AGENT_ROLE"] = "governor"

PY = sys.executable
ROOT = Path(r"C:\warqx")
WS = ROOT / "workspace"
PROJ = WS / "Demo"


def _safe(text: str) -> str:
    return text.encode("ascii", "replace").decode("ascii")


def run(args: list[str], **kw: object) -> str:
    print(">>", " ".join(str(a) for a in args), flush=True)
    proc = subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        **kw,
    )
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    if out:
        print(_safe(out[-700:]), flush=True)
    if err:
        print("STDERR:", _safe(err[-400:]), flush=True)
    assert proc.returncode == 0, f"rc={proc.returncode}: {' '.join(map(str, args))}"
    return out


def main() -> int:
    # 1. Import + real platform flags on native Windows Python.
    import arqux
    import arqux.concurrency as concurrency

    print("arqux:", arqux.__file__, flush=True)
    assert concurrency._HAS_MSVCRT and not concurrency._HAS_FCNTL, (
        concurrency._HAS_MSVCRT,
        concurrency._HAS_FCNTL,
    )
    print("FLAGS_OK", flush=True)

    # 2. Workspace init.
    shutil.rmtree(WS, ignore_errors=True)
    run([PY, "-m", "arqux", "init", "--path", str(WS)])
    assert (WS / "AGENTS.md").is_file()
    assert (WS / ".arqux" / "meta-brain.cortex").is_file()
    assert (WS / "AGENTS.md").read_bytes() == (
        ROOT / "repo" / "src" / "arqux" / "templates" / "AGENTS.md"
    ).read_bytes(), "AGENTS.md must stay byte-identical (LF) to the template"
    print("INIT_OK", flush=True)

    # 3. Project + cycle.
    run([PY, "-m", "arqux", "call", "project.init", "name=Demo", f"path={PROJ}"])
    assert (PROJ / ".arqux" / "brain.cortex").is_file()
    run(
        [
            PY, "-m", "arqux", "call", "cycle.create",
            "name=CYCLE-01", "description=WArqUX smoke", f"path={PROJ}",
        ]
    )
    print("PROJECT_CYCLE_OK", flush=True)

    # 4. Brain write + verify (exercises the Windows lock path on a live brain).
    brain = PROJ / ".arqux" / "brain.cortex"
    value = (
        'type:"process", cause:"WArqUX smoke on Windows", '
        'lesson:"ArqUX init/project/cycle/brain work on native Windows", '
        'prevention:"keep windows smoke", status:"current"'
    )
    run(
        [
            PY, "-m", "arqux", "call", "cortex.entry.add",
            f"path={brain}", "section=$7", "sigil=LNG", "name=warqx_smoke",
            f"value={value}",
        ]
    )
    verify_out = run([PY, "-m", "arqux", "call", "cortex.verify", f"path={brain}"])
    assert "valid=true" in verify_out.lower(), verify_out
    run([PY, "-m", "arqux", "call", "project.status", f"path={PROJ}"])
    print("BRAIN_GOV_OK", flush=True)

    # 5. Real cross-process lock: the parent must time out while the child holds.
    tmp = Path(tempfile.mkdtemp(prefix="warqx-lock-"))
    lock = tmp / "x.lock"
    child = (
        "import sys, time\n"
        "from arqux.concurrency import file_lock\n"
        "with file_lock(sys.argv[1]) as fh:\n"
        "    print('CHILD_LOCKED', fh is not None, flush=True)\n"
        "    time.sleep(4)\n"
    )
    proc = subprocess.Popen(
        [PY, "-c", child, str(lock)],
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    line = (proc.stdout.readline() or "").strip()
    assert line.startswith("CHILD_LOCKED True"), line
    blocked = False
    try:
        with concurrency.file_lock(lock, timeout=0.6, poll_interval=0.05):
            pass
    except TimeoutError:
        blocked = True
    assert blocked, "parent acquired while child held the real msvcrt lock"
    proc.wait(timeout=20)
    assert proc.returncode == 0, proc.returncode
    with concurrency.file_lock(lock, timeout=2.0) as handle:
        assert handle is not None
    print("LOCK_CROSSPROCESS_OK", flush=True)

    # 6. Pytest selection (same files as the CI windows/macos smoke jobs).
    run(
        [
            PY, "-m", "pytest",
            "tests/test_windows_portability.py", "tests/test_concurrency.py",
            "tests/test_learning_behavioral.py", "tests/test_lesson_naming.py",
            "tests/test_quickstart.py", "tests/test_c1b_serve_ui.py",
            "tests/test_serve_ui_clients.py", "tests/test_vault.py",
            "tests/test_security.py", "tests/test_doctor.py",
            "tests/test_ui_v07_contract.py",
            "-q", "-p", "no:cacheprovider", "--color=no",
        ],
        cwd=str(ROOT / "repo"),
    )
    print("PYTEST_OK", flush=True)
    print("WARQX_WINDOWS_SMOKE_PASS", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
