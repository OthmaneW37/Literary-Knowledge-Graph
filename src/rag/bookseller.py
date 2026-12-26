"""Bookseller workspace: press-proof tracking, counter recommendations,
printable 'Coup de coeur' table cards, and author-signing interview prep.

All facts (word counts, reading time, dialogue share, verbatim opening quotes)
are computed deterministically from the indexed text. Model-generated pitches
and interview questions go through the standard citation-verified engine.
"""
from __future__ import annotations

import logging
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from storage.local import locked_path, read_json, write_json

from .report import manuscript_stats

_STATS_CACHE_LOCK = threading.Lock()
_STATS_CACHE: dict[tuple[str, str, int, str, str, int], dict[str, Any]] = {}

VALID_STATUSES = {"to_read", "reading", "favorite", "shelved"}
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?…])\s+")
_WORK_ID_RE = re.compile(r"[A-Za-z0-9_-]{1,120}")

PITCH_QUESTION = (
    "Rédige une courte présentation de libraire (3 à 4 phrases vives, sans révéler la fin) "
    "qui donne envie de lire ce livre en mettant en valeur sa situation initiale et son atmosphère."
)

INTERVIEW_QUESTION = (
    "Propose 4 questions précises pour animer une rencontre en librairie avec l’auteur de ce livre, "
    "en appuyant chaque question sur une scène, un personnage ou un thème précis du texte."
)


def default_bookseller_record() -> dict[str, Any]:
    return {
        "status": "shelved",
        "shelf": "",
        "tags": [],
        "bookseller_name": "",
        "note": "",
        "audience": "",
        "selected_quote": None,
        "interview": None,
        "updated_at": "",
        "updated_by": "",
    }


class BooksellerStore:
    """Persists bookseller statuses, table-card copy, and author-event prep."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def _validate_id(self, work_id: str) -> None:
        if not _WORK_ID_RE.fullmatch(work_id):
            raise ValueError("Identifiant de livre invalide.")

    def all_records(self) -> dict[str, dict[str, Any]]:
        raw = read_json(self.path, {})
        if not isinstance(raw, dict):
            return {}
        return {k: {**default_bookseller_record(), **v} for k, v in raw.items() if isinstance(v, dict)}

    def get(self, work_id: str) -> dict[str, Any]:
        self._validate_id(work_id)
        records = self.all_records()
        return records.get(work_id, default_bookseller_record())

    def update(self, work_id: str, patch: dict[str, Any], *, updated_by: str | None = None) -> dict[str, Any]:
        self._validate_id(work_id)
        with locked_path(self.path):
            raw = read_json(self.path, {})
            if not isinstance(raw, dict):
                raw = {}
            current = {**default_bookseller_record(), **(raw.get(work_id) if isinstance(raw.get(work_id), dict) else {})}

            if "status" in patch and patch["status"] is not None:
                status = str(patch["status"]).strip()
                if status not in VALID_STATUSES:
                    raise ValueError(f"Statut libraire inconnu : {status}")
                current["status"] = status

            if "shelf" in patch and patch["shelf"] is not None:
                current["shelf"] = str(patch["shelf"]).strip()[:80]

            if "tags" in patch and patch["tags"] is not None:
                tags = [str(t).strip()[:40] for t in patch["tags"] if str(t).strip()]
                current["tags"] = list(dict.fromkeys(tags))[:8]

            if "bookseller_name" in patch and patch["bookseller_name"] is not None:
                current["bookseller_name"] = str(patch["bookseller_name"]).strip()[:80]

            if "note" in patch and patch["note"] is not None:
                current["note"] = str(patch["note"]).strip()[:1200]

            if "audience" in patch and patch["audience"] is not None:
                current["audience"] = str(patch["audience"]).strip()[:200]

            if "selected_quote" in patch:
                quote = patch["selected_quote"]
                if quote is None:
                    current["selected_quote"] = None
                elif isinstance(quote, dict) and str(quote.get("text", "")).strip():
                    current["selected_quote"] = {
                        "chunk_id": str(quote.get("chunk_id", ""))[:120],
                        "text": str(quote.get("text", "")).strip()[:600],
                        "chapter": quote.get("chapter", 1),
                    }

            if "interview" in patch and patch["interview"] is not None:
                current["interview"] = patch["interview"]

            current["updated_at"] = datetime.now(timezone.utc).isoformat()
            if updated_by and updated_by != "local":
                current["updated_by"] = str(updated_by).strip()[:80]
            raw[work_id] = current
            write_json(self.path, raw)
            return current


def extract_opening_quotes(passages: list, limit: int = 5) -> list[dict[str, Any]]:
    """Extract clean, spoiler-free verbatim quotes from the opening chapters (ch. 1-2)."""
    if not passages:
        return []
    chapters = sorted({int(p.chapter) for p in passages if str(p.chapter).isdigit()})
    max_early = chapters[min(1, len(chapters) - 1)] if chapters else None
    early_passages = [
        p for p in passages
        if max_early is None or (str(p.chapter).isdigit() and int(p.chapter) <= max_early)
    ][:18]
    if not early_passages:
        early_passages = passages[:10]

    candidates: list[tuple[float, dict[str, Any]]] = []
    seen_texts: set[str] = set()

    for idx, passage in enumerate(early_passages):
        cleaned = re.sub(r"\s+", " ", passage.text).strip()
        sentences = [s.strip() for s in _SENTENCE_SPLIT.split(cleaned) if s.strip()]
        # Try single sentences and 2-sentence pairs in the ideal 85..260 char window for a table card.
        windows = list(sentences)
        for i in range(len(sentences) - 1):
            windows.append(f"{sentences[i]} {sentences[i + 1]}")

        for candidate in windows:
            length = len(candidate)
            if length < 80 or length > 265:
                continue
            # Skip chapter headings, pure ALL-CAPS lines, or Gutenberg boilerplate.
            if candidate.isupper() or re.search(r"gutenberg|project|copyright|transcriber|edition", candidate, re.I):
                continue
            if not re.match(r"^[A-ZÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸ«“\"—]", candidate):
                continue
            norm = candidate.casefold()
            if norm in seen_texts:
                continue
            seen_texts.add(norm)
            # Prefer sentences near the very opening with balanced literary length (~165 chars)
            score = 100.0 - abs(165 - length) * 0.35 - idx * 2.5
            if "«" in candidate or "“" in candidate or "—" in candidate:
                score += 4.0
            candidates.append((
                score,
                {
                    "chunk_id": passage.chunk_id,
                    "chapter": passage.chapter,
                    "text": candidate,
                },
            ))

    candidates.sort(key=lambda item: -item[0])
    selected: list[dict[str, Any]] = []
    used_chunks: set[str] = set()
    for _, item in candidates:
        if item["chunk_id"] in used_chunks and len(candidates) > limit:
            continue
        selected.append(item)
        used_chunks.add(item["chunk_id"])
        if len(selected) >= limit:
            break
    return selected


def early_chapter_cap(chapters: list[int]) -> int | None:
    """Spoiler-safe cap for counter recommendations: first third of chapters (at least 1 chapter, at most 4)."""
    if not chapters:
        return None
    count = max(1, min(4, len(chapters) // 3))
    return chapters[min(len(chapters) - 1, count - 1)]


def work_quick_stats(
    assistant,
    work_id: str,
    project_root: Path,
    passages: list | None = None,
) -> dict[str, Any]:
    if passages is None:
        passages = [p for p in assistant.index.passages if p.work_id == work_id]
    clean = project_root / "data/processed" / f"{work_id}.clean.txt"
    try:
        clean_mtime_ns = clean.stat().st_mtime_ns if clean.is_file() else -1
    except OSError:
        clean_mtime_ns = -1
    first_id = str(passages[0].chunk_id) if passages else ""
    last_id = str(passages[-1].chunk_id) if passages else ""
    cache_key = (str(project_root.resolve()), work_id, len(passages), first_id, last_id, clean_mtime_ns)
    with _STATS_CACHE_LOCK:
        cached = _STATS_CACHE.get(cache_key)
        if cached is not None:
            return dict(cached)

    work = assistant.index.works[work_id]
    try:
        full_text = clean.read_text(encoding="utf-8") if clean_mtime_ns >= 0 else None
    except OSError:
        full_text = None
    stats = manuscript_stats(passages, full_text, work.language)
    with _STATS_CACHE_LOCK:
        if len(_STATS_CACHE) >= 256:
            _STATS_CACHE.clear()
        _STATS_CACHE[cache_key] = dict(stats)
    return stats


def recommend_books_for_customer(
    assistant,
    project_root: Path,
    store: BooksellerStore,
    records_by_id: dict[str, dict[str, Any]],
    eligible_work_ids: list[str],
    query: str,
    *,
    max_reading_minutes: int | None = None,
    only_favorites: bool = False,
    spoiler_safe: bool = True,
    limit_books: int = 4,
) -> list[dict[str, Any]]:
    """Rank books across the entire bookstore shelf in <1s without per-book LLM calls."""
    all_meta = store.all_records()
    stop_words = {"les", "des", "une", "dans", "pour", "avec", "sur", "sans", "plus", "très", "tres", "qui", "que", "est", "son", "ses", "aux", "par", "roman", "livre", "récit", "recit", "histoire"}
    query_tokens = {
        t.casefold()
        for t in re.findall(r"[^\W_]{3,}", query)
        if t.casefold() not in stop_words
    }

    eligible_set = set(eligible_work_ids)
    passages_by_work: dict[str, list[Any]] = {wid: [] for wid in eligible_work_ids}
    for passage in assistant.index.passages:
        if passage.work_id in eligible_set:
            passages_by_work[passage.work_id].append(passage)

    # 1. Pre-filter eligible works by bookseller status and reading duration.
    filtered_works: list[tuple[str, Any, dict[str, Any], dict[str, Any], int | None]] = []
    for work_id in eligible_work_ids:
        work = assistant.index.works.get(work_id)
        if not work:
            continue
        meta = all_meta.get(work_id, default_bookseller_record())
        if only_favorites and meta.get("status") != "favorite":
            continue
        passages_for_work = passages_by_work.get(work_id, [])
        stats = work_quick_stats(assistant, work_id, project_root, passages=passages_for_work)
        if max_reading_minutes is not None and stats["reading_minutes"] > max_reading_minutes:
            continue
        chapters = sorted({int(p.chapter) for p in passages_for_work if str(p.chapter).isdigit()})
        cap = early_chapter_cap(chapters) if spoiler_safe else None
        filtered_works.append((work_id, work, meta, stats, cap))

    if not filtered_works:
        return []

    filtered_ids = [item[0] for item in filtered_works]
    caps_by_id = {item[0]: item[4] for item in filtered_works}
    hr = assistant.hybrid_retriever
    lexical = getattr(hr, "lexical", None)
    semantic = getattr(hr, "semantic", None)

    # 2. Single batch multilingual vector lookup across all filtered books (1 embedding call total).
    semantic_by_work: dict[str, list[Any]] = {wid: [] for wid in filtered_ids}
    if semantic is not None:
        try:
            pool_size = max(1, len(assistant.index.passages))
            sem_hits = semantic.retrieve(query, work_ids=filtered_ids, top_k=pool_size)
            for p in sem_hits:
                wid = p.work_id
                if wid not in semantic_by_work or len(semantic_by_work[wid]) >= 3:
                    continue
                cap = caps_by_id[wid]
                if cap is None or (str(p.chapter).isdigit() and int(p.chapter) <= cap):
                    semantic_by_work[wid].append(p)
        except Exception as exc:  # Keyword search still answers the customer.
            logging.getLogger(__name__).warning("Counter search by meaning unavailable: %s", exc)

    candidates: list[dict[str, Any]] = []
    for work_id, work, meta, stats, cap in filtered_works:
        record = records_by_id.get(work_id, {})

        # Curation & bibliographic overlap (French tags, notes, shelf, subjects, title, author)
        curation_blob = " ".join([
            work.title,
            work.author,
            meta.get("shelf", ""),
            " ".join(meta.get("tags", [])),
            meta.get("note", ""),
            meta.get("audience", ""),
            " ".join(record.get("subjects", []) or []),
        ]).casefold()
        overlap = sum(1 for tok in query_tokens if tok in curation_blob)

        lex_hits: list[Any] = []
        if lexical is not None:
            lex_hits = lexical.retrieve(query, work_ids=[work_id], top_k=3, max_chapter=cap)
        elif semantic is None and hasattr(hr, "retrieve"):
            # Lightweight test doubles without separate lexical/semantic components
            lex_hits = hr.retrieve(query, work_ids=[work_id], top_k=2, max_chapter=cap).passages

        sem_hits_work = semantic_by_work.get(work_id) or []

        # Merge best passages (preferring semantic cross-lingual hits + lexical hits)
        merged: list[Any] = []
        seen_chunks: set[str] = set()
        for p in [*sem_hits_work, *lex_hits]:
            if p.chunk_id not in seen_chunks:
                merged.append(p)
                seen_chunks.add(p.chunk_id)

        if not merged and overlap > 0:
            # Curated tags/notes matched directly even if text is in another language without embeddings
            early = [
                p for p in passages_by_work.get(work_id, [])
                if cap is None or (str(p.chapter).isdigit() and int(p.chapter) <= cap)
            ]
            merged = early[:2]

        if not merged:
            continue

        best_sem = max((float(getattr(p, "score", 0.0) or 0.0) for p in sem_hits_work), default=0.0)
        best_lex = max((float(getattr(p, "score", 0.0) or 0.0) for p in lex_hits), default=0.0)
        norm_lex = min(1.0, best_lex / 12.0) if best_lex > 1.0 else best_lex

        # Require meaningful relevance so unrelated books are not forced into results
        if best_sem < 0.28 and norm_lex < 0.15 and overlap == 0:
            continue

        score = best_sem * 0.65 + norm_lex * 0.45 + overlap * 0.12
        if meta.get("status") == "favorite":
            score += 0.04

        candidates.append({
            "work_id": work_id,
            "title": work.title,
            "author": work.author,
            "language": work.language,
            "cover_url": record.get("cover_url", ""),
            "subjects": (record.get("subjects") or [])[:5],
            "score": round(score, 4),
            "spoiler_cap": cap,
            "stats": {
                "words": stats["words"],
                "reading_minutes": stats["reading_minutes"],
                "chapters": stats["chapters"],
                "dialogue_share": stats["dialogue_share"],
                "sentence_words": stats["sentence_words"],
            },
            "bookseller": meta,
            "passages": merged[:2],
        })

    candidates.sort(key=lambda item: -item["score"])
    return candidates[:limit_books]
