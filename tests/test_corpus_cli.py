"""Corpus query CLI tests (REQ-011 / issue 2026-11-22-req-011).

cortex.corpus.query/list get a CLI route; the diagram commands
(render-diagram, setup-plantuml) already exist and are asserted present.
"""

from __future__ import annotations

from click.testing import CliRunner

from arqux.cli import cmd_corpus, main


def test_corpus_query_and_list(tmp_path) -> None:
    (tmp_path / "alpha" / ".arqux").mkdir(parents=True)
    (tmp_path / "alpha" / ".arqux" / "brain.cortex").write_text(
        "$0\n", encoding="utf-8"
    )
    (tmp_path / "beta" / ".arqux").mkdir(parents=True)
    (tmp_path / "beta" / ".arqux" / "timelog.cortex").write_text(
        "$0\n", encoding="utf-8"
    )

    listed = CliRunner().invoke(cmd_corpus, ["--path", str(tmp_path), "list"])
    assert listed.exit_code == 0, listed.output
    assert "brain.cortex" in listed.output
    assert "timelog.cortex" in listed.output

    queried = CliRunner().invoke(
        cmd_corpus, ["--path", str(tmp_path), "query", "alpha"]
    )
    assert queried.exit_code == 0, queried.output
    assert "brain.cortex" in queried.output
    assert "timelog.cortex" not in queried.output


def test_diagram_commands_registered() -> None:
    """render-diagram and setup-plantuml stay exposed (REQ-011 acceptance)."""
    assert "render-diagram" in main.commands
    assert "setup-plantuml" in main.commands


def test_help_groups_by_intent() -> None:
    """arqux --help groups commands by intent (REQ-017)."""
    result = CliRunner().invoke(main, ["--help"])
    assert result.exit_code == 0
    for section in ("Bootstrap & status", "Read / audit",
                    "Governed writes", "Autonomy"):
        assert section in result.output
    # Every command appears exactly once (grouped, not duplicated).
    assert result.output.count("loop-watch") == 1
