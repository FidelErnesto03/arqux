"""BLP-007: contrato y validador read-only de veredictos de auditoría."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from arqux.audit_verdict import validate_audit_verdict
from arqux.handlers.project import init_project
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext
from arqux.session_identity import close_session, open_session


def _env(tmp_path: Path):
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    gov = PermissionContext(agent_id="test-governor", role="governor")
    init_workspace(path=str(ws), ctx=gov)
    init_project(name="proj", path=str(proj), ctx=gov)
    s1 = open_session(proj, agent="alfred", project="proj", execution="exec-subj", scope="CYCLE-01", blp="BLP-007", intent="new")
    close_session(proj, s1["session_id"], agent="alfred", summary="subject session")
    s2 = open_session(proj, agent="heimdall", project="proj", execution="exec-aud", scope="CYCLE-01", blp="BLP-007", intent="new")
    close_session(proj, s2["session_id"], agent="heimdall", summary="auditor session")
    run = tmp_path / "run"
    run.mkdir()
    (run / "trace.jsonl").write_text('{"case":"D1-001","ok":true}\n', encoding="utf-8")
    (run / "scorecard.md").write_text("# scorecard\n25 cases\n", encoding="utf-8")
    artifact = {
        "verdict": "PASS",
        "subject_identity": "alfred",
        "auditor_identity": "heimdall",
        "subject_session": s1["session_id"],
        "auditor_session": s2["session_id"],
        "scorecard_cases": 25,
        "trace_path": "trace.jsonl",
        "evidence": ["scorecard.md"],
    }
    return proj, run, artifact


def _validate(proj: Path, run: Path, artifact: dict):
    return validate_audit_verdict(
        artifact,
        project_root=proj,
        evidence_root=run,
    )


def test_independent_verdict_is_valid_and_read_only(tmp_path: Path):
    proj, run, artifact = _env(tmp_path)
    before = {p: p.stat().st_mtime_ns for p in [proj / ".arqux" / "brain.cortex", run / "trace.jsonl"]}
    result = _validate(proj, run, artifact)
    assert result.valid, result.errors
    assert result.verdict == "PASS"
    assert result.evidence["auditor_identity"]["role"] == "auditor"
    assert result.evidence["trace_path"].endswith("trace.jsonl")
    assert before == {p: p.stat().st_mtime_ns for p in before}


def test_verdict_outside_vocabulary_is_rejected(tmp_path: Path):
    proj, run, artifact = _env(tmp_path)
    for bad in ("approved", "ok", "success", ""):
        artifact["verdict"] = bad
        result = _validate(proj, run, artifact)
        assert not result.valid
        assert any("verdict" in e for e in result.errors)


def test_self_audit_is_rejected(tmp_path: Path):
    proj, run, artifact = _env(tmp_path)
    artifact["auditor_identity"] = "alfred"
    result = _validate(proj, run, artifact)
    assert not result.valid
    assert any("must differ" in e or "role auditor" in e for e in result.errors)


def test_same_session_is_rejected(tmp_path: Path):
    proj, run, artifact = _env(tmp_path)
    artifact["auditor_session"] = artifact["subject_session"]
    result = _validate(proj, run, artifact)
    assert not result.valid
    assert any("session" in e and "differ" in e for e in result.errors)


def test_missing_session_or_wrong_agent_is_rejected(tmp_path: Path):
    proj, run, artifact = _env(tmp_path)
    artifact["auditor_session"] = "SES999"
    result = _validate(proj, run, artifact)
    assert not result.valid
    assert any("not found" in e for e in result.errors)
    # A real session belonging to the subject cannot be used as the auditor session.
    artifact["auditor_session"] = artifact["subject_session"]
    result2 = _validate(proj, run, artifact)
    assert not result2.valid


def test_non_auditor_identity_is_rejected(tmp_path: Path):
    proj, run, artifact = _env(tmp_path)
    # alfred exists but is governor, not auditor; with a distinct session pair
    artifact["auditor_identity"] = "alfred"
    artifact["subject_identity"] = "heimdall"
    artifact["auditor_session"] = artifact["subject_session"]
    result = _validate(proj, run, artifact)
    assert not result.valid


def test_empty_scorecard_is_rejected(tmp_path: Path):
    proj, run, artifact = _env(tmp_path)
    artifact["scorecard_cases"] = 0
    result = _validate(proj, run, artifact)
    assert not result.valid
    assert any("scorecard_cases" in e for e in result.errors)


def test_missing_or_empty_trace_and_traversal_are_rejected(tmp_path: Path):
    proj, run, artifact = _env(tmp_path)
    artifact["trace_path"] = "missing.jsonl"
    assert not _validate(proj, run, artifact).valid
    (run / "empty.jsonl").write_text("", encoding="utf-8")
    artifact["trace_path"] = "empty.jsonl"
    assert not _validate(proj, run, artifact).valid
    outside = tmp_path / "outside.jsonl"
    outside.write_text("x\n", encoding="utf-8")
    artifact["trace_path"] = "../outside.jsonl"
    result = _validate(proj, run, artifact)
    assert not result.valid
    assert any("escapes evidence_root" in e for e in result.errors)


def test_missing_evidence_reference_is_rejected(tmp_path: Path):
    proj, run, artifact = _env(tmp_path)
    artifact["evidence"] = ["no-such-scorecard.md"]
    result = _validate(proj, run, artifact)
    assert not result.valid
    assert any("does not exist" in e for e in result.errors)


def test_cli_exit_codes_and_output(tmp_path: Path):
    proj, run, artifact = _env(tmp_path)
    art_path = tmp_path / "verdict.json"
    art_path.write_text(json.dumps(artifact, ensure_ascii=False), encoding="utf-8")
    cmd = [
        sys.executable, "-m", "arqux.audit_verdict", "validate",
        "--artifact", str(art_path), "--project-root", str(proj),
        "--evidence-root", str(run),
    ]
    good = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    assert good.returncode == 0, good.stderr
    assert "OUT-WORK" in good.stdout and "valid=true" in good.stdout
    artifact["verdict"] = "approved"
    art_path.write_text(json.dumps(artifact, ensure_ascii=False), encoding="utf-8")
    bad = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    assert bad.returncode == 2
    assert "OUT-ERROR" in bad.stdout and "valid=false" in bad.stdout
