"""BLP-006 (Heimdall audit) — a progress note must live inside a section.

``blueprint.update(note=...)`` appended the line at the very end of the body,
past the last ``<!-- /BLP:N -->`` closer. A human reading the markdown sees it;
a section-aware reader — which is how the blueprint is parsed — never does.

The note belongs to §14 (tasks), falling back to §17.
"""

from __future__ import annotations

from arqux.handlers.blueprint.manage import _append_progress_note

BODY = (
    "<!-- BLP:14 -->\n## §14: Tareas\n\n- [x] **T-1.1:** algo\n<!-- /BLP:14 -->\n\n"
    "<!-- BLP:17 -->\n## §17: Salida\n\nnada\n<!-- /BLP:17 -->\n"
)


def test_note_lands_inside_section_14() -> None:
    out = _append_progress_note(BODY, "> [ts] mi nota")

    note_at = out.index("mi nota")
    closer_14 = out.index("<!-- /BLP:14 -->")
    assert note_at < closer_14, "the note must be inside §14, before its closer"


def test_note_is_not_left_after_the_last_closer() -> None:
    """The exact defect: content past the final closer is invisible to parsers."""
    out = _append_progress_note(BODY, "> [ts] mi nota")
    last_closer = out.rindex("<!-- /BLP:17 -->")
    assert out.index("mi nota") < last_closer


def test_falls_back_to_17_when_14_missing() -> None:
    body = "<!-- BLP:17 -->\n## §17\n\nnada\n<!-- /BLP:17 -->\n"
    out = _append_progress_note(body, "> [ts] nota")

    assert out.index("nota") < out.index("<!-- /BLP:17 -->")


def test_note_survives_a_reparse_as_section_content() -> None:
    """The decisive check: a section reader must see it."""
    from arqux.handlers.blueprint.manage import _section

    out = _append_progress_note(BODY, "> [ts] nota_visible")
    assert "nota_visible" in _section(out, 14)


def test_body_without_sections_still_appends() -> None:
    """Last resort must not lose the note, but it is the only case that appends."""
    out = _append_progress_note("texto plano", "> nota")
    assert "> nota" in out
