"""Audit R5: the expected artifact inventory is a checked contract.

Builds the wheel and sdist exactly once per session and asserts what each
artifact MUST and MUST NOT contain. The auditor verified this inventory by
hand; this test makes the check automatic so any packaging drift (missing
licenses, tests leaking into the wheel, junk in the sdist) fails loudly.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def built_dist(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("dist")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "build",
            "--sdist",
            "--wheel",
            "-o",
            str(out),
            str(ROOT),
        ],
        check=True,
        capture_output=True,
    )
    return out


def _wheel(built_dist: Path) -> zipfile.ZipFile:
    wheels = list(built_dist.glob("*.whl"))
    assert len(wheels) == 1, f"expected exactly one wheel in {built_dist}"
    return zipfile.ZipFile(wheels[0])


def _sdist(built_dist: Path) -> tarfile.TarFile:
    sdists = list(built_dist.glob("*.tar.gz"))
    assert len(sdists) == 1, f"expected exactly one sdist in {built_dist}"
    return tarfile.open(sdists[0])


def test_wheel_inventory(built_dist: Path) -> None:
    with _wheel(built_dist) as whl:
        names = whl.namelist()

    assert any(n.endswith("arqux/ui/static/index.html") for n in names)
    assert any(n.endswith("entry_points.txt") for n in names)
    assert any(n.endswith("licenses/LICENSE") for n in names)
    assert any(n.endswith("licenses/NOTICE") for n in names)
    assert any(n.endswith("/RECORD") for n in names)

    for name in names:
        assert not name.startswith(("tests/", "arqux/tests/")), name
        assert "__pycache__" not in name


def test_wheel_record_hashes(built_dist: Path) -> None:
    with _wheel(built_dist) as whl:
        record_name = next(n for n in whl.namelist() if n.endswith("/RECORD"))
        rows = list(csv.reader(io.StringIO(whl.read(record_name).decode("utf-8"))))
        checked = 0
        for path, digest, _size in rows:
            if not digest or path == record_name:
                continue
            algo, _, expected = digest.partition("=")
            assert algo == "sha256", (path, algo)
            actual = hashlib.sha256(whl.read(path)).digest()
            assert base64.urlsafe_b64encode(actual).rstrip(b"=").decode() == expected, path
            checked += 1
    assert checked > 250


def test_wheel_metadata_contract(built_dist: Path) -> None:
    with _wheel(built_dist) as whl:
        meta_name = next(n for n in whl.namelist() if n.endswith("dist-info/METADATA"))
        meta = whl.read(meta_name).decode("utf-8")
        entry_points = whl.read(next(n for n in whl.namelist() if n.endswith("entry_points.txt"))).decode("utf-8")

    assert "Metadata-Version: 2.4" in meta
    assert "License-Expression: Apache-2.0" in meta
    assert "License-File: LICENSE" in meta
    assert "License-File: NOTICE" in meta
    assert "License ::" not in meta  # PEP 639 forbids the classifier combo
    assert "arqux = arqux.cli:main" in entry_points


def test_sdist_inventory(built_dist: Path) -> None:
    with _sdist(built_dist) as tar:
        names = tar.getnames()

    assert any(n.endswith("/pyproject.toml") for n in names)
    assert any(n.endswith("/PKG-INFO") for n in names)
    assert any(n.endswith("/LICENSE") for n in names)
    assert any(n.endswith("/NOTICE") for n in names)
    # tests ship in the sdist on purpose (public reproducibility)
    assert sum("/tests/" in n for n in names) > 200

    for name in names:
        for banned in (".venv/", "__pycache__", ".git/", "dist/"):
            assert banned not in name, (banned, name)
