"""Contract test for the GitHub Actions CI/CD pattern.

Locks the release gate: per-OS smokes are reusable parallel jobs and PyPI
publication is a fan-in job (`needs`) that cannot run unless every validation
on the tagged SHA is green. See docs/es/guias/github-actions-release.md.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"


def _load(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def _trigger(workflow: dict) -> dict:
    # PyYAML 1.1 parses the unquoted YAML key `on` as boolean True.
    value = workflow["on"] if "on" in workflow else workflow[True]
    return value if isinstance(value, dict) else {}


def _workflow_triggers_on_call(workflow: dict) -> bool:
    return "workflow_call" in _trigger(workflow)


def _python_matrix(job: dict) -> list[str]:
    return job["strategy"]["matrix"]["python-version"]


def test_all_workflows_are_valid_yaml() -> None:
    files = sorted(WORKFLOWS.glob("*.yml"))
    assert files
    for path in files:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(data, dict), path

    assert not (WORKFLOWS / "macos.yml").exists(), (
        "macOS smoke must live in the reusable smoke.yml, not a standalone non-gating workflow"
    )


def test_smoke_workflow_is_reusable_per_os_and_fail_safe() -> None:
    smoke = _load("smoke.yml")
    assert _workflow_triggers_on_call(smoke)
    inputs = _trigger(smoke)["workflow_call"]["inputs"]
    assert set(inputs) == {"os"}
    assert inputs["os"]["required"] is True
    assert inputs["os"]["type"] == "string"
    assert smoke.get("permissions") == {"contents": "read"}

    job = smoke["jobs"]["smoke"]
    assert job["runs-on"] == "${{ inputs.os }}"
    assert job["strategy"]["fail-fast"] is False
    assert _python_matrix(job) == ["3.10", "3.11", "3.12"]

    text = (WORKFLOWS / "smoke.yml").read_text(encoding="utf-8")
    assert "runner.os == 'Windows'" in text
    assert "runner.os != 'Windows'" in text
    assert "_HAS_FCNTL" in text and "_HAS_MSVCRT" in text
    assert "arqux init" in text
    assert "scripts/check_surfaces.py" in text
    for test_file in (
        "test_windows_portability.py",
        "test_concurrency.py",
        "test_learning_behavioral.py",
        "test_lesson_naming.py",
        "test_quickstart.py",
        "test_c1b_serve_ui.py",
        "test_serve_ui_clients.py",
        "test_vault.py",
        "test_security.py",
        "test_doctor.py",
        "test_ui_v07_contract.py",
    ):
        assert test_file in text, test_file


def test_linux_core_workflow_is_reusable_with_governance_gates() -> None:
    core = _load("test.yml")
    assert _workflow_triggers_on_call(core)
    assert core.get("permissions") == {"contents": "read"}
    job = core["jobs"]["test"]
    assert job["runs-on"] == "ubuntu-latest"
    assert job["strategy"]["fail-fast"] is False
    assert _python_matrix(job) == ["3.10", "3.11", "3.12"]

    text = (WORKFLOWS / "test.yml").read_text(encoding="utf-8")
    assert "ruff check" in text
    assert "fetch_conformance_columns.py" in text
    assert "--cov-fail-under=65" in text
    assert text.count("if: always()") >= 5
    for gate in (
        "Validate arqux init",
        "Validate handlers count",
        "Validate version/claims surfaces",
        "Validate AGENTS.md hash",
        "Validate permissions (P0-B regression)",
    ):
        assert gate in text, gate


def test_ci_runs_smokes_in_parallel_via_reusable_workflows() -> None:
    ci = _load("ci.yml")
    trigger = _trigger(ci)
    assert "push" in trigger and "pull_request" in trigger
    assert ci.get("permissions") == {"contents": "read"}
    jobs = ci["jobs"]

    assert jobs["test"]["uses"] == "./.github/workflows/test.yml"
    expected_os = {
        "smoke-linux": "ubuntu-latest",
        "smoke-windows": "windows-latest",
        "smoke-macos": "macos-15-intel",
    }
    for job_id, runner in expected_os.items():
        assert jobs[job_id]["uses"] == "./.github/workflows/smoke.yml"
        assert jobs[job_id]["with"] == {"os": runner}
        assert "needs" not in jobs[job_id], f"{job_id} must stay parallel"
    assert "windows-smoke" not in jobs, "inline windows-smoke must not exist"
    assert jobs["upgrade-check"]["needs"] == "test"
    assert jobs["dep-scan"]["needs"] == "test"
    assert "lint" in jobs


def test_release_has_parallel_validation_and_publish_fan_in() -> None:
    release = _load("release.yml")
    trigger = _trigger(release)
    assert trigger["push"]["tags"] == ["v*.*.*"]
    assert release.get("permissions") == {"contents": "read"}
    assert release["concurrency"]["cancel-in-progress"] is False

    jobs = release["jobs"]
    assert jobs["test"]["uses"] == "./.github/workflows/test.yml"
    expected_os = {
        "smoke-linux": "ubuntu-latest",
        "smoke-windows": "windows-latest",
        "smoke-macos": "macos-15-intel",
    }
    for job_id, runner in expected_os.items():
        assert jobs[job_id]["uses"] == "./.github/workflows/smoke.yml"
        assert jobs[job_id]["with"] == {"os": runner}
        assert "needs" not in jobs[job_id], f"{job_id} must stay parallel"

    build = jobs["build"]
    assert build["permissions"] == {"contents": "read"}
    assert "id-token" not in build["permissions"]
    build_upload = [s for s in build["steps"] if s.get("uses") == "actions/upload-artifact@v4"]
    assert len(build_upload) == 1
    assert build_upload[0]["with"]["name"] == "release-dist"
    assert "dist/" in build_upload[0]["with"]["path"]
    assert "release-assets/" in build_upload[0]["with"]["path"]

    publish = jobs["publish"]
    assert set(publish["needs"]) == {
        "test",
        "smoke-linux",
        "smoke-windows",
        "smoke-macos",
        "build",
    }
    assert publish["permissions"] == {
        "id-token": "write",
        "attestations": "write",
        "contents": "read",
    }
    assert "if" not in publish, "publish must not use if: always()"
    assert "environment" not in publish, (
        "existing PyPI Trusted Publishing config targets release.yml without an environment; "
        "update the PyPI publisher before adding one"
    )
    publish_steps = publish["steps"]
    assert any(s.get("uses") == "actions/download-artifact@v4"
               and s.get("with", {}).get("name") == "release-dist"
               for s in publish_steps)
    publish_text = "\n".join(str(s.get("run", "")) + str(s.get("uses", "")) for s in publish_steps)
    assert "sha256sum -c" in publish_text
    assert "pypa/gh-action-pypi-publish@v1.14.3" in publish_text

    assert jobs["verify-published"]["needs"] == "publish"
    assert jobs["github-release"]["needs"] == "publish"
    assert jobs["github-release"]["permissions"] == {"contents": "write"}

    raw = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
    assert "preflight" not in jobs
    assert "gh api" not in raw
    assert "meta['ui_version']" in raw
    assert "meta['framework_version']" in raw

    quickstart = (WORKFLOWS / "quickstart.yml").read_text(encoding="utf-8")
    assert "arqux from PyPI" in quickstart
    quickstart_jobs = _load("quickstart.yml")["jobs"]
    assert "publish" not in quickstart_jobs, "quickstart is post-publish verification, never a gate"
    assert "pypa/gh-action-pypi-publish" not in quickstart


def test_pattern_is_documented_in_es_en_with_mirror_and_indexes() -> None:
    es = ROOT / "docs/es/guias/github-actions-release.md"
    en = ROOT / "docs/en/guias/github-actions-release.md"
    assert es.is_file() and en.is_file()
    version = re.search(
        r'^version\s*=\s*"([^"]+)"',
        (ROOT / "pyproject.toml").read_text(encoding="utf-8"),
        re.MULTILINE,
    ).group(1)
    for path in (es, en):
        text = path.read_text(encoding="utf-8")
        frontmatter = text.split("---", 2)[1]
        assert re.search(rf"^version:\s*{re.escape(version)}$", frontmatter, re.MULTILINE)
        for token in (
            "smoke.yml",
            "test.yml",
            "release.yml",
            "smoke-linux",
            "smoke-windows",
            "smoke-macos",
            "macos-15-intel",
            "fan-in",
            "publish",
            "needs",
            "Trusted Publishing",
            "cancel-in-progress: false",
            "quickstart",
        ):
            assert token.lower() in text.lower(), (path.name, token)

    assert "github-actions-release.md" in (ROOT / "docs/es/README.md").read_text(encoding="utf-8")
    assert "github-actions-release.md" in (ROOT / "docs/en/README.md").read_text(encoding="utf-8")
    assert "smoke-linux" in (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "smoke-linux" in (ROOT / "docs/en/root/CONTRIBUTING.md").read_text(encoding="utf-8")
