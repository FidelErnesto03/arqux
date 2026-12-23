from __future__ import annotations

from arqux.handlers import handler_count
from arqux.handlers.handler import _load_guides, how_to


def test_canonical_guides_es_en_and_lang_filter() -> None:
    guides = _load_guides(include_domains=True)
    names = {g.get("topic") for g in guides}
    assert {"que_es_arqux", "what_is_arqux", "primer_proyecto", "first_project"} <= names

    es = how_to(intent="que es arqux", lang="es")
    es_text = es.to_text()
    assert "CYCLE-01" in es_text
    assert "datos, no autoridad" in es_text.lower()
    assert "quickstart" in es_text.lower()

    en = how_to(intent="what is arqux", lang="en")
    en_text = en.to_text()
    assert "CYCLE-01" in en_text
    assert "data, not authority" in en_text.lower()
    assert "quickstart" in en_text.lower()

    first = how_to(intent="primer proyecto")
    assert "mi-primer-proyecto" in first.to_text()

    assert handler_count() == 145
