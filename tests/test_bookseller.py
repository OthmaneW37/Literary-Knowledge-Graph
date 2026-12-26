from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import api as api_module
from rag.bookseller import (
    BooksellerStore,
    early_chapter_cap,
    extract_opening_quotes,
    recommend_books_for_customer,
)
from rag.models import Answer, Passage


def test_bookseller_store_persists_status_tags_and_quote(tmp_path: Path):
    store = BooksellerStore(tmp_path / "bookseller.json")
    assert store.get("metamorphosis")["status"] == "shelved"

    updated = store.update(
        "metamorphosis",
        {
            "status": "favorite",
            "shelf": "Littérature étrangère",
            "tags": ["Huis clos", "Court", "Huis clos"],
            "bookseller_name": "Librairie du Passage",
            "note": "Un choc dès la première ligne.",
            "selected_quote": {"chunk_id": "m_01", "text": "One morning, when Gregor Samsa woke...", "chapter": 1},
        },
    )
    assert updated["status"] == "favorite"
    assert updated["tags"] == ["Huis clos", "Court"]
    assert store.get("metamorphosis")["selected_quote"]["chunk_id"] == "m_01"

    with pytest.raises(ValueError):
        store.update("metamorphosis", {"status": "invalid_status"})


def test_extract_opening_quotes_stays_in_opening_chapters_and_skips_boilerplate():
    passages = [
        Passage("b", "Roman", 1, "c1", "PROJECT GUTENBERG EBOOK HEADER.\n\nPar un matin brumeux de novembre, Julien poussa la porte de la vieille librairie du quai et sentit aussitôt l’odeur d’encre fraîche.", score=1.0),
        Passage("b", "Roman", 2, "c2", "Personne ne l’attendait plus derrière le comptoir en chêne, sinon un chat endormi sur une pile d’épreuves non massicotées.", score=0.9),
        Passage("b", "Roman", 9, "c9", "À la toute fin du roman, le secret du testament fut enfin révélé devant toute la ville assemblée.", score=1.0),
    ]
    quotes = extract_opening_quotes(passages, limit=5)
    assert len(quotes) >= 2
    assert all(int(q["chapter"]) <= 2 for q in quotes)
    assert all("GUTENBERG" not in q["text"].upper() for q in quotes)
    assert all("testament" not in q["text"] for q in quotes)


def test_early_chapter_cap_protects_endings():
    assert early_chapter_cap([1, 2, 3]) == 1
    assert early_chapter_cap([1, 2, 3, 4, 5, 6]) == 2
    assert early_chapter_cap([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]) == 4
    assert early_chapter_cap([]) is None


def test_counter_recommendation_filters_by_duration_and_favorites(tmp_path: Path):
    store = BooksellerStore(tmp_path / "bookseller.json")
    store.update("short_book", {"status": "favorite", "tags": ["huis clos"]})
    store.update("long_book", {"status": "shelved"})

    p_short = Passage("short_book", "Court Récit", 1, "s1", "Un huis clos étouffant dans une chambre fermée.", score=0.85, author="Auteur A")
    p_long = Passage("long_book", "Grande Fresque", 1, "l1", " ".join(["mot"] * 40000), score=0.90, author="Auteur B")

    works = {
        "short_book": SimpleNamespace(title="Court Récit", author="Auteur A", language="fr"),
        "long_book": SimpleNamespace(title="Grande Fresque", author="Auteur B", language="fr"),
    }

    class FakeRetriever:
        def retrieve(self, query, work_ids=None, top_k=2, max_chapter=None):
            wid = work_ids[0]
            return SimpleNamespace(passages=[p_short] if wid == "short_book" else [p_long])

    assistant = SimpleNamespace(
        index=SimpleNamespace(works=works, passages=[p_short, p_long]),
        hybrid_retriever=FakeRetriever(),
    )

    # Filter <= 60 min excludes the 40,000-word book (~160 min), and spoiler_safe caps chapters
    p_short_ch3 = Passage("short_book", "Court Récit", 3, "s3", "Fin secrète au chapitre 3.", score=0.99, author="Auteur A")
    assistant.index.passages.append(p_short_ch3)
    short_only = recommend_books_for_customer(
        assistant,
        tmp_path,
        store,
        {},
        ["short_book", "long_book"],
        "huis clos chambre",
        max_reading_minutes=60,
        spoiler_safe=True,
    )
    assert [item["work_id"] for item in short_only] == ["short_book"]
    assert all(int(p.chapter) <= short_only[0]["spoiler_cap"] for p in short_only[0]["passages"])

    # Favorites filter retains only favorite books
    fav_only = recommend_books_for_customer(
        assistant,
        tmp_path,
        store,
        {},
        ["short_book", "long_book"],
        "roman",
        only_favorites=True,
    )
    assert [item["work_id"] for item in fav_only] == ["short_book"]


def test_bookseller_api_endpoints(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AUTH_ENABLED", "false")
    (tmp_path / "data/library").mkdir(parents=True)
    (tmp_path / "data/processed").mkdir(parents=True)
    monkeypatch.setattr(api_module, "PROJECT_ROOT", tmp_path)

    p1 = Passage(
        "demo",
        "Le Livre du Quai",
        1,
        "demo_ch01_p001",
        "Chaque matin d’octobre, Claire ouvrait les volets verts de la librairie avant le passage du premier tramway.",
        score=0.92,
        author="J. Martin",
    )
    fake_work = SimpleNamespace(title="Le Livre du Quai", author="J. Martin", language="fr")
    fake_assistant = SimpleNamespace(
        model="test-local",
        index=SimpleNamespace(works={"demo": fake_work}, passages=[p1], stats=lambda: {"demo": 1}),
        hybrid_retriever=SimpleNamespace(
            retrieve=lambda q, work_ids=None, top_k=2, max_chapter=None: SimpleNamespace(passages=[p1])
        ),
        answer=lambda q, work_ids=None, top_k=4, max_chapter=None, mode="Ask": Answer(
            text="1. Pourquoi ouvrir le récit sur le tramway du matin [demo_ch01_p001] ?",
            citations=[p1],
            used_model=True,
        ),
    )
    monkeypatch.setattr(api_module, "get_assistant", lambda: fake_assistant)

    client = TestClient(api_module.api)

    res = client.get("/api/books/demo/bookseller")
    assert res.status_code == 200
    body = res.json()
    assert body["title"] == "Le Livre du Quai"
    assert len(body["opening_quotes"]) == 1

    put_res = client.put(
        "/api/books/demo/bookseller",
        json={"status": "favorite", "shelf": "Rentrée littéraire", "bookseller_name": "Claire", "note": "Magnifique incipit."},
    )
    assert put_res.status_code == 200
    assert put_res.json()["record"]["status"] == "favorite"

    rec_res = client.post(
        "/api/bookshop/recommend",
        json={"query": "librairie matin tramway", "max_reading_minutes": 120, "only_favorites": True, "spoiler_safe": True, "use_model": False},
    )
    assert rec_res.status_code == 200
    assert rec_res.json()["recommendations"][0]["work_id"] == "demo"

    iv_res = client.post("/api/books/demo/bookseller/interview")
    assert iv_res.status_code == 200
    assert "tramway" in iv_res.json()["record"]["interview"]["content"]


def test_audit_hardening_cors_patch_prompt_and_concurrent_writes(tmp_path: Path):
    import threading
    from rag.bookseller import work_quick_stats
    from rag.prompts import EVIDENCE_CHECK_PROMPT_VERSION, EVIDENCE_CHECK_SYSTEM

    # 1. Grounding audit prompt is loaded from versioned YAML, not fallback.
    assert EVIDENCE_CHECK_PROMPT_VERSION == "evidence_check_v1"
    assert "supported=true" in EVIDENCE_CHECK_SYSTEM

    # 2. CORS preflight authorizes PATCH for admin user management.
    client = TestClient(api_module.api)
    preflight = client.options(
        "/api/admin/users/alice",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
        },
    )
    assert preflight.status_code == 200
    assert "PATCH" in preflight.headers.get("access-control-allow-methods", "")

    # 3. Concurrent updates to BooksellerStore do not lose writes.
    store = BooksellerStore(tmp_path / "concurrent_bookseller.json")
    errors: list[Exception] = []

    def writer(i: int) -> None:
        try:
            store.update(f"book_{i}", {"status": "favorite", "shelf": f"Rayon {i}"})
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    records = store.all_records()
    assert len(records) == 16
    assert all(records[f"book_{i}"]["shelf"] == f"Rayon {i}" for i in range(16))

    # 4. work_quick_stats caches and invalidates when passage count changes.
    p1 = Passage("w1", "Roman", 1, "c1", "Un texte court avec dix mots simples ici maintenant.", score=1.0)
    fake = SimpleNamespace(
        index=SimpleNamespace(works={"w1": SimpleNamespace(language="fr")}, passages=[p1]),
    )
    first = work_quick_stats(fake, "w1", tmp_path)
    second = work_quick_stats(fake, "w1", tmp_path)
    assert first == second and first["passages"] == 1
    fake.index.passages.append(Passage("w1", "Roman", 2, "c2", "Second passage du livre.", score=1.0))
    third = work_quick_stats(fake, "w1", tmp_path)
    assert third["passages"] == 2


def test_bookseller_team_shares_favorites_while_respecting_private_acl(tmp_path: Path, monkeypatch):
    import json
    from security import auth as auth_module

    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET", "test-secret-key-which-is-long-enough-123")
    monkeypatch.delenv("AUTH_OPEN_REGISTRATION", raising=False)
    auth_module._failures.clear()
    (tmp_path / "data/library").mkdir(parents=True)
    (tmp_path / "data/processed").mkdir(parents=True)
    (tmp_path / "data/library/access_policy.json").write_text(
        json.dumps({"books": {"embargo_sp": {"visibility": "private", "owner": "alice", "users": []}}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(api_module, "PROJECT_ROOT", tmp_path)

    p_shared = Passage("shared_book", "Roman Partagé", 1, "s_1", "Une librairie lumineuse au bord du fleuve.", score=0.9, author="A. Auteur")
    p_private = Passage("embargo_sp", "SP Confidentiel", 1, "e_1", "Un manuscrit encore sous embargo éditeur.", score=0.9, author="B. Auteur")
    works = {
        "shared_book": SimpleNamespace(title="Roman Partagé", author="A. Auteur", language="fr"),
        "embargo_sp": SimpleNamespace(title="SP Confidentiel", author="B. Auteur", language="fr"),
    }
    fake_assistant = SimpleNamespace(
        model="test-local",
        index=SimpleNamespace(works=works, passages=[p_shared, p_private], stats=lambda: {"shared_book": 1, "embargo_sp": 1}),
        hybrid_retriever=SimpleNamespace(
            retrieve=lambda q, work_ids=None, top_k=2, max_chapter=None: SimpleNamespace(
                passages=[p_shared] if (work_ids and work_ids[0] == "shared_book") else [p_private]
            )
        ),
    )
    monkeypatch.setattr(api_module, "get_assistant", lambda: fake_assistant)

    client = TestClient(api_module.api)
    pwd = "sufficiently-long-password"
    assert client.post("/api/auth/register", json={"username": "alice", "password": pwd}).status_code == 200
    alice_headers = {"Authorization": f"Bearer {client.post('/api/auth/login', json={'username': 'alice', 'password': pwd}).json()['access_token']}"}
    assert client.post("/api/admin/users", headers=alice_headers, json={"username": "bob", "password": pwd}).status_code == 200
    bob_headers = {"Authorization": f"Bearer {client.post('/api/auth/login', json={'username': 'bob', 'password': pwd}).json()['access_token']}"}

    # Alice marks the shared book as favorite and writes a shelf note.
    put_res = client.put(
        "/api/books/shared_book/bookseller",
        headers=alice_headers,
        json={"status": "favorite", "shelf": "Rentrée littéraire", "note": "Un bijou de rentrée."},
    )
    assert put_res.status_code == 200
    assert put_res.json()["record"]["updated_by"] == "alice"

    # Bob immediately sees Alice's team favorite and shelf note at the counter.
    bob_dossier = client.get("/api/books/shared_book/bookseller", headers=bob_headers)
    assert bob_dossier.status_code == 200
    assert bob_dossier.json()["record"]["status"] == "favorite"
    assert bob_dossier.json()["record"]["shelf"] == "Rentrée littéraire"
    assert bob_dossier.json()["record"]["updated_by"] == "alice"

    bob_rec = client.post(
        "/api/bookshop/recommend",
        headers=bob_headers,
        json={"query": "librairie fleuve", "only_favorites": True, "spoiler_safe": True, "use_model": False},
    )
    assert bob_rec.status_code == 200
    assert [r["work_id"] for r in bob_rec.json()["recommendations"]] == ["shared_book"]

    # Private embargoed SP remains inaccessible to Bob.
    assert client.get("/api/books/embargo_sp/bookseller", headers=bob_headers).status_code == 403
    auth_module._failures.clear()


def test_counter_synthesis_enforces_spoiler_cap(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AUTH_ENABLED", "false")
    (tmp_path / "data/library").mkdir(parents=True)
    (tmp_path / "data/processed").mkdir(parents=True)
    monkeypatch.setattr(api_module, "PROJECT_ROOT", tmp_path)

    passages = [
        Passage("short_novella", "Court Récit", ch, f"sn_{ch}", f"Chapitre {ch} dans une maison fermée.", score=0.9, author="A")
        for ch in (1, 2, 3)
    ] + [
        Passage("longer_novel", "Long Roman", ch, f"ln_{ch}", f"Chapitre {ch} dans une maison fermée.", score=0.85, author="B")
        for ch in range(1, 10)
    ]
    works = {
        "short_novella": SimpleNamespace(title="Court Récit", author="A", language="fr"),
        "longer_novel": SimpleNamespace(title="Long Roman", author="B", language="fr"),
    }
    captured_caps: list[int | None] = []

    def fake_answer(q, work_ids=None, top_k=4, max_chapter=None, mode="Ask"):
        captured_caps.append(max_chapter)
        return Answer(text="Conseil comparatif [sn_1].", citations=[passages[0]], used_model=True)

    fake_assistant = SimpleNamespace(
        model="test-local",
        index=SimpleNamespace(works=works, passages=passages, stats=lambda: {"short_novella": 3, "longer_novel": 9}),
        hybrid_retriever=SimpleNamespace(
            retrieve=lambda q, work_ids=None, top_k=2, max_chapter=None: SimpleNamespace(
                passages=[p for p in passages if p.work_id == work_ids[0] and (max_chapter is None or p.chapter <= max_chapter)][:top_k]
            )
        ),
        answer=fake_answer,
    )
    monkeypatch.setattr(api_module, "get_assistant", lambda: fake_assistant)

    client = TestClient(api_module.api)
    res_safe = client.post(
        "/api/bookshop/recommend",
        json={"query": "maison fermée", "spoiler_safe": True, "use_model": True},
    )
    assert res_safe.status_code == 200
    assert captured_caps[-1] == 1
    assert res_safe.json()["synthesis"]["spoiler_cap"] == 1

    res_full = client.post(
        "/api/bookshop/recommend",
        json={"query": "maison fermée", "spoiler_safe": False, "use_model": True},
    )
    assert res_full.status_code == 200
    assert captured_caps[-1] is None
    assert res_full.json()["synthesis"]["spoiler_cap"] is None


def test_report_and_annotation_concurrent_writes(tmp_path: Path):
    import threading
    from mcp_server.annotations import AnnotationService
    from rag.report import SECTIONS, ReportStore

    report_store = ReportStore(tmp_path / "reports")
    errors: list[Exception] = []

    def write_section(key: str) -> None:
        try:
            report_store.save_section("work1", key, {"title": key, "content": f"Contenu {key}"})
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=write_section, args=(k,)) for k in SECTIONS]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert set(report_store.load("work1")["sections"]) == set(SECTIONS)

    annotations = AnnotationService(tmp_path, secret="test-secret-for-concurrency-123456")
    prepared = [
        annotations.prepare("alice", "work1", 1, f"Note marginale {i}", [f"c_{i}"])
        for i in range(12)
    ]

    def write_note(item: dict) -> None:
        try:
            annotations.save("alice", item["work_id"], item["chapter"], item["text"], item["evidence_ids"], item["approval_token"])
        except Exception as exc:
            errors.append(exc)

    note_threads = [threading.Thread(target=write_note, args=(item,)) for item in prepared]
    for t in note_threads:
        t.start()
    for t in note_threads:
        t.join()
    assert not errors
    assert len(annotations.list("alice", "work1")) == 12


def test_a_failed_search_by_meaning_is_logged_and_the_counter_still_answers(tmp_path: Path, caplog):
    passage = Passage("b", "Court Récit", 1, "s1", "Un huis clos dans une chambre fermée.", author="A", score=8.0)

    def broken(*args, **kwargs):
        raise RuntimeError("embedding model stopped")
    assistant = SimpleNamespace(
        index=SimpleNamespace(works={"b": SimpleNamespace(title="Court Récit", author="A", language="fr")}, passages=[passage]),
        hybrid_retriever=SimpleNamespace(semantic=SimpleNamespace(retrieve=broken),
                                         lexical=SimpleNamespace(retrieve=lambda *args, **kwargs: [passage])))
    found = recommend_books_for_customer(assistant, tmp_path, BooksellerStore(tmp_path / "bookseller.json"), {}, ["b"], "huis clos")
    assert [item["work_id"] for item in found] == ["b"]
    assert "embedding model stopped" in caplog.text
