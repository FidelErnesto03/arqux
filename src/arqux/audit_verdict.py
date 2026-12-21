"""Audit verdict contract and read-only validator (BLP-007).

A verdict is only a valid independent audit verdict when the declared auditor
is a real auditor identity, the auditor and subject sessions exist and differ,
the scorecard has cases, and the trace/evidence resolve inside the declared
evidence root. The validator never writes governance files.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .constants import ARQUX_DIR, IDENTITIES_DIR, is_name_component
from .identity_resolver import _extract_idn_name
from .permissions import role_for_identity
from .session_identity import list_sessions
from .state import find_workspace_root

ALLOWED_VERDICTS: frozenset[str] = frozenset(
    {"PASS", "FAIL", "NO-CONCLUSIVO", "INVALIDO"}
)


@dataclass
class AuditVerdictValidation:
    """Structured result of an audit-verdict validation."""

    valid: bool
    verdict: str
    errors: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _normalize_project_root(project_root: str | Path) -> Path:
    p = Path(project_root).expanduser().resolve()
    if p.name == ARQUX_DIR:
        p = p.parent
    return p


def _identity_file(project_root: Path, name: str) -> Path | None:
    if not name or not is_name_component(name.casefold()):
        return None
    key = name.casefold()
    candidates = [
        project_root / ARQUX_DIR / "identities" / f"{key}.cortex",
    ]
    ws_arqux = find_workspace_root(start=project_root)
    if ws_arqux is not None:
        candidates.append(ws_arqux / "identities" / f"{key}.cortex")
    candidates.append(IDENTITIES_DIR / f"{key}.cortex")
    for path in candidates:
        if path.is_file():
            return path
    return None


def _resolve_identity(project_root: Path, name: str) -> tuple[dict[str, Any] | None, str | None]:
    path = _identity_file(project_root, name)
    if path is None:
        return None, f"identity {name!r} not found in project/workspace/package identities"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"identity {name!r} unreadable: {exc}"
    canonical = _extract_idn_name(text) or name
    role = role_for_identity(canonical) or role_for_identity(name)
    return {
        "name": name,
        "canonical": canonical,
        "role": role,
        "path": str(path),
    }, None


def _resolve_inside(root: Path, raw: str | Path) -> Path | None:
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = root / candidate
    try:
        resolved = candidate.expanduser().resolve()
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        return None
    return resolved


def validate_audit_verdict(
    artifact: Mapping[str, Any],
    *,
    project_root: str | Path,
    subject_identity: str | None = None,
    auditor_identity: str | None = None,
    subject_session: str | None = None,
    auditor_session: str | None = None,
    scorecard_cases: int | None = None,
    trace_path: str | Path | None = None,
    evidence_root: str | Path | None = None,
) -> AuditVerdictValidation:
    """Validate an audit verdict against project sessions and identities.

    Parameters may be supplied as function arguments or as keys of *artifact*.
    The validation is read-only and deterministic.
    """
    if not isinstance(artifact, Mapping):
        return AuditVerdictValidation(False, "", ["artifact must be a JSON object"])

    errors: list[str] = []
    root = _normalize_project_root(project_root)
    if not (root / ARQUX_DIR / "brain.cortex").is_file():
        errors.append(f"project_root has no governed brain: {root}")

    verdict = str(artifact.get("verdict") or artifact.get("veredicto") or "").strip().upper()
    if verdict not in ALLOWED_VERDICTS:
        errors.append(
            f"verdict {verdict!r} invalid; allowed: {sorted(ALLOWED_VERDICTS)}"
        )

    subj_name = str(subject_identity or artifact.get("subject_identity") or "").strip()
    aud_name = str(auditor_identity or artifact.get("auditor_identity") or "").strip()
    subj_ses = str(subject_session or artifact.get("subject_session") or "").strip()
    aud_ses = str(auditor_session or artifact.get("auditor_session") or "").strip()

    if not subj_name:
        errors.append("subject_identity is required")
    if not aud_name:
        errors.append("auditor_identity is required")
    if subj_name and aud_name and subj_name.casefold() == aud_name.casefold():
        errors.append("subject_identity and auditor_identity must differ")

    subj_identity: dict[str, Any] | None = None
    aud_identity: dict[str, Any] | None = None
    if subj_name:
        subj_identity, err = _resolve_identity(root, subj_name)
        if err:
            errors.append(err)
    if aud_name:
        aud_identity, err = _resolve_identity(root, aud_name)
        if err:
            errors.append(err)
        elif aud_identity and aud_identity.get("role") != "auditor":
            errors.append(
                f"auditor identity {aud_name!r} does not resolve to role auditor "
                f"(got {aud_identity.get('role')!r})"
            )
    if (
        subj_identity
        and aud_identity
        and str(subj_identity["canonical"]).casefold()
        == str(aud_identity["canonical"]).casefold()
    ):
        errors.append("subject and auditor resolve to the same canonical identity")

    sessions = {}
    try:
        sessions = {s["session_id"]: s for s in list_sessions(root)}
    except Exception as exc:  # noqa: BLE001
        errors.append(f"cannot read project sessions: {exc}")

    if not subj_ses:
        errors.append("subject_session is required")
    if not aud_ses:
        errors.append("auditor_session is required")
    if subj_ses and aud_ses and subj_ses == aud_ses:
        errors.append("subject_session and auditor_session must differ")

    for label, sid, ident in (
        ("subject_session", subj_ses, subj_identity),
        ("auditor_session", aud_ses, aud_identity),
    ):
        if not sid:
            continue
        session = sessions.get(sid)
        if session is None:
            errors.append(f"{label} {sid!r} not found in project sessions")
            continue
        if ident:
            session_agent = str(session.get("agent") or "").casefold()
            names = {
                str(ident.get("name") or "").casefold(),
                str(ident.get("canonical") or "").casefold(),
            }
            if session_agent and session_agent not in names:
                errors.append(
                    f"{label} {sid!r} belongs to agent {session.get('agent')!r}, "
                    f"not {ident.get('name')!r}"
                )

    raw_cases = scorecard_cases
    if raw_cases is None:
        raw_cases = artifact.get("scorecard_cases")
    if raw_cases is None and isinstance(artifact.get("scorecard"), list):
        raw_cases = len(artifact["scorecard"])
    if raw_cases is None:
        errors.append("scorecard_cases is required")
    else:
        try:
            cases = int(raw_cases)
            if isinstance(raw_cases, bool) or cases <= 0:
                raise ValueError
        except (TypeError, ValueError):
            errors.append(f"scorecard_cases must be a positive integer (got {raw_cases!r})")

    evidence_root_path = (
        Path(evidence_root).expanduser().resolve()
        if evidence_root is not None
        else root
    )
    if not evidence_root_path.is_dir():
        errors.append(f"evidence_root is not a directory: {evidence_root_path}")

    raw_trace = trace_path if trace_path is not None else artifact.get("trace_path")
    resolved_trace: Path | None = None
    if not raw_trace:
        errors.append("trace_path is required")
    elif evidence_root_path.is_dir():
        resolved_trace = _resolve_inside(evidence_root_path, raw_trace)
        if resolved_trace is None:
            errors.append(f"trace_path escapes evidence_root: {raw_trace!r}")
        elif not resolved_trace.is_file():
            errors.append(f"trace_path does not exist: {raw_trace!r}")
        elif resolved_trace.stat().st_size <= 0:
            errors.append(f"trace_path is empty: {raw_trace!r}")

    evidence_files: list[str] = []
    raw_evidence = artifact.get("evidence")
    if raw_evidence is not None:
        if not isinstance(raw_evidence, list) or not raw_evidence:
            errors.append("evidence must be a non-empty list when provided")
        else:
            for raw_ref in raw_evidence:
                if not isinstance(raw_ref, str) or not raw_ref.strip():
                    errors.append(f"invalid evidence reference: {raw_ref!r}")
                    continue
                ref = _resolve_inside(evidence_root_path, raw_ref)
                if ref is None:
                    errors.append(f"evidence reference escapes evidence_root: {raw_ref!r}")
                elif not ref.is_file():
                    errors.append(f"evidence reference does not exist: {raw_ref!r}")
                else:
                    evidence_files.append(str(ref))

    evidence_summary: dict[str, Any] = {
        "project_root": str(root),
        "verdict": verdict,
        "subject_identity": subj_identity,
        "auditor_identity": aud_identity,
        "subject_session": subj_ses,
        "auditor_session": aud_ses,
        "scorecard_cases": raw_cases,
        "trace_path": str(resolved_trace) if resolved_trace else None,
        "evidence_files": evidence_files,
    }
    return AuditVerdictValidation(
        valid=not errors,
        verdict=verdict,
        errors=errors,
        evidence=evidence_summary,
    )


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "validate":
        args = args[1:]
    parser = argparse.ArgumentParser(
        prog="arqux.audit_verdict",
        description="Validate an independent audit verdict (read-only).",
    )
    parser.add_argument("--artifact", required=True, help="Path to verdict JSON")
    parser.add_argument("--project-root", "--path", dest="project_root", default=".")
    parser.add_argument("--subject-identity")
    parser.add_argument("--auditor-identity")
    parser.add_argument("--subject-session")
    parser.add_argument("--auditor-session")
    parser.add_argument("--scorecard-cases", type=int)
    parser.add_argument("--trace-path")
    parser.add_argument("--evidence-root")
    ns = parser.parse_args(args)
    try:
        artifact = json.loads(Path(ns.artifact).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"OUT-ERROR valid=false errors=[artifact unreadable: {exc}]")
        return 2

    result = validate_audit_verdict(
        artifact,
        project_root=ns.project_root,
        subject_identity=ns.subject_identity,
        auditor_identity=ns.auditor_identity,
        subject_session=ns.subject_session,
        auditor_session=ns.auditor_session,
        scorecard_cases=ns.scorecard_cases,
        trace_path=ns.trace_path,
        evidence_root=ns.evidence_root,
    )
    if result.valid:
        print(
            f"OUT-WORK valid=true verdict={result.verdict} "
            f"subject={result.evidence['subject_identity']['name']} "
            f"auditor={result.evidence['auditor_identity']['name']}"
        )
        return 0
    print(
        "OUT-ERROR valid=false verdict="
        + (result.verdict or "-")
        + " errors=["
        + "; ".join(result.errors)
        + "]"
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

__all__ = ["ALLOWED_VERDICTS", "AuditVerdictValidation", "main", "validate_audit_verdict"]
