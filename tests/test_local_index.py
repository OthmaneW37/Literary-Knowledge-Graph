import json

import pytest

from rag.local_index import LocalLiteraryIndex, tokenize


def make_index(tmp_path):
    annotations = tmp_path / "annotations"
    processed = tmp_path / "processed"
    annotations.mkdir()
    processed.mkdir()
    manifest = [
        {"work_id": "trial", "title": "The Trial", "author": "Kafka", "language": "en"},
        {"work_id": "meta", "title": "Metamorphosis", "author": "Kafka", "language": "en"},
    ]
    (annotations / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (processed / "trial.chunks.json").write_text(
        json.dumps([{"work_id": "trial", "chapter": 1, "chunk_id": "trial_1", "text": "Josef K. was arrested one morning by two warders."}]),
        encoding="utf-8",
    )
    (processed / "meta.chunks.json").write_text(
        json.dumps([{"work_id": "meta", "chapter": 1, "chunk_id": "meta_1", "text": "Gregor Samsa woke transformed into a vermin."}]),
        encoding="utf-8",
    )
    return LocalLiteraryIndex(annotations / "manifest.json", processed)


def make_monte_cristo_index(tmp_path, apostrophe="'"):
    annotations = tmp_path / "annotations"
    processed = tmp_path / "processed"
    annotations.mkdir()
    processed.mkdir()
    (annotations / "manifest.json").write_text(json.dumps([
        {"work_id": "monte", "title": "Le Comte de Monte-Cristo", "author": "Dumas", "language": "fr"},
    ]), encoding="utf-8")
    texts = [
        "Les gendarmes conduisirent Dantès au château d'If, où il fut jeté dans un cachot.",
        "Mercédès attendait des nouvelles de son fiancé dans le village des Catalans.",
    ]
    (processed / "monte.chunks.json").write_text(json.dumps([
        {"work_id": "monte", "chapter": n, "chunk_id": f"monte_{n}", "text": text.replace("'", apostrophe)}
        for n, text in enumerate(texts, start=1)
    ]), encoding="utf-8")
    return LocalLiteraryIndex(annotations / "manifest.json", processed)


def test_tokenize_normalizes_accents() -> None:
    assert "pere" in tokenize("Le père de Grégoire")
    assert "gregoire" in tokenize("Le père de Grégoire")
    assert tokenize("arrests arrested") == ["arrest", "arrest"]


@pytest.mark.parametrize("text, expected", [
    ("château d'If", ["chateau", "if"]),
    ("château d’If", ["chateau", "if"]),
    ("l'abbé Faria", ["abbe", "faria"]),
    ("d'Edmond", ["edmond"]),
    ("qu’Edmond", ["edmond"]),
    ("c'est d'un", []),
    # An apostrophe that belongs to the word is not an elision.
    ("aujourd'hui", ["aujourd'hui"]),
    ("aujourd’hui", ["aujourd'hui"]),
    ("O'Brien", ["o'brien"]),
    ("Gregor's", ["gregor"]),
])
def test_tokenize_separates_french_elisions(text, expected) -> None:
    assert tokenize(text) == expected


@pytest.mark.parametrize("passage_apostrophe", ["'", "’"])
@pytest.mark.parametrize("query", [
    "château d'If", "château d’If",
    "Que se passe-t-il au château d'If ?", "Que se passe-t-il au château d’If ?",
])
def test_lexical_search_finds_an_elided_name(tmp_path, query, passage_apostrophe) -> None:
    index = make_monte_cristo_index(tmp_path, passage_apostrophe)
    assert index.search(query)[0].chunk_id == "monte_1"
    # The name alone must match too, not only the ordinary word before it.
    assert [p.chunk_id for p in index.search("If")] == ["monte_1"]


def test_search_finds_and_filters_work(tmp_path) -> None:
    index = make_index(tmp_path)
    assert index.search("Josef arrested")[0].chunk_id == "trial_1"
    assert index.search("Gregor", work_ids=["trial"]) == []
    assert index.search("Who arrests Josef?")[0].chunk_id == "trial_1"
    assert index.get_neighbors("trial_1") == []
