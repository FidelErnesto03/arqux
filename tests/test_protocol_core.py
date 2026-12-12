"""Unit tests for the common protocol layer (BLP-012 T-1.1)."""

from __future__ import annotations

import pytest

from arqux.core.protocol import (
    ENVELOPE_KEYS,
    ManualIndex,
    content_sha256,
    instructive_error,
    protocol_envelope,
    resolve_unique,
    stamp_provenance,
)


def test_envelope_has_every_common_key() -> None:
    envelope = protocol_envelope("cycle")
    assert set(ENVELOPE_KEYS).issubset(envelope)
    assert envelope["domain"] == "cycle"
    assert envelope["steps_done"] == []
    assert envelope["next_legal"] == []
    assert envelope["blocking"] == []
    assert envelope["evidence_pending"] == []


def test_envelope_keeps_domain_payload_at_top_level() -> None:
    envelope = protocol_envelope("cortex", state="read", items=[{"name": "brain"}])
    assert envelope["items"] == [{"name": "brain"}]
    assert envelope["manual_ref"] is None


def test_envelope_requires_a_domain() -> None:
    with pytest.raises(ValueError):
        protocol_envelope("")


def test_instructive_error_carries_the_way_out() -> None:
    out = instructive_error(
        "PROTOCOL_STEP_MISSING",
        "claim needs ready",
        missing_step="ready",
        next_command="blueprint.ready(bp_id='BLP-001')",
        manual_ref="handler.how_to(topic='ciclo_blueprint')",
    )
    assert out.fields["code"] == "PROTOCOL_STEP_MISSING"
    assert out.fields["missing_step"] == "ready"
    assert out.fields["next_command"].startswith("blueprint.ready")
    assert out.fields["manual_ref"].startswith("handler.how_to")


def test_instructive_error_refuses_an_ordering_error_without_exit() -> None:
    with pytest.raises(ValueError):
        instructive_error("PROTOCOL_STEP_MISSING", "no exit", missing_step="ready")


def test_instructive_error_allows_plain_errors() -> None:
    out = instructive_error("NOT_FOUND", "artifact missing")
    assert out.fields["code"] == "NOT_FOUND"
    assert out.fields["next_command"] is None


def test_resolve_unique_is_deterministic(tmp_path) -> None:
    first = tmp_path / "a.cortex"
    second = tmp_path / "b.cortex"
    first.write_text("a", encoding="utf-8")
    second.write_text("b", encoding="utf-8")

    forward = resolve_unique([first, second], kind="brain", ident="brain")
    backward = resolve_unique([second, first], kind="brain", ident="brain")

    assert forward["status"] == "ambiguous"
    assert forward["path"] is None
    assert forward["candidates"] == backward["candidates"]
    assert len(forward["candidates"]) == 2


def test_resolve_unique_single_candidate(tmp_path) -> None:
    only = tmp_path / "only.cortex"
    only.write_text("x", encoding="utf-8")
    result = resolve_unique([only, only], kind="brain", ident="brain")
    assert result["status"] == "ok"
    assert result["path"] == str(only.resolve())


def test_resolve_unique_not_found() -> None:
    result = resolve_unique([], kind="brain", ident="missing")
    assert result["status"] == "not_found"
    assert result["candidates"] == []


def test_content_sha256_is_stable_and_content_bound() -> None:
    assert content_sha256("x") == content_sha256(b"x")
    assert content_sha256("x") != content_sha256("y")


def test_stamp_provenance_has_the_four_fields() -> None:
    provenance = stamp_provenance(
        handler="blueprint.update",
        agent="alfred",
        content="BLP body",
        at="2026-12-12T00:00:00Z",
    )
    assert provenance == {
        "handler": "blueprint.update",
        "agent": "alfred",
        "sha256": content_sha256("BLP body"),
        "at": "2026-12-12T00:00:00Z",
    }


def test_manual_index_serves_the_packaged_corpus() -> None:
    index = ManualIndex()
    topics = {entry["topic"] for entry in index.index()}
    assert "blueprint" in topics
    assert len(topics) == 17
    guide = index.get("CICLO_BLUEPRINT")
    assert guide is not None
    assert guide["manual_ref"] == "handler.how_to(topic='ciclo_blueprint')"
    assert guide["steps"]


def test_manual_index_unknown_topic_does_not_guess() -> None:
    index = ManualIndex()
    assert index.get("dominio_que_no_existe") is None
    assert index.has("dominio_que_no_existe") is False
