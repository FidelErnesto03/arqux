"""Single source for domain transitions (BLP-013 T-1.1)."""

from __future__ import annotations

from arqux.core.protocol_states import NEXT_LEGAL, next_legal


def test_tables_cover_the_four_domains() -> None:
    assert set(NEXT_LEGAL) == {"cycle", "task", "session", "loop"}


def test_terminal_states_have_no_next_step() -> None:
    assert next_legal("task", "done") == []
    assert next_legal("task", "cancelled") == []
    assert next_legal("loop", "done") == []


def test_transitions_are_declared_once() -> None:
    assert next_legal("cycle", "active") == ["close"]
    assert next_legal("task", "open") == ["claim"]
    assert next_legal("session", "closed") == ["resume"]
    assert next_legal("loop", "active") == ["advance", "deactivate", "complete"]
    assert next_legal("no-domain", "x") == []
