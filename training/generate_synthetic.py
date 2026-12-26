"""Build a reranker training set from books, with questions written by a model.

For each sampled passage, a model writes one question that this passage
answers (in French or in the book's language: readers often ask in French
about an English text). Hard negatives are the passages BM25 ranks highest
for that question in the same book, minus the passage itself and its
neighbours, which may share the answer.

Questions are filtered: too short, copied from the passage (8 consecutive
words), or nearly identical to another question about the same book.

The books used here must stay apart from the evaluation corpus: the
benchmark then measures what the trained reranker learned, not what it saw.
The script refuses to run on a benchmark book.

    python training/generate_synthetic.py --books 1342:en,14155:fr --per-book 60 \
        --backend local --model qwen3.5:9b --output data/training/synthetic.jsonl

An interrupted run resumes where it stopped: passages already in --output are
not asked again.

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
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import httpx  # noqa: E402

from ingestion.chunk_text import build_chunks_for_work  # noqa: E402
from ingestion.clean_text import clean_text  # noqa: E402
from rag.local_index import LocalLiteraryIndex  # noqa: E402
from storage.local import read_json  # noqa: E402

try:
    from .train_reranker import refuse_benchmark_works
except ImportError:
    from train_reranker import refuse_benchmark_works

MIN_QUESTION_CHARS = 15
COPIED_WORDS = 8
NEAR_DUPLICATE = 0.85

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


# Text comparison ------------------------------------------------------------------
def normalized_words(text: str) -> list[str]:
    """Words without case, accents or punctuation: "L’Été," and "l'ete" are the same."""
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.findall(r"[^\W_]+", text)


def jaccard(first, second) -> float:
    first, second = set(first), set(second)
    return len(first & second) / len(first | second) if first or second else 1.0


def copies_passage(question: str, passage: str, length: int = COPIED_WORDS) -> bool:
    """True when the question repeats `length` consecutive words of the passage."""
    asked, source = normalized_words(question), normalized_words(passage)
    windows = {tuple(source[i:i + length]) for i in range(len(source) - length + 1)}
    return any(tuple(asked[i:i + length]) in windows for i in range(len(asked) - length + 1))


class QuestionFilter:
    """Rejects weak questions; remembers the accepted ones, book by book."""

    def __init__(self, rows=()) -> None:
        self.by_book: dict[str, list[set[str]]] = {}
        self.exact: set[str] = set()
        for row in rows:
            self.accept(row["question"], row["work_id"])

    def accept(self, question: str, work_id: str) -> None:
        words = normalized_words(question)
        self.exact.add(" ".join(words))
        self.by_book.setdefault(work_id, []).append(set(words))

    def problem(self, question: str, passage: str, work_id: str) -> str | None:
        if len(question.strip()) < MIN_QUESTION_CHARS:
            return "trop courte"
        if copies_passage(question, passage):
            return "recopiée du passage"
        words = normalized_words(question)
        if " ".join(words) in self.exact or any(
                jaccard(words, other) >= NEAR_DUPLICATE for other in self.by_book.get(work_id, [])):
            return "doublon"
        return None


# Books ------------------------------------------------------------------------------
def book_work_ids(specs: list[str]) -> list[str]:
    return [f"gutenberg_{spec.partition(':')[0].strip()}" for spec in specs]


def download_books(specs: list[str], processed_dir: Path, manifest_path: Path) -> None:
    """Fetch Gutenberg plain texts, clean and chunk them like app imports."""
    refuse_benchmark_works(book_work_ids(specs), "--books")
    processed_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    known = {row["work_id"] for row in manifest}
    for spec, work_id in zip(specs, book_work_ids(specs)):
        book_id, _, language = (part.strip() for part in spec.partition(":"))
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
        declared = re.search(r"(?m)^Language:\s*(\w+)", text)
        actual = {"english": "en", "french": "fr", "german": "de"}.get(declared[1].casefold()) if declared else None
        if actual and language and actual != language:
            # n° 2610, "Notre-Dame de Paris", is an English translation despite its title.
            print(f"Attention : {work_id} est en « {actual} », pas en « {language} » ; langue corrigée.", flush=True)
        clean_path = processed_dir / f"{work_id}.clean.txt"
        clean_path.write_text(clean_text(text), encoding="utf-8")
        build_chunks_for_work(work_id, clean_path, processed_dir / f"{work_id}.chunks.json",
                              chunk_size=240, overlap=40)
        manifest = [row for row in manifest if row["work_id"] != work_id] + [{
            "work_id": work_id, "title": title.group(1).strip() if title else work_id,
            "author": author.group(1).strip() if author else "", "language": actual or language or "en"}]
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Livre prêt : {work_id} ({manifest[-1]['title']})", flush=True)


def selected_works(index: LocalLiteraryIndex, only: set[str]) -> list[str]:
    """Books with passages to use. The index also lists the reader's library, whose texts are elsewhere."""
    with_text = {passage.work_id for passage in index.passages}
    if unknown := only - with_text:
        raise SystemExit(f"--only-works : aucun passage pour {', '.join(sorted(unknown))}.")
    works = [work_id for work_id in index.works if work_id in with_text and (not only or work_id in only)]
    declared = [] if only else [row["work_id"] for row in read_json(index.manifest_path, [])]
    refuse_benchmark_works([*works, *declared], "manifeste des livres d’entraînement")
    return works


# Generation -------------------------------------------------------------------------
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
    # A batch of questions takes longer than a chat answer on a small graphics card.
    return OllamaProvider(timeout_seconds=300), model or "qwen3.5:9b"


def backend_arguments(backend: str) -> dict:
    """Ollama only: without `think=False`, a reasoning model spends its tokens before the JSON."""
    return {"think": False} if backend == "local" else {}


def ask_json(provider, model: str, backend: str, prompt: str, schema: dict, options: dict) -> dict:
    response = provider.chat(model=model, messages=[{"role": "user", "content": prompt}],
                             format=schema, options=options, **backend_arguments(backend))
    content = response["message"]["content"]
    start, end = content.find("{"), content.rfind("}")
    if start < 0 or end < start:
        raise ValueError("le modèle n’a pas répondu en JSON")
    return json.loads(content[start:end + 1])


def neighbours(passage, index: LocalLiteraryIndex) -> set[str]:
    return {p.chunk_id for p in index.get_neighbors(passage.chunk_id, radius=1)} | {passage.chunk_id}


def hard_negatives(question: str, passage, index: LocalLiteraryIndex, count: int) -> list:
    excluded = neighbours(passage, index)
    ranked = index.search(question, work_ids=[passage.work_id], top_k=count + 6)
    return [p for p in ranked if p.chunk_id not in excluded and p.text != passage.text][:count]


def read_previous(output: Path) -> list[dict]:
    """Rows of an interrupted run. A last line cut by the interruption is dropped from the file."""
    if not output.exists():
        return []
    lines = [line for line in output.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = []
    for number, line in enumerate(lines, 1):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            if number != len(lines):
                raise SystemExit(f"{output}, ligne {number} : JSON illisible. Corrige ou supprime cette ligne.")
            print(f"{output} : dernière ligne incomplète, elle sera refaite.", flush=True)
            temporary = output.with_suffix(output.suffix + ".tmp")
            temporary.write_text("".join(f"{line}\n" for line in lines[:-1]), encoding="utf-8")
            temporary.replace(output)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--books", default="", help="Identifiants Gutenberg et langue : 1342:en,14155:fr")
    parser.add_argument("--download-only", action="store_true", help="Installer les livres de --books, sans questions")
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
    books = [spec.strip() for spec in args.books.split(",") if spec.strip()]
    only = {work.strip() for work in args.only_works.split(",") if work.strip()}
    refuse_benchmark_works(only, "--only-works")
    if books:
        download_books(books, args.processed_dir, args.manifest)
    if args.download_only:
        return
    index = LocalLiteraryIndex(args.manifest, args.processed_dir)
    works = selected_works(index, only)
    provider, model = make_provider(args.backend, args.model)
    rng = random.Random(args.seed)

    previous = read_previous(args.output)
    done = {row["source_ids"][0] for row in previous}
    questions = QuestionFilter(previous)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rejected: dict[str, int] = {}

    for work_id in works:
        work = index.works[work_id]
        candidates = [p for p in index.passages if p.work_id == work_id and len(p.text.split()) >= 120]
        # One generator per book: a resumed run draws the same passages.
        sample = random.Random(f"{args.seed}:{work_id}").sample(candidates, min(args.per_book, len(candidates)))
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
            options = {"temperature": 0.3, "num_predict": 900}
            if args.backend == "local":
                # Five passages and the answer: Ollama would cut a longer prompt silently.
                options["num_ctx"] = 8192 if len(prompt) > 9000 else 4096
            items = None
            for attempt in range(3):
                try:
                    items = ask_json(provider, model, args.backend, prompt, SCHEMA, options).get("items", [])
                    break
                except Exception as exc:  # a failed batch should not stop the run
                    print(f"  essai {attempt + 1} échoué : {exc}", flush=True)
                    if attempt < 2:
                        time.sleep(20 * (attempt + 1))
            if items is None:
                continue
            by_id = {p.chunk_id: p for p in batch}
            rows = []
            for item in items:
                # Each passage is used once, even if the model answers twice for it.
                passage = by_id.pop(str(item.get("id", "")).strip(), None)
                question = str(item.get("question", "")).strip()
                if passage is None:
                    continue
                problem = questions.problem(question, passage.text, work_id)
                negatives = [] if problem else hard_negatives(question, passage, index, args.negatives)
                if problem or not negatives:
                    problem = problem or "sans négatif"
                    rejected[problem] = rejected.get(problem, 0) + 1
                    continue
                questions.accept(question, work_id)
                rows.append({"question": question, "positive": passage.text,
                             "hard_negatives": [n.text for n in negatives],
                             "work_id": passage.work_id, "group_id": passage.work_id,
                             "source_ids": [passage.chunk_id] + [n.chunk_id for n in negatives],
                             "question_language": languages[passage.chunk_id],
                             "generated_by": model, "reviewed_by": None})
            with args.output.open("a", encoding="utf-8") as handle:
                handle.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
            print(f"  +{len(rows)} exemples", flush=True)
    print(f"Terminé : {sum(map(len, questions.by_book.values()))} questions dans {args.output}. "
          f"Rejets : {rejected or 'aucun'}", flush=True)


if __name__ == "__main__":
    main()
