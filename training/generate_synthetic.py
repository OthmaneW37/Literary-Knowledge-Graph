"""Build a reranker training set from books, with questions written by a model.

For each sampled passage, a model writes one question that this passage
answers (in French or in the book's language: readers often ask in French
about an English text). Hard negatives are the passages BM25 ranks highest
for that question in the same book, minus the passage itself and its
neighbours, which may share the answer.

The books used here must stay apart from the evaluation corpus: the
benchmark then measures what the trained reranker learned, not what it saw.

    python training/generate_synthetic.py --books 1342:en,14155:fr --per-book 60 \
        --output data/training/synthetic.jsonl

A publisher can run the same script on its own processed manuscripts
(--processed-dir with *.chunks.json and a manifest) to adapt the reranker to
its catalogue; the model then runs on the API or the local Ollama model.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import httpx  # noqa: E402

from ingestion.chunk_text import build_chunks_for_work  # noqa: E402
from ingestion.clean_text import clean_text  # noqa: E402
from rag.local_index import LocalLiteraryIndex  # noqa: E402

PROMPT = """Tu prépares des données pour entraîner un moteur de recherche littéraire.
Pour chaque passage ci-dessous, écris UNE question de lecteur à laquelle ce passage répond précisément.
Règles :
- La question porte sur un fait, un personnage, un lieu, une action ou un détail présent dans le passage.
- Elle doit être compréhensible sans voir le passage (nomme les personnages), et ne pas recopier une phrase du passage : reformule.
- Pas de question sur le style, le chapitre ou le livre en général.
- IMPORTANT : rédige TOUTES les questions en {language}, quelle que soit la langue du passage.
Réponds en JSON : {{"items": [{{"id": "<id>", "question": "<question>"}}]}}

{passages}"""

SCHEMA = {"type": "object", "properties": {"items": {"type": "array", "items": {
    "type": "object", "properties": {"id": {"type": "string"}, "question": {"type": "string"}},
    "required": ["id", "question"]}}}, "required": ["items"]}


def download_books(specs: list[str], processed_dir: Path, manifest_path: Path) -> None:
    """Fetch Gutenberg plain texts, clean and chunk them like app imports."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    known = {row["work_id"] for row in manifest}
    for spec in specs:
        book_id, _, language = spec.partition(":")
        work_id = f"gutenberg_{book_id}"
        if work_id in known and (processed_dir / f"{work_id}.chunks.json").exists():
            continue
        for attempt in range(4):
            response = httpx.get(f"https://www.gutenberg.org/ebooks/{book_id}.txt.utf-8",
                                 follow_redirects=True, timeout=60)
            if response.status_code < 500:
                break
            time.sleep(10 * (attempt + 1))  # Gutenberg mirrors time out now and then
        response.raise_for_status()
        text = response.text
        title = re.search(r"(?m)^Title:\s*(.+)$", text)
        author = re.search(r"(?m)^Author:\s*(.+)$", text)
        clean_path = processed_dir / f"{work_id}.clean.txt"
        clean_path.write_text(clean_text(text), encoding="utf-8")
        build_chunks_for_work(work_id, clean_path, processed_dir / f"{work_id}.chunks.json",
                              chunk_size=240, overlap=40)
        manifest = [row for row in manifest if row["work_id"] != work_id] + [{
            "work_id": work_id, "title": title.group(1).strip() if title else work_id,
            "author": author.group(1).strip() if author else "", "language": language or "en"}]
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Livre prêt : {work_id} ({manifest[-1]['title']})", flush=True)


def make_provider(backend: str, model: str):
    from llm.api_provider import ApiProvider, ApiSettings
    if backend == "api":
        settings = ApiSettings.from_env()
        if settings is None:
            raise SystemExit("LLM_API_KEY manquant (fichier .env).")
        if model:
            settings = ApiSettings(settings.base_url, settings.api_key, model, settings.timeout_seconds,
                                   settings.reasoning_effort, settings.reasoning_reserve, max_retries=8)
        return ApiProvider(settings), settings.model
    from llm import OllamaProvider
    return OllamaProvider(), model or "qwen3.5:9b"


def neighbours(passage, index: LocalLiteraryIndex) -> set[str]:
    return {p.chunk_id for p in index.get_neighbors(passage.chunk_id, radius=1)} | {passage.chunk_id}


def hard_negatives(question: str, passage, index: LocalLiteraryIndex, count: int) -> list:
    excluded = neighbours(passage, index)
    ranked = index.search(question, work_ids=[passage.work_id], top_k=count + 6)
    return [p for p in ranked if p.chunk_id not in excluded][:count]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--books", default="", help="Identifiants Gutenberg et langue : 1342:en,14155:fr")
    parser.add_argument("--processed-dir", type=Path, default=ROOT / "data/training/processed")
    parser.add_argument("--manifest", type=Path, default=ROOT / "data/training/manifest.json")
    parser.add_argument("--output", type=Path, default=ROOT / "data/training/synthetic.jsonl")
    parser.add_argument("--per-book", type=int, default=60)
    parser.add_argument("--batch", type=int, default=5)
    parser.add_argument("--negatives", type=int, default=3)
    parser.add_argument("--french-share", type=float, default=0.5,
                        help="Part des questions en français sur les livres en langue étrangère")
    parser.add_argument("--only-works", default="", help="Limiter à ces work_id (séparés par des virgules)")
    parser.add_argument("--backend", choices=["api", "local"], default="api")
    parser.add_argument("--model", default="")
    parser.add_argument("--seed", type=int, default=37)
    args = parser.parse_args()

    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    if args.books:
        download_books([s for s in args.books.split(",") if s], args.processed_dir, args.manifest)
    index = LocalLiteraryIndex(args.manifest, args.processed_dir)
    provider, model = make_provider(args.backend, args.model)
    rng = random.Random(args.seed)

    done = set()
    if args.output.exists():
        done = {json.loads(line)["source_ids"][0] for line in args.output.read_text(encoding="utf-8").splitlines() if line.strip()}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    only = {w for w in args.only_works.split(",") if w}

    for work_id, work in index.works.items():
        if only and work_id not in only:
            continue
        candidates = [p for p in index.passages if p.work_id == work_id and len(p.text.split()) >= 120]
        sample = rng.sample(candidates, min(args.per_book, len(candidates)))
        todo = [p for p in sample if p.chunk_id not in done]
        print(f"{work.title}: {len(todo)} passages à traiter ({len(sample) - len(todo)} déjà faits)", flush=True)
        for start in range(0, len(todo), args.batch):
            batch = todo[start:start + args.batch]
            # One language per batch: models follow a single clear rule better.
            french = work.language == "fr" or rng.random() < args.french_share
            label = "FRANÇAIS" if french else {"en": "ENGLISH", "de": "DEUTSCH"}.get(work.language, work.language)
            languages = {p.chunk_id: "fr" if french else work.language for p in batch}
            blocks = [f"[id={p.chunk_id}] [livre : {work.title}]\n{p.text}" for p in batch]
            prompt = PROMPT.format(language=label, passages="\n\n".join(blocks))
            if not french:
                prompt += f"\n\nWrite every question in {label}. Do not write them in French."
            items = None
            for attempt in range(3):
                try:
                    response = provider.chat(model=model, messages=[{"role": "user", "content": prompt}],
                                             format=SCHEMA, options={"temperature": 0.3, "num_predict": 900})
                    items = json.loads(response["message"]["content"]).get("items", [])
                    break
                except Exception as exc:  # a failed batch should not stop the run
                    print(f"  essai {attempt + 1} échoué : {exc}", flush=True)
                    time.sleep(20 * (attempt + 1))
            if items is None:
                continue
            by_id = {p.chunk_id: p for p in batch}
            rows = []
            for item in items:
                passage = by_id.get(str(item.get("id", "")).strip())
                question = str(item.get("question", "")).strip()
                if passage is None or len(question) < 12:
                    continue
                negatives = hard_negatives(question, passage, index, args.negatives)
                if not negatives:
                    continue
                rows.append({"question": question, "positive": passage.text,
                             "hard_negatives": [n.text for n in negatives],
                             "work_id": passage.work_id, "group_id": passage.work_id,
                             "source_ids": [passage.chunk_id] + [n.chunk_id for n in negatives],
                             "question_language": languages[passage.chunk_id],
                             "generated_by": model, "reviewed_by": None})
            with args.output.open("a", encoding="utf-8") as handle:
                handle.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
            print(f"  +{len(rows)} exemples", flush=True)


if __name__ == "__main__":
    main()
