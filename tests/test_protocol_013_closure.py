"""BLP-013 closure: executable commands and session ambiguity."""

from __future__ import annotations

from pathlib import Path

from arqux.handlers import REGISTRY
from arqux.handlers import session_lifecycle as sl
from arqux.handlers.governance import protocol_handler

ROOT = Path(__file__).resolve().parent.parent


def test_every_suggested_command_names_a_registered_handler() -> None:
    views = [
        ("cycle", "CYCLE-20", None),
        ("task", "T-001", "CYCLE-20"),
        ("session", "SES037", None),
        ("loop", "higiene_memoria", None),
    ]
    for domain, ident, cycle in views:
        out = protocol_handler(
            domain=domain, id=ident, cycle=cycle, path=str(ROOT)
        )
        commands = out.fields.get("commands") or {}
        assert commands, domain
        for command in commands.values():
            handler = command.split("(", 1)[0].strip()
            assert handler in REGISTRY, (domain, command)


def test_two_open_sessions_report_ambiguity_with_exit(monkeypatch, tmp_path) -> None:
    fake = [
        {"session_id": "SES001", "agent": "a", "project": "p", "scope": "", "state": "open"},
        {"session_id": "SES002", "agent": "b", "project": "p", "scope": "", "state": "open"},
    ]
    monkeypatch.setattr(
        sl, "facade_attr", lambda name, default: (lambda root: fake)
    )

    session, error = sl._read_session(tmp_path, None, None, for_mutation=False)

    assert session is None
    assert error is not None
    assert error["code"] == "SESSION_AMBIGUOUS"
    assert error["alternatives"]
    assert error["missing_step"] == "session_ref"
    assert error["next_command"].startswith("session.status")
