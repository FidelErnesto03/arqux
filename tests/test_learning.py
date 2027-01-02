"""Tests for the learning adapter."""

from __future__ import annotations

from pathlib import Path

from arqux.constants import ARQUX_DIR
from arqux.handlers import cortex
from arqux.learning import (
    POLICY_FILENAME,
    _preview_hash,
    _resolve_policy_path,
    _validate_elevation_payload,
)


def test_learning_policy_falls_back_to_packaged_default(tmp_path: Path) -> None:
    project_root = tmp_path / "project"
    gov_dir = project_root / ARQUX_DIR
    gov_dir.mkdir(parents=True)
    (gov_dir / "brain.cortex").write_text("$0\n", encoding="utf-8")

    policy_path = _resolve_policy_path(project_root)

    assert policy_path.name == POLICY_FILENAME
    assert policy_path.exists()
    assert policy_path != project_root / ARQUX_DIR / POLICY_FILENAME


def test_learning_policy_prefers_project_local_file(tmp_path: Path) -> None:
    project_root = tmp_path / "project"
    gov_dir = project_root / ARQUX_DIR
    gov_dir.mkdir(parents=True)
    local_policy = gov_dir / POLICY_FILENAME
    local_policy.write_text("$0\n", encoding="utf-8")

    assert _resolve_policy_path(project_root) == local_policy


def test_learning_preview_hash_is_stable() -> None:
    diff = "--- before\n+++ after\n+session summary"

    assert _preview_hash(diff) == _preview_hash(diff)
    assert _preview_hash(diff) != _preview_hash(diff + "\nchanged")


def test_learning_validation_blocks_empty_or_placeholder_payload() -> None:
    problems = _validate_elevation_payload(
        "SES",
        {"input": "", "output": "", "outcome": "elevated_outcome"},
        '+SES:current{input:"", output:"", outcome:"elevated_outcome", date:""}',
    )

    assert "proposed elevation contains empty fields" in problems
    assert "proposed elevation contains generic or placeholder content" in problems


def test_learn_elevate_handler_passes_confirm_hash(tmp_path: Path, monkeypatch) -> None:
    project_root = tmp_path / "project"
    gov_dir = project_root / ARQUX_DIR
    gov_dir.mkdir(parents=True)
    (gov_dir / "brain.cortex").write_text("$0\n", encoding="utf-8")
    seen = {}

    def fake_elevate_candidate(root, candidate_id, *, dry_run=True, confirm_hash=None):
        seen["root"] = root
        seen["candidate_id"] = candidate_id
        seen["dry_run"] = dry_run
        seen["confirm_hash"] = confirm_hash
        return {
            "mode": "applied",
            "diff": "+approved",
            "candidate": candidate_id,
            "preview_hash": "abc123",
        }

    monkeypatch.setattr("arqux.learning.elevate_candidate", fake_elevate_candidate)

    result = cortex.learn_elevate_handler(
        "cand_001",
        path=str(project_root),
        apply=True,
        confirm_hash="abc123",
    )

    assert "learn.elevate applied" in result.to_text()
    assert seen == {
        "root": project_root,
        "candidate_id": "cand_001",
        "dry_run": False,
        "confirm_hash": "abc123",
    }


def test_learn_validation_rejects_unknown_sigil() -> None:
    problems = _validate_elevation_payload(
        "XYZ",
        {"topic": "test", "content": "some content"},
        "+XYZ:test{topic:test}",
    )
    assert "unexpected elevation target: XYZ" in problems


def test_learn_validation_accepts_valid_ses_to_lng() -> None:
    problems = _validate_elevation_payload(
        "SES",
        {"input": "task", "output": "result", "outcome": "completed"},
        "+SES:current{input:task, output:result, outcome:completed}",
    )
    assert len(problems) == 0


def test_learn_validation_rejects_generic_content() -> None:
    problems = _validate_elevation_payload(
        "KNW",
        {"topic": "elevated_outcome", "content": "[]"},
        '+KNW:test{topic:"elevated_outcome", content:"[]"}',
    )
    assert len(problems) > 0


def test_validation_allows_structural_knw_status_active() -> None:
    problems = _validate_elevation_payload(
        "KNW",
        {"topic": "real topic", "content": "real content", "status": "active"},
        '+KNW:test{topic:"real topic", content:"real content", status:"active"}',
    )
    assert problems == []

    missing_content = _validate_elevation_payload(
        "KNW", {"topic": "real topic", "status": "active"}, "+KNW:test{}"
    )
    assert "KNW elevation requires a non-empty content" in missing_content


def test_planned_entry_never_fabricates_placeholders() -> None:
    from arqux.core.learning import _planned_entry

    class Cand:
        target = "KNW"
        candidate_id = "cand_x"
        source_entries = ["LNG:known"]

    sigil, name, value = _planned_entry(Cand())
    assert (sigil, name) == ("KNW", "cand_x")
    assert value == {}
    problems = _validate_elevation_payload(sigil, value, "+KNW:cand_x{}")
    assert "proposed elevation contains no fields" in problems


def test_aggregate_derives_real_fields_without_placeholders() -> None:
    from pathlib import Path

    from arqux.core.learning.algorithms import detect_candidates
    from arqux.core.learning.document import from_cortex_dict
    from arqux.core.learning.elevation.aggregate import aggregate_value
    from arqux.cortex.reader import cortex_to_dict

    fixture = Path(__file__).parent / "fixtures" / "learning" / "brain.cortex"
    doc = from_cortex_dict(cortex_to_dict(fixture.read_text(encoding="utf-8")))
    candidates = detect_candidates(doc)
    assert candidates
    forbidden = (
        "related_occurrences",
        "consult_this_decision",
        "elevated_lesson",
        "elevated_knowledge",
        "elevated_outcome",
    )
    for candidate in candidates:
        value = aggregate_value(doc, candidate.source_entries, candidate.target)
        serialized = " ".join(str(v) for v in value.values()).casefold()
        for token in forbidden:
            assert token not in serialized, (candidate.target, value)
        if candidate.target == "KNW":
            assert value.get("content")
            assert value.get("status") == "active"
            assert _validate_elevation_payload(
                "KNW", value, f"+KNW:{candidate.candidate_id}{value}"
            ) == []


def test_partition_candidates_suppresses_invalid_with_missing_fields() -> None:
    from arqux.core.learning._scan import _partition_candidates
    from arqux.core.learning.document import from_cortex_dict

    doc = from_cortex_dict({"sections": []})

    class Bad:
        candidate_id = "cand_bad"
        source_entries: list[str] = []
        target = "LNG"
        promotion_score = 1
        reason = ""

    valid, suppressed = _partition_candidates(doc, None, [Bad()])
    assert valid == []
    assert suppressed and suppressed[0]["candidate_id"] == "cand_bad"
    assert "lesson" in suppressed[0]["missing_fields"]
    assert suppressed[0]["validation_errors"]


def test_scan_and_list_candidates_filter_through_same_contract(
    tmp_path, monkeypatch
) -> None:
    from pathlib import Path

    from arqux.core.learning import _scan as scan_mod

    fixtures = Path(__file__).parent / "fixtures" / "learning"
    arqux = tmp_path / ".arqux"
    arqux.mkdir()
    (arqux / "brain.cortex").write_text(
        (fixtures / "brain.cortex").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (arqux / "learn-policies.cortex").write_text(
        (fixtures / "learn-policies.cortex").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    class Bad:
        candidate_id = "cand_bad"
        source_entries: list[str] = []
        target = "LNG"
        promotion_score = 1
        reason = ""

        def to_dict(self):
            return {
                "candidate_id": self.candidate_id,
                "source_entries": self.source_entries,
                "target": self.target,
                "promotion_score": self.promotion_score,
            }

    monkeypatch.setattr(scan_mod, "detect_candidates", lambda doc, index=None, path=None: [Bad()])
    scan = scan_mod.scan_brain(tmp_path, verbose=True)
    assert scan["candidates"] == []
    assert scan["suppressed_candidates"][0]["candidate_id"] == "cand_bad"
    report = scan_mod.list_candidates_report(tmp_path)
    assert isinstance(report, tuple)
    assert report[0] == []
    assert report[1] == scan["suppressed_candidates"]
    assert scan_mod.list_candidates(tmp_path) == []


def test_learn_scan_handler_exposes_suppressed_candidates(tmp_path, monkeypatch) -> None:
    from arqux.handlers import cortex

    project_root = tmp_path / "project"
    (project_root / ".arqux").mkdir(parents=True)
    (project_root / ".arqux" / "brain.cortex").write_text("$0\n", encoding="utf-8")
    monkeypatch.setattr(
        "arqux.learning.scan_brain",
        lambda root, verbose=False: {
            "engine": "available",
            "count": 1,
            "profile": {},
            "entries": [],
        },
    )
    monkeypatch.setattr(
        "arqux.learning.list_candidates_report",
        lambda root: (
            [],
            [
                {
                    "candidate_id": "cand_bad",
                    "target": "LNG",
                    "missing_fields": ["lesson"],
                    "validation_errors": ["LNG elevation requires a non-empty lesson"],
                }
            ],
        ),
    )
    out = cortex.learn_scan_handler(scope="project", path=str(project_root))
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["candidates"] == []
    assert out.fields["suppressed_candidates"][0]["candidate_id"] == "cand_bad"
    assert out.fields["suppressed_count"] == 1


def test_validation_rejects_knw_without_topic() -> None:
    from arqux.core.learning import _validate_elevation_payload

    problems = _validate_elevation_payload(
        "KNW",
        {"content": "real content", "status": "active"},
        '+KNW:test{content:"real content", status:"active"}',
    )
    assert "KNW elevation requires a non-empty topic" in problems


def test_aggregate_uses_decision_when_outcome_is_lifecycle() -> None:
    from arqux.core.learning.document import from_cortex_dict
    from arqux.core.learning.elevation.aggregate import aggregate_value

    doc = from_cortex_dict(
        {
            "sections": [
                {
                    "id": "$4",
                    "entries": [
                        {
                            "sigil": "SES",
                            "name": "a",
                            "attrs": {"outcome": "closed", "decision": "use retries"},
                        },
                        {
                            "sigil": "SES",
                            "name": "b",
                            "attrs": {"outcome": "closed", "decision": "verify hash"},
                        },
                    ],
                }
            ]
        }
    )
    value = aggregate_value(doc, ["SES:a", "SES:b"], "LNG")
    assert "use retries" in value["lesson"]
    assert "verify hash" in value["lesson"]


def test_elevation_write_reverts_new_codec_errors(tmp_path) -> None:
    from arqux.core.learning._elevate import _apply_patch_governed
    from arqux.core.state._crud import cortex_error_diagnostics
    from arqux.handlers.workspace import init_workspace
    from arqux.permissions import ROLE_GOVERNOR, PermissionContext

    ws = tmp_path / "ws"
    ws.mkdir()
    init_workspace(
        path=str(ws),
        ctx=PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR),
    )
    meta = ws / ".arqux" / "meta-brain.cortex"
    before = meta.read_text(encoding="utf-8")
    invalid = _apply_patch_governed(
        meta, "$3", "KNW", "bad_knw", {"content": "x", "status": "active"}
    )
    assert "error" in invalid
    assert any("KNW:bad_knw" in d and "topic" in d for d in invalid["diagnostics"])
    assert meta.read_text(encoding="utf-8") == before

    ok = _apply_patch_governed(
        meta, "$3", "KNW", "good_knw",
        {"topic": "real topic", "content": "x", "status": "active"},
    )
    assert ok.get("ok") is True
    assert cortex_error_diagnostics(meta) == []
