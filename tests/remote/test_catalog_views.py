"""Catalog and views units — version gating, request contract, projection."""

from __future__ import annotations

from arqux.remote.catalog import (
    API_VERSION,
    IPC_VERSION,
    MATRIX_REQUIRED,
    READ,
    effective_operations,
    valid_request,
)
from arqux.remote.views import SCHEMAS, remote_error, remote_work, trace_of, validator


def test_version_constants():
    assert IPC_VERSION == 1
    assert API_VERSION == "v1"
    assert MATRIX_REQUIRED == "M1"
    assert set(READ) == {"context", "task"}


def test_effective_operations_is_intersection():
    assert effective_operations(["context.read", "work.task.read", "work.task.claim"]) == frozenset(
        {"context.read", "work.task.read"}
    )
    assert effective_operations(["work.handoff.offer"]) == frozenset()
    assert effective_operations(None) == frozenset()
    # Write capabilities are never admitted even if granted.
    assert "work.task.claim" not in effective_operations(["work.task.claim"])


def test_valid_request_accepts_only_the_protocol():
    assert valid_request({"op": "describe"})
    assert valid_request({"op": "context"})
    assert valid_request({"op": "bind", "space": "E1", "project": "P1", "agent": "A"})
    assert valid_request({"op": "task", "cycle": "C", "blueprint": "B", "task": "T"})
    for bad in (
        {"op": "invoke"},
        {"op": "context", "path": "/tmp"},
        {"op": "bind", "space": "E1", "project": "P1"},  # missing agent
        {"op": "bind", "space": "E1", "project": "P1", "agent": "A", "token": "x"},
        {"op": "task", "cycle": "C\ninjection", "blueprint": "B", "task": "T"},
        {"op": "describe", "extra": 1},
        "context",
        {},
    ):
        assert not valid_request(bad), bad


def test_response_schemas_are_closed():
    for model, schema in SCHEMAS.items():
        assert schema["additionalProperties"] is False, model
        assert schema["required"], model


def test_validator_rejects_out_of_contract():
    good = {"revision": 1, "focus": "F", "decisions": [], "rules": [], "skills": [], "policy": "P"}
    assert validator("Context").is_valid(good)
    assert not validator("Context").is_valid({**good, "raw": "x"})
    assert not validator("Context").is_valid({**good, "revision": "1"})
    assert not validator("Task").is_valid(
        {"cycle": "C", "blueprint": "B", "task": "T", "revision": 0, "state": "hacked",
         "owner": None, "offer": None, "evidence": None}
    )


def test_remote_error_and_work_shape():
    err = remote_error("ACCESS_DENIED", "T1")
    assert err.profile == "OUT-ERROR"
    assert err.fields["code"] == "ACCESS_DENIED" and err.fields["trace"] == "T1"
    assert "trace" not in remote_error("X").fields
    work = remote_work(server="A", space="E1", project="P1", view="context", payload={})
    assert work.fields["source"] == "remote" and work.fields["partial"] is True


def test_trace_of_filters_identifiers():
    assert trace_of("T123") == "T123"
    assert trace_of("bad trace") is None
    assert trace_of(123) is None
