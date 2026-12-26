"""Chapter numbers of French books: a reading limit must never let a later scene through."""
import json
import re

from catalog import LibraryImporter
from catalog.wikisource_layout import compose, parse
from rag.local_index import LocalLiteraryIndex

WORK = "wikisource_fr_test"


def scene(name: str, count: int = 120) -> str:
    return " ".join(f"{name}{i} marche vers la ville." for i in range(count))


def numbering(markdown: str) -> list[tuple[int, str]]:
    return [(int(n), name) for n, name in re.findall(r"(?m)^# Chapitre (\d+) — (.*)$", markdown)]


def test_a_whole_text_page_is_dropped_and_chapters_keep_their_own_number():
    one, two, three = scene("alpha"), scene("beta"), scene("gamma")
    markdown = compose([("Texte entier", f"{one}\n\n{two}\n\n{three}"), ("Chapitre 1", one), ("Chapitre 2", two), ("Chapitre 3", three)])
    assert numbering(markdown) == [(1, "Chapitre 1"), (2, "Chapitre 2"), (3, "Chapitre 3")]
    assert markdown.count("gamma7 marche") == 1


def test_a_repeating_page_is_dropped_whatever_its_name():
    one, two = scene("alpha"), scene("beta")
    assert "Édition Lévy" not in compose([("Édition Lévy", f"{one}\n\n{two}"), ("I", one), ("II", two)])


def test_the_only_page_holding_the_text_is_kept():
    assert "alpha7" in compose([("Texte entier", scene("alpha")), ("Table", "Chapitre I, page 3.")])


def test_volumes_that_restart_their_numbering_are_counted_through_the_work():
    names = ["Tome I/Chapitre 1", "Tome I/Chapitre 2", "Tome II/Chapitre 1", "Tome II/Chapitre 2"]
    markdown = compose([(name, scene(f"mot{i}x")) for i, name in enumerate(names)])
    assert numbering(markdown) == list(enumerate(names, 1))


def test_a_preface_does_not_shift_the_first_chapter():
    markdown = compose([("Préface", scene("avant")), ("Chapitre 1", scene("alpha")), ("Chapitre 2", scene("beta"))])
    assert [number for number, _ in numbering(markdown)] == [1, 2]


def test_composing_again_changes_nothing():
    markdown = compose([("Texte entier", scene("alpha") + scene("beta")), ("I", scene("alpha")), ("II", scene("beta"))])
    assert compose(parse(markdown)) == markdown


def old_import(data):
    """A book as earlier versions stored it: the whole text is chapter 1 and every number is shifted."""
    chapters = [scene("alpha"), scene("beta"), scene("gamma")]
    pages = [("Texte entier", "\n\n".join(chapters)), *((f"Chapitre {i}", text) for i, text in enumerate(chapters, 1))]
    raw = "\n\n".join(f"# Chapitre {i} — {name}\n\n{text}" for i, (name, text) in enumerate(pages, 1))
    library = LibraryImporter(data)
    (data / "annotations").mkdir(parents=True, exist_ok=True)
    (data / "annotations/work_manifest.json").write_text("[]", encoding="utf-8")
    library.install_wikisource(WORK, {"title": "Essai", "author": "A", "text": raw, "language": "fr", "source_url": ""})
    records = library.records()
    for record in records:
        record.pop("layout_version", None)
    library._write_records(records)
    return library, raw


def test_an_already_imported_book_is_repaired_once_without_network(tmp_path):
    data = tmp_path / "data"
    library, raw = old_import(data)
    progress = data / "library/reading_progress.json"
    progress.write_text(json.dumps({WORK: 3, "other": 9}), encoding="utf-8")
    graph = data / f"library/graphs/{WORK}.json"
    graph.parent.mkdir(parents=True, exist_ok=True)
    graph.write_text("{}", encoding="utf-8")

    assert library.repair_wikisource() == [WORK]

    index = LocalLiteraryIndex(data / "annotations/work_manifest.json", data / "processed")
    assert not any("gamma" in p.text for p in index.passages if int(p.chapter) < 3)
    assert {int(p.chapter) for p in index.passages} == {1, 2, 3}
    assert next((data / "raw").glob("*.bak")).read_bytes().decode("utf-8") == raw
    # The reader had finished "Chapitre 2", then stored as number 3.
    assert json.loads(progress.read_text(encoding="utf-8")) == {WORK: 2, "other": 9}
    assert not graph.exists() and graph.with_name(graph.name + ".bak").exists()

    before = {path: path.stat().st_mtime_ns for path in data.rglob("*") if path.is_file()}
    assert library.repair_wikisource() == []
    assert before == {path: path.stat().st_mtime_ns for path in data.rglob("*") if path.is_file()}


def test_the_reindex_button_repairs_the_same_way(tmp_path):
    library, _ = old_import(tmp_path / "data")
    library.reindex(WORK)
    chunks = json.loads((tmp_path / f"data/processed/{WORK}.chunks.json").read_text(encoding="utf-8"))
    assert {int(chunk["chapter"]) for chunk in chunks} == {1, 2, 3}
    assert library.repair_wikisource() == []
